# Academic Board report automation (Excel + Power Query)

Each trimester the Academic Board receives a report pack: cohort and conversion, offer funnel, grades and progression, demographics, agents, EFTSL and surveys. These tables used to be built by hand from student-system exports. I rebuilt them as Power Query chains feeding pivots and report tables, so a new term means refreshing the queries, not re-typing.

## Rules that had to be made explicit

| Rule | Detail | Why it mattered |
|---|---|---|
| CoEs issued | Exclude application-stage statuses (offered, pending, rejected, expired…), the pathway programme, and short courses | Defines the denominator everyone argues about |
| Cohort | Course start month ≥ 9 → T3, ≥ 6 → T2, otherwise T1; key = year × 10 + term | Gives a sortable cohort key used by pivots and charts |
| Dates | Source dates are `dd/mm/yyyy` text and **must be parsed day-first** | Month-first parsing silently moved rows: one cohort showed 183 instead of 190 |
| Commenced | Current, reported, finished, graduated and completed statuses | Conversion = commenced / CoEs issued |
| **Unmapped status check** | A row in the output that must equal 0 | A new status in the export is caught instead of quietly leaving the totals |
| Relative period (T+n) | Measured from the **subject start date**, not a census date | Fixed a bug where some records fell into the wrong period. The fix was applied across the grade, agent and EFTSL reports and the Power BI model |
| History | Terms already reported to the Board stay as reported; only new terms are automated | Earlier exports differ, and re-stating published figures isn't the analyst's call |

## Example of a definition finding

The previous manual table showed a 53% conversion for one trimester. The automated table gave 41.6%. The difference came entirely from the denominator: the old table used a smaller base than "CoEs issued". Both numbers were arithmetically right. The report now states which definition it uses.

## In the demo

`cohort_key`, `parse_day_first` and `cohort_table` in [`src/metrics.py`](../src/metrics.py), with tests for the term boundaries, day-first parsing, conversion and the unmapped-status check.
