# ADR-0010 — Pre-call briefing assistant

- **Status:** Proposed
- **Date:** 2026-12-11

## Context
A sales rep asks for a short brief before a call: who the HCP is, how they prescribe in the relevant class, and what the label supports. The brief has to cite both the structured profile and the label text. It must not give medical advice, and it must not go beyond the approved label. The label text is public (openFDA). The HCP facts come from HCP 360, which is built from public stand-ins and synthetic CRM activity.

## Decision
The assistant answers "Brief me on Dr. X for brand Y" with two tools:

- SQL over the HCP 360 and mart tables for facts (specialty, geography, prescribing stand-in, payments, segment, score).
- Retrieval over openFDA drug-label chunks embedded in BigQuery vector search, for on-label content.

Every factual sentence cites either a table key (NPI, year, metric) or a label section. Retrieved label text is quoted from the chunk, not paraphrased into a new claim.

Guardrails:

- On-label content only. If retrieval finds nothing, the brief says the label section was not found.
- No medical advice, no dosing recommendation, and no instruction to a patient.
- A human reviews the brief before it is treated as something a rep could say. The demo logs the prompt, the retrieved ids, and the tool queries.
- Not for promotional or clinical use.

Evaluation set, run before a demo and after a prompt change: retrieval hit rate on a fixed list of label questions, groundedness (claims tied to a citation), and factual accuracy of the HCP facts against the SQL result.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| BigQuery vector search | Labels and HCP facts stay in BigQuery; no extra cluster; citations are row ids | A smaller feature set than a dedicated vector product |
| Vertex AI Vector Search | Built for larger embedding indexes | Another index to sync and pay for while the corpus is one public label set |
| Vertex AI RAG Engine | Managed retrieval | Harder to show the exact chunk and citation in this repo's tables |
| AlloyDB with pgvector | Familiar to Postgres teams | A second database beside the lakehouse |

## Consequences
- The assistant is only as current as the last label load and the last HCP 360 build.
- HCP facts that fail the SQL check are a data bug, not a prompt bug. Label claims that lack a citation are an assistant bug.
- BigQuery vector search can be revisited if the corpus grows past drug labels (ADR-0009's "revisit" habit applies here too).
