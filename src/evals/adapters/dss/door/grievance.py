"""The grievance desks: PM-KISAN's OTP (`/init`), filing (`/support`) and
reading a case back (`/status`), served from `mockdata/grievance.yaml`.

The DSS reaches these over several turns, through forms."""

from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from typing import Any

import anyio
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from evals.adapters.dss.door.answers import CASE_STATUSES
from evals.adapters.dss.door.asked import GRIEVANCE_SCHEMES
from evals.adapters.dss.door.state import Body, Door, keep_call, today
from evals.framework.mockdata.mockdata import MockRow, find_row, resolve_dates

OTP_LENGTH = 4
OTP_LIFETIME = timedelta(minutes=5)


def add_routes(app: FastAPI, door: Door) -> None:
    @app.post("/init")
    async def init(request: Request) -> Body:
        body = await request.json()
        asked = commitment_attributes(body)
        refuse_unknown_enrolment(door, asked.get("enrolmentId"))
        keep_call(door, "init", body, row=None)
        return on_init(body, asked)

    @app.post("/support")
    async def support(request: Request) -> Any:
        body = await request.json()
        filed = body["message"]["support"]["channels"][0]
        row = find_filing(door.mockdata["grievance"], filed)
        keep_call(door, "support", body, row=row)
        if row.error is not None:
            return await reply_with_error(door, row)
        return on_support(body, filed, resolve_dates(row.then, today()))

    @app.post("/status")
    async def status(request: Request) -> Any:
        body = await request.json()
        asked = commitment_attributes(body)
        row = find_case(door, asked)
        keep_call(door, "status", body, row=row)
        if row.error is not None:
            return await reply_with_error(door, row)
        return on_status(body, asked, case_of(row))


def filing_ask(filed: Mapping[str, Any]) -> dict[str, Any]:
    scheme = GRIEVANCE_SCHEMES.get(filed.get("scheme", {}).get("code", ""), "")
    if scheme == "pm-kisan":
        return {
            "kind": "file",
            "scheme": scheme,
            "pm_kisan_id": filed.get("enrolmentId"),
            "otp": otp_of(filed),
        }
    return {
        "kind": "file",
        "scheme": scheme,
        "application_no": filed.get("enrolmentId"),
        "mobile": filed.get("applicantMobile"),
        "season": str(filed.get("season", "")).lower(),
        "year": filed.get("cropYear"),
    }


def find_filing(rows: list[MockRow], filed: Mapping[str, Any]) -> MockRow:
    """The row for this filing. A known id with a wrong OTP is a refusal, and
    an id no row knows is not found."""

    asked = filing_ask(filed)
    row = find_row(rows, asked)
    if row is not None:
        return row
    if "otp" in asked and find_row(rows, asked | {"otp": "1111"}) is not None:
        return refusal("wrong_otp")
    return missing()


def find_case(door: Door, asked: Mapping[str, Any]) -> MockRow:
    rows = [r for r in door.mockdata["grievance"] if r.when["kind"] == "status"]
    ticket_no = asked.get("case", {}).get("ticketNo")
    if ticket_no:
        return find_row(rows, {"kind": "status", "ticket_no": ticket_no}) or missing()
    farmer = farmer_with(door, pm_kisan_id=asked.get("enrolmentId"))
    if farmer is None:
        return missing()
    if otp_of(asked) != farmer["otp"]:
        return refusal("wrong_otp")
    cases = [r for r in rows if r.then and case_of(r).get("farmer") == farmer["farmer"]]
    return cases[-1] if cases else missing()


def refuse_unknown_enrolment(door: Door, enrolment_id: str | None) -> None:
    if farmer_with(door, pm_kisan_id=enrolment_id) is None:
        raise HTTPException(status_code=400, detail="no farmer with that enrolment id")


def farmer_with(door: Door, *, pm_kisan_id: str | None) -> Mapping[str, Any] | None:
    known = (f for f in door.farmers if f["farmer"] != "f-404")
    return next((f for f in known if f.get("pm_kisan_id") == pm_kisan_id), None)


async def reply_with_error(door: Door, row: MockRow) -> JSONResponse:
    if row.error == "timeout":
        await anyio.sleep(door.timeout_seconds)
        return JSONResponse(status_code=504, content={"error": "provider timed out"})
    if row.error == "unavailable":
        return JSONResponse(status_code=503, content={"error": "provider unavailable"})
    detail = {"error": row.reason or row.error, "case": row.then}
    return JSONResponse(status_code=400, content=detail)


def on_init(body: Body, asked: Mapping[str, Any]) -> Body:
    issued = {key: value for key, value in asked.items() if key != "enrolmentId"}
    issued["challenge"] = {
        "issued": {
            "method": "OTP",
            "channel": "SMS",
            "length": OTP_LENGTH,
            "valueType": "NUMERIC",
            "expiresAt": (datetime.now(tz=UTC) + OTP_LIFETIME).isoformat(),
        }
    }
    commitment = body["message"]["contract"]["commitments"][0]
    return {
        "context": body.get("context", {}) | {"action": "on_init"},
        "message": {
            "contract": {
                "id": body["message"]["contract"].get("id"),
                "commitments": [
                    {
                        "resources": commitment.get("resources", []),
                        "commitmentAttributes": issued,
                    }
                ],
            }
        },
    }


def on_support(body: Body, filed: Mapping[str, Any], case: Mapping[str, Any]) -> Body:
    registered = {key: value for key, value in filed.items() if key != "challenge"}
    registered["case"] = {
        "ticketNo": case["ticket_no"],
        "status": {"code": CASE_STATUSES[case["status"]]},
        "filedOn": case["filed_on"],
    } | ({"reply": case["note"]} if "note" in case else {})
    return {
        "context": body.get("context", {}) | {"action": "on_support"},
        "message": {"support": {"channels": [registered]}},
    }


def on_status(body: Body, asked: Mapping[str, Any], case: Mapping[str, Any]) -> Body:
    commitment = body["message"]["contract"]["commitments"][0]
    read = {key: value for key, value in asked.items() if key != "challenge"}
    read["case"] = {
        "ticketNo": asked.get("case", {}).get("ticketNo"),
        "status": {"code": CASE_STATUSES[case["status"]]},
        "filedOn": str(case["filed_on"]),
    } | {
        key: str(case[ours])
        for key, ours in (("reply", "reply"), ("repliedOn", "replied_on"))
        if ours in case
    }
    return {
        "context": body.get("context", {}) | {"action": "on_status"},
        "message": {
            "contract": {
                "id": body["message"]["contract"].get("id"),
                "commitments": [
                    {
                        "resources": commitment.get("resources", []),
                        "commitmentAttributes": read,
                    }
                ],
            }
        },
    }


def case_of(row: MockRow) -> Mapping[str, Any]:
    if not isinstance(row.then, dict):
        raise TypeError(f"{row.id}: a grievance row holds one case")
    return row.then


def commitment_attributes(body: Body) -> Body:
    return body["message"]["contract"]["commitments"][0]["commitmentAttributes"]


def otp_of(asked: Mapping[str, Any]) -> str | None:
    return asked.get("challenge", {}).get("response", {}).get("value")


def refusal(reason: str) -> MockRow:
    return MockRow(
        id="door-refusal",
        case="bad",
        about=reason,
        when={},
        error="rejected",
        reason=reason,
    )


def missing() -> MockRow:
    return MockRow(
        id="door-not-found", case="bad", about="not found", when={}, error="not_found"
    )
