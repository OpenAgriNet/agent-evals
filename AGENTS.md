# agent-evals

## Service Overview
An eval framework for agentic applications. It sends a system a fixed dataset, records what happened, marks the replies, and compares two runs. It answers one question with evidence: is this system, or this setup, not worse than that one?

It works with any agentic application. A new system needs only an adapter, and the framework itself does not change.

Typical uses:
- Comparing a new system with the one it replaces, before a release.
- Comparing two setups of one system: a new prompt, skill, model or config.
- A quick check after each deploy.
## Architecture & design reference
The design lives in [`docs/DESIGN.md`](./docs/DESIGN.md). Read it before any design decision, and update it in the same change as the code.

A choice with real trade-offs gets an ADR in `docs/ADR/NNNN-title.md`. When one is accepted, update the Tech Stack below.

## Tech Stack
- Language: Python 3.13
- Package manager: uv
- Lint and format: ruff
- Types: pyright (not a gate)
- Test framework: pytest

Chosen in the design doc, and added to `pyproject.toml` when the first code that needs each is written:
- Commands: Typer, rich
- Data shapes: Pydantic
- Calls to the system under test: httpx, with anyio for parallel sessions
- Mock doors: FastAPI
- Judge and stand-in user: Pydantic AI, with Jinja2 prompts
- The range around a gap: numpy
- Run output: fsspec, with S3 first
- Langfuse: OpenTelemetry for traces, the Langfuse SDK for scores
- The framework and adapter boundary: import-linter in CI

## Build & Run
Install: `uv sync`
Lint: `uv run ruff check .` · Format: `uv run ruff format .`
Types: `uv run pyright`
Test: `uv run pytest`

## Conventions
Naming, versioning, changelog, git workflow, logging, and linting conventions are documented separately in [`CONVENTIONS.md`](./CONVENTIONS.md) — read that file before naming anything, writing a commit, or opening a PR.

## Code Quality
Before writing or changing code under `src/` or `tests/`, load the `writing-code` skill (`.claude/skills/writing-code/SKILL.md`). Code review is opt-in: a person runs `/review <pr | branch | path>`. Don't load it on your own.

## Writing Style
Applies to ADRs, PR descriptions, code comments, and any other document.
- Simple words, short sentences.
- No verbosity — say only what's needed.
- Write for a non-technical reader — a product owner, anyone without a software background.

## Folder Structure

Ports and adapters. The hard rule: **`framework/` names no system and never imports `adapters/`.** Adapters may import the framework. A new system is a new adapter, with no change to the framework.

```
src/evals/
├── framework/     # Names no system. The dataset loader, the runner, the record, the
│                  # metrics, marking and deciding all live here. It knows an adapter
│                  # only by its shape, never by its name.
│                  # Create a subpackage when its slice is built, not ahead of it.
│
└── adapters/      # Each subpackage names one outside system. The only place that knows
                   # a system's API, a provider's format, or Langfuse.
                   # e.g. dss/, bharat_oan_agent/, langfuse/. A system's adapter holds
                   # its mock door too.

dataset/           # The sessions we send, as YAML. One file per category.
metrics/           # One file per metric: a header and a rubric.
mockdata/          # Made-up facts the mock doors serve. The same for every system.
tests/             # Mirrors src/evals/.
```

## Testing Patterns
- Framework: pytest
- Style: TDD — write the failing test first before implementing.
- Test location: `tests/`, mirroring `src/evals/`.

**Before writing any test, find your code's tier in this table and follow its row exactly:**

| Tier | Path | Code under test | Doubles / inputs | CI gate | Forbidden |
|---|---|---|---|---|---|
| 1. Framework unit | `tests/unit/framework/**` | `framework/**` | Plain Python in and out; records and scores built by hand; a fake adapter | Every commit | Importing an adapter; calling a live system, a live model or the network |
| 2. Adapter contract | `tests/integration/adapters/**` | `adapters/**` | The adapter against its own mock door, or a recorded reply | Every commit | Calling a live system; asserting on framework logic |

**Hard rules:**
- One behaviour → one tier. If a test needs both tiers' doubles at once, split it.
- Change a test before adding one. When a contract changes, update the test that already owns that behaviour. Add a new test only for a new rule: one that can fail for a reason no existing test can.
- Tier 1 must outnumber tier 2.
- No test calls a live system or a live model. A real run is an eval run, not a test.
- Never assert exact model-written text.

## Known Gotchas
- This repo is a skeleton. `framework/` and `adapters/` are empty packages.
- The "Open points" section of `docs/DESIGN.md` lists what is still undecided — check it before assuming something is final.
