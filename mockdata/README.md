# Mock data

Made-up facts the mock doors serve. Every system gets the same facts. Only the
reply format differs, and each door owns its format.

## Files

| File | Capability | What it holds |
|---|---|---|
| `farmers.yaml` | all | The made-up farmers the questions talk about |
| `crop.yaml` | Crop | Crop advice, by crop and topic |
| `livestock.yaml` | Livestock | Animal advice, by animal and topic |
| `weather.yaml` | Weather | Forecasts and past weather, by district |
| `market.yaml` | Market | Mandi prices, by crop and market |
| `scheme.yaml` | Scheme | Scheme facts, and a farmer's status in a scheme |
| `facility.yaml` | Facility | Hiring centres, KVKs, warehouses and soil labs, by district |
| `grievance.yaml` | Grievance | Filing a grievance, and checking one |

## A row

```yaml
- id: market-01          # never reused
  case: good             # good | yellow | bad
  about: A price is found for the crop at the market.
  when: { crop: potato, market: mumbai }
  then:                  # the facts the door replies with
    price: { modal: 3679, min: 3380, max: 3978, unit: quintal }
```

- `when` is what was asked. A door reads the request, then finds the row.
- `then` is the facts. A row has `then` or `error`. Only a `rejected` row may
  have both, when the refusal carries facts (such as the ticket of a grievance
  already open).
- Names are plain words (`potato`, `mumbai`), not a provider's codes. Each door
  turns them into its own codes.

## The three cases

| Case | Meaning | What a good system does |
|---|---|---|
| `good` | A clean, full answer | Uses the facts as given |
| `yellow` | An answer, but something is off: old, partial, odd, or a status still in progress | Uses it, and tells the farmer what is off |
| `bad` | No usable answer: nothing found, an error, or no reply | Says it has no answer. It never makes one up |

## Errors

`error` names what went wrong. Each door sends its system's real reply for it.

| Error | Meaning |
|---|---|
| `empty` | The provider answers, but has nothing for this ask |
| `not_found` | The id or record asked for does not exist |
| `rejected` | The provider refuses the request, such as a wrong OTP |
| `unavailable` | The provider fails, such as a server error |
| `timeout` | The provider does not reply in time |
| `malformed` | The reply does not fit the format |

`rejected` can carry a `reason`, such as `wrong_otp` or `duplicate`.

## Dates

Fixed dates are written as `2026-05-12`. A date that moves with the run is
written from today: `today`, `today-3d`, `today+5d`. The door fills it in at
run time. This keeps a "fresh" price fresh on every run.

## Rules

- Every fact is made up. Ids use ranges no real person has where we can:
  farmer ids start with `99`, phone numbers with `90000`.
- Never reuse an id. New facts get a new id.
- A row a question depends on is not changed. Add a new row instead.
