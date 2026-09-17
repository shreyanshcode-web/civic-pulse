"""Exact, semantic, and geographic duplicate signal matching."""

from __future__ import annotations

from dataclasses import dataclass
import math
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models import CitizenRequest, RequestEmbedding


@dataclass(frozen=True)
class SemanticMatch:
    request_id: UUID
    similarity: float


def cosine_similarity(left: list[float], right: list[float]) -> float:
    if len(left) != len(right) or not left:
        return 0.0
    numerator = sum(a * b for a, b in zip(left, right, strict=True))
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if not left_norm or not right_norm:
        return 0.0
    return numerator / (left_norm * right_norm)


def semantic_matches(session: Session, vector: list[float], limit: int = 25) -> list[SemanticMatch]:
    """Use pgvector cosine distance in PostgreSQL; use Python cosine in SQLite."""

    if session.bind is not None and session.bind.dialect.name == "postgresql":
        vector_literal = "[" + ",".join(f"{value:.8f}" for value in vector) + "]"
        rows = session.execute(
            text(
                """
                SELECT request_id, 1 - (embedding <=> CAST(:vector AS vector)) AS similarity
                FROM request_embeddings
                ORDER BY embedding <=> CAST(:vector AS vector)
                LIMIT :limit
                """
            ),
            {"vector": vector_literal, "limit": limit},
        ).all()
        return [SemanticMatch(request_id=row.request_id, similarity=float(row.similarity)) for row in rows]

    rows = session.query(RequestEmbedding).limit(limit * 20).all()
    matches = [SemanticMatch(request_id=row.request_id, similarity=cosine_similarity(vector, row.embedding)) for row in rows]
    return sorted(matches, key=lambda item: item.similarity, reverse=True)[:limit]
