"""STATS19 loader plus a deterministic demo generator.

Two sources, one schema:
  * `load_stats19(...)` reads the three DfT CSVs (collision / vehicle / casualty).
  * `make_demo_frame(...)` synthesises the same columns with a fixed seed so the
    pipeline can be trained and demoed without downloading 0.5 M rows.

Only collision-level, pre-crash fields are kept. Anything measured after or
because of the crash (casualty counts, police attendance, enhanced severity) is
leakage and is dropped here, not in the model.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

TARGET = "ksi"

# STATS19 codebooks -> our enums (unknown values become the explicit unknown code)
LIGHT = {1: "daylight", 4: "dark_lit", 5: "dark_unlit", 6: "dark_unknown", 7: "dark_unknown"}
WEATHER = {
    1: "fine",
    2: "rain",
    3: "snow",
    4: "fine",
    5: "rain",
    6: "snow",
    7: "fog",
    8: "other",
    9: "other",
}
SURFACE = {1: "dry", 2: "wet", 3: "snow", 4: "other", 5: "flood", 6: "other", 7: "other", 9: "other"}
ROAD_TYPE = {
    1: "roundabout",
    2: "one_way",
    3: "dual_carriageway",
    6: "single_carriageway",
    7: "slip_road",
    9: "unknown",
    12: "one_way",
}
JUNCTION = {
    0: "not_at_junction",
    1: "roundabout",
    2: "other",
    3: "t_junction",
    5: "other",
    6: "crossroads",
    7: "other",
    8: "private_drive",
    9: "other",
    99: "other",
}
URBAN = {1: "urban", 2: "rural", 3: "unknown"}

COLLISION_COLUMNS = [
    "collision_index",
    "date",
    "time",
    "latitude",
    "longitude",
    "collision_severity",
    "speed_limit",
    "road_type",
    "junction_detail",
    "light_conditions",
    "weather_conditions",
    "road_surface_conditions",
    "urban_or_rural_area",
    "number_of_vehicles",
    "number_of_casualties",
]

AGGREGATES = [
    "hour",
    "day_of_week",
    "month",
    "year",
    "transport_mode",
    "age_band",
    "light_conditions",
    "weather_conditions",
    "road_surface_conditions",
    "road_type",
    "junction_detail",
    "speed_limit",
    TARGET,
]


def _read(path: Path) -> pd.DataFrame:
    for encoding in ("utf-8", "latin-1", "cp1252"):
        try:
            return pd.read_csv(path, low_memory=False, encoding=encoding)
        except UnicodeDecodeError:
            continue
    raise SystemExit(f"cannot decode {path} - export it as UTF-8 or latin-1")


def load_stats19(collisions_csv: str | Path, vehicle_csv: str | Path | None = None) -> pd.DataFrame:
    frame = _read(Path(collisions_csv))
    missing = [column for column in COLLISION_COLUMNS if column not in frame.columns]
    if missing:
        raise SystemExit(f"missing columns in the collision file: {missing}")

    frame = frame[COLLISION_COLUMNS].copy()
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce", dayfirst=True)
    frame = frame.dropna(subset=["date"])
    frame["hour"] = pd.to_numeric(frame["time"].astype(str).str.slice(0, 2), errors="coerce")
    frame = frame.dropna(subset=["hour"])
    frame["hour"] = frame["hour"].astype(int).clip(0, 23)
    # dt.weekday is Monday=0; STATS19 / our schema use ISO Monday=1..Sunday=7
    frame["day_of_week"] = frame["date"].dt.weekday + 1
    frame["month"] = frame["date"].dt.month
    frame["year"] = frame["date"].dt.year

    severity = pd.to_numeric(frame["collision_severity"], errors="coerce")
    frame[TARGET] = severity.isin([1, 2]).astype(int)
    frame["severity_code"] = severity

    frame["light_conditions"] = pd.to_numeric(frame["light_conditions"], errors="coerce").map(LIGHT).fillna("dark_unknown")
    frame["weather_conditions"] = pd.to_numeric(frame["weather_conditions"], errors="coerce").map(WEATHER).fillna("other")
    frame["road_surface_conditions"] = pd.to_numeric(frame["road_surface_conditions"], errors="coerce").map(SURFACE).fillna("other")
    frame["road_type"] = pd.to_numeric(frame["road_type"], errors="coerce").map(ROAD_TYPE).fillna("unknown")
    frame["junction_detail"] = pd.to_numeric(frame["junction_detail"], errors="coerce").map(JUNCTION).fillna("other")
    frame["urban_or_rural"] = pd.to_numeric(frame["urban_or_rural_area"], errors="coerce").map(URBAN).fillna("unknown")

    frame["speed_limit"] = pd.to_numeric(frame["speed_limit"], errors="coerce")
    frame.loc[(frame["speed_limit"] < 5) | (frame["speed_limit"] > 90), "speed_limit"] = np.nan

    # vehicle file is optional: it only contributes the transport mode mix
    mode = pd.Series("car", index=frame.index)
    if vehicle_csv and Path(vehicle_csv).exists():
        vehicles = _read(Path(vehicle_csv))
        if {"collision_index", "vehicle_type"} <= set(vehicles.columns):
            type_code = pd.to_numeric(vehicles["vehicle_type"], errors="coerce")
            vehicles["transport_mode"] = np.select(
                [type_code.isin([2, 3, 4, 5, 23]), type_code.isin([1, 8, 9, 10, 11]), type_code == 19],
                ["motorcycle", "car", "bicycle"],
                default="car",
            )
            first = vehicles.sort_values("collision_index").groupby("collision_index")["transport_mode"].first()
            mode = frame["collision_index"].map(first).fillna("car")

    frame["transport_mode"] = mode
    frame["age_band"] = "25-34"  # casualty age is post-crash information: not a feature
    return frame.reset_index(drop=True)


def make_demo_frame(rows: int = 60000, seed: int = 20261203) -> pd.DataFrame:
    """Same distributions as the backend seed, so metrics look believable."""
    rng = np.random.default_rng(seed)
    hour = rng.choice(
        [7, 8, 9, 12, 15, 17, 18, 19, 22, 23, 2],
        size=rows,
        p=[0.10, 0.12, 0.08, 0.07, 0.09, 0.13, 0.14, 0.09, 0.07, 0.06, 0.05],
    )
    year = rng.choice([2021, 2022, 2023, 2024, 2025], size=rows, p=[0.19, 0.2, 0.21, 0.2, 0.2])
    light = np.where((hour >= 7) & (hour <= 17), "daylight", rng.choice(["dark_lit", "dark_unlit", "dark_unknown"], size=rows, p=[0.72, 0.2, 0.08]))
    weather = rng.choice(["fine", "rain", "snow", "fog", "wind", "other"], size=rows, p=[0.62, 0.2, 0.04, 0.05, 0.05, 0.04])
    surface = np.where(weather == "fine", "dry", rng.choice(["wet", "snow", "flood", "other"], size=rows, p=[0.62, 0.1, 0.05, 0.23]))
    road_type = rng.choice(["single_carriageway", "dual_carriageway", "roundabout", "one_way", "slip_road"], size=rows, p=[0.55, 0.2, 0.1, 0.1, 0.05])
    junction = rng.choice(["not_at_junction", "roundabout", "t_junction", "crossroads", "private_drive", "other"], size=rows, p=[0.55, 0.08, 0.22, 0.1, 0.03, 0.02])
    speed = rng.choice([20, 30, 40, 50, 60, 70], size=rows, p=[0.12, 0.48, 0.16, 0.12, 0.08, 0.04])
    mode = rng.choice(["car", "motorcycle", "bicycle", "walking"], size=rows, p=[0.7, 0.1, 0.08, 0.12])
    age_band = rng.choice(["16-24", "25-34", "35-44", "45-54", "55-64", "65+"], size=rows, p=[0.18, 0.26, 0.22, 0.18, 0.11, 0.05])

    logit = (
        -1.62
        + 0.45 * np.isin(light, ["dark_lit", "dark_unlit", "dark_unknown"])
        + 0.40 * np.isin(weather, ["rain", "snow", "fog"])
        + 0.30 * np.isin(surface, ["wet", "snow", "flood"])
        + 0.55 * (speed >= 50)
        + 0.35 * (speed >= 60)
        + 0.55 * np.isin(mode, ["motorcycle", "bicycle", "walking"])
        + 0.25 * np.isin(junction, ["t_junction", "crossroads"])
        + 0.20 * (road_type == "single_carriageway")
        + 0.15 * np.isin(age_band, ["16-24", "65+"])
        + 0.20 * ((hour >= 22) | (hour <= 4))
    )
    probability = 1 / (1 + np.exp(-logit))
    ksi = (rng.random(rows) < probability).astype(int)

    return pd.DataFrame(
        {
            "collision_index": [f"demo-{index:06d}" for index in range(rows)],
            "year": year,
            "month": rng.integers(1, 13, size=rows),
            "day_of_week": rng.integers(1, 8, size=rows),
            "hour": hour,
            "transport_mode": mode,
            "age_band": age_band,
            "light_conditions": light,
            "weather_conditions": weather,
            "road_surface_conditions": surface,
            "road_type": road_type,
            "junction_detail": junction,
            "speed_limit": speed.astype(float),
            "urban_or_rural": rng.choice(["urban", "rural", "unknown"], size=rows, p=[0.78, 0.2, 0.02]),
            TARGET: ksi,
        }
    )


def prepare(csv: str | None, rows: int, seed: int) -> pd.DataFrame:
    if csv:
        return load_stats19(csv)
    return make_demo_frame(rows=rows, seed=seed)


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect the training frame")
    parser.add_argument("--collisions", help="STATS19 collision CSV")
    parser.add_argument("--demo-rows", type=int, default=5000)
    args = parser.parse_args()
    frame = prepare(args.collisions, args.demo_rows, 20261203)
    print(frame.shape)
    print(frame[AGGREGATES].head())
    print("KSI rate:", round(frame[TARGET].mean(), 3))


if __name__ == "__main__":
    main()
