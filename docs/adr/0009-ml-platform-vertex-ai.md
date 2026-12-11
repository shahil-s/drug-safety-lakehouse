# ADR-0009 — ML platform: Vertex AI, and the MLflow / Databricks mapping

- **Status:** Proposed
- **Date:** 2026-12-11

## Context
Targeting models for a brand team need a baseline, a training pipeline with an evaluate gate, a registry, batch scores, and a drift check. Many pharma teams run this on Databricks with MLflow. This project stays on GCP (ADR-0001) and does not run MLflow as the system of record.

## Decision
Vertex AI is the ML platform.

- A BigQuery ML model is the baseline: predict which HCPs are high-growth for a brand or class, using the Part D stand-in.
- Vertex AI Pipelines then runs prep, train, and an evaluate gate. A model that fails the gate is not registered.
- Passed models go to Vertex AI Model Registry. Scoring is a batch job that writes scores to BigQuery. Scores flow to reverse ETL (ADR-0008).
- Drift is population stability index (PSI), year over year, as a dbt model with an alert threshold. It is not a live endpoint monitor, because scoring is batch.
- No always-on prediction endpoint.

Where a Databricks and MLflow design would land on this platform:

| Databricks / MLflow | This platform |
|---|---|
| MLflow Tracking | Vertex AI Experiments |
| MLflow Model Registry | Vertex AI Model Registry |
| Databricks jobs | Vertex AI Pipelines, with Cloud Workflows for the non-ML steps |
| Delta Lake | BigQuery tables, or Iceberg via BigLake when that format is adopted |
| Spark | Dataproc Serverless for large files, or BigQuery SQL when the data is already warehouse-shaped |

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| MLflow on GCP as the primary registry | Familiar to Databricks teams | A second control plane; not what this project operates |
| BigQuery ML only | Fast baseline, no pipeline to run | No evaluate gate or registry |
| Vertex AI plus a written mapping | One registry, and a clear answer to "how would this look on Databricks?" | The mapping is documentation until someone runs the other stack |

## Consequences
- A hand-off can translate a Databricks design onto this platform without adding Databricks to the bill.
- PSI in dbt will miss feature drift that a dedicated monitor would catch inside a training window. The yearly Part D grain is the reason PSI is year over year.
- Training and batch scoring run for demos, then stop.
