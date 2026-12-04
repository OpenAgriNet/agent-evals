from pathlib import Path

import pytest

from evals.framework.ids import Language, RunId, SessionId
from evals.framework.record.record import Record, TurnFacts
from evals.framework.record.store import read_records, records_folder, save_record

A_RECORD = Record(
    run_id=RunId("r1"),
    session_id=SessionId("s-31"),
    language=Language("en"),
    message="Will it rain today in Pune?",
    facts=TurnFacts(
        reply="Yes, there is a 90% chance of rain in Pune today.",
        latency_ms=190,
    ),
)


def test_a_saved_record_reads_back_the_same(tmp_path: Path):
    save_record(tmp_path, A_RECORD)

    assert read_records(tmp_path, A_RECORD.run_id) == [A_RECORD]


def test_never_overwrites_a_saved_record(tmp_path: Path):
    save_record(tmp_path, A_RECORD)
    changed = A_RECORD.model_copy(update={"message": "Will it rain tomorrow in Pune?"})

    with pytest.raises(FileExistsError):
        save_record(tmp_path, changed)

    assert read_records(tmp_path, A_RECORD.run_id) == [A_RECORD]


def test_reading_an_unknown_run_fails(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="r404"):
        read_records(tmp_path, RunId("r404"))


def test_reading_a_run_with_no_records_fails(tmp_path: Path):
    records_folder(tmp_path, RunId("r1")).mkdir(parents=True)

    with pytest.raises(FileNotFoundError, match="r1"):
        read_records(tmp_path, RunId("r1"))
