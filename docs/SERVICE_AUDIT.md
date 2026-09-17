# CivicPulse service audit

Audited on 2026-09-15. Statuses require runtime evidence; a declared container, class, or environment variable alone is not treated as working.

## Scope and execution environment

The workspace contains FastAPI (`backend/`), a browser dashboard, and an Expo mobile client (`mobile/`). Python tests, a clean SQLite API instance, migrations, OpenAPI, and frontend bundles were exercised locally. Docker is not installed on this machine (`docker` command not found), so the Compose-backed services could not be started or contacted. Optional local-model dependencies and model weights are not installed in the active Python environment.

## Service scorecard

| Service | Exists | Configured | Starts | Connected | Functional | Tested | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| FastAPI | Yes | Yes | Yes, TestClient | Local SQLite | Health/docs/routes | Yes | PASS |
| PostgreSQL | Compose only | Yes | Not runnable here | No | Not exercised | No | PARTIAL |
| PostGIS | Compose image/init SQL | Yes | Not runnable here | No | No spatial SQL test | No | PARTIAL |
| pgvector | Compose image/init SQL | Yes | Not runnable here | No | No vector SQL test | No | PARTIAL |
| Redis | Compose only | Yes | Not runnable here | No | SET/GET/DELETE/PING not run | No | PARTIAL |
| Celery | Yes | Yes | Not against Redis | No | Task dispatch not exercised | No | PARTIAL |
| MinIO | Compose only | Yes | Not runnable here | No | Put/get/delete not run | No | PARTIAL |
| Ollama | Compose only | Yes | Not runnable here | No | Inference/model check not run | No | PARTIAL |
| LLM provider | Yes | Yes | Importable | No live Ollama | Structured call not run | No | PARTIAL |
| Embedding provider | Yes | Yes | Lazy import only | No model | Embed/similarity not run | No | PARTIAL |
| Whisper | Yes | Yes | Lazy import only | No model | Audio transcription not run | No | PARTIAL |
| Translation provider | Yes | Yes | Lazy import only | No model | Translation not run | No | PARTIAL |
| Nominatim | Yes | Yes | Not called | No controlled network request | Geocode/reverse-geocode not run | No | PARTIAL |
| Geospatial layer | Yes | Yes | SQLite fallback importable | SQLite only | Haversine helper code inspected | Unit only | PARTIAL |
| Citizen Request API | Yes | Yes | Yes | SQLite | Valid submission works; invalid body defect found | Yes | PARTIAL |
| Deduplication | Yes | Yes | Importable | SQLite fallback only | Unit helpers only | Yes | PARTIAL |
| Clustering | No operational service | N/A | N/A | N/A | No clustering is called | No | MISSING |
| Hotspot engine | Yes | Yes | SQLite synthetic seed | SQLite | Read API works; only updates existing hotspots | Limited | PARTIAL |
| Data import | Dataset registration only | Yes | Yes | SQLite | No source ingestion pipeline | Limited | PARTIAL |
| Government project overlap | Scoring input supports overlap | Yes | Importable | SQLite data model | No spatial/category matcher | No | PARTIAL |
| Priority engine | Yes | Yes | Yes | N/A | Deterministic unit suite passes | Yes | PASS |
| Recommendation engine | Yes | Yes | Yes | SQLite synthetic seed | Evidence reads from persisted rows | Unit/API limited | PARTIAL |
| Explainability | Yes | Yes | Yes | SQLite synthetic seed | Recommendation evidence route present | Limited | PARTIAL |
| Authentication | Yes | Yes | Yes | SQLite | Registration/login/token checks exercised | Yes | PASS |
| RBAC | Yes | Yes | Yes | SQLite | Citizen analytics access returned 403 | Yes | PASS |
| Audit logging | Yes | Yes | Yes | SQLite | Request submit/read invoke audit writes | Indirect | PARTIAL |

## Runtime evidence

* Clean SQLite migration: revisions `20260914_0001` through `20260915_0003` applied; citizen account and request-owner columns were present.
* FastAPI TestClient: `/health`, `/health/live`, `/health/ready`, `/docs`, and `/openapi.json` returned 200.
* OpenAPI contained the audited request, hotspot, recommendation, analytics, dataset, and job paths.
* Citizen registration returned 201. A valid text request returned 202, then `/my/requests` and request status returned 200. An authenticated citizen received 403 for analyst analytics; a malformed token received 401.
* Existing Python suite passed before this audit: 23 tests. Expo strict TypeScript, Jest, and an Expo web export also passed before this audit.

## Failures and limitations

1. **P1 — invalid request response is a 500.** `backend/app/main.py` passes raw `RequestValidationError.errors()` to `JSONResponse`. Pydantic’s model-level validator includes `ctx.error: ValueError`, which standard JSON serialization rejects. The audited empty request returned 500 instead of 422. A safe serialization fix is required.
2. **P1 — no real integration stack evidence.** Docker is unavailable, so PostgreSQL/PostGIS/pgvector, Redis/Celery, MinIO, and Ollama cannot be declared functional. Their Compose definitions are not proof of operation.
3. **P1 — local AI is not provisioned.** `requirements-local-ai.txt` is intentionally optional and local model auto-download is disabled. No Ollama model, Whisper fixture, embedding model, or translation model was available for real provider inference.
4. **P2 — clustering is missing.** `app/services/intelligence.py` explicitly says H3/DBSCAN is a future replacement; it increments an existing district/sector hotspot and does not create or assign `RequestCluster` records.
5. **P2 — GPS locations are not reverse-geocoded.** `RequestProcessor._resolve_location` accepts supplied coordinates and sets a point but does not invoke `reverse_geocode`; the stated location scenario is not implemented.
6. **P2 — object-storage lifecycle is incomplete.** `ObjectStorageProvider` has put/download but no delete contract, so a real put/get/delete audit cannot pass.
7. **P3 — no API integration suite for provider failure modes, source imports, project overlap, or endpoint matrix.**

