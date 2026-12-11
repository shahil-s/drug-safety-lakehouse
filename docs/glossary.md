# Glossary

Commercial terms used in the roadmap. Definitions here are the ones this project uses. They are not a promotional or regulatory glossary.

| Term | Meaning in this project |
|---|---|
| HCP | Healthcare professional. A prescriber, keyed by NPI. |
| HCO | Healthcare organization. An NPPES entity type 2 record, also keyed by NPI. |
| TRx | Total prescriptions. Here, a stand-in built from Medicare Part D claims or 30-day fills, not an IQVIA TRx. |
| NRx | New prescriptions. A prescription that starts a new course, as distinct from a refill. Not computed yet. |
| NBRx | New-to-brand prescriptions. A new prescription for a patient who was not already on that brand. Not computed yet. Part D has no patient key, so NBRx cannot be measured from the stand-in. |
| Deciles | Ten groups of HCPs ranked by prescribing volume or growth. Decile 10 is the highest group. |
| Call plan | The list of HCPs a rep is expected to see in a cycle. Not built. The targeting score is the input a call plan would use. |
| NBA | Next best action. The suggested next interaction for an HCP (call, email, sample). Not built. |
| IC | Incentive compensation. Pay components tied to activity or results. This project does not calculate pay. |

## Also used here

| Term | Meaning in this project |
|---|---|
| NPI | National Provider Identifier. The join key for HCPs and HCOs. |
| Part D | Medicare's outpatient drug benefit. The prescription stand-in covers Medicare lives only. |
| Reverse ETL | Copying lakehouse outputs (segments, scores) into a system of engagement. Here, a mock CRM table. |
