#!/usr/bin/env python3
"""
Simple Flood Zones Script

Creates mock flood zones and calculates risk scores for testing purposes.
"""

import argparse
import logging
import os
import math
from utils import pg_conn, setup_logging

def create_tables_if_not_exist():
    """Create necessary tables if they don't exist"""
    logging.info("Ensuring database tables exist")
    
    conn = pg_conn()
    cur = conn.cursor()
    
    # SQLite - simple tables without geometry
    cur.execute("""
        CREATE TABLE IF NOT EXISTS flood_zones (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            region TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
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
    
    cur.execute("""
        CREATE TABLE IF NOT EXISTS risk_scores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            facility_id TEXT NOT NULL,
            risk_level TEXT NOT NULL,
            risk_score REAL NOT NULL,
            last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(facility_id)
        )
    """)
    
    conn.commit()
    logging.info("Database tables ensured")

def store_flood_zones(region_name):
    """Store mock flood zones in the database"""
    logging.info(f"Storing mock flood zones for {region_name}")
    
    conn = pg_conn()
    cur = conn.cursor()
    
    # Delete existing flood zones for this region
    cur.execute("DELETE FROM flood_zones WHERE region = ?", (region_name,))
    
    # Insert mock flood zone
    cur.execute("INSERT INTO flood_zones (name, region) VALUES (?, ?)", 
               ('Mock Flood Zone', region_name))
    
    conn.commit()
    logging.info(f"Inserted mock flood zone for {region_name}")

def calculate_risk_scores(region_name):
    """Calculate proximity-based risk scores for facilities in the region"""
    logging.info(f"Calculating risk scores for {region_name}")
    
    conn = pg_conn()
    cur = conn.cursor()
    
    # Get facilities in the region
    cur.execute("SELECT id, lat, lng FROM facilities WHERE region = ?", (region_name,))
    facilities = cur.fetchall()
    
    if not facilities:
        logging.warning(f"No facilities found for region {region_name}")
        return
    
    # Mock flood zone center (near Houston Ship Channel)
    flood_zone_lat, flood_zone_lng = 29.6104, -95.2698
    
    for facility_id, lat, lng in facilities:
        # Calculate simple distance (rough approximation)
        lat_diff = abs(lat - flood_zone_lat)
        lng_diff = abs(lng - flood_zone_lng)
        # Rough distance in meters (1 degree ≈ 111,000 meters)
        dist_m = math.sqrt(lat_diff**2 + lng_diff**2) * 111000
        
        # Calculate risk score
        risk_score = max(0, min(10, 10 - (dist_m / 5000.0)))
        
        # Determine risk level
        if dist_m <= 10000:
            risk_level = 'high'
        elif dist_m <= 30000:
            risk_level = 'medium'
        else:
            risk_level = 'low'
        
        # Insert or update risk score
        cur.execute("""
            INSERT OR REPLACE INTO risk_scores (facility_id, risk_score, risk_level, last_updated)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
        """, (facility_id, risk_score, risk_level))
        
        logging.info(f"Facility {facility_id}: distance={dist_m:.0f}m, score={risk_score:.2f}, level={risk_level}")
    
    # Get summary statistics
    cur.execute("""
        SELECT risk_level, COUNT(*) as count
        FROM risk_scores rs
        JOIN facilities f ON rs.facility_id = f.id
        WHERE f.region = ?
        GROUP BY risk_level
        ORDER BY risk_level
    """, (region_name,))
    results = cur.fetchall()
    
    logging.info(f"Risk score summary for {region_name}:")
    for risk_level, count in results:
        logging.info(f"  {risk_level}: {count} facilities")
    
    conn.commit()

def main():
    parser = argparse.ArgumentParser(description='Create mock flood zones and calculate risk scores')
    parser.add_argument('--region', required=True, help='Region slug (e.g., houston, miami)')
    
    args = parser.parse_args()
    
    # Setup logging
    setup_logging()
    
    logging.info(f"Processing region: {args.region}")
    
    try:
        # Create tables if they don't exist
        create_tables_if_not_exist()
        
        # Store mock flood zones
        store_flood_zones(args.region)
        
        # Calculate risk scores
        calculate_risk_scores(args.region)
        
        logging.info(f"Successfully processed flood zones for {args.region}")
        return 0
        
    except Exception as e:
        logging.error(f"Error processing flood zones: {e}")
        return 1

if __name__ == "__main__":
    exit(main())
