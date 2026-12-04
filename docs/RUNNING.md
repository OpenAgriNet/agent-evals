# Run the dataset against the DSS

Three processes run on your machine:

```
python -m evals ──▶ DSS (:8077) ──▶ DSS door (:8095) ──▶ mockdata/
```

The DSS calls the door instead of the real provider network. The door
answers from `mockdata/`. Results are saved as files under `runs/`.

## 1. Start the door

In `agent-evals`:

```bash
MOCKDATA_DIR=mockdata DOOR_TIMEOUT_SECONDS=40 \
  uv run uvicorn --factory evals.adapters.dss.door.app:build_door_from_env --port 8095
```

`DOOR_TIMEOUT_SECONDS` is how long a `timeout` row waits. Keep it above the
DSS's own select timeout (`DSS_SELECT_TIMEOUT_SECONDS`, 15 in `.env`).

Check it: `curl -s localhost:8095/_door/calls` returns `[]`.

## 2. Start the DSS, pointed at the door

In `decision-support-system`. The DSS needs its model gateway
(`DSS_GATEWAY_URL`) to be reachable. On the dev gateway that may need the VPN.

```bash
set -a && source ./.env && set +a
export DSS_DISCOVERY_BASE_URL=http://127.0.0.1:8095 \
       DSS_INVOCATION_BASE_URL=http://127.0.0.1:8095 \
       DSS_PROVIDER_PREFERENCES_BASE_URL= \
       DSS_SCHEMES_CONFIG_PATH=configs/schemes.csv \
       OTEL_EXPORTER_OTLP_ENDPOINT= OTEL_SDK_DISABLED=true OTEL_METRICS_EXPORTER=none
uv run uvicorn --factory dss.entrypoint.app:create_app --port 8077
```

Why each override:

- The two base URLs send every provider call to the door.
- A blank `DSS_PROVIDER_PREFERENCES_BASE_URL` turns off the provider ranking.
  A ranking would hide the door's providers. It must be blank, not unset,
  because the DSS reads `.env` itself.
- `DSS_SCHEMES_CONFIG_PATH` loads the scheme list, so scheme asks are understood.
- The OTEL lines keep eval traffic out of the shared Langfuse.

## 3. Run

In `agent-evals`. Start small:

```bash
# one session per capability
uv run python -m evals run --url http://127.0.0.1:8077 --tag smoke

# one capability
uv run python -m evals run --url http://127.0.0.1:8077 --category market

# one session
uv run python -m evals run --url http://127.0.0.1:8077 --session s-market-01

# everything
uv run python -m evals run --url http://127.0.0.1:8077 --parallel 2
```

Other picks: `--tag good`, `--tag yellow`, `--tag bad`, `--tag mock:market-14`.
Name a run with `--run-id`. A run id is never reused: records are never
overwritten.

A run marks itself at the end. To mark a saved run again, with no new call to
the DSS:

```bash
uv run python -m evals mark --run-id <run id>
```

## 4. Read the results

```
runs/<run id>/
  records/<session>.<language>.json   one per ask: the message, the reply, its kind, the time it took
  scores-1.jsonl                      one line per check (scores-2 after marking again)
  report.md                           a summary per capability and case, then one row per record
```

To see which mock rows the DSS was served, ask the door:

```bash
curl -s localhost:8095/_door/calls | python -m json.tool
```

## The checks

| Check | Passes when |
|---|---|
| `kind` | The reply is of this kind: `answer`, `partial`, `no_answer`, `asks_input`, `refusal`, `unavailable` |
| `contains` | The reply has this text. Thousands separators are ignored |
| `not_contains` | The reply does not have this text |

The adapter maps the DSS's `outcome.status` to a kind.

## Known gaps

- Single turn only. Grievance and scheme-status sessions need a form and an
  OTP, so for now they check only the first reply (`multi-turn-later` tag).
- Yellow cases need the judge to check that the reply says what is off. For
  now they check the facts only.
- The DSS has no livestock pack, so livestock sessions are expected to fail
  on the DSS.
- An error from the DSS itself (not a 200) stops the run. The records saved
  so far stay.
