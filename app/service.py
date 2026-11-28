from app.gateway import ProviderGateway
from app.orchestration import PrototypeOrchestrator
from app.schemas import PrototypeInput, PrototypeResult, PrototypeRunRecord
from app.settings import Settings
from app.storage import PrototypeStorage
from app.telemetry import log_event, new_request_id


class PrototypeService:
    def __init__(self, settings: Settings, storage: PrototypeStorage):
        self.settings = settings
        self.storage = storage
        gateway = ProviderGateway(settings)
        gateway.bind_storage(storage)
        self.orchestrator = PrototypeOrchestrator(settings, gateway, storage)

    def run_evaluation(
        self,
        payload: PrototypeInput,
        request_id: str | None = None,
    ) -> PrototypeRunRecord:
        request_id = request_id or new_request_id()
        log_event(self.settings, request_id, "service", "evaluation_started")
        evaluation = self.orchestrator.evaluate(payload, request_id)
        result = PrototypeResult(request_id=request_id, evaluation=evaluation)
        record = self.storage.save(request_id, payload.case_id, payload.input_summary, result)
        log_event(self.settings, request_id, "service", "evaluation_completed")
        return record
