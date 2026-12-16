# Power BI build guide: Smoking cessation in Oxford, UK

**What you will build:** a 5-page report (plus 1 tooltip page) that answers *"How are stop smoking services performing in
Oxford, how does that compare with its neighbours and England, and can we trust the data?"*

> **Honest status.** A `.pbix` can only be authored in Power BI Desktop (Windows), so this repo ships everything you need
> to build it exactly, not the binary: model, 60+ DAX measures (`measures.dax`), Power Query (`power_query.m`), theme
> (`theme.json`) and this click-by-click guide. The DAX was written against this model but **not executed in Desktop**;
> section 4 lists the value every key measure must return (taken from the tested MySQL queries and Python), so you can
> prove each one as you build it. Fix any mismatch before building visuals.

**"Oxford" in this data = Oxfordshire** (county, code `E10000025`). The publication reports upper-tier authorities, so Oxford city
is not shown separately. Say this on page 1. "Bordering authorities" = the 8 authorities that share a boundary with Oxfordshire
(Buckinghamshire, West Berkshire, Reading, Wokingham, Swindon, Gloucestershire, Warwickshire, West Northamptonshire).

---

## 1. Before you start

| Item             | Setting                                                                                                                                                                                              |
| ---------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Power BI Desktop | current release (Windows)                                                                                                                                                                            |
| Data             | Either MySQL `stop_smoking` (built by `sql/01-03`) **or** the CSVs in `data/processed/`                                                                                                  |
| Canvas           | View > Page view > **16:9**; each page 1280 x 720 (Format page > Canvas settings > Type: Custom)                                                                                               |
| Colours          | Oxfordshire **#7A0019** (maroon), England **#005EB8** (blue), Bordering **#00A499** (teal), neutral **#AEB7BD**. Import `theme.json` via View > Themes > Browse for themes |
| Fonts            | Segoe UI; titles 14 pt semibold, body 10 pt, KPI numbers 28 pt                                                                                                                                       |

## 2. Load the data

### Option A: MySQL (shows the full stack)

1. Home > Get data > **MySQL database** > Connect. Server `localhost`, Database `stop_smoking`. (Install the MySQL Connector/NET if prompted.)
2. Choose **Import** mode (the data is small: ~110k rows).
3. Tick: `dim_quarter`, `dim_geography`, `dim_category`, `fact_outcomes`, `fact_finance`. Click **Transform data**.

### Option B: CSV

Home > Get data > Text/CSV for the five files in `data/processed/`, or paste the queries in `power_query.m` (set the `ProjectPath` parameter first).

### Power Query clean-up (both options)

| Table         | Step                                                                                                                                                                                                                                                                                        |
| ------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| fact_outcomes | Set `quarter`, `geo_key`, `category_key`, and all count columns to **Whole number**. **Remove** `recipients` and `unengaged_quit` (over 99% blank in the source). Leave blanks as null: a blank means *suppressed or not published*, **never** replace with 0 |
| fact_finance  | Set money columns to **Fixed decimal number** (currency)                                                                                                                                                                                                                              |
| dim_geography | `peer_group` is **Text**. Values: Oxfordshire, Bordering authority, Other South East, Other England, Region, England                                                                                                                                                                |
| dim_quarter   | `quarter_start`, `quarter_end` as **Date**                                                                                                                                                                                                                                        |
| all           | Close & Apply                                                                                                                                                                                                                                                                               |

## 3. Build the model

### 3.1 Relationships (Model view, all **Many-to-one, single direction**, filter from dimension to fact)

| One side                       | Many side                       | Column       |
| ------------------------------ | ------------------------------- | ------------ |
| `dim_quarter[quarter]`       | `fact_outcomes[quarter]`      | quarter      |
| `dim_geography[geo_key]`     | `fact_outcomes[geo_key]`      | geo_key      |
| `dim_category[category_key]` | `fact_outcomes[category_key]` | category_key |
| `dim_geography[geo_key]`     | `fact_finance[geo_key]`       | geo_key      |

### 3.2 Column settings

- `dim_quarter[quarter_label]` > Column tools > **Sort by column** > `quarter`.
- `dim_geography`: hide `geo_key`, `org_code`, `region_code`. Create a hierarchy **Geography** = `region_name` > `org_name`.
- `dim_category`: hide `category_key`. Create hierarchy **Segment** = `category_type` > `category`.
- Hide every key column and every raw numeric column in the fact tables (use measures only): select columns > Properties > **Is hidden = Yes**.
- Set `fact_outcomes[sex]` sort order manually: All persons, Female, Male, Other gender.

