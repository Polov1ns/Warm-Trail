from app.providers.base import BaseProvider, ProviderError
from app.providers.mock import MockProvider
from app.providers.openai_compat import OpenAICompatProvider
from app.schemas import ProviderRequest, ProviderResponse
from app.settings import Settings
from app.telemetry import log_event


class ProviderGateway:
    def __init__(self, settings: Settings):
        self.settings = settings
        providers: dict[str, BaseProvider] = {
            "mock": MockProvider(settings),
            "openai_compat": OpenAICompatProvider(),
        }
        self.provider = providers[settings.llm_provider]

    def evaluate(self, request: ProviderRequest) -> ProviderResponse:
        log_event(
            self.settings,
            request.request_id,
            "gateway",
            "provider_call_started",
            provider=self.settings.llm_provider,
            model=self.settings.llm_model,
        )
        try:
            response = self.provider.evaluate(request)
        except ProviderError as exc:
            log_event(
                self.settings,
                request.request_id,
                "gateway",
                "provider_call_failed",
                kind=exc.kind,
            )
            raise
        log_event(self.settings, request.request_id, "gateway", "provider_call_succeeded")
        return response
