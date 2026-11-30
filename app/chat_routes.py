from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.chat_service import AccountChatService
from app.providers.base import ProviderError
from app.rate_limit import SlidingWindowRateLimiter
from app.schemas import ChatHistoryResponse, ChatInput, ErrorResponse
from app.settings import Settings
from app.storage import PrototypeStorage
from app.telemetry import log_event, new_request_id
from auth import get_current_user
from database import get_db
from models import User


router = APIRouter()
chat_rate_limiter = SlidingWindowRateLimiter(max_requests=15, window_seconds=60)


def _error_response(
    request: Request,
    request_id: str,
    kind: str,
    message: str,
    status_code: int,
    retryable: bool = False,
    retry_after_s: int | None = None,
) -> JSONResponse:
    settings: Settings = request.app.state.settings
    error = ErrorResponse(
        error={
            "kind": kind,
            "message": message,
            "retryable": retryable,
            "request_id": request_id,
            "retry_after_s": retry_after_s,
        }
    )
    response = JSONResponse(
        status_code=status_code,
        content=error.model_dump(exclude_none=True),
    )
    if retry_after_s is not None:
        response.headers["Retry-After"] = str(retry_after_s)
    log_event(settings, request_id, "controller", "chat_request_failed", kind=kind)
    return response


def _require_account(request: Request, current_user: User | None) -> User | JSONResponse:
    if current_user is None:
        return _error_response(
            request,
            new_request_id(),
            "login_required",
            "Увійдіть або зареєструйтеся, щоб користуватися AI-чатом.",
            401,
        )
    return current_user


@router.get("/api/v1/chat", response_model=ChatHistoryResponse)
def get_chat_history(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_current_user),
):
    account = _require_account(request, current_user)
    if isinstance(account, JSONResponse):
        return account
    return AccountChatService(request.app.state.settings, request.app.state.prototype_storage).history(
        db,
        account.id,
    )


@router.post("/api/v1/chat")
def send_chat_message(
    payload: ChatInput,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_current_user),
):
    account = _require_account(request, current_user)
    if isinstance(account, JSONResponse):
        return account
    settings: Settings = request.app.state.settings
    request_id = new_request_id()
    allowed, retry_after = chat_rate_limiter.check(account.id)
    if not allowed:
        return _error_response(
            request,
            request_id,
            "rate_limit",
            "Забагато запитів до AI-чату. Зачекайте трохи перед наступним повідомленням.",
            429,
            retryable=True,
            retry_after_s=retry_after,
        )
    try:
        response = AccountChatService(settings, request.app.state.prototype_storage).send(
            db,
            account.id,
            payload,
            request_id,
        )
    except ProviderError as exc:
        log_event(
            settings,
            request_id,
            "controller",
            "chat_request_failed",
            user_id=account.id,
            kind=exc.kind,
        )
        return _error_response(
            request,
            request_id,
            exc.kind,
            exc.message,
            exc.status_code,
            exc.retryable,
            exc.retry_after_s,
        )
    log_event(
        settings,
        response.request_id or request_id,
        "controller",
        "chat_request_completed",
        user_id=account.id,
    )
    return response
