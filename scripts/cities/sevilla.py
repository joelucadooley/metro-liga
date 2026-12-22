"""Sevilla, from the "Próximos trenes" page on Metro de Sevilla's site.

The page loads the current service incident, if there is one. It also has a station
picker that shows which lifts and escalators are working at each station.

Going through every station takes about half a minute, so that part runs once an
hour, and only while the metro is open (at night they're all switched off). A lift
has to be out in two of those checks in a row to count.
"""

import re
from datetime import datetime, timedelta

from .common import (Unreadable, brief, clean, clear, for_display_only, incident,
                     judge, list_problems, minor)

LINES = ["SVQ_L1"]
SITE = "metro-sevilla.es"
URL = "https://www.metro-sevilla.es/proximos"

LIFT_HOURS = range(8, 22)
LIFTS_EVERY = timedelta(minutes=55)
LIFTS_LAST = timedelta(hours=14)  # long enough to carry last night's result to the morning

KINDS = {"AS": "lift", "ES": "escalator"}
IGNORED = {"JB AS03", "CO AS03", "CO AS04"}  # the operator's own page leaves these out


def read(browser, now, local, memory, **_):
    page = browser.new_page()
    with page.expect_response(lambda r: "/incidenciasmetro/" in r.url, timeout=40_000) as answer:
        page.goto(URL, wait_until="domcontentloaded", timeout=30_000)
    if answer.value.status != 200:
        raise Unreadable(f"the incident feed answered {answer.value.status}")
    notice = parse_incident(answer.value.json())

    last = memory.get("checkedAt")
    due = not last or now - datetime.fromisoformat(last) >= LIFTS_EVERY
    if due and local.hour in LIFT_HOURS:
        try:
            remember(memory, check_lifts(page), now)
        except Exception as error:
            print(f"    lifts: {brief(error)}")
    return {"SVQ_L1": combine(notice, memory, now, local)}


def parse_incident(feed):
    """(kind, text) for the notice the site is showing, or (None, None)."""
    results = feed.get("results") if isinstance(feed, dict) else None
    if not isinstance(results, list):
        raise Unreadable("the incident feed has changed")
    if not results:
        return None, None
    text = clean(re.sub(r"<[^>]+>", " ", results[0].get("incidencia") or ""))
    return (judge(text), text) if text else (None, None)


def check_lifts(page):
    """Ask the station picker about each station, the way a passenger would."""
    no_cookies = page.locator("#CybotCookiebotDialogBodyButtonDecline")
    if no_cookies.is_visible():
        no_cookies.click()

    picker = page.locator(".MuiSelect-root").first
    options = page.locator("li[role=option]")
    picker.click(timeout=10_000)
    options.first.wait_for(timeout=10_000)
    stations = [clean(name) for name in options.all_inner_texts()]
    page.keyboard.press("Escape")

    devices = {}
    for station in stations:
        if station.startswith("Selecciona"):
            continue
        picker.click(timeout=10_000)
        page.get_by_role("option", name=station, exact=True).click(timeout=10_000)
        answer = ask(page) or ask(page, after=5)
        if not answer:
            raise Unreadable(f"no answer for {station}")
        if answer.status == 200:
            devices.update(parse_lifts(station, answer.json()))
    return devices


def ask(page, after=0.3):
    """Press the button. 404 is a real answer: the two end stations have no data."""
    page.wait_for_timeout(after * 1000)
    with page.expect_response(lambda r: "/estados-tce/" in r.url, timeout=15_000) as answer:
        page.get_by_role("button", name="Consultar").click()
    return answer.value if answer.value.status in (200, 404) else None


def parse_lifts(station, answer):
    """{"Nervión AS01": works} for each lift (AS) and escalator (ES) at one station."""
    return {f"{station} {d['Dispositivo']}": d.get("Valor") == "true" for d in answer
            if f"{d['AcrEstacion']} {d['Dispositivo']}" not in IGNORED}


def remember(memory, devices, now):
    """Keep what's broken now, and what was already broken in the check before."""
    broken = sorted(name for name, works in devices.items() if not works)
    if len(devices) < 40:
        raise Unreadable(f"only {len(devices)} lifts and escalators listed")
    if len(broken) > len(devices) * 0.3:
        raise Unreadable("they look switched off, so the metro is probably closed")
    memory["confirmed"] = [name for name in broken if name in memory.get("broken", [])]
    memory["broken"] = broken
    memory["checkedAt"] = now.isoformat(timespec="seconds")


def combine(notice, memory, now, local):
    kind, text = notice
    if kind == "incident":
        return incident(text)

    problems = [text] if kind == "minor" else []
    last = memory.get("checkedAt")
    lifts_known = last and now - datetime.fromisoformat(last) <= LIFTS_LAST
    if lifts_known:
        problems += describe(memory["confirmed"])
    elif local.hour in LIFT_HOURS:
        raise Unreadable("the lifts haven't been checked")

    reading = minor(list_problems(problems)) if problems else clear()
    return reading if lifts_known else for_display_only(reading)


def describe(broken):
    """["Nervión AS01", "Nervión ES02"] -> ["Nervión: lift, escalator out of service"]."""
    stations = {}
    for name in broken:
        station, code = name.rsplit(" ", 1)
        kind = KINDS.get(code[:2], "lift")
        kinds = stations.setdefault(station, [])
        if kind not in kinds:
            kinds.append(kind)
    return [f"{station}: {', '.join(kinds)} out of service" for station, kinds in stations.items()]
