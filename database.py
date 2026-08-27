"""
database.py
------------
SQLAlchemy engine/session setup + ORM models for NLEWS-NER.

Uses SQLite for the prototype (file: nlews_ner.db). Swap SQLALCHEMY_DATABASE_URL
for a Postgres/PostGIS URL in production (recommended for real geospatial queries).
"""

from datetime import datetime
from sqlalchemy import (
    create_engine, Column, Integer, String, Float, DateTime, Boolean, Text
)
from sqlalchemy.orm import declarative_base, sessionmaker

SQLALCHEMY_DATABASE_URL = "sqlite:///./nlews_ner.db"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class Location(Base):
    __tablename__ = "locations"

    id = Column(String, primary_key=True, index=True)  # e.g. LOC-MEG-01
    name = Column(String, nullable=False)
    state = Column(String, nullable=False, index=True)
    district = Column(String, nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)

    rainfall_24h_mm = Column(Float, default=0.0)
    soil_moisture_pct = Column(Float, default=0.0)
    slope_deg = Column(Float, default=0.0)
    elevation_m = Column(Float, default=0.0)
    displacement_mm = Column(Float, default=0.0)
    geology = Column(String, default="weathered_shale")
    past_landslide = Column(Boolean, default=False)

    risk_probability = Column(Float, default=0.0)  # 0-100, computed
    risk_level = Column(String, default="Low")      # Low/Moderate/High/Critical

    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class SensorStation(Base):
    __tablename__ = "sensors"

    id = Column(String, primary_key=True, index=True)  # e.g. SEN-014
    location_id = Column(String, index=True)
    name = Column(String, nullable=False)
    sensor_type = Column(String, nullable=False)  # rain_gauge, inclinometer, extensometer, piezometer, soil_moisture
    latitude = Column(Float)
    longitude = Column(Float)
    last_reading = Column(Float)
    unit = Column(String)
    status = Column(String, default="Online")  # Online / Offline / Fault
    last_seen = Column(DateTime, default=datetime.utcnow)


class HistoricalLandslide(Base):
    __tablename__ = "historical_landslides"

    id = Column(Integer, primary_key=True, autoincrement=True)
    event_date = Column(String)
    location_name = Column(String)
    district = Column(String)
    state = Column(String)
    severity = Column(String)
    prior_48h_rain_mm = Column(Float)
    trigger_mechanism = Column(String)
    casualties = Column(Integer, default=0)
    damage_notes = Column(Text)
    source = Column(String)
    latitude = Column(Float)
    longitude = Column(Float)


class Warning(Base):
    __tablename__ = "warnings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    location_id = Column(String, index=True)
    location_name = Column(String)
    severity = Column(String)  # Watch / Advisory / Warning / Critical
    headline = Column(String)
    message = Column(Text)
    issued_at = Column(DateTime, default=datetime.utcnow)
    active = Column(Boolean, default=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, default=datetime.utcnow)
    user = Column(String, default="admin")
    action_type = Column(String)
    target_entity = Column(String)
    details = Column(Text)


class IngestionLog(Base):
    __tablename__ = "ingestion_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, default=datetime.utcnow)
    file_name = Column(String)
    records_processed = Column(Integer)
    status = Column(String)
    imported_by = Column(String, default="admin")


def init_db():
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
