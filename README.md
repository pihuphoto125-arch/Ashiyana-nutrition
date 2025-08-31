# Poultry Farm App (MVP)

A minimal FastAPI + SQLite app for poultry farm management with three roles: Manager, Accountant, and Line Supervisor.

## Quickstart (Local)

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000 then visit `/seed` once to create demo users and data.
Login with:
- manager / manager123
- accountant / accountant123
- ls / ls123

## Using Docker

```bash
docker build -t poultry-app .
docker run -p 8000:8000 poultry-app
```

## Deploy (Render / Railway)

- **Render**: Create a new Web Service from this repo, set Start Command to:
  `uvicorn app.main:app --host 0.0.0.0 --port 10000`
  and set `PORT` env to 10000, `APP_SECRET` to a long random value.
- **Railway**: Deploy from GitHub, set same start command and env vars.

## Features

- Role-based dashboards
- Farm & Warehouse management
- Stock movement (Warehouse → Farm) and Return (Farm → Warehouse)
- Daily feed consumption
- Birds records and basic FCR report
- Session cookies (signed) auth
- SQLite database (file `data.db`)

> This is an MVP. Add validations, audit logs, notifications, offline sync, and more as needed.
