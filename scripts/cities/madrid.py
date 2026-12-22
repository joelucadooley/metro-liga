"""Madrid, from Metro de Madrid's page for each line.

Every page says how the line is running ("Normal traffic" or not) and lists its
stations, marking the ones that are closed or have a lift or escalator out.
"""

import time

from bs4 import BeautifulSoup

from .common import (Unreadable, clean, clear, first_sentence, incident,
                     list_problems, minor, unknown)

SITE = "metromadrid.es"
URL = "https://www.metromadrid.es/en/linea/"
PAGES = {
    "L1": "linea-1", "L2": "linea-2", "L3": "linea-3", "L4": "linea-4", "L5": "linea-5",
    "L6": "linea-6-circular", "L7": "linea-7", "L8": "linea-8", "L9": "linea-9",
    "L10": "linea-10", "L11": "linea-11", "L12": "linea-12-metrosur", "R": "ramal",
}
LINES = list(PAGES)

TIME_LIMIT = 100  # seconds for all 13 pages, so a slow site can't hold up the other cities


def read(browser, **_):
    page = browser.new_page()
    readings = {}
    started = time.monotonic()
    for line, slug in PAGES.items():
        try:
            if time.monotonic() - started > TIME_LIMIT:
                raise Unreadable("ran out of time")
            answer = page.goto(URL + slug, wait_until="domcontentloaded", timeout=20_000)
            if answer.status != 200:
                raise Unreadable(f"page answered {answer.status}")
            readings[line] = parse(page.content())
        except Exception as error:
            print(f"    {line}: {str(error).splitlines()[0]}")
            readings[line] = unknown(f"Can't read {SITE} right now")
    return readings


def parse(html):
    soup = BeautifulSoup(html, "html.parser")
    state = soup.select_one(".box__line-left .tit__line-state") or soup.select_one(".tit__line-state")
    stations = soup.select("li.list-line__element.accordion-item")
    if not state or not clean(state.get_text()) or not stations:
        raise Unreadable("no line status on the page")

    if "state--green" not in state.get("class", []):
        return incident(why(soup) or clean(state.get_text()))

    problems = [p for p in map(station_problem, stations) if p]
    return minor(list_problems(problems)) if problems else clear()


def why(soup):
    """The notice that explains why the line isn't running normally."""
    for box in soup.select(".box__incidencias"):
        if not box.find_parent("li"):
            text = box.select_one(".text__incidencia")
            return first_sentence(text.get_text(" ")) if text else None
    return None


def station_problem(station):
    """"Sol: lifts, escalators", "Bernabéu: closed" or None."""
    name = clean(station.select_one(".accordion-title").get_text())
    if any(clean(p.get_text()).lower() == "station closed"
           for p in station.select(".text__info-estacion")):
        return f"{name}: closed"
    if not station.select_one(".text__info-estacion--incidencias.color--red-state"):
        return None
    broken = []
    for heading in station.select(".box__incidencias .text__info-estacion--tit-icon"):
        kind = clean(heading.get_text()).lower()
        if kind and kind not in broken:
            broken.append(kind)
    return f"{name}: {', '.join(broken) or 'lifts or escalators'} out of service"
