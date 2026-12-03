"""Writes a run's scores to files a person can read: every score as JSON
Lines, and a Markdown report with one row per record."""

import collections
from collections.abc import Iterable
from pathlib import Path

from evals.framework.dataset.session import Session
from evals.framework.ids import Language, RunId, SessionId
from evals.framework.mark.mark import Score
from evals.framework.record.record import Record
from evals.framework.record.store import records_folder

CASES = ("good", "yellow", "bad")
LABEL_MARKS = {"pass": "PASS", "fail": "FAIL", "not_available": "n/a"}
REPLY_PREVIEW_CHARACTERS = 160

type RecordKey = tuple[SessionId, Language]


def save_scores(root: Path, run_id: RunId, scores: list[Score]) -> Path:
    """Never overwrites: each marking pass gets the next free number."""

    folder = records_folder(root, run_id).parent
    folder.mkdir(parents=True, exist_ok=True)
    taken = len(list(folder.glob("scores-*.jsonl")))
    file = folder / f"scores-{taken + 1}.jsonl"
    with file.open("x", encoding="utf-8") as f:
        f.writelines(score.model_dump_json() + "\n" for score in scores)
    return file


def save_report(root: Path, run_id: RunId, report: str) -> Path:
    file = records_folder(root, run_id).parent / "report.md"
    file.write_text(report, encoding="utf-8")
    return file


def write_report(
    run_id: RunId, sessions: list[Session], records: list[Record], scores: list[Score]
) -> str:
    by_session = {session.id: session for session in sessions}
    scores_by_record = group_scores(scores)
    known = [r for r in records if r.session_id in by_session]
    rows = [
        record_row(record, by_session[record.session_id], scores_by_record)
        for record in sorted(known, key=lambda r: (r.session_id, r.language))
    ]
    return "\n".join(
        [
            f"# Run {run_id}",
            "",
            *summary_table(known, by_session, scores_by_record),
            "",
            "## Records",
            "",
            "| Session | Lang | Case | Kind | Checks | Latency ms | Reply |",
            "|---|---|---|---|---|---|---|",
            *rows,
            "",
        ]
    )


def group_scores(scores: Iterable[Score]) -> dict[RecordKey, list[Score]]:
    grouped: dict[RecordKey, list[Score]] = collections.defaultdict(list)
    for score in scores:
        grouped[(score.session_id, score.language)].append(score)
    return grouped


def summary_table(
    records: list[Record],
    by_session: dict[SessionId, Session],
    scores_by_record: dict[RecordKey, list[Score]],
) -> list[str]:
    """Records whose every check passed, per category and case."""

    passed: collections.Counter[tuple[str, str]] = collections.Counter()
    total: collections.Counter[tuple[str, str]] = collections.Counter()
    for record in records:
        session = by_session[record.session_id]
        key = (session.category, case_of(session))
        total[key] += 1
        passed[key] += is_all_pass(scores_by_record[record_key(record)])
    return [
        "| Category | Case | Records all passed |",
        "|---|---|---|",
        *(
            f"| {category} | {case} | {passed[(category, case)]} / {count} |"
            for (category, case), count in sorted(total.items())
        ),
    ]


def record_row(
    record: Record, session: Session, scores_by_record: dict[RecordKey, list[Score]]
) -> str:
    checks = ", ".join(
        f"{LABEL_MARKS[s.label]} {s.check.type}:{s.check.value}"
        for s in scores_by_record[record_key(record)]
    )
    return (
        f"| {record.session_id} | {record.language} | {case_of(session)} "
        f"| {record.facts.kind or '-'} | {checks} | {record.facts.latency_ms or '-'} "
        f"| {preview(record.facts.reply)} |"
    )


def record_key(record: Record) -> RecordKey:
    return (record.session_id, record.language)


def is_all_pass(scores: list[Score]) -> bool:
    return bool(scores) and all(score.label == "pass" for score in scores)


def case_of(session: Session) -> str:
    return next((tag for tag in session.tags if tag in CASES), "-")


def preview(reply: str | None) -> str:
    if reply is None:
        return "(no reply)"
    flat = " ".join(reply.split()).replace("|", "/")
    return flat[:REPLY_PREVIEW_CHARACTERS] + (
        "…" if len(flat) > REPLY_PREVIEW_CHARACTERS else ""
    )
