# ADR-0004 — Orchestration with Cloud Workflows and Cloud Run

- **Status:** Proposed
- **Date:** 2026-12-11

## Context
The commercial hub needs a daily path: ingest a source, load raw, build dbt, retry on failure, and alert.
A small Cloud Composer environment costs about $500 a month whether or not a DAG is running.
This repo already has an Airflow DAG for the FAERS daily load (`orchestration/dags/openfda_daily_batch.py`). Composer is not provisioned, so that DAG does not run on a schedule.

ADR-0001 named Cloud Composer as the orchestrator. This record revisits that choice for cost.

## Decision
Run containerized jobs on Cloud Run, ordered by Cloud Workflows, triggered by Cloud Scheduler.

- One workflow step per stage: ingest, load raw, `dbt build`.
- Retries live on the workflow steps. A failed step alerts; the next step does not start.
- The Airflow DAG stays in the repo as the documented alternative. Switching back means deploying that DAG, not rewriting the load.

Move to Composer when there are many cross-dependent pipelines, long backfills, or a team that already operates Airflow and can justify the fixed cost.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| Cloud Composer | Rich scheduling, the DAG already exists, familiar to Airflow shops | About $500 a month fixed for a small environment |
| Cloud Scheduler calling Cloud Run directly | Fewest services | No stage order, retry policy, or single run history across ingest, load, and dbt |
| Cloud Workflows + Cloud Run jobs | Scale to zero, step retries, one definition of the daily path | Less backfill UI than Airflow; the image must contain Python and dbt |

## Consequences
- Idle orchestration cost stays near zero. Dataflow, Dataproc, and Vertex AI endpoints stay off except for demos.
- The job image, the workflow, and the scheduler are new infrastructure. They are not built yet.
- The FAERS DAG remains a valid way to run that one load if Composer is ever turned on.
