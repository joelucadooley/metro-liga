"""Sevilla, from the "Próximos trenes" page on Metro de Sevilla's site.

Opening the page for a station loads two things: the current service incident, if there
is one, and which of that station's lifts and escalators are working.

The site answers "too many requests" very quickly, so each run opens just one page, for
one station, and the stations take turns. That's about an hour and a half for the whole
line. A lift has to be out two turns running to count. Lifts are only looked at while
the metro is open, because at night they're all switched off.
"""

import re
from datetime import datetime, timedelta

from .common import (Busy, Unreadable, brief, clean, clear, for_display_only, incident,
                     judge, list_problems, minor)

LINES = ["SVQ_L1"]
SITE = "metro-sevilla.es"
URL = "https://www.metro-sevilla.es/proximos"

# In order along the line. The two end stations, Ciudad Expo and Olivar de Quintos,
# are left out because the site has no lift data for them.
STATIONS = {
    "CA": "Cavaleri", "JA": "San Juan Alto", "JB": "San Juan Bajo", "BI": "Blas Infante",
    "PP": "Parque de los Príncipes", "PC": "Plaza de Cuba", "PJ": "Puerta Jerez",
    "PS": "Prado de San Sebastián", "SB": "San Bernardo", "NE": "Nervión",
    "GP": "Gran Plaza", "MA": "1º de Mayo", "AM": "Amate", "LP": "La Plata",
    "CO": "Cocheras", "UP": "Pablo de Olavide", "CQ": "Condequinto", "MQ": "Montequinto",
    "EU": "Europa",
}
IGNORED = {"JB AS03", "CO AS03", "CO AS04"}  # the operator's own page leaves these out

# The links to open, one per run (?acr=CA). The site's own links are off by one after
# Cocheras: the one for Condequinto shows Pablo de Olavide, and so on. So we note down
# whichever station answers, and the last stop's link is here to reach Europa.
LINKS = [*STATIONS, "OQ"]

LIFT_HOURS = range(8, 22)
LIFTS_LAST = timedelta(hours=14)  # long enough to carry last night's result to the morning
ENOUGH = 15                       # stations we need to know about before the day counts


def read(browser, now, local, memory, is_open=True, **_):
    link = next_link(memory) if is_open and local.hour in LIFT_HOURS else None

    wanted = {"incident": "/incidenciasmetro/"}
    if link:
        wanted["lifts"] = "/estados-tce/"
    answers = {}

    def listen(response):
        for name, address in wanted.items():
            # The page asks for some things twice. One good answer is all we need.
            if address in response.url and (response.status == 200 or name not in answers):
                answers[name] = response
            # It starts by getting itself a visitor's pass. Without one, nothing else follows.
            if "/auth/" in response.url and response.status == 429:
                answers.setdefault(name, response)

    page = browser.new_page()
    page.on("response", listen)
    page.goto(f"{URL}?acr={link}" if link else URL, wait_until="domcontentloaded", timeout=30_000)
    for _ in range(80):  # up to 20 seconds
        if all(name in answers and answers[name].status == 200 for name in wanted):
            break
        page.wait_for_timeout(250)

    notice = parse_incident(body_of(answers.get("incident"), "the incident feed"))
    if link:
        try:
            answer = answers.get("lifts")
            devices = parse_lifts(body_of(answer, f"the link for {link}"))
            remember(memory, station_in(answer.url), devices, now)
        except Exception as error:
            print(f"    lifts: {brief(error)}")
    return {"SVQ_L1": combine(notice, memory, now)}


def next_link(memory):
    """Whose turn it is. Counts every try, so one silent station can't hold up the rest."""
    turn = memory.get("turns", 0)
    memory["turns"] = turn + 1
    return LINKS[turn % len(LINKS)]


def station_in(address):
    """The station an answer is about: ".../estados-tce/NE/" is Nervión."""
    return re.search(r"/estados-tce/(\w+)/", address)[1]


def body_of(answer, what):
    if not answer:
        raise Unreadable(f"no answer from {what}")
    if answer.status == 429:
        raise Busy(f"{what} says we're asking too often")
    if answer.status != 200:
        raise Unreadable(f"{what} answered {answer.status}")
    return answer.json()


def parse_incident(feed):
    """(kind, text) for the notice the site is showing, or (None, None)."""
    results = feed.get("results") if isinstance(feed, dict) else None
    if not isinstance(results, list):
        raise Unreadable("the incident feed has changed")
    if not results:
        return None, None
    text = clean(re.sub(r"<[^>]+>", " ", results[0].get("incidencia") or ""))
    return (judge(text), text) if text else (None, None)


def parse_lifts(answer):
    """{"AS01": True if it works} for each lift (AS) and escalator (ES) at a station."""
    if not isinstance(answer, list):
        raise Unreadable("the lift data has changed")
    return {d["Dispositivo"]: d.get("Valor") == "true" for d in answer
            if f"{d['AcrEstacion']} {d['Dispositivo']}" not in IGNORED}


def remember(memory, code, devices, now):
    """Keep what's broken now, and what was already broken last time round."""
    stations = memory.setdefault("stations", {})
    before = stations.get(code, {}).get("broken", [])
    broken = sorted(device for device, works in devices.items() if not works)
    stations[code] = {
        "at": now.isoformat(timespec="seconds"), "devices": len(devices),
        "broken": broken, "confirmed": [device for device in broken if device in before],
    }


def combine(notice, memory, now):
    kind, text = notice
    if kind == "incident":
        return incident(text)

    known = {code: station for code, station in memory.get("stations", {}).items()
             if code in STATIONS and now - datetime.fromisoformat(station["at"]) <= LIFTS_LAST}
    enough = len(known) >= ENOUGH
    if not enough and memory.get("turns", 0) > 2 * len(LINKS):
        raise Unreadable(f"only {len(known)} stations are answering about their lifts")

    out = sum(len(station["confirmed"]) for station in known.values())
    if out > 0.3 * sum(station["devices"] for station in known.values()):
        raise Unreadable("the lifts look switched off, so the metro is probably closed")

    problems = [text] if kind == "minor" else []
    problems += [describe(STATIONS[code], known[code]["confirmed"])
                 for code in STATIONS if code in known and known[code]["confirmed"]]
    reading = minor(list_problems(problems)) if problems else clear()
    return reading if enough else for_display_only(reading)


def describe(station, broken):
    """"Nervión: lift, escalator out of service"."""
    kinds = [name for code, name in (("AS", "lift"), ("ES", "escalator"))
             if any(device.startswith(code) for device in broken)]
    return f"{station}: {', '.join(kinds) or 'lift'} out of service"