### 3.3 Extra tables (Modeling > New table), no relationships needed

```DAX
Data Basis = DATATABLE ( "Basis", STRING, { { "As published" }, { "Exclude suspect Q2 (Oxfordshire)" } } )
```

and the `FunnelLimits` table from `measures.dax`.

### 3.4 Measures

Home > Enter data > table name `_Measures` > Load. Then paste every measure from `measures.dax` (Modeling > **New measure**), setting the
**Display folder** in Measure tools to the folder named in each `// FOLDER:` comment. Formats: rates **0.0%**, counts **#,##0**,
`Cost per Quitter` **£#,##0**, `Total Spend` **£#,##0**, `Funnel Z` and `Segment z vs England` **0.00**.

### 3.5 Why the DAX is written this way (be ready to explain)

1. `fact_outcomes` mixes **National, Region and LA** rows: summing everything triple counts, so measures sum **LA rows only** (they reconcile exactly to the national rows).
2. It holds **ten one-way breakdowns** (age, ethnicity, medication...). Each sums to the same total, so an unfiltered `SUM` overstates by roughly 10x; headline measures default to *Age band = All ages*.
3. **Referrals, not-quit and CO counts exist only for Age band**, so those measures are hard-filtered to it and `Quit Rate` stays on `set_quit_date`.
4. Benchmarks (`Bordering Authorities Quit Rate` etc.) are **pooled counts**, not averages of area percentages.
5. Oxfordshire **Q2 is identical to Q1 on every published figure**; the `Data Basis` toggle lets the viewer see headline numbers with and without it.

## 4. Prove the model: reconciliation values (do this before any visual)

Create a temporary page with a **Card** or **Table** per row; each must match.

### 4.1 England (no slicers)

| Measure                             | Expected                    |
| ----------------------------------- | --------------------------- |
| Referred / Set Quit Date / Quitters | 404,953 / 265,502 / 141,062 |
| Quit Rate                           | 53.1%                       |
| Total Spend                         | £107,672,906               |
| Cost per Quitter                    | £804                       |

### 4.2 Oxfordshire (Table: rows = `dim_geography[peer_group]`, filter to Oxfordshire)

| Measure                                          | Expected                                              |
| ------------------------------------------------ | ----------------------------------------------------- |
| Referred / Set Quit Date / Quitters              | 3,129 / 1,876 / 1,082                                 |
| Quit Rate                                        | 57.7% (Python/SQL: 57.68%)                            |
| Conversion Rate                                  | 60.0%                                                 |
| CO Validation Rate                               | 16.5%                                                 |
| Total Spend / Allocation                         | £1,130,262 / £1,152,929 (Spend vs Allocation 98.0%) |
| Cost per Quitter                                 | £1,045                                               |
| Delivery / Aids / Other share                    | 70.5% / 19.3% / 10.2%                                 |
| Quit Rate Rank (England) / Areas Ranked          | **41** / 152                                    |
| Quit Rate Rank (South East)                      | **7** of 19                                     |
| Funnel Z / Funnel Verdict                        | **0.79** / Within expected range                |
| Oxon Quit Rate (basis) with "Exclude suspect Q2" | 56.9% (834 / 1,466); as published 57.7%               |

### 4.3 Benchmarks

| Measure                         | Expected                |
| ------------------------------- | ----------------------- |
| Bordering Authorities Quit Rate | 53.2% (6,309 / 11,870)  |
| South East Quit Rate            | 52.4% (21,349 / 40,726) |
| England Quit Rate               | 53.1%                   |
| Bordering Cost per Quitter      | £737                   |
| England Cost per Quitter        | £804                   |

### 4.4 Oxfordshire by quarter (Table: rows = `quarter_label`, Oxfordshire filter)

| Quarter | Referred | Set quit date | Quitters | Quit rate | England |
| ------- | -------- | ------------- | -------- | --------- | ------- |
| Q1      | 716      | 410           | 248      | 60.5%     | 51.4%   |
| Q2      | 716      | 410           | 248      | 60.5%     | 52.6%   |
| Q3      | 715      | 389           | 232      | 59.6%     | 53.4%   |
| Q4      | 982      | 667           | 354      | 53.1%     | 54.9%   |

`Q2 Duplicate Flag` must say "Identical to Q1 - probable reporting error" on Q2 only.

