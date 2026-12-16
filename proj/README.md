# Smoking Cessation in Oxford, UK

**Python · MySQL · Excel · Power BI**

How well do stop smoking services perform in Oxford, who do they work for, and how does Oxfordshire compare with its
neighbours and with England? Built on two open datasets for 2025-26: quarterly 4-week quit outcomes (110,188 rows, 153 local
authorities, 11 demographic and treatment breakdowns) and local-authority spend.

> **"Oxford" = Oxfordshire.** The publication reports upper-tier authorities, so the county (code `E10000025`) is the lowest
> geography available for Oxford. Oxford city is not reported separately. *Bordering authorities* are the 8 that share a boundary
> with Oxfordshire (Buckinghamshire, West Berkshire, Reading, Wokingham, Swindon, Gloucestershire, Warwickshire, West Northamptonshire);
> this is a geographic grouping, not a statistical-neighbour model.

## Headline findings (Oxfordshire)

| # | Finding                                                                                                                                                                                                                                                             | Evidence                                                                                                                                           |
| - | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1 | **57.7% of people who set a quit date were 4-week quitters** (1,082 of 1,876; 3,129 referred), above England (53.1%), the bordering authorities (53.2%) and the South East (52.4%).                                                                           | Ranked **41st of 152** in England, **7th of 19** in the South East, **4th of 9** among Oxfordshire and its bordering authorities |
| 2 | **That lead is not statistically unusual.** After allowing for the large natural variation between authorities (overdispersion phi = 24.9), Oxfordshire sits inside the expected funnel range (z = 0.79).                                                     | Funnel plot; plain binomial limits would wrongly flag it (z = 3.95)                                                                                |
| 3 | **Performance fell in Jan-Mar.** Quit rate by quarter: 60.5%, 60.5%\*, 59.6%, then **53.1%** in Q4, below England (54.9%), while referrals jumped 37% on Q3.                                                                                            | Q4 vs Q1+Q3, chi-square p = 0.008. A cause (capacity strain?) is a hypothesis, not a finding                                                       |
| 4 | **Telephone support dominates and works:** 64.8% of Oxfordshire quit dates use it (England 45.3%) and it quits 61.7% vs 45.9% for one-to-one in-person support.                                                                                               | z-test vs rest of England, telephone p < 0.001                                                                                                     |
| 5 | **Combined NRT does notably well** (65.0% vs 53.5% England, n = 688); varenicline-only (59.7%) is in line with England (58.5%).                                                                                                                               | Two-proportion z-tests                                                                                                                             |
| 6 | **Routine and manual workers quit at 68.7% (England 56.6%), but people unemployed over a year do not benefit:** 46.4% vs England 47.8%. The gap between managerial (66.7%) and long-term unemployed is **20.3 pp in Oxfordshire vs 8.4 pp nationally**. | n = 571 and 291; the equity gap is the main local opportunity                                                                                      |
| 7 | **Delivery mix differs sharply:** 84.9% of quit dates are in the community setting (England 72.3%); **no pharmacy delivery** (England 6.1%).                                                                                                            | Setting breakdown                                                                                                                                  |
| 8 | **Oxfordshire spent £1.13m (98% of allocation) at £1,045 per quitter**, versus £737 in bordering authorities and £804 in England. Only **16.5%** of quitters were CO-verified (England 22.6%).                                                      | Cost excludes authorities reporting zero spend                                                                                                     |

\*Q2 is identical to Q1 on every published figure, so it is treated as a probable reporting error (see Data quality). Excluding Q2 the quit rate is **56.9%** (834 / 1,466).

![Oxfordshire quarterly](reports/oxford/O1_quarterly.png)
![Oxfordshire funnel](reports/oxford/O3_funnel.png)
![Bordering authorities](reports/oxford/O2_bordering_authorities.png)

All numbers are in `reports/oxford_findings.json`; the MySQL queries in `sql/05_oxfordshire.sql` return the same values.

## Tools and where they are used

