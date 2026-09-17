"""Typed, API-safe contracts for CivicPulse priority scoring.

The scoring inputs deliberately use normalized values.  Normalization belongs to
the intelligence/data-fusion layer, where source datasets, units, and periods
are known.  Keeping this contract normalized makes the scoring calculation
country-independent, deterministic, and straightforward to audit.
"""

from __future__ import annotations

from enum import Enum
from math import isclose
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


UnitInterval = Annotated[float, Field(ge=0.0, le=1.0)]
NonNegativeFloat = Annotated[float, Field(ge=0.0)]
NonNegativeInt = Annotated[int, Field(ge=0)]


class PriorityComponent(str, Enum):
    """The immutable set of inputs in methodology version 1.x."""

    DEMAND_INTENSITY = "demand_intensity"
    INFRASTRUCTURE_GAP = "infrastructure_gap"
    POPULATION_IMPACT = "population_impact"
    VULNERABILITY = "vulnerability"
    EQUITY = "equity"
    FEASIBILITY = "feasibility"


class ConfidenceFactor(str, Enum):
    """Evidence quality dimensions that make up the confidence penalty."""

    DATA = "data_confidence"
    LOCATION = "location_confidence"
    EVIDENCE = "evidence_confidence"
    FRESHNESS = "data_freshness"
    DUPLICATE_SIGNAL_QUALITY = "duplicate_signal_quality"


class DataMode(str, Enum):
    """Whether the evidence is observed, estimated, synthetic, or mixed."""

    OBSERVED = "observed"
    ESTIMATED = "estimated"
    SYNTHETIC = "synthetic"
    MIXED = "mixed"


