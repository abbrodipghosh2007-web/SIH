"""
seed_data.py
------------
Populates the database with a realistic starting dataset for all 8 NER states
so the frontend has data to render immediately (24 locations as shown in the
frontend's "Monitored Zones" stat card). Coordinates are approximate real
town/district locations; sensor/rainfall/slope values are illustrative
starting points, not live GSI/IMD readings (refresh those via the
data_collection modules once credentials are configured).
"""

import random
from database import SessionLocal, Location, SensorStation, Warning, init_db
from risk_engine import predict

random.seed(7)

# (id, name, state, district, lat, lon, base_rain, base_moisture, slope, elevation, disp, geology, past)
LOCATIONS = [
    ("LOC-MEG-01", "Mawsynram", "Meghalaya", "East Khasi Hills", 25.2970, 91.5822, 180, 82, 42, 1400, 14.2, "weathered_shale", True),
    ("LOC-MEG-02", "Sohra (Cherrapunji)", "Meghalaya", "East Khasi Hills", 25.2840, 91.7273, 165, 78, 39, 1484, 9.8, "weathered_shale", True),
    ("LOC-MEG-03", "Shillong-Guwahati Rd (NH-40)", "Meghalaya", "Ri-Bhoi", 25.6280, 91.8825, 90, 60, 33, 1050, 5.4, "fractured_sandstone", False),
    ("LOC-NAG-01", "NH-29 Kohima Bypass", "Nagaland", "Kohima", 25.6751, 94.1086, 155, 74, 44, 1444, 13.1, "weathered_shale", True),
    ("LOC-NAG-02", "Dimapur Foothills", "Nagaland", "Dimapur", 25.9091, 93.7266, 70, 55, 22, 260, 3.2, "alluvium", False),
    ("LOC-MAN-01", "Tupul Railway Zone", "Manipur", "Noney", 24.8389, 93.6276, 145, 80, 47, 1150, 15.6, "weathered_shale", True),
    ("LOC-MAN-02", "Imphal-Jiribam Highway", "Manipur", "Tamenglong", 24.9800, 93.4900, 100, 65, 35, 900, 7.0, "fractured_sandstone", False),
    ("LOC-SIK-01", "Mangan Highway (NH-10)", "Sikkim", "Mangan", 27.5167, 88.5333, 140, 76, 46, 1050, 11.4, "alluvium", True),
    ("LOC-SIK-02", "Chungthang-Lachung Rd", "Sikkim", "Mangan", 27.6167, 88.6500, 120, 70, 41, 1700, 8.9, "hard_gneiss", True),
    ("LOC-SIK-03", "Gangtok Ridge", "Sikkim", "East Sikkim", 27.3389, 88.6065, 85, 58, 28, 1650, 4.1, "hard_gneiss", False),
    ("LOC-ARU-01", "Bomdila-Tawang Rd", "Arunachal Pradesh", "West Kameng", 27.2645, 92.4159, 95, 62, 40, 2200, 6.5, "fractured_sandstone", False),
    ("LOC-ARU-02", "Itanagar Hill Slopes", "Arunachal Pradesh", "Papum Pare", 27.0844, 93.6053, 80, 57, 30, 400, 4.4, "weathered_shale", False),
    ("LOC-ARU-03", "Along-Pasighat Rd", "Arunachal Pradesh", "East Siang", 28.1667, 95.3333, 110, 68, 36, 300, 6.9, "alluvium", True),
    ("LOC-ASM-01", "Dima Hasao Hill Cut", "Assam", "Dima Hasao", 25.4670, 93.0170, 130, 72, 38, 780, 10.3, "weathered_shale", True),
    ("LOC-ASM-02", "Guwahati Nilachal Hill", "Assam", "Kamrup Metro", 26.1584, 91.7458, 60, 50, 20, 190, 2.0, "hard_gneiss", False),
    ("LOC-ASM-03", "Karbi Anglong Slopes", "Assam", "Karbi Anglong", 25.8167, 93.4333, 75, 55, 26, 500, 3.6, "fractured_sandstone", False),
    ("LOC-MIZ-01", "Aizawl City Slopes", "Mizoram", "Aizawl", 23.7271, 92.7176, 100, 66, 34, 1130, 6.8, "weathered_shale", True),
    ("LOC-MIZ-02", "Champhai Border Rd", "Mizoram", "Champhai", 23.4667, 93.3167, 88, 60, 31, 1600, 5.0, "fractured_sandstone", False),
    ("LOC-TRI-01", "Agartala-Sabroom Hwy", "Tripura", "South Tripura", 23.1645, 91.7047, 65, 52, 18, 60, 2.3, "alluvium", False),
    ("LOC-TRI-02", "Jampui Hills", "Tripura", "North Tripura", 24.0500, 92.2833, 78, 58, 27, 930, 3.9, "fractured_sandstone", False),
    ("LOC-MEG-04", "Jowai Slopes", "Meghalaya", "West Jaintia Hills", 25.4500, 92.2000, 92, 61, 29, 1380, 4.7, "hard_gneiss", False),
    ("LOC-NAG-03", "Wokha Ridge Rd", "Nagaland", "Wokha", 26.0989, 94.2650, 84, 59, 32, 1300, 4.9, "weathered_shale", False),
    ("LOC-MAN-03", "Ukhrul Hill Rd", "Manipur", "Ukhrul", 25.1167, 94.3667, 96, 63, 37, 1900, 6.1, "fractured_sandstone", False),
    ("LOC-ASM-04", "Barak Valley Cuts", "Assam", "Cachar", 24.8333, 92.7789, 72, 54, 24, 350, 3.1, "alluvium", False),
]

