# NLEWS-NER Backend (SIH 2026 Prototype)

Python/FastAPI backend for the AI-Based Early Warning and Landslide Risk
Monitoring System — North Eastern Region.

## Quick start

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

# 1. Seed the database (24 NER locations, sensors, warnings)
python seed_data.py

# 2. (Optional) Train the ML risk model on synthetic data
python risk_engine.py

# 3. Run the API
uvicorn app:app --reload --port 8000
```

Then open **http://localhost:8000/docs** for interactive Swagger docs of every
endpoint, or point your existing frontend's `app.js` fetch calls at
`http://localhost:8000/api/v1/...`.

## What's real vs. simulated right now

This is a hackathon-stage prototype. Being upfront about this in your SIH
presentation will land better with judges than overclaiming:

| Component | Status |
|---|---|
| REST API, DB, CRUD, CSV/Excel ingestion, CAP alert generation | **Fully functional**, real code |
| Rule-based LSI risk formula | **Real, documented** weighted model (see `risk_engine.py`) |
| ML risk model (RandomForest) | Trained on **synthetic data** generated from the rule-based formula + noise — a placeholder for when you have real labeled events. Not yet trained on real GSI-confirmed landslide outcomes. |
| Seed location dataset | Real NER place names/coordinates; sensor/rainfall/slope **values are illustrative starting points**, not live readings |
| Historical Archive | 3 real, cited events (Tupul 2022, Mangan 2024, South Lhonak GLOF 2023) + 1 clearly-flagged illustrative placeholder |
| IMD rainfall collector | Works today via free Open-Meteo fallback (no key needed). Real IMD data via data.gov.in requires you to register for a free API key and find the right `resource_id`. |
| ISRO/Bhuvan terrain collector | Works today via free Open-Elevation fallback. Real Sentinel-2 imagery via Copernicus Data Space Ecosystem requires a free account + OAuth credentials. |
| GSI landslide inventory | **No public API exists.** Bhukosh (bhukosh.gsi.gov.in) is a manual GIS export tool. `gsi_landslide.ingest_gsi_csv()` is ready to load a real export the moment you get one. |

## Data collection modules (`data_collection/`)

- `imd_rainfall.py` — rainfall via data.gov.in (needs `IMD_API_KEY`) or Open-Meteo (no key)
- `isro_satellite.py` — slope/elevation via Bhuvan-equivalent proxy (Open-Elevation, no key) or real Sentinel-2 search via Copernicus (needs `COPERNICUS_CLIENT_ID`/`COPERNICUS_CLIENT_SECRET`)
- `gsi_landslide.py` — ingest a GSI Bhukosh CSV export, or seed 3 real + 1 illustrative NER events
- `historical_records.py` — CAP alert payload generation + data.gov.in disaster-relief dataset client

Set credentials via environment variables or a `.env` file (see `.env.example`).

Refresh all locations from live sources with:
```bash
curl -X POST http://localhost:8000/api/v1/sensors/refresh-live
```

## Suggested next steps for the SIH submission

1. **Get a real GSI export.** Email/contact GSI's Landslide Studies Division or
   pull what you can manually from Bhukosh for the 8 NER states — this is the
   single highest-value real-data upgrade you can make before demo day.
2. **Register data.gov.in + Copernicus credentials** so the "live" toggle in
   your pitch is actually live, not just architecturally ready.
3. **Once you have >100 real labeled events**, retrain `risk_engine.py`'s
   RandomForest on real data instead of the synthetic generator, and report
   real validation metrics (precision/recall on held-out events) rather than
   the placeholder 89.4%/91.2% confidence figures.
4. Add authentication (the Admin Portal currently has no auth middleware —
   fine for a demo, not for production; JWT via `fastapi-users` or similar is
   a reasonable next step).
5. Move from SQLite to PostgreSQL + PostGIS if you want real spatial queries
   (e.g. "sensors within 5km of this slope").

## Project structure

```
backend/
├── app.py                  # FastAPI application, all routes
├── database.py              # SQLAlchemy models + session
├── schemas.py                # Pydantic request/response models
├── risk_engine.py            # LSI formula + ML model training
├── seed_data.py               # Seeds 24 NER locations/sensors/warnings
├── data_collection/
│   ├── imd_rainfall.py        # IMD/rainfall collectors
│   ├── isro_satellite.py      # ISRO Bhuvan/Sentinel terrain collectors
│   ├── gsi_landslide.py       # GSI landslide inventory ingestion
│   └── historical_records.py  # NDMA/SDMA records + CAP alert builder
├── requirements.txt
└── README.md
```
