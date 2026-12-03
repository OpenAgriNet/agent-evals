from datetime import date
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from evals.framework.mockdata.mockdata import (
    MockRow,
    find_row,
    load_mockdata,
    resolve_dates,
)

TODAY = date(2026, 12, 3)

POTATO_IN_MUMBAI = {
    "id": "market-01",
    "case": "good",
    "about": "A price is found.",
    "when": {"crop": "potato", "market": "mumbai"},
    "then": {"price": {"modal": 3679}, "arrival_date": "today"},
}
DOWN_IN_MUMBAI = {
    "id": "market-14",
    "case": "bad",
    "about": "The provider is down.",
    "when": {"crop": "banana", "market": "mumbai"},
    "error": "unavailable",
}


def write_mockdata_file(folder: Path, name: str, *rows: dict) -> None:
    (folder / name).write_text(yaml.safe_dump(list(rows)), encoding="utf-8")


def test_loads_rows_by_capability_from_the_file_name(tmp_path: Path):
    write_mockdata_file(tmp_path, "market.yaml", POTATO_IN_MUMBAI, DOWN_IN_MUMBAI)

    mockdata = load_mockdata(tmp_path)

    assert [row.id for row in mockdata["market"]] == ["market-01", "market-14"]


def test_skips_files_that_hold_no_rows(tmp_path: Path):
    write_mockdata_file(tmp_path, "market.yaml", POTATO_IN_MUMBAI)
    (tmp_path / "farmers.yaml").write_text("- farmer: f-001\n", encoding="utf-8")

    assert set(load_mockdata(tmp_path)) == {"market"}


def test_rejects_a_row_with_neither_facts_nor_error():
    row = POTATO_IN_MUMBAI | {"then": None}

    with pytest.raises(ValidationError, match="then or error"):
        MockRow.model_validate(row)


def test_rejects_a_reused_row_id(tmp_path: Path):
    write_mockdata_file(tmp_path, "market.yaml", POTATO_IN_MUMBAI, POTATO_IN_MUMBAI)

    with pytest.raises(ValueError, match="market-01"):
        load_mockdata(tmp_path)


def test_finds_the_row_whose_when_matches_the_ask():
    rows = [MockRow.model_validate(r) for r in (POTATO_IN_MUMBAI, DOWN_IN_MUMBAI)]

    found = find_row(rows, {"crop": "banana", "market": "mumbai"})

    assert found is not None
    assert found.error == "unavailable"


def test_finds_no_row_for_an_ask_no_row_covers():
    rows = [MockRow.model_validate(POTATO_IN_MUMBAI)]

    assert find_row(rows, {"crop": "potato", "market": "pune"}) is None


def test_resolves_dates_written_from_today():
    facts = {"arrival_date": "today-21d", "period": {"to": "today+5d"}, "n": 3}

    assert resolve_dates(facts, TODAY) == {
        "arrival_date": "2026-11-12",
        "period": {"to": "2026-12-08"},
        "n": 3,
    }
