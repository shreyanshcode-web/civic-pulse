# CivicPulse Alembic migrations

Run migration commands from `backend/`. Alembic reads the same `DATABASE_URL`
as the API and workers from the environment or the local `.env` file.

```powershell
alembic upgrade head
alembic current
alembic revision --autogenerate -m "describe schema change"
alembic check
```

Use `AUTO_CREATE_SCHEMA=false` anywhere migrations are responsible for the
schema. The initial revision deliberately uses SQLAlchemy's portable `Uuid`,
`JSON`, and latitude/longitude columns, so it works with SQLite and PostgreSQL
including PostGIS-enabled PostgreSQL without requiring the PostGIS extension.

## Project files

- [env.py](env.py)
- [versions](versions)
