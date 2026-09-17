from datetime import datetime
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field


T = TypeVar("T")


class APIModel(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class Meta(APIModel):
    request_id: str | None = None
    data_mode: str = "synthetic"
    generated_at: datetime = Field(default_factory=datetime.utcnow)


class APIResponse(APIModel, Generic[T]):
    data: T
    meta: Meta = Field(default_factory=Meta)


class ErrorBody(APIModel):
    code: str
    message: str
    request_id: str | None = None
    details: dict[str, Any] | None = None


class ErrorResponse(APIModel):
    error: ErrorBody
