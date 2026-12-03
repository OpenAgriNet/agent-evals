from collections.abc import Mapping

from pydantic import BaseModel, ConfigDict, Field

from evals.framework.ids import FarmerId, Language, SessionId, UserId

type Ask = Mapping[Language, str]


class Check(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    type: str
    value: str


class Session(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: SessionId
    category: str
    tags: list[str] = []
    user_id: UserId | None = None
    farmer_id: FarmerId | None = None
    ask: Ask
    checks: list[Check] = Field(min_length=1)
