# CivicPulse AI backend architecture

## 1. System shape

CivicPulse is a modular FastAPI application. PostgreSQL with PostGIS is the source of truth; Redis is only used for queues, caches, and rate limiting. The system preserves three separate layers:

1. **Evidence** — citizen submissions and versioned public datasets.
2. **Intelligence** — normalized requests, clusters, gaps, metrics, and deterministic scores.
3. **Recommendations** — a proposed intervention plus evidence and methodology that supports it.

This separation prevents an LLM or a complaint count from becoming an unexplained policy decision. The MVP runs as a modular monolith with independently scalable worker processes. Each domain has a clear interface so it can become a service later without changing its contracts.

```mermaid
flowchart TB
  channels[Web · SMS · IVR · Messaging · Imports] --> api[FastAPI API]
  api --> auth[Auth and RBAC]
  api --> postgres[(PostgreSQL + PostGIS)]
  api --> queue[(Redis queue)]
  api --> objects[(S3-compatible object storage)]
  queue --> workers[Idempotent worker processes]
  workers --> ai[Provider-agnostic AI adapters]
  workers --> postgres
  postgres --> intelligence[Aggregation and intelligence engine]
  intelligence --> scoring[Deterministic priority scoring]
  scoring --> recommendations[Recommendations and evidence]
  recommendations --> api
  api --> dashboard[React / Next.js dashboard]
```

### Components and responsibilities

| Component | Responsibility | Why it exists |
| --- | --- | --- |
| API | Validates and accepts requests; serves dashboard data | Keeps client channels independent from internal processing |
| Auth/RBAC | OAuth2/JWT identity, permissions, audit context | Limits sensitive data to authorized roles |
| Request domain | Stores immutable raw submissions and processing state | Preserves source evidence and makes processing traceable |
| Object store | Holds audio, images, and documents | Avoids placing large or sensitive media in the database |
| Queue and workers | Runs slow/retryable processing outside the request path | Ingestion remains available when AI is slow or unavailable |
| AI adapters | STT, translation, extraction, embeddings, language detection | Supports cloud or sovereign/local model providers |
| PostGIS data layer | Regions, locations, assets, service areas, proximity queries | Provides reliable geographic intelligence |
| Data fusion | Resolves versioned demographic, gap, and investment indicators | Keeps citizen demand distinct from verified need |
| Intelligence engine | Deduplication, clusters, hotspots, impact estimates | Turns individual signals into candidate issues |
| Scoring engine | Applies transparent, configured, deterministic weights | Produces reproducible priorities |
| Recommendation layer | Chooses a policy action and exposes its evidence | Makes output useful without hiding methodology |

### Module boundaries

```
backend/app/
  api/routes/          # HTTP contracts and dependencies only
  core/                # config, logging, security, errors
  domains/             # request, region, project, dataset repositories and services
  services/            # ingestion, AI, geolocation, deduplication, clustering, scoring
  schemas/             # Pydantic input/output contracts
  models/              # SQLAlchemy/PostGIS models
  workers/             # background task entry points
  db/                  # sessions, migrations, seed data
```

No route directly manipulates a recommendation score, calls an AI provider, or exposes database models. Routes call domain services through typed schemas.

## 2. Request lifecycle

```mermaid
sequenceDiagram
  participant C as Citizen channel
  participant A as API
  participant D as PostgreSQL
  participant Q as Redis queue
  participant W as Worker
  participant I as Intelligence engine
  participant P as Policy dashboard
  C->>A: POST /api/v1/requests
  A->>D: Save raw request, status RECEIVED
  A->>Q: Enqueue process_request(request_id)
  A-->>C: 202 request_id, status processing
  Q->>W: Deliver job
  W->>D: Transition through validated, processing
  W->>W: Detect language, transcribe, translate, extract
  W->>W: Resolve location, deduplicate, enrich
  W->>D: Save append-only processing results
  W->>I: Rebuild affected cluster/hotspot
  I->>D: Store metrics, score, evidence, recommendation
  P->>A: GET dashboard / hotspot / recommendation
  A->>D: Read aggregated, privacy-safe view
  A-->>P: JSON data + methodology metadata
```

The API returns `202 Accepted` after durable storage and job enqueue. A request never waits on AI. The state machine is explicit:

`RECEIVED → VALIDATED → PROCESSING → PROCESSED → ENRICHED → AGGREGATED`

