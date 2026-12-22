"""Valencia, from two pages on Metrovalencia's site.

    Homepage          "Priority notices": delays, suspensions, weather warnings
    Service updates   lifts that are out of order, station by station

Both say which lines each notice is about. Only the metro lines are in the league
(L4, L6, L8 and L10 are trams).
"""

import re

from bs4 import BeautifulSoup

from .common import (SERVICE, Unreadable, clean, clear, incident, judge,
                     list_problems, minor, unknown)

LINES = ["L1", "L2", "L3", "L5", "L7", "L9"]
SITE = "metrovalencia.es"
NOTICES_URL = "https://www.metrovalencia.es/en/"
LIFTS_URL = "https://www.metrovalencia.es/en/service-updates/"

# How Metrovalencia labels its priority notices.
SERVICE_NOTICES = {"incidencia", "circulacion"}
WARNINGS = {"alerta_meteorologica", "medioambiental"}  # trains keep running unless it says so


def read(browser, **_):
    page = browser.new_page()

    page.goto(NOTICES_URL, wait_until="domcontentloaded", timeout=30_000)
    page.wait_for_selector("ul.js-lista-avisos-circulacion > li", state="attached", timeout=25_000)
    page.wait_for_timeout(500)
    notices = parse_notices(page.content())

    page.goto(LIFTS_URL, wait_until="domcontentloaded", timeout=30_000)
    lifts = parse_lifts(page.content())
    return combine(notices, lifts)


def combine(notices, lifts):
    readings = {}
    for line in LINES:
        incidents = [text for lines, kind, text in notices if line in lines and kind == "incident"]
        stations = [text for lines, kind, text in notices if line in lines and kind == "minor"]
        stations += [text for lines, text in lifts if line in lines]
        if incidents:
            readings[line] = incident(" · ".join(incidents))
        elif stations:
            readings[line] = minor(list_problems(stations))
        else:
            readings[line] = clear()
    return readings


def line_number(badge):
    """<span class="linea linea-3"> is L3."""
    found = re.search(r"\blinea-(\d+)\b", " ".join(badge.get("class", [])))
    return f"L{found[1]}" if found else None


def parse_notices(html):
    """[(lines, "incident" or "minor", text)] from the priority notices."""
    soup = BeautifulSoup(html, "html.parser")
    items = soup.select("ul.js-lista-avisos-circulacion > li.lista-avisos__item")
    if not items:  # with nothing to report, the list still holds "no traffic incidents"
        raise Unreadable("the notices haven't loaded")

    notices = []
    for item in items:
        category = re.sub(r"[\s-]+", "_", (item.get("data-categoria") or "").strip().lower())
        title = item.select_one(".aviso-title")
        text = clean(title.get_text(" ") if title else item.get_text(" "))
        if category in SERVICE_NOTICES:
            kind = judge(text)
        elif category in WARNINGS:
            kind = "incident" if SERVICE.search(text) else None
        else:
            kind = None
        if kind:
            lines = {line_number(badge) for badge in item.select("span.linea")}
            notices.append((lines or set(LINES), kind, text))
    return notices


def parse_lifts(html):
    """[(lines, "Station: what's wrong")] from the accessibility notices."""
    soup = BeautifulSoup(html, "html.parser")
    content = soup.select_one("article .post_content")
    if not content:
        raise Unreadable("the lift notices haven't loaded")

    # Each notice is a station name, then its line badges, then what's wrong.
    faults = []
    for part in content.select(".js-acciones-estacion, span.linea, .nombre-estacion"):
        classes = part.get("class", [])
        if "js-acciones-estacion" in classes:
            faults.append((set(), clean(part.get_text())))
        elif faults:
            lines, text = faults[-1]
            if "linea" in classes:
                lines.add(line_number(part))
            else:
                faults[-1] = (lines, f"{text}: {describe(clean(part.get_text(' ')))}")
    return faults


def describe(fault):
    """"Elevator failure Acceso C/ Colón, 33" -> "lift out of service (Acceso C/ Colón, 33)"."""
    where = re.sub(r"^Elevator failure\b", "", fault).strip()
    if where == fault:
        return fault
    return f"lift out of service ({where})" if where else "lift out of service"
