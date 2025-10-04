# Data Pipeline

This directory contains scripts for ingesting real flood zone data from OpenStreetMap and calculating proper risk scores.

## Setup

1. Install dependencies:
```bash
cd flood-risk-api
pip install -r requirements.txt
```

2. Set up environment variables:
```bash
# Copy the .env file from flood-risk-api
cp ../flood-risk-api/.env .
```

## Scripts

### OSM Flood Zones Ingestion

Downloads rivers, streams, and water bodies from OpenStreetMap for a given region, applies buffers, and stores as flood zones in the database.

```bash
python osm_flood_zones.py --region houston --bbox -96.2,29.2,-94.9,30.3
python osm_flood_zones.py --region miami --bbox -80.9,25.1,-80.0,26.1
python osm_flood_zones.py --region gujarat --bbox 68.2,20.8,74.0,24.7
```

**Parameters:**
- `--region`: Region slug (e.g., houston, miami)
- `--bbox`: Bounding box in format `min_lon,min_lat,max_lon,max_lat`

**What it does:**
1. Downloads water features from OSM within the bounding box
2. Applies buffers (1000m for rivers/streams, 500m for water polygons)
3. Unions all features into a single MultiPolygon
4. Simplifies geometry and stores in PostGIS
5. Calculates proximity-based risk scores for facilities

### Facilities Ingestion

Reads facilities from GeoJSON files and inserts/updates them in the database.

```bash
python ingest_facilities_from_geojson.py --region houston --file ../data/facilities.houston.geojson
```

**Parameters:**
- `--region`: Region slug
- `--file`: Path to GeoJSON file

**GeoJSON Format:**
```json
{
  "type": "FeatureCollection",
  "features": [
    {
      "type": "Feature",
      "properties": {
        "id": "facility-id",
        "name": "Facility Name",
        "type": "manufacturing",
        "country": "USA"
      },
      "geometry": {
        "type": "Point",
        "coordinates": [longitude, latitude]
      }
    }
  ]
}
```

## Risk Score Calculation

Risk scores are calculated based on proximity to flood zones:

- **Distance Calculation**: Uses PostGIS spatial functions to find minimum distance from facility to flood zone
- **Risk Score Formula**: `GREATEST(0, LEAST(10, 10 - (distance_m / 5000.0)))`
- **Risk Level Classification**:
  - High: ≤ 10,000m
  - Medium: 10,000m - 30,000m
  - Low: > 30,000m

## Database Schema

The scripts create/update these tables:

### flood_zones
- `id`: Primary key
- `name`: Zone name (e.g., "OSM Buffered Water")
- `region`: Region slug
- `geom`: PostGIS MultiPolygon geometry (EPSG:4326)
- `created_at`: Timestamp

### facilities
- `id`: Primary key
- `name`: Facility name
- `type`: Facility type
- `region`: Region slug
- `country`: Country name
- `lat`, `lng`: Coordinates
- `geom`: PostGIS Point geometry (EPSG:4326)

### risk_scores
- `id`: Primary key
- `facility_id`: Foreign key to facilities
- `risk_level`: 'high', 'medium', or 'low'
- `risk_score`: Numeric score (0-10)
- `last_updated`: Timestamp

## Example Workflow

1. **Ingest facilities**:
```bash
python ingest_facilities_from_geojson.py --region houston --file ../data/facilities.houston.geojson
```

2. **Download and process flood zones**:
```bash
python osm_flood_zones.py --region houston --bbox -96.2,29.2,-94.9,30.3
```

3. **Check results**:
```bash
# Connect to database and check risk scores
psql $DATABASE_URL -c "SELECT f.name, rs.risk_level, rs.risk_score FROM facilities f JOIN risk_scores rs ON f.id = rs.facility_id WHERE f.region = 'houston';"
```

## Troubleshooting

- **OSM Download Issues**: Check internet connection and OSM API availability
- **Database Connection**: Ensure `DATABASE_URL` is set correctly
- **PostGIS Extension**: The script automatically enables PostGIS if needed
- **Memory Issues**: For large regions, consider processing smaller bounding boxes
