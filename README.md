# agent-evals

An eval framework for agentic applications. It sends a system a fixed dataset,
records what happened, marks the replies, and compares two runs. It answers one
question with evidence: is this system, or this setup, not worse than that one?

It works with any agentic application. A new system needs only an adapter, and
the framework itself does not change.

Typical uses:

- Comparing a new system with the one it replaces, before a release.
- Comparing two setups of one system: a new prompt, skill, model or config.
- A quick check after each deploy.

This repo is a skeleton. The framework code is added step by step.

## Start

```bash
uv sync
uv run pytest
```

## The judge model

Some checks are marked by a judge model. Pick one with its model name, such as
`openai:gpt-5.4-mini`, `azure:<deployment>` or `ollama:gemma3`.

1. Copy `.env.example` to `.env`, and fill in the keys for that judge.
2. Load it with each command: `uv run --env-file .env <command>`.

Tests never call a model, so `uv run pytest` needs no keys.

## Read next

- [`docs/DESIGN.md`](./docs/DESIGN.md) — the design.
- [`AGENTS.md`](./AGENTS.md) — how the repo is laid out and how to work in it.
- [`CONVENTIONS.md`](./CONVENTIONS.md) — naming, commits, pull requests.
- [`CONTEXT.md`](./CONTEXT.md) — the glossary.
