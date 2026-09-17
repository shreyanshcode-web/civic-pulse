"""Read models and a transparent, estimate-labelled policy simulator."""

from __future__ import annotations

import json
from collections import defaultdict
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    AdministrativeRegion,
    DemandHotspot,
    GovernmentProject,
    InfrastructureIndicator,
    PriorityScore,
    Recommendation,
)
from app.schemas.analytics import (
    HotspotRead,
    InfrastructureMix,
    OverviewRead,
    PriorityLevel,
    PriorityProjectCard,
    RecommendationEvidenceRead,
    RecommendationRead,
    RegionDevelopmentSummary,
    SimulatedProject,
    SimulationCreate,
    SimulationObjective,
    SimulationRead,
)
from app.schemas.requests import InfrastructureType


class AnalyticsService:
    def __init__(self, session: Session, data_mode: str) -> None:
        self.session = session
        self.data_mode = data_mode

    def overview(self) -> OverviewRead:
        total_requests = int(self.session.scalar(select(func.coalesce(func.sum(DemandHotspot.request_count), 0))) or 0)
        active_hotspots = int(self.session.scalar(select(func.count(DemandHotspot.id))) or 0)
        critical_hotspots = int(
            self.session.scalar(
                select(func.count(DemandHotspot.id)).where(DemandHotspot.priority_level == PriorityLevel.CRITICAL.value)
            )
            or 0
        )
        population_affected = int(self.session.scalar(select(func.coalesce(func.sum(DemandHotspot.affected_population), 0))) or 0)
        average_priority_score = float(self.session.scalar(select(func.coalesce(func.avg(DemandHotspot.priority_score), 0))) or 0)
        return OverviewRead(
            total_requests=total_requests,
            active_hotspots=active_hotspots,
            critical_hotspots=critical_hotspots,
            population_affected=population_affected,
            average_priority_score=round(average_priority_score, 1),
            infrastructure_mix=self._infrastructure_mix(),
            priority_projects=self.recommendation_cards(limit=5),
            data_mode=self.data_mode,
        )

    def hotspots(
        self,
        region_id: UUID | None = None,
        sector: InfrastructureType | None = None,
        minimum_score: float | None = None,
        limit: int = 100,
    ) -> list[HotspotRead]:
        statement = (
            select(DemandHotspot, AdministrativeRegion.name)
            .outerjoin(AdministrativeRegion, DemandHotspot.region_id == AdministrativeRegion.id)
            .order_by(DemandHotspot.priority_score.desc())
            .limit(limit)
        )
        if region_id:
            statement = statement.where(DemandHotspot.region_id == region_id)
        if sector:
            statement = statement.where(DemandHotspot.infrastructure_type == sector.value)
        if minimum_score is not None:
            statement = statement.where(DemandHotspot.priority_score >= minimum_score)
        return [self._hotspot_card(hotspot, region_name) for hotspot, region_name in self.session.execute(statement).all()]

    def hotspot(self, hotspot_id: UUID) -> HotspotRead | None:
        row = self.session.execute(
            select(DemandHotspot, AdministrativeRegion.name)
            .outerjoin(AdministrativeRegion, DemandHotspot.region_id == AdministrativeRegion.id)
            .where(DemandHotspot.id == hotspot_id)
        ).one_or_none()
        return self._hotspot_card(*row) if row else None

    def recommendation_cards(self, limit: int = 100) -> list[PriorityProjectCard]:
        rows = self._recommendation_rows(limit=limit)
        return [self._project_card(*row) for row in rows]

    def recommendation(self, recommendation_id: UUID) -> RecommendationRead | None:
        row = self.session.execute(
            self._recommendation_statement().where(Recommendation.id == recommendation_id)
        ).one_or_none()
        if not row:
            return None
        recommendation, priority_score, hotspot, region_name = row
        card = self._project_card(recommendation, priority_score, hotspot, region_name)
        evidence: list[RecommendationEvidenceRead] = []
        for item in recommendation.evidence:
            try:
                value = json.loads(item.value_json)
            except json.JSONDecodeError:
                value = item.value_json
            evidence.append(
                RecommendationEvidenceRead(
                    evidence_type=item.evidence_type,
                    metric_name=item.metric_name,
                    value=value,
                    unit=item.unit,
                    source_ref=item.source_ref,
                )
            )
        return RecommendationRead(
            **card.model_dump(),
            status=recommendation.status,
            explanation=recommendation.explanation,
            methodology_version=priority_score.methodology_version,
            score_components={key: float(value) for key, value in priority_score.components_json.items()},
            evidence=evidence,
        )

    def region_summary(self, region_id: UUID) -> RegionDevelopmentSummary | None:
        region = self.session.get(AdministrativeRegion, region_id)
        if region is None:
            return None
        hotspots = self.hotspots(region_id=region_id)
        if not hotspots:
            return RegionDevelopmentSummary(
                region_id=region.id,
                region_name=region.name,
                country_code=region.country_code,
                request_count=0,
                affected_population=0,
                top_issues=[],
            )
        indicators = self.session.execute(
            select(InfrastructureIndicator).where(InfrastructureIndicator.region_id == region_id)
        ).scalars().all()
        projects = self.session.execute(
            select(GovernmentProject).where(GovernmentProject.region_id == region_id)
        ).scalars().all()
        return RegionDevelopmentSummary(
            region_id=region.id,
            region_name=region.name,
            country_code=region.country_code,
            request_count=sum(item.request_count for item in hotspots),
            affected_population=sum(item.affected_population for item in hotspots),
            infrastructure_gap=round(sum(item.gap_score for item in indicators) / len(indicators), 2) if indicators else None,
            existing_project_overlap=round(sum(item.overlap_probability for item in projects) / len(projects), 2) if projects else 0.0,
            top_issues=self._infrastructure_mix(hotspots),
            priority_score=max(item.priority_score for item in hotspots),
        )

    def infrastructure_gaps(self, region_id: UUID | None = None) -> list[dict[str, object]]:
        statement = (
            select(InfrastructureIndicator, AdministrativeRegion.name)
            .join(AdministrativeRegion, InfrastructureIndicator.region_id == AdministrativeRegion.id)
            .order_by(InfrastructureIndicator.gap_score.desc())
        )
        if region_id:
            statement = statement.where(InfrastructureIndicator.region_id == region_id)
        return [
            {
                "region_id": str(indicator.region_id),
                "region_name": region_name,
                "infrastructure_type": indicator.infrastructure_type,
                "gap_score": indicator.gap_score,
                "coverage_value": indicator.coverage_value,
                "confidence": indicator.confidence,
                "period": indicator.period,
                "dataset_version": indicator.dataset_version,
                "data_classification": self.data_mode,
            }
            for indicator, region_name in self.session.execute(statement).all()
        ]

    def projects(self, region_id: UUID | None = None) -> list[dict[str, object]]:
        statement = (
            select(GovernmentProject, AdministrativeRegion.name)
            .join(AdministrativeRegion, GovernmentProject.region_id == AdministrativeRegion.id)
            .order_by(GovernmentProject.overlap_probability.desc())
        )
        if region_id:
            statement = statement.where(GovernmentProject.region_id == region_id)
        return [
            {
                "id": str(project.id),
                "name": project.name,
                "region_id": str(project.region_id),
                "region_name": region_name,
                "project_type": project.project_type,
                "status": project.status,
                "budget": project.budget,
                "overlap_probability": project.overlap_probability,
                "dataset_version": project.dataset_version,
                "data_classification": self.data_mode,
            }
            for project, region_name in self.session.execute(statement).all()
        ]

    def demand_breakdown(self) -> dict[str, object]:
        return {
            "infrastructure_mix": [item.model_dump(mode="json") for item in self._infrastructure_mix()],
            "hotspots": [item.model_dump(mode="json") for item in self.hotspots(limit=12)],
            "data_classification": self.data_mode,
        }

    def simulate(self, input_data: SimulationCreate) -> SimulationRead:
        candidates = self.recommendation_cards(limit=100)
        if input_data.region_id:
            candidates = [card for card in candidates if self._region_for_recommendation(card.id) == input_data.region_id]
        ranked = sorted(candidates, key=lambda card: self._simulation_key(card, input_data.objective), reverse=True)
        remaining = input_data.budget
        selected: list[SimulatedProject] = []
        for card in ranked:
            cost = card.estimated_cost or 0.0
            if cost <= 0 or cost > remaining:
                continue
            if input_data.sector_constraints and card.infrastructure_type not in input_data.sector_constraints:
                continue
            simulated_impact = round(card.priority_score * (0.92 + card.confidence * 0.08), 1)
            selected.append(
                SimulatedProject(
                    **card.model_dump(),
                    simulated_cost=cost,
                    simulated_impact_score=simulated_impact,
                )
            )
            remaining -= cost
        total_cost = sum(item.simulated_cost for item in selected)
        beneficiaries = sum(item.estimated_beneficiaries for item in selected)
        impact_score = round(
            sum(item.simulated_impact_score for item in selected) / len(selected), 1
        ) if selected else 0.0
        return SimulationRead(
            id=uuid4(),
            objective=input_data.objective,
            budget=input_data.budget,
            currency=input_data.currency,
            recommended_projects=selected,
            total_cost=total_cost,
            estimated_beneficiaries=beneficiaries,
            impact_score=impact_score,
        )

    def _infrastructure_mix(self, hotspot_rows: list[HotspotRead] | None = None) -> list[InfrastructureMix]:
        if hotspot_rows is None:
            rows = self.session.execute(
                select(DemandHotspot.infrastructure_type, func.sum(DemandHotspot.request_count))
                .group_by(DemandHotspot.infrastructure_type)
                .order_by(func.sum(DemandHotspot.request_count).desc())
            ).all()
            values = [(str(sector), int(count)) for sector, count in rows]
        else:
            counters: defaultdict[str, int] = defaultdict(int)
            for hotspot in hotspot_rows:
                counters[hotspot.infrastructure_type.value] += hotspot.request_count
            values = sorted(counters.items(), key=lambda item: item[1], reverse=True)
        total = sum(value for _, value in values) or 1
        return [
            InfrastructureMix(
                infrastructure_type=InfrastructureType(sector),
                signal_count=count,
                share=round(count / total, 4),
            )
            for sector, count in values
        ]

    @staticmethod
    def _hotspot_card(hotspot: DemandHotspot, region_name: str | None) -> HotspotRead:
        return HotspotRead(
            id=hotspot.id,
            region_id=hotspot.region_id,
            region_name=region_name or "Unresolved region",
            infrastructure_type=InfrastructureType(hotspot.infrastructure_type),
            priority_level=PriorityLevel(hotspot.priority_level),
            request_count=hotspot.request_count,
            affected_population=hotspot.affected_population,
            demand_intensity=hotspot.demand_intensity,
            priority_score=hotspot.priority_score,
            latitude=hotspot.latitude,
            longitude=hotspot.longitude,
            updated_at=hotspot.updated_at,
        )

    def _recommendation_statement(self):
        return (
            select(Recommendation, PriorityScore, DemandHotspot, AdministrativeRegion.name)
            .join(PriorityScore, Recommendation.priority_score_id == PriorityScore.id)
            .join(DemandHotspot, PriorityScore.hotspot_id == DemandHotspot.id)
            .outerjoin(AdministrativeRegion, DemandHotspot.region_id == AdministrativeRegion.id)
            .order_by(PriorityScore.score.desc())
        )

    def _recommendation_rows(self, limit: int):
        return self.session.execute(self._recommendation_statement().limit(limit)).all()

    @staticmethod
    def _project_card(
        recommendation: Recommendation,
        priority_score: PriorityScore,
        hotspot: DemandHotspot,
        region_name: str | None,
    ) -> PriorityProjectCard:
        return PriorityProjectCard(
            id=recommendation.id,
            title=recommendation.title,
            region_name=region_name or "Unresolved region",
            infrastructure_type=InfrastructureType(hotspot.infrastructure_type),
            priority_score=priority_score.score,
            estimated_beneficiaries=recommendation.estimated_beneficiaries,
            estimated_cost=recommendation.estimated_cost,
            currency=recommendation.currency,
            confidence=recommendation.confidence,
            action_code=recommendation.action_code,
        )

    def _region_for_recommendation(self, recommendation_id: UUID) -> UUID | None:
        return self.session.scalar(
            select(DemandHotspot.region_id)
            .join(PriorityScore, PriorityScore.hotspot_id == DemandHotspot.id)
            .join(Recommendation, Recommendation.priority_score_id == PriorityScore.id)
            .where(Recommendation.id == recommendation_id)
        )

    @staticmethod
    def _simulation_key(card: PriorityProjectCard, objective: SimulationObjective) -> float:
        if objective == SimulationObjective.MAXIMIZE_BENEFICIARIES:
            return float(card.estimated_beneficiaries)
        if objective == SimulationObjective.MINIMIZE_PROJECT_COST:
            return -float(card.estimated_cost or 0)
        if objective == SimulationObjective.MAXIMIZE_EQUITY:
            return card.priority_score * card.confidence
        if objective == SimulationObjective.MAXIMIZE_INFRASTRUCTURE_IMPROVEMENT:
            return card.priority_score
        if objective == SimulationObjective.PRIORITIZE_VULNERABLE_POPULATIONS:
            return card.priority_score * 0.9 + card.estimated_beneficiaries / 100_000
        return card.priority_score * 0.7 + card.confidence * 30
