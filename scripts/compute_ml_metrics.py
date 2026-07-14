#!/usr/bin/env python3
"""
Compute ML-ready metrics for Flooded Supply Chain Risk Detector.

Reads flood_history + facilities from the project DB, builds the same features
used in the forecasting pipeline (binary label + lag1/2/3 + month sin/cos),
performs a simple time-based split, trains a classifier, and reports:
- dataset stats (rows, facilities, class balance, date range)
- model metrics (PR-AUC, ROC-AUC, precision/recall/F1, confusion matrix)
- calibration (Brier score, ECE)
- stability / drift (PSI for each feature, train vs test)
- latency (train time, inference time)

This is intentionally lightweight and prints results as plain text for easy
copy/paste into a resume.
"""

from __future__ import annotations

import argparse
import math
import sqlite3
import time
from dataclasses import dataclass
from datetime import datetime
from statistics import mean
from typing import Dict, List, Optional, Sequence, Tuple


def _parse_date(s: str) -> datetime:
    # flood_history stores YYYY-MM-DD strings in this repo
    return datetime.strptime(str(s), "%Y-%m-%d")


@dataclass(frozen=True)
class Row:
    facility_id: str
    region: str
    date: datetime
    y: int
    lag1: int
    lag2: int
    lag3: int
    sin_m: float
    cos_m: float


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def _ece(y_true: Sequence[int], y_prob: Sequence[float], n_bins: int = 10) -> float:
    # Expected Calibration Error with equal-width bins over [0,1]
    bins = [0] * n_bins
    sum_p = [0.0] * n_bins
    sum_y = [0.0] * n_bins
    for yt, yp in zip(y_true, y_prob):
        b = min(n_bins - 1, max(0, int(yp * n_bins)))
        bins[b] += 1
        sum_p[b] += float(yp)
        sum_y[b] += float(yt)
    n = len(y_true) or 1
    ece = 0.0
    for i in range(n_bins):
        if bins[i] == 0:
            continue
        acc = sum_y[i] / bins[i]
        conf = sum_p[i] / bins[i]
        ece += (bins[i] / n) * abs(acc - conf)
    return float(ece)


def _psi(train_vals: Sequence[float], test_vals: Sequence[float], n_bins: int = 10) -> Optional[float]:
    # Population Stability Index using quantile-ish bins from train distribution.
    if not train_vals or not test_vals:
        return None
    tv = sorted(train_vals)
    # Build cut points at approximately equal-frequency bins (train-based)
    cuts: List[float] = []
    for i in range(1, n_bins):
        idx = int(len(tv) * (i / n_bins))
        idx = min(max(idx, 0), len(tv) - 1)
        cuts.append(tv[idx])

    def bin_idx(x: float) -> int:
        for j, c in enumerate(cuts):
            if x <= c:
                return j
        return n_bins - 1

    train_counts = [0] * n_bins
    test_counts = [0] * n_bins
    for x in train_vals:
        train_counts[bin_idx(float(x))] += 1
    for x in test_vals:
        test_counts[bin_idx(float(x))] += 1

    # Convert to proportions with small epsilon smoothing
    eps = 1e-6
    train_total = sum(train_counts) or 1
    test_total = sum(test_counts) or 1
    psi = 0.0
    for tc, sc in zip(train_counts, test_counts):
        p = max(eps, tc / train_total)
        q = max(eps, sc / test_total)
        psi += (p - q) * math.log(p / q)
    return float(psi)


def _brier(y_true: Sequence[int], y_prob: Sequence[float]) -> float:
    return float(mean([(float(yt) - float(yp)) ** 2 for yt, yp in zip(y_true, y_prob)]))


def _rmse(y_true: Sequence[int], y_prob: Sequence[float]) -> float:
    return float(math.sqrt(mean([(float(yt) - float(yp)) ** 2 for yt, yp in zip(y_true, y_prob)])))


def _mae(y_true: Sequence[int], y_prob: Sequence[float]) -> float:
    return float(mean([abs(float(yt) - float(yp)) for yt, yp in zip(y_true, y_prob)]))


def _confusion(y_true: Sequence[int], y_pred: Sequence[int]) -> Tuple[int, int, int, int]:
    # returns (tp, fp, tn, fn) for positive class 1
    tp = fp = tn = fn = 0
    for yt, yp in zip(y_true, y_pred):
        if yt == 1 and yp == 1:
            tp += 1
        elif yt == 0 and yp == 1:
            fp += 1
        elif yt == 0 and yp == 0:
            tn += 1
        elif yt == 1 and yp == 0:
            fn += 1
    return tp, fp, tn, fn


