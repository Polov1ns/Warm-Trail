from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class PrototypeInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    input_summary: str = Field(min_length=1, max_length=4000)
    case_id: str | None = Field(default=None, min_length=1, max_length=120)


class CompatibilityEvaluation(BaseModel):
    compatibility_verdict: Literal["compatible", "conditional", "incompatible"]
    recommended_pet_species: str = Field(min_length=1, max_length=300)
    risk_flags: list[str] = Field(default_factory=list)
    summary: str = Field(min_length=1, max_length=2000)


class PrototypeResult(BaseModel):
    request_id: str
    evaluation: CompatibilityEvaluation


class ProviderRequest(BaseModel):
    request_id: str
    input: PrototypeInput


class ProviderResponse(BaseModel):
    provider: str
    model: str
    structured_output: Any


class PrototypeRunRecord(BaseModel):
    request_id: str
    case_id: str | None
    input_summary: str
    result: PrototypeResult
    provider: str
    model: str
    created_at: datetime


class ErrorDetail(BaseModel):
    kind: str
    message: str
    retryable: bool
    request_id: str


class ErrorResponse(BaseModel):
    error: ErrorDetail
