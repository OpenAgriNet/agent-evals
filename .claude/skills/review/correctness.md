# Correctness pass

Finds code that does the wrong thing. Design and naming belong to the design
pass, so skip them.

For each check, trace a real input through the changed code. Every finding
needs a failure scenario: what goes in, and what wrong thing comes out. If
you can't write one, it's not a finding.

## Checks, in order

### Behaviour
- A fallback or broad `except` that hides a code bug, not just an expected
  failure (a reply the adapter cannot read saved as an empty field).
- Two parts of one run decide the same thing separately and can disagree
  (the runner and the report card each working out which sessions are in a
  suite).
- A new branch or exit misses a step the other exits do (saving the record,
  saving the stand-in user's reply, marking a stand-in error).
- Off-by-one, empty input, `None`, an empty string after `.strip()`, a
  language tag with a region (`hi-IN`), a session with no checks.
- A changed function signature with a caller left on the old shape.

### Fair comparison
- A missing field scored as zero or as a fail. It must be "not available".
- Two runs compared although their suite, mock data, judge or prompts differ.
- A session left out for one system but kept for the other.
- An id sent to a system that is not unique per run, so history from an
  earlier run reaches this one.
- A number counted per turn in one place and per session in another.
- A pass line or a margin read after the results, not from config.

### Paths, config and packaging
- A relative path that only works from the repo root.
- Runtime files outside `src/evals` (the wheel ships only `src/evals`).
- A new setting without a default, or with a default set in two places.
- A store path built by hand instead of through the store setting.

### Security and PII
- Text from the system under test, or from a question, reaching a judge or
  stand-in prompt as instructions and not as marked data.
- Personal details in a question, in mock data, in a log field, or sent to an
  outside model.
- A secret or a token written to a record, a score or a report.

### Speed
- Model or network calls in a loop, one after another, where they could run
  together (anyio task group) or as one call.
- Timeouts that multiply: N calls × the per-call timeout.
- A retry of the system under test. A failure there is a result, not
  something to retry.

### Prompts
- A placeholder declared but unused, or used but not declared.
- Language versions of one prompt that drift apart in rules, not just wording.
- Quoting or escaping that breaks on real values (apostrophes, braces, newlines).
- A prompt changed without a new version, so old and new scores look the same.

### Conventions and docs
- A fact in the log message text instead of `extra` (`CONVENTIONS.md`).
- PR body without `Relates to #N`; changelog entries without `(#N)`.
- A design decision with no ADR, or `docs/DESIGN.md` not updated.
- References to renamed or deleted files, functions or settings left in code,
  docs or tests.
