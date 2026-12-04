import logging
from collections.abc import Awaitable, Callable, Mapping
from functools import partial
from pathlib import Path
from typing import Literal

from jinja2 import Environment, PackageLoader, StrictUndefined, select_autoescape
from pydantic import BaseModel, ConfigDict

from evals.framework.dataset.session import Check, Session
from evals.framework.ids import Language, RunId, SessionId
from evals.framework.mark.judge import Judge, Verdict
from evals.framework.record.record import Record
from evals.framework.record.store import read_records

logger = logging.getLogger(__name__)

type Label = Literal["pass", "fail", "not_available"]
type CheckFn = Callable[[str, Check], Awaitable[Verdict]]

PROMPTS = Environment(
    loader=PackageLoader("evals.framework.mark", "prompts"),
    undefined=StrictUndefined,
    autoescape=select_autoescape(),
)


class Score(BaseModel):
    model_config = ConfigDict(frozen=True)

    session_id: SessionId
    language: Language
    check: Check
    label: Label
    reason: str


async def mark(
    sessions: list[Session], root: Path, run_id: RunId, *, judge: Judge
) -> list[Score]:
    check_table = build_check_table(judge)
    checks_by_session = {session.id: session.checks for session in sessions}
    reject_unknown_checks(
        [check for session in sessions for check in session.checks], check_table
    )
    records = read_records(root, run_id)
    warn_about_skipped_sessions(
        run_id, {record.session_id for record in records} - checks_by_session.keys()
    )

    known_records = [
        record for record in records if record.session_id in checks_by_session
    ]
    return [
        await score_check(check_table, record, check)
        for record in known_records
        for check in checks_by_session[record.session_id]
    ]


def build_check_table(judge: Judge) -> Mapping[str, CheckFn]:
    return {"contains": check_contains, "judge": partial(check_with_judge, judge)}


def reject_unknown_checks(
    checks: list[Check], check_table: Mapping[str, CheckFn]
) -> None:
    unknown_names = sorted(
        {check.type for check in checks if check.type not in check_table}
    )
    if unknown_names:
        raise ValueError(
            f"Unknown checks: {unknown_names}. Known checks: {sorted(check_table)}"
        )


async def score_check(
    check_table: Mapping[str, CheckFn], record: Record, check: Check
) -> Score:
    reply = record.facts.reply
    if reply is None:
        return build_score(record, check, label="not_available", reason="no reply")

    verdict = await check_table[check.type](reply, check)
    return build_score(
        record,
        check,
        label="pass" if verdict.is_met else "fail",
        reason=verdict.reason,
    )


def warn_about_skipped_sessions(run_id: RunId, session_ids: set[SessionId]) -> None:
    if session_ids:
        logger.warning(
            "records skipped, their session is not in the dataset",
            extra={"run_id": run_id, "session_ids": sorted(session_ids)},
        )


async def check_contains(reply: str, check: Check) -> Verdict:
    is_found = check.value in reply
    return Verdict(
        is_met=is_found,
        reason=f"reply {'has' if is_found else 'lacks'} {check.value!r}",
    )


async def check_with_judge(judge: Judge, reply: str, check: Check) -> Verdict:
    prompt = PROMPTS.get_template("judge_check.md").render(
        reply=reply, criterion=check.value
    )
    return await judge(prompt)


def build_score(record: Record, check: Check, *, label: Label, reason: str) -> Score:
    return Score(
        session_id=record.session_id,
        language=record.language,
        check=check,
        label=label,
        reason=reason,
    )
