from datetime import datetime
from uuid import UUID

from pydantic import Field, HttpUrl

from app.schemas.common import APIModel


class DatasetRegistration(APIModel):
    name: str = Field(min_length=2, max_length=180)
    version: str = Field(min_length=1, max_length=100)
    coverage_level: str = Field(min_length=2, max_length=80)
    country_code: str | None = Field(default=None, min_length=2, max_length=3)
    source_url: HttpUrl | None = None
    owner: str | None = Field(default=None, max_length=180)
    license: str | None = Field(default=None, max_length=180)
    checksum: str | None = Field(default=None, min_length=16, max_length=128)
    update_frequency: str | None = Field(default=None, max_length=80)
    metadata: dict[str, str | int | float | bool | None] = Field(default_factory=dict)
    data_mode: str = Field(default="observed", pattern="^(observed|estimated|synthetic|mixed)$")


class DatasetRegistrationRead(APIModel):
    dataset_id: UUID
    dataset_version_id: UUID
    name: str
    version: str
    status: str
    registered_at: datetime


class ProcessingJobRead(APIModel):
    id: UUID
    request_id: UUID
    step: str
    status: str
    retry_count: int
    error_code: str | None = None
    created_at: datetime
    completed_at: datetime | None = None
