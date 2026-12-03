# 1. Pydantic Evals

Status: accepted, 2026-12-03

## Context

Pydantic Evals runs a dataset and marks it in one step. It does not keep what
the system said. We need to save each reply first, so we can mark again later
without asking the system again.

## Decision

- We write our own run and record steps.
- We may still reuse parts of Pydantic Evals: its judges for the metrics in
  #268, and its reports when we build compare.

## Consequences

- Retries are ours to add. We will use tenacity, the library Pydantic Evals uses.
- Before writing metric prompts in #268, try its judges on our saved records.
