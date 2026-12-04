# 08 — Dataset, retraining, and where the numbers come from

**What it is:** where the accident data behind SafeRoute actually comes from, how the severity model
is trained from it, and the exact commands to reproduce the model that ships in this repository.

**Why it exists:** the first committed artifact was trained on synthetic data (`demo: true`). That is
fine for running the app out of the box, but a reader — or a supervisor reviewing the project — must
be able to see *which* data produced *which* number. This page is that record. It also answers the
"can I just grab a dataset from Hugging Face / GitHub?" question with evidence.

**How to use it:** read §2 if you are learning how the system works end to end, §3–§4 if you want to
retrain, §6 if you are writing about the project academically.

Related: #1

---

## 1. The record (saved 2026-12-04)

> Verbatim conclusion of the dataset survey, kept because it explains why the repo contains no CSV.

Searched, and then actually did it. Short answer: **HF/GitHub have no usable dataset for this schema;
the real data is on gov.uk and it works — I trained a real model from it in 50 s.**

### What's actually on HF (checked the live API)

| Dataset | Verdict |
|---|---|
| `mareloraby/uk_accidents_2015` | **empty repo** — only `.gitattributes`, no data |
| `nateraw/us-accidents` / `yuvidhepe/us-accidents-updated` | 1.15 GB US-Accidents (Kaggle mirror). Columns = `Severity 1-4, Start_Lat, Weather_Condition, Junction, Crossing…` — **no** `speed_limit`, `road_type`, `junction_detail`, `light/surface` codes → needs a whole new adapter in `ml/dataset.py` |
| `Raj31/motor-vehicle-accidents`, `M-ArslanArshad/Car_Accidents…` | 10 KB parquet / image data — toy or vision, not severity |
| `Open-Space-Reasoning/AccidentBench`, `pavitemple/Accident-Videos` | video/CCTV — irrelevant |
| search `stats19` | **zero datasets** on HF |

### GitHub

Nothing ships the CSVs (too big). `ropensci/stats19` (R) and `Mayazure/py-stats19` (Python) are
**downloaders/wrappers** that fetch from DfT — so GitHub only points at gov.uk anyway.

### The real source, which I used

```
https://data.dft.gov.uk/road-accidents-safety-data/dft-road-casualty-statistics-collision-YYYY.csv
```

19 MB/year, public, no key, Open Government Licence v3. Headers match
`ml/dataset.py::COLLISION_COLUMNS` exactly (all 14 required columns present, incl. `junction_detail`,
`urban_or_rural_area`).

What I did:

1. Downloaded 2021–2025 → `project code/data/stats19-collisions-2021-2025.csv` (94 MB, **513 801 rows**)
2. `ml/.venv` created, deps installed
3. **Fixed a real bug** in `ml/dataset.py:116` — `.dt.isoweekday()` doesn't exist in pandas 2.x →
   `dt.weekday + 1`
4. Trained: `train_severity.py --collisions ..\data\stats19-collisions-2021-2025.csv --version 2026.12.4-real`

### Result (real data, time split fit 2021-23 / calib 2024 / test 2025)

```
rows 513801   KSI rate 0.242   "demo": false
TEST  n=101525  recall 0.787  precision 0.286  f1 0.419  roc_auc 0.581  pr_auc 0.329  brier 0.190
CALIB recall 0.801  precision 0.274   threshold 0.22
benchmarks: random_forest pr_auc 0.336, lightgbm 0.336  (linear served model is competitive)
```

The served linear scorecard loads fine in the backend engine (`version 2026.12.4-real, loaded: True`).

Lower than the demo model's 0.52 pr_auc — expected: the demo data was generated from an almost-linear
formula, real STATS19 is not.

### Caveats

- **`transport_mode` is all "car"** for this run (no vehicle CSV passed). Downloading
  `…-vehicle-2021..2025.csv` would make that feature real.
- Retraining still won't fill the admin **Collisions** page — that is the 2000 seeded rows; it needs a
  separate importer.

---

## 2. How the system works, end to end (student path)

Two datasets exist in this project, and confusing them is the usual mistake:

