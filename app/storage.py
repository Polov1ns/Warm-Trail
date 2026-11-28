import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.schemas import PrototypeResult, PrototypeRunRecord
from app.settings import Settings
from app.telemetry import log_event


class PrototypeStorage:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.db_path = settings.db_path
        self._memory_uri = None
        self._memory_anchor = None
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        else:
            self._memory_uri = f"file:prototype_{uuid.uuid4().hex}?mode=memory&cache=shared"
            self._memory_anchor = sqlite3.connect(
                self._memory_uri,
                timeout=self.settings.llm_timeout_s,
                uri=True,
                check_same_thread=False,
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(
            self._memory_uri or self.db_path,
            timeout=self.settings.llm_timeout_s,
            uri=self._memory_uri is not None,
        )
        connection.row_factory = sqlite3.Row
        return connection

    def close(self) -> None:
        if self._memory_anchor is not None:
            self._memory_anchor.close()
            self._memory_anchor = None

    def initialize(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS prototype_runs (
                    request_id TEXT PRIMARY KEY,
                    case_id TEXT,
                    input_summary TEXT NOT NULL,
                    result_json TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    model TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )

    def check_health(self) -> bool:
        try:
            with self._connect() as connection:
                connection.execute("SELECT 1").fetchone()
            return True
        except sqlite3.Error:
            return False

    def save(
        self,
        request_id: str,
        case_id: str | None,
        input_summary: str,
        result: PrototypeResult,
    ) -> PrototypeRunRecord:
        created_at = datetime.now(timezone.utc)
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO prototype_runs
                    (request_id, case_id, input_summary, result_json, provider, model, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    request_id,
                    case_id,
                    input_summary,
                    result.model_dump_json(),
                    self.settings.llm_provider,
                    self.settings.llm_model,
                    created_at.isoformat(),
                ),
            )
        log_event(self.settings, request_id, "storage", "run_saved")
        return PrototypeRunRecord(
            request_id=request_id,
            case_id=case_id,
            input_summary=input_summary,
            result=result,
            provider=self.settings.llm_provider,
            model=self.settings.llm_model,
            created_at=created_at,
        )

    def find_by_request_id(self, request_id: str) -> PrototypeRunRecord | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM prototype_runs WHERE request_id = ?",
                (request_id,),
            ).fetchone()
        if row is None:
            return None
        return PrototypeRunRecord(
            request_id=row["request_id"],
            case_id=row["case_id"],
            input_summary=row["input_summary"],
            result=PrototypeResult.model_validate(json.loads(row["result_json"])),
            provider=row["provider"],
            model=row["model"],
            created_at=datetime.fromisoformat(row["created_at"]),
        )
