---
name: review
description: Full review of a diff, branch, PR, or path in this repo — a design pass (SOLID, YAGNI, DRY, naming, primitive obsession, smells, comments, the framework and adapter boundary, test tiers) and a correctness pass (bugs, fair comparison, paths and packaging, PII and prompt injection, speed, prompts, conventions), run in parallel and merged into one report. Run it by hand with /review <pr | branch | path>.
disable-model-invocation: true
---

# Review

Two passes run in parallel, then one report. The design rules come from the
`writing-code` skill; the checklists are `design.md` and `correctness.md`
next to this file.

## 1. Scope
- No argument → `git diff main...HEAD` plus uncommitted changes.
- A PR number → `gh pr view <n>` for the body, `gh pr diff <n>` for the diff.
- A branch or path → review that.
- Review changed lines and the code they directly touch. Don't audit the repo.
- Changed files include `src/`, `tests/`, `questions/`, `mockdata/`, judge
  prompts and docs. Questions, mock data and prompts are code here.
- Large diff (more than ~20 files): read `src/` first, then questions, mock
  data and prompts, then tests by tier.
- Cite line numbers from the branch side of the diff.

## 2. Run both passes in parallel
Launch two subagents in one message. Give each the scope (diff command and PR
body) and one checklist path:

- **Design** — `.claude/skills/review/design.md`, plus `writing-code`.
- **Correctness** — `.claude/skills/review/correctness.md`.

Each returns findings as: `file:line`, severity, summary, failure scenario
(correctness) or reason (design), fix. Each must not edit files or post
anything.

## 3. Merge
- Drop duplicates. If both passes found the same thing, keep one and tag both.
- Group findings that share a fix.

## 4. Check intent before reporting
For every finding, look for a reason the code is deliberate:
- comments next to the code, and the config file it reads;
- `docs/ADR/`, `docs/DESIGN.md` (its "Open points" section), `CONVENTIONS.md`;
- the PR body.

If the code is explained as deliberate, drop the finding. If the decision is
real but not written down where a reader would look, keep it as a
**Consider: document this** note, not a bug.

## 5. Verify
Read the actual lines for every Must fix and confirm the failure scenario
holds. Mark each finding **checked** or **not checked**. Drop any you
disprove.

## 6. Report
One list, grouped by severity. Tag each finding `[bug]`, `[design]` or
`[convention]`.

```
### Must fix
- src/evals/framework/mark.py:96 [bug] (checked) — a missing field is scored 0, so a system that cannot report it looks worse.
  Fix: return "not available" and let the report card skip it.

### Should fix
- src/evals/framework/report.py:20 [design] — `failed_checks` is a noun phrase for a function.
  Fix: rename to `find_failed_checks`.

### Consider
- ...
```

- **Must fix** — a wrong score, record or verdict; an unfair comparison; PII
  leaks; a command fails to start; boundary breaks; positional multi-type
  tuples in new code; wrong test tier.
- **Should fix** — latent bugs needing unusual input, primitive obsession on
  the adapter shape, other smells, naming, SOLID breaks, convention misses.
- **Consider** — comment trimming, style, "document this" notes.

Rules for the report:
- Cite `file:line`. Quote at most one line of code.
- No finding without a concrete fix.
- Don't flag code the diff didn't touch, unless the change makes it worse.
- If nothing is wrong, say so in one line.
- Don't edit files or post comments unless asked.
