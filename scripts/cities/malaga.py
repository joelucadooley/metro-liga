"""Málaga. Metro de Málaga doesn't publish its service status anywhere: the site has
timetables, fares and press releases only. Both lines stay in the table as "?" and
can't earn points until there's something to read.
"""

from .common import unknown

LINES = ["MAL_L1", "MAL_L2"]
SITE = "metromalaga.es"
HAS_SOURCE = False


def read(**_):
    return {line: unknown("Metro de Málaga doesn't publish its service status") for line in LINES}
