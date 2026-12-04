from dataclasses import dataclass
from pathlib import Path

import yaml
from jinja2 import Environment, StrictUndefined, Template, select_autoescape
from pydantic import BaseModel, ConfigDict

HEADER_LINE = "---\n"

TEMPLATES = Environment(
    undefined=StrictUndefined,
    autoescape=select_autoescape(default_for_string=False),
)


class MetricHeader(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    scale: tuple[int, int]
    pass_line: int


@dataclass(frozen=True)
class Metric:
    name: str
    scale: tuple[int, int]
    pass_line: int
    template: Template


def load_metrics(folder: Path, names: list[str]) -> list[Metric]:
    return [load_metric(folder / f"{name}.md") for name in names]


def load_metric(path: Path) -> Metric:
    _, header_text, body = path.read_text().split(HEADER_LINE, 2)
    header = MetricHeader.model_validate(yaml.safe_load(header_text))
    return Metric(
        name=path.stem,
        scale=header.scale,
        pass_line=header.pass_line,
        template=TEMPLATES.from_string(body),
    )
