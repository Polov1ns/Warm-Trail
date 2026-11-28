from pydantic import ValidationError

from app.gateway import ProviderGateway
from app.providers.base import ProviderError
from app.schemas import CompatibilityEvaluation, PrototypeInput, ProviderRequest
from app.settings import Settings
from app.telemetry import log_event


class PrototypeOrchestrator:
    def __init__(self, settings: Settings, gateway: ProviderGateway):
        self.settings = settings
        self.gateway = gateway

    def evaluate(self, payload: PrototypeInput, request_id: str) -> CompatibilityEvaluation:
        log_event(self.settings, request_id, "orchestration", "evaluation_started")
        provider_request = ProviderRequest(request_id=request_id, input=payload)
        response = self.gateway.evaluate(provider_request)
        try:
            evaluation = CompatibilityEvaluation.model_validate(response.structured_output)
        except ValidationError as exc:
            raise ProviderError(
                kind="invalid_json",
                message="Провайдер повернув некоректний структурований результат.",
                status_code=502,
            ) from exc
        log_event(self.settings, request_id, "orchestration", "evaluation_validated")
        return evaluation
