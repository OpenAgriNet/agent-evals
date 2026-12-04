"""Sends one ask to the DSS (`POST /v1/turns`, JSON) and keeps its reply."""

import time
import uuid
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

import httpx

from evals.framework.record.record import ReplyKind, TurnFacts
from evals.framework.run.adapter import TurnRequest

DEFAULT_TIMEOUT_SECONDS = 180.0

REPLY_KINDS: Mapping[str, ReplyKind] = {
    "answered": "answer",
    "partially_answered": "partial",
    "no_match": "no_answer",
    "requires_input": "asks_input",
    "rejected": "refusal",
    "unavailable": "unavailable",
}
TEXT_CONTENT_TYPES = frozenset({"text", "refusal"})


class DssAdapter:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self.client = client

    async def ask(self, turn: TurnRequest) -> TurnFacts:
        started = time.perf_counter()
        response = await self.client.post(
            "/v1/turns",
            json=build_turn_body(turn),
            headers={"Accept": "application/json"},
        )
        response.raise_for_status()
        latency_ms = round((time.perf_counter() - started) * 1000)
        return read_turn_facts(response.json(), latency_ms=latency_ms)


def build_dss_client(url: str) -> httpx.AsyncClient:
    return httpx.AsyncClient(base_url=url, timeout=DEFAULT_TIMEOUT_SECONDS)


def build_turn_body(turn: TurnRequest) -> dict[str, Any]:
    return {
        "context": {
            "id": "api.dss.turn",
            "version": "2.0.0",
            "transactionId": str(uuid.uuid4()),
            "messageId": str(uuid.uuid4()),
            "timestamp": datetime.now(tz=UTC).isoformat(),
            # Unique per run, so turns from two runs never share a session.
            "sessionId": f"{turn.run_id}-{turn.language}-{turn.session_id}",
        },
        "message": {
            "userContext": [
                {"type": "identity", "userId": turn.user_id or "anonymous"}
            ],
            "input": [
                {"role": "user", "content": [{"type": "text", "text": turn.message}]}
            ],
            "attributes": {
                "sourceLanguage": turn.language,
                "targetLanguage": turn.language,
                "channel": "web",
            },
        },
    }


def read_turn_facts(body: Mapping[str, Any], *, latency_ms: int) -> TurnFacts:
    """Strict: a reply without `message.outcome.status` raises, so a changed
    DSS API stops the run instead of saving empty records."""

    message = body["message"]
    status = message["outcome"]["status"]
    return TurnFacts(
        reply=join_text(message.get("content", [])),
        latency_ms=latency_ms,
        kind=REPLY_KINDS[status],
    )


def join_text(content: list[Mapping[str, Any]]) -> str:
    return "\n".join(
        item["text"] for item in content if item.get("type") in TEXT_CONTENT_TYPES
    )
