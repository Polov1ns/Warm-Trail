import hashlib
import json
import time
from pathlib import Path

from app.providers.base import BaseProvider, ProviderError
from app.schemas import ProviderRequest, ProviderResponse
from app.settings import Settings


_FAILURE_ERRORS = {
    "timeout": ("Час очікування відповіді провайдера вичерпано.", True, 504),
    "rate_limit": ("Перевищено ліміт запитів провайдера.", True, 429),
    "unavailable": ("Провайдер тимчасово недоступний.", True, 503),
    "mid_stream": ("Потік відповіді провайдера перервано.", True, 502),
}


class MockProvider(BaseProvider):
    def __init__(self, settings: Settings):
        self.settings = settings
        cases_path = Path(__file__).resolve().parents[2] / "eval" / "cases.json"
        with cases_path.open(encoding="utf-8") as cases_file:
            self.cases = {case["id"]: case["structured_output"] for case in json.load(cases_file)}

    def _should_fail(self, request: ProviderRequest) -> bool:
        rate = self.settings.mock_failure_rate
        if rate <= 0 or not self.settings.mock_failure_kind:
            return False
        stable_key = request.input.case_id or request.input.input_summary
        value = int(hashlib.sha256(stable_key.encode("utf-8")).hexdigest()[:16], 16) / 0xFFFFFFFFFFFFFFFF
        return value < rate

    def evaluate(self, request: ProviderRequest) -> ProviderResponse:
        started = time.monotonic()
        if self.settings.mock_delay_ms:
            time.sleep(self.settings.mock_delay_ms / 1000)
        if self._should_fail(request):
            kind = self.settings.mock_failure_kind
            if kind == "invalid_json":
                output = '{"invalid-json":'
            else:
                message, retryable, status_code = _FAILURE_ERRORS[kind]
                raise ProviderError(kind, message, retryable, status_code)
        elif request.input.case_id:
            output = self.cases.get(request.input.case_id)
            if output is None:
                raise ProviderError(
                    "case_not_found",
                    f"Еталонний сценарій '{request.input.case_id}' не знайдено.",
                    status_code=404,
                )
        else:
            output = {
                "compatibility_verdict": "conditional",
                "recommended_pet_species": "Кішка або спокійний собака",
                "risk_flags": ["потрібне уточнення індивідуальних умов"],
                "summary": "Потрібна додаткова розмова з координатором для перевірки умов.",
                "data_sufficient": True,
                "missing_information": [],
            }

        return ProviderResponse(
            provider="mock",
            model=self.settings.llm_model,
            structured_output=output,
            elapsed_ms=round((time.monotonic() - started) * 1000),
        )
