#!/usr/bin/env python3
"""
Facilities Ingestion Script

Reads facilities from GeoJSON files and inserts/updates them in the database.
"""

import argparse
import logging
import json
import os
import geopandas as gpd
from shapely.geometry import Point
from utils import pg_conn, setup_logging

def read_geojson_facilities(file_path):
    """Read facilities from GeoJSON file"""
    try:
        gdf = gpd.read_file(file_path)
        logging.info(f"Read {len(gdf)} facilities from {file_path}")
        return gdf
    except Exception as e:
        logging.error(f"Error reading GeoJSON file {file_path}: {e}")
        return None

def create_facilities_table():
    """Create facilities table if it doesn't exist"""
    conn = pg_conn()
    cur = conn.cursor()
    
    # Check if we're using PostgreSQL or SQLite
    database_url = os.getenv("DATABASE_URL")
    if database_url and database_url.startswith('postgresql://'):
        # PostgreSQL with PostGIS
        cur.execute("""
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
        """)
    else:
        # SQLite - simple table without geometry
        cur.execute("""
            CREATE TABLE IF NOT EXISTS facilities (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                type TEXT NOT NULL,
                region TEXT NOT NULL,
                country TEXT NOT NULL,
                lat REAL NOT NULL,
                lng REAL NOT NULL
            )
        """)
    
    conn.commit()
    logging.info("Facilities table ensured")

def insert_facilities(gdf, region_name):
    """Insert or update facilities in the database"""
    if gdf is None or gdf.empty:
        logging.warning(f"No facilities to insert for {region_name}")
        return
    
    logging.info(f"Inserting/updating {len(gdf)} facilities for {region_name}")
    
    conn = pg_conn()
    cur = conn.cursor()
    
    for idx, row in gdf.iterrows():
        # Extract coordinates from geometry
        if hasattr(row.geometry, 'x') and hasattr(row.geometry, 'y'):
            lng, lat = row.geometry.x, row.geometry.y
        else:
            # Try to get centroid if it's not a point
            centroid = row.geometry.centroid
            lng, lat = centroid.x, centroid.y
        
        # Extract facility data
        facility_id = row.get('id', f"{region_name}-{idx}")
        name = row.get('name', f"Facility {idx}")
        facility_type = row.get('type', 'unknown')
        country = row.get('country', 'Unknown')
        
        # Check if we're using PostgreSQL or SQLite
        database_url = os.getenv("DATABASE_URL")
        if database_url and database_url.startswith('postgresql://'):
            # PostgreSQL with PostGIS
            upsert_sql = """
            INSERT INTO facilities (id, name, type, region, country, lat, lng, geom)
            VALUES (%s, %s, %s, %s, %s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326))
            ON CONFLICT (id) DO UPDATE
            SET name = EXCLUDED.name,
                type = EXCLUDED.type,
                region = EXCLUDED.region,
                country = EXCLUDED.country,
                lat = EXCLUDED.lat,
                lng = EXCLUDED.lng,
                geom = EXCLUDED.geom;
            """
            cur.execute(upsert_sql, (
                facility_id, name, facility_type, region_name, country,
                lat, lng, lng, lat
            ))
        else:
            # SQLite - simple insert/update without geometry
            upsert_sql = """
            INSERT OR REPLACE INTO facilities (id, name, type, region, country, lat, lng)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """
            cur.execute(upsert_sql, (
                facility_id, name, facility_type, region_name, country,
                lat, lng
            ))
    
    conn.commit()
    logging.info(f"Successfully inserted/updated {len(gdf)} facilities for {region_name}")

def main():
    parser = argparse.ArgumentParser(description='Ingest facilities from GeoJSON file')
    parser.add_argument('--region', required=True, help='Region slug (e.g., houston, miami)')
    parser.add_argument('--file', required=True, help='Path to GeoJSON file')
    
    args = parser.parse_args()
    
    # Setup logging
    setup_logging()
    
    logging.info(f"Ingesting facilities for region: {args.region}")
    logging.info(f"GeoJSON file: {args.file}")
    
    try:
        # Create facilities table if it doesn't exist
        create_facilities_table()
        
        # Read GeoJSON file
        gdf = read_geojson_facilities(args.file)
        
        if gdf is not None:
            # Insert facilities
            insert_facilities(gdf, args.region)
            logging.info(f"Successfully ingested facilities for {args.region}")
        else:
            logging.error(f"Failed to read facilities from {args.file}")
            return 1
            
        return 0
        
    except Exception as e:
        logging.error(f"Error ingesting facilities: {e}")
        return 1

if __name__ == "__main__":
    exit(main())
