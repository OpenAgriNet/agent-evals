from pathlib import Path

import pytest

from evals.framework.dataset.session import Check, Session
from evals.framework.ids import Language, RunId, SessionId
from evals.framework.mark.mark import mark
from evals.framework.record.record import Record, TurnFacts
from evals.framework.record.store import save_record

MANDI_SESSION = Session(
    id=SessionId("s-31"),
    category="mandi",
    ask={Language("en"): "What is the price of wheat in Rajkot today?"},
    checks=[Check(type="contains", value="2100")],
)

A_RECORD = Record(
    run_id=RunId("r1"),
    session_id=SessionId("s-31"),
    language=Language("en"),
    message="What is the price of wheat in Rajkot today?",
    facts=TurnFacts(
        reply="2100 per quintal",
        latency_ms=190,
    ),
)


def test_mark_able_to_run_deterministic_check(tmp_path: Path) -> None:
    save_record(tmp_path, A_RECORD)

    scores = mark([MANDI_SESSION], tmp_path, A_RECORD.run_id)

    assert scores[0].label == "pass"


def test_rejects_an_unknown_check_name(tmp_path: Path) -> None:
    save_record(tmp_path, A_RECORD)
    misspelt = MANDI_SESSION.model_copy(
        update={"checks": [Check(type="contian", value="2100")]}
    )

    with pytest.raises(ValueError, match="contian"):
        mark([misspelt], tmp_path, A_RECORD.run_id)


def test_contains_is_not_available_without_a_reply(tmp_path: Path) -> None:
    a_record_with_no_reply = A_RECORD.model_copy(update={"facts": TurnFacts()})
    save_record(tmp_path, a_record_with_no_reply)

    scores = mark([MANDI_SESSION], tmp_path, a_record_with_no_reply.run_id)

    assert scores[0].label == "not_available"


def test_skips_a_record_whose_session_left_the_dataset(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    save_record(tmp_path, A_RECORD)
    save_record(tmp_path, A_RECORD.model_copy(update={"session_id": SessionId("s-32")}))

    scores = mark([MANDI_SESSION], tmp_path, A_RECORD.run_id)

    assert [(score.session_id, score.label) for score in scores] == [("s-31", "pass")]
    (warning,) = caplog.records
    assert warning.levelname == "WARNING"
    assert vars(warning)["session_ids"] == ["s-32"]
