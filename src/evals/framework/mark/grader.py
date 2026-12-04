from typing import Protocol

from pydantic import BaseModel, ConfigDict


class Grade(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    score: int
    reason: str


class Grader(Protocol):
    async def __call__(self, prompt: str) -> Grade: ...
