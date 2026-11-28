import argparse
import json
import re
import tempfile
import time
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

from app.providers.base import ProviderError
from app.schemas import PrototypeInput
from app.service import PrototypeService
from app.settings import load_settings
from app.storage import PrototypeStorage


_LABEL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")
_ALTERNATIVE_VERDICTS = {"conditional", "incompatible", "insufficient_data"}


def _matches(expected: str, actual: str) -> bool:
    if expected == "needs_review_or_alternative":
        return actual in _ALTERNATIVE_VERDICTS
    return expected == actual


def run_evaluation(
    cases_path: Path,
    output_path: Path,
    label: str,
    repetitions: int,
    allow_live: bool = False,
) -> dict:
    settings = load_settings()
    if (
        settings.llm_provider == "openai_compat"
        or settings.llm_provider == "recorded" and settings.record_mode != "replay"
    ) and not allow_live:
        raise ValueError("Живий провайдер вимагає явного прапорця --allow-live.")
    if not _LABEL.fullmatch(label):
        raise ValueError("Мітка має містити лише латинські літери, цифри, крапку, дефіс або підкреслення.")
    if repetitions < 1 or repetitions > 10:
        raise ValueError("Кількість повторів має бути в межах 1..10.")

    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    if not isinstance(cases, list) or not cases:
        raise ValueError("Файл прикладів має містити непорожній JSON-масив.")
    results: list[dict] = []
    with tempfile.TemporaryDirectory(prefix="warm-trail-eval-") as temp_dir:
        run_settings = replace(
            settings,
            db_path=str(Path(temp_dir) / "runs.db"),
            log_file=str(Path(temp_dir) / "run.log"),
        )
        storage = PrototypeStorage(run_settings)
        storage.initialize()
        service = PrototypeService(run_settings, storage)
        try:
            for case in cases:
                for repetition in range(1, repetitions + 1):
                    started = time.monotonic()
                    try:
                        record = service.run_evaluation(
                            PrototypeInput(
                                case_id=case["id"],
                                input_summary=case["input_summary"],
                            )
                        )
                        verdict = record.result.evaluation.compatibility_verdict
                        results.append({
                            "case_id": case["id"],
                            "kind": case["kind"],
                            "repetition": repetition,
                            "expected_decision": case["expected_decision"],
                            "actual_verdict": verdict,
                            "passed": _matches(case["expected_decision"], verdict),
                            "elapsed_ms": round((time.monotonic() - started) * 1000),
                        })
                    except ProviderError as exc:
                        results.append({
                            "case_id": case["id"],
                            "kind": case["kind"],
                            "repetition": repetition,
                            "expected_decision": case["expected_decision"],
                            "error_kind": exc.kind,
                            "passed": False,
                            "elapsed_ms": round((time.monotonic() - started) * 1000),
                        })
        finally:
            storage.close()

    by_kind: dict[str, dict[str, int]] = {}
    for result in results:
        summary = by_kind.setdefault(result["kind"], {"total": 0, "passed": 0})
        summary["total"] += 1
        summary["passed"] += int(result["passed"])
    report = {
        "label": label,
        "target": "compatibility",
        "provider": settings.llm_provider,
        "model": settings.llm_model,
        "template_version": "v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "repetitions": repetitions,
        "live_calls_allowed": allow_live,
        "summary": {
            "total": len(results),
            "passed": sum(int(result["passed"]) for result in results),
            "by_kind": by_kind,
        },
        "results": results,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Прогін сценарію оцінки сумісності без HTTP.")
    parser.add_argument("--target", choices=["compatibility"], default="compatibility")
    parser.add_argument("--cases", type=Path, default=Path("eval/cases.json"))
    parser.add_argument("--k", type=int, default=1, dest="repetitions")
    parser.add_argument("--label", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--allow-live", action="store_true")
    arguments = parser.parse_args()
    report = run_evaluation(
        arguments.cases,
        arguments.out,
        arguments.label,
        arguments.repetitions,
        arguments.allow_live,
    )
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