## Security findings

* **MEDIUM:** Compose defaults include development PostgreSQL/MinIO/JWT secrets. The production settings validator rejects the default JWT secret, but Compose itself remains development-only and must never be deployed unchanged.
* **MEDIUM:** JWT issuer/audience are not configured or validated despite older architecture documentation implying they are. Tokens validate signature, expiry, and subject only.
* **LOW:** request-validation exceptions were logged with a full traceback due to the serialization defect. Payload contents were not explicitly logged by the application, but errors can include invalid input context.
* No hard-coded cloud API keys, Mapbox keys, OpenAI keys, Twilio credentials, or raw password logging were found. Mobile access tokens use Expo SecureStore.

## Required fixes

| Priority | Fix |
| --- | --- |
| P0 | Install/start Docker Desktop or supply reachable managed services, then run real PostGIS, pgvector, Redis/Celery, MinIO, Ollama, and provider verification tests. |
| P1 | Serialize validation details safely so invalid input consistently returns the documented 422 envelope. |
| P1 | Provision explicit local model weights and a small licensed audio fixture, then run actual LLM, embedding, Whisper, translation, and full audio pipeline tests. |
| P2 | Implement a real cluster creation/assignment service and hotspot creation, not only seed-row increments. |
| P2 | Add reverse geocoding for supplied GPS coordinates and a delete operation to the storage interface. |
| P3 | Add integration tests for all documented endpoint authorization/error cases and provider outage paths. |

## Audit update after verification fixes

* The validation-response defect is resolved. `backend/app/main.py` JSON-encodes Pydantic validation details; an empty request now returns a JSON-safe 422 envelope. `backend/tests/test_api_validation.py` is the regression test.
* The complete Python suite now has **24 passing tests**. Mobile TypeScript and Jest checks pass. A prior Expo web export passed.
* The extended API matrix returned 200 for hotspot/recommendation detail and evidence, demand, infrastructure, projects, gaps, jobs, and simulation. A missing hotspot returned 404. Dataset registration returned 202 and a duplicate version returned 409.
* A clean SQLite Alembic upgrade applied all three revisions and created 26 tables, including embeddings, clusters, hotspots, priority scores, recommendations, evidence, datasets, projects, investments, and RBAC tables.
* The local filesystem object-storage fallback passed a real put/download/content test (14 bytes; SHA-256 length 64). MinIO itself remains unverified.
* Nominatim was attempted once with approved network access. The public endpoint returned HTTP 403 and `NominatimGeocodingProvider` raised `ProviderUnavailableError`. No additional public requests were sent.
* With no local AI models provisioned, a valid GPS request ran through the background pipeline and reached `review_required` without losing the record. Recorded jobs included language detection, failed embedding, deduplication, enrichment, aggregation, and review. This verifies graceful degradation only.

### Corrected findings

1. **P1:** Docker is unavailable, therefore PostgreSQL/PostGIS/pgvector, Redis/Celery, MinIO, and Ollama are not verified functional.
2. **P1:** Local model weights and an audio fixture are absent; real LLM, embedding, Whisper, and translation inference could not be verified.
3. **HIGH development exposure:** `AUTH_REQUIRED=false` assigns every role to unauthenticated callers. `GET /api/v1/admin/jobs` returned 200 without a token. Keep this mode loopback-only and use `AUTH_REQUIRED=true` anywhere else.
4. **P2:** Clustering is not operational, GPS coordinates are not reverse-geocoded, and storage has no delete contract.
5. **P2:** Use a deployment-owned compliant Nominatim User-Agent/contact or self-host Nominatim before enabling geocoding.

### Dependency security update

`npm audit --omit=dev --json` completed with 25 production dependency advisories: 13 moderate, 11 high, and 1 critical. The critical finding is in transitive `tar`; high findings include Expo CLI/Metro, `@xmldom/xmldom`, `image-size`, and PostCSS dependency paths. The reported broad remediation is Expo 57, a breaking SDK migration. Do not apply `npm audit fix --force` without upgrading and retesting the Expo SDK as a planned change.

## Competition implementation update (2026-09-17)

| Service | Implementation update | Current status |
| --- | --- | --- |
| Google Gemini | Backend-only `GoogleAIProvider` performs strict structured extraction, translation, embeddings, and optional evidence explanations. | PARTIAL: mocked transport tests pass; no credentialed production inference was available. |
| Google Cloud Speech | ADC-backed short-audio adapter supports Android 3GP/AMR plus WAV, FLAC, OGG, WEBM, and MP3. | PARTIAL: no ADC-enabled account or device audio test was available. |
| AI diagnostics | `/api/v1/health/ai` and staff AI trace API expose safe provider/model status and derived evidence only. | PASS for implementation; live positive state pending credentials. |
| Synthetic India data | Generator writes twelve clearly labeled state/district scenarios. | PASS: generated `data/synthetic_india_competition_demo.json`. |
| Cloud deployment | Parameterized Cloud Run API manifest and production guide added. | PARTIAL: no cloud deployment run. |

The additional Google/provider tests raise the backend total to **25 passing tests**. Docker, Google AI, Cloud Speech, PostgreSQL/PostGIS/pgvector, Redis/Celery, MinIO, and device E2E remain explicitly unverified until live evidence exists.
