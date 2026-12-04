# 1. Pydantic Evals

Status: accepted, 2026-12-03. Updated 2026-12-04 after a spike.

## Context

Pydantic Evals runs a dataset and marks it in one step. It does not keep what
the system said. We need to save each reply first, so we can mark again later
without asking the system again.

A spike let it mark our saved records. It worked, but:

- A missing reply is each judge's problem. Its own `Contains` crashed on one,
  and its `LLMJudge` passed one.
- Its report prints to the console. We want an HTML report you can click into.

## Decision

- We write our own run, record and mark steps.
- We keep our own score shape, so the report can show what we need.

## Consequences

- Retries are ours to add. We will use tenacity, the library Pydantic Evals uses.
- Its saved report (JSON that loads back) is a good model for our scores file.
