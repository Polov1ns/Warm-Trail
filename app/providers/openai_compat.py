from app.providers.base import BaseProvider, ProviderError
from app.schemas import ProviderRequest, ProviderResponse


class OpenAICompatProvider(BaseProvider):
    def evaluate(self, request: ProviderRequest) -> ProviderResponse:
        raise ProviderError(
            kind="not_implemented",
            message="Провайдер OpenAI-compatible ще не реалізований.",
            status_code=501,
        )
