# ADR-0008 — Streaming CRM activity and reverse ETL

- **Status:** Proposed
- **Date:** 2026-12-11

## Context
Commercial analytics uses what reps do (calls, emails, samples, events) as well as what HCPs prescribe. That activity arrives continuously. A consultancy also sends segments and scores back to the CRM (reverse ETL), the way a project would push to Veeva. This repo has no Veeva tenant and no real call activity. Pub/Sub and a dead-letter topic already exist for the unused FAERS streaming path.

## Decision
A generator in this repo publishes synthetic CRM events to Pub/Sub. Delivery is at-least-once. Writers are idempotent on the event id, so a redelivery does not create a second activity row.

- A BigQuery subscription lands the raw event. A dead-letter topic takes messages that still fail after the maximum delivery attempts.
- An Apache Beam pipeline de-duplicates, holds late events inside a window, and writes the engagement fact. Develop and test on the local runner. A short Dataflow run is for the demo only.
- Replay uses the subscription's retained messages first, then the raw table. Raw is not edited to "fix" a replay.
- Reverse ETL writes segments and scores to a mock CRM table in BigQuery. It sends changed rows only and appends a sync log (what was sent, when, and the key).
- Field ownership: the lakehouse writes segment and score columns. It does not write call notes, samples, or other fields the CRM owns. The generator is the only writer of activity events.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| Batch CSV of fake calls | Simple | Does not exercise late events, de-duplication, or dead-letter |
| Streaming into the CRM's real object model | Closest to Veeva | No tenant; mixes lakehouse-owned and CRM-owned fields |
| Pub/Sub, idempotent raw write, mock CRM table | Shows at-least-once, replay, and reverse ETL without a vendor tenant | The activity is synthetic and must be labeled as such |

## Consequences
- Engagement metrics are demo data. They are not a rep's performance.
- The FAERS streaming design in `pipelines/dataflow/README.md` stays as later work. This ADR is the commercial stream.
- Dataflow is off except for the short demo run (see `docs/cost.md`).