Failures move to `REVIEW_REQUIRED` when manual correction is sensible, or `FAILED` for a terminal processing error. Transitions are validated centrally and every transition is appended to `request_processing_jobs` and `audit_logs`.

When AI is unavailable, the request remains stored, the job retries with exponential backoff, and user-supplied text can still be queued for human review. A missing location produces a processed request without geographic aggregation; it does not invent coordinates.

## 3. Data model and ERD

The MVP uses UUID primary keys, `timestamptz`, Unicode text, `numeric` for currency, and ISO country/language codes. Sensitive identity data is kept separate from submissions. Geography uses `geography(Point,4326)` and `geometry(MultiPolygon,4326)` where appropriate.

```mermaid
erDiagram
  USERS ||--o{ AUDIT_LOGS : creates
  USERS ||--o{ CITIZEN_IDENTITIES : owns
  CITIZEN_IDENTITIES ||--o{ CITIZEN_REQUESTS : submits
  REQUEST_SOURCES ||--o{ CITIZEN_REQUESTS : receives
  CITIZEN_REQUESTS ||--o{ REQUEST_MEDIA : has
  CITIZEN_REQUESTS ||--o{ REQUEST_TRANSLATIONS : has
  CITIZEN_REQUESTS ||--o{ REQUEST_CLASSIFICATIONS : has
  CITIZEN_REQUESTS ||--o{ REQUEST_PROCESSING_JOBS : processes
  CITIZEN_REQUESTS }o--|| LOCATIONS : resolves_to
  CITIZEN_REQUESTS }o--o| REQUEST_CLUSTERS : belongs_to
  ADMINISTRATIVE_REGIONS ||--o{ LOCATIONS : contains
  ADMINISTRATIVE_REGIONS ||--o{ DEMOGRAPHIC_INDICATORS : has
  ADMINISTRATIVE_REGIONS ||--o{ INFRASTRUCTURE_INDICATORS : has
  ADMINISTRATIVE_REGIONS ||--o{ GOVERNMENT_PROJECTS : hosts
  REQUEST_CLUSTERS ||--o{ DEMAND_HOTSPOTS : creates
  DEMAND_HOTSPOTS ||--o{ PRIORITY_SCORES : evaluated_by
  PRIORITY_SCORES ||--|| RECOMMENDATIONS : supports
  RECOMMENDATIONS ||--o{ RECOMMENDATION_EVIDENCE : explains
  DATASETS ||--o{ DATASET_VERSIONS : versions
  DATASET_VERSIONS ||--o{ DEMOGRAPHIC_INDICATORS : sources
```

### Core transactional tables

| Table | Key fields | Relationships and indexes |
| --- | --- | --- |
| `users` | `id`, `email`, `status`, `created_at` | Unique normalized email; linked to roles and audit logs |
| `roles`, `user_roles` | `role_name`, `user_id`, `role_id` | Roles: citizen, analyst, policymaker, admin, data_manager; unique user-role pair |
| `citizen_identities` | `id`, `pseudonymous_id`, encrypted contact reference | Separate retention policy; no identity fields are used in analytics |
| `request_sources` | `id`, `kind`, `adapter_version` | One source per request; kind is an enum (`web`, `sms`, `voice`, `api`, etc.) |
| `citizen_requests` | `id`, `source_id`, `identity_id?`, `raw_text`, `original_language`, `status`, `submitted_at`, `location_id?`, `content_hash`, `cluster_id?`, `privacy_level` | Index status/submitted_at, language, category, cluster; unique source reference; raw content encrypted at rest where required |
| `request_media` | `id`, `request_id`, `object_key`, `mime_type`, `sha256`, `size_bytes` | Unique SHA-256 per request; object key only, never file bytes |
| `request_translations` | `id`, `request_id`, `source_text_hash`, `target_language`, `text`, `provider`, `model_version`, `confidence` | Unique request/source-hash/target-language; append-only results |
| `request_classifications` | `id`, `request_id`, `intent`, `infrastructure_type`, `problem_type`, `severity`, `urgency`, `confidence`, `model_version`, `review_status` | Index infrastructure type, review status; schema-validated only |
| `request_processing_jobs` | `id`, `request_id`, `step`, `status`, `idempotency_key`, `retry_count`, `started_at`, `completed_at`, `error_code` | Unique idempotency key; index status/created_at for workers |
| `locations` | `id`, `point`, `formatted_label`, `country_code`, hierarchy fields, `confidence`, `resolution_method` | GiST index on `point`; indexes country/state/district/village |
| `administrative_regions` | `id`, `country_code`, `level`, `name`, `parent_id`, `boundary`, `external_code` | Unique country/level/external code; GiST on boundary; supports arbitrary country hierarchies |

