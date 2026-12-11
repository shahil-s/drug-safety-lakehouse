# Streaming pipeline (later FAERS design)

**Status:** not built. Streaming FAERS is deferred. See `docs/roadmap.md` (Later).
Commercial CRM streaming is [ADR-0008](../../docs/adr/0008-streaming-and-reverse-etl.md).
The design below is the original FAERS path, kept for reference.

## Original FAERS target

## Target design
```
Pub/Sub (openfda-adverse-events)
  → Parse JSON
  → Validate (has safetyreportid, receivedate parses)
      ├─ valid   → add ingestion metadata → BigQuery raw.openfda_adverse_events (append)
      └─ invalid → Pub/Sub DLQ / GCS dead-letter files, with the error reason
  → Per-window counts → audit.pipeline_runs
```

## Design questions
- Why Beam/Dataflow over Cloud Functions? (Scale, windowing, exactly-once sinks, back-pressure)
- How do you handle duplicates? (Raw keeps everything; staging de-duplicates. See ADR-0003)
- What happens to a malformed message? (Dead-letter with reason; never silently dropped)
- How do you replay? (Topic retention 7 days + raw is the replay source after that)

## Suggested files
- `pipeline.py` — Beam pipeline with `--streaming`
- `transforms.py` — pure functions (parse, validate, enrich), unit tested without Beam
- `tests/test_transforms.py`
