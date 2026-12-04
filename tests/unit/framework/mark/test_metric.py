from pathlib import Path

import pytest

from evals.framework.mark.metrics import load_metrics

ACCURACY = """---
scale: [1, 4]
pass_line: 3
---
Question: {{ question }}
"""


def test_load_metrics_from_files(tmp_path: Path) -> None:
    metric_file = tmp_path / "accuracy.md"
    metric_file.write_text(ACCURACY)

    (metric,) = load_metrics(tmp_path, ["accuracy"])

    assert metric.name == "accuracy"
    assert metric.scale == (1, 4)
    assert metric.pass_line == 3
    assert (
        metric.template.render(question="What is the wheat price?")
        == "Question: What is the wheat price?"
    )


def test_rejects_a_metric_file_without_a_header(tmp_path: Path) -> None:
    (tmp_path / "tone.md").write_text("Question: {{ question }}\n")

    with pytest.raises(ValueError, match=r"tone\.md: no header"):
        load_metrics(tmp_path, ["tone"])
