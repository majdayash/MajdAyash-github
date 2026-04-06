# Backend Sprint 1 Foundations (EECE 430L)

Flask + Flask-SQLAlchemy backend with JWT auth, rate limits, RBAC, audit logging, marketplace, alerts, watchlists, preferences, backups, and reporting.

## Setup
- Python 3.11+ recommended.
- Install deps: `pip install -r requirements.txt`
- Environment (examples):
  - `SECRET_KEY=<flask-secret>`
  - `JWT_SECRET_KEY=<jwt-secret>` (falls back to `SECRET_KEY`)
  - `DATABASE_URL` (optional; defaults to `instance/exchange.db`)
- Run: `flask --app app run`

## Tests / sanity
- Import + migrate: `python - <<'PY'\nfrom app import app, db\nwith app.app_context(): db.create_all(); print('ok')\nPY`
- Rate limits return JSON `{"error": "Too many requests"}` with HTTP 429.

## Docs
- Endpoint summary and sample requests: `docs/api.md`
- Admin tooling: backups, reports, data-quality anomalies.
