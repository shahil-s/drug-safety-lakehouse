import json
from datetime import date
from pathlib import Path

import pytest

from drug_safe.common.audit import AuditRecord
from drug_safe.ingestion.bq_append import (
    AUDIT_TABLE,
    RAW_TABLE,
    GcsObjectReader,
    _gcs_object,
    append_load,
    append_run,
    rows_for_streaming_insert,
)
from drug_safe.ingestion.raw_load import RawLoad, RejectedLine
from drug_safe.ingestion.raw_writer import RawWriter


class MemoryWriter:
    """Records appended rows in order. A second append extends the list."""

    def __init__(self) -> None:
        self.tables: dict[str, list[dict]] = {}

    def append(self, table: str, rows: list[dict]) -> None:
        self.tables.setdefault(table, []).extend(rows)


def _audit() -> AuditRecord:
    return AuditRecord(
        pipeline="openfda_drug_event_batch",
        actor="test",
        source="openfda:drug/event",
        parameters={"start": "2024-01-02", "end": "2024-01-02"},
        run_id="run-1",
        records_expected=2,
    )


def test_payload_is_appended_unchanged():
    payload = {"safetyreportid": "123", "patient": {"reaction": [{"reactionmeddrapt": "Nausea"}]}}
    load = RawLoad(
        rows=[
            {
                "_ingest_id": "run-1",
                "_source_url": "https://api.fda.gov/drug/event.json",
                "_fetched_at": "2024-01-02T00:00:00.000Z",
                "payload": payload,
            }
        ],
        rejected=[],
    )
    writer = MemoryWriter()

    append_load(load, _audit(), writer)

    stored = writer.tables[RAW_TABLE][0]
    assert stored["payload"] == payload
    assert stored["payload"] is payload


def test_second_append_keeps_the_first_run():
    def row(ingest_id: str, report_id: str) -> dict:
        return {
            "_ingest_id": ingest_id,
            "_source_url": "https://api.fda.gov/drug/event.json",
            "_fetched_at": "2024-01-02T00:00:00.000Z",
            "payload": {"safetyreportid": report_id},
        }

    writer = MemoryWriter()
    first = _audit()
    second = _audit()
    second.run_id = "run-2"
    append_load(RawLoad(rows=[row("run-1", "123")], rejected=[]), first, writer)
    append_load(RawLoad(rows=[row("run-2", "456")], rejected=[]), second, writer)

    stored = writer.tables[RAW_TABLE]
    assert [item["_ingest_id"] for item in stored] == ["run-1", "run-2"]
    assert stored[0]["payload"] == {"safetyreportid": "123"}


def test_audit_row_records_the_rejected_count():
    load = RawLoad(
        rows=[],
        rejected=[RejectedLine(line_number=1, reason="invalid json", text="not-json")],
    )
    audit = _audit()
    audit.records_expected = 1
    writer = MemoryWriter()

    append_load(load, audit, writer)

    assert RAW_TABLE not in writer.tables
    stored = writer.tables[AUDIT_TABLE][0]
    assert stored["run_id"] == "run-1"
    assert stored["records_received"] == 0
    assert stored["records_rejected"] == 1
    assert stored["reconciled"] is True


def _written_part(tmp_path, ingest_id: str, record: dict, part: int = 0) -> dict:
    raw = RawWriter(str(tmp_path))
    path = raw.partition_path(ingest_id, date(2024, 1, 2), date(2024, 1, 2), part)
    data = raw.to_jsonl([record], ingest_id, "https://api.fda.gov/drug/event.json")
    return raw.write(path, data)


def test_run_appends_the_payload_and_keeps_the_api_reject(tmp_path):
    payload = {"safetyreportid": "123", "patient": {"reaction": [{"reactionmeddrapt": "Nausea"}]}}
    audit = _audit()
    audit.records_expected = 2
    audit.records_received = 1
    audit.records_rejected = 1
    audit.output_files.append(_written_part(tmp_path, "run-1", payload))
    writer = MemoryWriter()

    append_run(audit, writer)

    stored = writer.tables[RAW_TABLE][0]
    assert stored["payload"] == payload
    audit_stored = writer.tables[AUDIT_TABLE]
    assert len(audit_stored) == 1
    assert audit_stored[0]["records_received"] == 1
    assert audit_stored[0]["records_rejected"] == 1
    assert audit_stored[0]["reconciled"] is True


def test_a_bad_file_line_moves_from_received_to_rejected(tmp_path):
    written = _written_part(tmp_path, "run-1", {"safetyreportid": "123"})
    with Path(written["path"]).open("a", encoding="utf-8") as handle:
        handle.write("not-json\n")
    audit = _audit()
    audit.records_expected = 3
    audit.records_received = 2
    audit.records_rejected = 1
    audit.output_files.append(written)
    writer = MemoryWriter()

    append_run(audit, writer)

    assert len(writer.tables[RAW_TABLE]) == 1
    stored = writer.tables[AUDIT_TABLE][0]
    assert stored["records_received"] == 1
    assert stored["records_rejected"] == 2
    assert stored["reconciled"] is True


