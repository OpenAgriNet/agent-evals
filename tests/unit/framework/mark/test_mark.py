from pathlib import Path

import pytest

from evals.framework.dataset.session import Check, Session
from evals.framework.ids import Language, RunId, SessionId
from evals.framework.mark.grader import Grade
from evals.framework.mark.mark import mark
from evals.framework.mark.metrics import MetricDefinition
from evals.framework.record.record import Record, TurnFacts
from evals.framework.record.store import save_record
from tests.unit.framework.fakes import FakeGrader

MANDI_SESSION = Session(
    id=SessionId("s-31"),
    category="mandi",
    ask={Language("en"): "What is the price of wheat in Rajkot today?"},
    checks=[Check(type="contains", value="2100")],
)
MANDI_SESSION_WITH_JUDGE_CHECK = MANDI_SESSION.model_copy(
    update={"checks": [Check(type="judge", value="names the mandi")]}
)

A_RECORD = Record(
    run_id=RunId("r1"),
    session_id=SessionId("s-31"),
    language=Language("en"),
    message="What is the price of wheat in Rajkot today?",
    facts=TurnFacts(
        reply="2100 per quintal in Rajkot Mandi today",
        latency_ms=190,
    ),
)


ACCURACY = MetricDefinition(
    name="accuracy",
    scale=(1, 4),
    pass_line=3,
    rubric="Score 4: answers every part of the question.",
)


@pytest.mark.anyio
async def test_mark_able_to_run_deterministic_check(tmp_path: Path) -> None:
    save_record(tmp_path, A_RECORD)

    scores = await mark([MANDI_SESSION], tmp_path, A_RECORD.run_id, grader=FakeGrader())

    assert scores[0].label == "pass"


@pytest.mark.anyio
async def test_rejects_an_unknown_check_name(tmp_path: Path) -> None:
    save_record(tmp_path, A_RECORD)
    misspelt = MANDI_SESSION.model_copy(
        update={"checks": [Check(type="contian", value="2100")]}
    )

    with pytest.raises(ValueError, match="contian"):
        await mark([misspelt], tmp_path, A_RECORD.run_id, grader=FakeGrader())


@pytest.mark.anyio
async def test_contains_is_not_available_without_a_reply(tmp_path: Path) -> None:
    a_record_with_no_reply = A_RECORD.model_copy(update={"facts": TurnFacts()})
    save_record(tmp_path, a_record_with_no_reply)

    scores = await mark(
        [MANDI_SESSION], tmp_path, a_record_with_no_reply.run_id, grader=FakeGrader()
    )

    assert scores[0].label == "not_available"


@pytest.mark.anyio
async def test_skips_a_record_whose_session_left_the_dataset(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    save_record(tmp_path, A_RECORD)
    save_record(tmp_path, A_RECORD.model_copy(update={"session_id": SessionId("s-32")}))

    scores = await mark([MANDI_SESSION], tmp_path, A_RECORD.run_id, grader=FakeGrader())

    assert [(score.session_id, score.label) for score in scores] == [("s-31", "pass")]
    (warning,) = caplog.records
    assert warning.levelname == "WARNING"
    assert vars(warning)["session_ids"] == ["s-32"]


@pytest.mark.anyio
async def test_mark_able_to_run_judge_check(tmp_path: Path) -> None:
    save_record(tmp_path, A_RECORD)
    grade = Grade(score=1, reason="names the mandi")
    grader = FakeGrader(grade)

    scores = await mark(
        [MANDI_SESSION_WITH_JUDGE_CHECK], tmp_path, A_RECORD.run_id, grader=grader
    )

    assert scores[0].label == "pass"
    (prompt,) = grader.prompts
    assert "2100 per quintal" in prompt
    assert "names the mandi" in prompt


@pytest.mark.anyio
async def test_judge_is_not_asked_without_a_reply(tmp_path: Path) -> None:
    a_record_with_no_reply = A_RECORD.model_copy(update={"facts": TurnFacts()})
    save_record(tmp_path, a_record_with_no_reply)
    grader = FakeGrader()

    scores = await mark(
        [MANDI_SESSION_WITH_JUDGE_CHECK],
        tmp_path,
        a_record_with_no_reply.run_id,
        grader=grader,
    )

    assert scores[0].label == "not_available"
    assert grader.prompts == []


@pytest.mark.anyio
async def test_scores_every_record_on_the_chosen_metrics(tmp_path: Path) -> None:
    save_record(tmp_path, A_RECORD)
    grader = FakeGrader(Grade(score=3, reason="misses the date"))

    scores = await mark(
        [MANDI_SESSION],
        tmp_path,
        A_RECORD.run_id,
        grader=grader,
        metric_definitions=[ACCURACY],
    )

    (accuracy_score,) = [score for score in scores if score.metric == "accuracy"]
    assert accuracy_score.score == 3
    assert accuracy_score.label == "pass"
    (prompt,) = grader.prompts
    assert "Score 4: answers every part of the question." in prompt
    assert "What is the price of wheat in Rajkot today?" in prompt
    assert "2100 per quintal" in prompt


@pytest.mark.anyio
async def test_reject_grade_score_outside_of_scale(tmp_path: Path) -> None:
    save_record(tmp_path, A_RECORD)

    grader = FakeGrader(Grade(score=7, reason="misses the date"))

    with pytest.raises(ValueError, match=r"accuracy.*7"):
        await mark(
            [MANDI_SESSION],
            tmp_path,
            A_RECORD.run_id,
            grader=grader,
            metric_definitions=[ACCURACY],
        )
