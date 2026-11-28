import re

from pydantic import ValidationError

from app.context import CompatibilityContextBuilder
from app.gateway import ProviderGateway
from app.providers.base import ProviderError
from app.schemas import CompatibilityEvaluation, PrototypeInput
from app.settings import Settings
from app.storage import PrototypeStorage
from app.telemetry import log_event


def _content_errors(result: CompatibilityEvaluation, payload: PrototypeInput) -> list[str]:
    errors: list[str] = []
    if not result.data_sufficient:
        if result.compatibility_verdict != "insufficient_data":
            errors.append("недостатньо даних має відповідати verdict insufficient_data")
        if not result.missing_information:
            errors.append("для недостатніх даних вкажи missing_information")
        if result.recommended_pet_species is not None:
            errors.append("не рекомендуй вид, якщо даних недостатньо")
    elif result.compatibility_verdict == "insufficient_data" or result.recommended_pet_species is None:
        errors.append("для достатніх даних потрібен verdict і рекомендація виду")
    if result.compatibility_verdict == "incompatible" and not result.risk_flags:
        errors.append("для несумісних умов потрібен хоча б один risk_flag")

    input_numbers = set(re.findall(r"\d+(?:[.,]\d+)?", payload.input_summary))
    result_text = " ".join(
        [
            result.recommended_pet_species or "",
            result.summary,
            *result.risk_flags,
            *result.missing_information,
        ]
    )
    invented_numbers = set(re.findall(r"\d+(?:[.,]\d+)?", result_text)) - input_numbers
    if invented_numbers:
        errors.append("результат містить числові дані, яких немає у вхідному описі")
    return errors


class PrototypeOrchestrator:
    def __init__(self, settings: Settings, gateway: ProviderGateway, storage: PrototypeStorage):
        self.settings = settings
        self.gateway = gateway
        self.context_builder = CompatibilityContextBuilder(settings, storage)

    def evaluate(self, payload: PrototypeInput, request_id: str) -> CompatibilityEvaluation:
        feedback = None
        for attempt in range(2):
            rendered = self.context_builder.render(payload, request_id, feedback)
            log_event(
                self.settings,
                request_id,
                "orchestration",
                "context_built",
                template_version=rendered.request.template_version,
                context_sources=rendered.request.context_sources,
                estimated_input_tokens=rendered.estimated_input_tokens,
                response_token_reserve=rendered.response_token_reserve,
                attempt=attempt + 1,
            )
            response = self.gateway.evaluate(rendered.request)
            raw_output = response.structured_output
            try:
                if isinstance(raw_output, str):
                    evaluation = CompatibilityEvaluation.model_validate_json(raw_output)
                else:
                    evaluation = CompatibilityEvaluation.model_validate(raw_output)
            except ValidationError as exc:
                feedback = "; ".join(
                    f"{'.'.join(str(part) for part in error['loc'])}: {error['type']}"
                    for error in exc.errors(include_input=False)
                )
                if attempt == 0:
                    log_event(
                        self.settings,
                        request_id,
                        "orchestration",
                        "invalid_output_retry",
                        validation_errors=feedback,
                        output_type=type(raw_output).__name__,
                        output_length=len(raw_output) if isinstance(raw_output, str) else None,
                        attempt=attempt + 1,
                    )
                    continue
                raise ProviderError(
                    kind="invalid_output",
                    message="AI не зміг сформувати коректну оцінку. Спробуйте пізніше.",
                    status_code=502,
                ) from exc
            semantic_errors = _content_errors(evaluation, payload)
            if semantic_errors:
                feedback = "; ".join(semantic_errors)
                if attempt == 0:
                    log_event(
                        self.settings,
                        request_id,
                        "orchestration",
                        "invalid_output_retry",
                        validation_errors=feedback,
                        output_type=type(raw_output).__name__,
                        output_length=len(raw_output) if isinstance(raw_output, str) else None,
                        attempt=attempt + 1,
                    )
                    continue
                raise ProviderError(
                    kind="invalid_output",
                    message="AI не зміг сформувати коректну оцінку. Спробуйте пізніше.",
                    status_code=502,
                )
            log_event(
                self.settings,
                request_id,
                "orchestration",
                "evaluation_validated",
                template_version=rendered.request.template_version,
                attempt=attempt + 1,
            )
            return evaluation
        raise ProviderError("invalid_output", "AI не зміг сформувати коректну оцінку.", status_code=502)
