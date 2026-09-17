# Deployment guide

## Local Compose demo

1. Copy `backend/.env.example` to `backend/.env` and use non-default secrets.
2. For the competition run, set all four provider selections to `google` and set either a backend-only `GOOGLE_API_KEY` or Vertex configuration. Do not put the key in `mobile/`, the browser dashboard, source control, or a public build variable.
3. From the repository root, start `docker compose up --build`.
4. Run `docker compose exec api curl http://localhost:8000/api/v1/health/ai` with an authenticated data-manager/admin token in production. Confirm `configured`, `reachable`, `model_available`, and `embedding_available` are true.
5. Open `http://localhost:8000/docs`, submit an authenticated request, and follow `/api/v1/requests/{id}/status`. The worker should carry out transcription when audio exists, translation, Gemini extraction, embedding, duplicate detection, enrichment and aggregation.

Compose supplies PostgreSQL, Redis, MinIO, a migration task, API, Celery worker, and optional Ollama. The migration creates `postgis` and `vector` extensions when PostgreSQL is used. Do not use the default Compose credentials outside a local machine.

## Google Cloud target

The checked-in `deploy/cloudrun-service.yaml` is a parameterized API service manifest. Replace `PROJECT`, `REGION`, image `TAG`, Cloud SQL instance name, service account, database URL, Redis URL, storage endpoint, JWT secret reference, and CORS values in your deployment system. It intentionally contains no credentials.

Use separate identities:

- **API service account:** call Gemini/Vertex, access Cloud Speech, connect to Cloud SQL/Redis/object storage.
- **Worker service account:** the same AI and data permissions, but no public ingress.
- **Migration job identity:** Cloud SQL migration permission only.

For a production deployment, run Celery in a persistent worker platform such as GKE, Compute Engine, or a supervised container service. A request-driven Cloud Run API instance is not a substitute for a permanent Celery worker. Use Cloud SQL PostgreSQL with PostGIS and pgvector extensions enabled, a Redis-compatible managed service, and an S3-compatible object-store endpoint for the currently implemented storage provider. A Google Cloud Storage adapter is not yet implemented, so do not configure a GCS bucket as if it were an S3 endpoint.

## Production checks

Set these before deployment:

```env
APP_ENVIRONMENT=production
AUTH_REQUIRED=true
AUTO_CREATE_SCHEMA=false
JWT_SECRET=<secret-manager-value>
CORS_ORIGINS=https://dashboard.example.gov.in
AI_PROVIDER=google
EMBEDDING_PROVIDER=google
TRANSLATION_PROVIDER=google
SPEECH_TO_TEXT_PROVIDER=google
GOOGLE_GENAI_USE_VERTEX=true
GOOGLE_CLOUD_PROJECT=<project>
GOOGLE_CLOUD_LOCATION=<region>
DATABASE_URL=<managed-postgres-url>
REDIS_URL=<managed-redis-url>
```

The settings validator refuses production startup if authentication is disabled, the JWT secret is unchanged, wildcard CORS is used, schema auto-creation is enabled, or the configured Google provider has neither valid configuration nor a Vertex project.

## Voice-format note

Android uses Expo's low-quality 3GP/AMR recording preset so it reaches the Google Cloud Speech adapter as a supported format. iOS’s current Expo preset emits M4A/AAC, which the adapter deliberately rejects rather than mislabeling its encoding. Add a server-side transcoder or an iOS PCM/WebM recording path, then run a device test, before claiming iOS voice reporting is production-ready.
