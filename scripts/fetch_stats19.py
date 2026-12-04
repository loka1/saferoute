"""Download the DfT STATS19 collision CSVs and concatenate them into one training file.

Stdlib only (no pandas), so it can run before `ml/.venv` exists.

Usage (from the repository root, server not needed):

    python scripts\fetch_stats19.py
    python scripts\fetch_stats19.py --years 2021 2022 2023 2024 2025
    python scripts\fetch_stats19.py --out data\stats19-collisions-2021-2025.csv

Source (Open Government Licence v3, © Crown copyright, DfT):

    https://data.dft.gov.uk/road-accidents-safety-data/dft-road-casualty-statistics-collision-YYYY.csv

The combined file is **never committed** (agent.md §1.2). The published copy lives on the
repository's `stats19-2021-2025` release:

    gh release download stats19-2021-2025 -p stats19-collisions-2021-2025.csv -D data

Exit code 0 = file written and every required column present, 1 = something failed.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import urllib.error
import urllib.request
from pathlib import Path

BASE = "https://data.dft.gov.uk/road-accidents-safety-data/dft-road-casualty-statistics-collision-{year}.csv"
DEFAULT_YEARS = [2021, 2022, 2023, 2024, 2025]
DEFAULT_OUT = Path("data/stats19-collisions-2021-2025.csv")
TIMEOUT = 120

# ml/dataset.py::COLLISION_COLUMNS must all be present in the header
REQUIRED = [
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


def _download(year: int) -> bytes:
    url = BASE.format(year=year)
    request = urllib.request.Request(url, headers={"User-Agent": "saferoute-fetch-stats19"})
    print(f"GET  {url}")
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        if response.status != 200:
            raise SystemExit(f"{url} -> HTTP {response.status}")
        body = response.read()
    print(f"     {len(body) / 1_048_576:.1f} MiB")
    return body


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fetch + concatenate the DfT STATS19 collision CSVs"
    )
    parser.add_argument("--years", nargs="+", type=int, default=DEFAULT_YEARS)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--keep-yearly", action="store_true", help="keep the per-year CSVs too")
    args = parser.parse_args()

    args.out.parent.mkdir(parents=True, exist_ok=True)
    header: bytes | None = None
    rows = 0
    try:
        with args.out.open("wb") as sink:
            for year in sorted(args.years):
                body = _download(year)
                first, _, rest = body.partition(b"\n")
                if header is None:
                    header = first
                    missing = [name for name in REQUIRED if name.encode() not in header]
                    if missing:
                        raise SystemExit(f"missing columns in the {year} file: {missing}")
                    sink.write(first + b"\n")
                elif first != header:
                    raise SystemExit(f"{year} has a different header - cannot concatenate")
                body_rows = rest.count(b"\n")
                rows += body_rows
                sink.write(rest)
                print(f"     {year}: {body_rows:,} rows")
                if args.keep_yearly:
                    (args.out.parent / f"dft-road-collisions-{year}.csv").write_bytes(body)
    except (urllib.error.URLError, TimeoutError) as error:
        raise SystemExit(f"download failed: {error}") from error

    digest = hashlib.sha256(args.out.read_bytes()).hexdigest()
    print(f"file  : {args.out}")
    print(f"rows  : {rows:,}")
    print(f"sha256: {digest}")
    print("next  : ml\\.venv\\Scripts\\python ml\\train_severity.py --collisions " + str(args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
