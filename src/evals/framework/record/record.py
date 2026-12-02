from pydantic import BaseModel, ConfigDict

from evals.framework.ids import LanguageCode, RunId, SessionId


class TurnFacts(BaseModel):
    model_config = ConfigDict(frozen=True)

    reply: str | None = None
    latency_ms: int | None = None


class Record(BaseModel):
    model_config = ConfigDict(frozen=True)

    run: RunId
    session: SessionId
    language: LanguageCode
    message: str
    facts: TurnFacts
