#!/usr/bin/env python3
"""
Calculate realistic risk scores based on actual geographic proximity to flood zones.
Uses real water body locations for each region.
"""

import sqlite3
import math
from datetime import datetime

# Real flood zone centers (major water bodies) for each region
FLOOD_ZONES = {
    "houston": {
        "center": (29.6104, -95.2698),  # Houston Ship Channel
        "name": "Houston Ship Channel & Buffalo Bayou"
    },
    "miami": {
        "center": (25.7617, -80.1918),  # Miami River / Biscayne Bay
        "name": "Miami River & Biscayne Bay"
    },
    "gujarat": {
        "center": (23.0225, 72.5714),  # Sabarmati River, Ahmedabad
        "name": "Sabarmati River Basin"
    },
    "north-america": {
        "center": (29.6104, -95.2698),  # Use Houston as default
        "name": "Gulf Coast Waterways"
    }
}

def haversine_meters(lat1, lon1, lat2, lon2):
    """Calculate distance between two points in meters"""
    R = 6371000.0  # Earth radius in meters
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c

def calculate_risk_score(distance_m):
    """
    Calculate risk score based on distance to flood zone.
    Formula: max(0, min(10, 10 - (distance_m / 5000.0)))
    - Closer = higher risk
    - 0m = 10.0 (maximum risk)
    - 50km = 0.0 (minimum risk)
    """
    risk_score = max(0.0, min(10.0, 10.0 - (distance_m / 5000.0)))
    return round(risk_score, 2)

def get_risk_level(distance_m):
    """Classify risk level based on distance"""
    if distance_m <= 10000:  # Within 10km
        return "high"
    elif distance_m <= 30000:  # Within 30km
        return "medium"
    else:  # Beyond 30km
        return "low"

def calculate_realistic_risks():
    conn = sqlite3.connect('flood_dashboard.db')
    cursor = conn.cursor()
    
    print("🌊 Calculating realistic risk scores based on geographic proximity...")
    print("=" * 60)
    
    # Process each region
    for region_slug, flood_zone in FLOOD_ZONES.items():
        print(f"\n📍 Region: {region_slug.upper()}")
        print(f"   Flood Zone: {flood_zone['name']}")
        print(f"   Center: {flood_zone['center'][0]:.4f}, {flood_zone['center'][1]:.4f}")
        
        # Get all facilities in this region
        cursor.execute("SELECT id, name, lat, lng FROM facilities WHERE region = ?", (region_slug,))
        facilities = cursor.fetchall()
        
        if not facilities:
            print(f"   ⚠️  No facilities found for {region_slug}")
            continue
        
        flood_lat, flood_lng = flood_zone['center']
        risk_distribution = {"high": 0, "medium": 0, "low": 0}
        
        for facility_id, name, lat, lng in facilities:
            # Calculate distance to flood zone
            distance_m = haversine_meters(lat, lng, flood_lat, flood_lng)
            
            # Calculate risk score
            risk_score = calculate_risk_score(distance_m)
            risk_level = get_risk_level(distance_m)
            
            # Update distribution
            risk_distribution[risk_level] += 1
            
            # Update database
            cursor.execute("""
                INSERT OR REPLACE INTO risk_scores 
                (facility_id, risk_level, risk_score, last_updated)
                VALUES (?, ?, ?, ?)
            """, (facility_id, risk_level, risk_score, datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
            
            print(f"   ✅ {name[:40]:<40} | {distance_m/1000:>6.1f}km | Score: {risk_score:>5.2f} | {risk_level.upper()}")
        
        print(f"\n   📊 Risk Distribution:")
        print(f"      High:   {risk_distribution['high']} facilities")
        print(f"      Medium: {risk_distribution['medium']} facilities")
        print(f"      Low:    {risk_distribution['low']} facilities")
    
    conn.commit()
    
    # Overall summary
    print("\n" + "=" * 60)
    print("📈 Overall Summary:")
    cursor.execute("""
        SELECT risk_level, COUNT(*) as count
        FROM risk_scores
        GROUP BY risk_level
        ORDER BY risk_level
    """)
    for risk_level, count in cursor.fetchall():
        print(f"   {risk_level.upper():<8}: {count} facilities")
    
    conn.close()
    print("\n✅ Risk scores calculated successfully!")

if __name__ == '__main__':
    calculate_realistic_risks()




