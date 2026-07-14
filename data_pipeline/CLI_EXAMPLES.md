# Data Pipeline CLI Examples

## Setup

1. **Install dependencies**:
```bash
cd flood-risk-api
pip install -r requirements.txt
```

2. **Set up environment** (for SQLite development):
```bash
cd data_pipeline
echo "DATABASE_URL=sqlite:///flood_dashboard.db" > .env
```

## Example Commands

### 1. Ingest Facilities from GeoJSON

```bash
# Houston facilities
python ingest_facilities_from_geojson.py --region houston --file ../data/facilities.houston.geojson

# Miami facilities (if you have the file)
python ingest_facilities_from_geojson.py --region miami --file ../data/facilities.miami.geojson

# Gujarat facilities (if you have the file)
python ingest_facilities_from_geojson.py --region gujarat --file ../data/facilities.gujarat.geojson
```

### 2. Create Mock Flood Zones and Calculate Risk Scores

```bash
# Houston region
python simple_flood_zones.py --region houston

# Miami region
python simple_flood_zones.py --region miami

# Gujarat region
python simple_flood_zones.py --region gujarat
```

### 3. Full OSM Flood Zones (PostgreSQL with PostGIS required)

```bash
# Houston region
python osm_flood_zones.py --region houston --bbox -96.2,29.2,-94.9,30.3

# Miami region
python osm_flood_zones.py --region miami --bbox -80.9,25.1,-80.0,26.1

# Gujarat region
python osm_flood_zones.py --region gujarat --bbox 68.2,20.8,74.0,24.7
```

## Complete Workflow Example

```bash
# 1. Ingest facilities
python ingest_facilities_from_geojson.py --region houston --file ../data/facilities.houston.geojson

# 2. Create flood zones and calculate risk scores
python simple_flood_zones.py --region houston

# 3. Copy database to backend
cp flood_dashboard.db ../flood-risk-api/

# 4. Test API
curl -H "x-api-key: YOUR_API_KEY" "http://localhost:8000/facilities?region=houston"
```

## Expected Results

After running the pipeline, you should see:

### Database Contents
```sql
-- Facilities
SELECT * FROM facilities WHERE region = 'houston';
-- Returns: 3 facilities with real coordinates

-- Risk Scores
SELECT f.name, rs.risk_level, rs.risk_score 
FROM facilities f 
JOIN risk_scores rs ON f.id = rs.facility_id 
WHERE f.region = 'houston';
-- Returns: Real proximity-based risk scores

-- Flood Zones
SELECT * FROM flood_zones WHERE region = 'houston';
-- Returns: Mock or OSM-based flood zones
```

### API Response
```json
{
  "facilities": [
    {
      "id": "fac-002",
      "name": "Houston Port Terminal",
      "risk_level": "high",
      "risk_score": 10.0
    },
    {
      "id": "fac-001", 
      "name": "Houston Manufacturing Plant",
      "risk_level": "medium",
      "risk_score": 6.0
    }
  ]
}
```

## Risk Score Calculation

The pipeline calculates risk scores based on:

1. **Distance to Flood Zone**: Uses facility coordinates vs. flood zone center
2. **Risk Score Formula**: `max(0, min(10, 10 - (distance_m / 5000.0)))`
3. **Risk Level Classification**:
   - High: ≤ 10,000m
   - Medium: 10,000m - 30,000m  
   - Low: > 30,000m

## Troubleshooting

- **Database Connection**: Ensure `DATABASE_URL` is set correctly
- **Missing Dependencies**: Run `pip install -r requirements.txt`
- **File Not Found**: Check that GeoJSON files exist in `../data/`
- **API Errors**: Ensure backend server is running on port 8000
