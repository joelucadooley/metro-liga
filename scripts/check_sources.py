#!/usr/bin/env python3
"""
Are we still getting real data from every city?

Looks at when each line was last read and fails if any of them has gone quiet, which
makes GitHub send an email. It runs once a day (.github/workflows/check-sources.yml),
because operators redesign their sites, and a scraper that stops working should say so
instead of quietly handing out points.
"""

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
TOO_LONG = timedelta(hours=3)

CITY = {"status": "Barcelona", "madrid_status": "Madrid", "valencia_status": "Valencia",
        "SVQ": "Sevilla", "BIL": "Bilbao", "MAL": "Málaga", "GRN": "Granada", "PMI": "Palma"}


def quiet_cities(data, now):
    """{city: [lines]} for every line that should be reporting and isn't."""
    quiet = {}
    for path in sorted(Path(data).glob("*.json")):
        for name, line in json.loads(path.read_text(encoding="utf-8"))["lines"].items():
            prefix, _, short = name.rpartition("_")
            city = CITY.get(prefix or path.stem, path.stem)
            read_at = line.get("readAt")
            if line.get("noSource"):
                state = "no source"
            elif read_at and now - datetime.fromisoformat(read_at) <= TOO_LONG:
                state = "ok"
            else:
                state = "QUIET"
                quiet.setdefault(city, []).append(short)
            print(f"{state:10} {city:10} {short:5} last read {read_at or 'never'}")
    return quiet


def main():
    quiet = quiet_cities(DATA, datetime.now(timezone.utc))
    if not quiet:
        print("\nEvery city is reporting.")
        return 0
    print("\n::error::No data from " + "; ".join(
        f"{city} ({', '.join(lines)})" for city, lines in quiet.items())
        + ". The latest 'Fetch Metro Status' run shows why.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