class PriorityBand(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


DEFAULT_COMPONENT_WEIGHTS: dict[PriorityComponent, float] = {
    PriorityComponent.DEMAND_INTENSITY: 0.25,
    PriorityComponent.INFRASTRUCTURE_GAP: 0.20,
    PriorityComponent.POPULATION_IMPACT: 0.20,
    PriorityComponent.VULNERABILITY: 0.15,
    PriorityComponent.EQUITY: 0.10,
    PriorityComponent.FEASIBILITY: 0.10,
}

DEFAULT_CONFIDENCE_FACTOR_WEIGHTS: dict[ConfidenceFactor, float] = {
    ConfidenceFactor.DATA: 0.30,
    ConfidenceFactor.LOCATION: 0.25,
    ConfidenceFactor.EVIDENCE: 0.25,
    ConfidenceFactor.FRESHNESS: 0.10,
    ConfidenceFactor.DUPLICATE_SIGNAL_QUALITY: 0.10,
}


class ScoringProfile(BaseModel):
    """A versioned, deployable methodology profile.

    A profile can be selected by country, region, or policy programme.  It is
    persisted alongside a score as a snapshot, rather than read from mutable
    runtime configuration when the result needs to be explained later.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, use_enum_values=False)

    profile_id: str = Field(default="default", min_length=1, max_length=100)
    methodology_version: str = Field(default="1.0", min_length=1, max_length=50)
    country_code: str | None = Field(default=None, min_length=2, max_length=3)
    region_id: str | None = Field(default=None, min_length=1, max_length=128)
    component_weights: dict[PriorityComponent, UnitInterval] = Field(
        default_factory=lambda: dict(DEFAULT_COMPONENT_WEIGHTS)
    )
    confidence_factor_weights: dict[ConfidenceFactor, UnitInterval] = Field(
        default_factory=lambda: dict(DEFAULT_CONFIDENCE_FACTOR_WEIGHTS)
    )
    max_overlap_penalty: Annotated[float, Field(ge=0.0, le=100.0)] = 20.0
    max_confidence_penalty: Annotated[float, Field(ge=0.0, le=100.0)] = 15.0
    overlap_action_threshold: UnitInterval = 0.50
    review_confidence_threshold: UnitInterval = 0.55
    high_priority_threshold: Annotated[float, Field(ge=0.0, le=100.0)] = 70.0
    medium_priority_threshold: Annotated[float, Field(ge=0.0, le=100.0)] = 45.0

    @field_validator("country_code")
    @classmethod
    def normalize_country_code(cls, value: str | None) -> str | None:
        return value.upper() if value else value

    @model_validator(mode="after")
    def validate_profile(self) -> "ScoringProfile":
        expected_components = set(PriorityComponent)
        if set(self.component_weights) != expected_components:
            missing = sorted(item.value for item in expected_components - set(self.component_weights))
            extra = sorted(str(item) for item in set(self.component_weights) - expected_components)
            raise ValueError(
                "component_weights must contain every priority component exactly once "
                f"(missing={missing}, extra={extra})"
            )

        expected_factors = set(ConfidenceFactor)
        if set(self.confidence_factor_weights) != expected_factors:
            missing = sorted(item.value for item in expected_factors - set(self.confidence_factor_weights))
            extra = sorted(str(item) for item in set(self.confidence_factor_weights) - expected_factors)
            raise ValueError(
                "confidence_factor_weights must contain every confidence factor exactly once "
                f"(missing={missing}, extra={extra})"
            )

        if not isclose(sum(self.component_weights.values()), 1.0, abs_tol=1e-9):
            raise ValueError("component_weights must sum to 1.0")
        if not isclose(sum(self.confidence_factor_weights.values()), 1.0, abs_tol=1e-9):
            raise ValueError("confidence_factor_weights must sum to 1.0")
        if self.medium_priority_threshold > self.high_priority_threshold:
            raise ValueError("medium_priority_threshold cannot exceed high_priority_threshold")
        return self

    def methodology_snapshot(self) -> dict[str, object]:
        """Return a JSON-ready immutable snapshot for score persistence."""

        return self.model_dump(mode="json")


class PriorityScoreInput(BaseModel):
    """Normalized intelligence metrics for one candidate hotspot."""

    model_config = ConfigDict(extra="forbid", frozen=True, use_enum_values=False)

    hotspot_id: str = Field(min_length=1, max_length=128)
    sector: str = Field(min_length=1, max_length=100)
    demand_intensity: UnitInterval
    infrastructure_gap: UnitInterval
    population_impact: UnitInterval
    vulnerability: UnitInterval
    equity: UnitInterval
    feasibility: UnitInterval
    overlap_probability: UnitInterval = 0.0
    data_confidence: UnitInterval = 1.0
    location_confidence: UnitInterval = 1.0
    evidence_confidence: UnitInterval = 1.0
    data_freshness: UnitInterval = 1.0
    duplicate_signal_risk: UnitInterval = 0.0
    request_count: NonNegativeInt | None = None
    affected_population: NonNegativeInt | None = None
    affected_localities: NonNegativeInt | None = None
    existing_project_id: str | None = Field(default=None, min_length=1, max_length=128)
    existing_project_status: str | None = Field(default=None, min_length=1, max_length=100)
    estimated_cost: NonNegativeFloat | None = None
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    dataset_versions: dict[str, str] = Field(default_factory=dict)
    data_mode: DataMode = DataMode.SYNTHETIC

    @field_validator("sector")
    @classmethod
    def normalize_sector(cls, value: str) -> str:
        normalized = value.strip().lower().replace(" ", "_")
        if not normalized:
            raise ValueError("sector cannot be blank")
        return normalized

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str | None) -> str | None:
        return value.upper() if value else value

    @model_validator(mode="after")
    def validate_cost_currency_pair(self) -> "PriorityScoreInput":
        if self.estimated_cost is not None and self.currency is None:
            raise ValueError("currency is required when estimated_cost is supplied")
        return self

    def component_values(self) -> dict[PriorityComponent, float]:
        return {
            PriorityComponent.DEMAND_INTENSITY: self.demand_intensity,
            PriorityComponent.INFRASTRUCTURE_GAP: self.infrastructure_gap,
            PriorityComponent.POPULATION_IMPACT: self.population_impact,
            PriorityComponent.VULNERABILITY: self.vulnerability,
            PriorityComponent.EQUITY: self.equity,
            PriorityComponent.FEASIBILITY: self.feasibility,
        }

    def confidence_values(self) -> dict[ConfidenceFactor, float]:
        """Represent duplicate uncertainty as evidence quality, not demand volume."""

        return {
            ConfidenceFactor.DATA: self.data_confidence,
            ConfidenceFactor.LOCATION: self.location_confidence,
            ConfidenceFactor.EVIDENCE: self.evidence_confidence,
            ConfidenceFactor.FRESHNESS: self.data_freshness,
            ConfidenceFactor.DUPLICATE_SIGNAL_QUALITY: 1.0 - self.duplicate_signal_risk,
        }


# Short alias for callers that do not need the more explicit public name.
ScoreInputs = PriorityScoreInput


class ScoreComponent(BaseModel):
    """One transparent term in the weighted base score."""

    model_config = ConfigDict(extra="forbid", frozen=True, use_enum_values=False)

    name: PriorityComponent
    normalized_value: UnitInterval
    weight: UnitInterval
    weighted_points: Annotated[float, Field(ge=0.0, le=100.0)]


class PenaltyBreakdown(BaseModel):
    """Every score reduction with its input values and resulting points."""

    model_config = ConfigDict(extra="forbid", frozen=True, use_enum_values=False)

    overlap_probability: UnitInterval
    overlap_penalty: Annotated[float, Field(ge=0.0, le=100.0)]
    confidence_score: UnitInterval
    confidence_penalty: Annotated[float, Field(ge=0.0, le=100.0)]
    confidence_factors: dict[ConfidenceFactor, UnitInterval]
    total_penalty: Annotated[float, Field(ge=0.0, le=200.0)]


class PriorityScore(BaseModel):
    """The reproducible output of the deterministic scoring engine."""

    model_config = ConfigDict(extra="forbid", frozen=True, use_enum_values=False)

    hotspot_id: str
    profile_id: str
    methodology_version: str
    base_score: Annotated[float, Field(ge=0.0, le=100.0)]
    priority_score: Annotated[float, Field(ge=0.0, le=100.0)]
    priority_band: PriorityBand
    confidence: UnitInterval
    requires_review: bool
    components: dict[PriorityComponent, ScoreComponent]
    penalties: PenaltyBreakdown
    weights: dict[PriorityComponent, UnitInterval]
    methodology: dict[str, object]
    dataset_snapshot: dict[str, str]
    data_mode: DataMode


class RecommendationEvidence(BaseModel):
    """A structured fact exposed with a proposed policy action."""

    model_config = ConfigDict(extra="forbid", frozen=True, use_enum_values=False)

    evidence_type: str = Field(min_length=1, max_length=100)
    metric_name: str = Field(min_length=1, max_length=100)
    value: float | int | str | bool
    unit: str = Field(min_length=1, max_length=100)
    source_ref: str | None = Field(default=None, max_length=500)


class Recommendation(BaseModel):
    """A non-binding, explainable intervention proposal."""

    model_config = ConfigDict(extra="forbid", frozen=True, use_enum_values=False)

    hotspot_id: str
    sector: str
    action_code: str = Field(min_length=1, max_length=120)
    rationale_codes: tuple[str, ...]
    priority_score: Annotated[float, Field(ge=0.0, le=100.0)]
    priority_band: PriorityBand
    confidence: UnitInterval
    requires_human_review: bool
    estimated_cost: NonNegativeFloat | None
    currency: str | None
    estimated_beneficiaries: NonNegativeInt | None
    existing_project_overlap: UnitInterval
    evidence: tuple[RecommendationEvidence, ...]
    methodology_version: str
    profile_id: str
    data_mode: DataMode

