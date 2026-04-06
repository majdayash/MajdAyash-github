# EECE430L Desktop Client (PyQt5)

Desktop application consuming the REST API at `http://localhost:8000`. Implements authentication, dashboard analytics, graphing, transactions, and CSV export with JWT auth.

## Requirements
- Python 3.10+
- Backend running at `http://localhost:8000`

## Setup
```bash
cd desktop_app
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
```

## Run
```bash
python main.py
```

Optionally override API base URL:
```bash
API_BASE_URL=http://your-host:8000 python main.py
```

## Features
- **Auth**: Register, login, logout. JWT persisted at `~/.eece430l_desktop_token.json`.
- **Dashboard**: USD↔LBP rates, min/max/avg/% change, date-range filter, loading and errors surfaced.
- **Graph**: Matplotlib time series; date range, interval (day/hour), direction toggle.
- **Transactions**: Create (amount + direction, positive enforced), list, export CSV (backend endpoint).
- **Proof Panel**: shows full name, live time, current screen on every view.

## Error Handling
- API 400/401/403/429 surfaced to the user; 401 clears tokens and forces re-login.
- Loading overlays shown during network calls.

## Notes
- All protected requests send `Authorization: Bearer <token>`.
- Logout clears stored token file and in-memory session.
