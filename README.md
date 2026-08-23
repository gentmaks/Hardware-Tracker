# Hardware Tracker

Personal command center for a hardware/chip new-grad & internship job search:
automated job scraping from top semiconductor and quant/HFT firms, an
application pipeline tracker with funnel analytics, and an FPGA/DV interview
prep system with a concept map and daily question rotation.

```
GitHub Actions (every 4h)          Local dashboard
┌──────────────────────┐           ┌──────────────────────────┐
│ scraper.runner       │  writes   │ FastAPI (:8000) + React  │
│ Greenhouse/Lever/    │ ────────▶ │ jobs · applications ·    │
│ Workday CXS boards   │  shared   │ Sankey stats · prep map  │
└──────────────────────┘   DB      └──────────────────────────┘
                          Turso cloud SQLite (free tier) or local file
```

## Features

1. **Job feed** — scrapes verified career-board APIs every 4 hours via GitHub
   Actions, classifies postings into FPGA / Design Verification / Chip Design ×
   Internship / New Grad, dedupes aggressively, and highlights prestige
   employers. Each card links straight to the application page.
2. **Application tracker** — statuses `saved → applied → in progress → OA →
   technical interview → onsite → hiring manager → offer / rejected`, full
   status history, resume-version notes, forward-only pipeline enforcement.
3. **Stats & Sankey** — funnel diagram reconstructing every stage each
   application reached, weekly volume chart, response-rate KPIs.
4. **Interview prep** — curated 160+ question bank across CDC/timing, UVM,
   RTL, architecture, DFT/low-power, quant probability; interactive concept
   graph color-coded by mastery; deterministic daily-question rotation with
   spaced-confidence reviews.

## Quick start

```bash
make install        # python venv + frontend deps

# Local dev works out of the box with a SQLite file:
make seed           # import the question bank
cd backend && ../.venv/bin/python -m scraper.runner   # first scrape (~2 min)
make api            # terminal 1: backend on :8000
make web            # terminal 2: UI on http://localhost:5173
```

### Using the shared Turso database (recommended)

Create a free DB at [turso.tech](https://turso.tech), then:

- Local: put in `backend/.env`
  ```
  DATABASE_URL=sqlite+libsql://<db-name>-<org>.turso.io?authToken=<token>
  ```
- CI: add repo secrets `TURSO_DATABASE_URL` (host only) and
  `TURSO_AUTH_TOKEN`. The scheduled workflow then keeps the cloud DB fresh,
  and your local dashboard reads/writes the same data.

## Scraper targets

Verified live against each board (`make validate` re-checks):

| Company | Source | Company | Source |
|---|---|---|---|
| NVIDIA | Workday CXS | Jane Street | Greenhouse |
| Intel | Workday CXS | Jump Trading | Greenhouse |
| Micron | Workday CXS | Optiver | Greenhouse |
| Analog Devices | Workday CXS | Hudson River Trading | Greenhouse |
| | | IMC Trading | Greenhouse |
| | | Akuna Capital | Greenhouse |
| | | Squarepoint Capital | Greenhouse |

AMD/Apple/Qualcomm/Broadcom/etc. use portals without public JSON APIs — add a
Playwright adapter in `scraper/sources.py` and an entry in
`backend/scraper/companies.yaml` to extend coverage.

## Repo layout

```
backend/
├── app/            # FastAPI app: routers, models, schemas, statuses
├── scraper/        # sources.py adapters, classifier, dedupe, runner, companies.yaml
└── seed/           # questions.json bank + importer
frontend/
└── src/pages/      # JobsPage, ApplicationsPage, StatsPage (Sankey), PrepPage
.github/workflows/scrape.yml
```

## Useful commands

```bash
make validate                                  # board health check
cd backend && ../.venv/bin/python -m scraper.runner --only "Jane Street,NVIDIA"
python -m seed.import_questions --repo-url https://github.com/<user>/<repo>  # harvest community questions
```