def test_a_run_with_no_file_still_writes_one_audit_row():
    audit = _audit()
    audit.records_expected = 1
    audit.records_received = 0
    audit.records_rejected = 1
    writer = MemoryWriter()

    append_run(audit, writer)

    assert RAW_TABLE not in writer.tables
    stored = writer.tables[AUDIT_TABLE][0]
    assert stored["records_received"] == 0
    assert stored["records_rejected"] == 1


def test_two_part_files_append_once_and_keep_both_payloads(tmp_path):
    first = {"safetyreportid": "123"}
    second = {"safetyreportid": "456"}
    audit = _audit()
    audit.records_expected = 2
    audit.records_received = 2
    audit.output_files.append(_written_part(tmp_path, "run-1", first, part=0))
    audit.output_files.append(_written_part(tmp_path, "run-1", second, part=1))
    writer = MemoryWriter()

    append_run(audit, writer)

    stored = writer.tables[RAW_TABLE]
    assert [row["payload"] for row in stored] == [first, second]
    assert len(writer.tables[AUDIT_TABLE]) == 1


def test_a_gcs_path_is_refused_before_any_append():
    audit = _audit()
    audit.records_received = 1
    audit.output_files.append({"path": "gs://bucket/part-00000.jsonl", "sha256": "abc", "bytes": 1})
    writer = MemoryWriter()

    with pytest.raises(ValueError, match="local JSONL"):
        append_run(audit, writer)

    assert writer.tables == {}


class MemoryReader:
    """Returns canned object bytes. A missing path raises before any append."""

    def __init__(self, files: dict[str, bytes]) -> None:
        self.files = files

    def read_bytes(self, path: str) -> bytes:
        try:
            return self.files[path]
        except KeyError as exc:
            raise FileNotFoundError(path) from exc


def _jsonl(ingest_id: str, record: dict) -> bytes:
    return RawWriter("gs://bucket").to_jsonl(
        [record], ingest_id, "https://api.fda.gov/drug/event.json"
    )


def _gcs_audit(
    path: str, received: int, rejected: int = 0, expected: int | None = None
) -> AuditRecord:
    audit = _audit()
    audit.records_expected = received + rejected if expected is None else expected
    audit.records_received = received
    audit.records_rejected = rejected
    audit.output_files.append({"path": path, "sha256": "abc", "bytes": 1})
    return audit


def test_append_run_gcs_object_appends_the_payload_and_one_audit_row():
    path = "gs://bucket/openfda/part-00000.jsonl"
    payload = {"safetyreportid": "123", "patient": {"reaction": [{"reactionmeddrapt": "Nausea"}]}}
    audit = _gcs_audit(path, received=1)
    writer = MemoryWriter()

    append_run(audit, writer, MemoryReader({path: _jsonl("run-1", payload)}))

    stored = writer.tables[RAW_TABLE]
    assert stored[0]["payload"] == payload
    assert len(writer.tables[AUDIT_TABLE]) == 1
    assert writer.tables[AUDIT_TABLE][0]["records_received"] == 1
    assert writer.tables[AUDIT_TABLE][0]["records_rejected"] == 0
    assert writer.tables[AUDIT_TABLE][0]["reconciled"] is True


def test_append_run_gcs_bad_line_moves_count_to_rejected():
    path = "gs://bucket/openfda/part-00000.jsonl"
    audit = _gcs_audit(path, received=2, rejected=1, expected=3)
    writer = MemoryWriter()
    data = _jsonl("run-1", {"safetyreportid": "123"}) + b"not-json\n"

    append_run(audit, writer, MemoryReader({path: data}))

    assert len(writer.tables[RAW_TABLE]) == 1
    stored = writer.tables[AUDIT_TABLE][0]
    assert stored["records_received"] == 1
    assert stored["records_rejected"] == 2
    assert stored["reconciled"] is True


def test_append_run_gcs_empty_object_writes_only_the_audit_row():
    path = "gs://bucket/openfda/part-00000.jsonl"
    audit = _gcs_audit(path, received=0)
    writer = MemoryWriter()

    append_run(audit, writer, MemoryReader({path: b""}))

    assert RAW_TABLE not in writer.tables
    stored = writer.tables[AUDIT_TABLE][0]
    assert stored["records_received"] == 0
    assert stored["records_rejected"] == 0


