# ADR-0005 — Config-driven ingestion

- **Status:** Proposed
- **Date:** 2026-12-11

## Context
The commercial hub loads several public files and APIs that stand in for vendor feeds: NPPES, CMS Part D, Open Payments, the FDA NDC Directory, and openFDA drug labels. Each source needs the same controls: land the file unchanged, checksum it, reject bad records with a count, and write one audit row. A separate Python module per source would copy that logic and make a new source a code project.

## Decision
Every source is declared in `config/sources.yaml`. One generic loader reads that file and runs the land, validate, and audit steps. Adding a source is a reviewed change to the YAML (url or file pattern, format, keys, schedule), plus a test that the entry parses. It is not a new pipeline package.

A source that cannot fit the YAML (custom paging, a different reject rule) is an explicit exception in code, called out in the config with a loader name. The FAERS client stays that kind of exception inside the frozen safety module. New commercial sources use the generic loader.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| One module per source | Each source can be special-cased | Repeated audit and reject logic; a new feed looks like a new system |
| An off-the-shelf connector product | Faster first connection | Another control plane; harder to show the audit and reject rules in this repo |
| YAML registry + one loader | A new source is a small, reviewed diff; one place to test audit behavior | Unusual sources need an escape hatch |

## Consequences
- Reviewers can see a new feed without reading a new package.
- The loader must stay boring: I/O at the edge, reject rules in pure functions, one audit row per run.
- `config/sources.yaml` does not exist yet. The first commercial source creates it.
