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

## Quick Start

### Prerequisites
- Node.js 18+
- Python 3.12+
- npm or pnpm

### Installation

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd flood-dashboard
   ```

2. **Install dependencies**
   ```bash
   # Frontend
   npm install
   
   # Backend
   cd flood-risk-api
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

3. **Start the services**
   ```bash
   # Terminal 1 - API Server
   cd flood-risk-api
   source venv/bin/activate
   uvicorn main:app --reload --port 8000
   
   # Terminal 2 - Frontend
   npm run dev
   ```

4. **Access the dashboard**
   - Frontend: http://localhost:3001
   - API Docs: http://localhost:8000/docs

### Environment Variables (Optional)

Create `.env.local` for frontend:
```env
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
NEXT_PUBLIC_API_KEY=dev-key
NEXT_PUBLIC_MAPBOX_TOKEN=your_mapbox_token  # Optional, for full map functionality
```

Create `flood-risk-api/.env` for backend:
```env
DATABASE_URL=postgresql://user:password@host:port/database  # Optional, defaults to SQLite
PROJECT_API_KEY=dev-key
```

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

## License

MIT
