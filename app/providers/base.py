from abc import ABC, abstractmethod

from app.schemas import ProviderRequest, ProviderResponse


class ProviderError(Exception):
    def __init__(
        self,
        kind: str,
        message: str,
        retryable: bool = False,
        status_code: int = 502,
        retry_after_s: int | None = None,
    ):
        super().__init__(message)
        self.kind = kind
        self.message = message
        self.retryable = retryable
        self.status_code = status_code
        self.retry_after_s = retry_after_s


class BaseProvider(ABC):
    @abstractmethod
    def evaluate(self, request: ProviderRequest) -> ProviderResponse:
        raise NotImplementedError
