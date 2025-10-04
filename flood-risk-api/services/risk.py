import math
from typing import List, Tuple
from shapely.geometry import Polygon
from shapely import wkt as _wkt

from ..main import conn, get_db_type
from .zones import get_or_build_zone


def _haversine_m(lat1, lon1, lat2, lon2):
    R = 6371000.0
    from math import radians, sin, cos, atan2, sqrt
    phi1, phi2 = radians(lat1), radians(lat2)
    dphi = radians(lat2 - lat1)
    dl = radians(lon2 - lon1)
    a = sin(dphi/2)**2 + cos(phi1)*cos(phi2)*sin(dl/2)**2
    return 2*R*atan2(sqrt(a), sqrt(1-a))


def _sample_vertices(geom: Polygon, step: int = 1) -> List[Tuple[float, float]]:
    coords = list(geom.exterior.coords)
    return [coords[i] for i in range(0, len(coords), max(1, step))]


def recompute_risk_for_region(region: str):
    db = get_db_type()
    # Load ports/facilities in region
    with conn() as c:
        cur = c.cursor()
        if db == 'sqlite':
            cur.execute("SELECT id, lat, lng FROM facilities WHERE region=?", (region,))
            facs = cur.fetchall()
        else:
            cur.execute("SELECT id, lat, lng FROM facilities WHERE region=%s", (region,))
            facs = cur.fetchall()

    if not facs:
        return 0

    # Use first facility as anchor for bbox center
    _, alat, alng = facs[0]
    zone = get_or_build_zone(region, float(alat), float(alng))
    if zone is None:
        return 0

    updated = 0
    if db == 'sqlite':
        vertices = _sample_vertices(zone)
        with conn() as c:
            cur = c.cursor()
            for fid, lat, lng in facs:
                mind = min(_haversine_m(lat, lng, y, x) for x, y in vertices)
                score01 = max(0.0, min(1.0, 1.0 - (mind / 50000.0)))
                level = 'high' if mind <= 10000 else 'medium' if mind <= 30000 else 'low'
                cur.execute("""
                  INSERT OR REPLACE INTO risk_scores (facility_id, risk_score, risk_level, last_updated)
                  VALUES (?, ?, ?, CURRENT_TIMESTAMP)
                """, (fid, round(score01, 2), level))
                updated += 1
            c.commit()
    else:
        # Store zone geometry temporarily to compute distances via ST_Distance
        from psycopg.rows import tuple_row
        with conn() as c:
            cur = c.cursor(row_factory=tuple_row)
            cur.execute("DELETE FROM flood_zones WHERE region=%s", (region,))
            cur.execute("INSERT INTO flood_zones (name, region, geom) VALUES (%s,%s, ST_GeomFromText(%s,4326))",
                        ('OSM Buffered Water', region, zone.wkt))
            cur.execute("""
              WITH nearest AS (
                SELECT f.id as facility_id,
                       MIN(ST_Distance(ST_Transform(f.geom,3857), ST_Transform(z.geom,3857))) AS dist_m
                FROM facilities f JOIN flood_zones z ON z.region=f.region
                WHERE f.region=%s GROUP BY f.id
              )
              INSERT INTO risk_scores (facility_id, risk_score, risk_level, last_updated)
              SELECT n.facility_id,
                     ROUND(GREATEST(0, LEAST(1, 1 - (n.dist_m/50000.0)))::numeric,2),
                     CASE WHEN n.dist_m<=10000 THEN 'high' WHEN n.dist_m<=30000 THEN 'medium' ELSE 'low' END,
                     NOW()
              FROM nearest n
              ON CONFLICT (facility_id) DO UPDATE SET
                risk_score = excluded.risk_score,
                risk_level = excluded.risk_level,
                last_updated = excluded.last_updated
            """, (region,))
            updated = cur.rowcount or 0
    return updated





