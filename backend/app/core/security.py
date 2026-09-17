"""JWT verification and role checks for CivicPulse API routes."""

from __future__ import annotations

from collections.abc import Callable
from enum import StrEnum
import hashlib
import hmac
import os
from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from app.core.config import Settings, get_settings


class Role(StrEnum):
    CITIZEN = "citizen"
    ANALYST = "analyst"
    POLICYMAKER = "policymaker"
    ADMIN = "admin"
    DATA_MANAGER = "data_manager"


class Actor(BaseModel):
    subject: str
    roles: set[Role] = Field(default_factory=set)

    def has_any_role(self, required_roles: set[Role]) -> bool:
        return bool(self.roles.intersection(required_roles))


bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    """Use a salted stdlib KDF so no plaintext credential reaches storage."""
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1)
    return f"scrypt$16384${salt.hex()}${digest.hex()}"


def verify_password(password: str, encoded: str | None) -> bool:
    if not encoded:
        return False
    try:
        algorithm, work_factor, salt_hex, digest_hex = encoded.split("$", 3)
        if algorithm != "scrypt":
            return False
        candidate = hashlib.scrypt(password.encode("utf-8"), salt=bytes.fromhex(salt_hex), n=int(work_factor), r=8, p=1)
        return hmac.compare_digest(candidate.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


def issue_access_token(subject: str, roles: set[Role], settings: Settings) -> str:
    now = datetime.now(UTC)
    return jwt.encode(
        {"sub": subject, "roles": sorted(role.value for role in roles), "iat": now, "exp": now + timedelta(hours=12)},
        settings.jwt_secret.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )


def _unauthorized(message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={"code": "UNAUTHORIZED", "message": message},
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_actor(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> Actor:
    """Resolve an externally issued JWT; permissive only in explicit dev mode."""

    if credentials is None:
        if not settings.auth_required:
            return Actor(subject="development-dashboard", roles=set(Role))
        raise _unauthorized("A bearer token is required")

    try:
        claims = jwt.decode(
            credentials.credentials,
            settings.jwt_secret.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
            options={"require": ["exp", "sub"]},
        )
    except jwt.PyJWTError as error:
        raise _unauthorized("The bearer token is invalid or expired") from error

    raw_roles = claims.get("roles", claims.get("role", []))
    if isinstance(raw_roles, str):
        raw_roles = [raw_roles]
    if not isinstance(raw_roles, list):
        raise _unauthorized("The bearer token has invalid role claims")
    try:
        roles = {Role(value) for value in raw_roles}
    except ValueError as error:
        raise _unauthorized("The bearer token has unsupported role claims") from error
    return Actor(subject=str(claims["sub"]), roles=roles)


def require_roles(*roles: Role) -> Callable[[Actor], Actor]:
    """Return a dependency that verifies at least one role is present."""

    allowed = set(roles)

    def check_roles(actor: Annotated[Actor, Depends(get_current_actor)]) -> Actor:
        if not actor.has_any_role(allowed):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"code": "FORBIDDEN", "message": "Your role cannot access this resource"},
            )
        return actor

    return check_roles
