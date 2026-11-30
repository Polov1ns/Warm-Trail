import time

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.providers.base import ProviderError
from app.schemas import ErrorResponse, PrototypeInput, UIContract
from app.settings import Settings
from app.telemetry import log_event, new_request_id
from app.ui_contract import build_ui_contract


router = APIRouter()


@router.get("/api/ui-config", response_model=UIContract)
def ui_config():
    return build_ui_contract()


@router.get("/api/health")
def health(request: Request):
    settings: Settings = request.app.state.settings
    request_id = new_request_id()
    storage_ok = request.app.state.prototype_storage.check_health()
    log_event(settings, request_id, "controller", "health_checked", storage="ok" if storage_ok else "error")
    return {
        "status": "ok" if storage_ok else "error",
        "version": settings.app_version,
        "provider": settings.llm_provider,
        "model": settings.llm_model,
        "mode": settings.llm_provider,
        "storage": "ok" if storage_ok else "error",
        "extra": {"index": settings.extra_index_status},
        "uptime_s": round(time.monotonic() - request.app.state.started_at, 3),
    }


@router.post("/api/v1/prototype/evaluate")
def evaluate(payload: PrototypeInput, request: Request):
    request_id = new_request_id()
    settings: Settings = request.app.state.settings
    log_event(settings, request_id, "controller", "evaluation_received")
    try:
        record = request.app.state.prototype_service.run_evaluation(payload, request_id)
    except ProviderError as exc:
        log_event(
            settings,
            request_id,
            "controller",
            "evaluation_failed",
            kind=exc.kind,
        )
        body = ErrorResponse(
            error={
                "kind": exc.kind,
                "message": exc.message,
                "retryable": exc.retryable,
                "request_id": request_id,
                "retry_after_s": exc.retry_after_s,
            }
        )
        response = JSONResponse(status_code=exc.status_code, content=body.model_dump(exclude_none=True))
        if exc.retry_after_s is not None:
            response.headers["Retry-After"] = str(exc.retry_after_s)
        return response
    log_event(settings, request_id, "controller", "evaluation_completed")
    return record.result
