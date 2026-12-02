from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from evals.framework.dataset.session import Check, Session
from evals.framework.ids import LanguageCode, RunId, SessionId
from evals.framework.record.record import Record
from evals.framework.record.store import read_records

type Label = Literal["pass", "fail", "not_available"]
type ScoreFn = Callable[[Record, Check], Score]


class Score(BaseModel):
    model_config = ConfigDict(frozen=True)

    session: SessionId
    language: LanguageCode
    check: Check
    label: Label
    reason: str


def score_contains(record: Record, check: Check) -> Score:
    reply = record.facts.reply
    if reply is None:
        return build_score(record, check, label="not_available", reason="no reply")

    is_found = check.value in reply
    return build_score(
        record,
        check,
        label="pass" if is_found else "fail",
        reason=f"reply {'has' if is_found else 'lacks'} {check.value!r}",
    )


def build_score(record: Record, check: Check, *, label: Label, reason: str) -> Score:
    return Score(
        session=record.session,
        language=record.language,
        check=check,
        label=label,
        reason=reason,
    )


CHECKS: Mapping[str, ScoreFn] = {"contains": score_contains}


def reject_unknown_checks(checks: list[Check]) -> None:
    unknown_names = sorted({check.type for check in checks if check.type not in CHECKS})
    if unknown_names:
        raise ValueError(
            f"Unknown checks: {unknown_names}. Known checks: {sorted(CHECKS)}"
        )


def mark(sessions: list[Session], root: Path, run: RunId) -> list[Score]:
    checks_by_session = {session.id: session.checks for session in sessions}
    reject_unknown_checks([check for session in sessions for check in session.checks])
    return [
        CHECKS[check.type](record, check)
        for record in read_records(root, run)
        for check in checks_by_session[record.session]
    ]
