#!/usr/bin/env python3
"""
Synthetic data seeding for Flooded Supply Chain Risk Detector (SQLite).

Constraints:
- Does NOT change API shapes or UI expectations; only populates existing tables.
- Label definition remains: flood event this month = (flood_count > 0).
- Generates:
  - facilities (clustered by region)
  - risk_scores (distance-to-zone based, 0-10 scale + risk_level)
  - flood_history (monthly counts with seasonality + region/facility risk + noise)
  - forecasts (naive placeholders; train/eval script should overwrite with model outputs)

Config knobs (env vars):
- N_FACILITIES (default 200)
- N_REGIONS (default 10)
- N_MONTHS_HISTORY (default 36)
- N_MONTHS_FORECAST (default 6)
- TEST_MONTHS (default 6)  # used by training script; stored here for consistency
- SEED (default 42)
"""

from __future__ import annotations

import math
import os
import random
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from typing import List, Tuple


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except Exception:
        return default


def _month_add(dt: datetime, months: int) -> datetime:
    # First day of month with month offset
    y = dt.year + ((dt.month - 1 + months) // 12)
    m = ((dt.month - 1 + months) % 12) + 1
    return datetime(y, m, 1)


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dl / 2) ** 2
    return 2 * R * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def _sigmoid(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-z))


@dataclass(frozen=True)
class RegionDef:
    slug: str
    name: str
    country: str
    center: Tuple[float, float]  # (lat, lng)
    zone_center: Tuple[float, float]  # (lat, lng)
    base_logit: float  # baseline risk (logit space) to target pos_rate 0.10-0.40 overall


FACILITY_TYPES = ["manufacturing", "warehouse", "distribution", "processing", "port", "supply"]


def build_regions(n_regions: int, rng: random.Random) -> List[RegionDef]:
    # Include known slugs to keep UI region selector meaningful.
    fixed = [
        ("houston", "Houston, TX", "USA", (29.7604, -95.3698), (29.6104, -95.2698), -1.0),
        ("miami", "Miami, FL", "USA", (25.7617, -80.1918), (25.7617, -80.1918), -1.2),
        ("gujarat", "Gujarat, India", "India", (23.0225, 72.5714), (23.0225, 72.5714), -1.1),
        ("north-america", "North America", "USA", (37.0902, -95.7129), (29.6104, -95.2698), -1.3),
        ("europe", "Europe", "Netherlands", (52.3676, 4.9041), (52.3000, 4.9000), -1.5),
        ("asia-pacific", "Asia Pacific", "Japan", (35.6762, 139.6503), (35.6500, 139.7000), -1.4),
    ]

    regions: List[RegionDef] = []
    for slug, name, country, center, zone, base in fixed[: max(1, min(len(fixed), n_regions))]:
        # Add slight randomness per run (but stable-ish)
        base_logit = base + rng.uniform(-0.3, 0.3)
        regions.append(RegionDef(slug, name, country, center, zone, base_logit))

    # Fill remaining with synthetic clusters around plausible lat/lng ranges
    while len(regions) < n_regions:
        idx = len(regions) + 1
        slug = f"region-{idx:02d}"
        name = f"Region {idx:02d}"
        country = "N/A"
        lat = rng.uniform(-35.0, 60.0)
        lng = rng.uniform(-160.0, 160.0)
        # flood-zone center slightly offset from the region center
        zone_lat = lat + rng.uniform(-0.15, 0.15)
        zone_lng = lng + rng.uniform(-0.15, 0.15)
        # Base logit centered around ~0.20 positive rate, with spread
        base_logit = rng.gauss(-1.4, 0.6)
        regions.append(RegionDef(slug, name, country, (lat, lng), (zone_lat, zone_lng), base_logit))

    return regions


def sample_facility_coord(region: RegionDef, rng: random.Random) -> Tuple[float, float, float]:
    # Mixture: most facilities near the region center, some farther out, to vary distances.
    lat0, lng0 = region.center
    near = rng.random() < 0.75
    std = 0.12 if near else 0.45  # degrees
    lat = lat0 + rng.gauss(0, std)
    lng = lng0 + rng.gauss(0, std * max(0.2, math.cos(math.radians(lat0))))
    # Distance to zone center (km) used as a latent risk factor
    zlat, zlng = region.zone_center
    dist_km = _haversine_km(lat, lng, zlat, zlng)
    return lat, lng, dist_km


def seasonality_logit(month: int) -> float:
    # Simple global seasonality: higher in Aug–Oct (hurricane-ish), lower in Feb–Apr
    # Values are logits added to baseline; keep modest to maintain 0.10–0.40 range overall.
    bump = {
        8: 0.55,
        9: 0.70,
        10: 0.55,
        6: 0.15,
        7: 0.25,
        11: 0.10,
        2: -0.20,
        3: -0.25,
        4: -0.15,
    }.get(month, 0.0)
    return float(bump)


def flood_count_from_prob(p: float, rng: random.Random) -> int:
    # Sample flood event (binary), then sample count conditional on event.
    # Keep counts small-ish but not degenerate.
    if rng.random() >= p:
        return 0
    # Conditional count: 1..K, heavier tail for higher p
    lam = 0.8 + 3.0 * p
    # Poisson-like via exponential inter-arrival approximation
    # (avoid numpy dependency here)
    k = 0
    L = math.exp(-lam)
    prod = 1.0
    while prod > L and k < 12:
        k += 1
        prod *= rng.random()
    return max(1, k)


