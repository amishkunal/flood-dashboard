#!/usr/bin/env python3
"""
Train/eval flood event likelihood model and write artifacts + forecasts.

Non-negotiables satisfied:
- Label: flood event this month = (flood_count > 0)
- Features: lag1/lag2/lag3 + month sin/cos (plus optional safe rolling mean of past events)
- Time-based split per facility: train on early months, test on last TEST_MONTHS
- No leakage: features derived only from past months
- Uses XGBoost if available; falls back to sklearn GradientBoostingClassifier
- Writes per-facility forecast rows into forecasts table (same schema; UI/API shapes unchanged)

Outputs (to --outdir):
- metrics.json
- pr_curve.png
- calibration.png
- test_predictions.csv  (facility_id, month, y_true, p_pred)
"""

from __future__ import annotations

import argparse
import json
import math
import os
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sqlalchemy import create_engine, text


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except Exception:
        return default


def _ece(y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 10) -> float:
    bins = np.clip((y_prob * n_bins).astype(int), 0, n_bins - 1)
    ece = 0.0
    n = max(1, len(y_true))
    for b in range(n_bins):
        mask = bins == b
        if not np.any(mask):
            continue
        acc = float(np.mean(y_true[mask]))
        conf = float(np.mean(y_prob[mask]))
        ece += (float(np.sum(mask)) / n) * abs(acc - conf)
    return float(ece)


def _pr_curve(y_true: np.ndarray, y_prob: np.ndarray) -> Tuple[np.ndarray, np.ndarray, float]:
    # precision-recall curve + average precision (PR-AUC)
    from sklearn.metrics import precision_recall_curve, average_precision_score  # type: ignore

    ap = float(average_precision_score(y_true, y_prob))
    p, r, _ = precision_recall_curve(y_true, y_prob)
    return p, r, ap


def _brier(y_true: np.ndarray, y_prob: np.ndarray) -> float:
    return float(np.mean((y_true - y_prob) ** 2))


def _rmse(y_true: np.ndarray, y_prob: np.ndarray) -> float:
    return float(np.sqrt(np.mean((y_true - y_prob) ** 2)))


def _mae(y_true: np.ndarray, y_prob: np.ndarray) -> float:
    return float(np.mean(np.abs(y_true - y_prob)))


def _confusion(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, int]:
    tp = int(np.sum((y_true == 1) & (y_pred == 1)))
    fp = int(np.sum((y_true == 0) & (y_pred == 1)))
    tn = int(np.sum((y_true == 0) & (y_pred == 0)))
    fn = int(np.sum((y_true == 1) & (y_pred == 0)))
    return {"tp": tp, "fp": fp, "tn": tn, "fn": fn}


def _precision_recall_f1(tp: int, fp: int, fn: int) -> Tuple[float, float, float]:
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
    return float(prec), float(rec), float(f1)


