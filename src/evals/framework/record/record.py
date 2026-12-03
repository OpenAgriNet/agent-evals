from pydantic import BaseModel, ConfigDict

from evals.framework.ids import Language, RunId, SessionId


class TurnFacts(BaseModel):
    model_config = ConfigDict(frozen=True)

    reply: str | None = None
    latency_ms: int | None = None
    error: str | None = None


class Record(BaseModel):
    model_config = ConfigDict(frozen=True)

    run_id: RunId
    session_id: SessionId
    language: Language
    message: str
    facts: TurnFacts