SENSOR_TYPES = [
    ("Automated Rain Gauge", "mm", "rain_gauge"),
    ("MEMS Inclinometer", "mm", "inclinometer"),
    ("Wire Extensometer", "mm", "extensometer"),
    ("Vibrating Wire Piezometer", "kPa", "piezometer"),
    ("TDR Soil Moisture Probe", "%", "soil_moisture"),
]


def seed():
    init_db()
    db = SessionLocal()

    # wipe existing (idempotent re-seed for dev use)
    db.query(Location).delete()
    db.query(SensorStation).delete()
    db.query(Warning).delete()
    db.commit()

    for (loc_id, name, state, district, lat, lon, rain, moisture, slope,
         elevation, disp, geology, past) in LOCATIONS:
        result = predict(rain, slope, moisture, disp, geology, past)
        loc = Location(
            id=loc_id, name=name, state=state, district=district,
            latitude=lat, longitude=lon,
            rainfall_24h_mm=rain, soil_moisture_pct=moisture, slope_deg=slope,
            elevation_m=elevation, displacement_mm=disp, geology=geology,
            past_landslide=past,
            risk_probability=result["probability"], risk_level=result["risk_level"],
        )
        db.add(loc)

        # 1-2 sensors per location
        for i, (sname, unit, stype) in enumerate(random.sample(SENSOR_TYPES, k=2)):
            sensor_id = f"SEN-{loc_id[4:]}-{i}"
            db.add(SensorStation(
                id=sensor_id, location_id=loc_id, name=f"{name} - {sname}",
                sensor_type=stype, latitude=lat + random.uniform(-0.01, 0.01),
                longitude=lon + random.uniform(-0.01, 0.01),
                last_reading=rain if stype == "rain_gauge" else disp,
                unit=unit, status="Online" if random.random() > 0.07 else "Offline",
            ))

        if result["risk_level"] in ("High", "Critical"):
            db.add(Warning(
                location_id=loc_id, location_name=f"{name} ({state})",
                severity=result["risk_level"],
                headline=f"{result['risk_level']} Landslide Risk — {name}, {state}",
                message=result["recommended_action"],
                active=True,
            ))

    db.commit()
    db.close()
    print(f"[seed_data] seeded {len(LOCATIONS)} locations, sensors, and warnings.")


if __name__ == "__main__":
    seed()
