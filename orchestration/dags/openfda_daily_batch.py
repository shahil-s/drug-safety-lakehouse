"""Daily openFDA batch load (Cloud Composer / Airflow 2).

Flow: pull reports received on the logical date → raw file → BigQuery raw table → dbt build.

openFDA publishes with a lag, so each run loads the window ending 14 days before the logical date.
Re-running a date is safe: every run gets a new ingest_id, and staging de-duplicates
by report version. `dbt_build` runs only after `extract_to_raw` returns.

Composer itself is not provisioned. This file is the job it will run.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from airflow.decorators import dag, task
from airflow.operators.bash import BashOperator

default_args = {
    "owner": "data-engineering",
    "retries": 2,
    "retry_delay": timedelta(minutes=10),
}


@dag(
    dag_id="openfda_daily_batch",
    schedule="@daily",
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    default_args=default_args,
    tags=["pharmacovigilance", "openfda", "batch"],
)
def openfda_daily_batch():
    @task
    def extract_to_raw(ds: str | None = None) -> str:
        from drug_safe.config import Settings
        from drug_safe.ingestion.daily import load_daily

        if ds is None:
            raise ValueError("the daily task requires a logical date")
        return load_daily(date.fromisoformat(ds), Settings.from_env())

    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command="cd /home/airflow/gcs/dags/dbt && dbt build --select staging",
    )

    extract_to_raw() >> dbt_build


openfda_daily_batch()