### 4.5 Segment spot-checks (Matrix: rows = `dim_category[category]`; Oxfordshire vs England)

| Segment                                   | Oxfordshire | England | Segment z |
| ----------------------------------------- | ----------- | ------- | --------- |
| Routine and manual occupations            | 68.7%       | 56.6%   | 5.84      |
| Telephone support                         | 61.7%       | 56.5%   | 3.68      |
| One-to-one support in person              | 45.9%       | 47.7%   | -0.82     |
| Combination of licensed NRTs concurrently | 65.0%       | 53.5%   | 6.05      |

## 5. Report design rules

- Left-aligned **insight titles** (state the finding, not the chart type). Max **5 visuals** + slicers per page.
- Oxfordshire is always **maroon**; England always **blue**; bordering authorities **teal**. Never reuse those colours for anything else.
- Every visual: **Format > General > Alt text** filled in (describe the finding). Tab order set via View > Selection pane.
- Do not rely on red/green alone: pair colour with a word (`Segment Verdict`) or an icon.
- Show **n** wherever a rate is shown; grey out or flag n < 50.
- Turn **off** Edit interactions where a visual should not be filtered (see page notes). Sync the Quarter slicer across pages 1, 3 and 4 (View > Sync slicers).

## 6. Pages

Grid unit = 20 px. Positions are `x, y, width x height` on the 1280 x 720 canvas.

### Page 1: "Oxfordshire at a glance"

**Question:** how is Oxfordshire doing overall?

| #   | Visual                                    | Position          | Fields / settings                                                                                                                                                                                                                                                                                             |
| --- | ----------------------------------------- | ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Text box (title)                          | 20,12, 900x44     | "Smoking cessation in Oxford, UK, 2025-26" 22 pt bold maroon; subtitle: "Oxfordshire county (publication's lowest geography for Oxford). Source: Stop Smoking Services in England 2025-26."                                                                                                                   |
| 2-6 | **Card** x5                         | y=70, each 232x92 | `Oxfordshire Set Quit Date` (title "Set a quit date"), `Oxfordshire Quitters` ("4-week quitters"), `Oxfordshire Quit Rate`, `Oxfordshire vs England (pp)` (format +0.0), `Cost per Quitter` with a visual filter `peer_group = Oxfordshire`. Callout 28 pt; category label 10 pt; border radius 6 |
| 7   | **Clustered column**                | 20,180, 600x300   | X: `dim_quarter[quarter_label]`; Y: `Referred`, `Set Quit Date`, `Quitters`; visual filter `peer_group = Oxfordshire`. Colours grey / blue / maroon. Data labels on. Title from `Title Quarter Chart`-style text                                                                                  |
| 8   | **Line chart**                      | 640,180, 620x300  | X: `quarter_label`; Y: `Oxfordshire Quit Rate`, `England Quit Rate`. Data labels on. Y axis 45%-65%. Oxfordshire maroon solid, England blue dashed                                                                                                                                                      |
| 9   | **Stacked bar (single)** or 3 cards | 20,500, 1240x140  | `Oxfordshire Quit Rate`, `Bordering Authorities Quit Rate`, `South East Quit Rate`, `England Quit Rate` as a **Clustered bar** with the four measures; reference "England" blue                                                                                                                 |
| S   | Slicer (dropdown) `Data Basis[Basis]`   | 1060,12, 200x44   | Single select, default "As published"                                                                                                                                                                                                                                                                         |
| N   | Text box (note)                           | 20,650            | "*Q2 is identical to Q1 on every published figure - probable reporting error. Use the toggle to exclude it."                                                                                                                                                                                                  |

**Interactions:** quarter column chart and line chart do **not** filter each other.
**Headline to state:** *Oxfordshire's 57.7% quit rate is 4.5 pp above England (ranked 41 of 152) but fell to 53.1% in Jan-Mar while England rose.*

### Page 2: "Oxfordshire vs its neighbours"

**Question:** is Oxfordshire's result unusual compared with comparable authorities?

