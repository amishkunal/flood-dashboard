#!/usr/bin/env python3
"""
Forecast next-3-month flood likelihood using XGBoost per facility.
Writes to forecasts(facility_id, date, likelihood, rmse, mae).
"""

import argparse
import logging
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
from sqlalchemy import text
try:
    from xgboost import XGBClassifier  # type: ignore
    _XGB_READY = True
except Exception:
    # Fallback to sklearn GBM if xgboost library is unavailable (e.g., libomp missing)
    from sklearn.ensemble import GradientBoostingClassifier as XGBClassifier  # type: ignore
    _XGB_READY = False
from sklearn.metrics import mean_squared_error, mean_absolute_error

from utils import load_env, get_engine, setup_logging


def _build_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.sort_values(['facility_id', 'date']).copy()
    # Binary target
    df['y'] = (df['flood_count'] > 0).astype(int)
    # Lags
    for lag in [1, 2, 3]:
        df[f'lag{lag}'] = df.groupby('facility_id')['y'].shift(lag).fillna(0)
    # Seasonality (month)
    df['month'] = df['date'].dt.month
    df['sin_m'] = np.sin(2 * np.pi * df['month'] / 12)
    df['cos_m'] = np.cos(2 * np.pi * df['month'] / 12)
    return df


def _train_and_backtest(df_fac: pd.DataFrame) -> tuple[XGBClassifier, float, float]:
    features = ['lag1', 'lag2', 'lag3', 'sin_m', 'cos_m']
    df_fac = df_fac.dropna(subset=features).copy()
    if df_fac.empty or df_fac['y'].nunique() <= 1:
        return None, np.nan, np.nan
    X = df_fac[features].values
    y = df_fac['y'].values
    if _XGB_READY:
        model = XGBClassifier(
            n_estimators=120,
            max_depth=3,
            learning_rate=0.1,
            subsample=0.9,
            colsample_bytree=0.8,
            random_state=42,
            n_jobs=1,
            eval_metric='logloss',
            verbosity=0,
        )
    else:
        # GradientBoostingClassifier doesn't support probability calibration the same way,
        # but predict_proba is available.
        model = XGBClassifier(
            n_estimators=120,
            max_depth=3,
            learning_rate=0.1,
            random_state=42,
        )
    model.fit(X, y)
    # In-sample one-step probability predictions
    y_prob = model.predict_proba(X)[:, 1]
    rmse = float(np.sqrt(mean_squared_error(y, y_prob)))
    mae = float(mean_absolute_error(y, y_prob))
    return model, rmse, mae


def _future_month_starts(last_date: pd.Timestamp, k: int = 3) -> list[pd.Timestamp]:
    starts = []
    d = pd.Timestamp(last_date)
    for _ in range(k):
        # next month first day
        y = d.year + (d.month // 12)
        m = 1 if d.month == 12 else d.month + 1
        first_next = pd.Timestamp(year=y, month=m, day=1)
        starts.append(first_next)
        d = first_next
    return starts


def main():
    parser = argparse.ArgumentParser(description='Train XGBoost forecasts per facility')
    parser.add_argument('--region', required=True, help='Region slug (e.g., houston)')
    args = parser.parse_args()

    setup_logging()
    load_env()
    engine = get_engine()

    with engine.begin() as conn:
        # Read flood history for region
        # Use SQLite/Postgres compatible SQL (avoid ::text casts)
        rows = list(conn.execute(text(
            """
            SELECT f.id as facility_id, fh.date as date, fh.flood_count
            FROM facilities f
            JOIN flood_history fh ON fh.facility_id = f.id
            WHERE f.region = :r
            ORDER BY f.id, fh.date
            """), {"r": args.region}))
    if not rows:
        logging.warning("No flood_history rows for region %s", args.region)
        return 0

    df = pd.DataFrame(rows, columns=['facility_id', 'date', 'flood_count'])
    df['date'] = pd.to_datetime(df['date'])
    df = _build_features(df)

    outputs = []
    for fac_id, df_fac in df.groupby('facility_id'):
        model, rmse, mae = _train_and_backtest(df_fac)
        if model is None:
            continue
        last_date = df_fac['date'].max()
        # Prepare last known lags
        lag1 = df_fac.iloc[-1]['y']
        lag2 = df_fac.iloc[-2]['y'] if len(df_fac) > 1 else 0
        lag3 = df_fac.iloc[-3]['y'] if len(df_fac) > 2 else 0
        future_dates = _future_month_starts(last_date, 3)
        for dt in future_dates:
            month = dt.month
            sin_m = np.sin(2 * np.pi * month / 12)
            cos_m = np.cos(2 * np.pi * month / 12)
            Xf = np.array([[lag1, lag2, lag3, sin_m, cos_m]])
            prob = float(model.predict_proba(Xf)[0, 1])
            outputs.append({
                'facility_id': fac_id,
                'date': dt.strftime('%Y-%m-%d'),
                'likelihood': prob,
                'rmse': rmse,
                'mae': mae,
            })
            # Roll lags with predicted class (threshold 0.5)
            pred_class = 1 if prob >= 0.5 else 0
            lag1, lag2, lag3 = pred_class, lag1, lag2

    if not outputs:
        logging.warning("No forecasts produced")
        return 0

    # Write forecasts: replace rows for that facility
    with engine.begin() as conn:
        fac_ids = sorted({o['facility_id'] for o in outputs})
        for fac_id in fac_ids:
            conn.execute(text("DELETE FROM forecasts WHERE facility_id = :f"), {"f": fac_id})
        for o in outputs:
            conn.execute(text(
                """
                INSERT INTO forecasts (facility_id, date, likelihood, rmse, mae)
                VALUES (:f, :d, :p, :r, :m)
                """), {
                    "f": o['facility_id'],
                    "d": o['date'],
                    "p": o['likelihood'],
                    "r": o['rmse'],
                    "m": o['mae'],
                })

    logging.info("Wrote %d forecast rows for %d facilities", len(outputs), len(fac_ids))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
