from pathlib import Path

from evals.framework.ids import RunId
from evals.framework.record.record import Record


def save_record(root: Path, record: Record) -> None:
    file = record_file(root, record)
    file.parent.mkdir(parents=True, exist_ok=True)
    with file.open("x", encoding="utf-8") as f:
        f.write(record.model_dump_json())


def reject_a_used_run_id(root: Path, run_id: RunId) -> None:
    if records_folder(root, run_id).exists():
        raise FileExistsError(
            f"Run {run_id} already exists in {root}. Use a new run id."
        )


def read_records(root: Path, run_id: RunId) -> list[Record]:
    files = sorted(records_folder(root, run_id).glob("*.json"))
    if not files:
        raise FileNotFoundError(f"{run_id} does not have record files")

    return [
        Record.model_validate_json(file.read_text(encoding="utf-8")) for file in files
    ]


def record_file(root: Path, record: Record) -> Path:
    return (
        records_folder(root, record.run_id)
        / f"{record.session_id}.{record.language}.json"
    )


def records_folder(root: Path, run_id: RunId) -> Path:
    return root / run_id / "records"