### Intelligence and reference tables

| Table | Key fields | Relationships and indexes |
| --- | --- | --- |
| `datasets` | `id`, `name`, `owner`, `license`, `data_mode` | `data_mode` explicitly distinguishes synthetic, observed, and estimated data |
| `dataset_versions` | `id`, `dataset_id`, `version`, `source_url`, `checksum`, `coverage_level`, `retrieved_at`, `valid_from`, `valid_to` | Unique dataset/version; provenance for every numeric input |
| `demographic_indicators` | `region_id`, `dataset_version_id`, `metric`, `value`, `confidence`, `period` | Unique region/version/metric/period; index region/metric |
| `infrastructure_assets` | `id`, `asset_type`, `location`, `service_area`, `status`, `dataset_version_id` | GiST indexes on location and service area; index asset type/status |
| `infrastructure_indicators` | `region_id`, `dataset_version_id`, `infrastructure_type`, `gap_score`, `coverage_value`, `period` | Unique region/version/type/period |
| `government_projects` | `id`, `region_id`, `project_type`, `status`, `budget`, `geometry`, `start_date`, `end_date`, `dataset_version_id` | GiST geometry; index status/type/region; used for overlap detection |
| `investment_plans` | `id`, `region_id`, `sector`, `planned_amount`, `period`, `dataset_version_id` | Index region/sector/period |
| `request_clusters` | `id`, `region_id`, `infrastructure_type`, `window_start`, `window_end`, `centroid`, `request_count`, `confidence` | Unique active grouping key; GiST centroid; index region/type/window |
| `demand_hotspots` | `id`, `cluster_id`, `region_id`, `geometry`, `demand_intensity`, `affected_population`, `calculation_version` | GiST geometry; index intensity descending and region/type |
| `priority_scores` | `id`, `hotspot_id`, `score`, `components_json`, `weights_json`, `penalties_json`, `methodology_version`, `dataset_snapshot`, `calculated_at` | Index hotspot/calculated_at and score descending; immutable calculation snapshot |
| `recommendations` | `id`, `priority_score_id`, `action_code`, `status`, `confidence`, `estimated_cost`, `estimated_beneficiaries`, `version` | Unique score/version; policy review status is separate from score |
| `recommendation_evidence` | `id`, `recommendation_id`, `evidence_type`, `metric_name`, `value`, `unit`, `source_ref` | Index recommendation/evidence type; references dataset versions or clusters |
| `audit_logs` | `id`, `actor_id?`, `action`, `resource_type`, `resource_id`, `request_id`, `before_hash`, `after_hash`, `occurred_at` | Append-only; index resource and actor/time |

`components_json`, `weights_json`, and `dataset_snapshot` are JSONB because their keys are versioned scoring metadata, not mutable business entities. They are not substitutes for the normalized evidence tables.

## 4. API contract

All endpoints are under `/api/v1`, use JSON, return `{ "data": ..., "meta": { "request_id": ... } }`, and paginate collection results with cursor pagination. Errors return `{ "error": { "code", "message", "request_id", "details?" } }`.

