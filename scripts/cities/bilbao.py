"""Bilbao, from Metro Bilbao's open data feed of notices.

https://www.metrobilbao.eus/en/open-data/dataset/notices

The feed names the station but not the line, so the stations are listed here.
Notices about lifts, stairs and entrances are station problems. Anything else is
about the service itself.
"""

import json
import re
import unicodedata
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

from .common import (Unreadable, clean, clear, incident, judge, list_problems, minor)

LINES = ["BIL_L1", "BIL_L2"]
SITE = "metrobilbao.eus"
URL = "https://cms.metrobilbao.eus/es/get/open_data/json/avisos/en"

STATION_TYPES = {"elevator_issue", "entrance_issue"}

BOTH = """Etxebarri, Bolueta, Basarrate, Santutxu, Zazpikaleak, Casco Viejo, Abando, Moyua,
    Eliptikoa, Indautxu, San Mames, Deustu, Sarriko, San Ignazio"""
ONLY_L1 = """Lutxana, Erandio, Astrabudua, Leioa, Lamiako, Areeta, Gobela, Neguri, Aiboa,
    Algorta, Bidezabal, Ibarbengoa, Berango, Larrabasterra, Sopela, Urduliz, Plentzia"""
ONLY_L2 = """Basauri, Ariz, Gurutzeta, Cruces, Ansio, Barakaldo, Bagatza, Urbinaga, Sestao,
    Abatxolo, Portugalete, Penota, Santurtzi, Kabiezes"""
ONLY_L3 = """Matiko, Uribarri, Zurbaranbarri, Txurdinaga, Otxarkoaga, Kukullaga"""


def plain(text):
    """Lower case, no accents, so "Peñota" and "Penota" match."""
    text = unicodedata.normalize("NFD", clean(text).lower())
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


STATIONS = {}
for names, on_lines in ((BOTH, {"BIL_L1", "BIL_L2"}), (ONLY_L1, {"BIL_L1"}),
                        (ONLY_L2, {"BIL_L2"}), (ONLY_L3, set())):  # L3 isn't in the league
    for station_name in names.split(","):
        STATIONS[plain(station_name)] = on_lines


def read(now, **_):
    request = urllib.request.Request(URL, headers={
        "User-Agent": "MetroLiga (+https://github.com/joelucadooley/metro-liga)"})
    with urllib.request.urlopen(request, timeout=30) as answer:
        return parse(answer.read().decode("utf-8"), now)


def parse(text, now):
    notices = json.loads(text).get("data")
    if not isinstance(notices, list):
        raise Unreadable("the notices feed has changed")

    incidents = {line: [] for line in LINES}
    problems = {line: [] for line in LINES}
    for notice in notices:
        title = clean(notice.get("title_en"))
        if not title or not is_current(notice, now):
            continue
        kind = "minor" if notice.get("type") in STATION_TYPES else judge(title)
        for line in lines_for(title) if kind else ():
            (incidents if kind == "incident" else problems)[line].append(title)

    readings = {}
    for line in LINES:
        if incidents[line]:
            readings[line] = incident(" · ".join(incidents[line]))
        elif problems[line]:
            readings[line] = minor(list_problems(problems[line]))
        else:
            readings[line] = clear()
    return readings


def is_current(notice, now):
    """Published, already started and not finished. The feed uses Spanish time."""
    local = now.astimezone(ZoneInfo("Europe/Madrid")).replace(tzinfo=None)

    def when(field):
        value = notice.get(field)
        return datetime.fromisoformat(value) if value else None

    start, end = when("publish_start_date"), when("publish_end_date")
    return (str(notice.get("is_published", "1")) == "1" and not notice.get("finished_at")
            and (not start or start <= local) and (not end or end >= local))


def lines_for(title):
    """The lines a notice is about: from the station it names, or both if it names none."""
    where = re.sub(r"\b(towards|direction)\s+[\w /-]+?(?= is\b| are\b|[.,]|$)", " ", plain(title))
    for text in (where, plain(title)):
        found = [lines for name, lines in STATIONS.items() if re.search(rf"\b{name}\b", text)]
        if found:
            return sorted(set().union(*found))
    line = re.findall(r"\b(?:line|l) ?([12])\b", plain(title))
    return sorted({f"BIL_L{n}" for n in line}) or LINES