def _precision_recall_f1(tp: int, fp: int, fn: int) -> Tuple[float, float, float]:
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
    return float(prec), float(rec), float(f1)


def _average_precision(y_true: Sequence[int], y_prob: Sequence[float]) -> Optional[float]:
    # PR-AUC (Average Precision). Requires both classes.
    if not y_true or len(set(y_true)) < 2:
        return None
    # Sort by score descending
    pairs = sorted(zip(y_prob, y_true), key=lambda x: x[0], reverse=True)
    pos = sum(y_true)
    if pos == 0:
        return None
    tp = 0
    fp = 0
    prev_recall = 0.0
    ap = 0.0
    for score, yt in pairs:
        if yt == 1:
            tp += 1
        else:
            fp += 1
        recall = tp / pos
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        # Step-wise integration over recall
        ap += (recall - prev_recall) * prec
        prev_recall = recall
    return float(ap)


def _roc_auc(y_true: Sequence[int], y_prob: Sequence[float]) -> Optional[float]:
    # ROC-AUC via rank statistic (Mann–Whitney U). Requires both classes.
    if not y_true or len(set(y_true)) < 2:
        return None
    pairs = list(zip(y_prob, y_true))
    # Assign ranks to scores (average ties)
    pairs_sorted = sorted(pairs, key=lambda x: x[0])
    ranks = [0.0] * len(pairs_sorted)
    i = 0
    while i < len(pairs_sorted):
        j = i
        while j + 1 < len(pairs_sorted) and pairs_sorted[j + 1][0] == pairs_sorted[i][0]:
            j += 1
        avg_rank = (i + j + 2) / 2.0  # ranks are 1-based
        for k in range(i, j + 1):
            ranks[k] = avg_rank
        i = j + 1
    pos_ranks_sum = 0.0
    n_pos = 0
    n_neg = 0
    for (score, yt), r in zip(pairs_sorted, ranks):
        if yt == 1:
            pos_ranks_sum += r
            n_pos += 1
        else:
            n_neg += 1
    if n_pos == 0 or n_neg == 0:
        return None
    auc = (pos_ranks_sum - (n_pos * (n_pos + 1) / 2.0)) / (n_pos * n_neg)
    return float(auc)


def _pick_threshold_for_precision(
    y_true: Sequence[int], y_prob: Sequence[float], min_precision: float = 0.8
) -> Tuple[float, float, float, float]:
    # Find threshold maximizing recall subject to precision >= min_precision.
    # Returns (threshold, precision, recall, f1) or defaults to 0.5.
    best = None
    for thr in sorted(set(y_prob), reverse=True):
        y_pred = [1 if p >= thr else 0 for p in y_prob]
        tp, fp, tn, fn = _confusion(y_true, y_pred)
        prec, rec, f1 = _precision_recall_f1(tp, fp, fn)
        if prec >= min_precision:
            if best is None or rec > best[2]:
                best = (thr, prec, rec, f1)
    if best is not None:
        return best
    y_pred = [1 if p >= 0.5 else 0 for p in y_prob]
    tp, fp, tn, fn = _confusion(y_true, y_pred)
    prec, rec, f1 = _precision_recall_f1(tp, fp, fn)
    return 0.5, prec, rec, f1


