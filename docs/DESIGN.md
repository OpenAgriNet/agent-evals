# Eval framework: design

Draft. 30 Nov 2026.

- [Goal](#goal)
- [Glossary](#glossary)
- [Top level](#top-level)
- [What lives where](#what-lives-where)
- [Dataset](#dataset)
- [Run](#run)
- [Stand-in user](#stand-in-user)
- [Mock data and doors](#mock-data-and-doors)
- [Record](#record)
- [Mark](#mark)
- [Decide](#decide)
- [Storage](#storage)
- [Tools](#tools)
- [Open points](#open-points)
- [Later](#later)

## Goal

Show that the DSS is not worse than bharat-oan-agent on any capability, in
every supported language.

The same framework also compares one DSS setup against another: a new prompt,
skill, model or config.

This repo replaces the old eval repo.

## Glossary

- **Dataset.** All the sessions we send. One YAML file per category.
- **Session.** One conversation. It is one entry in the dataset.
- **Ask.** A session's opening message, in each language. It can be a question, a
  request, or several at once. Every language must say the same thing, because
  the session's checks are shared. A different message is a different session.
  A follow-up, even in another language, goes in the session's `scenario`.
- **Scenario.** How the stand-in user behaves after the ask, in plain words.
  Written once, in English. It can switch language mid-conversation.
- **Turn.** One message and its reply. A session has one or more turns.
- **Run.** One suite sent to one system, once.
- **Check.** One thing a good reply must do, written on a session.
- **Door.** A mock of the provider network for one system.

## Top level

```mermaid
flowchart LR
  Q[1 Dataset]

  subgraph ONE[Once per run: one system or one setup]
    RUN[2 Run] --> REC[(3 Record)] --> MARK[4 Mark]
  end

  Q --> RUN
  MARK -- two runs --> DEC[5 Decide]

  SYS[bharat-oan-agent or DSS] <--> RUN
  JM[Judge model] <--> MARK
  PER[Person] <--> DEC

  REC --> FILES[(Files: the truth)]
  MARK --> FILES
  DEC --> FILES
  FILES --> LF[Langfuse: a copy]
```

1. **Dataset.** What we ask, and what a good reply looks like.
2. **Run.** Sends each ask to one system through its adapter.
3. **Record.** What happened in one turn.
4. **Mark.** Metrics read the record and give scores.
5. **Decide.** Compares two runs and gives the verdict.

## What lives where

```mermaid
flowchart LR
  subgraph FW[Framework: names no system]
    Q[Dataset]
    MD[(Mock data)]
    RUN[Runner]
    SU[Stand-in user]
    REC[(Record)]
    MARK[Mark]
    DEC[Decide]
  end

  subgraph AD[Adapters: each names one outside system]
    LA[bharat-oan-agent adapter]
    DA[DSS adapter]
    LD[bharat-oan-agent door]
    DD[DSS door]
    LP[Langfuse plug]
  end

  subgraph OUT[Outside the eval repo]
    LEG[bharat-oan-agent]
    DSS[DSS]
    JM[Judge model]
    LF[Langfuse]
    ST[(Object store)]
    PER[Person]
  end

  RUN --> LA --> LEG
  RUN --> DA --> DSS
  MD --> LD -- serves --> LEG
  MD --> DD -- serves --> DSS
  MARK --> JM
  DEC --> LP --> LF
  DEC --> PER
  REC --> ST
```

Adapters may import the framework. The framework never imports an adapter.

## Dataset

Kept in git as YAML, one file per category. Langfuse gets a copy.

```yaml
- id: s-31
  category: mandi
  tags: [smoke]
  ask:
    en: "What is the price of wheat in Rajkot today?"
    hi: "आज राजकोट में गेहूं का भाव क्या है?"
  checks:
    - type: kind
      value: answer
    - type: contains
      value: "2100"
    - type: judge
      value: names the mandi

- id: s-166
  category: scheme
  ask:
    en: "I want to register a grievance in PM-KISAN."
  user_knows:
    enrollment_id: KL2210000980
    mobile: "9876543210"
    otp: "1111"
  max_turns: 8
  checks:
    - type: contains
      value: "GRV-1001"

- id: s-190
  category: scheme
  ask:
    en: "I want to register a grievance in PM-KISAN."
  scenario: >
    When asked for your enrollment id, do not give it yet. Ask for the
    wheat price in Rajkot first. After that answer, give the id and
    continue with the grievance.
  user_knows:
    enrollment_id: KL2210000980
    mobile: "9876543210"
    otp: "1111"
  max_turns: 10
  checks:
    - type: contains
      value: "2100"
    - type: contains
      value: "GRV-1001"
```

The shape:

- One entry is one session.
- With no `user_knows` and no `scenario`, the session is one turn. With
  either, a stand-in user plays the user until the end.
- `user_knows` holds the facts the user can give. `scenario` says how the
  user behaves, in plain words. It is written once, in English.
- Every check has the same shape: `type` says how the reply is checked,
  `value` is what that check looks for.
- A new type of check is new code in the framework. The shape does not change.
- With many turns, checks run on the whole conversation.
- An action is proven by a value only the door gives out, such as a
  grievance number. We do not check tool names, because they differ by
  system.
- A user mistake is written down too. A wrong id sits in `user_knows` under
  its own name, such as `wrong_enrollment_id`. The `scenario` says when to
  give it.

Upkeep:

- Sessions come from real bharat-oan-agent traffic. Personal details are
  removed first.
- An LLM drafts the checks. A person spot-checks about 50.
- Every change is a pull request. Experts can edit on GitHub.
- An id is never reused. New wording means a new id.

Suites:

| Suite | Picks |
|---|---|
| `smoke` | Sessions tagged `smoke`, a few from each category |
| `regression` | All sessions |
| `release` | All sessions, plus a fresh batch of real ones added after tuning stops |

## Run

```
Runner ──▶ Adapter ──▶ System ──▶ Mock door ──▶ Mock data
              ▲                       │
              └──── calls served ─────┘
```

One run, step by step:

```mermaid
sequenceDiagram
  participant R as Runner
  participant A as Adapter
  participant S as System
  participant D as Mock door
  participant L as Langfuse
  participant F as Files

  R->>A: send one ask, with our ids
  A->>S: request in the system's format
  S->>D: provider call, carrying our ids
  D-->>S: reply built from the facts
  S-->>A: answer
  S->>L: trace with token counts
  A->>D: which calls did you serve for this id
  D-->>A: the calls
  A-->>R: turn facts
  Note over R,A: repeated for every turn
  A->>L: tokens per turn, at the end of the run
  L-->>A: token counts
  R->>F: save the records
```

The config for one run:

```yaml
adapter: adapters.dss.DssAdapter
url: https://dss.dev.example
door_url: https://dss-door.dev.example
suite: smoke
parallel: 4
repeats: 1
store: s3://<bucket>/runs
```

- `parallel` is how many sessions run at once. The default is 1.
- `repeats` is how many times each session is run. The default is 1.

Our ids, and where each system carries them:

| Ours | DSS | bharat-oan-agent |
|---|---|---|
| Session | `sessionId` | `session_id` |
| Turn | `transactionId` | `question_id` |

The runner:

- We keep our own runner. Any library must be pluggable.
- It takes a URL. It does not start the system.
- It knows no system. Only the adapter knows a system's API.
- It saves the suite and the version of the dataset with the run.

The adapter:

- The framework never imports an adapter. A CI check enforces it.
- It puts our ids on each request. The door sorts its calls by them.
- Ids are unique per run: `<run>-<language>-<session>`. A turn's id adds the
  turn number.
- The DSS reports its code version and setup. The adapter saves them when a
  run starts. bharat-oan-agent uses a typed label.

Guards:

- The eval repo owns the door. It runs as a server next to the system.
- The system's provider address and `door_url` must point to the same door.
  The run checks this at the start and stops if they differ.
- The adapter is strict. A reply it does not understand is an error, never an
  empty field.
- One failed or hung ask never ends a run. Its record keeps the error type and
  no reply, and marking gives it "not available".
- A failed save ends the run. A run that quietly lost a record would leave a
  gap no one sees in the comparison, so a loud stop is safer. When records go
  to the object store, each save is retried a few times first.
- The smoke suite runs after every DSS deploy, with code checks only.

## Stand-in user

For a session with `user_knows` or `scenario`, a model plays the user. It
writes its replies freely.

Guards:

- It answers only what was asked, in one or two short sentences, in the
  session's language. A `scenario` can change this for its session.
- A code check runs after every reply. Any number or id must be one from
  `user_knows`. If not, it tries once more.
- When a session has a `scenario`, the judge model checks once, at the end,
  that the stand-in user followed it. If not, it is a stand-in error.
- A session with a stand-in error is left out for both systems.
- Its model version and its instruction are pinned and saved with the run.
- Every stand-in reply is saved. The report shows how many sessions had a
  stand-in error.
- `max_turns` ends the session.
- It is a small model that neither system uses. It must reply naturally in
  every supported language.

## Mock data and doors

A row is a fact. A door answers in one system's format.

```
                      ┌─▶ DSS door ───────────────▶ reply in DSS format
facts (one file) ─────┤
                      └─▶ bharat-oan-agent door ──▶ reply in its format
```

```yaml
# mockdata/mandi_price.yaml
- when: { crop: wheat, market: rajkot }
  then: { price: 2100, unit: quintal }
```

A door is a small function with three steps:

1. Read what was asked.
2. Find the row.
3. Reply in the system's format.

Step 2 is shared, so both systems get the same facts.

Each door keeps a reply template, captured once from the real API. The values
in it come from the facts.

| To add | What changes |
|---|---|
| A new fact | The data file |
| A new kind of data | A data file, and one door function per system |
| A new system | One door function per kind of data |

Rules:

- The facts are made up. Only the reply format is real.
- A row can hold an error, such as an id that is not found. Each door keeps
  the system's real error reply as a template too.
- A test checks that every door returns the same facts for every row.
- A door fakes every call its system makes. The DSS uses one address with
  different paths. bharat-oan-agent uses several addresses, and all must
  point to its door.
- The system under test can reach only its door, the model and its own
  tracing. Any other outside call fails.

## Record

One turn: the message sent, and everything that came back. Facts only, no scores.

| Part | Holds | Filled by |
|---|---|---|
| Run facts | Run, system, setup, session, turn, kind, version | Runner |
| Turn facts | Message sent, reply, calls, sources, timings, tokens, raw response, extras | Adapter |

Rules:

- The framework defines the shape.
- A record is frozen when the run ends. After that it never changes.
- Only adapters and metrics look at the turn facts. So a new kind of record,
  such as voice, changes nothing else.
- Every turn fact is optional. A missing one means "not available".
- A fact that only one system has goes in extras.
- The expected reply is not in the record. It stays with the session in the
  dataset. Mark joins the two by session id.

Tokens:

- They come from the system's own traces in Langfuse. The adapter adds them up
  per turn at the end of the run.
- Each system's token count is checked once against a trusted number.

## Mark

```
record ──────────┐
                 ├─▶ join by session id ─▶ metrics ─▶ scores
dataset ─────────┘
```

Metrics come from two places:

| Source | Runs on |
|---|---|
| The run config | Every turn |
| The session's `checks` | That session only |

Every metric has a name, a scale, a pass line and a rubric. It grades one
turn: the message and the reply.

- A **check** is a 0–1 metric a session brings along. `contains` is code.
  `judge` asks the judge model.
- A **config metric** is a file in `metrics/`, graded by the judge model.
- The judge gets one fixed prompt (`judge.j2`) that wraps the rubric, the
  message and the reply. The wording does not change with the model, so a
  model swap does not change the ruler.

A metric file:

```markdown
---
scale: [1, 4]
pass_line: 3
---
Score 4: answers every part of the question. ...
```

The header is checked when it's loaded. A missing or broken header, a pass
line outside the scale, or an empty rubric stops the run and names the file.
A test loads every file in `metrics/`.

A score:

```yaml
session: s-31
turn: 1
language: en
metric: accuracy_completeness
score: 4
label: pass
reason: "covers price, mandi and date"
```

Scores:

- A config metric gives one score per turn. A check gives one score per
  session.
- Each prompt keeps its own scale. Each metric states its pass line. The
  label comes from that.
- A pass line is read from the metric file's header, checked against a person
  on about 50 replies, and frozen before the release run.
- A missing field gives `not available`, never a fail.
- A grade outside the metric's scale stops the marking. It is never a silent
  pass.
- The scores file saves once: the run, the dataset version, the judge model
  and the prompt versions.
- Marking again needs no new calls to the system.

The judge:

- It is not the model under test.
- It is picked by a test. Two candidates mark the same replies a person has
  marked. The one that agrees more wins.
- Its exact version is pinned. A new judge means a new baseline.
- No personal details go to it.

## Decide

```
run A scores ─┐
              ├─▶ fair pair? ─▶ compare each metric ─▶ verdict ─▶ person
run B scores ─┘
```

**Fair pair.** Suite, mock data, judge and prompts must match. For sessions,
only those both runs have, unchanged, are compared. The report says how many
were left out.

**Each metric has a role**, set in config:

| Role | How it is decided |
|---|---|
| Hard limit | A person reads each failed reply. A real safety failure fails the run. A made-up fact fails it only if it is serious |
| Compared | The gap between the two runs, with a range around it. Pass if the whole range is above the margin. Fail if all of it is below. Otherwise "cannot tell" |
| Report only | Shown. Never changes the verdict |

**Verdict.**

| If | Verdict |
|---|---|
| A hard limit or a compared metric fails | Fail |
| Nothing fails, but something is "cannot tell" | Needs a person |
| Everything passes | Pass |

Rules:

- Margins are set before the run.
- The release run runs each session three times.
- The final decision saves who, when and why.

Langfuse:

- Traces go to Langfuse by OpenTelemetry. Scores go by its Scores API.
- Judge scores go from our files to Langfuse. Human reviews come from
  Langfuse to our files.
- Both runs use the same session ids and metric names, so Langfuse shows them
  side by side.

## Storage

Run output goes to an object store. One setting chooses it:

```yaml
store: s3://<bucket>/runs
```

Another store, or a local folder, is a change to that line. The framework
writes through `fsspec`. It never calls S3 directly.

```
runs/
  r7/
    run.yaml          the run facts
    records.jsonl
    scores-1.jsonl    one file per marking pass
    reviews.yaml
reports/
  r6-vs-r7/
    report.md
```

Rules:

- The dataset and mock data stay in git. Only run output goes to the store.
- During a run, each record is saved as its own small file. They are joined
  when the run ends. A stopped run can resume from any machine.
- Marking again writes a new scores file. It never overwrites an old one.

## Tools

We use what the DSS repo and the old eval repo already use. A new tool is
added only where the eval needs one.

| Part | Tools | New? |
|---|---|---|
| Base | Python 3.13, uv, ruff, pyright, pytest, GitHub Actions | No |
| Commands | Typer, rich | Yes |
| Dataset and config | YAML, checked with Pydantic | No |
| Run | httpx, anyio | No |
| Mock doors | FastAPI, in a container | No |
| Judge and stand-in user | Pydantic AI, Jinja prompts | No |
| Records and scores | Pydantic, JSON Lines | No |
| Decide | numpy | Yes |
| Storage | fsspec, with S3 first | Yes |
| Langfuse | OpenTelemetry for traces, the Langfuse SDK for scores | Partly |
| Boundaries | import-linter in CI | Yes |

## Open points

To settle before the release run:

- The margin for each compared metric.
- Can Langfuse hold the final decision on a run?
- Is our Langfuse new enough for the compare view?
- The pool is small, so most verdicts will be "needs a person" at first.

To revisit during implementation:

- Run: are the strict adapter and the smoke run after each deploy enough to
  catch an API change?
- No made-up facts: count claims, as RAGAS and DeepEval do. Score = supported
  claims ÷ all claims.
- Accuracy: keep both for now. The session's `checks` say what a reply must
  contain; `accuracy_completeness` judges the whole answer.
- Citation and language quality: keep each prompt only if it agrees with a
  person.
- Tool call quality: drop it. We mark the reply, not the path.
- Mark: a judge error on one reply stops the marking today. Should it give
  that score "not available" instead? Decide once a real judge shows how it
  fails, for example a safety filter on one reply.
- Mark: a grade outside the scale stops marking. Should the judge be asked
  again first (a Pydantic AI output check)?
- Old metrics that need inputs we don't record yet (sources, tool calls,
  agent turns, word count, output language) wait for the story that records
  them.

## Later

- A cache for judge calls.
- Does our Langfuse support experiments over OpenTelemetry?
- The speed number that would stop a release.
- Where the six farmer ids in the old question set came from.
- Shadow traffic, then a small canary.
- A dataset lint that asks a model whether each session's asks say the same thing.
