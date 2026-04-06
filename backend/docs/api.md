# API Outline (Sprint 1 foundations)

> NOTE: JWT format unchanged (Bearer token). All errors return `{"error": "<message>"}`.

## Auth & Users
- `POST /user` — register.
- `POST /authentication` — login (rate limited 5/min IP). Returns `{token}`.

## Transactions
- `GET /transaction` — list current user transactions.
- `POST /transaction` — create (rate limited 5/min/user). Validates balances and blocks outlier rates.
- `GET /transaction/export.csv` — CSV export.

## Exchange & Analytics
- `GET /exchangeRate` — 72h rolling avg/min/max from transactions.
- `GET /analytics?from&to&direction` — min/max/avg/percent_change/volatility.
- `GET /graph?range_hours&bucket=hour|day&direction[&smoothing=N]` — bucketed time series with optional SMA smoothing.

## Marketplace
- `POST /market/offers` — create offer (auth).
- `GET /market/offers` — list offers (status filter).
- `POST /market/offers/<id>/cancel` — creator cancels.
- `POST /market/offers/<id>/accept` — accept (rate limited 5/min/user, atomic, balance checks).
- `GET /market/trades/me` — my trades.

## Alerts & Notifications
- `POST /alerts` — create (direction ABOVE|BELOW, threshold).
- `GET /alerts` — list.
- `DELETE /alerts/<id>` — delete.
- `GET /notifications` — list.
- `PATCH /notifications/<id>/read` — mark read.
- `DELETE /notifications/<id>` — delete.

## Watchlist
- `POST /watchlist`, `GET /watchlist`, `DELETE /watchlist/<id>`.

## Preferences
- `GET /preferences`, `PUT /preferences` — user settings (default_range_hours, default_bucket).

## Admin (requires role=ADMIN)
- `GET /admin/users`
- `PATCH /admin/users/<id>/status` — ACTIVE/SUSPENDED/BANNED.
- `PUT /admin/users/<id>/preferences`
- `DELETE /admin/users/<id>/alerts/<alert_id>`
- `GET /admin/stats/transactions`
- `GET /admin/logs`
- Reports: `/admin/reports/volume`, `/admin/reports/active-users`, `/admin/reports/marketplace`
- Rates/data quality: `/admin/rates/sources`, `/admin/rates/anomalies`
- Backups: `POST /admin/backup`, `GET /admin/backup/status`, `POST /admin/restore` (returns restart notice)
- Outlier detection: automatic 30% jump filter on recent rates; anomalies exposed via `/admin/rates/anomalies`.

## Logs
- `GET /logs/me` — audit history for current user.

## Error Codes
- 400 invalid input
- 401 missing/invalid token
- 403 forbidden
- 404 resource not found
- 429 rate limit
