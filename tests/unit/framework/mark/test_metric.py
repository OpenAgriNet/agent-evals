from pathlib import Path

import pytest

from evals.framework.mark.metrics import load_metrics

ACCURACY = """---
scale: [1, 4]
pass_line: 3
---
Score 4: answers every part of the question.
"""


def test_load_metrics_from_files(tmp_path: Path) -> None:
    metric_file = tmp_path / "accuracy.md"
    metric_file.write_text(ACCURACY)

    (metric,) = load_metrics(tmp_path, ["accuracy"])

    assert metric.name == "accuracy"
    assert metric.scale == (1, 4)
    assert metric.pass_line == 3
    assert metric.rubric == "Score 4: answers every part of the question."


def test_rejects_a_metric_file_without_a_header(tmp_path: Path) -> None:
    (tmp_path / "tone.md").write_text("Score 4: the reply is clear.\n")

    with pytest.raises(ValueError, match=r"tone\.md: no header"):
        load_metrics(tmp_path, ["tone"])


def test_rejects_a_pass_line_outside_the_scale(tmp_path: Path) -> None:
    (tmp_path / "tone.md").write_text(
        "---\nscale: [1, 4]\npass_line: 7\n---\nScore 4: the reply is clear.\n"
    )

    with pytest.raises(ValueError, match=r"(?s)tone\.md: bad metric header.*pass_line"):
        load_metrics(tmp_path, ["tone"])


def test_rejects_an_unclosed_header(tmp_path: Path) -> None:
    (tmp_path / "tone.md").write_text(
        "---\nscale: [1, 4]\npass_line: 3\nScore 4: the reply is clear.\n"
    )

    with pytest.raises(
        ValueError,
        match=r"(?s)tone\.md: Header is not closed, A header looks like this: ",
    ):
        load_metrics(tmp_path, ["tone"])


def test_rejects_a_metric_file_without_a_rubric(tmp_path: Path) -> None:
    (tmp_path / "tone.md").write_text("---\nscale: [1, 4]\npass_line: 3\n---\n")

    with pytest.raises(ValueError, match=r"tone\.md: no rubric"):
        load_metrics(tmp_path, ["tone"])
