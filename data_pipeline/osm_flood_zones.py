#!/usr/bin/env python3
"""
OSM Flood Zones Ingestion Script

Downloads rivers, streams, and water bodies from OpenStreetMap for a given region,
applies buffers, and stores as flood zones in the database.
"""

import argparse
import logging
import os
import osmnx as ox
import geopandas as gpd
from shapely.geometry import MultiPolygon, Polygon
from shapely.ops import unary_union
from sqlalchemy import text
from utils import (
    load_env,
    get_engine,
    is_sqlite,
    bbox_to_polygon,
    ensure_postgis_enabled,
    setup_logging,
    haversine_meters,
)

def download_osm_water_features(bbox_polygon, region_name):
    """Download water features from OSM within the bounding box"""
    logging.info(f"Downloading OSM water features for {region_name}")
    
    # Download rivers and streams (linear features)
    rivers_query = """
    [out:json][timeout:25];
    (
      way["waterway"="river"](area:3600000000);
      way["waterway"="stream"](area:3600000000);
    );
    out body;
    >;
    out skel qt;
    """
    
    # Download water polygons
    water_query = """
    [out:json][timeout:25];
    (
      way["natural"="water"](area:3600000000);
      way["water"="river"](area:3600000000);
      way["water"="reservoir"](area:3600000000);
      way["water"="lake"](area:3600000000);
      way["natural"="wetland"](area:3600000000);
    );
    out body;
    >;
    out skel qt;
    """
    
    # Get the bounding box coordinates
    min_lon, min_lat, max_lon, max_lat = bbox_polygon.bounds
    
    # Download features using osmnx
    try:
        # Download rivers and streams (osmnx v2) - positional args
        rivers_gdf = ox.features_from_bbox(
            max_lat, min_lat, max_lon, min_lon,
            tags={'waterway': ['river', 'stream', 'canal']}
        )
        
        # Download water polygons (osmnx v2) - positional args
        water_gdf = ox.features_from_bbox(
            max_lat, min_lat, max_lon, min_lon,
            tags={'natural': ['water', 'wetland'], 'water': ['river', 'reservoir', 'lake']}
        )
        
        logging.info(f"Downloaded {len(rivers_gdf)} river/stream features")
        logging.info(f"Downloaded {len(water_gdf)} water polygon features")
        
        return rivers_gdf, water_gdf
        
    except Exception as e:
        logging.error(f"Error downloading OSM features: {e}")
        # Return empty GeoDataFrames if download fails
        return gpd.GeoDataFrame(), gpd.GeoDataFrame()

def process_water_features(rivers_gdf, water_gdf, region_name):
    """Process water features: project, buffer, union, and simplify"""
    logging.info(f"Processing water features for {region_name}")
    
    # Combine all features
    all_features = []
    
    # Add rivers and streams with 1000m buffer
    if not rivers_gdf.empty:
        rivers_gdf = rivers_gdf.to_crs(epsg=3857)  # Web Mercator for accurate buffering
        rivers_buffered = rivers_gdf.geometry.buffer(1000)  # 1000m buffer
        all_features.extend(rivers_buffered.tolist())
        logging.info(f"Added {len(rivers_buffered)} buffered river/stream features")
    
    # Add water polygons with 500m buffer
    if not water_gdf.empty:
        water_gdf = water_gdf.to_crs(epsg=3857)  # Web Mercator for accurate buffering
        water_buffered = water_gdf.geometry.buffer(500)  # 500m buffer
        all_features.extend(water_buffered.tolist())
        logging.info(f"Added {len(water_buffered)} buffered water polygon features")
    
    if not all_features:
        logging.warning("No water features found")
        return None
    
    # Union all features into a single MultiPolygon
    logging.info("Unifying all water features...")
    unioned = unary_union(all_features)
    
    # Simplify geometry (tolerance ~50m in Web Mercator)
    simplified = unioned.simplify(50)
    
    # Convert back to WGS84 (EPSG:4326)
    simplified_wgs84 = gpd.GeoDataFrame(geometry=[simplified], crs=3857).to_crs(4326)
    
    # Calculate area in km²
    area_km2 = simplified.area / 1_000_000  # Convert m² to km²
    logging.info(f"Unified flood zone area: {area_km2:.2f} km²")
    
    return simplified_wgs84

