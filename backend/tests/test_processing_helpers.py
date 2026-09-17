from __future__ import annotations

import re

import pytest

from app.schemas.requests import InfrastructureType
from app.services.ai import RuleBasedExtractionProvider, RuleBasedLanguageProvider
from app.services.processing import normalized_content_hash


def test_normalized_content_hash_ignores_case_and_whitespace() -> None:
    digest = normalized_content_hash("  Broken\nwater\t pipeline  ")

    assert digest == normalized_content_hash("broken water pipeline")
    assert digest is not None
    assert re.fullmatch(r"[0-9a-f]{64}", digest)


def test_normalized_content_hash_distinguishes_meaningful_content() -> None:
    assert normalized_content_hash("water pipeline broken") != normalized_content_hash(
        "water pipeline repaired"
    )
    assert normalized_content_hash(None) is None
    assert normalized_content_hash("") is None


@pytest.mark.parametrize(
    ("text", "expected_language"),
    [
        ("The local road needs repair", "en"),
        ("\u0938\u0921\u093c\u0915 \u0915\u0940 \u092e\u0930\u092e\u094d\u092e\u0924 \u091a\u093e\u0939\u093f\u090f", "hi"),
        ("\u09b0\u09be\u09b8\u09cd\u09a4\u09be \u09ae\u09c7\u09b0\u09be\u09ae\u09a4 \u09a6\u09b0\u0995\u09be\u09b0", "bn"),
        ("\u0b9a\u0bbe\u0bb2\u0bc8 \u0b9a\u0bc0\u0bb0\u0bae\u0bc8\u0baa\u0bcd\u0baa\u0bc1 \u0ba4\u0bc7\u0bb5\u0bc8", "ta"),
    ],
)
def test_rule_based_language_detection_handles_supported_scripts(
    text: str, expected_language: str
) -> None:
    result = RuleBasedLanguageProvider().detect(text)

    assert result.language == expected_language
    assert result.confidence == 0.93
    assert result.provider == "rule_based"
    assert result.model_version == "language-v1"


def test_rule_based_extraction_recognizes_water_service_gap() -> None:
    result = RuleBasedExtractionProvider().extract(
        "No drinking water: the pipeline is broken.", "en"
    )

    assert result.intent == "development_request"
    assert result.infrastructure_type is InfrastructureType.WATER
    assert result.problem_type == "service_gap"
    assert result.confidence == 0.88
    assert result.severity > 0.45
    assert result.provider == "rule_based"
    assert result.model_version == "extraction-v1"


def test_rule_based_extraction_flags_healthcare_access_and_urgency() -> None:
    result = RuleBasedExtractionProvider().extract(
        "The hospital clinic has an urgent emergency access issue.", "en"
    )

    assert result.infrastructure_type is InfrastructureType.HEALTHCARE
    assert result.affected_services == ["healthcare_access"]
    assert result.urgency > 0.35
    assert result.confidence == 0.88


def test_rule_based_extraction_routes_unknown_text_to_reviewable_other() -> None:
    result = RuleBasedExtractionProvider().extract("Please review this situation.", "en")

    assert result.infrastructure_type is InfrastructureType.OTHER
    assert result.confidence == 0.47
    assert result.affected_services == []
    assert result.problem_type == "poor_condition"