| Dataset | Rows | Where it lives | What it feeds |
|---|---|---|---|
| **Training data** (real STATS19, or synthetic `--demo`) | 513 801 (or 60 000 demo) | `data/stats19-collisions-*.csv` — **never committed** | `ml/` → the model artifact |
| **Demo database** (seeded) | 2 000 collisions, 5 users, 25 areas … | `backend/instance/saferoute.sqlite3` (`flask seed`) | admin panel pages, hotspot map, app lists |

They never touch each other. The admin **Collisions** page reads the SQLite table
(`backend/app/modules/collisions/models.py`), filled by `_seed_collisions()` in
`backend/app/modules/admin/seed.py:249` — a deterministic generator (`SEED_RANDOM_SEED=20261203`),
`source_ref` = `seed-00001 … seed-02000`. The model reads the CSV at *training* time only; at runtime
it reads `backend/models/severity_ksi.json`.

```
 DfT STATS19 CSVs (2021-2025)          scripts/fetch_stats19.py
            │                                    │
            ▼                                    ▼
 ml/dataset.py  load_stats19()  ──► data/stats19-collisions-2021-2025.csv
            │  (leakage columns dropped here: casualties, police attendance, enhanced severity)
            ▼
 ml/features.py  DesignEncoder  ──► one-hot + cyclic design matrix (46 columns)
            │
            ▼
 ml/train_severity.py
   1. fit   2021-2023  logistic regression
   2. calib 2024       Platt scaling + recall-first threshold (80 % KSI recall)
   3. test  2025       reported in metadata.json, never used for fitting
   4. export ──► backend/models/severity_ksi.json  +  metadata.json
            │
            ▼
 backend/app/modules/predict/engine.py   SeverityModel.score()  (pure Python, no sklearn)
            │  score = sigmoid(a * (intercept + Σ terms) + b) * 100 → risk_score 0-100
            │  risk_band: < 35 safe · 35-64 caution · >= 65 danger
            ▼
 POST /api/v1/predict  ──►  Flutter app (predict screen, best time, weekly report)
                      └──►  admin /predictions history, /model registry
```

Key files a reviewer will ask about:

| Question | Answer |
|---|---|
| What exactly is a prediction? | KSI probability for a *place + time + conditions*, never "will I crash". `docs/00-overview.md` |
| Why is the served model linear? | The backend must score in pure Python with no numpy/sklearn. `docs/decisions/` ADR on the ML artifact |
| Where is leakage prevented? | `backend/models/features.json > excluded_leakage`, enforced by `ml/dataset.py` and `backend/tests/unit/test_feature_contract.py` |
| How is "serious" defined? | STATS19 `collision_severity` 1 (fatal) or 2 (serious) → `ksi = 1` |
| Why 80 % recall? | `_best_threshold()` in `ml/train_severity.py` — a safety product must not miss serious injuries |
| Why time split, not random? | The test year must be later than the fit years, otherwise the metric leaks the future |
| Where does the app's text come from? | `backend/app/modules/ai/` — OpenRouter `openrouter/free`, and it **never** produces a number |

---

## 3. Reproduce the model that ships here

Prerequisites: Python 3.10+, from the repository root (`saferoute\`). Shell is `cmd`.

```cmd
rem 1) data - 5 years, ~95 MB, verifies every required column
python scripts\fetch_stats19.py

