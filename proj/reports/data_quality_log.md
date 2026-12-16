# Data quality log

- Outcomes file: **110,188 rows x 23 columns**
- Recomputed quit rate (quit / set quit date) matches the published `Quit (%)` on **99.92%** of 29,599 comparable rows (max abs diff 0.10 pp)
- Rows where quit > set_quit_date: **3**
- Duplicate natural keys: **0**
- Quarter 1 vs 2: organisations with >90% identical rows: **Isles of Scilly, Oxfordshire**
- Quarter 2 vs 3: organisations with >90% identical rows: **Isles of Scilly**
- Quarter 3 vs 4: organisations with >90% identical rows: **Isles of Scilly**
- Finance file: **163 rows**; unmatched org codes vs outcomes: **0**
- Finance reconciliation `allocation`: sum of LAs minus national = **0**
- Finance reconciliation `spend_delivery`: sum of LAs minus national = **0**
- Finance reconciliation `spend_aids`: sum of LAs minus national = **0**
- Finance reconciliation `spend_other`: sum of LAs minus national = **0**

## Publication symbols converted to NULL (count of cells)
- `Total referred`: 93,888
- `Recipients`: 109,536
- `Set quit date`: 0
- `Quit`: 0
- `Not quit`: 94,540
- `Not known`: 94,540
- `Quit CO`: 94,540
- `Unengaged quit`: 109,536

## Share of rows populated, by category type
| category_type                     |   total_referred |   set_quit_date |   quit |   not_quit |   quit_co |
|:----------------------------------|-----------------:|----------------:|-------:|-----------:|----------:|
| Age band                          |                1 |               1 |      1 |          1 |         1 |
| Eligibility to free prescriptions |                0 |               1 |      1 |          0 |         0 |
| Ethnicity                         |                0 |               1 |      1 |          0 |         0 |
| Ethnicity grouped                 |                0 |               1 |      1 |          0 |         0 |
| Intervention setting              |                0 |               1 |      1 |          0 |         0 |
| Intervention type                 |                0 |               1 |      1 |          0 |         0 |
| Pharmacotherapy received          |                0 |               1 |      1 |          0 |         0 |
| Pregnant women                    |                1 |               1 |      1 |          0 |         0 |
| Sexual orientation                |                0 |               1 |      1 |          0 |         0 |
| Socio-economic classification     |                0 |               1 |      1 |          0 |         0 |
| Swap to stop                      |                0 |               1 |      1 |          0 |         0 |

## Output tables
- fact_outcomes 110,188 rows, dim_geography 163, dim_category 82, fact_finance 163, la_annual 153