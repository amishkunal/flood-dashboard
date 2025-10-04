import os
import math
import logging
from typing import Tuple

from dotenv import load_dotenv
from shapely.geometry import box
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine


def load_env() -> None:
    """Load environment variables from .env if present."""
    load_dotenv()


def get_engine() -> Engine:
    """Create a SQLAlchemy engine from DATABASE_URL; default to SQLite file."""
    database_url = os.getenv("DATABASE_URL", "sqlite:///flood_dashboard.db")
    engine = create_engine(database_url, future=True)
    return engine


def is_sqlite(engine: Engine) -> bool:
    return engine.url.get_backend_name().startswith("sqlite")


def ensure_postgis_enabled(engine: Engine) -> None:
    """Enable PostGIS extension when using PostgreSQL."""
    if is_sqlite(engine):
        logging.info("SQLite detected — skipping PostGIS enablement")
        return
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
        logging.info("PostGIS extension ensured")


def bbox_to_polygon(min_lon: float, min_lat: float, max_lon: float, max_lat: float):
    """Convert bounding box coordinates to a Shapely polygon."""
    return box(min_lon, min_lat, max_lon, max_lat)


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance between two WGS84 points in meters."""
    R = 6371000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


def setup_logging() -> None:
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