| Tool               | Role                                                                                                                                                                                                                                                                                                                                                              | Files                                                                |
| ------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------- |
| **Python**   | Cleaning and reconciliation, star schema, peer groups, Wilson confidence intervals, two-proportion tests, overdispersed funnel plot, Oxfordshire benchmarking and charts, MySQL loader                                                                                                                                                                            | `python/`                                                          |
| **MySQL**    | Star schema with keys and constraints, reporting views, 11 Oxfordshire queries (CTEs, window functions, correlated ranks, pivots, z-tests, data-quality checks) and 10 England benchmark queries                                                                                                                                                                  | `sql/`                                                             |
| **Power BI** | Detailed build guide: model, ~65 DAX measures with expected values, Power Query, theme, 5 pages + tooltip with exact visual specs                                                                                                                                                                                                                                 | `powerbi/`                                                         |
| **Excel**    | Formula-driven Oxfordshire dashboard (about 2,900 formulas, zero errors): KPI tiles with a switch to exclude the duplicated Q2, 7 charts incl. an adjustable funnel plot, benchmarks vs bordering authorities / South East / England, Wilson CIs and z-tests per segment, live data-quality checks. Built by a standalone script kept outside the Python pipeline | `excel/smoking_cessation_oxford.xlsx`, `excel/build_workbook.py` |

## Architecture

```
data/raw (2 CSVs)
  python/01_clean_transform.py      clean, validate, star schema, peer groups
  python/02_england_context.py      England benchmarks, funnel limits, finance model
  python/03_oxfordshire_analysis.py Oxfordshire focus -> reports/oxford/, oxford_findings.json
        |
        +-- data/processed/*.csv  --> sql/01-03 (MySQL schema, load, views) --> sql/04, sql/05 (queries)
        |                                          \--> Power BI (powerbi/README_PowerBI.md)
        +-- python/04_load_mysql.py (alternative loader, row-count reconciliation)
```

## Data quality (see `reports/data_quality_log.md`)

- Source symbols `:` (not available), `*` (suppressed) and `z` (not applicable) are stored as NULL, never 0.
- Recomputed quit rate matches the published % on 99.92% of comparable rows; local authorities sum exactly to the national row for every outcome and finance column.
- **Oxfordshire Q2 duplicates Q1** on every published figure (referred 716, set quit date 410, quit 248, ...). The script flags it automatically, results are shown **as published and excluding Q2**, and Power BI has a toggle. It is not known whether Q1 or Q2 is the wrong one.
- **Recording artefacts in Oxfordshire** are shown but excluded from comparison charts: 117 people with ethnicity "Not stated" (3 quit), 127 with no medication recorded (8.7% quit) and 99 "Unable to code" (5.1% quit).
- Referral, not-quit and CO counts are published only for the age-band breakdown, so conversion and CO validation use that slice.
- 3 rows have quit > set quit date (tiny counts, flagged); 6 authorities report zero spend and are excluded from cost metrics.

## Method notes and limitations

- Breakdowns are **one-way** (not cross-tabulated), so effects cannot be adjusted for each other. Findings are associations, not causes.
- Many Oxfordshire segments are small. Segments with n < 50 are labelled "too few to judge"; treat n < 100 as indicative.
- Overdispersion-adjusted funnel limits follow Spiegelhalter's winsorised-z approach (phi = 24.9); binomial limits flag about 60% of English authorities, which is not useful.
- Cost per quitter is cross-sectional, depends on how authorities report spend, and reflects scale as well as efficiency.
- The 4-week quit rate is measured against people who **set a quit date**, not all referrals.
- Single-year data: no trend over years can be claimed.

MySQL 8 is the target. `sql/01_schema.sql` uses `utf8mb4_0900_ai_ci`; on MariaDB replace it with `utf8mb4_general_ci` (that is how the SQL was tested, on MariaDB 10.11).
Power BI is built from `powerbi/README_PowerBI.md`; section 4 lists the value every measure must return before you build visuals.

## Next steps

Add earlier years for trend analysis; join smoking prevalence and deprivation (IMD) for Oxfordshire districts to measure reach, not only quit rate; compare against statistical-neighbour authorities (CIPFA) instead of geographic neighbours; follow up the Q2 data issue with the data provider.

## Data

Stop smoking services statistics for England, 2025-26 Q4 release (files supplied by the author). Check the publisher's licence (usually Open Government Licence) before redistributing the raw files.
