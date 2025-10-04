#!/usr/bin/env python3
"""
JRC GSW Hero Region Ingest

Reads a GeoJSON polygon exported from GEE JRC Global Surface Water (Occurrence >= 50%),
unions/simplifies it, stores to flood_zones for the region, and recomputes risk.
"""

import argparse
import logging
import geopandas as gpd
from shapely.ops import unary_union
from sqlalchemy import text

from utils import load_env, get_engine, is_sqlite, setup_logging
from osm_flood_zones import store_flood_zones, calculate_risk_scores


def main():
    parser = argparse.ArgumentParser(description='Ingest JRC GSW GeoJSON for a hero region')
    parser.add_argument('--region', required=True, help='Region slug (e.g., gujarat)')
    parser.add_argument('--file', required=True, help='Path to GeoJSON file (e.g., data/flood_zones.<region>.geojson)')

    args = parser.parse_args()

    setup_logging()
    load_env()
    engine = get_engine()

    logging.info(f"Reading JRC GeoJSON: {args.file}")
    gdf = gpd.read_file(args.file)
    if gdf.empty:
        logging.error("GeoJSON is empty")
        return 1

    # Ensure CRS and union to one geometry, simplify ~50m (in metric CRS then back)
    gdf = gdf.to_crs(3857)
    unioned = unary_union(gdf.geometry)
    simplified = unioned.simplify(50)
    out_gdf = gpd.GeoDataFrame(geometry=[simplified], crs=3857).to_crs(4326)

    # Store to flood_zones with proper name
    if not is_sqlite(engine):
        out_gdf = out_gdf.assign(name='JRC GSW', region=args.region)
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM flood_zones WHERE region = :r"), {"r": args.region})
        out_gdf.to_postgis('flood_zones', engine, if_exists='append', index=False)
    else:
        geom = out_gdf.iloc[0].geometry
        wkt = geom.wkt
        with engine.begin() as conn:
            conn.execute(text("CREATE TABLE IF NOT EXISTS flood_zones (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, region TEXT, geom_wkt TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"))
            conn.execute(text("DELETE FROM flood_zones WHERE region = :r"), {"r": args.region})
            conn.execute(text("INSERT INTO flood_zones (name, region, geom_wkt) VALUES (:n,:r,:w)"), {"n": 'JRC GSW', "r": args.region, "w": wkt})

    logging.info(f"Stored JRC GSW flood zone for {args.region}")

    # Recompute risk
    calculate_risk_scores(engine, args.region)
    logging.info("Risk recomputation complete")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())




