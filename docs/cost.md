# Cost

Monthly cost is not measured yet. Fill the amount column from a billing export to BigQuery once that export exists. Until then, the guardrail is the control that keeps the component off or small. Cloud Composer is the one figure already known, and it is why Composer is not the scheduler (ADR-0004).

| Component | Pricing unit | Expected monthly cost | Guardrail |
|---|---|---|---|
| BigQuery storage | GB-month | Not measured | Limited geography and one to two years of files |
| BigQuery queries | Bytes scanned | Not measured | Partition and cluster; set max-bytes-billed on queries |
| Cloud Storage | GB-month | Not measured | Lifecycle to a colder class; raw stays append-only |
| Cloud Run jobs and functions | vCPU-second, requests | Not measured | Scale to zero |
| Cloud Workflows | Steps | Not measured | One daily workflow |
| Cloud Scheduler | Jobs | Not measured | One schedule |
| Pub/Sub | Message volume | Not measured | Synthetic CRM volume only |
| Dataflow | vCPU-hour | Not measured | Short demo runs only |
| Dataproc Serverless | Data Compute Unit | Not measured | Demo runs only; develop locally first |
| Vertex AI training and batch prediction | Node-hour or token, depending on the job | Not measured | No always-on endpoint; run for a demo, then stop |
| BigQuery vector search | Storage and queries | Not measured | Drug-label corpus only |
| Gemini | Tokens | Not measured | Demo prompts only |
| Cloud Composer | Environment-hour | About $500 if a small environment is left on | Not provisioned. The Airflow DAG is the alternative |
| Budget alert | Alert threshold | Not a cost | Alert only. It does not stop spend. Tear down with Terraform when the demo is over |

## Billing export

Not built. The export would land in BigQuery so this table can be refreshed from usage instead of guessed.
