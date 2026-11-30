from math import ceil

from app.providers.base import BaseProvider, ProviderError
from app.providers.mock import MockProvider
from app.providers.openai_compat import OpenAICompatProvider
from app.providers.recorded import RecordedProvider
from app.schemas import ProviderRequest, ProviderResponse
from app.settings import Settings
from app.telemetry import log_event


class ProviderGateway:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.storage = None

    def bind_storage(self, storage) -> None:
        self.storage = storage

    def _provider(self) -> BaseProvider:
        if self.settings.llm_provider == "mock":
            return MockProvider(self.settings)
        openai_provider = OpenAICompatProvider(self.settings)
        if self.settings.llm_provider == "openai_compat":
            return openai_provider
        if self.settings.llm_provider == "recorded":
            return RecordedProvider(self.settings, openai_provider)
        raise ValueError(f"Непідтримуваний провайдер: {self.settings.llm_provider}")

    def evaluate(self, request: ProviderRequest) -> ProviderResponse:
        provider = self._provider()
        makes_live_calls = (
            self.settings.llm_provider == "openai_compat"
            or isinstance(provider, RecordedProvider) and provider.makes_live_calls
        )
        estimated_cost = 0.0
        if makes_live_calls:
            if not self.settings.gemini_free_tier_only:
                if self.storage is None:
                    raise RuntimeError("Для контролю денного бюджету шлюз має бути підключений до сховища.")
                prompt_text = "\n".join(message.content for message in request.messages)
                input_tokens = int(
                    request.generation_parameters.get(
                        "input_token_budget",
                        ceil(len(prompt_text) / 3),
                    )
                )
                output_tokens = int(request.generation_parameters.get("max_tokens", 700))
                estimated_cost = (
                    input_tokens * self.settings.llm_input_usd_per_1m_tokens
                    + output_tokens * self.settings.llm_output_usd_per_1m_tokens
                ) / 1_000_000
                if not self.storage.reserve_live_call(request.request_id, estimated_cost):
                    raise ProviderError(
                        "budget",
                        "Денний бюджет AI-викликів вичерпано або вимкнено.",
                        status_code=503,
                    )
        log_event(
            self.settings,
            request.request_id,
            "gateway",
            "provider_call_started",
            provider=self.settings.llm_provider,
            model=self.settings.llm_model,
            template_version=request.template_version,
            context_sources=request.context_sources,
            context_sizes=request.context_sizes,
            estimated_input_tokens=request.estimated_input_tokens,
            response_token_reserve=request.generation_parameters.get("response_token_reserve", 800),
        )
        try:
            response = provider.evaluate(request)
        except ProviderError as exc:
            if makes_live_calls and not self.settings.gemini_free_tier_only and self.storage is not None:
                self.storage.release_live_call(request.request_id)
            log_event(
                self.settings,
                request.request_id,
                "gateway",
                "provider_call_failed",
                kind=exc.kind,
            )
            raise
        if makes_live_calls and not self.settings.gemini_free_tier_only and self.storage is not None:
            actual_cost = response.cost_usd if response.input_tokens or response.output_tokens else estimated_cost
            self.storage.settle_live_call(request.request_id, actual_cost)
        log_event(
            self.settings,
            request.request_id,
            "gateway",
            "provider_call_succeeded",
            input_tokens=response.input_tokens,
            output_tokens=response.output_tokens,
            cost_usd=response.cost_usd,
            elapsed_ms=response.elapsed_ms,
            template_version=request.template_version,
        )
        return response
