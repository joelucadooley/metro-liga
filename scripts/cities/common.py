"""Small helpers shared by the city files."""

import re


class Unreadable(Exception):
    """The page didn't load, or no longer looks the way we expect."""


class Busy(Unreadable):
    """The site asked us to slow down, so leave it alone until the next run."""


def clear():
    return {"severity": "clear", "description": None}


def minor(text):
    return {"severity": "minor", "description": shorten(text)}


def incident(text):
    return {"severity": "incident", "description": shorten(text)}


def unknown(text):
    return {"severity": "unknown", "description": text}


def closed():
    return {"severity": "closed", "description": None}


def for_display_only(reading):
    """Show this on the site, but don't let it count towards the day's result."""
    return {**reading, "counts": False}


def clean(text):
    return re.sub(r"\s+", " ", text or "").strip()


def brief(error):
    """An error on one short line, for the run's log."""
    return f"{type(error).__name__}: {clean(str(error))[:160]}"


def first_sentence(text):
    """Some notices run sentences together ("works.For transfers"), so allow for that."""
    text = clean(text)
    end = re.search(r"(?<=[a-zà-ÿ0-9)])\.\s*(?=[A-ZÀ-Ý])", text)
    return text[:end.start() + 1] if end else text


def shorten(text, limit=420):
    text = clean(text)
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(" ,;:.") + "…"


def list_problems(problems, show=3):
    """["Sol: lifts", ...] -> "Sol: lifts · Ópera: escalators · +4 more stations"."""
    text = " · ".join(problem.rstrip(". ") for problem in problems[:show])
    extra = len(problems) - show
    if extra > 0:
        text += f" · +{extra} more station{'s' if extra > 1 else ''}"
    return text


# ── Reading a notice written in plain words (English, Spanish or Catalan) ────

OVER = re.compile(
    r"(?<!be )\b(restored|resumed)\b|back to normal|restablecid|restablert|reanudad|"
    r"normalizad|normalitzad|solucionad", re.I)
NOT_RUNNING = (
    r"suspen|suspès|interrup|interrump|interromp|cancel|not running|running late|con retraso|"
    r"\bno (\w+ )?service|sin servicio|sense servei")
STOPPED = re.compile(NOT_RUNNING, re.I)
SERVICE = re.compile(
    NOT_RUNNING + r"|delay|retraso|\bretards?\b|strike|huelga|\bvaga\b|\bcorte\b|cortad|\btall\b", re.I)
STATION = re.compile(
    r"\blifts?\b|elevator|escalator|\bstairs?\b|walkway|entrance|ascensor|\bescal(er)?[ae]s?\b|"
    r"\bacceso|\baccés|(station|estaci[oó]n?)\b.{0,60}\b(closed|cerrad|tancad)", re.I)
GOOD_NEWS = re.compile(
    r"timetable|schedule|\bhorari|special service|servicio especial|extra (trains|service)|"
    r"reinforc|refuer[zc]|reforç|extend|ampl[ií]a|christmas|navidad|nadal", re.I)


def judge(text, otherwise="incident"):
    """What a notice means for a line: "incident", "minor" or None (nothing wrong)."""
    if OVER.search(text):
        return None
    if SERVICE.search(text):
        return "incident"
    if STATION.search(text):
        return "minor"
    if GOOD_NEWS.search(text):
        return None
    return otherwise
