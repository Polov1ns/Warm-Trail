import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.settings import Settings


_lock = threading.Lock()


def new_request_id() -> str:
    return str(uuid.uuid4())


def log_event(settings: Settings, request_id: str, layer: str, event: str, **fields: Any) -> None:
    if layer not in {"controller", "service", "orchestration", "gateway", "storage"}:
        raise ValueError(f"Невідомий шар телеметрії: {layer}")
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "request_id": request_id,
        "layer": layer,
        "event": event,
        **fields,
    }
    log_path = Path(settings.log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with _lock:
        with log_path.open("a", encoding="utf-8") as log_file:
            log_file.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")
