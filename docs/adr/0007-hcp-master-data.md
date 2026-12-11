# ADR-0007 — HCP master data

- **Status:** Proposed
- **Date:** 2026-12-11

## Context
Brand and commercial teams join prescribing, payments, and CRM activity to one healthcare professional (HCP). Those sources arrive on different schedules and disagree on address and specialty. The join key has to survive a later swap from NPPES to a paid master such as IQVIA OneKey or Veeva OpenData.

## Decision
Use the National Provider Identifier (NPI) as the HCP key and as the organization key for NPPES entity type 2 (healthcare organizations).

- NPPES is the identity source: name, entity type, address, taxonomy (specialty).
- Address and specialty changes are kept with a dbt snapshot (slowly changing dimension type 2). Other attributes can be type 1 until a consumer needs history.
- Prescribing, Open Payments, and CRM activity match to the master on NPI. They do not overwrite NPPES name, address, or taxonomy.
- Unmatched NPIs are counted in a match-rate metric. They are not dropped and not given a guessed NPI.
- A paid master would add fields (affiliations, consent, contact preferences) and may become the survivorship winner for those fields. NPI stays the key. NPPES remains the fallback for NPIs the paid master does not cover.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| Name and address matching | Works when NPI is missing | False merges; not reproducible enough for a master |
| One current row, no history | Simpler marts | Loses the specialty and address that applied in an earlier year |
| NPI + SCD2 on address and specialty | Stable key, history for the attributes that change, match rates are measurable | NPPES is not a commercial master; affiliations and call-plan flags are absent |

## Consequences
- HCP 360 is only as complete as the NPI match. The match rate is part of the model, not a side query.
- Yearly Part D files must use the master row that was current for that year when the snapshot exists.
- OneKey or OpenData is a new source in `config/sources.yaml`, not a new key.
