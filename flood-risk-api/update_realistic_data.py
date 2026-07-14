#!/usr/bin/env python3
"""
Update flood history and forecasts to be more realistic based on actual risk levels.
Higher risk facilities should have more flood events and higher forecast likelihoods.
"""

import sqlite3
import random
from datetime import datetime, timedelta

def update_realistic_data():
    conn = sqlite3.connect('flood_dashboard.db')
    cursor = conn.cursor()
    
    print("📊 Updating flood history and forecasts based on realistic risk levels...")
    print("=" * 60)
    
    # Get all facilities with their risk scores
    cursor.execute("""
        SELECT f.id, f.name, f.region, rs.risk_level, rs.risk_score
        FROM facilities f
        JOIN risk_scores rs ON f.id = rs.facility_id
        ORDER BY f.region, rs.risk_score DESC
    """)
    facilities = cursor.fetchall()
    
    today = datetime.now()
    
    # Clear existing data
    cursor.execute("DELETE FROM flood_history")
    cursor.execute("DELETE FROM forecasts")
    print("✅ Cleared existing flood history and forecasts\n")
    
    for facility_id, name, region, risk_level, risk_score in facilities:
        print(f"📍 {name} ({region}) - {risk_level.upper()} risk (score: {risk_score:.2f})")
        
        # Flood history - higher risk = more floods
        flood_events = []
        if risk_level == "high":
            # High risk: 2-5 floods per month, more in hurricane season
            base_rate = 0.3  # 30% chance per month
            seasonal_multiplier = 1.5  # Higher in Aug-Oct (hurricane season)
        elif risk_level == "medium":
            # Medium risk: 0-2 floods per month
            base_rate = 0.15
            seasonal_multiplier = 1.2
        else:
            # Low risk: 0-1 floods per month, rare
            base_rate = 0.05
            seasonal_multiplier = 1.0
        
        for i in range(12):
            date = today - timedelta(days=30*(i+1))
            month = date.month
            
            # Hurricane season (Aug-Oct) has higher flood probability
            is_hurricane_season = month in [8, 9, 10]
            rate = base_rate * (seasonal_multiplier if is_hurricane_season else 1.0)
            
            # Generate flood count based on risk level
            if random.random() < rate:
                if risk_level == "high":
                    flood_count = random.randint(1, 5)
                elif risk_level == "medium":
                    flood_count = random.randint(0, 2)
                else:
                    flood_count = random.randint(0, 1)
            else:
                flood_count = 0
            
            cursor.execute(
                "INSERT INTO flood_history (facility_id, date, flood_count) VALUES (?, ?, ?)",
                (facility_id, date.strftime('%Y-%m-%d'), flood_count)
            )
            flood_events.append(flood_count)
        
        avg_floods = sum(flood_events) / len(flood_events) if flood_events else 0
        print(f"   📈 Avg floods/month: {avg_floods:.2f}")
        
        # Forecasts - higher risk = higher likelihood
        if risk_level == "high":
            base_likelihood = 0.7  # 70% base likelihood
            likelihood_range = (0.6, 0.9)
        elif risk_level == "medium":
            base_likelihood = 0.4  # 40% base likelihood
            likelihood_range = (0.3, 0.6)
        else:
            base_likelihood = 0.15  # 15% base likelihood
            likelihood_range = (0.1, 0.3)
        
        # Consistent RMSE/MAE per facility
        rmse = random.uniform(0.12, 0.18)
        mae = random.uniform(0.08, 0.14)
        
        forecast_likelihoods = []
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
            
            # Add some variation but keep within range
            likelihood = random.uniform(*likelihood_range)
            # Slight trend: higher risk facilities trend upward in hurricane season
            if month in [8, 9, 10] and risk_level == "high":
                likelihood = min(0.95, likelihood + 0.1)
            
            cursor.execute(
                "INSERT INTO forecasts (facility_id, date, likelihood, rmse, mae) VALUES (?, ?, ?, ?, ?)",
                (facility_id, date.strftime('%Y-%m-%d'), likelihood, rmse, mae)
            )
            forecast_likelihoods.append(likelihood)
        
        avg_likelihood = sum(forecast_likelihoods) / len(forecast_likelihoods)
        print(f"   🔮 Avg forecast likelihood: {avg_likelihood:.2%}")
        print()
    
    conn.commit()
    
    # Summary
    print("=" * 60)
    print("📊 Summary by Risk Level:")
    cursor.execute("""
        SELECT rs.risk_level, 
               AVG(fh.flood_count) as avg_floods,
               AVG(fc.likelihood) as avg_likelihood
        FROM risk_scores rs
        LEFT JOIN flood_history fh ON rs.facility_id = fh.facility_id
        LEFT JOIN forecasts fc ON rs.facility_id = fc.facility_id
        GROUP BY rs.risk_level
        ORDER BY rs.risk_level
    """)
    for risk_level, avg_floods, avg_likelihood in cursor.fetchall():
        if avg_floods:
            print(f"   {risk_level.upper():<8}: {avg_floods:.2f} floods/month, {avg_likelihood:.1%} forecast likelihood")
    
    conn.close()
    print("\n✅ Realistic data updated successfully!")

if __name__ == '__main__':
    update_realistic_data()




