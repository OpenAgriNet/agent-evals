---
name: writing-code
description: Code-quality rules for writing or changing Python under src/ or tests/ in this repo — declarative style, self-documenting names, return types, SOLID, YAGNI, DRY, comments. Load before any code edit.
---

# Writing code in agent-evals

Short rules. Apply them to every line you write or touch. The full catalogue
with examples is in the `review` skill (`design.md`).

## Declarative first
High-level code says **what** happens, not **how**. Low-level steps live in small named helpers.
- A top-level function reads like a list of named steps. A reader gets the flow without opening the helpers.
  ```python
  # Bad — the how is mixed into the flow
  def run_suite(suite, sessions):
      picked = []
      for session in sessions:
          if suite.tag is None or suite.tag in session.tags:
              if session.id not in [p.id for p in picked]:
                  picked.append(session)
      ...

  # Good — the flow reads as steps
  def run_suite(suite, sessions):
      picked = pick_sessions(suite, sessions)
      records = ask_each(picked)
      return save_records(records)
  ```
- Put varying facts in data (tables, mappings, config), not in branches. Code walks the data.
  ```python
  # Bad
  if scale == "1-4": ...
  elif scale == "1-10": ...

  # Good
  PASS_LINES: Mapping[MetricName, int] = {...}
  pass_line = PASS_LINES.get(metric)
  ```
- Prefer comprehensions, `any`/`all`, `sorted(key=...)` and `Mapping` lookups over manual loops that build lists and set flags.
- Return values. Avoid mutating arguments or building results through shared state.
- One level of abstraction per function. Don't mix a business step with string slicing.

## Naming — names are the documentation
A reader should understand a function from its name and signature alone, without its body or a comment.
- Variables, attributes, classes: **nouns**. `score_table`, `skipped_metrics`, `Record`.
- Functions and methods: **verbs** that say what they do. `build_report_card`, `load_suite`.
  - `failed_checks()` → `find_failed_checks()`. `run_failed` as a function → `mark_run_failed()`.
  - Predicates read as questions: `is_frozen`, `has_calls`.
- Booleans: `is_`/`has_`/`should_` prefix. Never `flag`, `status`, `ok`.
- No vague names: `data`, `info`, `result`, `obj`, `tmp`, `handle`, `process`, `manager`, `helper`, `utils`.
- One word per concept across the repo. If `fetch` is used, don't add `get`/`retrieve`/`load` for the same idea.
- No abbreviations unless they are domain terms (`pii`). No type in the name (`items_list`).
- Name says the full effect. If it also writes, sends, or mutates, the name says so (`save_`, `send_`, `mark_`).
- Name by meaning, not mechanics: `comparable_sessions`, not `filtered_list`; `seconds_to_first_word`, not `diff`.
- Units and scope in the name when ambiguous: `timeout_seconds`, `max_retry_count`.
- If you need a comment to explain a name, rename it.

## Return types — no positional tuples
- Never return a tuple of **different things**. Callers unpack by position and break silently when it changes.
  ```python
  # Bad
  def mark_run(...) -> tuple[list[Score], tuple[SkippedMetric, ...]]:
      return scores, skipped

  # Good
  @dataclass(frozen=True)
  class MarkResult:
      scores: tuple[Score, ...]
      skipped_metrics: tuple[SkippedMetric, ...]
  ```
- Use a frozen `dataclass` by default. `NamedTuple` only if callers already unpack it. `TypedDict` only for a dict that crosses a JSON boundary.
- A tuple of **one thing** (`tuple[str, ...]`) is fine — it is an immutable list.

## Primitive obsession
- A domain value gets a type: `LanguageCode`, `RunId`, a `Check` dataclass. Not bare `str`, `int`, or `tuple[str, str]` dict keys.
- No `dict` crossing a function boundary when the keys are known — make it a model.
- No magic strings repeated in two places — use an `Enum` or `Literal`.
- Name domain values with a type alias, so the signature says what it is: `-> Prompt`, not `-> str`.
  ```python
  type Prompt = str
  type Vector = list[float]
  ```
  Use the `type` statement, not `X = str`.
- Use `NewType` when mixing two values up would be a bug, such as IDs or language codes. Callers must wrap: `RunId(raw)`.
  ```python
  RunId = NewType("RunId", str)
  ```
- Put the alias next to the code that owns it. No global `types.py`.

## SOLID, applied here
- **S** — one reason to change per function and per module. If you write "and" to describe it, split it.
- **O** — add a new adapter, metric, or check by adding a file, not by growing an `if/elif` chain.
- **L** — every adapter honours the full adapter shape. No adapter-specific `isinstance` checks in callers.
- **I** — the shapes the framework asks of an adapter stay small. A caller depends only on the methods it uses.
- **D** — `framework/` depends on a shape, never on an adapter. Never import or construct an adapter inside `framework/`.

## YAGNI and DRY
- Build only what the current issue needs. No unused parameters, flags, hooks, or "for later" abstractions.
- Copy once is fine. Extract on the **third** copy, and only if the copies change for the same reason.
- No class where a function will do. No base class with one subclass.

## Comments
Code says **what**. A comment says **why**, and only when the code can't.
- Before writing a comment, try a better name or a smaller function instead.
- Keep: non-obvious reasons, constraints from outside (a spec, a bug, a vendor quirk), surprising decisions. One or two lines.
- Delete: comments that restate the code, narrate steps, describe history ("used to…", "now we…"), or repeat the docstring.
- Docstrings are for the caller, and only when the name and signature can't say it: an ordering guarantee, a unit, what is raised, a surprise. One line. A second paragraph only for a contract.
  - No docstring when the name says it. `class Reply: text: str` needs none. "Build a record" above `build_record` is noise.
  - Don't add one because the file's other classes have one. Matching style is not a reason.
  - Tests: none, unless the reasoning isn't in the name.
  - Modules: say why the module exists, not what is in it.
  ```python
  # Bad — the name already says it
  class Reply:
      """What the system said."""
      text: str

  # Good — a contract a caller depends on
  def turns_of(session: Session) -> list[Turn]:
      """In the order they were asked. The stand-in user relies on this order."""

  # Bad — restates the code
  # loop over metrics and skip bad ones
  for metric in metrics: ...

  # Good — a reason the code can't show
  # sorted: set order varies with PYTHONHASHSEED and would reorder the scores file.
  names = sorted(...)
  ```

## Functions
- Short — fits on a screen. Few parameters; use keyword-only (`*`) after the first one or two.
- No boolean flag parameters that switch behaviour — write two functions.
- Return early. Avoid nesting deeper than two levels.
