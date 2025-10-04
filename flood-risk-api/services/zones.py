import json
import os
import time
from typing import Optional, Tuple

import geopandas as gpd
from shapely.geometry import shape, Polygon
from shapely.ops import unary_union

_CACHE_TTL_SEC = 24 * 3600
_zone_cache: dict[str, Tuple[float, object]] = {}


def _now() -> float:
    return time.time()


def _load_hero_geojson(region: str) -> Optional[object]:
    hero_path = os.path.join(os.path.dirname(__file__), "..", "data", "flood_zones.hero.geojson")
    hero_path = os.path.abspath(hero_path)
    if not os.path.exists(hero_path):
        return None
    try:
        gdf = gpd.read_file(hero_path)
        if "region" in gdf.columns:
            sel = gdf[gdf["region"].astype(str).str.lower() == region.lower()]
            if not sel.empty:
                return sel.to_crs(4326).geometry.unary_union
    except Exception:
        return None
    return None


def _fetch_osm_buffered(lat: float, lng: float):
    # Build bbox ±0.5 degrees (scale lon by cos(lat) for roughness)
    import math
    dlat = 0.35
    dlon = 0.35 * max(0.2, math.cos(math.radians(lat)))
    north, south, east, west = lat + dlat, lat - dlat, lng + dlon, lng - dlon

    try:
        import osmnx as ox
        # Fetch by tag groups to be compatible with v2
        def get(tags):
            try:
                return ox.features_from_bbox(north, south, east, west, tags=tags)
            except Exception:
                # fallback API name
                return ox.geometries_from_bbox(north=north, south=south, east=east, west=west, tags=tags)

        rivers = get({'waterway': ['river', 'stream', 'canal']})
        waters = get({'natural': ['water', 'wetland'], 'water': ['river', 'reservoir', 'lake']})

        parts = []
        if rivers is not None and len(rivers) > 0:
            parts.append(rivers.to_crs(3857).buffer(1000))
        if waters is not None and len(waters) > 0:
            parts.append(waters.to_crs(3857).buffer(500))
        if not parts:
            return None
        unioned = gpd.GeoSeries(pd.concat(parts)).unary_union
        simplified = gpd.GeoSeries([unioned], crs=3857).to_crs(4326).geometry.iloc[0]
        return simplified
    except Exception:
        return None


def get_or_build_zone(region: str, lat: float, lng: float):
    # Cache
    hit = _zone_cache.get(region)
    if hit and (_now() - hit[0] < _CACHE_TTL_SEC):
        return hit[1]

    geom = _load_hero_geojson(region)
    if geom is None:
        geom = _fetch_osm_buffered(lat, lng)

    if geom is not None:
        _zone_cache[region] = (_now(), geom)
    return geom





