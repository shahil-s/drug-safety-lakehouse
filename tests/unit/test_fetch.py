import io
import json
import zipfile
from pathlib import Path

import pytest
import requests

from drug_safe.config import Settings
from drug_safe.ingestion.fetch import SourceClient, fetch_source, run_source, zip_member
from drug_safe.ingestion.sources import Source, get_source

ROOT = Path(__file__).resolve().parents[2]
NDC = Source(
    name="fda_ndc_product",
    loader="delimited_file",
    url="https://example.test/ndc.zip",
    filename="product.txt",
    required_field="PRODUCTNDC",
)
PRODUCT = b"PRODUCTID\tPRODUCTNDC\tPROPRIETARYNAME\n1\t0001-0001\tBrand\n2\t\tNoNdc\n"


class FakeResponse:
    def __init__(self, status_code=200, content=b""):
        self.status_code = status_code
        self.content = content

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def get(self, url, timeout=None):
        self.calls.append({"url": url, "timeout": timeout})
        return self.responses.pop(0)


def zip_bytes(members: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, payload in members.items():
            archive.writestr(name, payload)
    return buffer.getvalue()


def test_zip_member_named_file_returns_those_bytes():
    archive = zip_bytes({"product.txt": PRODUCT, "package.txt": b"other"})

    assert zip_member(archive, "product.txt") == PRODUCT


def test_zip_member_missing_member_raises():
    archive = zip_bytes({"package.txt": b"other"})

    with pytest.raises(ValueError, match="product.txt"):
        zip_member(archive, "product.txt")


def test_run_source_reads_the_registry_and_lands_product_txt(tmp_path):
    text = (ROOT / "config/sources.yaml").read_text(encoding="utf-8")
    source = get_source(text, "fda_ndc_product")
    session = FakeSession(
        [FakeResponse(content=zip_bytes({"product.txt": PRODUCT, "package.txt": b"other"}))]
    )
    client = SourceClient(session=session, backoff_seconds=0)
    settings = Settings(
        env="dev",
        gcp_project=None,
        raw_root=str(tmp_path / "raw"),
        openfda_api_key=None,
        actor="ci",
    )

    audit = run_source(
        "fda_ndc_product",
        text,
        settings,
        client=client,
        audit_path=tmp_path / "audit.jsonl",
        run_id="run-1",
    )

    stored = tmp_path / "raw/fda_ndc_product/ingest_id=run-1/product.txt"
    assert session.calls[0]["url"] == source.url
    assert session.calls[0]["timeout"] == client.timeout_seconds
    assert stored.read_bytes() == PRODUCT
    assert audit.status == "SUCCEEDED"
    assert audit.records_expected == 2
    assert audit.records_received == 1
    assert audit.records_rejected == 1
    assert audit.reconciled is True
    assert len((tmp_path / "audit.jsonl").read_text().splitlines()) == 1


def test_fetch_source_missing_member_writes_a_failed_audit_and_no_file(tmp_path):
    session = FakeSession([FakeResponse(content=zip_bytes({"package.txt": b"other"}))])

    with pytest.raises(ValueError, match="product.txt"):
        _fetch(tmp_path, session)

    stored = tmp_path / "raw/fda_ndc_product/ingest_id=run-1/product.txt"
    assert not stored.exists()
    saved = _audit_line(tmp_path)
    assert saved["status"] == "FAILED"
    assert saved["pipeline"] == "fda_ndc_product_batch"
    assert saved["source"] == "fda_ndc_product"
    assert saved["parameters"]["url"] == NDC.url
    assert saved["output_files"] == []


def test_fetch_source_corrupt_zip_writes_a_failed_audit_and_no_file(tmp_path):
    session = FakeSession([FakeResponse(content=b"not a zip")])

    with pytest.raises(zipfile.BadZipFile):
        _fetch(tmp_path, session)

    assert not (tmp_path / "raw").exists()
    assert _audit_line(tmp_path)["status"] == "FAILED"


def test_fetch_source_retries_a_server_error_then_lands_the_file(tmp_path):
    archive = zip_bytes({"product.txt": PRODUCT})
    session = FakeSession([FakeResponse(status_code=500), FakeResponse(content=archive)])

    audit = _fetch(tmp_path, session)

    assert len(session.calls) == 2
    assert audit.status == "SUCCEEDED"
    stored = tmp_path / "raw/fda_ndc_product/ingest_id=run-1/product.txt"
    assert stored.read_bytes() == PRODUCT


def test_fetch_source_not_found_does_not_retry(tmp_path):
    session = FakeSession([FakeResponse(status_code=404)])

    with pytest.raises(requests.HTTPError):
        _fetch(tmp_path, session)

    assert len(session.calls) == 1
    assert not (tmp_path / "raw").exists()
    assert _audit_line(tmp_path)["status"] == "FAILED"
    assert len((tmp_path / "audit.jsonl").read_text().splitlines()) == 1


def test_fetch_source_retries_a_connection_error_then_lands_the_file(tmp_path):
    class FlakySession(FakeSession):
        def get(self, url, timeout=None):
            self.calls.append({"url": url, "timeout": timeout})
            if len(self.calls) == 1:
                raise requests.ConnectionError("network blip")
            return self.responses.pop(0)

    session = FlakySession([FakeResponse(content=zip_bytes({"product.txt": PRODUCT}))])

    audit = _fetch(tmp_path, session)

    assert len(session.calls) == 2
    assert audit.status == "SUCCEEDED"


def test_fetch_source_gives_up_after_max_retries(tmp_path):
    session = FakeSession([FakeResponse(status_code=503), FakeResponse(status_code=503)])
    client = SourceClient(session=session, backoff_seconds=0, max_retries=1)

    with pytest.raises(requests.HTTPError):
        fetch_source(NDC, str(tmp_path / "raw"), "ci", tmp_path / "audit.jsonl", "run-1", client)

    assert len(session.calls) == 2
    assert _audit_line(tmp_path)["status"] == "FAILED"


def test_fetch_source_same_ingest_id_does_not_replace_the_file(tmp_path):
    archive = zip_bytes({"product.txt": PRODUCT})
    session = FakeSession([FakeResponse(content=archive), FakeResponse(content=archive)])
    _fetch(tmp_path, session)

    with pytest.raises(FileExistsError):
        _fetch(tmp_path, session)

    stored = tmp_path / "raw/fda_ndc_product/ingest_id=run-1/product.txt"
    assert stored.read_bytes() == PRODUCT
    lines = (tmp_path / "audit.jsonl").read_text().splitlines()
    assert len(lines) == 2
    assert json.loads(lines[1])["status"] == "FAILED"


def _fetch(tmp_path, session, run_id="run-1"):
    client = SourceClient(session=session, backoff_seconds=0)
    return fetch_source(
        NDC,
        str(tmp_path / "raw"),
        "ci",
        tmp_path / "audit.jsonl",
        run_id=run_id,
        client=client,
    )


def _audit_line(tmp_path):
    lines = (tmp_path / "audit.jsonl").read_text().splitlines()
    assert len(lines) == 1
    return json.loads(lines[0])
