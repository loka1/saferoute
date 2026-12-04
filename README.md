# SafeRoute · طريق آمن

```bash
git clone https://github.com/loka1/saferoute.git
cd saferoute
```


A mobile road-safety assistant: it tells you **how severe a road collision would be** at a place,
time and condition set — and shows where collisions cluster. English + Arabic (RTL).

| Part | Stack | Where |
|---|---|---|
| Mobile app (26 screens) | Flutter · BLoC · Dio · sqflite | `mobile/` |
| API | Flask · SQLite · JWT · OpenAPI | `backend/` |
| Admin panel (15 pages) | Flask · Jinja · cookie session + CSRF | `backend/app/templates/admin/` |
| ML | scikit-learn offline → JSON artifact, pure-Python inference | `ml/` → `backend/models/` |

Predictions come **only** from the local model artifact (or the documented rules fallback). The LLM
(OpenRouter `openrouter/free`, text only) never produces a number.

## Quick start (Windows)

```cmd
rem 1) backend
cd backend
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt -r requirements-dev.txt
copy .env.example .env
.venv\Scripts\python -m flask --app run.py db upgrade
.venv\Scripts\python -m flask --app run.py seed
.venv\Scripts\python run.py

rem 2) app (second terminal)
cd mobile
flutter pub get
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:5000/api/v1
```

Admin: <http://127.0.0.1:5000/admin> · `admin@saferoute.app` / `Admin12345`
API docs: <http://127.0.0.1:5000/openapi.json>

Smoke test against the running server: `python scripts\smoke.py` (stdlib, prints no tokens).

## Documentation

- [`docs/README.md`](docs/README.md) — index: product, architecture, data model, API
- [`docs/08-dataset-and-retraining.md`](docs/08-dataset-and-retraining.md) — dataset, retraining, metrics
- [`agent.md`](agent.md) — the rules this repo is built by (read before changing anything)
- [`docs/status.md`](docs/status.md) — what is verified and what is not
- [`INTAKE.md`](INTAKE.md) — the agreed scope in one page

## Model

`backend/models/severity_ksi.json` is version **`2026.12.4-real`**: fitted on **513 801 real DfT
STATS19 collisions, 2021-2025** (fit 2021-23, calibrate 2024, test 2025), `demo: false`. On the 2025
hold-out it scores recall 0.787, precision 0.286, pr_auc 0.329, roc_auc 0.581 at threshold 0.22.
Honest reading of those numbers: [`docs/08-dataset-and-retraining.md`](docs/08-dataset-and-retraining.md).

The synthetic artifact it replaced (60 k demo rows) is archived in `backend/models/archive/`. Retrain:

```cmd
rem 1) training data - 5 years, ~95 MB, public + no key (~40 s)
python scripts\fetch_stats19.py

rem 2) fit + calibrate + export
cd ml
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-ml.txt
.venv\Scripts\python train_severity.py --collisions ..\data\stats19-collisions-2021-2025.csv --version 2026.12.4-real

rem 3) serve it
cd ..\backend
.venv\Scripts\python -m flask --app run.py model-reload
```

The CSV is never committed (`agent.md` §1.2); `scripts/fetch_stats19.py` rebuilds it, or take the
`stats19-2021-2025` release asset. See [`ml/README.md`](ml/README.md) and [`data/README.md`](data/README.md).

## Honest state of the code

The backend runs: 102 tests pass, 90 % coverage, `db upgrade → seed → model-reload` verified, and
`scripts/smoke.py` passes 17 checks against a live server. The Flutter app has **never been
compiled** here (no SDK on the authoring machine) — expect a first-run `flutter analyze` pass.