from pathlib import Path

from evals.framework.dataset.session import Session
from evals.framework.ids import RunId
from evals.framework.run.adapter import Adapter, TurnRequest


async def run_suite(
    sessions: list[Session], adapter: Adapter, root: Path, run_id: RunId
) -> None:
    for session in sessions:
        for language, message in session.ask.items():
            await adapter.ask(
                TurnRequest(
                    session=session.id, run=run_id, language=language, message=message
                )
            )
