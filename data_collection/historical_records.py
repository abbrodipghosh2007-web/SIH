"""
historical_records.py
----------------------
Collects broader disaster-management records (as distinct from GSI's purely
geological landslide inventory) - e.g. NDMA/SDMA situation reports, relief
disbursed, evacuation counts, infrastructure damage. Useful for the
Analytics tab's "casualties/damage" and response-time framing.

REALITY CHECK:
NDMA/SDMAs publish situation reports (SITREPs) as PDFs/press releases, not a
queryable API. data.gov.in hosts some structured disaster-relief datasets
(state-wise, scheme-wise relief disbursed) that can be pulled the same way as
the IMD rainfall datasets in imd_rainfall.py. This module provides that
client plus a small manually-curated seed (see gsi_landslide.seed_verified_events
for the underlying event records - this module focuses on the *response*
side: SOP text and dispatch simulation, which is inherently your own system's
output rather than something to "collect").
"""

import os
import requests

DATA_GOV_IN_BASE = "https://api.data.gov.in/resource"


def fetch_disaster_relief_dataset(resource_id: str, api_key: str = None, limit: int = 200):
    """
    Generic client for any data.gov.in disaster-management dataset (relief
    disbursed, SDRF/NDRF utilization, etc). Same auth pattern as IMD rainfall -
    free API key from https://data.gov.in/user/register, then find the
    relevant resource_id by searching data.gov.in for "disaster management"
    or "landslide" or your target state.
    """
    api_key = api_key or os.getenv("NDMA_DATA_GOV_API_KEY") or os.getenv("IMD_API_KEY")
    if not api_key:
        raise EnvironmentError("Set NDMA_DATA_GOV_API_KEY (or IMD_API_KEY) env var.")
    url = f"{DATA_GOV_IN_BASE}/{resource_id}"
    params = {"api-key": api_key, "format": "json", "limit": limit}
    resp = requests.get(url, params=params, timeout=20)
    resp.raise_for_status()
    return resp.json().get("records", [])


def generate_cap_alert_payload(location_name, district, state, probability,
                                headline, message, identifier_suffix="01"):
    """
    Builds a Common Alerting Protocol (CAP) v1.2-style JSON payload matching
    the format NDMA's SACHET platform and cell-broadcast systems expect.
    This is what the frontend's warnings dispatch tab previews.
    """
    from datetime import datetime, timezone
    return {
        "identifier": f"NLEWS-NER-{datetime.now().year}-ALERT-{identifier_suffix}",
        "sender": "nesac-alert@gov.in",
        "sent": datetime.now(timezone.utc).isoformat(),
        "status": "Actual",
        "msgType": "Alert",
        "scope": "Public",
        "info": {
            "category": "Geo",
            "event": "Landslide Hazard",
            "urgency": "Immediate" if probability >= 75 else "Expected",
            "severity": "Extreme" if probability >= 75 else "Severe",
            "certainty": "Observed",
            "headline": headline,
            "description": message,
            "areaDesc": f"{district}, {state}",
        },
    }


if __name__ == "__main__":
    payload = generate_cap_alert_payload(
        "Mawsynram", "East Khasi Hills", "Meghalaya", 88,
        "Critical Landslide Warning across East Khasi Hills",
        "Intense rainfall exceeding 180mm in 24h. Evacuation advised.",
    )
    import json
    print(json.dumps(payload, indent=2))
