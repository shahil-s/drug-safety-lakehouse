# Pharma Commercial Data Hub

**A governed lakehouse on Google Cloud for HCP 360, brand analytics, targeting, and a GenAI assistant for sales reps, with a pharmacovigilance (FAERS) safety module.**

> Portfolio project. Public CMS, NPPES, FDA, and openFDA data, plus synthetic CRM events. No patient-level data.
>
> In the repo now: Terraform for the dev lakehouse (buckets, datasets, service accounts, Pub/Sub and a dead-letter topic, resource labels), the openFDA FAERS client, checksummed raw files, an audit row per run, a streaming insert from local or `gs://` JSONL into BigQuery, a fetch that lands the FDA NDC product file from `config/sources.yaml`, dbt staging for FAERS, CI, and an Airflow DAG that is not scheduled. ADRs 0004–0010 record the rest of the commercial design and are not built.
>
> Not in the repo: a billing budget alert, max-bytes-billed, Cloud Composer, and the commercial work after the NDC product fetch (other sources, orchestration, marts, and the assistant).
>
> Current status is in [`docs/roadmap.md`](docs/roadmap.md).

---

## Why this project

Consultancies that serve pharma brand and commercial teams deliver a governed path from vendor data and CRM activity to a healthcare-professional (HCP) profile, brand measures, a targeting list, and something a sales rep can read before a call. This project is that platform, built so the pieces can be shown and replaced.

Paid feeds are not available here. Public files stand in for them, and the mapping and its limits are in [ADR-0006](docs/adr/0006-public-data-as-vendor-stand-ins.md). A real engagement would change the source config, not the lakehouse shape, where the grain matches.

The openFDA FAERS ingestion, audit trail, and dbt staging stay as a frozen safety module. They show how a medical-affairs context can sit beside the commercial model. New FAERS work (quarterly files, streaming, signal detection) is later, not the current build.

## Architecture

The diagram is the target. What runs today is the FAERS batch path into the same raw, staging, and audit datasets, a fetch that lands the FDA NDC product file from `config/sources.yaml`, and the Airflow DAG as an alternative scheduler that is not deployed.

```mermaid
flowchart TB
    subgraph sources [Sources]
        nppes[NPPES]
        partd[CMS Part D]
        payments[CMS Open Payments]
        ndc[FDA NDC Directory]
        labels[openFDA drug labels]
        crm[Synthetic CRM events]
        faers[openFDA FAERS]
    end

    subgraph ingestion [Ingestion]
        scheduler[Cloud Scheduler] --> workflows[Cloud Workflows]
        workflows --> jobs[Cloud Run jobs]
        bucket[Raw bucket] --> eventarc[Eventarc]
        eventarc --> fn[Cloud Run function]
        spark[Dataproc Serverless]
        pubsub[Pub/Sub] --> bqsub[BigQuery subscription]
        pubsub --> dataflow[Dataflow / Beam]
    end

    subgraph lakehouse [Lakehouse]
        raw[(raw)]
        staging[(staging)]
        curated[(curated)]
        audit[(audit)]
    end

    subgraph consumers [Consumers]
        hcp[HCP 360 and marts]
        vertex[Vertex AI pipelines and batch scoring]
        assistant[Pre-call assistant]
        reverse[Reverse ETL to mock CRM]
        bi[BI]
    end

    nppes --> bucket
    ndc --> bucket
    labels --> jobs
    faers --> jobs
    partd --> spark
    payments --> spark
    crm --> pubsub
    jobs --> raw
    fn --> raw
    spark --> raw
    bqsub --> raw
    dataflow --> raw
    raw -->|dbt| staging -->|dbt| curated
    ingestion -.-> audit
    curated --> hcp
    curated --> vertex
    hcp --> assistant
    labels --> assistant
    vertex --> reverse
    hcp --> reverse
    curated --> bi
    lakehouse --- dataplex[Dataplex]
```

The Airflow DAG in `orchestration/dags/` remains the Composer alternative. Composer is not provisioned. See [ADR-0004](docs/adr/0004-orchestration-workflows-cloud-run.md).

