# Competition scorecard

| Area | Weight | Assessment | Evidence |
|---|---:|---|---|
| Problem–solution fit | 20% | Strong: citizen signals become traceable development priorities and non-binding interventions. | Request, hotspot, scoring, recommendation, and simulation API/domain implementation. |
| AI / technical execution | 25% | Partial pending credentialed verification: Gemini structured extraction, translation, embeddings, and Cloud Speech adapters are integrated; scorer remains deterministic. | `test_google_provider.py`, `GOOGLE_AI_AUDIT.md`. |
| India reach | 20% | Strong data model, configurable language list, and 12-state synthetic demo coverage; public-state data ingestion remains work. | `AdministrativeRegion`, `scripts/generate_demo_data.py`. |
| Impact potential | 15% | Demonstrates demand, population, gaps, and investment overlap. All current headline data is synthetic. | Seed data and score evidence. |
| Deployability / scalability | 20% | Partial: Compose, migrations, Cloud Run manifest and production settings exist. Live Docker/PostgreSQL/Redis/Cloud execution is still unverified here. | `docker-compose.yml`, `deploy/cloudrun-service.yaml`, `PREFLIGHT_AUDIT.md`. |

## Gate before submission

The project is competition-ready only after the remaining live checks pass: a credentialed Gemini structured extraction and embedding, Hindi Android voice through Cloud Speech, a PostgreSQL/PostGIS/pgvector migration, Redis/Celery queue processing, object storage, and a deployed dashboard/mobile API run. Until then, present it as an implemented prototype with verified local code paths and clearly identified integration validation still required.
