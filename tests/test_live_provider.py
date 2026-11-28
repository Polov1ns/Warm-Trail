import os

import pytest

from app.schemas import PrototypeInput
from app.service import PrototypeService
from app.settings import load_settings
from app.storage import PrototypeStorage


@pytest.mark.live
def test_live_provider_returns_valid_evaluation():
    if os.getenv("LIVE_TESTS") != "1":
        pytest.skip("Живий провайдер запускається лише з LIVE_TESTS=1.")
    settings = load_settings()
    if settings.llm_provider != "openai_compat":
        pytest.fail("Для живого тесту задайте LLM_PROVIDER=openai_compat.")
    if settings.budget_daily_usd <= 0:
        pytest.fail("Для живого тесту потрібен погоджений ненульовий BUDGET_DAILY_USD.")

    storage = PrototypeStorage(settings)
    storage.initialize()
    try:
        result = PrototypeService(settings, storage).run_evaluation(
            PrototypeInput(
                input_summary="Живу у квартирі, маю спокійний графік і шукаю дорослу кішку."
            )
        )
    finally:
        storage.close()

    assert result.result.evaluation.data_sufficient is True