| Method and route | Contract | Auth | Errors |
| --- | --- | --- | --- |
| `POST /requests` | Accepts `source`, `source_reference`, `raw_text?`, `media?`, `language?`, `location_hint?`, `metadata?`; returns `202 {request_id,status}` | Citizen or trusted source key | 400 invalid source, 413 file too large, 415 invalid MIME, 429 rate limited |
| `GET /requests/{id}` | Returns privacy-filtered request evidence and current derived fields | Owner, analyst, or admin | 403, 404 |
| `GET /requests/{id}/status` | Returns pipeline state, latest job and review status | Owner, analyst, or admin | 403, 404 |
| `GET /hotspots` | Filters: country, region, sector, minimum_score, time range; returns map-safe aggregates | Analyst+ | 400 invalid filter |
| `GET /hotspots/{id}` | Returns hotspot metrics, geometry, active score and recommendation reference | Analyst+ | 404 |
| `GET /regions/{id}/development-summary` | Returns demand, gaps, projects, and aggregates for one administrative region | Analyst+ | 404 |
| `GET /recommendations` | Filters by region, sector, status; returns ranked recommendation cards | Policymaker+ | 400 invalid filter |
| `GET /recommendations/{id}` | Returns recommended action, score, estimates and methodology | Policymaker+ | 404 |
| `GET /recommendations/{id}/evidence` | Returns structured evidence and source versions | Policymaker+ | 404 |
| `GET /infrastructure/gaps` | Returns region or geometry-filtered gap indicators | Analyst+ | 400, 404 |
| `GET /projects` | Returns public investment/project overlap candidates | Analyst+ | 400 |
| `POST /simulations` | Accepts `budget`, `currency`, `region_id?`, `objective`, sector constraints; returns explicitly simulated project mix | Policymaker+ | 400 invalid constraints, 422 unsupported currency/objective |
| `GET /analytics/overview` | Returns national totals, top gaps, affected population, priority projects and `data_mode` | Analyst+ | 400 |
| `GET /analytics/demand` | Time/region/sector demand series and language coverage | Analyst+ | 400 |
| `GET /analytics/infrastructure` | Gap and investment-overlap series | Analyst+ | 400 |
| `POST /admin/datasets` | Registers a validated data import/version and queues ingestion | Data manager+ | 409 version exists, 422 invalid provenance |
| `GET /admin/jobs` | Paginated jobs and retry state | Admin or data manager | 403 |
| `GET /health`, `/health/live`, `/health/ready` | Process liveness and dependency readiness | Public/internal network | 503 on unready |

The request schema never accepts a `role`, a derived score, a cluster ID, or a direct processing status from a client. Public maps use aggregated geometry and counts only; they never return a citizen identity, telephone number, or exact home location.

## 5. AI and multilingual processing

Provider interfaces are internal protocols:

```text
SpeechToTextProvider.transcribe(media) -> TranscriptionResult
LanguageProvider.detect(text) -> LanguageResult
TranslationProvider.translate(text, source, target) -> TranslationResult
ExtractionProvider.extract(text) -> StructuredExtraction
EmbeddingProvider.embed(text) -> EmbeddingResult
```

Each result contains provider name, model version, latency, content hash, confidence, and raw provider response reference. The interface can be implemented by OpenAI-compatible, local, or sovereign providers. Business logic uses the interface, never a provider SDK.

The canonical semantic representation contains intent, issue, infrastructure type, problem type, severity, urgency, affected services, location mentions, and confidence. Pydantic validates output after provider calls. A failed schema validation is recorded as a provider failure and sends the request to retry or `REVIEW_REQUIRED`; raw model output does not enter business tables as truth.

Original audio and text are immutable. The platform stores the detected language, transcription, translation to a configured working language, and the language-neutral extraction separately. Translation failure leaves the original content intact. STT failure marks transcription as failed without rejecting a text-capable request. Low extraction confidence, unsupported language, or ambiguous location routes the request to analyst review.

Embeddings serve near-duplicate matching and semantic clustering. They are not used to assign a priority score directly. The raw message is checked first with a normalized content hash, then approximate text similarity, then vector similarity plus sector/location/time compatibility.

## 6. Intelligence and scoring methodology

For a hotspot `h`, inputs are normalized to `[0, 1]` and time-windowed. Scores use configured country/region methodology profiles; no India-specific constant appears in the core engine.

```text
base(h) = 100 × (
  0.25 × demand_intensity
  + 0.20 × infrastructure_gap
  + 0.20 × population_impact
  + 0.15 × vulnerability
  + 0.10 × equity
  + 0.10 × feasibility
)

priority(h) = clamp(base(h) - overlap_penalty - confidence_penalty, 0, 100)
```

| Component | Meaning | Source |
| --- | --- | --- |
| Demand intensity | Independently clustered citizen signals adjusted for time, duplication, and channel access | Requests and clusters |
| Infrastructure gap | Measured lack of coverage, condition, or service reliability | Versioned infrastructure indicators |
| Population impact | Estimated people reached by the plausible intervention | Demographics and service areas |
| Vulnerability | Socioeconomic need applicable to the affected population | Versioned demographic indicators |
| Equity | Underserved/connectivity-adjusted need; prevents digital voice from dominating | Demographics, access indicators, channel coverage |
| Feasibility | Evidence-backed readiness such as land, network proximity, and implementation conditions | Project/asset and analyst data |
| Overlap penalty | Existing planned or active investment for the same purpose and geography | Government projects/investment plans |
| Confidence penalty | Uncertain location, stale data, weak evidence, or unresolved duplication | Pipeline and dataset metadata |

