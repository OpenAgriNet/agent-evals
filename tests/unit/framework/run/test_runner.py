from pathlib import Path

import pytest

from evals.framework.dataset.session import Check, Session
from evals.framework.ids import LanguageCode, RunId, SessionId
from evals.framework.run.runner import run_suite
from tests.unit.framework.fakes import FakeAdapter

MANDI_SESSION = Session(
    id=SessionId("s-31"),
    category="mandi",
    ask={
        LanguageCode("en"): "What is the price of wheat in Rajkot today?",
        LanguageCode("hi"): "आज राजकोट में गेहूं का भाव क्या है?",
    },
    checks=[Check(check="contains", value="2100")],
)


@pytest.mark.anyio
async def test_asks_once_per_session_and_language(tmp_path: Path):
    adapter = FakeAdapter()

    await run_suite([MANDI_SESSION], adapter, tmp_path, RunId("r1"))

    asked = {(request.session, request.language) for request in adapter.requests}
    assert asked == {("s-31", "en"), ("s-31", "hi")}
    assert len(adapter.requests) == 2
