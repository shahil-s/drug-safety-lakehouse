"""Land one delimited source file and record the run.

The bytes are stored unchanged. Parsing only decides the audit counts. A second
call with the same ingest id fails, and the first file stays in place.
"""

from __future__ import annotations

from pathlib import Path

from drug_safe.common.audit import AuditLogger, AuditRecord
from drug_safe.ingestion.delimited import parse_delimited
from drug_safe.ingestion.raw_writer import RawWriter
from drug_safe.ingestion.sources import Source


def load_delimited_bytes(
    source: Source,
    data: bytes,
    raw_root: str,
    actor: str,
    audit_path: Path,
    run_id: str,
) -> AuditRecord:
    """Write `data` under the source name and append one audit record.

    `run_id` is an argument so a test can force the same path twice. A header
    that does not match the source fails the run after the bytes are stored.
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
    try:
        writer = RawWriter(raw_root)
        path = f"{writer.root}/{source.name}/ingest_id={run_id}/{source.filename}"
        audit.output_files.append(writer.write(path, data))
        parsed = parse_delimited(data.decode("utf-8"), source.required_field, source.delimiter)
        audit.records_expected = len(parsed.rows) + len(parsed.rejected)
        audit.records_received = len(parsed.rows)
        audit.records_rejected = len(parsed.rejected)
        audit.finish("SUCCEEDED")
    except Exception as exc:
        audit.finish("FAILED", error=repr(exc))
        raise
    finally:
        AuditLogger(audit_path).write(audit)
    return audit
