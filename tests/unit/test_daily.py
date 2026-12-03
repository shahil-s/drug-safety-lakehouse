from datetime import date

import pytest

from drug_safe.config import Settings
from drug_safe.ingestion.bq_append import AUDIT_TABLE, RAW_TABLE
from drug_safe.ingestion.daily import load_daily, received_on
from drug_safe.ingestion.openfda_client import Page


class _MemoryWriter:
    def __init__(self) -> None:
        self.tables: dict[str, list[dict]] = {}

    def append(self, table: str, rows: list[dict]) -> None:
        self.tables.setdefault(table, []).extend(rows)


class _Client:
    def __init__(self, valid: list[dict], rejected: list[dict], total: int) -> None:
        self.calls: list[tuple[date, date]] = []
        self.valid = valid
        self.rejected = rejected
        self.total = total

    def iter_pages(self, start: date, end: date, max_records: int | None = None):
        self.calls.append((start, end))
        yield Page(
            url="https://api.fda.gov/drug/event.json?search=test",
            total=self.total,
            valid=self.valid,
            rejected=self.rejected,
        )


def _settings(tmp_path, project: str | None = None) -> Settings:
    return Settings(
        env="dev",
        gcp_project=project,
        raw_root=str(tmp_path),
        openfda_api_key=None,
        actor="test",
    )


def test_received_on_lags_fourteen_days():
    assert received_on(date(2024, 1, 16)) == date(2024, 1, 2)


def test_load_daily_appends_the_lagged_day_before_returning(tmp_path):
    client = _Client(
        valid=[{"safetyreportid": "123", "serious": "1"}],
        rejected=[{"receivedate": "20240102"}],
        total=2,
    )
    writer = _MemoryWriter()

    run_id = load_daily(date(2024, 1, 16), _settings(tmp_path), client, writer)

    assert client.calls == [(date(2024, 1, 2), date(2024, 1, 2))]
    assert writer.tables[RAW_TABLE][0]["payload"]["safetyreportid"] == "123"
    stored = writer.tables[AUDIT_TABLE][0]
    assert stored["run_id"] == run_id
    assert stored["records_received"] == 1
    assert stored["records_rejected"] == 1
    assert stored["reconciled"] is True
    assert stored["parameters"]["start"] == "2024-01-02"


def test_a_second_day_appends_and_keeps_the_first_payload(tmp_path):
    first = _Client(valid=[{"safetyreportid": "123"}], rejected=[], total=1)
    second = _Client(valid=[{"safetyreportid": "123"}], rejected=[], total=1)
    writer = _MemoryWriter()
    settings = _settings(tmp_path)

    load_daily(date(2024, 1, 16), settings, first, writer)
    load_daily(date(2024, 1, 16), settings, second, writer)

    stored = writer.tables[RAW_TABLE]
    assert [row["payload"]["safetyreportid"] for row in stored] == ["123", "123"]
    assert stored[0]["_ingest_id"] != stored[1]["_ingest_id"]
    assert len(writer.tables[AUDIT_TABLE]) == 2


def test_an_unreconciled_load_raises_after_the_audit_row(tmp_path):
    client = _Client(valid=[{"safetyreportid": "123"}], rejected=[], total=2)
    writer = _MemoryWriter()

    with pytest.raises(ValueError, match="did not reconcile"):
        load_daily(date(2024, 1, 16), _settings(tmp_path), client, writer)

    assert len(writer.tables[AUDIT_TABLE]) == 1
    assert writer.tables[AUDIT_TABLE][0]["reconciled"] is False


def test_the_daily_load_requires_a_project(tmp_path):
    client = _Client(valid=[{"safetyreportid": "123"}], rejected=[], total=1)

    with pytest.raises(ValueError, match="GCP_PROJECT"):
        load_daily(date(2024, 1, 16), _settings(tmp_path), client)

    assert client.calls == []
