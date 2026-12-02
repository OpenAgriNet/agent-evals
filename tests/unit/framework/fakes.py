from evals.framework.record.record import TurnFacts
from evals.framework.run.adapter import TurnRequest


class FakeAdapter:
    """Answers every ask with no reply, and keeps each request it got."""

    def __init__(self) -> None:
        self.requests: list[TurnRequest] = []

    async def ask(self, turn: TurnRequest) -> TurnFacts:
        self.requests.append(turn)
        return TurnFacts()
