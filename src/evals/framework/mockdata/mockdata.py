"""The facts every door serves. Finding the row for an ask lives here, so
every system gets the same facts. Only the reply format is per system."""

import collections
import re
from collections.abc import Mapping
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, model_validator

type Capability = str
type Facts = dict[str, Any] | list[dict[str, Any]]
type MockError = Literal[
    "empty", "not_found", "rejected", "unavailable", "timeout", "malformed"
]

# `match` is how a door finds a row by words, not a value the ask must equal.
DOOR_HINT_KEYS = frozenset({"match"})
RELATIVE_DATE = re.compile(r"^today(?:([+-])(\d+)d)?$")


class MockRow(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    case: Literal["good", "yellow", "bad"]
    about: str
    when: dict[str, Any]
    then: Facts | None = None
    error: MockError | None = None
    reason: str | None = None

    @model_validator(mode="after")
    def require_then_or_error(self) -> Self:
        if self.then is None and self.error is None:
            raise ValueError(f"{self.id} needs then or error")
        if self.then is not None and self.error not in (None, "rejected"):
            raise ValueError(f"{self.id}: only a rejected row has then and error")
        return self


def load_mockdata(folder: Path) -> dict[Capability, list[MockRow]]:
    """Rows by capability, named after the file. Files of other shapes, such
    as `farmers.yaml`, are skipped."""

    mockdata = {
        file.stem: [MockRow.model_validate(entry) for entry in entries]
        for file in sorted(folder.glob("*.yaml"))
        if is_rows(entries := yaml.safe_load(file.read_text(encoding="utf-8")))
    }
    reject_reused_ids([row for rows in mockdata.values() for row in rows])
    return mockdata


def is_rows(entries: Any) -> bool:
    return isinstance(entries, list) and all("when" in entry for entry in entries)


def reject_reused_ids(rows: list[MockRow]) -> None:
    counter = collections.Counter(row.id for row in rows)
    reused = sorted(row_id for row_id, count in counter.items() if count > 1)
    if reused:
        raise ValueError(f"Mock row ids used more than once: {reused}")


def find_row(rows: list[MockRow], asked: Mapping[str, Any]) -> MockRow | None:
    """The first row whose `when` equals the ask, ignoring case."""

    wanted = normalise(asked)
    return next((row for row in rows if keys_of(row) == wanted), None)


def keys_of(row: MockRow) -> dict[str, str]:
    return normalise(
        {key: value for key, value in row.when.items() if key not in DOOR_HINT_KEYS}
    )


def normalise(asked: Mapping[str, Any]) -> dict[str, str]:
    return {key: str(value).strip().lower() for key, value in asked.items()}


def resolve_dates(facts: Any, today: date) -> Any:
    """Turns `today`, `today-3d` and `today+5d` into ISO dates, at any depth."""

    if isinstance(facts, dict):
        return {key: resolve_dates(value, today) for key, value in facts.items()}
    if isinstance(facts, list):
        return [resolve_dates(value, today) for value in facts]
    if isinstance(facts, str) and (relative := RELATIVE_DATE.match(facts)):
        return shift(today, relative).isoformat()
    return facts


def shift(today: date, relative: re.Match[str]) -> date:
    sign, days = relative.groups()
    if days is None:
        return today
    offset = timedelta(days=int(days))
    return today + offset if sign == "+" else today - offset