| # | Visual                           | Position         | Fields / settings                                                                                                                                                                                                                                                                                                                                                             |
| - | -------------------------------- | ---------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1 | **Clustered bar** (league) | 20,70, 600x380   | Y: `dim_geography[org_name]`; X: `Quit Rate`; visual filters: `peer_group` is Oxfordshire **or** Bordering authority, `Set Quit Date` > 0. Sort by Quit Rate desc. **Conditional colour** (Bars > Colours > fx > Rules on a helper field): Oxfordshire maroon, others teal. Add a constant line at `England Quit Rate` (Analytics > Constant line > fx) |
| 2 | **Clustered bar**          | 640,70, 620x380  | Y: `org_name` (same filters); X: `Cost per Quitter` (cost data); sort ascending                                                                                                                                                                                                                                                                                           |
| 3 | **Scatter (funnel)**       | 20,470, 700x230  | X: `Set Quit Date` (axis log scale); Y: `Quit Rate`; Details: `dim_geography[org_name]`; Legend: `Funnel Verdict`; visual filter: `org_type = LA`, `Set Quit Date` >= 20. Highlight Oxfordshire by a second scatter or a data-point override                                                                                                                      |
| 4 | **Table**                  | 740,470, 520x230 | Rows `org_name`; columns `Quit Rate`, `Funnel Z`, `Funnel Verdict`, `Quit Rate Rank (England)`; filter `peer_group` = Oxfordshire or Bordering. Data bars on Quit Rate                                                                                                                                                                                            |
| S | Slicers                          | top right        | `region_name` (dropdown)                                                                                                                                                                                                                                                                                                                                                    |

**Funnel limit lines:** `FunnelLimits` has no relationship, so draw them in a **second visual** (Line chart, X `FunnelLimits[n]` continuous, Y the four limit columns) and overlay it exactly on the scatter with transparent background (Format > General > Effects > Background off), or use the free **Deneb** visual from AppSource for a single combined chart.
**Headline:** *Oxfordshire ranks 4th of 9 against bordering authorities and sits inside the expected funnel range (z = 0.79); Swindon (30.9%) is the clear low outlier.*
**Method note on the page:** limits are overdispersion-adjusted (phi = 24.9) because the plain binomial limits flag about 60% of authorities.

### Page 3: "Who quits in Oxfordshire?"

**Question:** which groups and support routes do better or worse than England?
Add a **Slicer** (Tile) on `dim_category[category_type]` (single select) and a **Slicer** for `sex`.

| # | Visual                                        | Position         | Fields / settings                                                                                                                                                                                                                                                                                                                  |
| - | --------------------------------------------- | ---------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1 | **Clustered bar** "By employment group" | 20,70, 620x320   | Y: `category`; X: `Oxfordshire Quit Rate`, `England Quit Rate`. Filters: `category_type` = Socio-economic classification; `category` is **not** Unable to code, Prisoners; `Oxfordshire Set Quit Date` >= 50                                                                                                     |
| 2 | **Clustered bar** "By medication"       | 660,70, 600x320  | Same pattern with `category_type` = Pharmacotherapy received; exclude *Did not use any licensed medication...* and *Treatment option not recorded* (recording artefacts, see page 5)                                                                                                                                         |
| 3 | **Clustered bar** "By support type"     | 20,400, 620x300  | `category_type` = Intervention type; n >= 50                                                                                                                                                                                                                                                                                     |
| 4 | **Table** "Evidence"                    | 660,400, 600x300 | Rows `category`; columns `Oxfordshire Set Quit Date`, `Oxfordshire Quit Rate`, `Wilson Low`, `Wilson High` (with Oxfordshire filter), `England Quit Rate`, `Segment z vs England`, `Segment Verdict`. Conditional formatting on `Segment Verdict`: Higher = teal fill, Lower = amber fill, "Too few" = grey text |

**Interactions:** the category-type slicer should affect **only** the table (Edit interactions: turn off for charts 1-3). The Wilson measures use the page's Oxfordshire filter on the table (visual-level filter `peer_group = Oxfordshire`).
**Headlines (all as published; the Q2 toggle does not change segment charts, the rates are nearly unaffected because Q2 duplicates Q1):**

- *Routine and manual workers quit at 68.7% in Oxfordshire vs 56.6% in England; people unemployed for over a year at 46.4% vs 47.8%. The managerial-to-unemployed gap is 20.3 pp locally against 8.4 pp nationally.*
- *Telephone support (61.7%) clearly beats one-to-one in person (45.9%); 64.8% of Oxfordshire quit dates use telephone vs 45.3% nationally.*
- Treat Oxfordshire segments with n < 100 as indicative only.

### Page 4: "Services and money"

**Question:** how is the service delivered and what does it cost?

