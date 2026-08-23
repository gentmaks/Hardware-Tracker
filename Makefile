.PHONY: api web scrape seed validate install

install:
	python3 -m venv .venv
	.venv/bin/pip install -e 'backend[dev]'
	cd frontend && npm install

api:        ## run the FastAPI backend on :8000
	.venv/bin/uvicorn app.main:app --reload --app-dir backend

web:        ## run the Vite dev server on :5173 (proxies /api to :8000)
	cd frontend && npm run dev

seed:       ## import the curated question bank into the DB
	.venv/bin/python -m seed.import_questions --app-dir backend 2>/dev/null || cd backend && ../.venv/bin/python -m seed.import_questions

scrape:     ## run one scrape cycle now (writes to DATABASE_URL)
	cd backend && ../.venv/bin/python -m scraper.runner

validate:   ## check every configured company board is reachable
	cd backend && ../.venv/bin/python -m scraper.runner --validate
