import logging
import re
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from evals.framework.dataset.session import Check, Session
from evals.framework.ids import Language, RunId, SessionId
from evals.framework.record.record import Record
from evals.framework.record.store import read_records

logger = logging.getLogger(__name__)

THOUSANDS_SEPARATOR = re.compile(r"(?<=\d),(?=\d)")

type Label = Literal["pass", "fail", "not_available"]
type ScoreFn = Callable[[Record, Check], Score]


class Score(BaseModel):
    model_config = ConfigDict(frozen=True)

    session_id: SessionId
    language: Language
    check: Check
    label: Label
    reason: str


def mark(sessions: list[Session], root: Path, run_id: RunId) -> list[Score]:
    checks_by_session = {session.id: session.checks for session in sessions}
    reject_unknown_checks([check for session in sessions for check in session.checks])
    records = read_records(root, run_id)
    warn_about_skipped_sessions(
        run_id, {record.session_id for record in records} - checks_by_session.keys()
    )

    known_records = [
        record for record in records if record.session_id in checks_by_session
    ]
    return [
        CHECKS[check.type](record, check)
        for record in known_records
        for check in checks_by_session[record.session_id]
    ]


def reject_unknown_checks(checks: list[Check]) -> None:
    unknown_names = sorted({check.type for check in checks if check.type not in CHECKS})
    if unknown_names:
        raise ValueError(
            f"Unknown checks: {unknown_names}. Known checks: {sorted(CHECKS)}"
        )


def warn_about_skipped_sessions(run_id: RunId, session_ids: set[SessionId]) -> None:
    if session_ids:
        logger.warning(
            "records skipped, their session is not in the dataset",
            extra={"run_id": run_id, "session_ids": sorted(session_ids)},
        )


def score_contains(record: Record, check: Check) -> Score:
    reply = record.facts.reply
    if reply is None:
        return build_score(record, check, label="not_available", reason="no reply")

    is_found = has_value(reply, check.value)
    return build_score(
        record,
        check,
        label="pass" if is_found else "fail",
        reason=f"reply {'has' if is_found else 'lacks'} {check.value!r}",
    )


def score_not_contains(record: Record, check: Check) -> Score:
    reply = record.facts.reply
    if reply is None:
        return build_score(record, check, label="not_available", reason="no reply")

    is_found = has_value(reply, check.value)
    return build_score(
        record,
        check,
        label="fail" if is_found else "pass",
        reason=f"reply {'has' if is_found else 'lacks'} {check.value!r}",
    )


def score_kind(record: Record, check: Check) -> Score:
    kind = record.facts.kind
    if kind is None:
        return build_score(record, check, label="not_available", reason="no kind")

    return build_score(
        record,
        check,
        label="pass" if kind == check.value else "fail",
        reason=f"reply kind is {kind!r}",
    )


def has_value(reply: str, value: str) -> bool:
    return drop_thousands_separators(value) in drop_thousands_separators(reply)


def drop_thousands_separators(text: str) -> str:
    # "3,679" and "3679" are the same number. Indian grouping ("1,23,456") too.
    return THOUSANDS_SEPARATOR.sub("", text)


def build_score(record: Record, check: Check, *, label: Label, reason: str) -> Score:
    return Score(
        session_id=record.session_id,
        language=record.language,
        check=check,
        label=label,
        reason=reason,
    )


CHECKS: Mapping[str, ScoreFn] = {
    "contains": score_contains,
    "not_contains": score_not_contains,
    "kind": score_kind,
}
