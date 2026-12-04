from collections.abc import Mapping

import anyio

from evals.framework.mark.grader import Grade
from evals.framework.mark.judge import Verdict
from evals.framework.record.record import TurnFacts
from evals.framework.run.adapter import TurnRequest


class FakeAdapter:
    """Answers each message from `replies`, with no reply when it has none.
    Raises for each message in `failing_messages`. Takes far longer than any
    test timeout for each one in `hanging_messages`. Keeps each request it got."""

    def __init__(
        self,
        replies: Mapping[str, TurnFacts] | None = None,
        failing_messages: frozenset[str] = frozenset(),
        hanging_messages: frozenset[str] = frozenset(),
    ) -> None:
        self.replies = replies or {}
        self.failing_messages = failing_messages
        self.hanging_messages = hanging_messages
        self.requests: list[TurnRequest] = []

    async def ask(self, turn: TurnRequest) -> TurnFacts:
        self.requests.append(turn)
        if turn.message in self.failing_messages:
            raise RuntimeError("the system broke")
        if turn.message in self.hanging_messages:
            await anyio.sleep(1)
        return self.replies.get(turn.message, TurnFacts())


class SlowFakeAdapter(FakeAdapter):
    """Takes a moment per ask, and tracks the most asks in flight at once."""

    def __init__(self) -> None:
        super().__init__()
        self.in_flight = 0
        self.peak_in_flight = 0

    async def ask(self, turn: TurnRequest) -> TurnFacts:
        self.in_flight += 1
        self.peak_in_flight = max(self.peak_in_flight, self.in_flight)
        await anyio.sleep(0.01)
        self.in_flight -= 1
        return await super().ask(turn)


A_MET_VERDICT = Verdict(is_met=True, reason="criterion met")


class FakeJudge:
    """Gives the same verdict every time. Keeps each prompt it got."""

    def __init__(self, verdict: Verdict = A_MET_VERDICT) -> None:
        self.verdict = verdict
        self.prompts: list[str] = []

    async def __call__(self, prompt: str) -> Verdict:
        self.prompts.append(prompt)
        return self.verdict


A_PASS_GRADE = Grade(score=1, reason="pass")


class FakeGrader:
    def __init__(self, grade: Grade = A_PASS_GRADE) -> None:
        self.grade = grade
        self.prompts: list[str] = []

    async def __call__(self, prompt: str) -> Grade:
        self.prompts.append(prompt)
        return self.grade