## Data sources

| Paid source | Public stand-in | Official source |
|---|---|---|
| IQVIA Xponent (prescriptions by prescriber) | CMS Medicare Part D Prescribers, by Provider and Drug | [CMS Part D Prescribers](https://data.cms.gov/provider-summary-by-type-of-service/medicare-part-d-prescribers/medicare-part-d-prescribers-by-provider-and-drug) |
| IQVIA OneKey / Veeva OpenData (HCP master) | NPPES NPI Registry | [NPPES download](https://download.cms.gov/nppes/NPI_Files.html) |
| Industry spend / Sunshine Act | CMS Open Payments | [Open Payments](https://openpaymentsdata.cms.gov/) |
| Drug spend trends | CMS Medicare Part D Spending by Drug | [Part D spending by drug](https://data.cms.gov/summary-statistics-on-use-and-payments/medicare-medicaid-spending-by-drug/medicare-part-d-spending-by-drug) |
| Product master | FDA NDC Directory | [NDC Directory](https://www.fda.gov/drugs/drug-approvals-and-databases/national-drug-code-directory) |
| Approved label content | openFDA drug labels | [openFDA labels](https://open.fda.gov/apis/drug/label/) |
| Veeva CRM activity (calls, emails, samples) | Synthetic events from a script | Generated in this repo |
| Safety signals (medical affairs context) | openFDA FAERS | [openFDA drug events](https://open.fda.gov/apis/drug/event/) |

Limits: Part D covers Medicare only. The CMS files used here are annual. CMS suppresses small counts. None of these sources include patient-level records. Details and the swap path for a paid feed are in [ADR-0006](docs/adr/0006-public-data-as-vendor-stand-ins.md).

## Repository layout

| Path | What lives there |
|---|---|
| `src/drug_safe/` | Python package: FAERS ingestion, the NDC zip fetch, delimited file landing, audit logging, shared config. |
| `config/sources.yaml` | Source registry. The NDC fetch reads `fda_ndc_product`. |
| `pipelines/dataflow/` | Notes for a Beam pipeline. The FAERS streaming design is later; commercial CRM streaming is ADR-0008. |
| `pipelines/spark/` | Planned. Local PySpark, then Dataproc Serverless, for large CMS files. |
| `orchestration/dags/` | Airflow DAG for the FAERS daily load. Alternative scheduler, not deployed. |
| `orchestration/workflows/` | Planned. Cloud Workflows definition. |
| `functions/` | Planned. Cloud Run function for event-driven file loads. |
| `generators/crm_activity/` | Planned. Synthetic calls, emails, samples, and events. |
| `ml/` | Planned. Vertex AI pipeline and batch scoring. |
| `assistant/` | Planned. Pre-call briefing assistant. |
| `dbt/` | dbt project. FAERS staging is built. Commercial models are not. |
| `infra/terraform/` | GCP infrastructure as code. Dev environment only. |
| `Dockerfile` | Planned. Image for Cloud Run jobs. |
| `docs/adr/` | Architecture Decision Records. |
| `docs/compliance/` | ALCOA+ mapping and validation plan for the safety module. The raw and audit rules apply to the hub. |
| `docs/playbooks/` | Planned accelerator. Vendor-onboarding headings only. |
| `docs/cost.md` | Cost skeleton. Amounts are not measured yet. |
| `docs/glossary.md` | Commercial terms used in this repo. |
| `tests/` | Unit tests. They do not call live APIs or GCP. |

## Built vs planned

| Area | In the repo now | Planned |
|---|---|---|
| Lakehouse foundation | Terraform: raw and curated buckets, raw / staging / curated / audit datasets, FAERS raw table, audit table, Pub/Sub topic and dead-letter, two service accounts, labels | Prod environment, policy tags, Secret Manager, Dataplex |
| FAERS safety module | Client, raw JSONL writer, JSONL load from a local path or a `gs://` object into BigQuery, audit row, dbt staging | Frozen. Quarterly files, streaming FAERS, and signal detection are later |
| Orchestration | Airflow DAG, not scheduled | Cloud Scheduler, Workflows, Cloud Run jobs |
| Commercial data | NDC `product.txt` fetched from `config/sources.yaml` and landed unchanged, with one audit row | Other sources, Eventarc file loads, Spark on large files |
| Master data and marts | — | HCP 360, product master, brand and segment marts |
| Engagement | Pub/Sub topic from the FAERS design, unused | Synthetic CRM stream, Beam, reverse ETL |
| ML and assistant | — | BigQuery ML, Vertex AI Pipelines, pre-call assistant |
| Controls | CI: ruff, pytest, dbt parse, terraform fmt/validate, secret scan | Budget alert, max-bytes-billed, CD with Workload Identity Federation, billing export |

## Cost guardrails

Load a limited geography (a small set of states) and one to two years of files. Partition and cluster BigQuery tables. Set max-bytes-billed on queries. Run Dataflow, Dataproc, and Vertex AI for a demo, then stop them. Prefer services that scale to zero (Cloud Run, Workflows) over a Composer environment that bills while idle. Budget alerts notify; they do not cap spend. Dev infrastructure is Terraform, so an environment can be destroyed and created again. Figures and the billing-export plan are in [`docs/cost.md`](docs/cost.md).

## Quickstart

```bash
# 1. Python environment
curl -LsSf https://astral.sh/uv/install.sh | sh
git clone https://github.com/<you>/drug-safety-lakehouse.git && cd drug-safety-lakehouse

# 2. Environment and hooks
make setup

# 3. Tests and lint
make test
make lint

# 4. Small openFDA sample on local disk (no GCP)
make sample   # writes to ./data/raw/openfda/...

# 5. Terraform plan once a project and a state bucket exist
cp infra/terraform/envs/dev/terraform.tfvars.example infra/terraform/envs/dev/terraform.tfvars
make tf-plan
```

## Roadmap

See [`docs/roadmap.md`](docs/roadmap.md). An item is checked only when it is in the repo.

## Key design decisions

- [ADR-0001 — GCP as the primary platform](docs/adr/0001-gcp-primary-platform.md)
- [ADR-0002 — Medallion layers with an immutable raw zone](docs/adr/0002-medallion-immutable-raw.md)
- [ADR-0003 — Report versioning and de-duplication](docs/adr/0003-report-deduplication.md) (FAERS safety module)
- [ADR-0004 — Orchestration with Cloud Workflows and Cloud Run](docs/adr/0004-orchestration-workflows-cloud-run.md) (proposed)
- [ADR-0005 — Config-driven ingestion](docs/adr/0005-config-driven-ingestion.md) (proposed)
- [ADR-0006 — Public data as stand-ins for vendor data](docs/adr/0006-public-data-as-vendor-stand-ins.md) (proposed)
- [ADR-0007 — HCP master data](docs/adr/0007-hcp-master-data.md) (proposed)
- [ADR-0008 — Streaming CRM activity and reverse ETL](docs/adr/0008-streaming-and-reverse-etl.md) (proposed)
- [ADR-0009 — ML platform: Vertex AI, and the MLflow / Databricks mapping](docs/adr/0009-ml-platform-vertex-ai.md) (proposed)
- [ADR-0010 — Pre-call briefing assistant](docs/adr/0010-precall-assistant.md) (proposed)

## Compliance approach

See [`docs/compliance/alcoa-controls.md`](docs/compliance/alcoa-controls.md) and
[`docs/compliance/validation-plan.md`](docs/compliance/validation-plan.md).
Those documents were written for the FAERS safety module. The commercial hub keeps the same raw-zone and audit rules.

## Disclaimers

Public data only. No patient-level data.

Payments compared with prescribing show correlation, not causation.

An openFDA adverse event report does not establish that a drug caused the event. openFDA data is not validated for clinical use.

This project is a demonstration. It is not for clinical or promotional use.

## License

MIT
