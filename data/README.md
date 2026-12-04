# data/ — training data (not committed)

This folder holds the DfT STATS19 collision export used to train the severity model.
The CSV is **git-ignored on purpose** (`agent.md` §1.2: raw STATS19 is never committed).

| File | Rows | Size | sha256 |
|---|---|---|---|
| `stats19-collisions-2021-2025.csv` | 513 801 | 93 MiB / 97 669 586 B | `df0a4c5433fc64dd025ba45b449e98b78e2d47b693bcaa05a5d0f8c5919fb8dd` |

## Get it

```cmd
rem option A - rebuild from DfT (public, no key, Open Government Licence v3)
python scripts\fetch_stats19.py

rem option B - the exact file the committed model was trained on
gh release download stats19-2021-2025 -p stats19-collisions-2021-2025.csv -D data
```

Release: <https://github.com/loka1/saferoute/releases/tag/stats19-2021-2025> (the rebuild from DfT
is byte-identical: same header order, same year order, same sha256).

Source: `https://data.dft.gov.uk/road-accidents-safety-data/dft-road-casualty-statistics-collision-YYYY.csv`
(© Crown copyright, Department for Transport, Open Government Licence v3.0).

## Use it

```cmd
cd ml
.venv\Scripts\python train_severity.py --collisions ..\data\stats19-collisions-2021-2025.csv --version 2026.12.4-real
```

## Schema

`ml/dataset.py::COLLISION_COLUMNS` is the contract — 14 required columns:

```
collision_index, date, time, latitude, longitude, collision_severity, speed_limit, road_type,
junction_detail, light_conditions, weather_conditions, road_surface_conditions,
urban_or_rural_area, number_of_vehicles, number_of_casualties
```

`number_of_vehicles` / `number_of_casualties` are present for reference only and are **never** used as
features (post-crash leakage). `scripts/fetch_stats19.py` fails loudly if any of the 14 columns is
missing from the header.

## Do not use for the admin Collisions page

The 2 000 rows on `/admin/collisions` come from the deterministic seed
(`backend/app/modules/admin/seed.py::_seed_collisions`), not from this CSV. Nothing imports STATS19
into SQLite yet.

See [`docs/08-dataset-and-retraining.md`](../docs/08-dataset-and-retraining.md) for the full story,
metrics and caveats.
