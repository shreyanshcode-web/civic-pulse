from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Protocol

from app.schemas.requests import InfrastructureType


@dataclass(frozen=True)
class LanguageResult:
    language: str
    confidence: float
    provider: str
    model_version: str


@dataclass(frozen=True)
class ExtractionResult:
    intent: str
    infrastructure_type: InfrastructureType
    problem_type: str
    severity: float
    urgency: float
    affected_services: list[str]
    confidence: float
    provider: str
    model_version: str


class LanguageProvider(Protocol):
    def detect(self, text: str) -> LanguageResult: ...


class ExtractionProvider(Protocol):
    def extract(self, text: str, language: str) -> ExtractionResult: ...


class RuleBasedLanguageProvider:
    """Predictable development-time fallback; replace through the provider interface."""

    def detect(self, text: str) -> LanguageResult:
        if re.search(r"[\u0900-\u097F]", text):
            language = "hi"
        elif re.search(r"[\u0980-\u09FF]", text):
            language = "bn"
        elif re.search(r"[\u0B80-\u0BFF]", text):
            language = "ta"
        else:
            language = "en"
        return LanguageResult(language, 0.93, "rule_based", "language-v1")


class RuleBasedExtractionProvider:
    _terms: dict[InfrastructureType, tuple[str, ...]] = {
        InfrastructureType.ROAD: ("road", "roads", "sadak", "सड़क", "रास्ता", "मार्ग", "bridge", "पुल"),
        InfrastructureType.WATER: ("water", "drinking", "paani", "पानी", "जल", "tap", "pipeline", "water supply"),
        InfrastructureType.HEALTHCARE: ("hospital", "clinic", "health centre", "doctor", "अस्पताल", "स्वास्थ्य"),
        InfrastructureType.EDUCATION: ("school", "teacher", "classroom", "विद्यालय", "स्कूल", "शिक्षा"),
        InfrastructureType.SANITATION: ("toilet", "drain", "sewage", "sanitation", "नाली", "शौचालय"),
        InfrastructureType.ENERGY: ("electricity", "power", "electric", "बिजली", "light"),
    }
    _critical_terms = ("unusable", "broken", "no ", "without", "danger", "emergency", "flood", "not working", "खराब", "नहीं", "बंद")
    _urgent_terms = ("hospital", "emergency", "monsoon", "flood", "urgent", "danger", "अस्पताल", "बारिश")

    def extract(self, text: str, language: str) -> ExtractionResult:
        normalized = text.casefold()
        matches = {
            sector: sum(term.casefold() in normalized for term in terms)
            for sector, terms in self._terms.items()
        }
        infrastructure_type = max(matches, key=matches.get)
        hit_count = matches[infrastructure_type]
        if not hit_count:
            infrastructure_type = InfrastructureType.OTHER
        severity = min(0.95, 0.45 + 0.12 * sum(term in normalized for term in self._critical_terms) + 0.08 * hit_count)
        urgency = min(0.95, 0.35 + 0.17 * sum(term in normalized for term in self._urgent_terms))
        confidence = 0.88 if hit_count else 0.47
        affected_services = ["healthcare_access"] if any(term in normalized for term in ("hospital", "clinic", "अस्पताल")) else []
        problem_type = "service_gap" if any(term in normalized for term in ("no ", "without", "नहीं")) else "poor_condition"
        return ExtractionResult(
            intent="development_request",
            infrastructure_type=infrastructure_type,
            problem_type=problem_type,
            severity=round(severity, 2),
            urgency=round(urgency, 2),
            affected_services=affected_services,
            confidence=confidence,
            provider="rule_based",
            model_version="extraction-v1",
        )
