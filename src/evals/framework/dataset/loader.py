import collections
from pathlib import Path

import yaml
from pydantic import ValidationError

from evals.framework.dataset.session import Session


def load_dataset(folder: Path) -> list[Session]:
    sessions = [
        session
        for file in sorted(folder.glob("*.yaml"))
        for session in load_sessions(file)
    ]
    reject_duplicate_session_ids(sessions)

    return sessions


def reject_duplicate_session_ids(sessions: list[Session]) -> None:
    id_counter = collections.Counter(session.id for session in sessions)
    duplicate_ids = sorted(
        [session_id for session_id, counter in id_counter.items() if counter > 1]
    )

    if duplicate_ids:
        raise ValueError(f"Session ids used more than once: {duplicate_ids}")


def load_sessions(file: Path) -> list[Session]:
    entries = yaml.safe_load(file.read_text(encoding="utf-8"))
    if not isinstance(entries, list):
        raise ValueError(f"{file.name} must have list of sessions")

    try:
        return [Session.model_validate(entry) for entry in entries]
    except ValidationError as error:
        error.add_note(f"Failed to load session entry from {file.name}")
        raise
