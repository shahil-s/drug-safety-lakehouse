# Roadmap

Each phase ends with something demo-able and documented.

## Phase 1: Platform foundation (built on openFDA FAERS)
- [ ] GCP project, billing alert, Terraform state bucket
- [x] Terraform: buckets (raw/curated), BigQuery datasets per layer, service accounts, Pub/Sub topic + DLQ
- [x] openFDA client with paging, retries, checksums and audit records
- [x] Audit table (expected / received / rejected counts, reconciliation)
- [x] Load raw files from GCS into BigQuery raw with an audit row per load
- [x] dbt staging for FAERS (reports, drugs, reactions) with version de-duplication
- [x] CI: ruff, pytest, dbt parse, terraform fmt/validate, secret scan
- [ ] Cost controls: budget alert, labels, max-bytes-billed

## Phase 2: Commercial ingestion, containers and orchestration
- [ ] config/sources.yaml + generic loader (NPPES, Part D prescribers, Part D spending, Open Payments, NDC directory, openFDA labels). The NDC product file is fetched and landed; the other sources are not.
- [ ] Event-driven file loads: raw bucket → Eventarc → Cloud Run function → BigQuery raw
- [ ] Dockerfile; image in Artifact Registry; ingestion as Cloud Run jobs
- [ ] Cloud Workflows: ingest → load → dbt build, retries and alerts; Cloud Scheduler trigger
- [ ] dbt source freshness on all raw sources
- [ ] CD in GitHub Actions with Workload Identity Federation (no keys): build/push image, deploy jobs and workflow, terraform plan/apply
- [x] ADR-0004 Orchestration: Workflows + Cloud Run vs Composer
- [x] ADR-0005 Config-driven ingestion
- [x] ADR-0006 Public data as vendor-data stand-ins (mapping and limits)

## Phase 3: Large files with Spark
- [ ] Part D and Open Payments processing on Dataproc Serverless (CSV → Parquet, partitioned), developed locally with PySpark
- [ ] Compare with a direct BigQuery load; document the trade-off

## Phase 4: Master data and HCP 360
- [ ] HCP master from NPPES with dbt snapshot (SCD Type 2: address and specialty changes)
- [ ] HCO (organizations) from NPPES entity type 2
- [ ] Product master from NDC (brand vs generic, product families)
- [ ] HCP 360 model joining master, prescribing, payments and CRM activity on NPI; match-rate metrics
- [ ] Dataplex (Knowledge Catalog): lineage, catalog entries, data quality scan
- [ ] Policy tags + masking on HCP contact fields; Secret Manager for keys
- [x] ADR-0007 HCP master data approach

## Phase 5: Commercial analytics marts
- [ ] Brand performance: claims and 30-day fills by brand, specialty, geography, year (TRx stand-in)
- [ ] Market share within therapeutic classes
- [ ] HCP segmentation (deciles by prescribing volume and growth)
- [ ] Payments vs prescribing view (with a correlation-not-causation note)
- [ ] Generic entry / loss-of-exclusivity view using NDC data
- [ ] Optional: Looker Studio or Tableau Public dashboard

## Phase 6: Omnichannel activity streaming and reverse ETL
- [ ] Synthetic CRM activity generator (calls, emails, samples, events) publishing to Pub/Sub
- [ ] Pub/Sub → BigQuery subscription with dead-letter topic
- [ ] Beam pipeline: de-duplicate, handle late events, window; local runner, short Dataflow run
- [ ] Engagement fact table joined to HCP 360
- [ ] Reverse ETL: segments and scores to a mock CRM table, changed rows only, sync log
- [x] ADR-0008 Streaming and reverse ETL design

## Phase 7: ML and MLOps on Vertex AI
- [ ] BigQuery ML baseline: predict high-growth HCPs for a brand or class
- [ ] Vertex AI Pipelines: prep → train → evaluate gate → Model Registry
- [ ] Batch scoring to BigQuery; scores flow to reverse ETL
- [ ] Drift: PSI year over year as a dbt model, with alert threshold
- [x] ADR-0009 ML platform: Vertex AI vs MLflow; Databricks → GCP mapping

## Phase 8: GenAI pre-call briefing assistant
- [ ] Embed openFDA drug labels into BigQuery vector search
- [ ] Assistant: "Brief me on Dr. X for brand Y" combining HCP 360 facts (SQL tool) and label content (RAG), with citations
- [ ] Guardrails: on-label content only, no medical advice, human review, logging
- [ ] Evaluation set (retrieval hit rate, groundedness, factual accuracy of HCP facts)
- [x] ADR-0010 Assistant design and vector store choice

## Phase 9: Consulting-style deliverables and polish
- [ ] Vendor data onboarding playbook (reusable accelerator: intake checklist, config template, tests, audit)
- [ ] docs/cost.md: monthly cost per component; billing export to BigQuery
- [x] docs/glossary.md: commercial pharma terms (HCP, HCO, TRx, NRx, NBRx, deciles, call plan, NBA, IC)
- [ ] Architecture diagram, README polish, 3-minute demo video

## Safety module (frozen)
- Built FAERS ingestion, audit trail and dbt staging remain as reference.

## Later
- [ ] Streaming FAERS, FAERS quarterly files
- [ ] RxNorm mapping, PRR/ROR signal detection
- [ ] Synthea → OMOP on Dataproc, ClinicalTrials.gov, PubMed literature screening
- [ ] Medicaid State Drug Utilization data
