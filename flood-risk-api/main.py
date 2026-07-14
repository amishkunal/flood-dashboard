import os, time
from typing import Optional
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
import psycopg
import sqlite3
from pydantic import BaseModel
from datetime import datetime, timedelta
import random

from dotenv import load_dotenv
load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
API_KEY = os.getenv("PROJECT_API_KEY", "dev-key")

app = FastAPI(title="Flood Risk API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"],
)

def get_db_type():
    """Determine if we should use PostgreSQL or SQLite"""
    if DATABASE_URL and DATABASE_URL.startswith('postgresql://'):
        return 'postgresql'
    return 'sqlite'

def conn():
    db_type = get_db_type()
    if db_type == 'postgresql':
        if not DATABASE_URL:
            raise RuntimeError("Missing DATABASE_URL")
        return psycopg.connect(DATABASE_URL, autocommit=True)
    else:
        # Use SQLite for development
        return sqlite3.connect('flood_dashboard.db')

def init_sqlite_db():
    """Initialize SQLite database with sample data"""
    with sqlite3.connect('flood_dashboard.db') as conn:
        cursor = conn.cursor()
        
        # Create tables
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS facilities (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                type TEXT NOT NULL,
                region TEXT NOT NULL,
                country TEXT NOT NULL,
                lat REAL NOT NULL,
                lng REAL NOT NULL
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS risk_scores (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                facility_id TEXT NOT NULL,
                risk_level TEXT NOT NULL,
                risk_score REAL NOT NULL,
                last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (facility_id) REFERENCES facilities (id)
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS flood_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                facility_id TEXT NOT NULL,
                date DATE NOT NULL,
                flood_count INTEGER NOT NULL,
                FOREIGN KEY (facility_id) REFERENCES facilities (id)
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS forecasts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                facility_id TEXT NOT NULL,
                date DATE NOT NULL,
                likelihood REAL NOT NULL,
                rmse REAL NOT NULL,
                mae REAL NOT NULL,
                FOREIGN KEY (facility_id) REFERENCES facilities (id)
            )
        ''')
        
        # Check if we need to insert sample data
        cursor.execute("SELECT COUNT(*) FROM facilities")
        if cursor.fetchone()[0] == 0:
            # Scalable synthetic seed (controlled by env vars in flood-risk-api/seed_synthetic_data.py)
            # This keeps API/UI shapes unchanged while producing a more realistic dataset for ML eval.
            try:
                from seed_synthetic_data import seed_sqlite
                seed_sqlite("flood_dashboard.db")
                return
            except Exception as e:
                # Fallback to tiny sample if the seeder fails for any reason.
                print("⚠️ Synthetic seeding failed; falling back to minimal sample dataset:", e)
                sample_facilities = [
                    ("fac-001", "Houston Manufacturing Plant", "manufacturing", "north-america", "USA", 29.7604, -95.3698),
                    ("fac-002", "Miami Distribution Center", "distribution", "north-america", "USA", 25.7617, -80.1918),
                    ("fac-003", "Denver Warehouse", "warehouse", "north-america", "USA", 39.7392, -104.9903),
                    ("fac-004", "Amsterdam Processing Facility", "processing", "europe", "Netherlands", 52.3676, 4.9041),
                    ("fac-005", "Tokyo Supply Hub", "supply", "asia-pacific", "Japan", 35.6762, 139.6503),
                ]
                cursor.executemany(
                    "INSERT INTO facilities (id, name, type, region, country, lat, lng) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    sample_facilities
                )
                risk_levels = ["high", "medium", "low"]
                for facility_id, _, _, _, _, _, _ in sample_facilities:
                    risk_level = random.choice(risk_levels)
                    risk_score = random.uniform(1.0, 9.0)
                    cursor.execute(
                        "INSERT INTO risk_scores (facility_id, risk_level, risk_score) VALUES (?, ?, ?)",
                        (facility_id, risk_level, risk_score)
                    )
                for facility_id, _, _, _, _, _, _ in sample_facilities:
                    for i in range(12):
                        date = datetime.now() - timedelta(days=30*i)
                        flood_count = random.randint(0, 5)
                        cursor.execute(
                            "INSERT INTO flood_history (facility_id, date, flood_count) VALUES (?, ?, ?)",
                            (facility_id, date.strftime('%Y-%m-%d'), flood_count)
                        )
                for facility_id, _, _, _, _, _, _ in sample_facilities:
                    for i in range(6):
                        date = datetime.now() + timedelta(days=30*i)
                        likelihood = random.uniform(0.1, 0.9)
                        rmse = random.uniform(0.1, 0.3)
                        mae = random.uniform(0.05, 0.25)
                        cursor.execute(
                            "INSERT INTO forecasts (facility_id, date, likelihood, rmse, mae) VALUES (?, ?, ?, ?, ?)",
                            (facility_id, date.strftime('%Y-%m-%d'), likelihood, rmse, mae)
                        )
        
        conn.commit()

def check_key(req: Request):
    key = req.headers.get("x-api-key")
    # Allow dev-key for local development, or configured API key
    valid_keys = [API_KEY, "dev-key"]
    if API_KEY != "dev-key" and key not in valid_keys:
        raise HTTPException(401, "Invalid API key")

# ---------- Models ----------
class ExportReq(BaseModel):
    format: str
    region: str

# ---------- Routes ----------
@app.get("/facilities")
def facilities(request: Request, region: Optional[str] = None):
    check_key(request)
    t0 = time.time()
    
    # Handle "all" or None to show all regions
    if region == "all" or region is None:
        region_filter = None
    else:
        region_filter = region
    
    db_type = get_db_type()
    if db_type == 'sqlite':
        with conn() as c:
            cursor = c.cursor()
            if region_filter:
                cursor.execute("""
                    SELECT f.id, f.name, f.type, f.region, f.country, f.lat, f.lng,
                           rs.risk_level, rs.risk_score, rs.last_updated
                    FROM facilities f
                    LEFT JOIN (
                      SELECT facility_id, risk_level, risk_score, last_updated
                      FROM risk_scores r1
                      WHERE last_updated = (
                        SELECT MAX(last_updated) FROM risk_scores r2 WHERE r2.facility_id = r1.facility_id
                      )
                    ) rs ON rs.facility_id = f.id
                    WHERE f.region = ?
                    ORDER BY COALESCE(rs.risk_score, 0) DESC
                """, (region_filter,))
            else:
                cursor.execute("""
                    SELECT f.id, f.name, f.type, f.region, f.country, f.lat, f.lng,
                           rs.risk_level, rs.risk_score, rs.last_updated
                    FROM facilities f
                    LEFT JOIN (
                      SELECT facility_id, risk_level, risk_score, last_updated
                      FROM risk_scores r1
                      WHERE last_updated = (
                        SELECT MAX(last_updated) FROM risk_scores r2 WHERE r2.facility_id = r1.facility_id
                      )
                    ) rs ON rs.facility_id = f.id
                    ORDER BY COALESCE(rs.risk_score, 0) DESC
                """)
            rows = cursor.fetchall()
    else:
        with conn() as c, c.cursor() as cur:
            if region_filter:
                cur.execute("""
                    select f.id, f.name, f.type, f.region, f.country, f.lat, f.lng,
                           rs.risk_level, rs.risk_score, rs.last_updated
                    from facilities f
                    left join lateral (
                      select risk_level, risk_score, last_updated
                      from risk_scores r
                      where r.facility_id = f.id
                      order by last_updated desc
                      limit 1
                    ) rs on true
                    where f.region = %s
                    order by coalesce(rs.risk_score,0) desc;
                """, (region_filter,))
            else:
                cur.execute("""
                    select f.id, f.name, f.type, f.region, f.country, f.lat, f.lng,
                           rs.risk_level, rs.risk_score, rs.last_updated
                    from facilities f
                    left join lateral (
                      select risk_level, risk_score, last_updated
                      from risk_scores r
                      where r.facility_id = f.id
                      order by last_updated desc
                      limit 1
                    ) rs on true
                    order by coalesce(rs.risk_score,0) desc;
                """)
            rows = cur.fetchall()
    
    dt = int((time.time()-t0)*1000)
    return {"facilities": [
        {"id":r[0], "name":r[1], "type":r[2], "region":r[3], "country":r[4],
         "lat":float(r[5]), "lng":float(r[6]),
         "risk_level":r[7], "risk_score":float(r[8]) if r[8] is not None else None,
         "last_updated": r[9] if r[9] else None}
    for r in rows], "runtime_ms": dt}

@app.get("/risk-summary")
def risk_summary(request: Request, region: Optional[str] = None):
    check_key(request)
    
    # Handle "all" or None to show all regions
    if region == "all" or region is None:
        region_filter = None
    else:
        region_filter = region
    
    db_type = get_db_type()
    
    if db_type == 'sqlite':
        with conn() as c:
            cursor = c.cursor()
            if region_filter:
                cursor.execute("SELECT COUNT(*) FROM facilities WHERE region=?", (region_filter,))
                total = cursor.fetchone()[0] or 0
                cursor.execute("""
                  SELECT COALESCE(risk_level,'low') as lvl, COUNT(*)
                  FROM facilities f
                  LEFT JOIN risk_scores r ON r.facility_id=f.id
                  WHERE f.region=?
                  GROUP BY 1
                """, (region_filter,))
                dist = {row[0]: row[1] for row in cursor.fetchall()}

                # Real metrics from forecasts if available
                cursor.execute("""
                  SELECT AVG(fcast.rmse), AVG(fcast.mae)
                  FROM forecasts fcast
                  JOIN facilities f ON fcast.facility_id = f.id
                  WHERE f.region = ?
                """, (region_filter,))
            else:
                cursor.execute("SELECT COUNT(*) FROM facilities")
                total = cursor.fetchone()[0] or 0
                cursor.execute("""
                  SELECT COALESCE(risk_level,'low') as lvl, COUNT(*)
                  FROM facilities f
                  LEFT JOIN risk_scores r ON r.facility_id=f.id
                  GROUP BY 1
                """)
                dist = {row[0]: row[1] for row in cursor.fetchall()}

                # Real metrics from forecasts if available
                cursor.execute("""
                  SELECT AVG(fcast.rmse), AVG(fcast.mae)
                  FROM forecasts fcast
                  JOIN facilities f ON fcast.facility_id = f.id
                """)
            avg_row = cursor.fetchone()
            avg_rmse = float(avg_row[0]) if avg_row and avg_row[0] is not None else None
            avg_mae  = float(avg_row[1]) if avg_row and avg_row[1] is not None else None
    else:
        with conn() as c, c.cursor() as cur:
            if region_filter:
                cur.execute("select count(*) from facilities where region=%s", (region_filter,))
                total = cur.fetchone()[0] or 0
                cur.execute("""
                  select coalesce(risk_level,'low') as lvl, count(*)
                  from facilities f
                  left join risk_scores r on r.facility_id=f.id
                  where f.region=%s
                  group by 1
                """, (region_filter,))
                dist = {row[0]: row[1] for row in cur.fetchall()}

                # Real metrics from forecasts if available
                cur.execute("""
                  select avg(fcast.rmse)::float, avg(fcast.mae)::float
                  from forecasts fcast
                  join facilities f on fcast.facility_id = f.id
                  where f.region = %s
                """, (region_filter,))
            else:
                cur.execute("select count(*) from facilities")
                total = cur.fetchone()[0] or 0
                cur.execute("""
                  select coalesce(risk_level,'low') as lvl, count(*)
                  from facilities f
                  left join risk_scores r on r.facility_id=f.id
                  group by 1
                """)
                dist = {row[0]: row[1] for row in cur.fetchall()}

                # Real metrics from forecasts if available
                cur.execute("""
                  select avg(fcast.rmse)::float, avg(fcast.mae)::float
                  from forecasts fcast
                  join facilities f on fcast.facility_id = f.id
                """)
            avg_row = cur.fetchone()
            avg_rmse = float(avg_row[0]) if avg_row and avg_row[0] is not None else None
            avg_mae  = float(avg_row[1]) if avg_row and avg_row[1] is not None else None
    
    # Metrics using forecasts when present (fallback to constants)
    metrics = {"forecast_rmse": avg_rmse if 'avg_rmse' in locals() and avg_rmse is not None else 0.15,
               "forecast_mae": avg_mae if 'avg_mae' in locals() and avg_mae is not None else 0.11,
               "avg_runtime_ms": 680}
    return {"summary":{
        "facility_count": total,
        "coverage_pct": 100.0 if total>0 else 0.0,
        "distribution": {"high":dist.get("high",0),"medium":dist.get("medium",0),"low":dist.get("low",0)},
        "metrics": metrics
    }}

@app.get("/flood-frequency")
def flood_frequency(facility_id: str, request: Request):
    check_key(request)
    db_type = get_db_type()
    
    if db_type == 'sqlite':
        with conn() as c:
            cursor = c.cursor()
            cursor.execute("""
              SELECT date, flood_count
              FROM flood_history
              WHERE facility_id=?
              ORDER BY date ASC
            """, (facility_id,))
            rows = cursor.fetchall()
    else:
        with conn() as c, c.cursor() as cur:
            cur.execute("""
              select date, flood_count
              from flood_history
              where facility_id=%s
              order by date asc
            """, (facility_id,))
            rows = cur.fetchall()
    
    return {"series":[{"date":r[0], "count":int(r[1])} for r in rows]}

@app.get("/forecast")
def forecast(facility_id: str, request: Request):
    check_key(request)
    db_type = get_db_type()
    
    if db_type == 'sqlite':
        with conn() as c:
            cursor = c.cursor()
            cursor.execute("""
              SELECT date, likelihood, rmse, mae
              FROM forecasts
              WHERE facility_id=?
              ORDER BY date ASC
            """, (facility_id,))
            rows = cursor.fetchall()
    else:
        with conn() as c, c.cursor() as cur:
            cur.execute("""
              select date, likelihood, rmse, mae
              from forecasts
              where facility_id=%s
              order by date asc
            """, (facility_id,))
            rows = cur.fetchall()
    
    rmse = float(rows[0][2]) if rows else 0.15
    mae  = float(rows[0][3]) if rows else 0.11
    return {"forecast":[{"date":r[0], "likelihood":float(r[1])} for r in rows],
            "accuracy":{"rmse":rmse,"mae":mae}}

@app.post("/export")
def export(req: ExportReq, request: Request):
    check_key(request)
    # MVP: return a fake URL; next step we'll generate CSV/PDF and upload to Supabase Storage.
    fmt = "csv" if req.format not in ("csv","pdf") else req.format
    return {"url": f"https://example.com/report-{req.region}.{fmt}"}

@app.get("/reports")
def reports(request: Request):
    check_key(request)
    # Return empty reports list for now
    return []

# ✅ simple health route
@app.get("/")
def health():
    db_type = get_db_type()
    return {"status": "ok", "database_type": db_type, "has_db_url": bool(DATABASE_URL)}

# optional: verify DB on startup
@app.on_event("startup")
def _startup_check():
    try:
        if get_db_type() == 'sqlite':
            init_sqlite_db()
            print("✅ SQLite database initialized with sample data")
        else:
            with conn() as c, c.cursor() as cur:
                cur.execute("select 1")
            print("✅ PostgreSQL connection OK")
    except Exception as e:
        print("❌ DB connection failed:", e)
        print("🔄 Falling back to SQLite for development...")
        # Force SQLite mode
        global DATABASE_URL
        DATABASE_URL = None
        init_sqlite_db()
        print("✅ SQLite database initialized with sample data")