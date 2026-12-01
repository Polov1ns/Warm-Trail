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


class ReviewModerationResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["approve", "manual_review", "reject"]
    sentiment: Literal["positive", "neutral", "negative"]
    reason: str = Field(max_length=500)
    flags: list[str] = Field(max_length=10)
    rating_mismatch: bool
    needs_text: bool
    user_notice: str = Field(max_length=1000)


class ChatInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=1500)
    mode: Literal["shelter", "matching"] = "shelter"
    selected_pet_id: int | None = Field(default=None, ge=1)
    idempotency_key: str = Field(pattern=r"^[0-9a-fA-F-]{36}$")


class ReviewSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: int | None = Field(default=None, ge=1)
    rating: int = Field(ge=1, le=5)
    text: str = Field(default="", max_length=2000)
    idempotency_key: str = Field(pattern=r"^[0-9a-fA-F-]{36}$")


class ChatAssistantResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reply: str = Field(min_length=1, max_length=2000)
    recommended_pet_ids: list[int] = Field(max_length=4)
    recommended_product_ids: list[int] = Field(default_factory=list, max_length=4)
    missing_information: list[str] = Field(max_length=8)
    confidence: Literal["high", "medium", "low"]
    selected_pet_id: int | None = Field(default=None, ge=1)
    adoption_verdict: Literal["так", "ні", "з умовами"] | None = None
    adoption_summary: str | None = Field(default=None, max_length=2000)


class ChatPetRecommendation(BaseModel):
    id: int
    name: str
    species: str
    breed: str | None = None
    age: str
    gender: str | None = None
    photo: str
    short_description: str
    detailed_description: str | None = None
    status: str | None = None
    tags: str | None = None


class ChatProductRecommendation(BaseModel):
    id: int
    title: str
    category: str
    price: float
    in_stock: bool
    description: str


class ChatMessageResponse(BaseModel):
    id: int
    role: Literal["user", "assistant", "notice"]
    content: str
    created_at: datetime
    metadata: dict[str, Any] = Field(default_factory=dict)


class ChatResponse(BaseModel):
    request_id: str | None = None
    message: ChatMessageResponse | None = None
    recommendations: list[ChatPetRecommendation] = Field(default_factory=list)
    product_recommendations: list[ChatProductRecommendation] = Field(default_factory=list)
    provider: str
    model: str
    confidence: Literal["high", "medium", "low"] | None = None
    missing_information: list[str] = Field(default_factory=list)


class ChatHistoryResponse(BaseModel):
    messages: list[ChatMessageResponse]
    message_max_length: int


class UIContract(BaseModel):
    prototype_input_max_length: int
    chat_message_max_length: int
    review_text_max_length: int


class ProviderMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str


class PrototypeResult(BaseModel):
    request_id: str
    evaluation: CompatibilityEvaluation


class ProviderRequest(BaseModel):
    request_id: str
    input: PrototypeInput
    messages: list[ProviderMessage] = Field(default_factory=list)
    template_version: str = "v1"
    task: str = "compatibility"
    output_schema_name: str | None = None
    output_schema: dict[str, Any] | None = None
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
    retry_after_s: int | None = None
    fields: dict[str, list[str]] | None = None


class ErrorResponse(BaseModel):
    error: ErrorDetail
