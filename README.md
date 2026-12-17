# CivicPulse AI

CivicPulse AI turns multilingual citizen reports and public development indicators into explainable priority areas and proposed interventions. The repository contains a static policy dashboard and a FastAPI service backed by PostgreSQL/PostGIS, Redis, and S3-compatible object storage.

The local demo runs with clearly labelled **synthetic** data. It is intended for product development and demonstrations, not for making real public-investment decisions.

## What is included

| Component | Purpose | Local address |
| --- | --- | --- |
| Dashboard | Static browser interface for the policy workspace | `http://localhost:3000` |
| API | Request intake, processing, analytics, recommendations, and simulation contracts | `http://localhost:8000` |
| API documentation | Interactive OpenAPI documentation | `http://localhost:8000/docs` |
| PostgreSQL + PostGIS | Durable source of truth and geographic data | `localhost:5432` |
| Redis | Queue and cache backing service | `localhost:6379` |
| MinIO | S3-compatible local object store for audio and file uploads | `http://localhost:9001` |

The backend keeps evidence, derived intelligence, and recommendations separate. The deterministic priority score retains its component values, weights, penalties, data mode, and methodology version so a recommendation can be inspected later. See [ARCHITECTURE.md](ARCHITECTURE.md) for the full design.

## Start the complete local stack with Docker

Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) and make sure it is running. From the repository root, run:

```powershell
docker compose up --build
```

Compose starts the API, worker, PostgreSQL/PostGIS, Redis, and MinIO. The API waits for PostgreSQL and Redis health checks before it starts. Keep this terminal open while developing.

In a second terminal, serve the dashboard from the repository root:

```powershell
py -m http.server 3000
```

Then open the dashboard at `http://localhost:3000`, the API documentation at `http://localhost:8000/docs`, and the liveness endpoint at `http://localhost:8000/health/live`.

The default Compose credentials and ports are for local development only. Change them through environment variables or a root `.env` file before sharing a deployed environment. In particular, set a unique `JWT_SECRET`, database password, MinIO credentials, and a restricted `CORS_ORIGINS` list.

To stop the local services while preserving their volumes, press `Ctrl+C` and run:

```powershell
docker compose down
```

## Run without Docker

Use Python 3.12 or later. SQLite is the default local database fallback, so PostgreSQL, Redis, and MinIO are optional for a quick API-only run.

```powershell
Set-Location backend
Copy-Item .env.example .env
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
$env:AUTO_CREATE_SCHEMA = "false"
alembic upgrade head
uvicorn app.main:app --reload
```

The API will be available at `http://127.0.0.1:8000`. Start the dashboard separately from the repository root with `py -m http.server 3000`.

If PowerShell prevents virtual-environment activation, run the Python commands through `.\.venv\Scripts\python.exe` instead.

## Synthetic demo mode

`DATA_MODE=synthetic` is the development default. It causes the API seed data and analytics responses to identify themselves as synthetic, so sample priorities cannot be mistaken for observed public data. Keep this setting when demonstrating the application.

For a clean local API setup, copy [backend/.env.example](backend/.env.example) to `backend/.env`. The most relevant settings are:

| Setting | Development value | Purpose |
| --- | --- | --- |
| `APP_ENVIRONMENT` | `development` | Enables development-safe defaults |
| `DATABASE_URL` | `sqlite:///./civicpulse.db` | Local database connection; Compose supplies PostGIS instead |
| `REDIS_URL` | blank | Optional locally; Compose sets the Redis service URL |
| `OBJECT_STORAGE_URL` | blank | Optional locally; Compose sets the MinIO service URL |
| `DATA_MODE` | `synthetic` | Labels generated/demo intelligence and seed records |
| `AUTO_CREATE_SCHEMA` | `true` | Creates the development schema at startup; set to `false` when Alembic manages the schema |
| `CORS_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | Allows the static dashboard to call the API |
| `JWT_SECRET` | development placeholder | Must be replaced for any shared or production deployment |

The `.env` file is intentionally local-only. Do not commit credentials or production database URLs.

## Useful checks

```powershell
# API is running
Invoke-WebRequest http://127.0.0.1:8000/health/live

