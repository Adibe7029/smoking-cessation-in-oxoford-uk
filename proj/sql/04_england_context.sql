-- 04_analysis_queries.sql  |  business questions answered in SQL (CTEs, window functions)
USE stop_smoking;

-- Q1. National funnel by quarter with quarter-on-quarter change
SELECT quarter_label, total_referred, set_quit_date, quit, quit_rate_pct,
       ROUND(100 * (set_quit_date - LAG(set_quit_date) OVER (ORDER BY quarter)) / LAG(set_quit_date) OVER (ORDER BY quarter), 1) AS qoq_set_quit_pct,
       ROUND(quit_rate_pct - LAG(quit_rate_pct) OVER (ORDER BY quarter), 2) AS qoq_quit_rate_pp
FROM vw_national_quarterly ORDER BY quarter;

-- Q2. Regional league table: quit rate rank, volume share and cost per quitter
--     (cost metrics exclude local authorities that reported zero spend)
WITH la AS (SELECT * FROM vw_la_annual)
SELECT region_name,
       SUM(set_quit_date)                                           AS set_quit_date,
       SUM(quit)                                                    AS quit,
       ROUND(100 * SUM(quit) / SUM(set_quit_date), 1)               AS quit_rate_pct,
       RANK() OVER (ORDER BY SUM(quit) / SUM(set_quit_date) DESC)   AS quit_rate_rank,
       ROUND(100 * SUM(quit) / SUM(SUM(quit)) OVER (), 1)           AS share_of_national_quits_pct,
       ROUND(SUM(CASE WHEN spend_total > 0 THEN spend_total END) / SUM(CASE WHEN spend_total > 0 THEN quit END), 0) AS cost_per_quitter
FROM la GROUP BY region_name ORDER BY quit_rate_rank;

-- Q3. Top 10 and bottom 10 local authorities by quit rate (min 500 quit dates set)
(SELECT 'Top 10' AS grp, org_name, region_name, set_quit_date, quit_rate_pct FROM vw_la_annual WHERE set_quit_date >= 500 ORDER BY quit_rate_pct DESC LIMIT 10)
UNION ALL
(SELECT 'Bottom 10', org_name, region_name, set_quit_date, quit_rate_pct FROM vw_la_annual WHERE set_quit_date >= 500 ORDER BY quit_rate_pct ASC LIMIT 10);

-- Q4. Pareto: how concentrated are quitters across local authorities?
WITH ranked AS (
  SELECT org_name, quit, SUM(quit) OVER (ORDER BY quit DESC, org_name) AS running_quit, SUM(quit) OVER () AS total_quit,
         ROW_NUMBER() OVER (ORDER BY quit DESC, org_name) AS rn, COUNT(*) OVER () AS n
  FROM vw_la_annual)
SELECT rn AS la_rank, org_name, quit, ROUND(100 * running_quit / total_quit, 1) AS cumulative_share_pct,
       ROUND(100 * rn / n, 1) AS pct_of_las
FROM ranked WHERE rn IN (10, 20, 30, 50, 75, 100, 153) ORDER BY rn;

-- Q5. Segment quit rates vs England (Wilson-free comparison + gap in percentage points)
WITH eng AS (
  SELECT SUM(quit) / SUM(set_quit_date) AS p FROM vw_outcomes
  WHERE org_type = 'National' AND sex = 'All persons' AND category_type = 'Pharmacotherapy received'),
seg AS (
  SELECT category_type, category, SUM(set_quit_date) AS n, SUM(quit) AS x
  FROM vw_outcomes WHERE org_type = 'National' AND sex = 'All persons'
    AND category_type IN ('Pharmacotherapy received','Intervention type','Socio-economic classification')
  GROUP BY category_type, category)
SELECT category_type, category, n AS set_quit_date, ROUND(100 * x / n, 1) AS quit_rate_pct,
       ROUND(100 * (x / n - eng.p), 1) AS gap_vs_england_pp,
       ROUND((x / n - eng.p) / SQRT(eng.p * (1 - eng.p) / n), 1) AS z_score
