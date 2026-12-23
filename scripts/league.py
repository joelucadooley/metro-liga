"""
The league rules: turns live readings into points, form and monthly tables.
Every city uses this file, so the rules only exist in one place.

How a day is scored
    Every few minutes each line gets a reading:
        clear      normal service
        minor      a station problem (lift, escalator, closed access)
        incident   the service itself is disrupted
        unknown    the operator's page couldn't be read
        closed     nothing to read at this hour, so keep the last status

    Readings from 06:00 to midnight (Spanish time) are collected all day. At
    midnight each line gets one result, set by the worst thing that happened:
        W  3 pts   clean day
        D  1 pt    station problem
        L  0 pts   service incident

    A problem has to show up twice in a row before it counts, so a one-off
    glitch on an operator's site can't cost a line its day. A line that
    couldn't be read gets no result at all. It never gets a free win.

Tables go back to zero on the 1st of each month.
"""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

SPAIN = ZoneInfo("Europe/Madrid")

POINTS = {"W": 3, "D": 1, "L": 0}
TALLY = {"W": "wins", "D": "draws", "L": "losses"}
RANK = {"clear": 0, "minor": 1, "incident": 2}

HOURS = (6, 24)                     # the part of the day that counts, Spanish time
# Metros close early on the evenings of 24 and 31 December and open late the next
# morning. That's planned, so nobody should lose points for it.
SPECIAL_HOURS = {"12-24": (6, 20), "12-25": (10, 24), "12-31": (6, 20), "01-01": (10, 24)}
CONFIRM = 2                         # readings in a row before a problem counts
MIN_READINGS = 12                   # good readings needed for a clean day (about an hour)
KEEP_LAST_FOR = timedelta(hours=1)  # show the last good status this long before "?"

FORMAT = 2                          # layout of the JSON files


def blank_day():
    return {"readings": 0, "minorRun": 0, "incidentRun": 0, "worst": "clear"}


def blank_line():
    return {
        "severity": "unknown", "description": None, "readAt": None,
        "seasonPts": 0, "checks": 0, "wins": 0, "draws": 0, "losses": 0,
        "recentForm": [], "today": blank_day(),
    }


def counts_now(local):
    """Is this one of the hours that count towards the day's result?"""
    first, last = SPECIAL_HOURS.get(f"{local:%m-%d}", HOURS)
    return first <= local.hour < last


def new_league(names):
    return {
        "format": FORMAT, "updated": None, "month": None, "day": None,
        "lines": {name: blank_line() for name in names},
        "lastMonth": None, "memory": {},
    }


def load(path, names):
    """Read a league file. Files from before the rules changed start again from zero."""
    path = Path(path)
    if not path.exists():
        return new_league(names)
    league = json.loads(path.read_text(encoding="utf-8"))
    if league.get("format") != FORMAT:
        return new_league(names)
    # Follow the current list of lines: add new ones, drop ones that have gone.
    league["lines"] = {name: league["lines"].get(name) or blank_line() for name in names}
    return league


def save(path, league):
    path = Path(path)
    path.parent.mkdir(exist_ok=True)
    draft = path.with_suffix(".tmp")
    draft.write_text(json.dumps(league, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    draft.replace(path)


def update(league, readings, now=None):
    """Add one round of readings, first closing the day or the month if it has ended."""
    now = now or datetime.now(timezone.utc)
    local = now.astimezone(SPAIN)
    today = local.date().isoformat()

    if league["day"] != today:
        if league["day"]:
            close_day(league)
        if league["month"] != today[:7]:
            start_month(league, today[:7])
        league["day"] = today

    for name, line in league["lines"].items():
        reading = readings.get(name)
        if reading:
            record(line, reading, now, counts=counts_now(local))

    league["updated"] = now.isoformat(timespec="seconds")
    return league


def record(line, reading, now, counts):
    severity = reading["severity"]
    if severity == "closed":
        return
    if severity == "unknown":
        last = line["readAt"]
        if not last or now - datetime.fromisoformat(last) > KEEP_LAST_FOR:
            line["severity"] = "unknown"
            line["description"] = reading["description"]
        return

    line["severity"] = severity
    line["description"] = reading["description"]
    line["readAt"] = now.isoformat(timespec="seconds")
    if not counts or not reading.get("counts", True):
        return

    day = line["today"]
    day["readings"] += 1
    for level in ("minor", "incident"):
        run = f"{level}Run"
        day[run] = day[run] + 1 if RANK[severity] >= RANK[level] else 0
        if day[run] >= CONFIRM and RANK[level] > RANK[day["worst"]]:
            day["worst"] = level


def result_of(day):
    if day["worst"] == "incident":
        return "L"
    if day["worst"] == "minor":
        return "D"
    if day["readings"] >= MIN_READINGS:
        return "W"
    return None


def close_day(league):
    for line in league["lines"].values():
        result = result_of(line["today"])
        line["today"] = blank_day()
        if not result:
            continue
        line["seasonPts"] += POINTS[result]
        line["checks"] += 1
        line[TALLY[result]] += 1
        line["recentForm"] = (line["recentForm"] + [result])[-5:]


def start_month(league, month):
    """Keep the final table of the month that just ended, then go back to zero."""
    kept = ("seasonPts", "wins", "draws", "losses")
    if any(line["checks"] for line in league["lines"].values()):
        league["lastMonth"] = {
            "month": league["month"],
            "lines": {n: {k: line[k] for k in kept} for n, line in league["lines"].items()},
        }
    for name, line in league["lines"].items():
        fresh = blank_line()
        for field in ("severity", "description", "readAt"):
            fresh[field] = line[field]
        league["lines"][name] = fresh
    league["month"] = month
