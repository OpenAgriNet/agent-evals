# Thin slice Implementation Plan

> **How we run it:** ping-pong TDD, person and Claude. Each test row says who
> writes the failing test (**T**) and who makes it pass (**P**). Steps use
> checkbox (`- [ ]`) syntax.

**Goal:** Load a dataset, send each ask to an adapter, save records, mark them
with `contains`, and save scores. All four layers, thin.

**Architecture:** Four packages under `src/evals/framework/`: `dataset`,
`record`, `run`, `mark`. `run` and `mark` sit on top of `dataset` and `record`,
and never import each other. import-linter checks this.

**Tech Stack:** Python 3.13, Pydantic, PyYAML, anyio (and its pytest plugin),
import-linter, pytest.

**Spec:** `docs/.agent/spec/2026-12-01-thin-slice-design.md`

## Global Constraints

- Branch `feat/267-thin-slice`. Commits: `<type>: <summary> [#267]`, 3–5 bullet
  body, no trailers (CONVENTIONS.md).
- All tests are tier 1, in `tests/unit/framework/`. No network, no live model.
- Nothing in `framework/` imports `adapters/`.
- Ids are separate fields. Never build a joined id that must be split.
- A record is frozen: a Pydantic model with `frozen=True`, never overwritten on disk.
- A missing reply gives `not_available`, never `fail`.

## Review Focus

1. The same session id in two dataset files → the loader raises. (Task 1)
2. A session with `user_knows`, `scenario` or `max_turns` → the loader raises,
   with no silent single-turn run. (Task 1)
3. The adapter returns no reply → `contains` gives `not_available`. (Task 4)
4. Saving a record that already exists → raises, so a record is never
   overwritten. (Task 2)
5. A record whose session is no longer in the dataset → mark skips it and
   gives it no score. (Task 4)

---

### Task 0: Rename and boundaries

**Files:**
- Rename: `questions/` → `dataset/`
- Create: `src/evals/framework/{dataset,record,run,mark}/__init__.py`
- Modify: `pyproject.toml` (deps, `[tool.importlinter]`), `.pre-commit-config.yaml`,
  `docs/DESIGN.md`, `CLAUDE.md`

- [ ] **Step 1:** `uv add pydantic pyyaml anyio` and `uv add --dev import-linter types-pyyaml`.
- [ ] **Step 2:** Add the import-linter contracts to `pyproject.toml`:
  - forbidden: `evals.framework` → `evals.adapters`
  - layers: `evals.framework.run | evals.framework.mark` above
    `evals.framework.dataset | evals.framework.record` (`|` = siblings that may
    not import each other)
- [ ] **Step 3:** Add a local pre-commit hook: `uv run lint-imports`.
- [ ] **Step 4:** Run `uv run lint-imports`. Expected: all contracts KEPT.
- [ ] **Step 5:** DESIGN.md: "Questions" becomes "Dataset" in the glossary, the
  section title and the diagrams. Add the words ask, session and turn as in the
  spec. CLAUDE.md: the folder tree says `dataset/`.
- [ ] **Step 6:** Commit `chore: add framework layers and their import rules [#267]`.

### Task 1: dataset

**Files:** Create `src/evals/framework/dataset/session.py`, `loader.py`.
Test `tests/unit/framework/dataset/test_loader.py`.

**Produces:**
- `Check(BaseModel)`: `type: str`, `value: str`. Unknown keys forbidden.
- `Session(BaseModel)`: `id: str`, `category: str`, `tags: list[str] = []`,
  `ask: dict[str, str]`, `checks: list[Check] = []`. Unknown keys forbidden.
- `load_dataset(folder: Path) -> list[Session]`: reads every `*.yaml` in `folder`.

| # | Test | T | P |
|---|---|---|---|
| 1 | `test_loads_a_session_with_its_ask_per_language`: s-31 from DESIGN.md loads, `ask["hi"]` matches | Claude | Person |
| 2 | `test_reads_every_file_in_the_folder`: two files → sessions from both | Person | Claude |
| 3 | `test_rejects_a_multi_turn_session`: `user_knows` → `ValidationError` | Claude | Person |
| 4 | `test_rejects_the_same_id_twice`: one id in two files → `ValueError` naming the id | Person | Claude |

- [ ] Each row: write the test, run `uv run pytest tests/unit/framework/dataset -v`
  (FAIL), make it pass (PASS), then swap.
- [ ] Commit `feat: load a dataset from YAML [#267]`.

### Task 2: record

