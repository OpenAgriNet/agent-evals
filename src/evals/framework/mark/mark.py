import logging
from collections.abc import Callable, Mapping, Sequence
from functools import partial
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from evals.framework.dataset.session import Check, Session
from evals.framework.ids import Language, RunId, SessionId
from evals.framework.mark.grader import Grade, Grader
from evals.framework.mark.metrics import (
    ContainsMetric,
    JudgeMetric,
    Metric,
    MetricDefinition,
    Turn,
)
from evals.framework.record.record import Record
from evals.framework.record.store import read_records

logger = logging.getLogger(__name__)

type Label = Literal["pass", "fail", "not_available"]
type MetricBuilder = Callable[[Check], Metric]
type MetricBuilderTable = Mapping[str, MetricBuilder]


class Score(BaseModel):
    model_config = ConfigDict(frozen=True)

    session_id: SessionId
    language: Language
    metric: str
    score: int | None
    label: Label
    reason: str


async def mark(
    sessions: list[Session],
    root: Path,
    run_id: RunId,
    *,
    grader: Grader,
    metric_definitions: Sequence[MetricDefinition] = (),
) -> list[Score]:
    builder_table = build_metric_builder_table(grader)
    reject_unknown_checks(
        [check for session in sessions for check in session.checks], builder_table
    )
    config_metrics = build_config_metrics(metric_definitions, grader)

    metrics_by_session = build_session_metrics(sessions, builder_table, config_metrics)
    records = read_records(root, run_id)
    warn_about_skipped_sessions(
        run_id, {record.session_id for record in records} - metrics_by_session.keys()
    )

    known_records = [
        record for record in records if record.session_id in metrics_by_session
    ]
    return [
        await score_metric(record, metric)
        for record in known_records
        for metric in metrics_by_session[record.session_id]
    ]


def build_session_metrics(
    sessions: list[Session],
    builder_table: MetricBuilderTable,
    config_metrics: Sequence[Metric],
) -> dict[SessionId, list[Metric]]:
    return {
        session.id: [
            *(builder_table[check.type](check) for check in session.checks),
            *config_metrics,
        ]
        for session in sessions
    }


def build_config_metrics(
    metric_definitions: Sequence[MetricDefinition], grader: Grader
) -> Sequence[Metric]:
    return [
        JudgeMetric(definition=definition, grader=grader)
        for definition in metric_definitions
    ]


def build_metric_builder_table(grader: Grader) -> MetricBuilderTable:
    return {
        "contains": build_contains_metric,
        "judge": partial(build_judge_check_metric, grader),
    }


def reject_unknown_checks(
    checks: list[Check], builder_table: MetricBuilderTable
) -> None:
    unknown_names = sorted(
        {check.type for check in checks if check.type not in builder_table}
    )
    if unknown_names:
        raise ValueError(
            f"Unknown checks: {unknown_names}. Known checks: {sorted(builder_table)}"
        )


async def score_metric(record: Record, metric: Metric) -> Score:
    reply = record.facts.reply
    if reply is None:
        return build_score(
            record, metric, score=None, label="not_available", reason="no reply"
        )

    grade = await metric.grade(Turn(record.message, reply))
    reject_grade_outside_scale(metric, grade)
    return build_score(
        record,
        metric,
        score=grade.score,
        label="pass" if grade.score >= metric.definition.pass_line else "fail",
        reason=grade.reason,
    )


def reject_grade_outside_scale(metric: Metric, grade: Grade) -> None:
    low, high = metric.definition.scale
    if not low <= grade.score <= high:
        raise ValueError(
            f"{metric.definition.name}: score {grade.score} is outside the scale"
            f" {metric.definition.scale}"
        )


def warn_about_skipped_sessions(run_id: RunId, session_ids: set[SessionId]) -> None:
    if session_ids:
        logger.warning(
            "records skipped, their session is not in the dataset",
            extra={"run_id": run_id, "session_ids": sorted(session_ids)},
        )


def build_contains_metric(check: Check) -> ContainsMetric:
    return ContainsMetric.for_value(check.value)


def build_judge_check_metric(grader: Grader, check: Check) -> JudgeMetric:
    definition = MetricDefinition(
        name=f"judge: {check.value}", scale=(0, 1), pass_line=1, rubric=check.value
    )
    return JudgeMetric(definition=definition, grader=grader)


def build_score(
    record: Record, metric: Metric, *, score: int | None, label: Label, reason: str
) -> Score:
    return Score(
        session_id=record.session_id,
        language=record.language,
        metric=metric.definition.name,
        score=score,
        label=label,
        reason=reason,
    )