| # | Visual                                               | Position            | Fields / settings                                                                                                                       |
| - | ---------------------------------------------------- | ------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| 1 | **Clustered bar** "How people are supported"   | 20,70, 620x300      | Y: `category` (category_type = Intervention type); X: `Oxfordshire Share of Quit Dates`, `England Share of Quit Dates`            |
| 2 | **Clustered bar** "Where support is delivered" | 660,70, 600x300     | category_type = Intervention setting; same two measures. Note Oxfordshire pharmacy share = 0% vs England 6.1%; community 84.9% vs 72.3% |
| 3 | **Cards** x4                                   | 20,390, each 230x90 | `Total Spend`, `Spend vs Allocation`, `Cost per Quitter`, `CO Validation Rate` with Oxfordshire filter                          |
| 4 | **100% stacked bar**                           | 20,500, 620x200     | Y: `org_name` (Oxfordshire + bordering); X: `Delivery Share`, `Aids Share`, `Other Share`                                       |
| 5 | **Clustered bar**                              | 660,390, 600x310    | `Cost per Quitter`: Oxfordshire vs `Bordering Cost per Quitter` vs `England Cost per Quitter`                                     |

**Headline:** *Oxfordshire spent £1.13m (98% of allocation) at £1,045 per quitter, above bordering authorities (£737) and England (£804); only 16.5% of its quitters were CO-verified (England 22.6%).* Note that cost per quitter is cross-sectional and affected by scale and recording.

### Page 5: "Data quality and method" (build this, it is what separates a portfolio from a screenshot)

| # | Visual             | Fields                                                                                                                                                                                                                                                                                                                                                                              |
| - | ------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1 | **Table**    | Rows `quarter_label`; columns `Referred`, `Set Quit Date`, `Quitters`, `Q2 Duplicate Flag` (Oxfordshire filter). Red text on the flag                                                                                                                                                                                                                                     |
| 2 | **Cards**    | `Oxon Quit Rate (basis)` for As published vs Exclude Q2 (two cards, one with a bookmark each)                                                                                                                                                                                                                                                                                     |
| 3 | **Text box** | Definitions: Quit rate = 4-week quitters / people who set a quit date. Conversion = set / referred. CO validation = CO-verified / quitters. Cost per quitter = spend / quitters (LAs with zero spend excluded)                                                                                                                                                                      |
| 4 | **Text box** | Caveats: one-way breakdowns (cannot adjust for each other); small numbers; Oxfordshire has 117 people with ethnicity "Not stated" (3 quitters), 127 with no medication recorded (8.7% quit) and 99 "Unable to code" (5.1% quit), all treated as **recording artefacts**, excluded from comparison charts; Q2 duplicates Q1; "Oxford" = Oxfordshire; association not causation |
| 5 | **Table**    | Source symbols: `:` not available, `*` suppressed, `z` not applicable (all stored as null)                                                                                                                                                                                                                                                                                    |

### Tooltip page "Quarter trend tip"

New page > Format > Page size **Tooltip**; Page information > **Allow use as tooltip**. Add a small line chart (`quarter_label`, `Quit Rate`) with Oxfordshire vs England. On pages 2 and 3, set the league and category charts to Tooltip > Type: Report page > this page.

### Navigation and bookmarks

- Insert > Buttons > **Navigator > Page navigator** across the top of every page (pages 1-5), active page maroon.
- Bookmarks: *Basis As published* and *Basis Exclude Q2* (View > Bookmarks, with the `Data Basis` slicer set each way; set bookmark to affect **Data** only). Bind the two cards on page 5 to these via two buttons.

## 7. Quality checklist before you screenshot

- [ ] Every number in section 4 matches (a mismatch means a filter or relationship error, fix it first).
- [ ] No visual shows 0 for a suppressed value (should be blank).
- [ ] Oxfordshire is maroon everywhere; England blue; legend present where colour is used.
- [ ] Alt text on all visuals; tab order sensible; keyboard focus order top-left to bottom-right.
- [ ] Page 1 can be understood in five seconds; page titles say the finding.
- [ ] Performance Analyzer (View > Performance analyzer) shows every visual under ~500 ms.

## 8. Publish

1. Save `Smoking_cessation_in_Oxford_UK.pbix`; File > Export > **PDF** for a static copy.
2. Screenshot each page to `reports/powerbi/` (1280x720) and reference them in the README.
3. Publish to Power BI Service > My workspace. Use **Publish to web** only if you are happy for the (public, aggregated) data to be visible.
