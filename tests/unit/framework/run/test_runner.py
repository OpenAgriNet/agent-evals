from pathlib import Path

import pytest

from evals.framework.dataset.session import Check, Session
from evals.framework.ids import Language, RunId, SessionId
from evals.framework.record.record import TurnFacts
from evals.framework.record.store import read_records
from evals.framework.run.runner import RunSettings, run_suite
from tests.unit.framework.fakes import FakeAdapter, SlowFakeAdapter

MANDI_SESSION = Session(
    id=SessionId("s-31"),
    category="mandi",
    ask={
        Language("en"): "What is the price of wheat in Rajkot today?",
        Language("hi"): "आज राजकोट में गेहूं का भाव क्या है?",
    },
    checks=[Check(type="contains", value="2100")],
)


@pytest.mark.anyio
async def test_asks_once_per_session_and_language(tmp_path: Path):
    adapter = FakeAdapter()

    await run_suite([MANDI_SESSION], adapter, tmp_path, RunId("r1"))

    asked = {(request.session_id, request.language) for request in adapter.requests}
    assert asked == {("s-31", "en"), ("s-31", "hi")}
    assert len(adapter.requests) == 2


@pytest.mark.anyio
async def test_saves_one_record_per_ask(tmp_path: Path) -> None:
    adapter = FakeAdapter(
        replies={
            "What is the price of wheat in Rajkot today?": TurnFacts(
                reply="₹2100 per quintal", latency_ms=200
            ),
            "आज राजकोट में गेहूं का भाव क्या है?": TurnFacts(
                reply="₹2100 प्रति क्विंटल", latency_ms=240
            ),
        }
    )

    await run_suite([MANDI_SESSION], adapter, tmp_path, RunId("r1"))

    records = list(read_records(tmp_path, RunId("r1")))
    assert len(records) == 2
    replies = {record.language: record.facts.reply for record in records}
    assert replies == {"en": "₹2100 per quintal", "hi": "₹2100 प्रति क्विंटल"}


@pytest.mark.anyio
async def test_asks_at_most_max_parallel_at_once(tmp_path: Path):
    adapter = SlowFakeAdapter()
    sessions = [
        MANDI_SESSION,
        MANDI_SESSION.model_copy(update={"id": SessionId("s-32")}),
    ]

    await run_suite(
        sessions,
        adapter,
        tmp_path,
        RunId("r1"),
        run_settings=RunSettings(max_parallel=2),
    )

    assert adapter.peak_in_flight == 2


@pytest.mark.anyio
async def test_records_a_failed_ask_and_carries_on(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    adapter = FakeAdapter(
        replies={
            "What is the price of wheat in Rajkot today?": TurnFacts(
                reply="₹2100 per quintal"
            ),
        },
        failing_messages=frozenset({"आज राजकोट में गेहूं का भाव क्या है?"}),
    )

    await run_suite([MANDI_SESSION], adapter, tmp_path, RunId("r1"))

    records = read_records(tmp_path, RunId("r1"))
    assert {
        record.language: (record.facts.reply, record.facts.error) for record in records
    } == {
        "en": ("₹2100 per quintal", None),
        "hi": (None, "RuntimeError"),
    }
    (warning,) = [log for log in caplog.records if log.levelname == "WARNING"]
    assert vars(warning)["error"] == "RuntimeError"
    assert vars(warning)["language"] == "hi"


@pytest.mark.anyio
async def test_times_out_a_hung_ask_and_carries_on(tmp_path: Path) -> None:
    adapter = FakeAdapter(
        replies={
            "What is the price of wheat in Rajkot today?": TurnFacts(
                reply="₹2100 per quintal"
            ),
        },
        hanging_messages=frozenset({"आज राजकोट में गेहूं का भाव क्या है?"}),
    )

    await run_suite(
        [MANDI_SESSION],
        adapter,
        tmp_path,
        RunId("r1"),
        run_settings=RunSettings(ask_timeout_seconds=0.01),
    )

    records = read_records(tmp_path, RunId("r1"))
    assert {
        record.language: (record.facts.reply, record.facts.error) for record in records
    } == {
        "en": ("₹2100 per quintal", None),
        "hi": (None, "TimeoutError"),
    }


@pytest.mark.anyio
async def test_refuses_a_run_id_that_already_has_records(tmp_path: Path) -> None:
    adapter = FakeAdapter()
    await run_suite([MANDI_SESSION], adapter, tmp_path, RunId("r1"))

    second_adapter = FakeAdapter()
    with pytest.raises(FileExistsError, match="already exists"):
        await run_suite([MANDI_SESSION], second_adapter, tmp_path, RunId("r1"))

    assert second_adapter.requests == []
