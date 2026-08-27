"""schemas.py - Pydantic models for request validation & API responses."""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class LocationIn(BaseModel):
    name: str
    state: str
    district: str
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    rainfall_24h_mm: float = 0
    soil_moisture_pct: float = 0
    slope_deg: float = 0
    elevation_m: float = 0
    displacement_mm: float = 0
    geology: str = "weathered_shale"
    past_landslide: bool = False


class LocationOut(LocationIn):
    id: str
    risk_probability: float
    risk_level: str
    updated_at: datetime

    class Config:
        from_attributes = True


class SimulationIn(BaseModel):
    rainfall_24h_mm: float = Field(ge=0, le=500)
    soil_moisture_pct: float = Field(ge=0, le=100)
    slope_deg: float = Field(ge=0, le=90)
    displacement_mm: float = Field(ge=0, le=100)
    geology: str = "weathered_shale"
    past_landslide_factor: float = 1.0  # 1.3 if recurrent zone, else 1.0


class SimulationOut(BaseModel):
    probability: float
    risk_level: str
    confidence: float
    drivers: dict
    recommended_action: str


class ThresholdsIn(BaseModel):
    low_upper: float = 25
    moderate_upper: float = 50
    high_upper: float = 75


class WarningOut(BaseModel):
    id: int
    location_id: Optional[str]
    location_name: Optional[str]
    severity: str
    headline: str
    message: str
    issued_at: datetime
    active: bool

    class Config:
        from_attributes = True
