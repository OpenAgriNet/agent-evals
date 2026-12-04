from collections.abc import Mapping

import anyio

from evals.framework.record.record import TurnFacts
from evals.framework.run.adapter import TurnRequest


class FakeAdapter:
    """Answers each message from `replies`, with no reply when it has none.
    Keeps each request it got."""

    def __init__(self, replies: Mapping[str, TurnFacts] | None = None) -> None:
        self.replies = replies or {}
        self.requests: list[TurnRequest] = []

    async def ask(self, turn: TurnRequest) -> TurnFacts:
        self.requests.append(turn)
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
