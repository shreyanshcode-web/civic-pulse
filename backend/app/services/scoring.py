"""Deterministic, database-free priority scoring and recommendation services."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.schemas.scoring import (
    ConfidenceFactor,
    PriorityBand,
    PriorityComponent,
    PriorityScore,
    PriorityScoreInput,
    Recommendation,
    RecommendationEvidence,
    ScoringProfile,
    ScoreComponent,
    PenaltyBreakdown,
)


def _round_points(value: float) -> float:
    """Use a stable presentation precision without changing input precision."""

    return round(value, 2)


def _clamp_score(value: float) -> float:
    return min(100.0, max(0.0, value))


class PriorityScorer:
    """Apply a configured CivicPulse scoring methodology to one hotspot.

    The scorer intentionally accepts only already-normalized intelligence
    metrics.  Fetching indicators, resolving geography, or estimating impact
    belongs upstream so this class remains deterministic and easy to test.
    """

    @staticmethod
    def calculate(
        score_input: PriorityScoreInput,
        profile: ScoringProfile | None = None,
    ) -> PriorityScore:
        profile = profile or ScoringProfile()
        input_components = score_input.component_values()
        components: dict[PriorityComponent, ScoreComponent] = {}

        unrounded_base_score = 0.0
        for name in PriorityComponent:
            normalized_value = input_components[name]
            weight = profile.component_weights[name]
            weighted_points = normalized_value * weight * 100.0
            unrounded_base_score += weighted_points
            components[name] = ScoreComponent(
                name=name,
                normalized_value=normalized_value,
                weight=weight,
                weighted_points=_round_points(weighted_points),
            )

        confidence_factors = score_input.confidence_values()
        confidence_score = sum(
            confidence_factors[factor] * profile.confidence_factor_weights[factor]
            for factor in ConfidenceFactor
        )
        overlap_penalty = score_input.overlap_probability * profile.max_overlap_penalty
        confidence_penalty = (1.0 - confidence_score) * profile.max_confidence_penalty
        unrounded_priority_score = _clamp_score(
            unrounded_base_score - overlap_penalty - confidence_penalty
        )
        priority_score = _round_points(unrounded_priority_score)

        if priority_score >= profile.high_priority_threshold:
            priority_band = PriorityBand.HIGH
        elif priority_score >= profile.medium_priority_threshold:
            priority_band = PriorityBand.MEDIUM
        else:
            priority_band = PriorityBand.LOW

        methodology = profile.methodology_snapshot()
        methodology["formula"] = {
            "base_score": "100 * sum(component_value * component_weight)",
            "priority_score": "clamp(base_score - overlap_penalty - confidence_penalty, 0, 100)",
            "overlap_penalty": "overlap_probability * max_overlap_penalty",
            "confidence_penalty": "(1 - weighted_confidence) * max_confidence_penalty",
        }

        rounded_confidence = round(confidence_score, 4)
        rounded_overlap_penalty = _round_points(overlap_penalty)
        rounded_confidence_penalty = _round_points(confidence_penalty)
        return PriorityScore(
            hotspot_id=score_input.hotspot_id,
            profile_id=profile.profile_id,
            methodology_version=profile.methodology_version,
            base_score=_round_points(unrounded_base_score),
            priority_score=priority_score,
            priority_band=priority_band,
            confidence=rounded_confidence,
            requires_review=confidence_score < profile.review_confidence_threshold,
            components=components,
            penalties=PenaltyBreakdown(
                overlap_probability=score_input.overlap_probability,
                overlap_penalty=rounded_overlap_penalty,
                confidence_score=rounded_confidence,
                confidence_penalty=rounded_confidence_penalty,
                confidence_factors=confidence_factors,
                total_penalty=_round_points(overlap_penalty + confidence_penalty),
            ),
            weights=dict(profile.component_weights),
            methodology=methodology,
            dataset_snapshot=dict(score_input.dataset_versions),
            data_mode=score_input.data_mode,
        )

    @classmethod
    def calculate_many(
        cls,
        score_inputs: Sequence[PriorityScoreInput],
        profile: ScoringProfile | None = None,
    ) -> list[PriorityScore]:
        """Score a batch under one immutable profile without shared state."""

        profile = profile or ScoringProfile()
        return [cls.calculate(score_input, profile) for score_input in score_inputs]


class RecommendationEngine:
    """Translate a score and its evidence into a non-binding action code."""

    DEFAULT_ACTION_CODES: Mapping[str, str] = {
        "water": "expand_or_upgrade_water_service",
        "water_supply": "expand_or_upgrade_water_service",
        "sanitation": "improve_sanitation_service",
        "road": "repair_or_upgrade_road_access",
        "roads": "repair_or_upgrade_road_access",
        "transport": "improve_transport_access",
        "electricity": "strengthen_electricity_service",
        "energy": "strengthen_energy_service",
        "health": "improve_healthcare_access",
        "healthcare": "improve_healthcare_access",
        "education": "improve_education_access",
        "digital_connectivity": "improve_digital_connectivity",
        "connectivity": "improve_digital_connectivity",
        "housing": "improve_housing_conditions",
    }

    _COMPONENT_SOURCE_KEYS: Mapping[PriorityComponent, str] = {
        PriorityComponent.DEMAND_INTENSITY: "citizen_requests",
        PriorityComponent.INFRASTRUCTURE_GAP: "infrastructure",
        PriorityComponent.POPULATION_IMPACT: "demographics",
        PriorityComponent.VULNERABILITY: "demographics",
        PriorityComponent.EQUITY: "access_indicators",
        PriorityComponent.FEASIBILITY: "assets_and_projects",
    }

    def __init__(self, action_codes: Mapping[str, str] | None = None) -> None:
        """Allow deployments to supply country/programme-specific action codes."""

        configured_codes = action_codes or self.DEFAULT_ACTION_CODES
        self._action_codes = {
            sector.strip().lower().replace(" ", "_"): action_code
            for sector, action_code in configured_codes.items()
        }

    def recommend(
        self,
        score: PriorityScore,
        score_input: PriorityScoreInput,
    ) -> Recommendation:
        """Produce a policy proposal and its structured, source-aware evidence."""

        if score.hotspot_id != score_input.hotspot_id:
            raise ValueError("score and score_input must refer to the same hotspot")

        overlap_threshold = self._overlap_action_threshold(score)
        if score_input.overlap_probability >= overlap_threshold:
            action_code = "investigate_or_accelerate_existing"
        else:
            action_code = self._action_codes.get(
                score_input.sector,
                "investigate_and_plan_intervention",
            )

        rationale_codes = self._rationale_codes(score, score_input)
        return Recommendation(
            hotspot_id=score.hotspot_id,
            sector=score_input.sector,
            action_code=action_code,
            rationale_codes=rationale_codes,
            priority_score=score.priority_score,
            priority_band=score.priority_band,
            confidence=score.confidence,
            requires_human_review=score.requires_review,
            estimated_cost=score_input.estimated_cost,
            currency=score_input.currency,
            estimated_beneficiaries=score_input.affected_population,
            existing_project_overlap=score_input.overlap_probability,
            evidence=tuple(self._build_evidence(score, score_input)),
            methodology_version=score.methodology_version,
            profile_id=score.profile_id,
            data_mode=score.data_mode,
        )

    @staticmethod
    def _overlap_action_threshold(score: PriorityScore) -> float:
        """Read the threshold from the stored methodology, not live settings."""

        threshold = score.methodology.get("overlap_action_threshold", 0.50)
        if not isinstance(threshold, (float, int)):
            raise ValueError("score methodology has an invalid overlap_action_threshold")
        return float(threshold)

    @staticmethod
    def _rationale_codes(
        score: PriorityScore,
        score_input: PriorityScoreInput,
    ) -> tuple[str, ...]:
        rationale_codes: list[str] = [f"priority_{score.priority_band.value}"]
        for component in PriorityComponent:
            if score.components[component].normalized_value >= 0.70:
                rationale_codes.append(f"elevated_{component.value}")
        if score_input.overlap_probability > 0.0:
            rationale_codes.append("existing_project_overlap_detected")
        if score_input.duplicate_signal_risk > 0.0:
            rationale_codes.append("duplicate_signal_risk_considered")
        if score.requires_review:
            rationale_codes.append("evidence_review_required")
        return tuple(rationale_codes)

    def _build_evidence(
        self,
        score: PriorityScore,
        score_input: PriorityScoreInput,
    ) -> list[RecommendationEvidence]:
        evidence: list[RecommendationEvidence] = []
        for component in PriorityComponent:
            source_key = self._COMPONENT_SOURCE_KEYS[component]
            evidence.append(
                RecommendationEvidence(
                    evidence_type="scoring_component",
                    metric_name=component.value,
                    value=score.components[component].normalized_value,
                    unit="normalized_0_to_1",
                    source_ref=score_input.dataset_versions.get(source_key),
                )
            )

        evidence.extend(
            [
                RecommendationEvidence(
                    evidence_type="priority_score",
                    metric_name="priority_score",
                    value=score.priority_score,
                    unit="score_0_to_100",
                    source_ref=score.methodology_version,
                ),
                RecommendationEvidence(
                    evidence_type="score_penalty",
                    metric_name="existing_project_overlap",
                    value=score.penalties.overlap_probability,
                    unit="probability_0_to_1",
                    source_ref=score_input.existing_project_id,
                ),
                RecommendationEvidence(
                    evidence_type="score_penalty",
                    metric_name="evidence_confidence",
                    value=score.confidence,
                    unit="confidence_0_to_1",
                    source_ref=None,
                ),
            ]
        )

        if score_input.request_count is not None:
            evidence.append(
                RecommendationEvidence(
                    evidence_type="citizen_demand",
                    metric_name="request_count",
                    value=score_input.request_count,
                    unit="requests",
                    source_ref=score_input.dataset_versions.get("citizen_requests"),
                )
            )
        if score_input.affected_population is not None:
            evidence.append(
                RecommendationEvidence(
                    evidence_type="population_impact",
                    metric_name="affected_population",
                    value=score_input.affected_population,
                    unit="people",
                    source_ref=score_input.dataset_versions.get("demographics"),
                )
            )
        if score_input.affected_localities is not None:
            evidence.append(
                RecommendationEvidence(
                    evidence_type="geographic_coverage",
                    metric_name="affected_localities",
                    value=score_input.affected_localities,
                    unit="localities",
                    source_ref=score_input.dataset_versions.get("locations"),
                )
            )
        if score_input.existing_project_status is not None:
            evidence.append(
                RecommendationEvidence(
                    evidence_type="existing_project",
                    metric_name="project_status",
                    value=score_input.existing_project_status,
                    unit="status_code",
                    source_ref=score_input.existing_project_id,
                )
            )
        return evidence

