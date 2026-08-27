"""
isro_satellite.py
------------------
Collects terrain (slope/elevation/land-cover) and change-detection inputs from
ISRO Bhuvan and ESA Copernicus Sentinel satellite data.

REALITY CHECK:
- Bhuvan (bhuvan.nrsc.gov.in) exposes WMS/WFS map services and a Bhuvan API for
  registered users (free registration at bhuvan.nrsc.gov.in), primarily for
  visualizing/downloading DEM, LULC, and thematic layers - not a simple
  single-call "get slope at lat/lon" REST endpoint. Bulk DEM access (CartoDEM,
  30m) requires manual request/download from Bhuvan or NRSC.
- Sentinel-1/2 imagery is accessed via the Copernicus Data Space Ecosystem
  (dataspace.copernicus.eu) using OAuth2 credentials (free account) and the
  Sentinel Hub / OpenEO APIs - this IS a real, automatable API.
- For slope/elevation without any registration, this module also supports the
  free public Open-Elevation API as a stand-in for DEM-derived slope, so the
  ingestion pipeline is runnable out of the box.

In production: replace `estimate_slope_open_elevation` with a proper DEM-based
slope raster query (CartoDEM/SRTM processed in QGIS/GDAL, slope in degrees per
pixel, sampled at each monitoring point).
"""

import os
import math
import requests

OPEN_ELEVATION_BASE = "https://api.open-elevation.com/api/v1/lookup"
COPERNICUS_TOKEN_URL = "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token"
COPERNICUS_CATALOG_URL = "https://catalogue.dataspace.copernicus.eu/resto/api/collections/Sentinel2/search.json"


def _elevation(lat, lon):
    resp = requests.get(OPEN_ELEVATION_BASE, params={"locations": f"{lat},{lon}"}, timeout=20)
    resp.raise_for_status()
    return resp.json()["results"][0]["elevation"]


def estimate_slope_open_elevation(lat, lon, offset_deg=0.0009):
    """
    Approximates local slope by sampling elevation at 4 neighboring points
    (~100m offset) around (lat, lon) and computing the max gradient.
    This is a coarse stand-in for real DEM slope analysis (CartoDEM 30m via
    Bhuvan is the production-correct source for NER terrain).
    """
    center = _elevation(lat, lon)
    north = _elevation(lat + offset_deg, lon)
    south = _elevation(lat - offset_deg, lon)
    east = _elevation(lat, lon + offset_deg)
    west = _elevation(lat, lon - offset_deg)

    horiz_dist_m = offset_deg * 111_000  # rough deg->m conversion
    grad_ns = abs(north - south) / (2 * horiz_dist_m)
    grad_ew = abs(east - west) / (2 * horiz_dist_m)
    slope_rad = math.atan(math.sqrt(grad_ns**2 + grad_ew**2))
    slope_deg = round(math.degrees(slope_rad), 1)

    return {
        "latitude": lat,
        "longitude": lon,
        "elevation_m": round(center, 1),
        "slope_deg": slope_deg,
        "source": "open-elevation.com (proxy for Bhuvan CartoDEM; swap for real DEM in production)",
    }


def get_copernicus_access_token(client_id=None, client_secret=None):
    """
    OAuth2 client-credentials flow for the Copernicus Data Space Ecosystem.
    Free account registration required at dataspace.copernicus.eu.
    """
    client_id = client_id or os.getenv("COPERNICUS_CLIENT_ID")
    client_secret = client_secret or os.getenv("COPERNICUS_CLIENT_SECRET")
    if not client_id or not client_secret:
        raise EnvironmentError("Set COPERNICUS_CLIENT_ID / COPERNICUS_CLIENT_SECRET env vars.")

    resp = requests.post(
        COPERNICUS_TOKEN_URL,
        data={
            "client_id": client_id,
            "client_secret": client_secret,
            "grant_type": "client_credentials",
        },
        timeout=20,
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def search_sentinel2_scenes(lat, lon, start_date, end_date, cloud_cover_max=30, access_token=None):
    """
    Searches Sentinel-2 L2A scenes intersecting a point, for change-detection /
    NDVI-based vegetation-loss precursor analysis (bare-slope exposure is a
    known precursor signal ahead of some landslide events).
    """
    access_token = access_token or get_copernicus_access_token()
    headers = {"Authorization": f"Bearer {access_token}"}
    params = {
        "box": f"{lon-0.05},{lat-0.05},{lon+0.05},{lat+0.05}",
        "startDate": start_date,
        "completionDate": end_date,
        "cloudCover": f"[0,{cloud_cover_max}]",
        "maxRecords": 10,
    }
    resp = requests.get(COPERNICUS_CATALOG_URL, headers=headers, params=params, timeout=30)
    resp.raise_for_status()
    return resp.json().get("features", [])


def bulk_update_locations_terrain(db_session, Location):
    """Refreshes elevation_m and slope_deg for all locations via the free proxy."""
    updated = 0
    for loc in db_session.query(Location).all():
        try:
            terrain = estimate_slope_open_elevation(loc.latitude, loc.longitude)
            loc.elevation_m = terrain["elevation_m"]
            # Only overwrite slope if it looks uninitialized, since manually
            # surveyed slope (from admin CRUD) is usually more reliable than
            # the coarse proxy estimate.
            if not loc.slope_deg:
                loc.slope_deg = terrain["slope_deg"]
            updated += 1
        except Exception as e:
            print(f"[isro_satellite] failed for {loc.id}: {e}")
    db_session.commit()
    return updated


if __name__ == "__main__":
    print(estimate_slope_open_elevation(25.297, 91.582))  # Mawsynram
