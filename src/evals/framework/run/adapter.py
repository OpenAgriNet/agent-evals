from typing import Protocol

from pydantic import BaseModel, ConfigDict

from evals.framework.ids import LanguageCode, RunId, SessionId
from evals.framework.record.record import TurnFacts


class TurnRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    run: RunId
    session: SessionId
    language: LanguageCode
    message: str


class Adapter(Protocol):
    async def ask(self, turn: TurnRequest) -> TurnFacts: ...
