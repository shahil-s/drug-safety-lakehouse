# ADR-0006 — Public data as stand-ins for vendor data

- **Status:** Proposed
- **Date:** 2026-12-11

## Context
A pharma commercial platform typically buys prescriptions, a healthcare-provider (HCP) master, promotional-spend data, and a CRM feed. Those contracts are not available for this project. The models should still look like the ones a consultancy delivers, so a later project can swap the feed without redesigning HCP 360 or the marts.

## Decision
Use public files and a synthetic CRM generator. Document the paid source each one stands in for, and do not describe the public file as if it were the paid one.

| Paid source | What a brand team uses it for | Public stand-in |
|---|---|---|
| IQVIA Xponent | Prescriptions by prescriber | CMS Medicare Part D Prescribers, by Provider and Drug |
| IQVIA OneKey / Veeva OpenData | HCP and organization master | NPPES NPI Registry |
| Industry spend (Sunshine Act compliance and commercial analytics) | Payments to HCPs | CMS Open Payments |
| Drug spend and class trends | Spend by product | CMS Medicare Part D Spending by Drug |
| Product master | Brand, generic, pack | FDA NDC Directory |
| Approved label content | On-label claims for the assistant | openFDA drug labels |
| Veeva CRM activity | Calls, emails, samples | Synthetic events from a generator in this repo |
| Safety signals for medical context | Adverse-event context on a brief | openFDA FAERS (frozen safety module) |

On a real engagement the swap is a new `config/sources.yaml` entry and a grain check. Downstream models keep the NPI key, the product key, and the activity event id. They change when the paid feed's grain is different (for example, retail and non-retail channels that Part D does not have).

## Limits
- Part D is Medicare only. It is not the full retail prescription market.
- CMS publishes these files annually, not weekly.
- CMS suppresses small counts, so low-volume prescribers are missing or banded.
- There are no patient-level records. Do not invent a patient key.
- Synthetic CRM events are not a rep's real activity. They exist so streaming, late events, and reverse ETL have something to run on.
- A Part D claim or 30-day fill is a TRx stand-in. It is not an IQVIA TRx.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| Synthetic-only warehouse | Full control of the schema | Does not show file ingestion, suppression, or annual grains |
| Wait for a real vendor contract | True commercial data | Not available here |
| Public stand-ins, labeled as stand-ins | Real files, real limits, same keys a paid feed would use | Easy to over-claim if the mapping is left out of the docs |

## Consequences
- Every mart that uses Part D says it is a Medicare stand-in.
- Payments-versus-prescribing views state correlation, not causation.
- Replacing a stand-in with a paid feed is a config and grain review, not a new lakehouse.