def seed_sqlite(db_path: str = "flood_dashboard.db") -> None:
    rng = random.Random(_env_int("SEED", 42))
    n_facilities = _env_int("N_FACILITIES", 200)
    n_regions = _env_int("N_REGIONS", 10)
    n_months_hist = _env_int("N_MONTHS_HISTORY", 36)
    n_months_fcst = _env_int("N_MONTHS_FORECAST", 6)

    regions = build_regions(n_regions, rng)

    with sqlite3.connect(db_path) as con:
        cur = con.cursor()

        # Clear existing (idempotent reseed)
        cur.execute("DELETE FROM forecasts")
        cur.execute("DELETE FROM flood_history")
        cur.execute("DELETE FROM risk_scores")
        cur.execute("DELETE FROM facilities")

        # Facilities distributed across regions
        per_region = n_facilities // n_regions
        extra = n_facilities % n_regions

        facilities: List[Tuple[str, str, str, str, str, float, float, float]] = []
        for r_idx, region in enumerate(regions):
            count = per_region + (1 if r_idx < extra else 0)
            for j in range(count):
                fid = f"fac-{region.slug}-{j+1:04d}"
                ftype = rng.choice(FACILITY_TYPES)
                lat, lng, dist_km = sample_facility_coord(region, rng)
                name = f"{region.name} {ftype.title()} Site {j+1}"
                facilities.append((fid, name, ftype, region.slug, region.country, lat, lng, dist_km))

        cur.executemany(
            "INSERT INTO facilities (id, name, type, region, country, lat, lng) VALUES (?, ?, ?, ?, ?, ?, ?)",
            [(fid, name, ftype, reg, country, lat, lng) for (fid, name, ftype, reg, country, lat, lng, _d) in facilities],
        )

        # Risk scores: derive from distance to zone center using the documented formula (0-10).
        now_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        region_by_slug = {r.slug: r for r in regions}
        for fid, _name, _ftype, reg, _country, lat, lng, _dist_km in facilities:
            r = region_by_slug[reg]
            dist_km = _haversine_km(lat, lng, r.zone_center[0], r.zone_center[1])
            dist_m = dist_km * 1000.0
            risk_score = _clamp(10.0 - (dist_m / 5000.0), 0.0, 10.0)
            risk_level = "high" if dist_m <= 10000 else "medium" if dist_m <= 30000 else "low"
            cur.execute(
                "INSERT INTO risk_scores (facility_id, risk_level, risk_score, last_updated) VALUES (?, ?, ?, ?)",
                (fid, risk_level, float(f"{risk_score:.2f}"), now_ts),
            )

        # Flood history: monthly values with region base risk + facility risk + seasonality + noise.
        start = _month_add(datetime.now(), -(n_months_hist - 1))
        month_starts = [_month_add(start, i) for i in range(n_months_hist)]

        for fid, _name, _ftype, reg, _country, lat, lng, _dist_km in facilities:
            r = region_by_slug[reg]
            # Facility-specific risk (logit) tied to proximity + random effect.
            dist_km = _haversine_km(lat, lng, r.zone_center[0], r.zone_center[1])
            # closer => higher logit; scale chosen to keep overall pos rate reasonable
            fac_logit = rng.gauss(0.0, 0.6) + _clamp(1.2 - (dist_km / 35.0), -0.8, 1.2)
            for dt in month_starts:
                m = dt.month
                z = r.base_logit + fac_logit + seasonality_logit(m) + rng.gauss(0.0, 0.25)
                p = _clamp(_sigmoid(z), 0.01, 0.90)
                cnt = flood_count_from_prob(p, rng)
                cur.execute(
                    "INSERT INTO flood_history (facility_id, date, flood_count) VALUES (?, ?, ?)",
                    (fid, dt.strftime("%Y-%m-%d"), int(cnt)),
                )

        # Forecast placeholders (naive): keep table non-empty for UI; train/eval overwrites.
        rmse0, mae0 = 0.15, 0.11
        last_hist = month_starts[-1]
        future = [_month_add(last_hist, i + 1) for i in range(n_months_fcst)]
        for fid, _name, _ftype, reg, _country, lat, lng, _dist_km in facilities:
            r = region_by_slug[reg]
            dist_km = _haversine_km(lat, lng, r.zone_center[0], r.zone_center[1])
            fac_logit = rng.gauss(0.0, 0.4) + _clamp(1.0 - (dist_km / 40.0), -0.7, 1.0)
            for dt in future:
                z = r.base_logit + fac_logit + seasonality_logit(dt.month) + rng.gauss(0.0, 0.15)
                p = _clamp(_sigmoid(z), 0.01, 0.90)
                cur.execute(
                    "INSERT INTO forecasts (facility_id, date, likelihood, rmse, mae) VALUES (?, ?, ?, ?, ?)",
                    (fid, dt.strftime("%Y-%m-%d"), float(f"{p:.4f}"), rmse0, mae0),
                )

        con.commit()


if __name__ == "__main__":
    seed_sqlite(os.getenv("SQLITE_DB_PATH", "flood_dashboard.db"))


