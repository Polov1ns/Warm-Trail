from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class PrototypeInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    input_summary: str = Field(min_length=1, max_length=4000)
    case_id: str | None = Field(default=None, min_length=1, max_length=120)


class CompatibilityEvaluation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    compatibility_verdict: Literal["compatible", "conditional", "incompatible", "insufficient_data"]
    recommended_pet_species: str | None = Field(min_length=1, max_length=300)
    risk_flags: list[str] = Field(max_length=8)
    summary: str = Field(min_length=1, max_length=2000)
    data_sufficient: bool
    missing_information: list[str] = Field(max_length=8)


class ProviderMessage(BaseModel):
    role: Literal["system", "user"]
    content: str


class PrototypeResult(BaseModel):
    request_id: str
    evaluation: CompatibilityEvaluation


class ProviderRequest(BaseModel):
    request_id: str
    input: PrototypeInput
    messages: list[ProviderMessage] = Field(default_factory=list)
    template_version: str = "v1"
    context_sources: list[str] = Field(default_factory=list)
    context_sizes: dict[str, int] = Field(default_factory=dict)
    estimated_input_tokens: int = 0
    generation_parameters: dict[str, int | float | str] = Field(default_factory=dict)


class ProviderResponse(BaseModel):
    provider: str
    model: str
    structured_output: Any
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    elapsed_ms: int = 0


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
