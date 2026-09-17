# CivicPulse pre-flight audit

**Date:** 2026-09-17  
**Scope:** repository state after the competition implementation pass.

## Results

| Check | Result | Evidence |
|---|---|---|
| Backend unit/API/provider tests | PASS | `.\\.venv\\Scripts\\python.exe -m pytest backend\\tests -q` completed with 25 passing tests. |
| Mobile TypeScript | PASS | `npm run typecheck` in `mobile/` completed successfully. |
| Mobile Jest command | PASS | `npm test -- --runInBand` completed without test failures. |
| Compose structure | PASS | Python YAML parsing found `api`, `migrate`, `minio`, `ollama`, `postgres`, `redis`, and `worker`. |
| Synthetic India dataset generation | PASS | `scripts/generate_demo_data.py` wrote `data/synthetic_india_competition_demo.json` with 12 state/district scenarios. |
| Live Docker services | PARTIAL | Docker CLI is unavailable in this execution environment, so the Compose services were not started here. |
| Live Gemini inference | PARTIAL | The provider is unit-tested with a mocked Google API transport. No Google credentials were supplied, so a real inference call was intentionally not attempted. |
| Google Cloud Speech inference | PARTIAL | Adapter and configuration are present; no ADC-enabled Google Cloud environment or test audio was available. |
| PostGIS / pgvector integration | PARTIAL | Alembic migration provisions both extensions on PostgreSQL, but no PostgreSQL container was available to execute it here. |

## Safe configuration check

With `AI_PROVIDER=google` and no key, `GET /api/v1/health/ai` returned a successful, credential-safe diagnostic stating `configured=false` and `reachable=false`. It did not expose a key or attempt generation.

## Release blockers

1. Provide Google credentials (Developer API key or Vertex ADC) and run the live Gemini and embedding smoke tests.
2. Run the Compose stack or managed equivalents and execute migrations against PostgreSQL with PostGIS and pgvector.
3. Exercise a real supported voice file through Google Cloud Speech, then record the resulting request ID and latency in `GOOGLE_AI_AUDIT.md`.
4. Set `AUTH_REQUIRED=true`, a unique `JWT_SECRET`, restrictive CORS origins, and production storage/database URLs before deployment.
