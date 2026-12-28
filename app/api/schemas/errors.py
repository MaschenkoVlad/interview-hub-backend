"""Safe error DTOs; validation failures never echo submitted values."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class ApiModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="forbid")


class ValidationIssue(ApiModel):
    location: list[str | int]
    type: str


class ErrorDetail(ApiModel):
    code: str
    message: str
    details: list[ValidationIssue] | None = None


class ErrorResponse(ApiModel):
    error: ErrorDetail
    request_id: UUID