def load_rows(db_path: str, region: Optional[str] = None) -> List[Row]:
    con = sqlite3.connect(db_path)
    cur = con.cursor()
    if region:
        cur.execute(
            """
            SELECT f.id, f.region, fh.date, fh.flood_count
            FROM facilities f
            JOIN flood_history fh ON fh.facility_id = f.id
            WHERE f.region = ?
            ORDER BY f.id, fh.date
            """,
            (region,),
        )
    else:
        cur.execute(
            """
            SELECT f.id, f.region, fh.date, fh.flood_count
            FROM facilities f
            JOIN flood_history fh ON fh.facility_id = f.id
            ORDER BY f.id, fh.date
            """
        )
    raw = cur.fetchall()
    con.close()

    # Build lag features per facility
    by_fac: Dict[str, List[Tuple[str, str, int]]] = {}
    for fac_id, reg, dt, cnt in raw:
        by_fac.setdefault(str(fac_id), []).append((str(reg), str(dt), int(cnt)))

    rows: List[Row] = []
    for fac_id, items in by_fac.items():
        items_sorted = sorted(items, key=lambda x: x[1])
        ys = [1 if c > 0 else 0 for (_, _, c) in items_sorted]
        for idx in range(len(items_sorted)):
            if idx < 3:
                continue  # need lag1/2/3
            reg, dt_s, _cnt = items_sorted[idx]
            dt = _parse_date(dt_s)
            month = dt.month
            sin_m = math.sin(2 * math.pi * month / 12.0)
            cos_m = math.cos(2 * math.pi * month / 12.0)
            rows.append(
                Row(
                    facility_id=fac_id,
                    region=reg,
                    date=dt,
                    y=ys[idx],
                    lag1=ys[idx - 1],
                    lag2=ys[idx - 2],
                    lag3=ys[idx - 3],
                    sin_m=sin_m,
                    cos_m=cos_m,
                )
            )
    return rows


def time_split(rows: List[Row], test_points_per_facility: int = 3) -> Tuple[List[Row], List[Row]]:
    train: List[Row] = []
    test: List[Row] = []
    by_fac: Dict[str, List[Row]] = {}
    for r in rows:
        by_fac.setdefault(r.facility_id, []).append(r)
    for fac_id, items in by_fac.items():
        items_sorted = sorted(items, key=lambda x: x.date)
        # Use the requested number of test points (bounded by available rows).
        k = min(max(1, test_points_per_facility), max(1, len(items_sorted) - 1))
        split = max(1, len(items_sorted) - k)
        train.extend(items_sorted[:split])
        test.extend(items_sorted[split:])
    return train, test


def train_model(train_rows: List[Row]):
    X = [[r.lag1, r.lag2, r.lag3, r.sin_m, r.cos_m] for r in train_rows]
    y = [r.y for r in train_rows]
    # Try xgboost; fall back to sklearn LogisticRegression
    try:
        from xgboost import XGBClassifier  # type: ignore

        model = XGBClassifier(
            n_estimators=200,
            max_depth=3,
            learning_rate=0.08,
            subsample=0.9,
            colsample_bytree=0.9,
            random_state=42,
            n_jobs=1,
            eval_metric="logloss",
            verbosity=0,
        )
    except Exception:
        try:
            from sklearn.linear_model import LogisticRegression  # type: ignore

            model = LogisticRegression(max_iter=200)
        except Exception as e:
            raise RuntimeError("Missing ML dependencies (xgboost or scikit-learn).") from e

    t0 = time.perf_counter()
    model.fit(X, y)
    train_ms = (time.perf_counter() - t0) * 1000.0
    return model, train_ms


