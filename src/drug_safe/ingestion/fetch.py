"""Download one commercial source zip and land the named member.

The zip is the transport. The file that lands is the member named in
`config/sources.yaml`, stored unchanged by the delimited loader. A download or
unzip failure writes one failed audit row and does not call the loader. Once
the loader runs, it writes the single audit row for that attempt.

Example:
    python -m drug_safe.ingestion.fetch --source fda_ndc_product
"""

from __future__ import annotations

import argparse
import io
import logging
import time
import uuid
import zipfile
from pathlib import Path

import requests

from drug_safe.common.audit import AuditLogger, AuditRecord
from drug_safe.config import Settings
from drug_safe.ingestion.file_load import load_delimited_bytes
from drug_safe.ingestion.sources import Source, get_source

log = logging.getLogger("drug_safe.ingestion")

# Same retry policy as the openFDA client: 429 and 5xx, never other 4xx.
RETRY_STATUSES = {429, 500, 502, 503, 504}
AUDIT_PATH = Path("./data/audit/pipeline_runs.jsonl")


class SourceClient:
    """GET a source URL. Retries 429 and 5xx, and connection or timeout errors.

    The default timeout is 60 seconds. The payload is a zip, not a JSON page.
    """

    def __init__(
        self,
        session: requests.Session | None = None,
        max_retries: int = 5,
        backoff_seconds: float = 1.0,
        timeout_seconds: float = 60.0,
    ) -> None:
        self.session = session or requests.Session()
        self.max_retries = max_retries
        self.backoff_seconds = backoff_seconds
        self.timeout_seconds = timeout_seconds

    def download(self, url: str) -> bytes:
        response = self._get(url)
        response.raise_for_status()
        return response.content

    def _get(self, url: str) -> requests.Response:
        for attempt in range(self.max_retries + 1):
            is_last = attempt == self.max_retries
            try:
                response = self.session.get(url, timeout=self.timeout_seconds)
            except (requests.ConnectionError, requests.Timeout):
                if is_last:
                    raise
            else:
                if response.status_code not in RETRY_STATUSES:
                    return response
                if is_last:
                    response.raise_for_status()
                    return response
            time.sleep(self.backoff_seconds * 2**attempt)
        raise AssertionError("unreachable")


def zip_member(archive: bytes, filename: str) -> bytes:
    """Return one zip member. Other members are ignored."""
    try:
        with zipfile.ZipFile(io.BytesIO(archive)) as archive_file:
            return archive_file.read(filename)
    except KeyError as exc:
        raise ValueError(f"zip has no member {filename}") from exc


def fetch_source(
    source: Source,
    raw_root: str,
    actor: str,
    audit_path: Path,
    run_id: str | None = None,
    client: SourceClient | None = None,
) -> AuditRecord:
    """Download `source.url`, extract `source.filename`, and land those bytes.

    `run_id` is an argument so a test can force the same path twice. The loader
    still refuses to replace a file that is already there.
    """
    run_id = run_id or str(uuid.uuid4())
    client = client or SourceClient()
    try:
        log.info("downloading %s for %s", source.filename, source.name)
        data = zip_member(client.download(source.url), source.filename)
    except Exception as exc:
        audit = _failed_audit(source, actor, run_id, exc)
        AuditLogger(audit_path).write(audit)
        raise
    return load_delimited_bytes(source, data, raw_root, actor, audit_path, run_id)


def run_source(
    name: str,
    sources_text: str,
    settings: Settings,
    client: SourceClient | None = None,
    audit_path: Path | None = None,
    run_id: str | None = None,
) -> AuditRecord:
    """Fetch the named entry from the source registry."""
    source = get_source(sources_text, name)
    return fetch_source(
        source,
        settings.raw_root,
        settings.actor,
        audit_path or AUDIT_PATH,
        run_id=run_id,
        client=client,
    )


def _failed_audit(source: Source, actor: str, run_id: str, exc: Exception) -> AuditRecord:
    """One failed row for a fetch that never reached the loader.

    The pipeline name and parameters match the row the loader writes, so a
    failed download and a landed run are the same pipeline.
    """
    audit = AuditRecord(
        pipeline=f"{source.name}_batch",
        actor=actor,
        source=source.name,
        parameters={
            "url": source.url,
            "filename": source.filename,
            "required_field": source.required_field,
            "loader": source.loader,
        },
        run_id=run_id,
    )
    audit.finish("FAILED", error=repr(exc))
    return audit


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--sources", type=Path, default=Path("config/sources.yaml"))
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    settings = Settings.from_env()
    audit = run_source(args.source, args.sources.read_text(encoding="utf-8"), settings)
    log.info(
        "run %s %s: expected=%s received=%s rejected=%s reconciled=%s",
        audit.run_id,
        audit.status,
        audit.records_expected,
        audit.records_received,
        audit.records_rejected,
        audit.reconciled,
    )


if __name__ == "__main__":
    main()
