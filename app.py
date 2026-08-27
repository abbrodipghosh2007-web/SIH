"""
app.py
------
NLEWS-NER backend API (FastAPI). Run with:
    uvicorn app:app --reload --port 8000

Endpoints are designed to be drop-in for the existing frontend's app.js -
point its fetch() calls at http://localhost:8000/api/v1/... instead of
whatever mock/local logic it currently uses.
"""

from datetime import datetime
from typing import List, Optional

import pandas as pd
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from database import (
    init_db, get_db, Location, SensorStation, HistoricalLandslide,
    Warning, AuditLog, IngestionLog,
)
from schemas import (
    LocationIn, LocationOut, SimulationIn, SimulationOut, ThresholdsIn, WarningOut,
)
from risk_engine import predict, classify_risk

app = FastAPI(
    title="NLEWS-NER API",
    description="AI-Based Early Warning and Landslide Risk Monitoring System — North Eastern Region (SIH 2026 prototype)",
    version="2.4.0",
)

# Allow the static frontend (served from file:// or any localhost port) to call this API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

THRESHOLDS = {"low_upper": 25, "moderate_upper": 50, "high_upper": 75}


@app.on_event("startup")
def on_startup():
    init_db()


def _log_audit(db: Session, action_type: str, target: str, details: str, user="admin"):
    db.add(AuditLog(action_type=action_type, target_entity=target, details=details, user=user))
    db.commit()


def _recompute_location_risk(loc: Location):
    result = predict(
        loc.rainfall_24h_mm, loc.slope_deg, loc.soil_moisture_pct,
        loc.displacement_mm, loc.geology, loc.past_landslide, THRESHOLDS,
    )
    loc.risk_probability = result["probability"]
    loc.risk_level = result["risk_level"]
    return result


# ---------------------------------------------------------------------------
# Locations
# ---------------------------------------------------------------------------

