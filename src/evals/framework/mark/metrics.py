from dataclasses import dataclass
from pathlib import Path
from typing import Self

import yaml
from pydantic import BaseModel, ConfigDict, model_validator

HEADER_LINE = "---\n"

HEADER_EXAMPLE = """---
scale: [1, 4]
pass_line: 3
---
"""


class MetricHeader(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    scale: tuple[int, int]
    pass_line: int

    @model_validator(mode="after")
    def check_pass_line_is_within_scale(self) -> Self:
        if not self.scale[0] <= self.pass_line <= self.scale[1]:
            raise ValueError(
                f"pass_line {self.pass_line} is outside scale {self.scale}"
            )
        return self


@dataclass(frozen=True)
class Metric:
    name: str
    scale: tuple[int, int]
    pass_line: int
    rubric: str


def load_metrics(folder: Path, names: list[str]) -> list[Metric]:
    return [load_metric(folder / f"{name}.md") for name in names]


def load_metric(path: Path) -> Metric:
    metric_file_text = path.read_text()
    reject_missing_header(metric_file_text, path)
    reject_unclosed_header(metric_file_text, path)

    _, header_text, body = metric_file_text.split(HEADER_LINE, 2)
    header = read_header(header_text, path)
    reject_empty_rubric(body, path)
    return Metric(
        name=path.stem,
        scale=header.scale,
        pass_line=header.pass_line,
        rubric=body.strip(),
    )


def reject_empty_rubric(body: str, path: Path) -> None:
    if not body.strip():
        raise ValueError(
            f"{path}: no rubric. Write the judge's guidance below the header."
        )


def read_header(header_text: str, path: Path) -> MetricHeader:
    try:
        return MetricHeader.model_validate(yaml.safe_load(header_text))
    except (yaml.YAMLError, ValueError) as e:
        raise ValueError(f"{path}: bad metric header. {header_text} error: {e}") from e


def reject_missing_header(metric_file_text: str, path: Path) -> None:
    if not metric_file_text.startswith(HEADER_LINE):
        raise ValueError(
            f"{path}: no header. A metric file starts like this: \n{HEADER_EXAMPLE}"
        )


def reject_unclosed_header(metric_file_text: str, path: Path) -> None:
    if metric_file_text.count(HEADER_LINE) < 2:
        raise ValueError(
            f"{path}: Header is not closed, A header looks like this: \n"
            f"{HEADER_EXAMPLE}"
        )
