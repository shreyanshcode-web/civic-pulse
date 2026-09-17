"""Internally consistent synthetic pilot data for a reproducible CivicPulse demo."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from uuid import NAMESPACE_URL, UUID, uuid5

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AdministrativeRegion,
    DemandHotspot,
    GovernmentProject,
    InfrastructureIndicator,
    PriorityScore as PriorityScoreModel,
    Recommendation as RecommendationModel,
    RecommendationEvidence,
)
from app.schemas.scoring import DataMode, PriorityScoreInput
from app.services.scoring import PriorityScorer, RecommendationEngine


SYNTHETIC_DATASET_VERSION = "synthetic-india-pilot-2025.1"


def _stable_id(name: str) -> UUID:
    return uuid5(NAMESPACE_URL, f"https://civicpulse.example/synthetic/{name}")


def _priority_level(score: float) -> str:
    if score >= 90:
        return "critical"
    if score >= 80:
        return "high"
    if score >= 70:
        return "emerging"
    return "adequately_served"


PILOT_ROWS: tuple[dict[str, object], ...] = (
    {
        "district": "Bahraich", "state": "Uttar Pradesh", "sector": "water", "requests": 3821,
        "population": 127400, "lat": 27.57, "lon": 81.59, "gap": 0.94, "demand": 0.98,
        "impact": 0.96, "vulnerability": 0.92, "equity": 0.92, "feasibility": 0.85,
        "overlap": 0.01, "cost": 420_000_000, "title": "Expand rural drinking-water network",
        "villages": 37,
    },
    {
        "district": "Kalahandi", "state": "Odisha", "sector": "healthcare", "requests": 2786,
        "population": 96800, "lat": 19.91, "lon": 83.16, "gap": 0.91, "demand": 0.95,
        "impact": 0.90, "vulnerability": 0.94, "equity": 0.95, "feasibility": 0.85,
        "overlap": 0.02, "cost": 360_000_000, "title": "Strengthen primary healthcare access",
        "villages": 29,
    },
    {
        "district": "Barmer", "state": "Rajasthan", "sector": "road", "requests": 2440,
        "population": 85200, "lat": 25.75, "lon": 71.39, "gap": 0.86, "demand": 0.92,
        "impact": 0.87, "vulnerability": 0.88, "equity": 0.88, "feasibility": 0.80,
        "overlap": 0.00, "cost": 520_000_000, "title": "Upgrade all-weather rural road access",
        "villages": 24,
    },
    {
        "district": "Raichur", "state": "Karnataka", "sector": "water", "requests": 1905,
        "population": 71400, "lat": 16.21, "lon": 77.35, "gap": 0.83, "demand": 0.86,
        "impact": 0.84, "vulnerability": 0.81, "equity": 0.84, "feasibility": 0.77,
        "overlap": 0.04, "cost": 280_000_000, "title": "Restore reliable drinking-water supply",
        "villages": 21,
    },
    {
        "district": "Nandurbar", "state": "Maharashtra", "sector": "education", "requests": 1654,
        "population": 59400, "lat": 21.37, "lon": 74.24, "gap": 0.76, "demand": 0.79,
        "impact": 0.80, "vulnerability": 0.85, "equity": 0.88, "feasibility": 0.76,
        "overlap": 0.05, "cost": 210_000_000, "title": "Improve access to resilient primary schools",
        "villages": 18,
    },
    {
        "district": "Ramanathapuram", "state": "Tamil Nadu", "sector": "road", "requests": 1210,
        "population": 48000, "lat": 9.36, "lon": 78.83, "gap": 0.72, "demand": 0.73,
        "impact": 0.75, "vulnerability": 0.74, "equity": 0.78, "feasibility": 0.76,
        "overlap": 0.03, "cost": 170_000_000, "title": "Repair critical monsoon road links",
        "villages": 15,
    },
    {
        "district": "Gaya", "state": "Bihar", "sector": "healthcare", "requests": 6800,
        "population": 1540000, "lat": 24.79, "lon": 85.00, "gap": 0.77, "demand": 0.80,
        "impact": 0.86, "vulnerability": 0.83, "equity": 0.82, "feasibility": 0.73,
        "overlap": 0.18, "cost": 640_000_000, "title": "Expand community health access",
        "villages": 46,
    },
    {
        "district": "Dhubri", "state": "Assam", "sector": "water", "requests": 6400,
        "population": 1420000, "lat": 26.02, "lon": 89.97, "gap": 0.79, "demand": 0.82,
        "impact": 0.86, "vulnerability": 0.85, "equity": 0.86, "feasibility": 0.69,
        "overlap": 0.20, "cost": 590_000_000, "title": "Strengthen flood-resilient water services",
        "villages": 43,
    },
    {
        "district": "Malkangiri", "state": "Odisha", "sector": "road", "requests": 5800,
        "population": 1230000, "lat": 18.35, "lon": 81.90, "gap": 0.76, "demand": 0.79,
        "impact": 0.82, "vulnerability": 0.88, "equity": 0.90, "feasibility": 0.70,
        "overlap": 0.12, "cost": 720_000_000, "title": "Connect remote communities to essential services",
        "villages": 39,
    },
    {
        "district": "Dantewada", "state": "Chhattisgarh", "sector": "education", "requests": 5200,
        "population": 1140000, "lat": 18.90, "lon": 81.35, "gap": 0.74, "demand": 0.76,
        "impact": 0.80, "vulnerability": 0.86, "equity": 0.91, "feasibility": 0.72,
        "overlap": 0.14, "cost": 470_000_000, "title": "Improve safe learning access in remote villages",
        "villages": 35,
    },
    {
        "district": "Gadchiroli", "state": "Maharashtra", "sector": "healthcare", "requests": 5000,
        "population": 1320000, "lat": 20.18, "lon": 80.00, "gap": 0.70, "demand": 0.74,
        "impact": 0.80, "vulnerability": 0.84, "equity": 0.88, "feasibility": 0.74,
        "overlap": 0.15, "cost": 510_000_000, "title": "Extend primary healthcare coverage",
        "villages": 33,
    },
    {
        "district": "Gumla", "state": "Jharkhand", "sector": "water", "requests": 5376,
        "population": 1461800, "lat": 23.04, "lon": 84.54, "gap": 0.72, "demand": 0.75,
        "impact": 0.81, "vulnerability": 0.83, "equity": 0.86, "feasibility": 0.72,
        "overlap": 0.16, "cost": 450_000_000, "title": "Extend safe drinking-water coverage",
        "villages": 41,
    },
)


def seed_synthetic_data(session: Session) -> bool:
    """Seed the demo once. Every record remains visibly marked synthetic."""

    if session.scalar(select(AdministrativeRegion.id).limit(1)) is not None:
        return False

    scorer = PriorityScorer()
    recommender = RecommendationEngine()
    now = datetime.now(UTC)

    for row in PILOT_ROWS:
        district = str(row["district"])
        sector = str(row["sector"])
        region_id = _stable_id(f"region:{district}")
        hotspot_id = _stable_id(f"hotspot:{district}:{sector}")
        score_id = _stable_id(f"score:{district}:{sector}:1")
        recommendation_id = _stable_id(f"recommendation:{district}:{sector}:1")

        region = AdministrativeRegion(
            id=region_id,
            country_code="IN",
            level="district",
            name=district,
            external_code=f"SYN-{district.upper().replace(' ', '-')}",
            latitude=float(row["lat"]),
            longitude=float(row["lon"]),
        )
        session.add(region)
        session.add(
            InfrastructureIndicator(
                id=_stable_id(f"gap:{district}:{sector}"),
                region_id=region_id,
                infrastructure_type=sector,
                gap_score=float(row["gap"]),
                coverage_value=round(1 - float(row["gap"]), 2),
                confidence=0.88,
                period="2025-Q3",
                dataset_version=SYNTHETIC_DATASET_VERSION,
            )
        )
        if float(row["overlap"]) > 0:
            session.add(
                GovernmentProject(
                    id=_stable_id(f"project:{district}:{sector}"),
                    region_id=region_id,
                    name=f"Synthetic {district} {sector} programme",
                    project_type=sector,
                    status="planned" if float(row["overlap"]) < 0.15 else "under_construction",
                    budget=float(row["cost"]) * 0.2,
                    overlap_probability=float(row["overlap"]),
                    latitude=float(row["lat"]),
                    longitude=float(row["lon"]),
                    dataset_version=SYNTHETIC_DATASET_VERSION,
                )
            )

        score_input = PriorityScoreInput(
            hotspot_id=str(hotspot_id),
            sector=sector,
            demand_intensity=float(row["demand"]),
            infrastructure_gap=float(row["gap"]),
            population_impact=float(row["impact"]),
            vulnerability=float(row["vulnerability"]),
            equity=float(row["equity"]),
            feasibility=float(row["feasibility"]),
            overlap_probability=float(row["overlap"]),
            data_confidence=0.90,
            location_confidence=0.94,
            evidence_confidence=0.92,
            data_freshness=0.88,
            duplicate_signal_risk=0.06,
            request_count=int(row["requests"]),
            affected_population=int(row["population"]),
            affected_localities=int(row["villages"]),
            existing_project_id=str(_stable_id(f"project:{district}:{sector}")) if float(row["overlap"]) > 0 else None,
            existing_project_status="planned" if 0 < float(row["overlap"]) < 0.15 else None,
            estimated_cost=float(row["cost"]),
            currency="INR",
            dataset_versions={
                "citizen_requests": "synthetic-signals-2025.1",
                "infrastructure": SYNTHETIC_DATASET_VERSION,
                "demographics": "synthetic-demographics-2025.1",
                "locations": "synthetic-boundaries-2025.1",
                "assets_and_projects": SYNTHETIC_DATASET_VERSION,
                "access_indicators": "synthetic-access-2025.1",
            },
            data_mode=DataMode.SYNTHETIC,
        )
        score = scorer.calculate(score_input)
        recommendation_contract = recommender.recommend(score, score_input)
        hotspot = DemandHotspot(
            id=hotspot_id,
            region_id=region_id,
            infrastructure_type=sector,
            priority_level=_priority_level(score.priority_score),
            request_count=int(row["requests"]),
            affected_population=int(row["population"]),
            demand_intensity=float(row["demand"]),
            priority_score=score.priority_score,
            latitude=float(row["lat"]),
            longitude=float(row["lon"]),
            updated_at=now,
        )
        session.add(hotspot)
        session.add(
            PriorityScoreModel(
                id=score_id,
                hotspot_id=hotspot_id,
                score=score.priority_score,
                components_json={key.value: value.normalized_value for key, value in score.components.items()},
                weights_json={key.value: value for key, value in score.weights.items()},
                penalties_json=score.penalties.model_dump(mode="json"),
                methodology_version=score.methodology_version,
                dataset_snapshot=score.dataset_snapshot,
                calculated_at=now,
            )
        )
        session.add(
            RecommendationModel(
                id=recommendation_id,
                priority_score_id=score_id,
                title=str(row["title"]),
                action_code=recommendation_contract.action_code,
                status="proposed",
                confidence=score.confidence,
                estimated_cost=float(row["cost"]),
                estimated_beneficiaries=round(int(row["population"]) * 0.58),
                currency="INR",
                explanation=(
                    f"This proposal combines {int(row['requests']):,} independently clustered citizen signals "
                    f"across {int(row['villages'])} localities with a documented {sector} service gap. "
                    "The score accounts for population impact, equity, feasibility, and existing investment overlap."
                ),
                version=1,
            )
        )
        for index, evidence in enumerate(recommendation_contract.evidence):
            session.add(
                RecommendationEvidence(
                    id=_stable_id(f"evidence:{district}:{sector}:{index}"),
                    recommendation_id=recommendation_id,
                    evidence_type=evidence.evidence_type,
                    metric_name=evidence.metric_name,
                    value_json=json.dumps(evidence.value),
                    unit=evidence.unit,
                    source_ref=evidence.source_ref,
                )
            )
    session.commit()
    return True
