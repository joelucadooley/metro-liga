#!/usr/bin/env python3
"""
Reads every operator's site once and updates the league files in data/.

    python scripts/update.py                         all cities
    python scripts/update.py --dry-run               read and print, save nothing
    python scripts/update.py --dry-run madrid palma  just these cities

GitHub runs this every five minutes (.github/workflows/fetch-status.yml).
"""

import argparse
import time
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

import league
from cities import barcelona, bilbao, granada, madrid, malaga, palma, sevilla, valencia
from cities.common import Busy, brief, unknown

DATA = Path(__file__).resolve().parent.parent / "data"

LEAGUES = {
    "status.json": [barcelona],
    "madrid_status.json": [madrid],
    "valencia_status.json": [valencia],
    "segunda_status.json": [sevilla, bilbao, malaga, granada, palma],
}

TRIES = 2
TOO_SLOW = 45  # seconds. After a first try this slow, don't spend as long again.
# Reading a page only needs its text, so don't make the operators serve the rest.
SKIP = {"image", "media", "font"}


def name_of(city):
    return city.__name__.split(".")[-1]


def read_city(city, chromium, now, memory):
    """One city's readings. If its site can't be read, its lines come back as unknown."""
    started = time.monotonic()
    for attempt in range(1, TRIES + 1):
        browser = chromium.new_context(
            locale="en-GB", extra_http_headers={"Accept-Language": "en-GB,en;q=0.9"})
        browser.route("**/*", lambda route: route.abort()
                      if route.request.resource_type in SKIP else route.continue_())
        try:
            local = now.astimezone(league.SPAIN)
            return city.read(browser=browser, now=now, local=local, memory=memory,
                             is_open=league.counts_now(local))
        except Busy as error:
            print(f"    {brief(error)}")
            break
        except Exception as error:
            print(f"    try {attempt}: {brief(error)}")
        finally:
            browser.close()
        if time.monotonic() - started > TOO_SLOW:
            break
    return {line: unknown(f"Can't read {city.SITE} right now") for line in city.LINES}


def main():
    parser = argparse.ArgumentParser(description="Read every operator's site and update data/.")
    parser.add_argument("cities", nargs="*", help="only these cities, e.g. madrid palma")
    parser.add_argument("--dry-run", action="store_true", help="print the readings, save nothing")
    options = parser.parse_args()
    now = datetime.now(timezone.utc)

    with sync_playwright() as playwright:
        chromium = playwright.chromium.launch()
        for filename, cities in LEAGUES.items():
            path = DATA / filename
            try:
                table = league.load(path, [line for city in cities for line in city.LINES])
                readings = {}
                for city in cities:
                    if options.cities and name_of(city) not in options.cities:
                        continue
                    print(f"{name_of(city).title()}")
                    memory = table["memory"].setdefault(name_of(city), {})
                    found = read_city(city, chromium, now, memory)
                    for line, reading in found.items():
                        print(f"  {line:7} {reading['severity']:9} {reading['description'] or ''}")
                    readings.update(found)
                if not options.dry_run:
                    league.update(table, readings, now)
                    for city in cities:
                        for line in city.LINES:  # lets the site and the daily check know
                            table["lines"][line]["noSource"] = not getattr(city, "HAS_SOURCE", True)
                    league.save(path, table)
            except Exception as error:  # one broken file can't stop the other leagues
                print(f"  {filename} not updated: {brief(error)}")
        chromium.close()


if __name__ == "__main__":
    main()
