from collections.abc import Mapping

from pydantic import BaseModel, ConfigDict, Field

from evals.framework.ids import LanguageCode, SessionId

type Ask = Mapping[LanguageCode, str]


class Check(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    check: str
    value: str


class Session(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: SessionId
    category: str
    tags: list[str] = []
    ask: Ask
    checks: list[Check] = Field(min_length=1)