**Files:** Create `src/evals/framework/record/record.py`, `store.py`.
Test `tests/unit/framework/record/test_store.py`.

**Produces:**
- `TurnFacts(BaseModel, frozen)`: `reply: str | None = None`,
  `latency_ms: int | None = None`. (`raw` comes later.)
- `Record(BaseModel, frozen)`: `run_id: RunId`, `session_id: SessionId`,
  `language: Language`, `message: str`, `facts: TurnFacts`.
- `save_record(root: Path, record: Record) -> None`: writes
  `root/<run_id>/records/<session_id>.<language>.json`.
- `read_records(root: Path, run_id: RunId) -> list[Record]`.

| # | Test | T | P |
|---|---|---|---|
| 1 | `test_a_saved_record_reads_back_the_same` | Person | Claude |
| 2 | `test_reads_only_the_records_of_one_run`: two runs saved, one read | Claude | Person |
| 3 | `test_never_overwrites_a_record`: second save → `FileExistsError` | Person | Claude |

- [ ] Same loop. Commit `feat: save and read records [#267]`.

### Task 3: run

**Files:** Create `src/evals/framework/run/adapter.py`, `runner.py`.
Test `tests/unit/framework/run/test_runner.py`, with `FakeAdapter` in
`tests/unit/framework/fakes.py`.

**Consumes:** `Session`, `load_dataset` (Task 1); `Record`, `TurnFacts`,
`save_record`, `read_records` (Task 2).

**Produces:**
- `TurnRequest(BaseModel, frozen)`: `run_id: RunId`, `session_id: SessionId`,
  `language: Language`, `message: str`.
- `Adapter(Protocol)`: `async def ask(self, turn: TurnRequest) -> TurnFacts`.
- `async def run_suite(sessions: list[Session], adapter: Adapter, root: Path,
  run_id: RunId, *, max_parallel: int = 4) -> None`.
- `FakeAdapter`: answers from a dict `{message: TurnFacts}` and keeps
  every `TurnRequest` it got.

| # | Test | T | P |
|---|---|---|---|
| 1 | `test_asks_once_per_session_and_language`: s-31 with en and hi → 2 requests | Claude | Person |
| 2 | `test_saves_one_record_per_ask`: records hold the fake's replies | Person | Claude |

- [ ] Tests use `@pytest.mark.anyio`. Same loop. Commit
  `feat: run a dataset through an adapter [#267]`.

### Task 4: mark

**Files:** Create `src/evals/framework/mark/score.py`, `contains.py`, `marker.py`.
Test `tests/unit/framework/mark/test_contains.py`, `test_marker.py`.

**Consumes:** `Session`, `Check` (Task 1); `Record`, `read_records` (Task 2).

**Produces:**
- `Label = Literal["pass", "fail", "not_available"]`.
- `Score(BaseModel, frozen)`: `session_id: SessionId`, `language: Language`,
  `check: Check`, `label: Label`, `reason: str`. The check itself is its identity,
  not its position, so reordering the YAML does not misalign scores.
- `CHECKS: Mapping[str, ScoreFn]`, with `ScoreFn = Callable[[Record, Check], Score]`:
  one table from a check `type` to the function that scores it. `mark` rejects
  a type that is not in it.
- `contains`: `pass` if `value` is in the reply, `fail` if not,
  `not_available` if there is no reply.
- `mark(sessions: list[Session], root: Path, run_id: RunId) -> list[Score]`. Writing
  `scores.jsonl` moves to the next PR, shaped by its first reader. Marking again
  must replace that file, not refuse like a record.

| # | Test | T | P |
|---|---|---|---|
| 1 | `test_contains_passes_when_the_value_is_in_the_reply` | Person | Claude |
| 2 | `test_contains_is_not_available_without_a_reply` | Claude | Person |
| 3 | ~~`test_gives_one_score_per_check_and_language`~~ dropped: it would pass from the start | — | — |
| 4 | `test_skips_a_record_whose_session_left_the_dataset` | Claude | Person |
| 5 | ~~`test_marks_again_without_calling_the_system`~~ dropped: `mark` takes no adapter, and import-linter keeps `mark` from importing `run` | — | — |

- [ ] Same loop. Commit `feat: mark records with contains [#267]`.

### Task 5: finish

- [ ] `uv run ruff check . && uv run ruff format --check . && uv run lint-imports && uv run pytest`. All pass.
- [ ] Open the PR: title `feat: build the framework for single-turn questions`,
  body ends with `Relates to OpenAgriNet/engineering-tracker#267`.
