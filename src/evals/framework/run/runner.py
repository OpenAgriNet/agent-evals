from pathlib import Path

from anyio import CapacityLimiter, create_task_group

from evals.framework.dataset.session import Session
from evals.framework.ids import RunId
from evals.framework.record.record import Record
from evals.framework.record.store import save_record
from evals.framework.run.adapter import Adapter, TurnRequest


async def run_suite(
    sessions: list[Session],
    adapter: Adapter,
    root: Path,
    run_id: RunId,
    *,
    max_parallel: int = 4,
) -> None:
    limiter = CapacityLimiter(max_parallel)

    async def ask_and_save(turn_request: TurnRequest) -> None:
        async with limiter:
            facts = await adapter.ask(turn_request)
            save_record(root, Record(**turn_request.model_dump(), facts=facts))

    async with create_task_group() as tg:
        for request in build_requests(sessions, run_id):
            # noinspection PyAsyncCall
            tg.start_soon(ask_and_save, request)


def build_requests(sessions: list[Session], run_id: RunId) -> list[TurnRequest]:
    return [
        TurnRequest(
            run_id=run_id,
            session_id=session.id,
            language=language,
            message=message,
            user_id=session.user_id,
        )
        for session in sessions
        for language, message in session.ask.items()
    ]
