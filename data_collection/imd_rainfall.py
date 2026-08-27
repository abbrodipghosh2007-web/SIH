"""
imd_rainfall.py
----------------
Collects rainfall/weather data relevant to landslide triggering for NER stations.

REALITY CHECK (read before demoing this as "live"):
IMD does not offer a single open public REST API for station-level rainfall.
Real integration paths, in order of practicality for a student/hackathon team:

  1. data.gov.in - hosts several IMD-sourced open datasets (e.g. sub-divisional
     monthly rainfall, daily gridded rainfall) under an API key you register for
     for free at https://data.gov.in/user/register. Endpoint pattern:
         https://api.data.gov.in/resource/<resource_id>?api-key=<KEY>&format=json
  2. IMD's own portals (mausam.imd.gov.in, imdpune.gov.in) provide bulletins and
     gridded NetCDF/ASCII rainfall products for research use, but require manual
     download / MoU for bulk automated access - not a public API.
  3. For a live demo without waiting on IMD access approval, many teams use
     OpenWeatherMap / Open-Meteo (free, no key needed for Open-Meteo) as a
     stand-in current-weather feed, clearly labeled as a proxy data source.

This module implements (a) a data.gov.in client (needs IMD_API_KEY env var +
correct resource_id for the dataset you're granted), and (b) an Open-Meteo
fallback that works with zero credentials, so the pipeline runs today.
"""

import os
import requests

DATA_GOV_IN_BASE = "https://api.data.gov.in/resource"
OPEN_METEO_BASE = "https://api.open-meteo.com/v1/forecast"


def fetch_rainfall_data_gov_in(resource_id: str, api_key: str = None, limit: int = 100):
    """
    Fetch a rainfall dataset from data.gov.in.
    Requires a free API key (https://data.gov.in/user/register) and the specific
    resource_id for the rainfall dataset you've been granted access to.
    """
    api_key = api_key or os.getenv("IMD_API_KEY")
    if not api_key:
        raise EnvironmentError(
            "Set IMD_API_KEY (from data.gov.in) or pass api_key explicitly."
        )
    url = f"{DATA_GOV_IN_BASE}/{resource_id}"
    params = {"api-key": api_key, "format": "json", "limit": limit}
    resp = requests.get(url, params=params, timeout=20)
    resp.raise_for_status()
    return resp.json().get("records", [])


def fetch_current_rainfall_open_meteo(lat: float, lon: float):
    """
    No-credential fallback: fetches current + 24h precipitation sum from
    Open-Meteo for a given lat/lon. Good enough to demo a live data feed
    while IMD dataset access is pending.
    """
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": "precipitation",
        "past_days": 1,
        "timezone": "Asia/Kolkata",
    }
    resp = requests.get(OPEN_METEO_BASE, params=params, timeout=20)
    resp.raise_for_status()
    data = resp.json()
    hourly_precip = data.get("hourly", {}).get("precipitation", [])
    rainfall_24h_mm = round(sum(hourly_precip[-24:]), 1) if hourly_precip else 0.0
    return {
        "latitude": lat,
        "longitude": lon,
        "rainfall_24h_mm": rainfall_24h_mm,
        "source": "open-meteo.com (proxy for IMD; swap for data.gov.in IMD dataset in production)",
    }


def bulk_update_locations_rainfall(db_session, Location):
    """
    Iterates all locations in the DB and refreshes rainfall_24h_mm using the
    Open-Meteo fallback. Call this from a scheduled job (cron / APScheduler)
    every 1-3 hours in production.
    """
    updated = 0
    for loc in db_session.query(Location).all():
        try:
            reading = fetch_current_rainfall_open_meteo(loc.latitude, loc.longitude)
            loc.rainfall_24h_mm = reading["rainfall_24h_mm"]
            updated += 1
        except Exception as e:
            print(f"[imd_rainfall] failed for {loc.id}: {e}")
    db_session.commit()
    return updated


if __name__ == "__main__":
    # Demo: Mawsynram, Meghalaya (one of the wettest places on Earth)
    print(fetch_current_rainfall_open_meteo(25.297, 91.582))
