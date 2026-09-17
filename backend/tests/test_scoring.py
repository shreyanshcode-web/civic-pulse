from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.schemas.scoring import PriorityScoreInput, ScoringProfile
from app.services.scoring import PriorityScorer, RecommendationEngine


def make_input(**changes: object) -> PriorityScoreInput:
    values: dict[str, object] = {
        "hotspot_id": "hotspot-001",
        "sector": "water",
        "demand_intensity": 0.90,
        "infrastructure_gap": 0.80,
        "population_impact": 0.70,
        "vulnerability": 0.60,
        "equity": 0.50,
        "feasibility": 0.40,
    }
    values.update(changes)
    return PriorityScoreInput(**values)


def test_default_profile_uses_documented_weighted_formula() -> None:
    score = PriorityScorer.calculate(make_input(overlap_probability=0.20))

    # 100 * (.9*.25 + .8*.2 + .7*.2 + .6*.15 + .5*.1 + .4*.1) = 70.5
    # Project overlap penalty is .2 * 20 = 4.0; all confidence factors are 1.
    assert score.base_score == 70.5
    assert score.penalties.overlap_penalty == 4.0
    assert score.penalties.confidence_penalty == 0.0
    assert score.priority_score == 66.5
    assert score.components["demand_intensity"].weighted_points == 22.5
    assert score.methodology_version == "1.0"


def test_confidence_penalty_includes_duplicate_signal_quality() -> None:
    score = PriorityScorer.calculate(
        make_input(
            demand_intensity=1.0,
            infrastructure_gap=1.0,
            population_impact=1.0,
            vulnerability=1.0,
            equity=1.0,
            feasibility=1.0,
            overlap_probability=0.5,
            data_confidence=0.5,
            location_confidence=0.5,
            evidence_confidence=0.5,
            data_freshness=0.5,
            duplicate_signal_risk=0.5,
        )
    )

    assert score.confidence == 0.5
    assert score.penalties.overlap_penalty == 10.0
    assert score.penalties.confidence_penalty == 7.5
    assert score.penalties.total_penalty == 17.5
    assert score.priority_score == 82.5
    assert score.requires_review is True
    assert score.penalties.confidence_factors["duplicate_signal_quality"] == 0.5


def test_score_is_clamped_to_zero_when_penalties_exceed_base() -> None:
    profile = ScoringProfile(max_overlap_penalty=100.0, max_confidence_penalty=100.0)
    score = PriorityScorer.calculate(
        make_input(
            demand_intensity=0.0,
            infrastructure_gap=0.0,
            population_impact=0.0,
            vulnerability=0.0,
            equity=0.0,
            feasibility=0.0,
            overlap_probability=1.0,
            data_confidence=0.0,
            location_confidence=0.0,
            evidence_confidence=0.0,
            data_freshness=0.0,
            duplicate_signal_risk=1.0,
        ),
        profile,
    )

    assert score.base_score == 0.0
    assert score.priority_score == 0.0
    assert score.priority_band.value == "low"


def test_profile_rejects_missing_or_unbalanced_weights() -> None:
    with pytest.raises(ValidationError, match="component_weights must contain"):
        ScoringProfile(component_weights={})

    with pytest.raises(ValidationError, match="component_weights must sum to 1.0"):
        ScoringProfile(
            component_weights={
                "demand_intensity": 0.25,
                "infrastructure_gap": 0.20,
                "population_impact": 0.20,
                "vulnerability": 0.15,
                "equity": 0.10,
                "feasibility": 0.20,
            }
        )


def test_recommendation_changes_when_existing_investment_overlap_is_high() -> None:
    score_input = make_input(
        overlap_probability=0.80,
        request_count=3821,
        affected_population=127400,
        affected_localities=43,
        existing_project_id="project-77",
        existing_project_status="under_construction",
        estimated_cost=5000000,
        currency="usd",
        dataset_versions={
            "citizen_requests": "requests-2026-09",
            "infrastructure": "gaps-2026-q3",
            "demographics": "population-2026",
        },
    )
    score = PriorityScorer.calculate(score_input)

    recommendation = RecommendationEngine().recommend(score, score_input)

    assert recommendation.action_code == "investigate_or_accelerate_existing"
    assert recommendation.existing_project_overlap == 0.80
    assert recommendation.estimated_beneficiaries == 127400
    assert recommendation.currency == "USD"
    assert "existing_project_overlap_detected" in recommendation.rationale_codes
    assert any(
        item.metric_name == "request_count" and item.value == 3821
        for item in recommendation.evidence
    )
    assert any(
        item.metric_name == "project_status" and item.value == "under_construction"
        for item in recommendation.evidence
    )


def test_recommendation_uses_sector_action_without_overlap() -> None:
    score_input = make_input(sector="roads")
    recommendation = RecommendationEngine().recommend(
        PriorityScorer.calculate(score_input), score_input
    )

    assert recommendation.action_code == "repair_or_upgrade_road_access"


def test_recommendation_rejects_evidence_from_another_hotspot() -> None:
    score = PriorityScorer.calculate(make_input(hotspot_id="hotspot-a"))

    with pytest.raises(ValueError, match="same hotspot"):
        RecommendationEngine().recommend(score, make_input(hotspot_id="hotspot-b"))


def test_recommendation_uses_the_scored_profile_overlap_threshold() -> None:
    profile = ScoringProfile(overlap_action_threshold=0.90)
    score_input = make_input(overlap_probability=0.70)
    score = PriorityScorer.calculate(score_input, profile)

    recommendation = RecommendationEngine().recommend(score, score_input)

    assert score.methodology["overlap_action_threshold"] == 0.90
    assert recommendation.action_code == "expand_or_upgrade_water_service"


def test_calculate_many_uses_one_profile_without_sharing_result_components() -> None:
    profile = ScoringProfile(profile_id="state-programme", methodology_version="2.1")
    scores = PriorityScorer.calculate_many(
        [
            make_input(hotspot_id="hotspot-a"),
            make_input(hotspot_id="hotspot-b", demand_intensity=0.10),
        ],
        profile,
    )

    assert [score.hotspot_id for score in scores] == ["hotspot-a", "hotspot-b"]
    assert all(score.profile_id == "state-programme" for score in scores)
    assert all(score.methodology_version == "2.1" for score in scores)
    assert scores[0].components is not scores[1].components
    assert scores[0].priority_score > scores[1].priority_score
