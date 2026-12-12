"""Append parsed openFDA rows and one audit record.

`raw_load` decides which lines are rows. This module only adds those rows to
`raw.openfda_adverse_events` and one row to `audit.pipeline_runs`. A second
call adds more rows and leaves the earlier rows in place. The BigQuery client
is built only inside `BigQueryRowWriter`. The storage client is built only
inside `GcsObjectReader`. Tests pass a fake writer and, for a `gs://` path, a
fake reader.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Protocol

from drug_safe.common.audit import AuditRecord
from drug_safe.ingestion.raw_load import RawLoad, load_jsonl

RAW_TABLE = "raw.openfda_adverse_events"
AUDIT_TABLE = "audit.pipeline_runs"
# Streaming insert treats a dict as a RECORD. These columns are JSON.
JSON_COLUMNS = {
    RAW_TABLE: ("payload",),
    AUDIT_TABLE: ("parameters", "output_files"),
}


class RowWriter(Protocol):
    """Adds rows to a table. Implementations must not delete or replace existing rows."""

    def append(self, table: str, rows: list[dict]) -> None:
        """Add `rows` to `table`."""


class ObjectReader(Protocol):
    """Reads one object. Implementations must not delete or overwrite it."""

    def read_bytes(self, path: str) -> bytes:
        """Return the object bytes. Raise when the object cannot be read."""


class LocalObjectReader:
    """Reads a local file. A `gs://` path fails before any bytes are returned."""

    def read_bytes(self, path: str) -> bytes:
        if path.startswith("gs://"):
            raise ValueError(
                "append_run reads a local JSONL file. Pass a GCS reader for a gs:// object."
            )
        return Path(path).read_bytes()


class GcsObjectReader:
    """Downloads one GCS object. The storage client is created on the first read."""

    def read_bytes(self, path: str) -> bytes:
        bucket_name, blob_name = _gcs_object(path)
        from google.cloud import storage  # imported lazily so tests need no GCP libs

        blob = storage.Client().bucket(bucket_name).blob(blob_name)
        return blob.download_as_bytes()


def _gcs_object(path: str) -> tuple[str, str]:
    """Split `gs://bucket/object` into a bucket and an object name."""
    rest = path.removeprefix("gs://")
    bucket_name, sep, blob_name = rest.partition("/")
    if rest == path or not bucket_name or sep == "" or blob_name == "":
        raise ValueError(f"not a gs:// object: {path}")
    return bucket_name, blob_name


def rows_for_streaming_insert(table: str, rows: list[dict]) -> list[dict]:
    """Copy `rows` and encode this table's JSON columns as strings.

    `insert_rows_json` rejects a dict in a JSON column with "not a record".
    The caller's row objects are left unchanged.
    """
    columns = JSON_COLUMNS.get(table, ())
    encoded: list[dict] = []
    for row in rows:
        item = dict(row)
        for key in columns:
            value = item.get(key)
            if value is not None and not isinstance(value, str):
                item[key] = json.dumps(value, ensure_ascii=False, sort_keys=True)
        encoded.append(item)
    return encoded


def audit_row(record: AuditRecord) -> dict:
    """One `audit.pipeline_runs` row. Counts come from the record as it stands."""
    return {
        "run_id": record.run_id,
        "pipeline": record.pipeline,
        "actor": record.actor,
        "source": record.source,
        "parameters": record.parameters,
        "started_at": record.started_at,
        "ended_at": record.ended_at,
        "status": record.status,
        "records_expected": record.records_expected,
        "records_received": record.records_received,
        "records_rejected": record.records_rejected,
        "reconciled": record.reconciled,
        "output_files": record.output_files,
        "error": record.error,
    }


def append_load(load: RawLoad, audit: AuditRecord, writer: RowWriter) -> None:
    """Copy this load's counts onto `audit`, then append the raw rows and one audit row.

    The raw rows are the same dicts `load` holds, including `payload`. An empty
    load still writes the audit row so a run that rejected every line is recorded.
    """
    audit.records_received = load.records_received
    audit.records_rejected = load.records_rejected
    if load.rows:
        writer.append(RAW_TABLE, load.rows)
    writer.append(AUDIT_TABLE, [audit_row(audit)])


def append_run(
    audit: AuditRecord,
    writer: RowWriter,
    reader: ObjectReader | None = None,
) -> None:
    """Append every file on this run, then one audit row.

    The counts already on `audit` come from the API. A report with no
    safetyreportid never enters the file, so those rejects must stay.
    `append_load` replaces both counts with one file's parse result and writes
    an audit row per call. A run may have several part files and must write one
    audit row, so this function parses the files and only moves lines that fail
    parsing from received to rejected.

    `reader` defaults to a local reader. That reader refuses a `gs://` path
    before any append. A cloud run passes `GcsObjectReader`. Rows are appended
    only after every object has been read, so a missing object leaves the
    tables unchanged.
    """
    source = reader if reader is not None else LocalObjectReader()
    rows: list[dict] = []
    file_rejected = 0
    for item in audit.output_files:
        path = str(item["path"])
        load = load_jsonl(source.read_bytes(path).decode("utf-8"))
        rows.extend(load.rows)
        file_rejected += load.records_rejected
    if file_rejected > audit.records_received:
        raise ValueError(
            f"file parser rejected {file_rejected} lines "
            f"but the run received {audit.records_received}"
        )
    audit.records_received -= file_rejected
    audit.records_rejected += file_rejected
    if rows:
        writer.append(RAW_TABLE, rows)
    writer.append(AUDIT_TABLE, [audit_row(audit)])


class BigQueryRowWriter:
    """Streaming insert into BigQuery. Inserts add rows and do not replace the table."""

    def __init__(self, project: str) -> None:
        self.project = project

    def append(self, table: str, rows: list[dict]) -> None:
        from google.cloud import bigquery  # imported lazily so tests need no GCP libs

        client = bigquery.Client(project=self.project)
        encoded = rows_for_streaming_insert(table, rows)
        errors = client.insert_rows_json(f"{self.project}.{table}", encoded)
        if errors:
            raise RuntimeError(errors)
