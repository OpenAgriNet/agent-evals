# Conventions

Repo-wide conventions for naming, versioning, git workflow, logging, and linting. Referenced from `AGENTS.md`.

## Naming Conventions

### Python
| Artifact | Convention | Example |
|---|---|---|
| Module | `snake_case.py` | `report_card.py` |
| Class | `PascalCase` noun | `Record` |
| Function | `snake_case` verb | `load_suite` |
| Constant | `UPPER_SNAKE_CASE` | `DEFAULT_PARALLEL` |
| Type alias | `PascalCase` | `LanguageCode = str` |

### Data naming
- Field names: `snake_case` in Python, YAML and JSON — no transformation at the boundary.
- Language codes: BCP-47 only (`gu`, `hi`, `en`) — never full names (`gujarati`).
- IDs: always `str`, never `int`.

### Configuration
- Config files: `kebab-case.yaml` — e.g. `dss-smoke.yaml`.

### Environment variables
`UPPER_SNAKE_CASE`, grouped by prefix. Booleans: `true` / `false` only.
```
JUDGE_TIMEOUT_SECONDS=60
```

### Repository naming
kebab-case, specific to the capability. No `oan-`/`dpg-` prefix — decided against prefixing.
Examples: `decision-support-system`, `agent-evals`.

## Versioning
`MAJOR.MINOR.PATCH` — single source of truth in `pyproject.toml`.

| Bump | When |
|---|---|
| MAJOR | Breaking contract change — the record shape, the questions file shape, a command's options |
| MINOR | New backwards-compatible capability |
| PATCH | Bug fix, no contract change |

Pre-release: `1.0.0-alpha.1` → `1.0.0-beta.1` → `1.0.0-rc.1` → `1.0.0`.

Release tags: annotated tags only, on `main` only, immutable once pushed.
```bash
git tag -a v0.2.0 -m "feat: run command and the record"
git push origin v0.2.0
```

## Changelog
`CHANGELOG.md` at repo root. `[Unreleased]` section always present.
```markdown
## [Unreleased]

## [0.2.0] - 2026-12-15

### Added
- The record shape (#3)
- The run command (#5)

### Fixed
- A missing field is marked "not available", not zero (#8)
```

## Git Workflow

### Branch naming
`{type}/{issue-no}-{short-description}`
```
feat/3-record-shape
fix/8-missing-field-not-available
```

### Commit messages
`<type>: <summary in imperative mood> [#<issue-no>]`

Issue number makes commits grep-able: `git log --grep="#3"`.
Scopes are optional — add one only when the repo grows large enough that filtering by area is genuinely useful. Don't define them speculatively.

**Body: bullet points, 3–5 lines, one line each.** No prose paragraphs. Reasoning that needs more than five bullets belongs in an ADR or the PR body, not in `git log`. No trailers — no `Co-Authored-By`, no tool attribution.

```
fix: mark a missing field as not available [#8]

- A metric scored zero when its field was missing from the record.
- That counted against a system that cannot report the field.
- The metric now returns "not available" and the report card skips it.
- Asserted in tier 1.
```

**Keep it minimal.** The subject line is usually the whole message. Add a body only when *why* is not obvious from the diff, and keep it to a couple of lines — reasoning that needs more than that belongs in an ADR or the PR body, not in `git log`. No trailers: no `Co-Authored-By`, no tool attribution.

| Type | When | Version impact |
|---|---|---|
| feat | New capability | MINOR |
| fix | Bug fix | PATCH |
| refactor | No behaviour change | None |
| chore | Tooling, deps | None |
| test | Tests only | None |
| docs | Docs only | None |

`BREAKING CHANGE:` in footer → MAJOR bump regardless of type.

```
feat: add the record shape [#3]
fix: mark a missing field as not available [#8]
refactor: move suite picking out of the runner [#11]
```

### Pull requests
- Title: follows Conventional Commits (drives changelog).
- Body: always ends with `Relates to #<issue-no>` — links the PR to the issue without auto-closing it on merge.

```markdown
## What
Adds the record: one shape for what happened in a turn.

## Why
Every metric can now read one shape, whichever system produced it.

## Testing
Unit tests on records built by hand.

Relates to #3
```

Traceability chain: Issue #3 → Branch `feat/3-...` → Commits `[#3]` → PR "Relates to #3" → Merged → Issue closed manually.

### Merge strategy
Rebase merge only. Each commit lands individually on `main` — individual commits are the source of truth for the changelog and `git log` traceability.
- Squash within a branch is fine for cleanup (typos, formatting).
- Never squash the entire PR on merge — individual commit history is lost.
- If a PR is squash-merged by accident: the PR title and `Relates to #issue` still preserve traceability and changelog correctness; only intra-PR commit granularity is lost.

## Logging
Facts go in `extra` as attributes, never in the message text, so a log tool can filter on them. Use snake_case names. Never log raw PII.
```python
# Good
logger.info("turn finished", extra={"run_id": run_id, "session_id": session_id})

# Bad — the fields are text inside the message, so nothing can filter on them
logger.info("run_id=%s session_id=%s", run_id, session_id)
```
Levels: `DEBUG` internal state and bodies · `INFO` run lifecycle · `WARNING` a failure the run carries on from, type only, no stack · `ERROR` an uncaught failure, with its stack.

## Linting & Formatting
One tool across all repos: **ruff**. Replaces black, flake8, and isort — one tool, one config, consistent across every repo.
- pre-commit: `ruff` lint + format runs automatically on every commit (fast, < 1s).
- pre-push: full test suite runs before code leaves local.
- CI: linting must also pass in CI — local hooks can be bypassed with `--no-verify` so CI is the safety net.
- Scope: lint fails on `src/` only. `tests/` is linted and reported on the PR, but never fails the build.
- Same ruff config copied into every repo's `pyproject.toml` — enforced in CI so it cannot drift silently between repos.