def predict_proba(model, rows: List[Row]) -> Tuple[List[int], List[float], float]:
    X = [[r.lag1, r.lag2, r.lag3, r.sin_m, r.cos_m] for r in rows]
    t0 = time.perf_counter()
    probs = model.predict_proba(X)[:, 1].tolist()
    infer_ms = (time.perf_counter() - t0) * 1000.0
    y = [r.y for r in rows]
    return y, probs, infer_ms


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True, help="Path to SQLite DB (e.g., flood-risk-api/flood_dashboard.db)")
    ap.add_argument("--region", default=None, help="Optional region filter (e.g., houston)")
    ap.add_argument("--test_points", type=int, default=3, help="Test points per facility (time split)")
    args = ap.parse_args()

    rows = load_rows(args.db, args.region)
    if not rows:
        print("No usable rows (need flood_history + >=4 points per facility).")
        return 1

    facilities = sorted({r.facility_id for r in rows})
    regions = sorted({r.region for r in rows})
    y_all = [r.y for r in rows]
    pos_rate = (sum(y_all) / len(y_all)) if y_all else 0.0
    dates = sorted([r.date for r in rows])

    print("=== Dataset ===")
    print(f"rows={len(rows)}  facilities={len(facilities)}  regions={len(regions)}  pos_rate={pos_rate:.3f}")
    print(f"date_range={dates[0].date()}..{dates[-1].date()}  features=5 (lag1/2/3,sin_m,cos_m)")
    if args.region:
        print(f"region_filter={args.region}")
    print()

    # Try to ensure the test split contains both classes (still time-based).
    # If the most recent window is all-positive (common in the demo DB), expand test window.
    counts: Dict[str, int] = {}
    for r in rows:
        counts[r.facility_id] = counts.get(r.facility_id, 0) + 1
    min_rows_per_fac = min(counts.values()) if counts else 0
    max_test_points = max(1, min_rows_per_fac - 1)
    k = max(1, args.test_points)
    train_rows, test_rows = time_split(rows, test_points_per_facility=k)
    while k < max_test_points and (len(set([r.y for r in test_rows])) < 2 or len(set([r.y for r in train_rows])) < 2):
        k += 1
        train_rows, test_rows = time_split(rows, test_points_per_facility=k)
    if len(set([r.y for r in train_rows])) < 2 or len(set([r.y for r in test_rows])) < 2:
        print("⚠️  Warning: time split is still single-class in train/test; interpret metrics cautiously (PR/ROC may be NA).")
    else:
        if k != args.test_points:
            print(f"ℹ️  Expanded test window to last {k} points/facility to include both classes in evaluation.")

    model, train_ms = train_model(train_rows)
    y_test, p_test, infer_ms = predict_proba(model, test_rows)

    thr = 0.5
    y_pred = [1 if p >= thr else 0 for p in p_test]
    tp, fp, tn, fn = _confusion(y_test, y_pred)
    prec, rec, f1 = _precision_recall_f1(tp, fp, fn)

    pr_auc = _average_precision(y_test, p_test)
    roc_auc = _roc_auc(y_test, p_test)
    brier = _brier(y_test, p_test)
    ece = _ece(y_test, p_test, n_bins=10)
    rmse = _rmse(y_test, p_test)
    mae = _mae(y_test, p_test)

    thr80, p80, r80, f80 = _pick_threshold_for_precision(y_test, p_test, min_precision=0.8)

    print("=== Model (time-split) ===")
    print(f"train_rows={len(train_rows)}  test_rows={len(test_rows)}  train_time_ms={train_ms:.1f}")
    print(f"infer_time_ms={infer_ms:.2f}  infer_rows_per_sec={(len(test_rows)/(infer_ms/1000.0)):.1f}" if infer_ms > 0 else "infer_time_ms=0")
    print(f"threshold=0.50  precision={prec:.3f}  recall={rec:.3f}  f1={f1:.3f}  tp={tp} fp={fp} tn={tn} fn={fn}")
    if pr_auc is not None:
        print(f"pr_auc={pr_auc:.3f}")
    else:
        print("pr_auc=NA (needs both classes in test)")
    if roc_auc is not None:
        print(f"roc_auc={roc_auc:.3f}")
    else:
        print("roc_auc=NA (needs both classes in test)")
    print(f"rmse={rmse:.3f}  mae={mae:.3f}  brier={brier:.3f}  ece={ece:.3f}")
    print(f"best_recall_at_precision>=0.80: thr={thr80:.3f} precision={p80:.3f} recall={r80:.3f} f1={f80:.3f}")
    print()

    # Drift (PSI): compare train vs test distributions for each feature
    feats = ["lag1", "lag2", "lag3", "sin_m", "cos_m"]
    train_feat: Dict[str, List[float]] = {k: [] for k in feats}
    test_feat: Dict[str, List[float]] = {k: [] for k in feats}
    for r in train_rows:
        train_feat["lag1"].append(float(r.lag1))
        train_feat["lag2"].append(float(r.lag2))
        train_feat["lag3"].append(float(r.lag3))
        train_feat["sin_m"].append(float(r.sin_m))
        train_feat["cos_m"].append(float(r.cos_m))
    for r in test_rows:
        test_feat["lag1"].append(float(r.lag1))
        test_feat["lag2"].append(float(r.lag2))
        test_feat["lag3"].append(float(r.lag3))
        test_feat["sin_m"].append(float(r.sin_m))
        test_feat["cos_m"].append(float(r.cos_m))

    print("=== Drift (PSI train→test) ===")
    for k in feats:
        v = _psi(train_feat[k], test_feat[k], n_bins=10)
        if v is None:
            print(f"{k}=NA")
        else:
            print(f"{k}={v:.4f}")
    print()

    print("=== Notes ===")
    print("- Metrics are computed on a simple time-based split per facility (last N points as test).")
    print("- If your dataset is small or class-imbalanced, PR-AUC/ROC-AUC may be undefined.")
    print("- For resume use, prefer reporting: pr_auc, recall@precision>=0.80, brier/ece (calibration), and data scale.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


