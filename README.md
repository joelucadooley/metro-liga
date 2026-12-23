# Metro Liga 🚇

A football-style league table ranking Spanish metro lines by reliability. Checked automatically every 5 minutes against the operators' own websites. Points are awarded at the end of each day.

**Live site:** [joelucadooley.github.io/metro-liga](https://joelucadooley.github.io/metro-liga)

[![Sponsor on GitHub](https://img.shields.io/badge/Sponsor%20on-GitHub-black?logo=github&style=for-the-badge)](https://github.com/joelucadooley)
[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/joelucadooley)

---

## How it works

Each metro line is treated like a football team, and each day is a match. Every line is checked every 5 minutes from 06:00 to midnight (Spanish time). At midnight it gets one result, decided by the worst thing that happened that day:

| Result | Condition | Points |
|--------|-----------|--------|
| **W** — Win | Clean run, no disruptions | 3 |
| **D** — Draw | Station issues (escalators, lifts, closed stations) | 1 |
| **L** — Loss | Service incident or suspension | 0 |

- A problem has to show up in two checks in a row to count, so a glitch on an operator's website can't cost a line its day.
- If a line can't be read, it shows **?** and gets no result. It never gets a free win.
- On 24 and 31 December only the hours up to 20:00 count, and on 25 December and 1 January only those from 10:00, because metros close early and open late.
- Tables go back to zero on the 1st of each month.

Lines are ranked by points, with wins as tiebreaker. The table is divided into Champions Metro Zone, Mid-table, and Relegation Zone — just like a real football league.

---

## Cities

| Liga | City | Lines | Where the data comes from |
|------|------|-------|--------------------------|
| Barcelona | Barcelona | L1–L5, L9N, L9S, L10N, L10S, L11 | TMB's [service status page](https://www.tmb.cat/en/barcelona-transport/status-metro-network) |
| Madrid | Madrid | L1–L12, R | Metro de Madrid's [page for each line](https://www.metromadrid.es/en/linea/linea-1) |
| Valencia | Valencia | L1, L2, L3, L5, L7, L9 | Metrovalencia's [priority notices](https://www.metrovalencia.es/en/) and [lift notices](https://www.metrovalencia.es/en/service-updates/) |
| Segunda | Sevilla | L1 | Metro de Sevilla's [incident feed and lift status](https://www.metro-sevilla.es/proximos) |
| Segunda | Bilbao | L1, L2 | Metro Bilbao's [open data notices](https://www.metrobilbao.eus/en/open-data/dataset/notices) |
| Segunda | Granada | L1 | Metro de Granada's [live departure board](https://metropolitanogranada.es/horariosreal) (are trams running at every stop?) |
| Segunda | Palma | M1 | CTM's [M1 page](https://www.tib.org/en/linies-i-horaris/metro/-/linia/M1) |
| Segunda | Málaga | L1, L2 | None: Metro de Málaga doesn't publish its service status, so both lines show **?** |

Metros only. Valencia's tram lines (L4, L6, L8, L10) aren't in the league.

---

## Tech stack

- **Frontend:** React + Vite, hosted on GitHub Pages (free)
- **Scrapers:** Python + Playwright + BeautifulSoup
- **Automation:** GitHub Actions — runs every 5 minutes via cron-job.org webhook, plus a daily check that emails if a city stops reporting
- **Data:** JSON files committed to the repo, fetched directly by the frontend
- **Cost:** £0

---

## Architecture

```
cron-job.org (every 5 min)
    → GitHub Actions webhook (repository_dispatch)
        → scripts/update.py reads every operator's website
        → Each line is clear / minor / incident / unknown
        → At midnight in Spain, the day's result becomes points
        → Commit updated JSON to main branch
            → React app fetches JSON from raw.githubusercontent.com
                → Displays league table
```

---

## Running locally

```bash
# Frontend
npm install
npm run dev

# Scrapers (requires Python 3.11+)
pip install playwright beautifulsoup4
playwright install chromium

python scripts/update.py --dry-run          # read every city, save nothing
python scripts/update.py --dry-run madrid   # just one city
python -m unittest discover tests           # check the scrapers and the points
```

---

## Project structure

```
├── src/
│   └── App.jsx              # React app (single file)
├── scripts/
│   ├── update.py            # Reads every city and updates the leagues
│   ├── league.py            # Points, form and monthly reset (all the rules)
│   ├── check_sources.py     # Daily check that every city still reports
│   └── cities/              # One file per city
├── tests/                   # Tests for the scrapers and the rules
├── data/
│   ├── status.json          # Barcelona
│   ├── madrid_status.json   # Madrid
│   ├── valencia_status.json # Valencia
│   └── segunda_status.json  # Segunda División
└── .github/workflows/
    ├── fetch-status.yml     # Reads the operators every 5 minutes
    ├── check-sources.yml    # Daily check
    └── deploy.yml           # GitHub Pages deployment
```

Created by [Joe Luca Dooley](https://github.com/joelucadooley)
