import math
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path


ALLOWED_PROVIDERS = {"mock", "openai_compat", "recorded"}
ALLOWED_FAILURE_KINDS = {"", "timeout", "rate_limit", "unavailable", "invalid_json", "mid_stream"}
ALLOWED_RECORD_MODES = {"replay", "record", "passthrough"}


@dataclass(frozen=True)
class Settings:
    app_version: str
    llm_provider: str
    llm_base_url: str
    llm_model: str
    llm_api_key: str
    gemini_free_tier_only: bool
    llm_timeout_s: float
    budget_daily_usd: float
    llm_input_usd_per_1m_tokens: float
    llm_output_usd_per_1m_tokens: float
    record_mode: str
    recordings_dir: str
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
    free_tier_value = os.getenv("LLM_FREE_TIER_ONLY", "false").strip().lower()
    if free_tier_value not in {"0", "1", "false", "true", "no", "yes", "off", "on"}:
        raise ValueError("LLM_FREE_TIER_ONLY має бути true або false.")
    free_tier_only = free_tier_value in {"1", "true", "yes", "on"}
    try:
        timeout_s = float(os.getenv("LLM_TIMEOUT_S", "15.0"))
        mock_delay_ms = int(os.getenv("MOCK_DELAY_MS", "0"))
        mock_failure_rate = float(os.getenv("MOCK_FAILURE_RATE", "0.0"))
        budget_daily_usd = float(os.getenv("BUDGET_DAILY_USD", "0.0"))
        input_price = float(os.getenv("LLM_INPUT_USD_PER_1M_TOKENS", "0.0"))
        output_price = float(os.getenv("LLM_OUTPUT_USD_PER_1M_TOKENS", "0.0"))
    except ValueError as exc:
        raise ValueError("LLM_TIMEOUT_S, MOCK_DELAY_MS та MOCK_FAILURE_RATE мають бути числами.") from exc
    failure_kind = os.getenv("MOCK_FAILURE_KIND", "").strip().lower()
    record_mode = os.getenv("RECORD_MODE", "replay").strip().lower()
    base_url = os.getenv(
        "LLM_BASE_URL",
        "https://generativelanguage.googleapis.com/v1beta/openai/",
    ).strip()

    if provider not in ALLOWED_PROVIDERS:
        raise ValueError(f"LLM_PROVIDER має бути одним із: {', '.join(sorted(ALLOWED_PROVIDERS))}.")
    if provider == "openai_compat" and not api_key:
        raise ValueError("LLM_API_KEY обов'язковий для провайдера, відмінного від mock.")
    if provider == "openai_compat" and not base_url:
        raise ValueError("LLM_BASE_URL обов'язковий для OpenAI-сумісного провайдера.")
    makes_external_calls = provider == "openai_compat" or (
        provider == "recorded" and record_mode != "replay"
    )
    if makes_external_calls and free_tier_only:
        expected_base_url = "https://generativelanguage.googleapis.com/v1beta/openai/"
        if base_url.rstrip("/") != expected_base_url.rstrip("/"):
            raise ValueError("Безкоштовний режим дозволяє лише Gemini OpenAI-сумісний API.")
        if model != "gemini-3.1-flash-lite":
            raise ValueError("Безкоштовний режим дозволяє лише модель gemini-3.1-flash-lite.")
        if budget_daily_usd != 0 or input_price != 0 or output_price != 0:
            raise ValueError("У безкоштовному режимі BUDGET_DAILY_USD і ціни токенів мають дорівнювати нулю.")
    if record_mode not in ALLOWED_RECORD_MODES:
        raise ValueError(f"RECORD_MODE має бути одним із: {', '.join(sorted(ALLOWED_RECORD_MODES))}.")
    if provider == "recorded" and record_mode != "replay" and not api_key:
        raise ValueError("LLM_API_KEY обов'язковий для запису реальних відповідей.")
    if not model:
        raise ValueError("LLM_MODEL не може бути порожнім.")
    if not math.isfinite(timeout_s) or timeout_s <= 0:
        raise ValueError("LLM_TIMEOUT_S має бути скінченним числом більше нуля.")
    if not math.isfinite(budget_daily_usd) or budget_daily_usd < 0:
        raise ValueError("BUDGET_DAILY_USD має бути скінченним числом не менше нуля.")
    if any(not math.isfinite(price) or price < 0 for price in (input_price, output_price)):
        raise ValueError("Ціни токенів мають бути скінченними числами не менше нуля.")
    if budget_daily_usd > 0 and provider in {"openai_compat", "recorded"}:
        if input_price <= 0 or output_price <= 0:
            raise ValueError("Для ненульового ліміту задайте обидві ціни токенів у змінних LLM_*_USD_PER_1M_TOKENS.")
    if mock_delay_ms < 0:
        raise ValueError("MOCK_DELAY_MS не може бути від'ємним.")
    if not math.isfinite(mock_failure_rate) or not 0 <= mock_failure_rate <= 1:
        raise ValueError("MOCK_FAILURE_RATE має бути числом від 0 до 1.")
    if failure_kind not in ALLOWED_FAILURE_KINDS:
        raise ValueError(f"MOCK_FAILURE_KIND має бути одним із: {', '.join(sorted(ALLOWED_FAILURE_KINDS))}.")
    db_path = os.getenv("DB_PATH", "./warm_trail.db").strip()
    log_file = os.getenv("LOG_FILE", "./logs/app.log").strip()
    recordings_dir = os.getenv("RECORDINGS_DIR", "./tests/recordings").strip()
    if not db_path or not log_file or not recordings_dir:
        raise ValueError("DB_PATH, LOG_FILE та RECORDINGS_DIR не можуть бути порожніми.")

    return Settings(
        app_version=os.getenv("APP_VERSION", "").strip() or _version_from_git(),
        llm_provider=provider,
        llm_base_url=base_url,
        llm_model=model,
        llm_api_key=api_key,
        gemini_free_tier_only=free_tier_only,
        llm_timeout_s=timeout_s,
        budget_daily_usd=budget_daily_usd,
        llm_input_usd_per_1m_tokens=input_price,
        llm_output_usd_per_1m_tokens=output_price,
        record_mode=record_mode,
        recordings_dir=recordings_dir,
        db_path=db_path,
        log_file=log_file,
        extra_index_status=os.getenv("EXTRA_INDEX_STATUS", "not_loaded").strip(),
        mock_delay_ms=mock_delay_ms,
        mock_failure_rate=mock_failure_rate,
        mock_failure_kind=failure_kind,
    )
