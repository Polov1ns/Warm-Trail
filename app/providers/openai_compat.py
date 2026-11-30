import time

from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    InternalServerError,
    OpenAI,
    RateLimitError,
)

from app.providers.base import BaseProvider, ProviderError
from app.schemas import CompatibilityEvaluation, ProviderRequest, ProviderResponse
from app.settings import Settings


class OpenAICompatProvider(BaseProvider):
    def __init__(self, settings: Settings):
        self.settings = settings

    def evaluate(self, request: ProviderRequest) -> ProviderResponse:
        started = time.monotonic()
        client = OpenAI(
            api_key=self.settings.llm_api_key,
            base_url=self.settings.llm_base_url,
            timeout=self.settings.llm_timeout_s,
            max_retries=0,
        )
        try:
            response = client.chat.completions.create(
                model=self.settings.llm_model,
                messages=[message.model_dump() for message in request.messages],
                temperature=request.generation_parameters.get("temperature", 0.1),
                max_tokens=request.generation_parameters.get("max_tokens", 700),
                response_format={
                    "type": "json_schema",
                    "json_schema": {
                        "name": request.output_schema_name or request.task,
                        "schema": request.output_schema or CompatibilityEvaluation.model_json_schema(),
                        "strict": True,
                    },
                },
            )
        except APITimeoutError as exc:
            raise ProviderError("timeout", "Час очікування відповіді AI-провайдера вичерпано.", True, 504) from exc
        except RateLimitError as exc:
            retry_after = self._retry_after(exc)
            raise ProviderError(
                "rate_limit",
                "Ліміт запитів Gemini Free tier тимчасово вичерпано. Спробуйте пізніше.",
                True,
                429,
                retry_after,
            ) from exc
        except (APIConnectionError, InternalServerError) as exc:
            raise ProviderError("unavailable", "AI-провайдер тимчасово недоступний.", True, 503) from exc
        except AuthenticationError as exc:
            raise ProviderError("auth", "AI-провайдер відхилив облікові дані.", status_code=502) from exc
        except BadRequestError as exc:
            raise ProviderError("bad_request", "AI-провайдер відхилив формат запиту.", status_code=502) from exc
        except APIStatusError as exc:
            raise ProviderError("provider_error", "AI-провайдер повернув помилку.", status_code=502) from exc
        finally:
            client.close()

        if not response.choices:
            raise ProviderError("invalid_output", "AI-провайдер повернув порожню відповідь.", status_code=502)
        message = response.choices[0].message
        if not message.content:
            raise ProviderError("invalid_output", "AI-провайдер повернув порожню відповідь.", status_code=502)
        usage = response.usage
        input_tokens = usage.prompt_tokens if usage else 0
        output_tokens = usage.completion_tokens if usage else 0
        cost_usd = (
            input_tokens * self.settings.llm_input_usd_per_1m_tokens
            + output_tokens * self.settings.llm_output_usd_per_1m_tokens
        ) / 1_000_000
        return ProviderResponse(
            provider="openai_compat",
            model=response.model or self.settings.llm_model,
            structured_output=message.content,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=cost_usd,
            elapsed_ms=round((time.monotonic() - started) * 1000),
        )

    @staticmethod
    def _retry_after(error: RateLimitError) -> int | None:
        raw_value = error.response.headers.get("retry-after")
        if raw_value is None:
            return None
        try:
            retry_after = int(raw_value)
        except ValueError:
            return None
        return min(max(retry_after, 1), 3600)
