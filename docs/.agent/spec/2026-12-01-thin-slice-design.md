# Thin slice: dataset, run, record, mark

Story: OpenAgriNet/engineering-tracker#267. Part of #265.

## Why

Ask a system one question, keep its reply, and mark it later with no new call
to the system. This is the first slice of the framework. It goes end to end, thin,
so later PRs deepen one layer at a time.

## Goals

- Load a dataset from YAML.
- Send each session's `ask` to an adapter, once per language.
- Save one record per turn in a local folder.
- Mark saved records with one metric, `contains`, and save the scores.
- Layers and their boundaries fixed from day one, and checked by a tool.

## Not in this slice

- A real adapter, a mock door, Langfuse.
- Multi-turn sessions and the stand-in user.
- Run facts (`run.yaml`), adapter errors, the turn number.
- Parallel sessions, resume, suites and tags, repeats.
- Per-turn config metrics, the judge, decide.
- fsspec and S3. The two store functions are the seam.
- A CLI. Plain Python functions only.

## Words

- **Dataset.** All the sessions we send. Replaces "questions".
- **Session.** One entry in the dataset.
- **Ask.** A session's opening message, per language. It may be a question,
  a request, or several at once.
- **Turn.** One message and its reply.

## Approaches

- **A. Layer by layer, bottom up.** One PR per layer. Small PRs, but no
  end-to-end run until the last one.
- **B. Thin slice first, then deepen.** Picked. Every layer exists from PR 1, so
  the whole loop runs and is tested from the start. Later PRs grow one layer.

## Layers

```
src/evals/framework/
  dataset/   Session (id, category, ask: {lang: text}, checks); load_sessions(path)
  record/    Record (run, session, language, ask, reply, raw, timings); save, read
  run/       Adapter protocol: async ask(TurnRequest) -> TurnFacts; run_suite(...)
  mark/      Metric protocol; contains; mark(run) -> scores
tests/unit/framework/   one test file per layer, and a FakeAdapter
```

Who may import whom:

- `run` imports `dataset` and `record`.
- `mark` imports `dataset` and `record`.
- `run` and `mark` never import each other. Mark reads only saved records.
- `dataset` and `record` import neither each other nor any layer above them.
- Nothing in `framework/` imports `adapters/`.
- import-linter checks these rules in pre-commit. CI comes in its own PR.

## Shapes

- **Ids** are separate fields: run, session, language. Never one joined string
  that has to be split.
- **TurnFacts** (from the adapter): reply, raw, timings. All optional.
- **Record**: the runner fills run, session, language and ask. The adapter fills
  the rest.
- **Score**: session, language, check index, name, label, reason. Label is
  `pass`, `fail` or `not_available`.
- **The loader** rejects unknown keys, and any session with `user_knows` or
  `scenario`.

## How we build it

Ping-pong TDD, one layer at a time, starting with `dataset/`. One writes a
failing test, the other makes it pass, then swap.

## Same PR

- Rename `questions/` to `dataset/`.
- Update `docs/DESIGN.md` and the `CLAUDE.md` folder tree for the new words.
