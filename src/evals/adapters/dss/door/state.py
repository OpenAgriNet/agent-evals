"""What one running door holds: the facts, and the calls it served."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any

from evals.framework.mockdata.mockdata import MockRow

type Body = dict[str, Any]
type Place = Mapping[str, Any]

INDIA = timezone(timedelta(hours=5, minutes=30))


@dataclass(frozen=True)
class Door:
    mockdata: Mapping[str, list[MockRow]]
    places: list[Place]
    farmers: list[Mapping[str, Any]]
    timeout_seconds: float
    calls: list[Body]


def keep_call(door: Door, action: str, body: Body, *, row: MockRow | None) -> None:
    door.calls.append(
        {
            "action": action,
            "transaction_id": body.get("context", {}).get("transactionId"),
            "row_id": row.id if row else None,
        }
    )


def today() -> date:
    # The facts are Indian; a run near midnight UTC must not shift "today".
    return datetime.now(tz=INDIA).date()
