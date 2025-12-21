# Flooded Supply Chain Risk Detector

AI-powered platform that automatically identifies flood risks for supply chain facilities using geographic proximity analysis and machine learning forecasting.

![Dashboard](screenshots/dashboard.jpeg)

## What It Does

Flooded Supply Chain Risk Detector helps organizations monitor and mitigate flood risks across their global facility network. Instead of manually assessing each location, the platform uses geographic analysis to calculate proximity-based risk scores and ML models to predict future flood likelihood.

## Key Features

- **Geographic Risk Analysis** - Calculates risk scores based on real distance to flood zones using Haversine formula
- **ML-Powered Forecasting** - XGBoost model predicts flood likelihood 6 months ahead
- **Interactive Dashboard** - Real-time visualization with map-based facility monitoring
- **Multi-Region Support** - Monitor facilities across Houston, Miami, Gujarat, and more
- **Risk Distribution Analytics** - Track high/medium/low risk facilities across regions

## Tech Stack

**Backend:**
- FastAPI (Python) - REST API
- PostgreSQL + PostGIS - Spatial data storage
- SQLite - Development database
- XGBoost - Machine learning forecasting
- SQLAlchemy - Database ORM

**Frontend:**
- Next.js 15 - React framework
- TypeScript - Type safety
- Recharts - Data visualization
- Mapbox GL - Interactive mapping
- Tailwind CSS - Styling

**ML & Data:**
- XGBoost - Time-series forecasting
- GeoPandas - Spatial data processing
- OSMnx - OpenStreetMap integration
- Haversine distance - Geographic calculations

**Infrastructure:**
- Docker-ready - Database setup
- Environment-based config - Flexible deployment

## How It Works

1. **Data Ingestion** - Facilities imported from GeoJSON with real coordinates
2. **Flood Zone Processing** - Downloads water features from OpenStreetMap or uses predefined flood zones
3. **Risk Calculation** - Calculates distance from facilities to flood zones using spatial queries
4. **ML Forecasting** - Trains per-facility XGBoost models on historical flood data
5. **Visualization** - Dashboard displays risk scores, forecasts, and geographic distribution

![Facility Detail](screenshots/1.jpeg)

## Use Cases

- **Supply Chain Managers** - Monitor risk across multiple facilities and regions
- **Facility Operators** - Get detailed risk assessments for individual locations
- **Risk Analysts** - Access historical data and forecasting metrics
- **Executive Leadership** - View high-level risk summaries and distribution analytics


## Project Structure

```
flood-dashboard/
├── app/                    # Next.js pages
├── components/             # React components
├── flood-risk-api/         # FastAPI backend
├── data_pipeline/          # Data ingestion scripts
├── hooks/                  # React hooks
└── public/                 # Static assets
```

