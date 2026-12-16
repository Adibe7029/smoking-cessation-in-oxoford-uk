-- 03_views.sql  |  reporting layer consumed by Power BI / Excel
USE stop_smoking;

-- Denormalised fact for BI tools
CREATE OR REPLACE VIEW vw_outcomes AS
SELECT f.fact_id, q.quarter, q.quarter_label, q.period,
       g.org_code, g.org_name, g.org_type, g.region_name, g.peer_group,
       f.sex, c.category_type, c.category,
       f.total_referred, f.set_quit_date, f.quit, f.not_quit, f.not_known, f.quit_co
FROM fact_outcomes f
JOIN dim_quarter q   ON q.quarter = f.quarter
JOIN dim_geography g ON g.geo_key = f.geo_key
JOIN dim_category c  ON c.category_key = f.category_key;

-- One row per local authority for the year: outcomes + money
CREATE OR REPLACE VIEW vw_la_annual AS
SELECT g.org_code, g.org_name, g.region_name, g.peer_group,
       SUM(f.total_referred) AS total_referred, SUM(f.set_quit_date) AS set_quit_date,
       SUM(f.quit) AS quit, SUM(f.quit_co) AS quit_co,
       fin.allocation, fin.spend_delivery, fin.spend_aids, fin.spend_other, fin.spend_total,
       ROUND(100 * SUM(f.quit) / NULLIF(SUM(f.set_quit_date),0), 2)       AS quit_rate_pct,
       ROUND(100 * SUM(f.quit_co) / NULLIF(SUM(f.quit),0), 2)             AS co_validation_pct,
       ROUND(fin.spend_total / NULLIF(SUM(f.quit),0), 2)                  AS cost_per_quitter,
       ROUND(100 * fin.spend_total / NULLIF(fin.allocation,0), 2)         AS spend_vs_allocation_pct
FROM fact_outcomes f
JOIN dim_geography g ON g.geo_key = f.geo_key AND g.org_type = 'LA'
JOIN dim_category c  ON c.category_key = f.category_key AND c.category_type = 'Age band' AND c.category = 'All ages'
LEFT JOIN fact_finance fin ON fin.geo_key = g.geo_key
WHERE f.sex = 'All persons'
GROUP BY g.org_code, g.org_name, g.region_name, g.peer_group, fin.allocation, fin.spend_delivery,
         fin.spend_aids, fin.spend_other, fin.spend_total;

-- National quarterly KPIs
CREATE OR REPLACE VIEW vw_national_quarterly AS
SELECT q.quarter, q.quarter_label, q.period,
       f.total_referred, f.set_quit_date, f.quit, f.quit_co,
       ROUND(100 * f.quit / f.set_quit_date, 2)         AS quit_rate_pct,
       ROUND(100 * f.set_quit_date / f.total_referred, 2) AS conversion_pct,
       ROUND(100 * f.quit_co / f.quit, 2)               AS co_validation_pct
FROM fact_outcomes f
JOIN dim_quarter q   ON q.quarter = f.quarter
JOIN dim_geography g ON g.geo_key = f.geo_key AND g.org_type = 'National'
JOIN dim_category c  ON c.category_key = f.category_key AND c.category_type = 'Age band' AND c.category = 'All ages'
WHERE f.sex = 'All persons';