@app.get("/api/v1/locations", response_model=List[LocationOut])
def list_locations(state: Optional[str] = None, risk: Optional[str] = None,
                    q: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(Location)
    if state and state != "ALL":
        query = query.filter(Location.state == state)
    if risk and risk != "ALL":
        query = query.filter(Location.risk_level == risk)
    if q:
        like = f"%{q}%"
        query = query.filter(
            (Location.name.ilike(like)) | (Location.district.ilike(like))
        )
    return query.all()


@app.get("/api/v1/locations/{location_id}", response_model=LocationOut)
def get_location(location_id: str, db: Session = Depends(get_db)):
    loc = db.query(Location).filter(Location.id == location_id).first()
    if not loc:
        raise HTTPException(404, "Location not found")
    return loc


@app.post("/api/v1/locations", response_model=LocationOut)
def create_location(payload: LocationIn, db: Session = Depends(get_db)):
    state_code = payload.state[:3].upper()
    count = db.query(Location).filter(Location.state == payload.state).count() + 1
    new_id = f"LOC-{state_code}-{count:02d}"

    loc = Location(id=new_id, **payload.model_dump())
    _recompute_location_risk(loc)
    db.add(loc)
    db.commit()
    db.refresh(loc)
    _log_audit(db, "CREATE", new_id, f"Created location {payload.name}")
    return loc


@app.put("/api/v1/locations/{location_id}", response_model=LocationOut)
def update_location(location_id: str, payload: LocationIn, db: Session = Depends(get_db)):
    loc = db.query(Location).filter(Location.id == location_id).first()
    if not loc:
        raise HTTPException(404, "Location not found")
    for field, value in payload.model_dump().items():
        setattr(loc, field, value)
    loc.updated_at = datetime.utcnow()
    _recompute_location_risk(loc)
    db.commit()
    db.refresh(loc)
    _log_audit(db, "UPDATE", location_id, f"Updated location {payload.name}")
    return loc


@app.delete("/api/v1/locations/{location_id}")
def delete_location(location_id: str, db: Session = Depends(get_db)):
    loc = db.query(Location).filter(Location.id == location_id).first()
    if not loc:
        raise HTTPException(404, "Location not found")
    db.delete(loc)
    db.commit()
    _log_audit(db, "DELETE", location_id, "Deleted location")
    return {"deleted": location_id}


# ---------------------------------------------------------------------------
# Dashboard summary stats (drives the 8 stat cards on the Overview tab)
# ---------------------------------------------------------------------------

@app.get("/api/v1/stats/summary")
def summary_stats(db: Session = Depends(get_db)):
    locations = db.query(Location).all()
    sensors = db.query(SensorStation).all()
    historical_count = db.query(HistoricalLandslide).count()
    active_warnings = db.query(Warning).filter(Warning.active == True).count()  # noqa: E712

    def count_level(level):
        return sum(1 for l in locations if l.risk_level == level)

    online = sum(1 for s in sensors if s.status == "Online")
    return {
        "total_locations": len(locations),
        "critical_count": count_level("Critical"),
        "high_count": count_level("High"),
        "moderate_count": count_level("Moderate"),
        "low_count": count_level("Low"),
        "active_warnings": active_warnings,
        "sensors_online": online,
        "sensors_total": len(sensors),
        "historical_count": historical_count,
    }


# ---------------------------------------------------------------------------
# AI Risk Engine / What-If Simulator
# ---------------------------------------------------------------------------

@app.post("/api/v1/predict-landslide", response_model=SimulationOut)
def predict_landslide(payload: SimulationIn):
    past_landslide = payload.past_landslide_factor > 1.0
    result = predict(
        payload.rainfall_24h_mm, payload.slope_deg, payload.soil_moisture_pct,
        payload.displacement_mm, payload.geology, past_landslide, THRESHOLDS,
    )
    return result


@app.post("/api/v1/thresholds")
def update_thresholds(payload: ThresholdsIn, db: Session = Depends(get_db)):
    THRESHOLDS["low_upper"] = payload.low_upper
    THRESHOLDS["moderate_upper"] = payload.moderate_upper
    THRESHOLDS["high_upper"] = payload.high_upper

    # re-classify every location under the new thresholds
    for loc in db.query(Location).all():
        loc.risk_level = classify_risk(loc.risk_probability, THRESHOLDS)
    db.commit()
    _log_audit(db, "CONFIG", "thresholds", f"Updated thresholds: {THRESHOLDS}")
    return {"thresholds": THRESHOLDS}


# ---------------------------------------------------------------------------
# Sensors
# ---------------------------------------------------------------------------

@app.get("/api/v1/sensors")
def list_sensors(db: Session = Depends(get_db)):
    return db.query(SensorStation).all()


@app.post("/api/v1/sensors/refresh-live")
def refresh_sensors_from_sources(db: Session = Depends(get_db)):
    """
    Hooks into data_collection/imd_rainfall.py + isro_satellite.py to refresh
    rainfall and terrain fields for all locations from live external sources.
    Requires network access + (for the non-fallback path) API credentials.
    """
    from data_collection.imd_rainfall import bulk_update_locations_rainfall
    from data_collection.isro_satellite import bulk_update_locations_terrain

    rain_updated = bulk_update_locations_rainfall(db, Location)
    terrain_updated = bulk_update_locations_terrain(db, Location)

    for loc in db.query(Location).all():
        _recompute_location_risk(loc)
    db.commit()

    return {"rainfall_updated": rain_updated, "terrain_updated": terrain_updated}


# ---------------------------------------------------------------------------
# Warnings & Dispatch
# ---------------------------------------------------------------------------

@app.get("/api/v1/warnings", response_model=List[WarningOut])
def list_warnings(active_only: bool = True, db: Session = Depends(get_db)):
    query = db.query(Warning)
    if active_only:
        query = query.filter(Warning.active == True)  # noqa: E712
    return query.order_by(Warning.issued_at.desc()).all()


@app.post("/api/v1/warnings/broadcast")
def simulate_broadcast(location_id: str, db: Session = Depends(get_db)):
    from data_collection.historical_records import generate_cap_alert_payload

    loc = db.query(Location).filter(Location.id == location_id).first()
    if not loc:
        raise HTTPException(404, "Location not found")

    headline = f"{loc.risk_level} Landslide Warning — {loc.name}, {loc.state}"
    message = f"AI probability {loc.risk_probability}%. Refer to DEOC/SDMA advisory."
    payload = generate_cap_alert_payload(
        loc.name, loc.district, loc.state, loc.risk_probability, headline, message,
    )
    _log_audit(db, "BROADCAST", location_id, f"Simulated CAP broadcast: {headline}")
    return payload


# ---------------------------------------------------------------------------
# Historical Archive
# ---------------------------------------------------------------------------

@app.get("/api/v1/historical")
def list_historical(db: Session = Depends(get_db)):
    return db.query(HistoricalLandslide).all()


# ---------------------------------------------------------------------------
# Data Ingestion (CSV / Excel upload)
# ---------------------------------------------------------------------------

@app.post("/api/v1/upload")
async def upload_file(file: UploadFile = File(...), db: Session = Depends(get_db)):
    contents = await file.read()
    import io

    try:
        if file.filename.endswith(".csv"):
            df = pd.read_csv(io.BytesIO(contents))
        else:
            df = pd.read_excel(io.BytesIO(contents))
    except Exception as e:
        raise HTTPException(400, f"Could not parse file: {e}")

    required = {"name", "state", "district", "latitude", "longitude"}
    missing = required - set(c.lower() for c in df.columns)
    if missing:
        raise HTTPException(400, f"Missing required columns: {missing}")

    valid, invalid, duplicates = 0, 0, 0
    preview = []
    for _, row in df.iterrows():
        try:
            lat, lon = float(row["latitude"]), float(row["longitude"])
            existing = db.query(Location).filter(
                Location.latitude == lat, Location.longitude == lon
            ).first()
            if existing:
                duplicates += 1
                status = "Duplicate"
            else:
                valid += 1
                status = "Valid"
        except (ValueError, TypeError):
            invalid += 1
            status = "Invalid"
        preview.append({**row.to_dict(), "status": status})

    db.add(IngestionLog(
        file_name=file.filename, records_processed=len(df),
        status="Parsed", imported_by="admin",
    ))
    db.commit()

    return {
        "filename": file.filename,
        "valid": valid, "invalid": invalid, "duplicates": duplicates,
        "preview": preview[:50],  # cap preview size in the response
    }


# ---------------------------------------------------------------------------
# Admin: audit logs & ingestion history
# ---------------------------------------------------------------------------

@app.get("/api/v1/admin/audit-logs")
def audit_logs(db: Session = Depends(get_db)):
    return db.query(AuditLog).order_by(AuditLog.timestamp.desc()).limit(200).all()


@app.get("/api/v1/admin/ingestion-history")
def ingestion_history(db: Session = Depends(get_db)):
    return db.query(IngestionLog).order_by(IngestionLog.timestamp.desc()).limit(100).all()


@app.get("/")
def root():
    return {"status": "ok", "service": "NLEWS-NER API", "docs": "/docs"}
