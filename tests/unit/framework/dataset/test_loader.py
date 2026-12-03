from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import ValidationError

from evals.framework.dataset.loader import load_dataset
from evals.framework.ids import Language


def a_session_entry(**overrides: Any) -> dict[str, Any]:
    entry = {
        "id": "s-31",
        "category": "mandi",
        "ask": {
            "en": "What is the price of wheat in Rajkot today?",
            "hi": "आज राजकोट में गेहूं का भाव क्या है?",
        },
        "checks": [{"type": "contains", "value": "2100"}],
    }
    return entry | overrides


def write_dataset_file(folder: Path, name: str, *entries: dict[str, Any]) -> None:
    text = yaml.safe_dump(list(entries), allow_unicode=True)
    (folder / name).write_text(text, encoding="utf-8")


def test_loads_a_session_with_its_ask_per_language(tmp_path: Path):
    write_dataset_file(tmp_path, "mandi.yaml", a_session_entry())

    sessions = load_dataset(tmp_path)

    assert [session.id for session in sessions] == ["s-31"]
    assert sessions[0].ask[Language("hi")] == "आज राजकोट में गेहूं का भाव क्या है?"
    assert sessions[0].checks[0].value == "2100"


def test_a_session_without_tags_has_no_tags(tmp_path: Path):
    write_dataset_file(tmp_path, "mandi.yaml", a_session_entry())

    sessions = load_dataset(tmp_path)

    assert sessions[0].tags == []


def test_rejects_an_unknown_key(tmp_path: Path):
    write_dataset_file(tmp_path, "mandi.yaml", a_session_entry(chekcs=[]))

    with pytest.raises(ValidationError, match="chekcs"):
        load_dataset(tmp_path)


def test_an_error_names_the_file(tmp_path: Path):
    write_dataset_file(tmp_path, "mandi.yaml", a_session_entry(chekcs=[]))

    with pytest.raises(ValidationError, match=r"mandi\.yaml"):
        load_dataset(tmp_path)


def test_rejects_the_same_id_twice(tmp_path: Path):
    write_dataset_file(tmp_path, "mandi.yaml", a_session_entry(id="s-31"))
    write_dataset_file(tmp_path, "weather.yaml", a_session_entry(id="s-31"))

    with pytest.raises(ValueError, match="s-31"):
        load_dataset(tmp_path)


def test_a_loaded_session_cannot_be_changed(tmp_path: Path):
    write_dataset_file(tmp_path, "mandi.yaml", a_session_entry())
    session = load_dataset(tmp_path)[0]

    with pytest.raises(ValidationError, match="frozen"):
        session.category = "weather"


def test_rejects_a_session_with_no_checks(tmp_path: Path):
    write_dataset_file(tmp_path, "mandi.yaml", a_session_entry(checks=[]))

    with pytest.raises(ValidationError, match="checks"):
        load_dataset(tmp_path)


def test_rejects_an_empty_file(tmp_path: Path):
    (tmp_path / "mandi.yaml").write_text("", encoding="utf-8")

    with pytest.raises(ValueError, match=r"mandi\.yaml"):
        load_dataset(tmp_path)


def test_a_session_can_name_its_user_and_farmer(tmp_path: Path):
    write_dataset_file(
        tmp_path,
        "mandi.yaml",
        a_session_entry(user_id="u-001", farmer_id="99000000001"),
    )

    sessions = load_dataset(tmp_path)

    assert (sessions[0].user_id, sessions[0].farmer_id) == ("u-001", "99000000001")
