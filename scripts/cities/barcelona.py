"""Barcelona, from TMB's metro status page.

The page lists only the lines that have something wrong, each with a "Traffic"
and a "Stations" block. A line that isn't listed is running normally.

The list is filled in after the page opens. Until then every line is shown with
nothing in it, which used to be mistaken for a network-wide shutdown. TMB prints
the time next to the list once it's ready, so we wait for that.
"""

import re

from bs4 import BeautifulSoup

from .common import (Unreadable, clean, clear, first_sentence, incident,
                     list_problems, minor, unknown)

LINES = ["L1", "L2", "L3", "L4", "L5", "L9N", "L9S", "L10N", "L10S", "L11"]
SITE = "tmb.cat"
URL = "https://www.tmb.cat/en/barcelona-transport/status-metro-network"

NO_INFO = {"", "info not available"}


def read(browser, **_):
    page = browser.new_page()
    page.goto(URL, wait_until="domcontentloaded", timeout=30_000)
    page.wait_for_function(
        "() => document.querySelector('#current_date')?.textContent.trim()", timeout=30_000)
    page.wait_for_timeout(1000)
    return parse(page.content())


def parse(html):
    soup = BeautifulSoup(html, "html.parser")
    ready = soup.select_one("#current_date")
    listed = soup.select_one("#network__lines-panel-vigents")  # "now", not "upcoming"
    if not listed or not ready or not clean(ready.get_text()):
        raise Unreadable("the status list hasn't loaded")

    readings = {line: clear() for line in LINES}
    for item in listed.select("li.network__lines-item"):
        link = item.select_one("[data-line]")
        name = link["data-line"] if link else None
        if name in readings:  # skips the Montjuïc funicular
            readings[name] = parse_line(item)
    return readings


def parse_line(item):
    traffic = item.select_one("[class*=acc-block1--]")
    stations = item.select_one("[class*=acc-block2--]")

    status = status_of(traffic)
    if status.lower() in NO_INFO:
        return unknown("TMB has no information for this line right now")
    if status.lower() != "normal service":
        # Sometimes the notice only repeats the status ("Part service").
        reasons = [text for text in sentences(traffic) if len(text.split()) > 3]
        return incident(f"{status}: {reasons[0]}" if reasons else status)

    problems = station_problems(stations)
    if problems:
        return minor(list_problems(problems, show=2))
    if status_of(stations).lower() not in NO_INFO | {"normal service"}:
        return minor("Station disruption")
    return clear()


def status_of(block):
    status = block.select_one(".line-status__status") if block else None
    return clean(status.get_text()) if status else ""


def sentences(block):
    """The written notices in a block, without the "From … to …" date lines."""
    texts = [clean(p.get_text()) for p in block.select(".line-status__content")]
    return [first_sentence(t) for t in texts if not re.match(r"From \d", t)]


def station_problems(block):
    """One "Station: what's wrong" per station, in the order TMB lists them."""
    problems, seen = [], set()
    for heading in block.select("h3.line-status__subtitle") if block else []:
        station = clean(heading.get_text())
        texts = []
        for sibling in heading.find_next_siblings():
            if sibling.name == "h3":
                break
            texts += sentences(sibling) if sibling.name == "div" else []
        if station in seen:
            continue
        seen.add(station)
        # A notice can have a short title in Catalan first; the full sentence is the longest.
        problems.append(f"{station}: {max(texts, key=len)}" if texts else station)
    return problems
