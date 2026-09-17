# Judge demo script (3–5 minutes)

Use only the clearly labeled synthetic competition dataset for any demo statistics. Ensure the API and Celery worker show healthy checks before beginning. Configure Google AI first and confirm `/api/v1/health/ai` reports the configured provider as reachable.

1. Open the mobile app and choose **Hindi**.
2. Sign in, start a report, record an Android voice report about an unsafe road or broken water service, attach a photo and GPS location, then submit it.
3. Show the returned request ID and the real processing states at `GET /api/v1/requests/{id}/status`; do not narrate progress before it is persisted.
4. Open the protected `GET /api/v1/admin/requests/{id}/ai-trace` view. It shows the input language, Google provider/model, Pydantic-validated structured classification, embedding metadata, duplicate result, and job states without displaying citizen text.
5. Open dashboard analytics, inspect the matching hotspot, and show its request count and priority score.
6. Open the related recommendation and evidence. Explain that the deterministic scorer—not Gemini—computed the number from demand, gap, population impact, vulnerability, equity, feasibility, confidence, and existing-project overlap.
7. Run a budget simulation and point out its explicit `simulated` data classification.
8. Drill dashboard geography from India to a state and district. State that all seed figures are synthetic demonstration data, not official government statistics.

If Google AI or Cloud Speech is unavailable, stop the live-AI claim, demonstrate the persisted failure/review state, and use the deterministic seeded dashboard only. Do not imply that a fallback rule classifier is Gemini.
