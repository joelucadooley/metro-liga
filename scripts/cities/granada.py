"""Granada, from the live departure board on the operator's site.

Metro de Granada doesn't publish incidents, but it does show the minutes until the
next trams at all 26 stops. So the question here is simpler: are trams running?

If a stretch of stops has no trams coming in either direction while the rest of the
line does, that stretch isn't being served. If the whole board is empty we can't
tell a stopped line from a broken board, so that counts as "no data".
"""

import re

from bs4 import BeautifulSoup

from .common import Unreadable, clean, clear, closed, incident

LINES = ["GRN_L1"]
SITE = "metropolitanogranada.es"
URL = "https://metropolitanogranada.es/horariosreal"

# Trams run from 06:30 to 23:00 at least. These hours are also safe on holidays.
WATCH = range(9, 20)
STOPS = 26
GAP = 3  # stops in a row without trams before we call it an incident


def read(browser, local, is_open=True, **_):
    page = browser.new_page()
    page.goto(URL, wait_until="domcontentloaded", timeout=30_000)
    page.wait_for_selector("table.tablahorarios td.HRdato", timeout=25_000)
    board = parse(page.content())
    return {"GRN_L1": judge_board(board, open_now=is_open and local.hour in WATCH)}


def parse(html):
    """[(stop, trams are coming)] in order along the line."""
    soup = BeautifulSoup(html, "html.parser")
    board = []
    for row in soup.select("table.tablahorarios tr"):
        times = [clean(cell.get_text()) for cell in row.select("td.HRdato")]
        if times:
            board.append((clean(row.td.get_text()), any(re.match(r"\d", t) for t in times)))
    if len(board) < STOPS - 3:
        raise Unreadable("the departure board is incomplete")
    return board


def judge_board(board, open_now=True):
    # The last stop never shows times: every tram there is about to turn round.
    line = board[:-1]
    if all(served for _, served in line):
        return clear()
    if not open_now:  # early or late, empty stops only mean the service is starting or ending
        return closed()
    if not any(served for _, served in line):
        raise Unreadable("the departure board is empty")

    gap, longest = [], []
    for stop, served in line:
        gap = [] if served else gap + [stop]
        if len(gap) > len(longest):
            longest = gap
    if len(longest) >= GAP:
        return incident(f"No trams showing between {longest[0]} and {longest[-1]}")
    return clear()
