import json

import pytest

from drug_safe.ingestion.file_load import load_delimited_bytes
from drug_safe.ingestion.sources import Source

NDC = Source(
    name="fda_ndc_product",
    loader="delimited_file",
    url="https://example.test/ndc.zip",
    filename="product.txt",
    required_field="PRODUCTNDC",
)
FILE = b"PRODUCTID\tPRODUCTNDC\tPROPRIETARYNAME\n1\t0001-0001\tBrand\n2\t\tNoNdc\n"


def test_load_writes_the_original_bytes_and_one_audit_row(tmp_path):
    audit_path = tmp_path / "audit.jsonl"

    audit = load_delimited_bytes(NDC, FILE, str(tmp_path / "raw"), "ci", audit_path, "run-1")

    stored = tmp_path / "raw/fda_ndc_product/ingest_id=run-1/product.txt"
    assert stored.read_bytes() == FILE
    assert audit.status == "SUCCEEDED"
    assert audit.records_expected == 2
    assert audit.records_received == 1
    assert audit.records_rejected == 1
    assert audit.reconciled is True
    saved = json.loads(audit_path.read_text())
    assert saved["source"] == "fda_ndc_product"
    assert saved["output_files"][0]["bytes"] == len(FILE)
    assert len(audit_path.read_text().splitlines()) == 1


def test_the_same_ingest_does_not_overwrite_the_file(tmp_path):
    raw = tmp_path / "raw"
    audit_path = tmp_path / "audit.jsonl"
    load_delimited_bytes(NDC, FILE, str(raw), "ci", audit_path, "run-1")

    with pytest.raises(FileExistsError):
        load_delimited_bytes(NDC, b"changed\n", str(raw), "ci", audit_path, "run-1")

    stored = raw / "fda_ndc_product/ingest_id=run-1/product.txt"
    assert stored.read_bytes() == FILE
    lines = audit_path.read_text().splitlines()
    assert len(lines) == 2
    assert json.loads(lines[1])["status"] == "FAILED"
