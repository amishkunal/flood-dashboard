#!/usr/bin/env python3
"""
Add sample facilities and data for multiple regions (Houston, Miami, Gujarat)
"""

import sqlite3
import random
from datetime import datetime, timedelta

# Region definitions with sample facilities
REGIONS = {
    "houston": {
        "name": "Houston, TX",
        "country": "USA",
        "facilities": [
            ("fac-hou-001", "Houston Port Terminal", "port", 29.6104, -95.2698),
            ("fac-hou-002", "Houston Manufacturing Plant", "manufacturing", 29.7604, -95.3698),
            ("fac-hou-003", "Houston Distribution Center", "distribution", 29.9104, -95.4698),
        ]
    },
    "miami": {
        "name": "Miami, FL",
        "country": "USA",
        "facilities": [
            ("fac-mia-001", "Miami Port Terminal", "port", 25.7617, -80.1918),  # Near Miami River
            ("fac-mia-002", "Miami Warehouse", "warehouse", 25.8500, -80.1200),  # Further inland
            ("fac-mia-003", "Miami Processing Facility", "processing", 25.7907, -80.2500),  # West of port
        ]
    },
    "gujarat": {
        "name": "Gujarat, India",
        "country": "India",
        "facilities": [
            ("fac-guj-001", "Ahmedabad Manufacturing", "manufacturing", 23.0225, 72.5714),
            ("fac-guj-002", "Surat Textile Plant", "manufacturing", 21.1702, 72.8311),
            ("fac-guj-003", "Vadodara Distribution Hub", "distribution", 22.3072, 73.1812),
        ]
    }
}

def add_regions():
    conn = sqlite3.connect('flood_dashboard.db')
    cursor = conn.cursor()
    
    print("Adding facilities for multiple regions...")
    
    for region_slug, region_data in REGIONS.items():
        print(f"\n📍 Processing {region_data['name']} ({region_slug})...")
        
        # Insert facilities
        for facility_id, name, facility_type, lat, lng in region_data["facilities"]:
            # Check if facility exists
            cursor.execute("SELECT id FROM facilities WHERE id = ?", (facility_id,))
            if cursor.fetchone():
                print(f"  ⏭️  Facility {facility_id} already exists, skipping...")
                continue
            
            cursor.execute(
                "INSERT INTO facilities (id, name, type, region, country, lat, lng) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (facility_id, name, facility_type, region_slug, region_data["country"], lat, lng)
            )
            print(f"  ✅ Added facility: {name}")
        
        # Get facility IDs for this region
        cursor.execute("SELECT id FROM facilities WHERE region = ?", (region_slug,))
        facility_ids = [row[0] for row in cursor.fetchall()]
        
        # Add risk scores
        print(f"  📊 Adding risk scores...")
        for facility_id in facility_ids:
            # Higher risk for port terminals
            if "Port" in facility_id or "Terminal" in facility_id:
                risk_level = "high"
                risk_score = random.uniform(8.0, 10.0)
            elif "Manufacturing" in facility_id:
                risk_level = "medium"
                risk_score = random.uniform(4.0, 7.0)
            else:
                risk_level = "low"
                risk_score = random.uniform(1.0, 4.0)
            
            cursor.execute(
                "INSERT OR REPLACE INTO risk_scores (facility_id, risk_level, risk_score, last_updated) VALUES (?, ?, ?, ?)",
                (facility_id, risk_level, risk_score, datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
            )
        
        # Add flood history (12 months)
        print(f"  📈 Adding flood history...")
        today = datetime.now()
        for facility_id in facility_ids:
            for i in range(12):
                date = today - timedelta(days=30*(i+1))
                base_count = 2 if "Port" in facility_id or "Terminal" in facility_id else 1
                flood_count = random.randint(0, base_count + 2)
                cursor.execute(
                    "INSERT OR REPLACE INTO flood_history (facility_id, date, flood_count) VALUES (?, ?, ?)",
                    (facility_id, date.strftime('%Y-%m-%d'), flood_count)
                )
        
        # Add forecasts (6 months ahead)
        print(f"  🔮 Adding forecasts...")
        today = datetime.now()
        for facility_id in facility_ids:
            rmse = random.uniform(0.12, 0.18)
            mae = random.uniform(0.08, 0.14)
            
            for i in range(6):
                months_ahead = i + 1
                if today.month == 12:
                    next_month = datetime(today.year + 1, 1, 1)
                else:
                    next_month = datetime(today.year, today.month + 1, 1)
                
                if next_month.month + months_ahead > 12:
                    year = next_month.year + 1
                    month = (next_month.month + months_ahead) % 12
                    if month == 0:
                        month = 12
                        year -= 1
                else:
                    year = next_month.year
                    month = next_month.month + months_ahead
                date = datetime(year, month, 1)
                
                # Higher risk facilities get higher likelihood
                if "Port" in facility_id or "Terminal" in facility_id:
                    likelihood = random.uniform(0.6, 0.9)
                elif "Manufacturing" in facility_id:
                    likelihood = random.uniform(0.3, 0.6)
                else:
                    likelihood = random.uniform(0.1, 0.4)
                
                cursor.execute(
                    "INSERT OR REPLACE INTO forecasts (facility_id, date, likelihood, rmse, mae) VALUES (?, ?, ?, ?, ?)",
                    (facility_id, date.strftime('%Y-%m-%d'), likelihood, rmse, mae)
                )
        
        print(f"  ✅ Completed {region_data['name']}")
    
    conn.commit()
    
    # Summary
    print("\n" + "="*50)
    print("📊 Summary:")
    for region_slug in REGIONS.keys():
        cursor.execute("SELECT COUNT(*) FROM facilities WHERE region = ?", (region_slug,))
        count = cursor.fetchone()[0]
        print(f"  {region_slug}: {count} facilities")
    
    conn.close()
    print("\n✅ All regions added successfully!")

if __name__ == '__main__':
    add_regions()