def store_flood_zones(engine, flood_zone_gdf, region_name):
    """Store flood zones in the database"""
    logging.info(f"Storing flood zones for {region_name}")
    
    if flood_zone_gdf is None or flood_zone_gdf.empty:
        logging.warning("No flood zone data to insert for %s", region_name)
        return
    if not is_sqlite(engine):
        # Delete existing flood zones for this region
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM flood_zones WHERE region = :r"), {"r": region_name})
        # Add metadata columns and write
        gdf = flood_zone_gdf.copy()
        gdf['name'] = 'OSM Buffered Water'
        gdf['region'] = region_name
        gdf.to_postgis('flood_zones', engine, if_exists='append', index=False)
        logging.info("Inserted flood zone for %s", region_name)
    else:
        # SQLite - create a simple flood zone entry
        geom = flood_zone_gdf.iloc[0].geometry
        wkt = geom.wkt
        with engine.begin() as conn:
            conn.execute(text("CREATE TABLE IF NOT EXISTS flood_zones (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, region TEXT, geom_wkt TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"))
            conn.execute(text("DELETE FROM flood_zones WHERE region = :r"), {"r": region_name})
            conn.execute(text("INSERT INTO flood_zones (name, region, geom_wkt) VALUES (:n,:r,:w)"), {"n": 'OSM Buffered Water', "r": region_name, "w": wkt})
        logging.info("Inserted flood zone WKT for %s", region_name)

def _sample_polygon_vertices(geom: Polygon, step: int = 1):
    coords = list(geom.exterior.coords)
    return [coords[i] for i in range(0, len(coords), max(1, step))]


def calculate_risk_scores(engine, region_name):
    """Calculate proximity-based risk scores for facilities in the region"""
    logging.info(f"Calculating risk scores for {region_name}")
    
    if not is_sqlite(engine):
        # PostgreSQL with PostGIS spatial functions
        risk_sql = """
        WITH nearest AS (
          SELECT f.id as facility_id,
                 MIN(ST_Distance(ST_Transform(f.geom, 3857), ST_Transform(z.geom, 3857))) as dist_m
          FROM facilities f
          JOIN flood_zones z ON z.region = f.region
          WHERE f.region = :region
          GROUP BY f.id
        )
        INSERT INTO risk_scores (facility_id, risk_score, risk_level, last_updated)
        SELECT n.facility_id,
               ROUND(GREATEST(0, LEAST(1, 1 - (n.dist_m / 50000.0)))::numeric, 2) as risk_score,
               CASE
                 WHEN n.dist_m <= 10000 THEN 'high'
                 WHEN n.dist_m <= 30000 THEN 'medium'
                 ELSE 'low'
               END as risk_level,
               NOW()
        FROM nearest n
        ON CONFLICT (facility_id) DO UPDATE
        SET risk_score = EXCLUDED.risk_score,
            risk_level = EXCLUDED.risk_level,
            last_updated = EXCLUDED.last_updated;
        """
        with engine.begin() as conn:
            conn.execute(text(risk_sql), {"region": region_name})
        
        # Get summary statistics
        summary_sql = """
        SELECT risk_level, COUNT(*) as count
        FROM risk_scores rs
        JOIN facilities f ON rs.facility_id = f.id
        WHERE f.region = :region
        GROUP BY risk_level
        ORDER BY risk_level;
        """
        with engine.begin() as conn:
            results = list(conn.execute(text(summary_sql), {"region": region_name}))
        
        logging.info(f"Risk score summary for {region_name}:")
        for risk_level, count in results:
            logging.info(f"  {risk_level}: {count} facilities")
    else:
        # SQLite: compute min haversine distance to polygon vertices
        from shapely import wkt as _wkt
        with engine.begin() as conn:
            conn.execute(text("CREATE TABLE IF NOT EXISTS flood_zones (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, region TEXT, geom_wkt TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"))
            row = conn.execute(text("SELECT geom_wkt FROM flood_zones WHERE region = :r LIMIT 1"), {"r": region_name}).fetchone()
            if not row or not row[0]:
                logging.warning("No flood zone geometry found for region %s", region_name)
                return
            poly = _wkt.loads(row[0])
            vertices = _sample_polygon_vertices(poly)
            facs = list(conn.execute(text("SELECT id, lat, lng FROM facilities WHERE region = :r"), {"r": region_name}))
            for facility_id, lat, lng in facs:
                min_d = min(haversine_meters(lat, lng, y, x) for x, y in vertices)
                score01 = max(0.0, min(1.0, 1.0 - (min_d / 50000.0)))
                risk_score = round(score01, 2)
                if min_d <= 10000:
                    risk_level = 'high'
                elif min_d <= 30000:
                    risk_level = 'medium'
                else:
                    risk_level = 'low'
                conn.execute(text("""
                    INSERT INTO risk_scores (facility_id, risk_score, risk_level, last_updated)
                    VALUES (:f, :s, :l, CURRENT_TIMESTAMP)
                    ON CONFLICT(facility_id) DO UPDATE SET
                        risk_score=excluded.risk_score,
                        risk_level=excluded.risk_level,
                        last_updated=excluded.last_updated
                """), {"f": facility_id, "s": risk_score, "l": risk_level})
            results = list(conn.execute(text("""
                SELECT risk_level, COUNT(*) as count
                FROM risk_scores rs
                JOIN facilities f ON rs.facility_id = f.id
                WHERE f.region = :r
                GROUP BY risk_level
                ORDER BY risk_level
            """), {"r": region_name}))
        
        logging.info(f"Risk score summary for {region_name}:")
        for risk_level, count in results:
            logging.info(f"  {risk_level}: {count} facilities")
    
    conn.commit()

