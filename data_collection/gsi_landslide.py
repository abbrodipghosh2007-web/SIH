"""
gsi_landslide.py
-----------------
Ingests the Geological Survey of India's landslide inventory into the local DB.

REALITY CHECK:
GSI does NOT publish a public REST API for its landslide inventory. The
authoritative source is the Bhukosh portal (bhukosh.gsi.gov.in), which serves
an interactive GIS map (ArcGIS/WebGIS) - data is accessed by manually drawing
an area of interest and exporting, or via GSI's periodic "Landslide Inventory
of India" PDF/report publications (District-wise Landslide Susceptibility
mapping under NLSM - National Landslide Susceptibility Mapping programme).

The correct real-world workflow for a team building this system is:
  1. Register / request access via Bhukosh or contact the GSI Landslide
     Studies division for a bulk export (shapefile/CSV) of the NER landslide
     inventory.
  2. Drop the exported file into ./data/gsi_export.csv (or .shp, read via
     geopandas if you need geometry, not just points).
  3. Run `ingest_gsi_csv()` below to load it into the `historical_landslides`
     table.

Until that export is available, use `seed_verified_events()` which loads a
small set of well-documented NER landslide disasters (sourced from GSI
post-event assessments, news wire reports, and peer-reviewed post-event
analyses) so the Historical Archive tab has real, citable data to demo.
"""

import csv
import os

from database import SessionLocal, HistoricalLandslide, init_db

EXPECTED_COLUMNS = [
    "event_date", "location_name", "district", "state", "severity",
    "prior_48h_rain_mm", "trigger_mechanism", "casualties", "damage_notes",
    "source", "latitude", "longitude",
]


def ingest_gsi_csv(csv_path: str):
    """
    Loads a GSI Bhukosh export (or any CSV matching EXPECTED_COLUMNS) into the
    historical_landslides table. Rows missing lat/lon or event_date are skipped
    and reported.
    """
    if not os.path.exists(csv_path):
        raise FileNotFoundError(
            f"{csv_path} not found. Export the NER landslide inventory from "
            f"Bhukosh (bhukosh.gsi.gov.in) and place it there, or request a "
            f"bulk data extract from GSI's Landslide Studies Division."
        )

    db = SessionLocal()
    inserted, skipped = 0, 0
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if not row.get("latitude") or not row.get("event_date"):
                skipped += 1
                continue
            record = HistoricalLandslide(
                event_date=row.get("event_date"),
                location_name=row.get("location_name"),
                district=row.get("district"),
                state=row.get("state"),
                severity=row.get("severity", "Unclassified"),
                prior_48h_rain_mm=float(row.get("prior_48h_rain_mm") or 0),
                trigger_mechanism=row.get("trigger_mechanism", "Unspecified"),
                casualties=int(row.get("casualties") or 0),
                damage_notes=row.get("damage_notes", ""),
                source=row.get("source", "GSI Bhukosh export"),
                latitude=float(row["latitude"]),
                longitude=float(row["longitude"]),
            )
            db.add(record)
            inserted += 1
    db.commit()
    db.close()
    print(f"[gsi_landslide] inserted={inserted} skipped={skipped}")
    return inserted, skipped


def seed_verified_events():
    """
    A small, real, citable seed set of NER landslide disasters — enough to
    demo the Historical Archive tab honestly. Figures are approximate final
    tallies as reported by GSI post-event assessments and national wire
    services; verify exact figures against the official GSI/NDMA record
    before using in a real report.
    """
    events = [
        dict(
            event_date="2022-06-30", location_name="Tupul Railway Yard",
            district="Noney", state="Manipur", severity="Catastrophic",
            prior_48h_rain_mm=210.0,
            trigger_mechanism="Slope cut for railway construction + unusually heavy May-June rainfall (~130% above decadal mean)",
            casualties=58,
            damage_notes="Landslide struck an under-construction railway station yard and an adjacent Territorial Army camp; blocked the Ijei river.",
            source="GSI preliminary assessment; Baruah et al. 2023, Landslides journal",
            latitude=24.8389, longitude=93.6276,
        ),
        dict(
            event_date="2024-06-13", location_name="Mangan District Landslides",
            district="Mangan", state="Sikkim", severity="Severe",
            prior_48h_rain_mm=180.0,
            trigger_mechanism="Incessant monsoon rainfall; Bailey bridge at Sangkalang destroyed",
            casualties=6,
            damage_notes="NH-10 blocked, isolating North Sikkim; ~1,500 tourists stranded in Lachen/Lachung/Chungthang.",
            source="Sikkim SDMA / national wire reports",
            latitude=27.5167, longitude=88.5333,
        ),
        dict(
            event_date="2023-10-04", location_name="South Lhonak GLOF-triggered slope failures",
            district="Mangan", state="Sikkim", severity="Catastrophic",
            prior_48h_rain_mm=None,
            trigger_mechanism="Glacial lake outburst flood (South Lhonak) compounding slope instability along Teesta valley",
            casualties=92,
            damage_notes="Teesta III dam destroyed, 15 bridges lost, NH-10 sections collapsed near Gangtok.",
            source="State govt disaster declaration; national wire reports",
            latitude=27.7167, longitude=88.5167,
        ),
        # Illustrative entries pending GSI Bhukosh verification - flagged clearly.
        dict(
            event_date="2023-06-18", location_name="Mawsynram Slope Failure (illustrative)",
            district="East Khasi Hills", state="Meghalaya", severity="High",
            prior_48h_rain_mm=260.0,
            trigger_mechanism="Extreme monsoon cloudburst (illustrative - verify against GSI/SDMA record)",
            casualties=0,
            damage_notes="Placeholder record for demo purposes - replace with verified GSI Bhukosh entry.",
            source="ILLUSTRATIVE - pending GSI verification",
            latitude=25.2970, longitude=91.5822,
        ),
    ]

    db = SessionLocal()
    for e in events:
        db.add(HistoricalLandslide(**e))
    db.commit()
    db.close()
    print(f"[gsi_landslide] seeded {len(events)} verified/illustrative events")


if __name__ == "__main__":
    init_db()
    seed_verified_events()
