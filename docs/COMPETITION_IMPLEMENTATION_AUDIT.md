# Competition implementation audit

Date: 2026-09-17. This document is the implementation baseline for the competition build.

## Current architecture

The repository has a FastAPI modular monolith, SQLAlchemy models and Alembic migrations, a static policy dashboard, and an Expo TypeScript citizen client. The backend has request intake, upload storage abstractions, asynchronous Celery task definitions, provider contracts, deterministic scoring, seeded synthetic data, analytics, recommendation evidence, JWT/RBAC, audit logging, and Docker Compose definitions for Postgres/PostGIS, Redis, MinIO, Ollama, API, and worker.

## Implemented and verified

* Citizen registration, sign-in, secure mobile token storage, owned reports, text/voice/photo/location report flow, offline draft/outbox foundation, and report status UI.
* Request acceptance, Pydantic validation, uploads, processing job records, request status, hotspot/recommendation/analytics/simulation/dataset APIs, deterministic priority scoring, and persisted recommendation evidence.
* SQLite migration chain, API/OpenAPI/health endpoints, backend test suite, mobile TypeScript/Jest checks, and Expo web export.
* India-aware country/state/district/village fields, configurable mobile languages, and clearly labelled synthetic seed data.
* Google Gemini provider abstraction with strict Pydantic structured extraction, translation, embedding adapters, model diagnostics, and mocked transport tests.
* Google Cloud Speech adapter using server-side ADC, Android 3GP/AMR mobile capture, a privacy-safe request AI trace endpoint, Cloud Run deployment manifest, and a reproducible 12-state synthetic dataset generator.

## Competition-critical gaps

| Requirement | Current state | Priority |
| --- | --- | --- |
| Google Gemini structured extraction and embeddings | Implemented and mocked; live credentialed evidence is pending | P0 |
| Google Speech-to-Text | Implemented through ADC; live Hindi audio proof is pending | P0 |
| Live Google AI evidence | Cannot verify without a non-secret server-side key or Vertex ADC | P0 |
| Real service stack | Docker is unavailable in this audit environment | P0 |
| Clustering and dynamic hotspot creation | Seed-row aggregation is operational only for known district/sector hotspots; dynamic cluster creation remains P0 | P0 |
| India-wide demo dataset generator | Implemented with 12 clearly synthetic state/district scenarios | Complete locally |
| Competition diagnostics/AI transparency | Provider health and privacy-safe request trace APIs are implemented; dashboard visualisation remains P1 | P1 |
| Cloud Run deployment path | Parameterized API manifest and deployment instructions are present; live cloud deployment is pending | P1 |
| GPS reverse geocoding | Provider exists but pipeline skips reverse geocoding | P1 |
| Full provider and queue integration tests | Missing because live services/models are unavailable | P1 |

## Technical debt and risk

* `AUTH_REQUIRED=false` deliberately grants a full-role local development actor. It must be enabled before any shared deployment.
* Nominatim returned HTTP 403 during audit; a compliant self-hosted or deployment-owned endpoint is required.
* Mobile dependency audit reports 25 advisories; the broad remediation is a breaking Expo SDK upgrade.
* Compose service definitions are present but have not run on this machine because Docker is absent.

## Implementation priorities

1. Run the live Google Gemini structured extraction and embedding checks with a backend-only credential, then record evidence without secret or citizen-data exposure.
2. Run the Android Hindi voice path through Google Cloud Speech; iOS requires a supported recording format or transcoding first.
3. Start the service stack and verify PostgreSQL/PostGIS/pgvector, Redis/Celery, MinIO, geocoding, and full mobile-to-dashboard flow.
4. Replace seed-only aggregation with dynamic spatial cluster creation before claiming national hotspot automation.
5. Keep every unavailable external integration marked PARTIAL until it is exercised with configured credentials and a running service stack.
