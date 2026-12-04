# Changelog

User-visible changes, newest first. Link the issue and PR.

## Unreleased

- **feat(ml)**: the served severity model is now **trained on real DfT STATS19 data** — 513 801
  collisions, 2021-2025 (fit 2021-23, calibrate 2024, test 2025). `backend/models/severity_ksi.json`
  is version `2026.12.4-real`, `demo: false`: recall 0.787, precision 0.286, pr_auc 0.329,
  roc_auc 0.581 on the 2025 hold-out. The synthetic artifact it replaced is kept in
  `backend/models/archive/`. New page: `docs/08-dataset-and-retraining.md`.
- **fix(ml)**: `ml/dataset.py` used `DatetimeIndex.isoweekday()`, which does not exist in pandas 2.x,
  so the STATS19 loader crashed before training — now `dt.weekday + 1` (identical ISO numbering).
- **feat(scripts)**: `scripts/fetch_stats19.py` — stdlib downloader that concatenates the five DfT
  collision CSVs, verifies the 14 required columns and prints the sha256. The 94 MB file itself is a
  release asset (`stats19-2021-2025`), never a git blob (agent.md §1.2).
- **docs**: `data/README.md` (dataset provenance, licence, checksum) and the dataset/retraining page,
  including the tool-by-tool survey of Hugging Face and GitHub that ruled both out.

- **feat(mobile)**: pixel-parity pass — the app now draws edge to edge and every page starts on
  the mockup's 54px rhythm, so screens no longer sit ~24px high; the map painter gained the four
  radial hotspot glows from the mockups; block structure now measures **0.94 mean, 48/52 renders
  >= 0.90** (`scripts/ui_blueprint.py`), with a side-by-side review gallery
  (`scripts/ui_gallery.py` -> `design/gallery/index.html`).
- **fix(mobile)**: the shipped fonts were Latin-only subsets — the "IBM Plex Sans Arabic" files
  contained zero Arabic glyphs, so every Arabic screen rendered tofu boxes. Replaced with the real
  faces from `google/fonts` (890 glyphs, 252 Arabic) plus static Inter instances cut from the
  variable font.
- **fix(mobile)**: `app_localizations.dart` had 34 duplicate keys (a line-inserting merge ran
  twice) which stopped the app from compiling; both maps are now generated from
  `strings_source.json` (379 keys), and `scripts/merge_pending_strings.py` regenerates them instead
  of inserting lines, so it cannot corrupt them again.
- **test(mobile)**: render harness now feeds the mockups' own sample data (five best hours, a
  24-minute arrival past two danger spots) so the parity score measures layout, not fixtures;
  118 tests pass, `flutter analyze` clean.
- **feat(mobile)**: every screen rebuilt 1:1 from the HTML mockups — design tokens (50 colours,
  20 radii, Inter + IBM Plex Sans Arabic), the map screen redrawn from the mockup SVG, and the
  mockups rendered to HTML/PNG (`scripts/render_design.py`) as the comparison target.
- **test(mobile)**: 100 % design-token parity per screen (`scripts/verify_ui_parity.py`), a device
  screenshot harness for all 26 screens in EN + AR (`integration_test/screens_test.dart`), and
  widget render tests that lifted coverage to 67 %.
- **feat(admin)**: admin panel rebuilt on AdminLTE 4 (vendored) with SafeRoute theming.
- **fix(mobile)**: `Localizations.localeOf` called from `initState` (alerts, weekly report, trip
  summary) and an infinite-height `Row` in the compare screen — both found by the device harness.
- **fix(mobile)**: ISO dates kept ASCII digits under the Arabic locale, so `/predict/best-time`
  no longer returns 422.
- **Docs**: rules, skills, INTAKE, 35-page documentation set, issue map.
- **Chore**: CI workflows, issue/PR templates, secret + coverage + smoke scripts.
- **feat(ml)**: training pipeline (`ml/`), model contract, artifact export, hotspot builder.
- **feat(backend)**: Flask app factory, auth, predict, hotspots, trips, admin panel.
- **feat(mobile)**: Flutter app with 26 screens, EN + AR, BLoC, offline cache.

## 1.0.0 — 2026-12-03

- Repository created from the app-bootstrap kit (v1.0.0).
- Status: scaffold + documentation; feature issues #2–#16 open.
