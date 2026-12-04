from pathlib import Path

from evals.framework.mark.metrics import load_metrics

METRICS_FOLDER = Path(__file__).parents[4] / "metrics"


def test_every_metric_file_loads() -> None:
    names = sorted(path.stem for path in METRICS_FOLDER.glob("*.md"))

    assert names
    load_metrics(METRICS_FOLDER, names)
