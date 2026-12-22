"""Palma, from the M1 page of CTM (the island's transport authority).

CTM puts an "alert" or "notice" symbol next to the name of any route that has one.
"""

from bs4 import BeautifulSoup

from .common import Unreadable, clean, clear, incident, judge, minor

LINES = ["PMI_M1"]
SITE = "tib.org"
URL = "https://www.tib.org/en/linies-i-horaris/metro/-/linia/M1"


def read(browser, **_):
    page = browser.new_page()
    page.goto(URL, wait_until="domcontentloaded", timeout=30_000)
    page.wait_for_selector(".ctm-line-detail-header-info", timeout=25_000)
    page.wait_for_timeout(1500)
    return {"PMI_M1": parse(page.content())}


def parse(html):
    soup = BeautifulSoup(html, "html.parser")
    header = soup.select_one(".ctm-line-detail-header-info")
    if not header or not header.select_one(".ctm-line-icons"):
        raise Unreadable("the route page hasn't loaded")

    symbols = [image.get("src", "") for image in header.select(".ctm-line-icons img")]
    notices = [clean(n.get_text()) for n in soup.select(".ctm-line-detail-alerts .notice-info-body")]
    text = " · ".join(n for n in notices if n)

    if any("ALERTA" in src for src in symbols):
        return incident(text or "Service alert")
    if any("warning" in src for src in symbols):
        # A notice can be anything from a cut in the service to a change of timetable.
        kind = judge(text, otherwise="minor")
        return {"incident": incident, "minor": minor}[kind](text or "Service notice") if kind else clear()
    return clear()
