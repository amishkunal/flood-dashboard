#!/usr/bin/env python3
"""
Populate flood_history and forecasts tables with sample data for existing facilities
"""

import sqlite3
import random
from datetime import datetime, timedelta

def populate_data():
    conn = sqlite3.connect('flood_dashboard.db')
    cursor = conn.cursor()
    
    # Get all existing facilities
    cursor.execute("SELECT id FROM facilities")
    facility_ids = [row[0] for row in cursor.fetchall()]
    
    if not facility_ids:
        print("No facilities found in database")
        return
    
    print(f"Found {len(facility_ids)} facilities: {facility_ids}")
    
    # Check if data already exists
    cursor.execute("SELECT COUNT(*) FROM flood_history")
    existing_history = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM forecasts")
    existing_forecasts = cursor.fetchone()[0]
    
    if existing_history > 0 or existing_forecasts > 0:
        print("Data already exists. Clearing old data...")
        cursor.execute("DELETE FROM flood_history")
        cursor.execute("DELETE FROM forecasts")
    
    # Insert flood history (12 months of data, going backwards from today)
    print("Inserting flood history data...")
    today = datetime.now()
    for facility_id in facility_ids:
        for i in range(12):
            # Go backwards: i=0 is 1 month ago, i=11 is 12 months ago
            date = today - timedelta(days=30*(i+1))
            # Higher risk facilities get more floods
            base_count = 2 if 'Port' in facility_id or 'Terminal' in facility_id else 1
            flood_count = random.randint(0, base_count + 2)
            cursor.execute(
                "INSERT INTO flood_history (facility_id, date, flood_count) VALUES (?, ?, ?)",
                (facility_id, date.strftime('%Y-%m-%d'), flood_count)
            )
    
    # Insert forecasts (6 months ahead, starting from next month)
    print("Inserting forecast data...")
    today = datetime.now()
    for facility_id in facility_ids:
        # Use consistent RMSE/MAE for each facility
        rmse = random.uniform(0.12, 0.18)
        mae = random.uniform(0.08, 0.14)
        
        for i in range(6):
            # Start from next month (i=0 is next month, i=5 is 6 months ahead)
            months_ahead = i + 1
            # Calculate next month's first day
            if today.month == 12:
                next_month = datetime(today.year + 1, 1, 1)
            else:
                next_month = datetime(today.year, today.month + 1, 1)
            # Add months for future forecasts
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
            if 'Port' in facility_id or 'Terminal' in facility_id:
                likelihood = random.uniform(0.6, 0.9)
            elif 'Manufacturing' in facility_id:
                likelihood = random.uniform(0.3, 0.6)
            else:
                likelihood = random.uniform(0.1, 0.4)
            
            cursor.execute(
                "INSERT INTO forecasts (facility_id, date, likelihood, rmse, mae) VALUES (?, ?, ?, ?, ?)",
                (facility_id, date.strftime('%Y-%m-%d'), likelihood, rmse, mae)
            )
    
    conn.commit()
    
    # Verify data
    cursor.execute("SELECT COUNT(*) FROM flood_history")
    history_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM forecasts")
    forecast_count = cursor.fetchone()[0]
    
    print(f"✅ Successfully populated:")
    print(f"   - {history_count} flood history records")
    print(f"   - {forecast_count} forecast records")
    
    conn.close()

if __name__ == '__main__':
    populate_data()

