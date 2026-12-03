from typing import Protocol

from pydantic import BaseModel, ConfigDict

from evals.framework.ids import Language, RunId, SessionId, UserId
from evals.framework.record.record import TurnFacts


class TurnRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    run_id: RunId
    session_id: SessionId
    language: Language
    message: str
    user_id: UserId | None = None


class Adapter(Protocol):
    async def ask(self, turn: TurnRequest) -> TurnFacts: ...
