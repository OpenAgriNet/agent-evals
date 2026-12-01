from collections.abc import Mapping
from typing import NewType

from pydantic import BaseModel, ConfigDict, Field

SessionId = NewType("SessionId", str)
LanguageCode = NewType("LanguageCode", str)


class Check(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    check: str
    value: str


class Session(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: SessionId
    category: str
    tags: list[str] = []
    ask: Mapping[LanguageCode, str]
    checks: list[Check] = Field(min_length=1)
