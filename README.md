# CampusNet Sentinel

CampusNet Sentinel is a Python/SQLAlchemy backend and React dashboard for campus
identity, registration, device, network session and IP management. The existing
policy-validation, accounting, quota, enforcement, notification and audit CLI
features remain available.

## Repository layout

```text
backend/app/
  api/                 FastAPI routes and dependencies
  core/                database, settings, auth and audit
  models/              15 SQLAlchemy 2 tables
  schemas/             Pydantic request/response models
  services/            shared CLI/API business logic
  cli.py               Typer CLI
  main.py              FastAPI application
backend/tests/         pytest suite
frontend/src/          React/TypeScript dashboard
alembic/               migration environment and revisions
docs/                  implementation documentation and ER diagram
```

## Environment

Copy `.env.example` to `.env` and set a unique `CNS_AUTH_SECRET`. PostgreSQL is
the intended production database. SQLite is supported for tests and local
development.

```env
CNS_DATABASE_URL=postgresql+psycopg://postgres:devpass@localhost:5432/campusnet
CNS_LAB_SUBNETS=10.77.0.0/16,fd00:77::/48
CNS_AUTH_SECRET=replace-with-a-long-random-secret
CNS_CORS_ORIGINS=http://localhost:5173
```

## Python setup

```powershell
python -m pip install -e ".[dev]"
```

## Database initialization

For a local SQLite database:

```powershell
$env:CNS_DATABASE_URL="sqlite:///../campusnet.db"
$env:CNS_LAB_SUBNETS="10.77.0.0/16"
cd backend
python -m app.cli db-init
```

`db-init` safely calls SQLAlchemy `create_all`. Alembic is the migration path:

```powershell
$env:CNS_DATABASE_URL="sqlite:///campusnet.db"
$env:CNS_LAB_SUBNETS="10.77.0.0/16"
python -m alembic upgrade head
python -m alembic current
```

For PostgreSQL, set `CNS_DATABASE_URL` to a `postgresql+psycopg://` URL and run
the same Alembic command.

Create the first IT administrator:

```powershell
cd backend
python -m app.cli create-admin --institutional-id ADM-001 --full-name "IT Admin" --email admin@campus.local --department IT
```

The command prompts for a hidden password.

## Backend and frontend

```powershell
cd backend
$env:CNS_DATABASE_URL="sqlite:///../campusnet.db"
$env:CNS_LAB_SUBNETS="10.77.0.0/16"
$env:CNS_AUTH_SECRET="replace-with-a-long-random-secret"
python -m uvicorn app.main:app --reload
```

Swagger UI: `http://localhost:8000/docs`.

```powershell
cd frontend
npm install
npm run dev
```

Vite: `http://localhost:5173`. It proxies `/api` to port 8000.

## Tests

```powershell
python -m pytest -q
```

The frontend build is verified with:

```powershell
cd frontend
npm run build
```

See [Module 1 implementation](docs/module1-implementation.md) for the schema,
API contract, behavior and limitations.
