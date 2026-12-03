from typing import Protocol

from pydantic import BaseModel, ConfigDict


class Verdict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    is_met: bool
    reason: str


class Judge(Protocol):
    async def __call__(self, prompt: str) -> Verdict: ...