def create_tables_if_not_exist(engine):
    """Create necessary tables if they don't exist"""
    logging.info("Ensuring database tables exist")
    
    if not is_sqlite(engine):
        # PostgreSQL with PostGIS
        with engine.begin() as conn:
            conn.execute(text("""
            CREATE TABLE IF NOT EXISTS flood_zones (
                id SERIAL PRIMARY KEY,
                name TEXT NOT NULL,
                region TEXT NOT NULL,
                geom GEOMETRY(MULTIPOLYGON, 4326),
                created_at TIMESTAMP DEFAULT NOW()
            )
            """))
            # Create spatial index
            conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_flood_zones_geom 
            ON flood_zones USING GIST (geom)
            """))
            # Create facilities table with geometry
            conn.execute(text("""
            CREATE TABLE IF NOT EXISTS facilities (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                type TEXT NOT NULL,
                region TEXT NOT NULL,
                country TEXT NOT NULL,
                lat REAL NOT NULL,
                lng REAL NOT NULL,
                geom GEOMETRY(POINT, 4326)
            )
            """))
            # Create spatial index for facilities
            conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_facilities_geom 
            ON facilities USING GIST (geom)
            """))
            # Create risk_scores table
            conn.execute(text("""
            CREATE TABLE IF NOT EXISTS risk_scores (
                id SERIAL PRIMARY KEY,
                facility_id TEXT NOT NULL REFERENCES facilities(id),
                risk_level TEXT NOT NULL,
                risk_score REAL NOT NULL,
                last_updated TIMESTAMP DEFAULT NOW(),
                UNIQUE(facility_id)
            )
            """))
    else:
        # SQLite - simple tables without geometry
        with engine.begin() as conn:
            conn.execute(text("""
            CREATE TABLE IF NOT EXISTS flood_zones (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                region TEXT NOT NULL,
                geom_wkt TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """))
            conn.execute(text("""
            CREATE TABLE IF NOT EXISTS facilities (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                type TEXT NOT NULL,
                region TEXT NOT NULL,
                country TEXT NOT NULL,
                lat REAL NOT NULL,
                lng REAL NOT NULL
            )
            """))
            conn.execute(text("""
            CREATE TABLE IF NOT EXISTS risk_scores (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                facility_id TEXT NOT NULL,
                risk_level TEXT NOT NULL,
                risk_score REAL NOT NULL,
                last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(facility_id)
            )
            """))
    logging.info("Database tables ensured")

def main():
    parser = argparse.ArgumentParser(description='Download and process OSM flood zones')
    parser.add_argument('--region', required=True, help='Region slug (e.g., houston, miami)')
    parser.add_argument('--bbox', required=True, help='Bounding box: min_lon,min_lat,max_lon,max_lat')
    
    args = parser.parse_args()
    
    # Setup logging
    setup_logging()
    load_env()
    engine = get_engine()
    
    # Parse bounding box
    try:
        min_lon, min_lat, max_lon, max_lat = map(float, args.bbox.split(','))
        bbox_polygon = bbox_to_polygon(min_lon, min_lat, max_lon, max_lat)
    except ValueError:
        logging.error("Invalid bbox format. Use: min_lon,min_lat,max_lon,max_lat")
        return 1
    
    logging.info(f"Processing region: {args.region}")
    logging.info(f"Bounding box: {min_lon}, {min_lat}, {max_lon}, {max_lat}")
    
    try:
        # Ensure PostGIS is enabled
        ensure_postgis_enabled(engine)
        
        # Create tables if they don't exist
        create_tables_if_not_exist(engine)
        
        # Download OSM features
        rivers_gdf, water_gdf = download_osm_water_features(bbox_polygon, args.region)
        
        # Process features
        flood_zone_gdf = process_water_features(rivers_gdf, water_gdf, args.region)
        
        # Store in database
        store_flood_zones(engine, flood_zone_gdf, args.region)
        
        # Calculate risk scores
        calculate_risk_scores(engine, args.region)
        
        logging.info(f"Successfully processed flood zones for {args.region}")
        return 0
        
    except Exception as e:
        logging.error(f"Error processing flood zones: {e}")
        return 1

if __name__ == "__main__":
    exit(main())
