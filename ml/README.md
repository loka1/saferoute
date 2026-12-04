# ml — offline training

Training only. **The backend never imports anything from this folder** and never installs
`requirements-ml.txt`; it loads the exported JSON and scores in pure Python.

```
ml/
  dataset.py            STATS19 loader (3 CSVs) + deterministic demo generator
  features.py           design matrix + export of the linear "terms" the backend reads
  train_severity.py     fit -> calibrate -> tune threshold -> export artifact + metadata
  build_hotspots.py     wrapper around the backend hotspot aggregation
  requirements-ml.txt   pandas, numpy, scikit-learn, optional lightgbm
```

## Contract

| File | Written by | Read by |
|---|---|---|
| `backend/models/features.json` | hand-written | `ml/features.py`, `ml/train_severity.py`, backend tests |
| `backend/models/severity_ksi.json` | `train_severity.py` | `backend/app/modules/predict/engine.py` |
| `backend/models/metadata.json` | `train_severity.py` | admin model page, docs |

Artifact = `intercept` + `terms[]` + Platt `calibration` + `threshold` + `metrics`.
Term kinds: `cyclic` (hour), `numeric` (speed_limit, centre/scale), `categorical` (one-hot).
Score = `sigmoid(a * (intercept + Σ term) + b)`.

## Commands (Windows)

```cmd
cd ml
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-ml.txt

rem 1) instant demo model (synthetic data, ~20 seconds)
.venv\Scripts\python train_severity.py --demo --demo-rows 60000

rem 2) real model from STATS19 CSVs (the downloader lives in scripts\, stdlib only)
cd ..
python scripts\fetch_stats19.py
cd ml
.venv\Scripts\python train_severity.py ^
  --collisions ..\data\stats19-collisions-2021-2025.csv ^
  --version 2026.12.4-real

cd ..\backend
.venv\Scripts\python -m flask --app run.py model-reload
```

## Verified on real data (2026-12-04)

513 801 collisions, 2021-2025; fit 2021-23 / calibrate 2024 / test 2025; runtime ~50 s.

| | demo (`--demo`, 60 k) | real STATS19 (513 k) |
|---|---|---|
| test pr_auc | 0.5198 | **0.3287** |
| test roc_auc | 0.6613 | 0.5809 |
| recall @ tuned threshold | 0.8317 | 0.7873 |
| precision | 0.4183 | 0.2855 |
| brier | 0.2131 | 0.1903 |
| threshold | 0.29 | 0.22 |

The real model is the committed artifact; the demo one is archived under
`backend/models/archive/`. Full write-up: [`../docs/08-dataset-and-retraining.md`](../docs/08-dataset-and-retraining.md).

Known limitation of the committed run: `prepare()` passes no vehicle CSV, so `transport_mode` is
`car` for every row. Call `dataset.load_stats19(collisions_csv, vehicle_csv)` yourself (or add a
`--vehicle` flag) if you want the real mode mix.

## Rules baked into the pipeline

1. **No leakage**: only pre-crash fields. `number_of_casualties`, police attendance and enhanced
   severity are excluded (listed in `features.json > excluded_leakage`).
2. **Time split**: fit on the earlier years, calibrate on the year before the test year, report on
   the last year. Never a random split.
3. **Recall-first threshold**: the highest threshold that still flags 80% of KSI collisions on the
   calibration year — a safety product must not miss serious injuries, and "flag everything" is
   useless.
4. **Served model is linear** so the backend stays dependency-free and every contribution is
   explainable. Random forest / LightGBM are trained for comparison and recorded in
   `metadata.json > comparison`; they are never served.
5. **Calibration** is Platt scaling fitted on the calibration year, exported as `a`/`b`.
