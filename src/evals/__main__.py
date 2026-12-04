"""Run a dataset against a system, then mark the saved records.

    uv run python -m evals run --system dss --url http://127.0.0.1:8077
    uv run python -m evals mark --run-id <run id>

Records, scores and the report are saved under `--out` (default `runs/`).
"""

import argparse
import asyncio
import logging
import sys
from collections.abc import Callable, Mapping
from datetime import datetime
from pathlib import Path

from evals.adapters.dss.adapter import DssAdapter, build_dss_client
from evals.framework.dataset.loader import load_dataset
from evals.framework.dataset.session import Session
from evals.framework.ids import RunId
from evals.framework.mark.mark import mark
from evals.framework.mark.report import save_report, save_scores, write_report
from evals.framework.record.store import read_records
from evals.framework.run.adapter import Adapter
from evals.framework.run.runner import run_suite

logger = logging.getLogger("evals")

ADAPTERS: Mapping[str, Callable[[str], Adapter]] = {
    "dss": lambda url: DssAdapter(build_dss_client(url)),
}


def main(argv: list[str] | None = None) -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    options = read_options(argv)
    options.command(options)


def read_options(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="evals")
    parser.add_argument("--dataset", type=Path, default=Path("dataset"))
    parser.add_argument("--out", type=Path, default=Path("runs"))
    commands = parser.add_subparsers(required=True)

    run = commands.add_parser("run", help="send the dataset to a system")
    run.add_argument("--system", choices=sorted(ADAPTERS), default="dss")
    run.add_argument("--url", required=True, help="where the system listens")
    run.add_argument("--run-id", help="default: <system>-<date>-<time>")
    run.add_argument("--parallel", type=int, default=2)
    run.add_argument("--tag", help="only sessions with this tag, e.g. smoke")
    run.add_argument("--category", help="only this category, e.g. market")
    run.add_argument("--session", action="append", help="only this session id")
    run.add_argument("--no-mark", action="store_true", help="skip marking")
    run.set_defaults(command=run_command)

    mark_parser = commands.add_parser("mark", help="mark a saved run")
    mark_parser.add_argument("--run-id", required=True)
    mark_parser.set_defaults(command=mark_command)
    return parser.parse_args(argv)


def run_command(options: argparse.Namespace) -> None:
    sessions = pick_sessions(load_dataset(options.dataset), options)
    run_id = RunId(options.run_id or new_run_id(options.system))
    adapter = ADAPTERS[options.system](options.url)
    logger.info("run started", extra={"run_id": run_id})
    sys.stdout.write(f"Run {run_id}: {len(sessions)} sessions\n")
    asyncio.run(
        run_suite(sessions, adapter, options.out, run_id, max_parallel=options.parallel)
    )
    if not options.no_mark:
        mark_and_report(options.dataset, options.out, run_id)


def mark_command(options: argparse.Namespace) -> None:
    mark_and_report(options.dataset, options.out, RunId(options.run_id))


def mark_and_report(dataset: Path, out: Path, run_id: RunId) -> None:
    sessions = load_dataset(dataset)
    scores = mark(sessions, out, run_id)
    scores_file = save_scores(out, run_id, scores)
    report = write_report(run_id, sessions, read_records(out, run_id), scores)
    report_file = save_report(out, run_id, report)
    sys.stdout.write(f"Scores: {scores_file}\nReport: {report_file}\n")


def pick_sessions(
    sessions: list[Session], options: argparse.Namespace
) -> list[Session]:
    return [
        session
        for session in sessions
        if (options.tag is None or options.tag in session.tags)
        and (options.category is None or session.category == options.category)
        and (options.session is None or session.id in options.session)
    ]


def new_run_id(system: str) -> str:
    return f"{system}-{datetime.now().astimezone():%Y%m%d-%H%M%S}"


if __name__ == "__main__":
    main()
