import math
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path


ALLOWED_PROVIDERS = {"mock", "openai_compat"}
ALLOWED_FAILURE_KINDS = {"", "timeout", "rate_limit", "unavailable", "invalid_json", "mid_stream"}


@dataclass(frozen=True)
class Settings:
    app_version: str
    llm_provider: str
    llm_model: str
    llm_api_key: str
    llm_timeout_s: float
    db_path: str
    log_file: str
    extra_index_status: str
    mock_delay_ms: int
    mock_failure_rate: float
    mock_failure_kind: str


def _load_dotenv() -> None:
    env_file = Path(".env")
    if not env_file.is_file():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        clean_line = line.strip()
        if not clean_line or clean_line.startswith("#") or "=" not in clean_line:
            continue
        key, value = clean_line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if value[:1] == value[-1:] and value.startswith(("'", '"')):
            value = value[1:-1]
        if key and key not in os.environ:
            os.environ[key] = value


def _version_from_git() -> str:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            check=False,
            capture_output=True,
            text=True,
            timeout=2,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "dev"
    return result.stdout.strip() if result.returncode == 0 and result.stdout.strip() else "dev"


def load_settings() -> Settings:
    _load_dotenv()
    provider = os.getenv("LLM_PROVIDER", "mock").strip()
    model = os.getenv("LLM_MODEL", "mock-shelter-v1").strip()
    api_key = os.getenv("LLM_API_KEY", "").strip()
    try:
        timeout_s = float(os.getenv("LLM_TIMEOUT_S", "15.0"))
        mock_delay_ms = int(os.getenv("MOCK_DELAY_MS", "0"))
        mock_failure_rate = float(os.getenv("MOCK_FAILURE_RATE", "0.0"))
    except ValueError as exc:
        raise ValueError("LLM_TIMEOUT_S, MOCK_DELAY_MS та MOCK_FAILURE_RATE мають бути числами.") from exc
    failure_kind = os.getenv("MOCK_FAILURE_KIND", "").strip().lower()

    if provider not in ALLOWED_PROVIDERS:
        raise ValueError(f"LLM_PROVIDER має бути одним із: {', '.join(sorted(ALLOWED_PROVIDERS))}.")
    if provider != "mock" and not api_key:
        raise ValueError("LLM_API_KEY обов'язковий для провайдера, відмінного від mock.")
    if not model:
        raise ValueError("LLM_MODEL не може бути порожнім.")
    if not math.isfinite(timeout_s) or timeout_s <= 0:
        raise ValueError("LLM_TIMEOUT_S має бути скінченним числом більше нуля.")
    if mock_delay_ms < 0:
        raise ValueError("MOCK_DELAY_MS не може бути від'ємним.")
    if not math.isfinite(mock_failure_rate) or not 0 <= mock_failure_rate <= 1:
        raise ValueError("MOCK_FAILURE_RATE має бути числом від 0 до 1.")
    if failure_kind not in ALLOWED_FAILURE_KINDS:
        raise ValueError(f"MOCK_FAILURE_KIND має бути одним із: {', '.join(sorted(ALLOWED_FAILURE_KINDS))}.")
    db_path = os.getenv("DB_PATH", "./warm_trail.db").strip()
    log_file = os.getenv("LOG_FILE", "./logs/app.log").strip()
    if not db_path or not log_file:
        raise ValueError("DB_PATH та LOG_FILE не можуть бути порожніми.")

    return Settings(
        app_version=os.getenv("APP_VERSION", "").strip() or _version_from_git(),
        llm_provider=provider,
        llm_model=model,
        llm_api_key=api_key,
        llm_timeout_s=timeout_s,
        db_path=db_path,
        log_file=log_file,
        extra_index_status=os.getenv("EXTRA_INDEX_STATUS", "not_loaded").strip(),
        mock_delay_ms=mock_delay_ms,
        mock_failure_rate=mock_failure_rate,
        mock_failure_kind=failure_kind,
    )
