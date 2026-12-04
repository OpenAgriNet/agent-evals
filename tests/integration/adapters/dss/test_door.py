from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest

from evals.adapters.dss.door.app import build_door

MOCKDATA = Path(__file__).parents[4] / "mockdata"
MANDI_CONTEXT = "https://x/schema/MandiPrice/v0.1/context.jsonld#openagrinet:MandiPrice"


@pytest.fixture
async def door() -> AsyncIterator[httpx.AsyncClient]:
    app = build_door(MOCKDATA, timeout_seconds=0.01)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://door") as client:
        yield client


def a_select(attributes: dict) -> dict:
    resource = {"id": "r", "resourceAttributes": attributes}
    return {
        "context": {"transactionId": "t-1"},
        "message": {"contract": {"commitments": [{"resources": [resource]}]}},
    }


def a_mandi_select(crop_code: str, market: str) -> dict:
    return a_select(
        {
            "@type": "openagrinet:MandiPrice",
            "supportedCommodities": [{"code": crop_code}],
            "market": {"marketCode": market},
        }
    )


def answers_of(reply: httpx.Response) -> list[dict]:
    commitments = reply.json()["message"]["contract"]["commitments"]
    return [r["resourceAttributes"] for c in commitments for r in c["resources"]]


@pytest.mark.anyio
async def test_offers_the_markets_the_facts_cover(door: httpx.AsyncClient):
    body = {"context": {"schemaContext": [MANDI_CONTEXT]}, "message": {}}

    reply = await door.post("/discover", json=body)

    resources = reply.json()["message"]["catalogs"][0]["resources"]
    markets = {r["resourceAttributes"]["market"]["marketCode"] for r in resources}
    assert {"mumbai", "kochi", "lasalgaon"} <= markets


@pytest.mark.anyio
async def test_answers_a_price_from_the_facts(door: httpx.AsyncClient):
    reply = await door.post("/select", json=a_mandi_select("24", "mumbai"))

    (answer,) = answers_of(reply)
    assert answer["prices"]["modal"] == 3679
    assert answer["market"]["marketName"] == "Mumbai APMC"


@pytest.mark.anyio
async def test_keeps_which_row_served_each_call(door: httpx.AsyncClient):
    await door.post("/select", json=a_mandi_select("24", "mumbai"))

    calls = (await door.get("/_door/calls", params={"transaction_id": "t-1"})).json()

    assert [call["row_id"] for call in calls] == ["market-01"]


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("crop_code", "market", "status"),
    [("19", "mumbai", 503), ("4", "akola", 504), ("17", "kozhikode", 200)],
)
async def test_answers_an_error_row_with_the_network_error(
    door: httpx.AsyncClient, crop_code: str, market: str, status: int
):
    reply = await door.post("/select", json=a_mandi_select(crop_code, market))

    assert reply.status_code == status


@pytest.mark.anyio
async def test_finds_the_weather_district_from_a_point(door: httpx.AsyncClient):
    nashik = {"geo": {"type": "Point", "coordinates": [73.79, 20.0]}}
    body = a_select({"@type": "openagrinet:WeatherObservation", "location": nashik})

    (answer,) = answers_of(await door.post("/select", json=body))

    rain = next(p for p in answer["parameters"] if p["parameter"] == "Rainfall")
    assert rain["values"]["sum"] == 12.5


@pytest.mark.anyio
async def test_finds_crop_advice_by_the_words_in_the_topic(door: httpx.AsyncClient):
    body = a_select(
        {
            "@type": "openagrinet:KnowledgeAdvisory",
            "subjectCategories": ["Crop"],
            "topics": ["Pink bollworm control in cotton"],
        }
    )

    (answer,) = answers_of(await door.post("/select", json=body))

    assert "pheromone" in answer["recommendations"][0]["message"]


@pytest.mark.anyio
async def test_offers_scheme_advice_to_a_discover_by_category(door: httpx.AsyncClient):
    expression = '$.catalogs[*].resources[*] ? (@.subjectCategories[*] == "Scheme")'
    body = {"context": {}, "message": {"filters": {"expression": expression}}}

    reply = await door.post("/discover", json=body)

    (catalog,) = reply.json()["message"]["catalogs"]
    assert catalog["resources"][0]["resourceAttributes"]["subjectCategories"] == [
        "Scheme"
    ]


def a_pm_kisan_filing(otp: str) -> dict:
    channel = {
        "scheme": {"code": "PM-KISAN"},
        "enrolmentId": "KL2210000980",
        "challenge": {"response": {"method": "OTP", "value": otp}},
    }
    return {"context": {}, "message": {"support": {"channels": [channel]}}}


@pytest.mark.anyio
async def test_files_a_grievance_with_its_fixed_ticket(door: httpx.AsyncClient):
    reply = await door.post("/support", json=a_pm_kisan_filing("1111"))

    case = reply.json()["message"]["support"]["channels"][0]["case"]
    assert case["ticketNo"] == "GRV-1001"


@pytest.mark.anyio
async def test_refuses_a_grievance_with_a_wrong_otp(door: httpx.AsyncClient):
    reply = await door.post("/support", json=a_pm_kisan_filing("4321"))

    assert reply.status_code == 400
    assert reply.json()["error"] == "wrong_otp"
