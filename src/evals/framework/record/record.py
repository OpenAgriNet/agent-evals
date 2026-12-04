from typing import Literal

from pydantic import BaseModel, ConfigDict

from evals.framework.ids import Language, RunId, SessionId, UserId

# What the reply did, in words no system owns. Each adapter maps its own
# statuses onto these.
type ReplyKind = Literal[
    "answer", "partial", "no_answer", "asks_input", "refusal", "unavailable"
]


class TurnFacts(BaseModel):
    model_config = ConfigDict(frozen=True)

    reply: str | None = None
    latency_ms: int | None = None
    kind: ReplyKind | None = None


class Record(BaseModel):
    model_config = ConfigDict(frozen=True)

    run_id: RunId
    session_id: SessionId
    language: Language
    message: str
    user_id: UserId | None = None
    facts: TurnFacts
