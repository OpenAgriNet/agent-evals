import httpx
import pytest

from evals.adapters.dss.adapter import DssAdapter
from evals.framework.ids import Language, RunId, SessionId, UserId
from evals.framework.run.adapter import TurnRequest

A_TURN = TurnRequest(
    run_id=RunId("r1"),
    session_id=SessionId("s-market-01"),
    language=Language("en"),
    message="What is the price of potato in Mumbai today?",
    user_id=UserId("u-001"),
)

# Shape from the DSS API contract (docs/api-contracts/api-contract.md, §3).
AN_ANSWERED_TURN = {
    "context": {"id": "api.dss.turn", "sessionId": "r1-en-s-market-01"},
    "message": {
        "outcome": {"status": "answered", "cause": None, "confidence": 90},
        "content": [
            {"type": "text", "text": "Potato is ₹3,679 a quintal at Mumbai APMC."},
            {"type": "refusal", "text": "I cannot help with gold prices."},
        ],
    },
}


def adapter_replying(body: dict, sent: list[httpx.Request]) -> DssAdapter:
    def reply(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(200, json=body)

    client = httpx.AsyncClient(
        base_url="http://dss", transport=httpx.MockTransport(reply)
    )
    return DssAdapter(client)


@pytest.mark.anyio
async def test_keeps_the_reply_text_and_its_kind():
    facts = await adapter_replying(AN_ANSWERED_TURN, []).ask(A_TURN)

    assert facts.kind == "answer"
    assert facts.reply is not None
    assert "₹3,679" in facts.reply
    assert "gold" in facts.reply


@pytest.mark.anyio
async def test_sends_the_ask_with_our_session_and_user():
    sent: list[httpx.Request] = []

    await adapter_replying(AN_ANSWERED_TURN, sent).ask(A_TURN)

    body = httpx.Response(200, content=sent[0].content).json()
    assert body["context"]["sessionId"] == "r1-en-s-market-01"
    assert body["message"]["userContext"][0]["userId"] == "u-001"
    assert body["message"]["attributes"]["targetLanguage"] == "en"


@pytest.mark.anyio
async def test_rejects_a_reply_it_does_not_understand():
    with pytest.raises(KeyError, match="outcome"):
        await adapter_replying({"message": {}}, []).ask(A_TURN)