def test_append_run_two_gcs_objects_append_once_and_keep_both_payloads():
    first = "gs://bucket/openfda/part-00000.jsonl"
    second = "gs://bucket/openfda/part-00001.jsonl"
    audit = _gcs_audit(first, received=2)
    audit.output_files.append({"path": second, "sha256": "def", "bytes": 1})
    writer = MemoryWriter()
    reader = MemoryReader(
        {
            first: _jsonl("run-1", {"safetyreportid": "123"}),
            second: _jsonl("run-1", {"safetyreportid": "456"}),
        }
    )

    append_run(audit, writer, reader)

    stored = writer.tables[RAW_TABLE]
    assert [row["payload"] for row in stored] == [
        {"safetyreportid": "123"},
        {"safetyreportid": "456"},
    ]
    assert len(writer.tables[AUDIT_TABLE]) == 1


def test_append_run_second_gcs_run_keeps_the_first_rows():
    first_path = "gs://bucket/openfda/ingest_id=run-1/part-00000.jsonl"
    second_path = "gs://bucket/openfda/ingest_id=run-2/part-00000.jsonl"
    first = _gcs_audit(first_path, received=1)
    second = _gcs_audit(second_path, received=1)
    second.run_id = "run-2"
    writer = MemoryWriter()

    append_run(
        first, writer, MemoryReader({first_path: _jsonl("run-1", {"safetyreportid": "123"})})
    )
    append_run(
        second, writer, MemoryReader({second_path: _jsonl("run-2", {"safetyreportid": "456"})})
    )

    stored = writer.tables[RAW_TABLE]
    assert [row["_ingest_id"] for row in stored] == ["run-1", "run-2"]
    assert [row["payload"]["safetyreportid"] for row in stored] == ["123", "456"]
    assert len(writer.tables[AUDIT_TABLE]) == 2


def test_append_run_missing_gcs_object_appends_nothing():
    path = "gs://bucket/openfda/part-00000.jsonl"
    audit = _gcs_audit(path, received=1)
    writer = MemoryWriter()

    with pytest.raises(FileNotFoundError):
        append_run(audit, writer, MemoryReader({}))

    assert writer.tables == {}


def test_append_run_fails_before_append_when_a_later_object_is_missing():
    first = "gs://bucket/openfda/part-00000.jsonl"
    second = "gs://bucket/openfda/part-00001.jsonl"
    audit = _gcs_audit(first, received=2)
    audit.output_files.append({"path": second, "sha256": "def", "bytes": 1})
    writer = MemoryWriter()

    with pytest.raises(FileNotFoundError):
        append_run(audit, writer, MemoryReader({first: _jsonl("run-1", {"safetyreportid": "123"})}))

    assert writer.tables == {}


def test_append_run_invalid_utf8_appends_nothing():
    path = "gs://bucket/openfda/part-00000.jsonl"
    audit = _gcs_audit(path, received=1)
    writer = MemoryWriter()

    with pytest.raises(UnicodeDecodeError):
        append_run(audit, writer, MemoryReader({path: b"\xff"}))

    assert writer.tables == {}


def test_gcs_object_splits_a_bucket_and_object_name():
    assert _gcs_object("gs://bucket/openfda/part-00000.jsonl") == (
        "bucket",
        "openfda/part-00000.jsonl",
    )


@pytest.mark.parametrize("path", ["gs://bucket", "gs://bucket/", "data/raw/part.jsonl"])
def test_gcs_reader_rejects_a_path_that_is_not_an_object(path: str):
    with pytest.raises(ValueError, match="not a gs:// object"):
        GcsObjectReader().read_bytes(path)


def test_streaming_insert_sends_payload_as_a_json_string():
    payload = {"safetyreportid": "123", "patient": {"reaction": [{"reactionmeddrapt": "Nausea"}]}}
    row = {
        "_ingest_id": "run-1",
        "_source_url": "https://api.fda.gov/drug/event.json",
        "_fetched_at": "2024-01-02T00:00:00.000+00:00",
        "payload": payload,
    }

    encoded = rows_for_streaming_insert(RAW_TABLE, [row])

    assert encoded[0]["payload"] == json.dumps(payload, ensure_ascii=False, sort_keys=True)
    assert json.loads(encoded[0]["payload"]) == payload
    assert row["payload"] is payload
    assert encoded[0]["_ingest_id"] == "run-1"


def test_streaming_insert_encodes_audit_json_columns():
    row = audit_row = {
        "run_id": "run-1",
        "parameters": {"start": "2024-01-02"},
        "output_files": [{"path": "data/raw/part.jsonl", "sha256": "abc"}],
        "records_received": 1,
        "reconciled": True,
        "error": None,
    }

    encoded = rows_for_streaming_insert(AUDIT_TABLE, [row])

    assert encoded[0]["parameters"] == json.dumps(row["parameters"], sort_keys=True)
    assert encoded[0]["output_files"] == json.dumps(row["output_files"], sort_keys=True)
    assert encoded[0]["records_received"] == 1
    assert encoded[0]["reconciled"] is True
    assert encoded[0]["error"] is None
    assert audit_row["parameters"] == {"start": "2024-01-02"}
