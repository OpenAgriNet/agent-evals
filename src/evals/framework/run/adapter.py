from typing import Protocol

from pydantic import BaseModel, ConfigDict

from evals.framework.ids import Language, RunId, SessionId
from evals.framework.record.record import TurnFacts


class TurnRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    run_id: RunId
    session_id: SessionId
    language: Language
    message: str


class Adapter(Protocol):
    """Returns an error it understands in TurnFacts, or raises. The runner
    records either."""

    async def ask(self, turn: TurnRequest) -> TurnFacts: ...
