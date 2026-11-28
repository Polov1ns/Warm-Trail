import json
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.schemas import PrototypeInput
from app.service import PrototypeService
from app.settings import load_settings
from app.storage import PrototypeStorage
import database
import main
from main import app


@pytest.fixture
def configured_app(monkeypatch, tmp_path):
    monkeypatch.setenv("APP_VERSION", "test")
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    monkeypatch.setenv("LLM_MODEL", "mock-shelter-v1")
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.setenv("LLM_TIMEOUT_S", "15.0")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "prototype.db"))
    monkeypatch.setenv("LOG_FILE", str(tmp_path / "app.log"))
    monkeypatch.setenv("EXTRA_INDEX_STATUS", "not_loaded")
    monkeypatch.setenv("MOCK_DELAY_MS", "0")
    monkeypatch.setenv("MOCK_FAILURE_RATE", "0.0")
    monkeypatch.setenv("MOCK_FAILURE_KIND", "")
    legacy_db = tmp_path / "legacy.db"
    legacy_engine = create_engine(f"sqlite:///{legacy_db.as_posix()}", connect_args={"check_same_thread": False})
    legacy_sessions = sessionmaker(autocommit=False, autoflush=False, bind=legacy_engine)
    monkeypatch.setattr(database, "engine", legacy_engine)
    monkeypatch.setattr(main, "engine", legacy_engine)
    monkeypatch.setattr(main, "SessionLocal", legacy_sessions)
    yield app
    legacy_engine.dispose()


def test_http_api_and_layer_telemetry(configured_app, tmp_path):
    with TestClient(configured_app) as client:
        health = client.get("/api/health")
        response = client.post(
            "/api/v1/prototype/evaluate",
            json={
                "case_id": "case_house_calm_cat",
                "input_summary": "Спокійний графік, шукаємо лагідну кішку.",
            },
        )

    assert health.status_code == 200
    assert health.json()["storage"] == "ok"
    assert response.status_code == 200
    request_id = response.json()["request_id"]
    entries = [
        json.loads(line)
        for line in (tmp_path / "app.log").read_text(encoding="utf-8").splitlines()
    ]
    layers = {entry["layer"] for entry in entries if entry["request_id"] == request_id}
    assert layers == {"controller", "service", "orchestration", "gateway", "storage"}


def test_service_call_persists_result(configured_app, tmp_path):
    settings = load_settings()
    storage = PrototypeStorage(settings)
    storage.initialize()
    service = PrototypeService(settings, storage)

    record = service.run_evaluation(
        PrototypeInput(
            case_id="case_apartment_large_dog",
            input_summary="Квартира, чотири мешканці та активний собака.",
        )
    )

    stored = storage.find_by_request_id(record.request_id)
    assert stored is not None
    assert stored.result == record.result
    assert stored.case_id == "case_apartment_large_dog"

    memory_storage = PrototypeStorage(replace(settings, db_path=":memory:"))
    memory_storage.initialize()
    memory_service = PrototypeService(settings, memory_storage)
    memory_record = memory_service.run_evaluation(
        PrototypeInput(input_summary="Перевірка збереження у тимчасовій SQLite.")
    )
    assert memory_storage.find_by_request_id(memory_record.request_id) is not None
    memory_storage.close()


def test_provider_unavailable_returns_error_contract(configured_app, monkeypatch):
    monkeypatch.setenv("MOCK_FAILURE_RATE", "1.0")
    monkeypatch.setenv("MOCK_FAILURE_KIND", "unavailable")

    with TestClient(configured_app) as client:
        response = client.post(
            "/api/v1/prototype/evaluate",
            json={
                "case_id": "case_house_calm_cat",
                "input_summary": "Спокійні умови для кішки.",
            },
        )

    assert response.status_code == 503
    body = response.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"kind", "message", "retryable", "request_id"}
    assert body["error"]["kind"] == "unavailable"
    assert body["error"]["retryable"] is True
    assert body["error"]["request_id"]