FROM seg CROSS JOIN eng WHERE n >= 500
ORDER BY category_type, quit_rate_pct DESC;

-- Q6. Sex gap by age band (national) - pivot with conditional aggregation
SELECT category AS age_band,
       ROUND(100 * SUM(CASE WHEN sex='Male'   THEN quit END) / SUM(CASE WHEN sex='Male'   THEN set_quit_date END), 1) AS male_quit_rate,
       ROUND(100 * SUM(CASE WHEN sex='Female' THEN quit END) / SUM(CASE WHEN sex='Female' THEN set_quit_date END), 1) AS female_quit_rate,
       ROUND(100 * SUM(CASE WHEN sex='Male' THEN quit END) / SUM(CASE WHEN sex='Male' THEN set_quit_date END)
           - 100 * SUM(CASE WHEN sex='Female' THEN quit END) / SUM(CASE WHEN sex='Female' THEN set_quit_date END), 1) AS gap_pp
FROM vw_outcomes WHERE org_type='National' AND category_type='Age band' AND category <> 'All ages' AND sex IN ('Male','Female')
GROUP BY category ORDER BY MIN(category);

-- Q7. Cost-efficiency quartiles: do cheaper areas get better results?
WITH la AS (SELECT * FROM vw_la_annual WHERE spend_total > 0 AND quit > 0),
q AS (SELECT la.*, NTILE(4) OVER (ORDER BY cost_per_quitter) AS cost_quartile FROM la)
SELECT cost_quartile, COUNT(*) AS las, ROUND(MIN(cost_per_quitter)) AS min_cpq, ROUND(MAX(cost_per_quitter)) AS max_cpq,
       ROUND(100 * SUM(quit) / SUM(set_quit_date), 1) AS pooled_quit_rate_pct,
       ROUND(AVG(spend_vs_allocation_pct), 0) AS avg_spend_vs_allocation_pct
FROM q GROUP BY cost_quartile ORDER BY cost_quartile;

-- Q8. Funnel-plot z-scores in SQL (binomial, before overdispersion adjustment)
WITH eng AS (SELECT SUM(quit) / SUM(set_quit_date) AS p FROM vw_la_annual)
SELECT org_name, region_name, set_quit_date, quit_rate_pct,
       ROUND((quit / set_quit_date - eng.p) / SQRT(eng.p * (1 - eng.p) / set_quit_date), 1) AS z_binomial
FROM vw_la_annual CROSS JOIN eng WHERE set_quit_date >= 20 ORDER BY z_binomial DESC LIMIT 10;

-- Q9. Spend mix by region (share of spend on delivery vs aids vs other)
SELECT region_name,
       ROUND(100 * SUM(spend_delivery) / SUM(spend_total), 1) AS delivery_pct,
       ROUND(100 * SUM(spend_aids)     / SUM(spend_total), 1) AS aids_pct,
       ROUND(100 * SUM(spend_other)    / SUM(spend_total), 1) AS other_pct,
       ROUND(100 * SUM(spend_total)    / SUM(allocation), 1)  AS spend_vs_allocation_pct
FROM vw_la_annual WHERE spend_total > 0 GROUP BY region_name ORDER BY spend_vs_allocation_pct DESC;

-- Q10. Data quality checks
SELECT 'LA quits do not sum to national' AS check_name,
       (SELECT SUM(quit) FROM vw_la_annual) - (SELECT SUM(quit) FROM vw_national_quarterly) AS difference
UNION ALL SELECT 'Rows where quit > set_quit_date', COUNT(*) FROM fact_outcomes WHERE quit > set_quit_date
UNION ALL SELECT 'LAs with zero reported spend',  COUNT(*) FROM vw_la_annual WHERE spend_total = 0
UNION ALL SELECT 'LAs with zero allocation',      COUNT(*) FROM vw_la_annual WHERE allocation = 0
UNION ALL SELECT 'LAs with no quit dates set',    COUNT(*) FROM vw_la_annual WHERE set_quit_date = 0;