Weights, eligibility rules, thresholds, and penalties are versioned configuration. `priority_scores` stores the exact weights, normalized components, provenance snapshot, and algorithm version used. A recommendation is reproducible months later even after source datasets change. Scores never constitute a binding decision; analysts can approve, decline, or request correction with an audit record.

### Clustering, hotspots, and overlap

The MVP aggregates requests by administrative region, infrastructure type, 90-day window, and a configurable grid cell. Requests join only if their semantic similarity and geographic distance pass sector-specific thresholds. This is transparent and works well at hackathon scale. At higher density it may graduate to H3 indexing and DBSCAN while retaining the same `request_clusters` contract.

Overlap is a confidence-weighted geographic and semantic match against active/planned government projects. A high overlap changes the action from `build_new` to `investigate_or_accelerate_existing` and adds explicit evidence; it does not erase citizen demand.

## 7. External data pipeline

Data managers register every import with provenance before it enters production calculations. The import process validates schema, geography, period, country code, units, license, checksum, and record count. It creates a new `dataset_version`, stages rows, runs quality checks, then publishes atomically. Failed validation leaves the previous good version active.

```mermaid
flowchart LR
  source[Official source or synthetic generator] --> register[Register provenance]
  register --> stage[Staging validation]
  stage --> quality[Schema, unit, geography, freshness checks]
  quality --> publish[Publish immutable version]
  publish --> fusion[Region and asset indicators]
  fusion --> score[Priority calculation]
```

Conflicting datasets remain independently versioned. A configured source-precedence rule chooses the calculation input and records the alternative source in the score metadata. Data that is stale beyond its declared cadence lowers confidence and may be excluded by policy. The synthetic generator uses the same import contract and forces `DATA_MODE=synthetic` through every analytics response and dashboard surface.

## 8. Async processing and recovery

Workers use named queues: `media`, `ai`, `geolocation`, `intelligence`, and `low_priority`. A job has an idempotency key based on request ID, step, input hash, provider/model version, and pipeline version. Retries use bounded exponential backoff and dead-letter failed jobs after the configured limit. Replaying a job either finds its completed matching output or safely writes a new immutable processing attempt.

After request enrichment, a debounced aggregation job recomputes only the affected region/sector/window. Score recalculation uses snapshot reads and a transaction so the dashboard never sees an incomplete recommendation. Long-running bulk imports use batch jobs and do not compete with citizen ingestion queues.

## 9. Security, privacy, and auditability

Authentication is JWT/OAuth2-compatible and authorization is role and resource based. The API verifies issuer, audience, expiry, and token scopes. Role assignment is administrative only. Trusted channel adapters use scoped service credentials, distinct from human JWTs.

* Raw PII is minimized at intake, isolated in `citizen_identities`, encrypted, and governed by retention/deletion policies.
* Dashboard endpoints return aggregates by default; sensitive raw evidence requires a specific analyst permission and creates an audit event.
* Requests, uploads, and imports are schema validated, MIME-sniffed, size limited, virus scanned in production, and rate limited.
* CORS uses an allow-list; secrets come only from environment/secret stores; logs redact content and credentials.
* ORM query parameterization, dependency scanning, backups, TLS, encryption at rest, and least-privilege database roles are baseline controls.
* Every access to raw content, dataset publish, score recalculation, model/provider result, and analyst correction is append-only audited with actor, time, request ID, and before/after hashes.

## 10. Deployment and operations

Development uses Docker Compose: API, worker, PostgreSQL/PostGIS, Redis, MinIO, and optional local AI adapters. Migrations run as an explicit job before the API is made ready. `.env.example` lists `DATABASE_URL`, `REDIS_URL`, `OBJECT_STORAGE_URL`, `JWT_SECRET`, `AI_PROVIDER`, `DATA_MODE`, and provider credentials without real values.

