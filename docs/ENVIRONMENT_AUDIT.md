# CivicPulse environment audit

Values are intentionally not printed. “Configured” means declared in `backend/.env.example` or Compose, not proven reachable.

| Variable | Required | Configured | Valid at runtime | Secret-safe | Used by |
| --- | --- | --- | --- | --- | --- |
| `APP_ENVIRONMENT` / `APP_ENV` | Yes | Yes | Local dev only | Yes | Settings |
| `DATABASE_URL` | Yes | Yes | SQLite tested | Yes | API, Alembic, worker |
| `REDIS_URL` | Production queue | Yes | Not tested | Yes | readiness, Celery |
| `OLLAMA_BASE_URL`, `OLLAMA_MODEL` | AI processing | Yes | Not tested | Yes | Ollama provider |
| `EMBEDDING_MODEL` | AI processing | Yes | Not tested | Yes | embedding provider |
| `NOMINATIM_BASE_URL`, `NOMINATIM_USER_AGENT` | Geocoding | Yes | Not tested | Yes | geocoder |
| `S3_ENDPOINT`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`, `S3_BUCKET` | Shared evidence storage | Yes | Not tested | Secret value masked by settings | MinIO provider |
| `JWT_SECRET`, `JWT_ALGORITHM` | Auth | Yes | Development key tested only | Production validator blocks default | security |
| `AUTH_REQUIRED` | Authentication policy | Yes | `false` grants a permissive development actor | Production validator requires `true` | security |
| `AUTO_CREATE_SCHEMA` | Dev only | Yes | SQLite tested | Yes | lifespan |
| `LOCAL_MODEL_AUTO_DOWNLOAD` | No | Yes | Disabled | Yes | local providers |

No mandatory OpenAI, Mapbox, AWS, Twilio, or WhatsApp secret is declared. Compose defaults are development credentials and must be replaced outside local development.

`AUTH_REQUIRED=false` is acceptable only for a loopback-only developer process. The audit verified that it supplies a full-role development actor to unauthenticated calls; use `AUTH_REQUIRED=true` in any shared environment.
