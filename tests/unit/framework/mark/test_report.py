from pathlib import Path

from evals.framework.dataset.session import Check, Session
from evals.framework.ids import Language, RunId, SessionId
from evals.framework.mark.mark import Score
from evals.framework.mark.report import save_scores, write_report
from evals.framework.record.record import Record, TurnFacts

SESSION = Session(
    id=SessionId("s-market-01"),
    category="market",
    tags=["good", "mock:market-01"],
    ask={Language("en"): "Potato price in Mumbai?"},
    checks=[Check(type="contains", value="3679")],
)
RECORD = Record(
    run_id=RunId("r1"),
    session_id=SESSION.id,
    language=Language("en"),
    message="Potato price in Mumbai?",
    facts=TurnFacts(reply="₹3,679 a quintal", kind="answer"),
)
SCORE = Score(
    session_id=SESSION.id,
    language=Language("en"),
    check=SESSION.checks[0],
    label="pass",
    reason="reply has '3679'",
)


def test_saves_one_score_per_line(tmp_path: Path):
    file = save_scores(tmp_path, RunId("r1"), [SCORE, SCORE])

    assert len(file.read_text(encoding="utf-8").splitlines()) == 2


def test_report_has_a_row_per_record_with_its_case_and_checks():
    report = write_report(RunId("r1"), [SESSION], [RECORD], [SCORE])

    row = next(line for line in report.splitlines() if "s-market-01" in line)
    assert "good" in row
    assert "answer" in row
    assert "PASS" in row
