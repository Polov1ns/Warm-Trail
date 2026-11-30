import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.providers.base import BaseProvider, ProviderError
from app.schemas import ProviderRequest, ProviderResponse
from app.settings import Settings


_EMAIL = re.compile(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b")
_PHONE = re.compile(r"(?<!\w)(?:\+?\d[\d\s().-]{7,}\d)(?!\w)")
_SECRET = re.compile(r"(?i)\b(?:sk-[A-Za-z0-9_-]{12,}|AIza[A-Za-z0-9_-]{20,})\b")
_URL = re.compile(r"https?://\S+", re.IGNORECASE)


def recording_key(settings: Settings, request: ProviderRequest) -> str:
    payload = {
        "base_url": settings.llm_base_url,
        "model": settings.llm_model,
        "messages": [message.model_dump() for message in request.messages],
        "parameters": request.generation_parameters,
        "template_version": request.template_version,
        "task": request.task,
        "output_schema_name": request.output_schema_name,
        "output_schema": request.output_schema,
    }
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _redact(value: Any) -> Any:
    if isinstance(value, str):
        value = _EMAIL.sub("[REDACTED_EMAIL]", value)
        value = _PHONE.sub("[REDACTED_PHONE]", value)
        value = _SECRET.sub("[REDACTED_SECRET]", value)
        return _URL.sub("[REDACTED_URL]", value)
    if isinstance(value, list):
        return [_redact(item) for item in value]
    if isinstance(value, dict):
        return {key: _redact(item) for key, item in value.items()}
    return value


class RecordedProvider(BaseProvider):
    def __init__(self, settings: Settings, provider: BaseProvider):
        self.settings = settings
        self.provider = provider

    @property
    def makes_live_calls(self) -> bool:
        return self.settings.record_mode != "replay"

    def evaluate(self, request: ProviderRequest) -> ProviderResponse:
        key = recording_key(self.settings, request)
        path = Path(self.settings.recordings_dir) / "compatibility" / f"{key}.json"
        if self.settings.record_mode == "replay":
            if not path.is_file():
                raise ProviderError(
                    "recording_missing",
                    "Для цього запиту немає записаної відповіді.",
                    status_code=503,
                )
            try:
                recording = json.loads(path.read_text(encoding="utf-8"))
                return ProviderResponse.model_validate(recording["response"])
            except (OSError, ValueError, KeyError) as exc:
                raise ProviderError(
                    "recording_invalid",
                    "Записана відповідь провайдера пошкоджена.",
                    status_code=502,
                ) from exc

        response = self.provider.evaluate(request)
        if self.settings.record_mode == "record":
            path.parent.mkdir(parents=True, exist_ok=True)
            recording = {
                "key": key,
                "provider": "openai_compat",
                "model": self.settings.llm_model,
                "template_version": request.template_version,
                "recorded_at": datetime.now(timezone.utc).isoformat(),
                "usage": {
                    "input_tokens": response.input_tokens,
                    "output_tokens": response.output_tokens,
                    "cost_usd": response.cost_usd,
                    "elapsed_ms": response.elapsed_ms,
                },
                "response": _redact(response.model_dump()),
            }
            temporary_path = path.with_name(f".{key}.{uuid.uuid4().hex}.tmp")
            temporary_path.write_text(
                json.dumps(recording, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            temporary_path.replace(path)
        return response
