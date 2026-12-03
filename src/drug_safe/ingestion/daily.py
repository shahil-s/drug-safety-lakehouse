"""One day's openFDA load for the daily batch.

The Airflow task calls `load_daily`. A reconciled load returns the run id so
the caller can build staging. A load that does not reconcile raises, and the
staging build does not start. Tests pass a fake client and writer.
"""

from __future__ import annotations

from datetime import date, timedelta

from drug_safe.config import Settings
from drug_safe.ingestion.bq_append import RowWriter
from drug_safe.ingestion.cli import run, writer_for
from drug_safe.ingestion.openfda_client import OpenFDAClient

LAG_DAYS = 14


def received_on(logical_date: date, lag_days: int = LAG_DAYS) -> date:
    """The openFDA received date for a daily run. FDA publishes with this lag."""
    return logical_date - timedelta(days=lag_days)


def load_daily(
    logical_date: date,
    settings: Settings,
    client: OpenFDAClient | None = None,
    row_writer: RowWriter | None = None,
) -> str:
    """Append one received date and return the run id.

    `row_writer` defaults to BigQuery when `GCP_PROJECT` is set. The daily job
    refuses to run without a writer, so a missing project fails before staging.
    """
    if row_writer is None:
        row_writer = writer_for(settings)
    if row_writer is None:
        raise ValueError("GCP_PROJECT is required for the daily BigQuery load")
    window = received_on(logical_date)
    audit = run(window, window, None, settings, row_writer, client)
    if not audit.reconciled:
        raise ValueError(f"Run {audit.run_id} did not reconcile record counts")
    return audit.run_id
