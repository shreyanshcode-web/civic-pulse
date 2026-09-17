# CivicPulse API audit

Local evidence uses a clean SQLite TestClient instance on 2026-09-15. “Not run” means no claim is made about the route's production dependencies.

| Endpoint | Method | Authentication | Existence | Response / tested result | Failures / dependencies | Status |
| --- | --- | --- | --- | --- | --- | --- |
| `/health`, `/health/live`, `/health/ready` | GET | Public | Yes | 200 / 200 / 200 | Ready only used SQLite in audit | PASS |
| `/docs`, `/openapi.json` | GET | Public | Yes | 200 / 200 | Health paths intentionally omitted from schema | PASS |
| `/api/v1/auth/register` | POST | Public | Yes | 201 registration tested | SQLite only | PASS |
| `/api/v1/auth/login`, `/auth/me` | POST/GET | Public/Bearer | Yes | Code inspected; prior smoke login passed | No token refresh | PARTIAL |
| `/api/v1/uploads` | POST | Public rate-limited | Yes | Not live-tested | Requires MinIO/local filesystem | PARTIAL |
| `/api/v1/requests` | POST | Bearer/development actor | Yes | Valid body returned 202 | Empty body produced 500 instead of 422 | PARTIAL |
| `/api/v1/my/requests` | GET | Bearer | Yes | 200 tested | Pagination/filter/search absent | PARTIAL |
| `/api/v1/requests/{id}`, `/status` | GET | Owner or staff | Yes | Status 200 tested | Missing-resource case not run | PARTIAL |
| `/api/v1/hotspots`, `/{id}` | GET | Analyst+ | Yes | List 200 tested | Synthetic SQLite only | PARTIAL |
| `/api/v1/recommendations`, `/{id}`, `/evidence` | GET | Policymaker+ | Yes | List 200 tested | Detail/evidence not run | PARTIAL |
| `/api/v1/analytics/overview`, `/demand`, `/infrastructure` | GET | Analyst+ | Yes | Overview 200; citizen received 403 | Synthetic SQLite only | PARTIAL |
| `/api/v1/projects`, `/infrastructure/gaps`, `/regions/{id}/development-summary` | GET | Analyst+ | Yes | Route inspected | Not run | PARTIAL |
| `/api/v1/simulations` | POST | Policymaker+ | Yes | Route inspected | Not run | PARTIAL |
| `/api/v1/admin/datasets`, `/admin/jobs` | POST/GET | Admin/data manager | Yes | Listed in OpenAPI | Payload/job behavior not run | PARTIAL |

## Audit update after verification fixes

| Endpoint group | Verified result | Status |
| --- | --- | --- |
| `POST /api/v1/requests` | Valid body 202; empty body 422 with JSON-safe error envelope | PARTIAL |
| Hotspot and recommendation detail/evidence | Detail and evidence 200; missing hotspot 404 | PARTIAL |
| Projects, gaps, simulation | 200 with synthetic SQLite data | PARTIAL |
| Admin dataset and job routes | Register 202, duplicate version 409, jobs 200 | PARTIAL |
| Development auth behavior | Unauthenticated jobs request was 200 because `AUTH_REQUIRED=false` supplies a full-role development actor | PARTIAL |

The request schema uses `raw_text` and nested `location`; it does not accept the audit prompt’s `text`, `latitude`, and `longitude` shorthand. Consumers must use the generated OpenAPI schema.

## Competition implementation update (2026-09-17)

| Endpoint | Authentication | Verified behavior | Status |
|---|---|---|---|
| `GET /api/v1/health/ai` | Data manager or admin | Returns credential-safe provider/model capability state without sending a generation prompt. The no-key Google configuration path reports `configured=false`; it does not disclose secrets. | PASS (unconfigured path) |
| `GET /api/v1/admin/requests/{id}/ai-trace` | Data manager or admin | Added as a privacy-safe evidence API. It returns language, provider/model, Pydantic-validated extraction, embedding metadata, duplicate result, and job states; citizen text is omitted. | PASS (compile/OpenAPI path); live request trace pending configured AI |

The previously documented request-validation 500 is fixed and covered by `backend/tests/test_api_validation.py`. The current backend suite has 25 passing tests. A credentialed Google inference, queue-backed request, and production authorization run remain outside this local audit.