rem or take the published copy of the exact file used here
gh release download stats19-2021-2025 -p stats19-collisions-2021-2025.csv -D data
```

```cmd
rem 2) training environment (never installed by the backend)
cd ml
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-ml.txt
```

```cmd
rem 3) train - fit 2021-23, calibrate 2024, test 2025
.venv\Scripts\python train_severity.py --collisions ..\data\stats19-collisions-2021-2025.csv --version 2026.12.4-real
```

```cmd
rem 4) serve it
cd ..\backend
.venv\Scripts\python -m flask --app run.py model-reload
.venv\Scripts\python -m flask --app run.py model-activate 2026.12.4-real
```

On Linux/macOS the same commands with `python3 -m venv .venv`, `.venv/bin/python` and `data/…` paths
were used to verify this page.

Optional, to make `transport_mode` real instead of always `car`:

```cmd
curl -LO https://data.dft.gov.uk/road-accidents-safety-data/dft-road-casualty-statistics-vehicle-2025.csv
```

`ml/train_severity.py` does not take a `--vehicle` flag for the collision file it loads; `dataset.prepare()`
calls `load_stats19(collisions)` without the optional vehicle argument, so pass it in code
(`load_stats19(collisions_csv, vehicle_csv)`) or extend the CLI if you need it.

Synthetic model (no download, ~20 s) — the previous committed artifact, kept for reference:

```cmd
.venv\Scripts\python train_severity.py --demo --demo-rows 60000 --version 2026.12.03
```

---

## 4. The model that is committed now

`backend/models/severity_ksi.json` — version **2026.12.4-real**, `demo: false`.

| Split | Rows | Year(s) | Purpose |
|---|---|---|---|
| fit | 311 349 | 2021-2023 | logistic regression weights |
| calibration | 100 927 | 2024 | Platt `a`/`b`, threshold |
| test | 101 525 | 2025 | reported only |

| Metric (2025 hold-out) | Value |
|---|---|
| KSI base rate | 0.2624 |
| recall | 0.7873 |
| precision | 0.2855 |
| f1 | 0.4191 |
| roc_auc | 0.5809 |
| pr_auc | 0.3287 |
| brier | 0.1903 |
| threshold | 0.22 |
| random forest (benchmark, not served) | pr_auc 0.3363 |
| lightgbm (benchmark, not served) | pr_auc 0.3363 |

The demo artifact it replaced is kept for comparison in
`backend/models/archive/severity_ksi.demo-2026.12.03.json` (+ its `metadata.…json`): 60 000 rows,
`demo: true`, test pr_auc 0.5198. The gap between 0.33 and 0.52 is the whole lesson — synthetic data
built from a near-linear formula is easy, real roads are not.

---

## 5. Where the data file lives

| Thing | Location |
|---|---|
| Training CSV (93 MiB, 513 801 rows) | `data/stats19-collisions-2021-2025.csv` — **git-ignored**, see `data/README.md` |
| Published copy | GitHub Release [`stats19-2021-2025`](https://github.com/loka1/saferoute/releases/tag/stats19-2021-2025), asset `stats19-collisions-2021-2025.csv` (97 669 586 bytes) |
| sha256 | `df0a4c5433fc64dd025ba45b449e98b78e2d47b693bcaa05a5d0f8c5919fb8dd` — a fresh `scripts/fetch_stats19.py` run reproduces it byte for byte |
| Downloader | `scripts/fetch_stats19.py` (stdlib only, ~60 s for five years) |

`agent.md` §1.2 forbids committing raw STATS19 CSVs, so the file is a release asset, not a git blob.
Model artifacts (8 KB) *are* committed — that is how a clean clone predicts without pandas.

---

## 6. Notes for an academic write-up

What is defensible in this repository:

- Time-ordered split with a held-out final year, no random shuffle — §3 of the training script.
- Only pre-crash features; the leakage list is machine-checked by a test.
- Calibration and threshold tuning on a separate year from the test year.
- Two non-linear benchmarks recorded in `metadata.json` so the linear model's cost is visible.
- Every metric in §4 is reproducible with the commands in §3 (same seed `20261203`).

What is **not** defensible yet, and should be stated as a limitation:

- Real model pr_auc is 0.33 at a 0.26 base rate — ≈ 1.25× lift. Useful for ranking, weak for
  individual decisions.
- `transport_mode` is constant in the committed run (no vehicle table).
- No spatial features yet; location enters only through the hotspot map, not the severity score.
- The demo database (2 000 rows) is synthetic and unrelated to the model's training data.
- Recall 0.79 means one in five serious collisions is still below the "caution" line.

## Related

- `docs/04-architecture.md` — where the ML layer sits in the backend
- `docs/decisions/` — why a linear artifact is served
- `docs/status.md` — verification table
- `ml/README.md` — training contract
