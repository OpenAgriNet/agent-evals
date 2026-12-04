import logging
from pathlib import Path

from anyio import CapacityLimiter, create_task_group, fail_after
from pydantic import BaseModel, ConfigDict

from evals.framework.dataset.session import Session
from evals.framework.ids import RunId
from evals.framework.record.record import Record, TurnFacts
from evals.framework.record.store import reject_a_used_run_id, save_record
from evals.framework.run.adapter import Adapter, TurnRequest

logger = logging.getLogger(__name__)


class RunSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    max_parallel: int = 4
    ask_timeout_seconds: float = 5


DEFAULT_RUN_SETTINGS = RunSettings()


async def ask_without_raising(
    turn_request: TurnRequest, adapter: Adapter, *, timeout_seconds: float
) -> TurnFacts:
    try:
        with fail_after(timeout_seconds):
            facts = await adapter.ask(turn_request)
            return facts
    except Exception as exc:
        error = type(exc).__name__
        logger.warning(
            "ask failed",
            extra={
                "run_id": turn_request.run_id,
                "session_id": turn_request.session_id,
                "language": turn_request.language,
                "error": error,
            },
        )
        logger.debug("ask failed", exc_info=True)
        return TurnFacts(error=error)


async def run_suite(
    sessions: list[Session],
    adapter: Adapter,
    root: Path,
    run_id: RunId,
    *,
    run_settings: RunSettings = DEFAULT_RUN_SETTINGS,
) -> None:
    reject_a_used_run_id(root, run_id)
    limiter = CapacityLimiter(run_settings.max_parallel)

    async def ask_and_save(turn_request: TurnRequest) -> None:
        async with limiter:
            facts = await ask_without_raising(
                turn_request, adapter, timeout_seconds=run_settings.ask_timeout_seconds
            )
            save_record(root, Record(**turn_request.model_dump(), facts=facts))

    async with create_task_group() as tg:
        for request in build_requests(sessions, run_id):
            # noinspection PyAsyncCall
            tg.start_soon(ask_and_save, request)


def build_requests(sessions: list[Session], run_id: RunId) -> list[TurnRequest]:
    return [
        TurnRequest(
            run_id=run_id, session_id=session.id, language=language, message=message
        )
        for session in sessions
        for language, message in session.ask.items()
    ]
