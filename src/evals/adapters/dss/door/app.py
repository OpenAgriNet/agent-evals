"""The DSS door: a stand-in for the provider network the DSS calls.

It serves the rows in `mockdata/`, in the network's format, on the same
routes as the DSS repo's mock network. Each row's `error` becomes the reply a
real network sends for it. Every call is kept, so a run can see which rows a
turn was served.

    MOCKDATA_DIR=mockdata uv run uvicorn --factory \
        evals.adapters.dss.door.app:build_door_from_env --port 8078
"""

import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import anyio
import yaml
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from evals.adapters.dss.door import grievance
from evals.adapters.dss.door.answers import (
    FactsToAttributes,
    advisory_answer,
    facility_answer,
    market_answer,
    scheme_answer,
    weather_answer,
)
from evals.adapters.dss.door.asked import (
    facility_ask,
    find_row_by_words,
    market_ask,
    requested_category,
    requested_types,
    selected_attributes,
    weather_ask,
)
from evals.adapters.dss.door.catalogs import build_catalogs, keep_category
from evals.adapters.dss.door.state import Body, Door, keep_call, today
from evals.framework.mockdata.mockdata import (
    MockRow,
    find_row,
    load_mockdata,
    resolve_dates,
)

DEFAULT_TIMEOUT_SECONDS = 10.0


@dataclass(frozen=True)
class Found:
    row: MockRow | None
    asked: Mapping[str, Any]
    to_attributes: FactsToAttributes


def build_door(
    mockdata_dir: Path, *, timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS
) -> FastAPI:
    door = Door(
        mockdata=load_mockdata(mockdata_dir),
        places=read_yaml(mockdata_dir / "places.yaml"),
        farmers=read_yaml(mockdata_dir / "farmers.yaml"),
        timeout_seconds=timeout_seconds,
        calls=[],
    )
    catalogs = build_catalogs(door.mockdata)
    app = FastAPI(title="DSS door (agent-evals)")

    @app.post("/discover")
    async def discover(request: Request) -> Body:
        body = await request.json()
        wanted = requested_types(body) or [requested_category(body) or ""]
        found = [c for name in wanted for c in catalogs.get(name, [])]
        keep_call(door, "discover", body, row=None)
        return {
            "context": echo(body, "on_discover"),
            "message": {"catalogs": keep_category(found, requested_category(body))},
        }

    @app.post("/select")
    async def select(request: Request) -> Any:
        body = await request.json()
        found = find_selected(door, body)
        keep_call(door, "select", body, row=found.row)
        return await reply_to_select(door, body, found)

    @app.get("/_door/calls")
    async def served_calls(transaction_id: str | None = None) -> list[Body]:
        return [
            call
            for call in door.calls
            if transaction_id is None or call["transaction_id"] == transaction_id
        ]

    grievance.add_routes(app, door)
    return app


def build_door_from_env() -> FastAPI:
    return build_door(
        Path(os.environ.get("MOCKDATA_DIR", "mockdata")),
        timeout_seconds=float(
            os.environ.get("DOOR_TIMEOUT_SECONDS", DEFAULT_TIMEOUT_SECONDS)
        ),
    )


def find_selected(door: Door, body: Body) -> Found:
    try:
        attributes = selected_attributes(body)
        finder = SELECTORS[attributes["@type"]]
        return finder(door, attributes)
    except (KeyError, IndexError, TypeError, ValueError):
        return Found(row=None, asked={}, to_attributes=market_answer)


def find_market(door: Door, attributes: Body) -> Found:
    asked = market_ask(attributes)
    row = find_row(door.mockdata["market"], asked)
    return Found(row=row, asked=asked, to_attributes=market_answer)


def find_weather(door: Door, attributes: Body) -> Found:
    asked = weather_ask(attributes, door.places)
    row = find_row(door.mockdata["weather"], asked)
    return Found(row=row, asked=asked, to_attributes=weather_answer)


def find_facility(door: Door, attributes: Body) -> Found:
    asked = facility_ask(attributes, door.places)
    row = find_row(door.mockdata["facility"], asked)
    return Found(row=row, asked=asked, to_attributes=facility_answer)


def find_advice(door: Door, attributes: Body) -> Found:
    category = attributes["subjectCategories"][0]
    if category == "Scheme":
        rows = [r for r in door.mockdata["scheme"] if r.when["kind"] == "info"]
        row = find_row_by_words(rows, attributes)
        return Found(
            row=row, asked=row.when if row else {}, to_attributes=scheme_answer
        )
    row = find_row_by_words(door.mockdata[category.lower()], attributes)
    return Found(
        row=row,
        asked=row.when if row else {},
        to_attributes=advisory_answer(category),
    )


SELECTORS: Mapping[str, Callable[[Door, Body], Found]] = {
    "openagrinet:MandiPrice": find_market,
    "openagrinet:WeatherObservation": find_weather,
    "openagrinet:AgricultureFacility": find_facility,
    "openagrinet:KnowledgeAdvisory": find_advice,
}


async def reply_to_select(door: Door, body: Body, found: Found) -> Any:
    if found.row is None:
        # 400, not 404: the DSS retries a 404 as a passing fault.
        raise HTTPException(status_code=400, detail="no mock row for this request")
    if found.row.error is not None:
        return await reply_with_error(door, body, found.row)
    facts = resolve_dates(found.row.then, today())
    answers = facts if isinstance(facts, list) else [facts]
    resources = [
        {
            "id": f"{found.row.id}-{n}",
            "resourceAttributes": found.to_attributes(a, found.asked),
        }
        for n, a in enumerate(answers, start=1)
    ]
    return on_select(body, resources)


async def reply_with_error(door: Door, body: Body, row: MockRow) -> Any:
    """The reply a real network sends for each kind of error."""

    if row.error in ("empty", "not_found"):
        return on_select(body, resources=[])
    if row.error == "malformed":
        return {"context": echo(body, "on_select"), "message": {"contract": "broken"}}
    if row.error == "timeout":
        await anyio.sleep(door.timeout_seconds)
        return JSONResponse(status_code=504, content={"error": "provider timed out"})
    if row.error == "rejected":
        raise HTTPException(status_code=400, detail=row.reason or "rejected")
    return JSONResponse(status_code=503, content={"error": "provider unavailable"})


def on_select(body: Body, resources: list[Body]) -> Body:
    commitments = [
        {"status": {"descriptor": {"code": "ACTIVE"}}, "resources": resources}
    ]
    return {
        "context": echo(body, "on_select"),
        "message": {"contract": {"commitments": commitments if resources else []}},
    }


def echo(body: Body, action: str) -> Body:
    sent = body.get("context", {})
    return {
        "action": action,
        "version": sent.get("version", "2.0.0"),
        "networkId": "agent-evals-door",
        "transactionId": sent.get("transactionId"),
        "messageId": sent.get("messageId"),
        "timestamp": sent.get("timestamp"),
    }


def read_yaml(file: Path) -> Any:
    return yaml.safe_load(file.read_text(encoding="utf-8"))