# Database and Redis dependencies are reachable
Invoke-WebRequest http://127.0.0.1:8000/health/ready

# Backend unit tests
Set-Location backend
python -m pytest
```

`/health/live` checks the process. `/health/ready` checks the configured database and, when configured, Redis; it returns HTTP 503 until a required dependency is available.

## Development workflow

The API version prefix is `/api/v1`. Use the generated OpenAPI page at `/docs` as the source of truth for the endpoints present in the running build. Each response carries a request ID for tracing, and analytics payloads expose their data mode.

For the fastest feedback loop, run the API with Uvicorn reload and the dashboard with the static HTTP server. For an end-to-end environment that matches the service boundaries, use Docker Compose. The Compose API source volume is mounted for development reloads; the worker consumes the same Redis-backed queue and can be scaled independently when needed:

```powershell
docker compose up --build --scale worker=2
```

## Citizen mobile app

`mobile/` is a separate Expo TypeScript client for citizens. It supports secure citizen accounts, text or voice reports, compressed photo evidence, optional GPS/manual/map location, report-status polling, local drafts, and an offline outbox. It only displays aggregated nearby concern areas; it never maps individual citizen reports.

First apply the latest API migration and start the backend. The client needs a reachable address for the device or emulator, rather than `localhost` in most cases:

```powershell
Set-Location backend
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000

Set-Location ..\mobile
Copy-Item .env.example .env
npm install
npm run typecheck
npx expo start
```

Set `EXPO_PUBLIC_API_BASE_URL` in `mobile/.env` to the API prefix. Use `http://10.0.2.2:8000/api/v1` for an Android emulator, `http://127.0.0.1:8000/api/v1` for an iOS simulator, and your computer's LAN IP such as `http://192.168.1.20:8000/api/v1` on a physical device. The app never exposes backend credentials or secrets.

For Android development, run `npm run android` after an emulator is available. For iOS, run `npm run ios` on macOS. Expo's EAS build service can create signed production artifacts after project credentials and store settings are configured; do not place those credentials in `.env` or source control.

The backend exposes `/api/v1/auth/register`, `/api/v1/auth/login`, `/api/v1/auth/me`, and `/api/v1/my/requests` for the citizen app. Passwords are salted and hashed server-side; the app stores only the issued access token in the platform secure store. Access tokens last 12 hours in this MVP; connect a production identity provider and refresh-token flow before a public launch.

## Deployment notes

Docker Compose is a local integration environment. A shared deployment should run stateless API and worker replicas separately, use managed PostgreSQL/PostGIS, Redis, and object storage, and source all secrets from a secret manager. Set `AUTO_CREATE_SCHEMA=false`, then run the versioned migration before enabling the API:

```powershell
Set-Location backend
$env:DATABASE_URL = "postgresql+psycopg://<user>:<password>@<host>:5432/<database>"
$env:AUTO_CREATE_SCHEMA = "false"
alembic upgrade head
alembic current
```

The backend image includes `alembic.ini` and the migration history, so the same job can run in a deployment container with `alembic upgrade head`. The initial migration uses ordinary UUID, JSON, and latitude/longitude fields; it works on SQLite, PostgreSQL, and a PostGIS-enabled PostgreSQL instance without requiring a PostGIS extension.

Terminate TLS at an ingress or load balancer, restrict network access to data services, and back up PostgreSQL and object storage.

Queue depth is the primary worker-scaling signal; API request rate and latency are the API-scaling signals. Preserve the score snapshots, processing metadata, and dataset provenance when moving from synthetic data to approved datasets.

## Project files

- [docker-compose.yml](docker-compose.yml)
- [backend](backend)