def _month_starts(last_date: pd.Timestamp, k: int) -> List[pd.Timestamp]:
    d = pd.Timestamp(last_date)
    out = []
    for _ in range(k):
        y = d.year + (d.month // 12)
        m = 1 if d.month == 12 else d.month + 1
        nxt = pd.Timestamp(year=y, month=m, day=1)
        out.append(nxt)
        d = nxt
    return out


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.sort_values(["facility_id", "date"]).copy()
    df["y"] = (df["flood_count"] > 0).astype(int)
    for lag in [1, 2, 3]:
        df[f"lag{lag}"] = df.groupby("facility_id")["y"].shift(lag)
    df["month"] = df["date"].dt.month
    df["sin_m"] = np.sin(2 * np.pi * df["month"] / 12.0)
    df["cos_m"] = np.cos(2 * np.pi * df["month"] / 12.0)
    # Optional safe feature: rolling mean of past 3 events (no leakage, uses lags only)
    df["roll3"] = (df["lag1"].fillna(0) + df["lag2"].fillna(0) + df["lag3"].fillna(0)) / 3.0
    return df


def time_split_per_facility(df: pd.DataFrame, test_months: int) -> Tuple[pd.DataFrame, pd.DataFrame]:
    parts_train = []
    parts_test = []
    for fac_id, g in df.groupby("facility_id"):
        g = g.sort_values("date").copy()
        # Drop early rows without full lag context
        g = g.dropna(subset=["lag1", "lag2", "lag3"])
        if g.empty:
            continue
        k = min(max(1, test_months), max(1, len(g) - 1))
        split = len(g) - k
        parts_train.append(g.iloc[:split])
        parts_test.append(g.iloc[split:])
    train = pd.concat(parts_train, ignore_index=True) if parts_train else pd.DataFrame()
    test = pd.concat(parts_test, ignore_index=True) if parts_test else pd.DataFrame()
    return train, test


def get_model():
    try:
        from xgboost import XGBClassifier  # type: ignore

        return XGBClassifier(
            n_estimators=300,
            max_depth=4,
            learning_rate=0.06,
            subsample=0.9,
            colsample_bytree=0.9,
            random_state=42,
            n_jobs=1,
            eval_metric="logloss",
            verbosity=0,
        ), "xgboost"
    except Exception:
        from sklearn.ensemble import GradientBoostingClassifier  # type: ignore

        return GradientBoostingClassifier(random_state=42), "sklearn_gbm"


def ensure_outdir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def plot_pr_curve(precision: np.ndarray, recall: np.ndarray, ap: float, out_png: str) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt  # type: ignore

    plt.figure(figsize=(5.5, 4.0))
    plt.plot(recall, precision, label=f"PR curve (AP={ap:.3f})")
    plt.xlabel("Recall")
    plt.ylabel("Precision")
    plt.title("Precision–Recall")
    plt.grid(True, alpha=0.3)
    plt.legend(loc="lower left")
    plt.tight_layout()
    plt.savefig(out_png, dpi=160)
    plt.close()


def plot_calibration(y_true: np.ndarray, y_prob: np.ndarray, out_png: str, n_bins: int = 10) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt  # type: ignore

    bins = np.linspace(0, 1, n_bins + 1)
    idx = np.digitize(y_prob, bins) - 1
    idx = np.clip(idx, 0, n_bins - 1)
    acc = []
    conf = []
    counts = []
    for b in range(n_bins):
        m = idx == b
        if not np.any(m):
            acc.append(np.nan)
            conf.append((bins[b] + bins[b + 1]) / 2.0)
            counts.append(0)
            continue
        acc.append(float(np.mean(y_true[m])))
        conf.append(float(np.mean(y_prob[m])))
        counts.append(int(np.sum(m)))

    fig, ax = plt.subplots(1, 2, figsize=(9.0, 4.0))
    ax[0].plot([0, 1], [0, 1], "--", color="gray", linewidth=1)
    ax[0].plot(conf, acc, marker="o")
    ax[0].set_xlabel("Mean predicted probability")
    ax[0].set_ylabel("Observed frequency")
    ax[0].set_title("Calibration (reliability)")
    ax[0].grid(True, alpha=0.3)

    ax[1].bar(range(n_bins), counts)
    ax[1].set_xlabel("Probability bin")
    ax[1].set_ylabel("Count")
    ax[1].set_title("Prediction histogram")
    plt.tight_layout()
    plt.savefig(out_png, dpi=160)
    plt.close()


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--db_url", default=None, help="SQLAlchemy DB URL (overrides env DATABASE_URL)")
    p.add_argument("--outdir", default="artifacts/ml", help="Output directory for metrics/artifacts")
    args = p.parse_args()

    # Defaults from prompt
    test_months = _env_int("TEST_MONTHS", 6)
    n_months_forecast = _env_int("N_MONTHS_FORECAST", 6)

    db_url = args.db_url or os.getenv(
        "DATABASE_URL",
        # Default to the repo’s dev SQLite DB under flood-risk-api/
        "sqlite:///../flood-risk-api/flood_dashboard.db",
    )
    engine = create_engine(db_url, future=True)

    with engine.begin() as conn:
        rows = list(
            conn.execute(
                text(
                    """
                    SELECT f.id as facility_id, f.region as region, fh.date as date, fh.flood_count as flood_count
                    FROM facilities f
                    JOIN flood_history fh ON fh.facility_id = f.id
                    ORDER BY f.id, fh.date
                    """
                )
            )
        )
    if not rows:
        raise SystemExit("No flood_history rows found; seed the DB first.")

    df = pd.DataFrame(rows, columns=["facility_id", "region", "date", "flood_count"])
    df["date"] = pd.to_datetime(df["date"])
    df = build_features(df)

    train_df, test_df = time_split_per_facility(df, test_months=test_months)
    if train_df.empty or test_df.empty:
        raise SystemExit("Train/test split produced empty sets; check history length and TEST_MONTHS.")

    feat_cols = ["lag1", "lag2", "lag3", "sin_m", "cos_m", "roll3"]
    X_train = train_df[feat_cols].astype(float).values
    y_train = train_df["y"].astype(int).values
    X_test = test_df[feat_cols].astype(float).values
    y_test = test_df["y"].astype(int).values

    model, model_name = get_model()
    t0 = time.perf_counter()
    model.fit(X_train, y_train)
    train_ms = (time.perf_counter() - t0) * 1000.0

    t1 = time.perf_counter()
    p_test = model.predict_proba(X_test)[:, 1].astype(float)
    infer_ms = (time.perf_counter() - t1) * 1000.0

    # Metrics on held-out test only
    precision, recall, pr_auc = _pr_curve(y_test, p_test)
    brier = _brier(y_test, p_test)
    ece = _ece(y_test.astype(float), p_test.astype(float), n_bins=10)
    rmse = _rmse(y_test.astype(float), p_test.astype(float))
    mae = _mae(y_test.astype(float), p_test.astype(float))

    y_pred = (p_test >= 0.5).astype(int)
    cm = _confusion(y_test, y_pred)
    prec05, rec05, f105 = _precision_recall_f1(cm["tp"], cm["fp"], cm["fn"])

    metrics = {
        "model": model_name,
        "rows_train": int(len(train_df)),
        "rows_test": int(len(test_df)),
        "facilities": int(train_df["facility_id"].nunique()),
        "regions": int(train_df["region"].nunique()),
        "positive_rate_train": float(np.mean(y_train)),
        "positive_rate_test": float(np.mean(y_test)),
        "pr_auc": float(pr_auc),
        "brier": float(brier),
        "ece_10": float(ece),
        "rmse": float(rmse),
        "mae": float(mae),
        "precision_at_0_5": float(prec05),
        "recall_at_0_5": float(rec05),
        "f1_at_0_5": float(f105),
        "confusion": cm,
        "train_time_ms": float(train_ms),
        "infer_time_ms": float(infer_ms),
        "infer_rows_per_sec": float(len(test_df) / (infer_ms / 1000.0)) if infer_ms > 0 else None,
        "test_months": int(test_months),
        "forecast_months": int(n_months_forecast),
    }

    ensure_outdir(args.outdir)
    with open(os.path.join(args.outdir, "metrics.json"), "w") as f:
        json.dump(metrics, f, indent=2)

    # Predictions CSV for audit/debug
    pred_df = test_df[["facility_id", "date", "y"]].copy()
    pred_df.rename(columns={"date": "month", "y": "y_true"}, inplace=True)
    pred_df["p_pred"] = p_test
    pred_df.to_csv(os.path.join(args.outdir, "test_predictions.csv"), index=False)

    # Plots
    plot_pr_curve(precision, recall, pr_auc, os.path.join(args.outdir, "pr_curve.png"))
    plot_calibration(y_test.astype(float), p_test.astype(float), os.path.join(args.outdir, "calibration.png"), n_bins=10)

    # --- Write forecasts to DB (per-facility rows) ---
    # We use the global model for stability and meaningful evaluation across facilities.
    # Forecasts are still written per facility for UI consumption.
    out_rows = []
    for fac_id, g in df.groupby("facility_id"):
        g = g.sort_values("date").copy()
        g = g.dropna(subset=["lag1", "lag2", "lag3"])
        if g.empty:
            continue
        last_date = g["date"].max()
        lag1 = int(g.iloc[-1]["y"])
        lag2 = int(g.iloc[-2]["y"]) if len(g) > 1 else 0
        lag3 = int(g.iloc[-3]["y"]) if len(g) > 2 else 0
        future_dates = _month_starts(pd.Timestamp(last_date), n_months_forecast)
        for dt in future_dates:
            month = int(dt.month)
            sin_m = float(np.sin(2 * np.pi * month / 12.0))
            cos_m = float(np.cos(2 * np.pi * month / 12.0))
            roll3 = (lag1 + lag2 + lag3) / 3.0
            Xf = np.array([[lag1, lag2, lag3, sin_m, cos_m, roll3]], dtype=float)
            prob = float(model.predict_proba(Xf)[0, 1])
            out_rows.append((str(fac_id), dt.strftime("%Y-%m-%d"), prob, float(metrics["rmse"]), float(metrics["mae"])))
            pred_class = 1 if prob >= 0.5 else 0
            lag1, lag2, lag3 = pred_class, lag1, lag2

    with engine.begin() as conn:
        fac_ids = sorted({r[0] for r in out_rows})
        for fid in fac_ids:
            conn.execute(text("DELETE FROM forecasts WHERE facility_id = :f"), {"f": fid})
        for fid, dt, prob, rm, ma in out_rows:
            conn.execute(
                text(
                    """
                    INSERT INTO forecasts (facility_id, date, likelihood, rmse, mae)
                    VALUES (:f, :d, :p, :r, :m)
                    """
                ),
                {"f": fid, "d": dt, "p": prob, "r": rm, "m": ma},
            )

    print(json.dumps(metrics, indent=2))
    print(f"Wrote artifacts to {args.outdir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


