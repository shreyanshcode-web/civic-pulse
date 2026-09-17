"""Citizen authentication contracts for first-party clients."""

from pydantic import Field, field_validator

from app.schemas.common import APIModel


class CitizenCredentials(APIModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=8, max_length=128)
    display_name: str | None = Field(default=None, min_length=1, max_length=160)
    preferred_language: str | None = Field(default=None, min_length=2, max_length=12)

    @field_validator("email")
    @classmethod
    def valid_email(cls, value: str) -> str:
        normalized = value.strip().casefold()
        if normalized.count("@") != 1 or normalized.startswith("@") or normalized.endswith("@"):
            raise ValueError("email must be valid")
        return normalized


class AuthSession(APIModel):
    access_token: str
    subject: str
    roles: list[str]