Staging adds a managed database, object storage, observability, and a synthetic or approved dataset. Production runs stateless API and worker deployments in Kubernetes, with managed Postgres/PostGIS, Redis, S3-compatible storage, secret manager, ingress/TLS, horizontal pod autoscaling, scheduled backups, and network policies. Queue depth drives worker scaling; API request rate drives API scaling.

Every request carries a correlation/request ID. Structured JSON logs include endpoint, user/actor pseudonym, status, latency, and error code. Metrics include ingestion count, processing latency/failures, provider latency, queue depth, hotpots calculated, recommendation count, and API error rate. Readiness checks verify database, Redis, and required migration version; liveness only checks the process.

## 11. Growth strategy

| Stage | Scale | Design change |
| --- | --- | --- |
| Hackathon | 10,000 requests | One regional deployment, Compose, PostGIS aggregation, simple workers, synthetic data |
| Pilot | 1 million requests | Managed Postgres read replicas, Redis-backed queues, object lifecycle rules, H3/grid aggregation, partitioned request tables, cached analytics |
| National/multi-country | 100 million+ | Country partitioning, database sharding by geography/time, bulk embedding pipeline, stream/event backbone, OLAP replica for dashboard analytics, independently scaled AI and aggregation services |

The API schemas, scoring snapshot, provider interfaces, administrative hierarchy, locale/currency configuration, and country-aware datasets remain stable across these stages. Scaling introduces partitions and extractable services behind those contracts rather than a rewrite.

## 12. Hackathon MVP boundary and implementation plan

| Must build | Should build | Future |
| --- | --- | --- |
| FastAPI foundation, health checks, config, Compose | JWT/RBAC with analyst and policymaker roles | Full OAuth federation and citizen accounts |
| Text request ingestion and immutable evidence storage | Voice provider mock plus object storage | Production IVR, WhatsApp, and SMS adapters |
| Deterministic rules/provider mock for language, extraction, location | Pluggable real STT, translation, embeddings | Self-hosted model fleet and offline processing |
| Synthetic regions, gap indicators, projects and import provenance | PostGIS proximity and project-overlap scoring | National source-data connectors |
| Exact/near duplicate checks, simple cluster/hotspot aggregation | Vector/embedding similarity | DBSCAN/H3 at national density |
| Configured priority scoring, recommendations, evidence | Policy simulator using estimated cost bands | Cost-data calibration and advanced optimizer |
| Overview, hotspots, recommendations and simulation APIs | Admin import/review endpoints | Advanced governance and cross-country deployments |

### Incremental delivery

1. **Foundation:** create project layout, configuration, structured logs, health endpoints, Docker Compose, SQLAlchemy/Alembic, and tests.
2. **Ingestion:** add request schemas, persistent request/job models, `POST /requests`, status endpoint, queue stub, and API contract tests.
3. **Processing:** add provider protocols, deterministic/mock processors, immutable translation/classification records, confidence routing, and review state.
4. **Geospatial and fusion:** add PostGIS models, synthetic data import, location resolver, region summary, and project overlap.
5. **Intelligence:** add deduplication, aggregation, hotspots, priority scorer unit tests, recommendations, and evidence endpoints.
6. **Dashboard support and security:** add analytics/simulation APIs, privacy filters, RBAC, audit logs, integration test path, and deployment checks.

## 13. Architecture quality checks

| Risk | Designed response |
| --- | --- |
| AI provider outage | Durable ingestion, retry queues, provider abstraction, original evidence retained, human review fallback |
| Unresolved location | Process non-geographic evidence, mark confidence, queue for review; never fabricate coordinates |
| 100,000 duplicate reports | Cluster into one issue while retaining independent signal count and duplicate-risk confidence |
| Stale or conflicting public data | Versioned provenance, freshness penalties, source precedence, active-version rollback |
| Digitally biased demand | Equity and access indicators prevent complaint volume from determining priority alone |
| Incorrect recommendation | Explainable evidence, methodology snapshot, analyst approval/correction, and audit trail |
| Six-month reproducibility | Immutable processing outputs, score components/weights, model version, and dataset-version snapshot |
| Sovereign/local AI requirement | Provider protocols keep model dependencies outside business logic |
| Partial evidence | Confidence penalties and `REVIEW_REQUIRED`; calculations clearly label observed, estimated, or simulated data |
| BRICS expansion | Country, hierarchy, language, currency, provider, and dataset configuration are data-driven |

This design is ready for Phase 1 implementation without committing the project to premature microservices or a particular AI vendor.
