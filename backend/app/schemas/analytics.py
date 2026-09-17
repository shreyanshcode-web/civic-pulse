from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import Field

from app.schemas.common import APIModel
from app.schemas.requests import InfrastructureType


class PriorityLevel(StrEnum):
    CRITICAL = "critical"
    HIGH = "high"
    EMERGING = "emerging"
    SERVED = "adequately_served"


class HotspotRead(APIModel):
    id: UUID
    region_id: UUID | None = None
    region_name: str
    country_code: str = "IN"
    infrastructure_type: InfrastructureType
    priority_level: PriorityLevel
    request_count: int
    affected_population: int
    demand_intensity: float
    priority_score: float
    latitude: float | None = None
    longitude: float | None = None
    updated_at: datetime


class PriorityProjectCard(APIModel):
    id: UUID
    title: str
    region_name: str
    infrastructure_type: InfrastructureType
    priority_score: float
    estimated_beneficiaries: int
    estimated_cost: float | None = None
    currency: str = "INR"
    confidence: float
    action_code: str


class InfrastructureMix(APIModel):
    infrastructure_type: InfrastructureType
    signal_count: int
    share: float = Field(ge=0, le=1)


class OverviewRead(APIModel):
    total_requests: int
    active_hotspots: int
    critical_hotspots: int
    population_affected: int
    average_priority_score: float
    infrastructure_mix: list[InfrastructureMix]
    priority_projects: list[PriorityProjectCard]
    data_mode: str


class RegionDevelopmentSummary(APIModel):
    region_id: UUID
    region_name: str
    country_code: str
    request_count: int
    affected_population: int
    infrastructure_gap: float | None = None
    existing_project_overlap: float | None = None
    top_issues: list[InfrastructureMix]
    priority_score: float | None = None


class RecommendationEvidenceRead(APIModel):
    evidence_type: str
    metric_name: str
    value: float | str
    unit: str | None = None
    source_ref: str | None = None


class RecommendationRead(PriorityProjectCard):
    status: str
    explanation: str
    methodology_version: str
    score_components: dict[str, float]
    evidence: list[RecommendationEvidenceRead]


class SimulationObjective(StrEnum):
    MAXIMIZE_BENEFICIARIES = "maximize_beneficiaries"
    MAXIMIZE_INFRASTRUCTURE_IMPROVEMENT = "maximize_infrastructure_improvement"
    PRIORITIZE_VULNERABLE_POPULATIONS = "prioritize_vulnerable_populations"
    MAXIMIZE_EQUITY = "maximize_equity"
    MINIMIZE_PROJECT_COST = "minimize_project_cost"
    BALANCED_DEVELOPMENT = "balanced_development"


class SimulationCreate(APIModel):
    budget: float = Field(gt=0, le=100_000_000_000)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    region_id: UUID | None = None
    objective: SimulationObjective = SimulationObjective.BALANCED_DEVELOPMENT
    sector_constraints: dict[InfrastructureType, float] = Field(default_factory=dict)


class SimulatedProject(PriorityProjectCard):
    simulated_cost: float
    simulated_impact_score: float
    data_classification: str = "simulated"


class SimulationRead(APIModel):
    id: UUID
    objective: SimulationObjective
    budget: float
    currency: str
    recommended_projects: list[SimulatedProject]
    total_cost: float
    estimated_beneficiaries: int
    impact_score: float
    data_classification: str = "simulated"
