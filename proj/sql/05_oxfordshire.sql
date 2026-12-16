-- 05_oxfordshire.sql  |  SMOKING CESSATION IN OXFORD, UK
-- "Oxford" = Oxfordshire county (E10000025): the lowest geography the publication reports for Oxford.
-- Bordering authorities = the 8 authorities sharing a boundary (peer_group = 'Bordering authority').
-- Every query here is reproduced in the Python analysis (reports/oxford_findings.json) and in Power BI.
USE stop_smoking;

-- O1. Oxfordshire by quarter vs England, with a duplicate-row check
--     Q2 is identical to Q1 on every published figure -> flagged as a probable reporting error.
WITH ox AS (
  SELECT quarter, total_referred, set_quit_date, quit, not_quit, quit_co,
         LAG(total_referred) OVER w AS p_ref, LAG(set_quit_date) OVER w AS p_set, LAG(quit) OVER w AS p_quit,
         LAG(not_quit) OVER w AS p_nq, LAG(quit_co) OVER w AS p_co
  FROM vw_outcomes
  WHERE org_name = 'Oxfordshire' AND sex = 'All persons' AND category_type = 'Age band' AND category = 'All ages'
  WINDOW w AS (ORDER BY quarter)),
eng AS (SELECT quarter, quit_rate_pct AS england_quit_rate FROM vw_national_quarterly)
SELECT ox.quarter, ox.total_referred, ox.set_quit_date, ox.quit,
       ROUND(100 * ox.quit / ox.set_quit_date, 1)            AS oxon_quit_rate,
       eng.england_quit_rate,
       ROUND(100 * ox.quit / ox.set_quit_date - eng.england_quit_rate, 1) AS gap_pp,
       CASE WHEN ox.total_referred = ox.p_ref AND ox.set_quit_date = ox.p_set AND ox.quit = ox.p_quit
                 AND ox.not_quit = ox.p_nq AND ox.quit_co = ox.p_co
            THEN 'IDENTICAL TO PREVIOUS QUARTER' ELSE 'ok' END AS duplicate_check
FROM ox JOIN eng USING (quarter)
ORDER BY ox.quarter;

-- O2. Headline KPIs: as published vs excluding the suspect Q2
SELECT 'As published (Q1-Q4)' AS basis, SUM(set_quit_date) AS set_quit_date, SUM(quit) AS quit,
       ROUND(100 * SUM(quit) / SUM(set_quit_date), 1) AS quit_rate_pct
FROM vw_outcomes WHERE org_name = 'Oxfordshire' AND sex = 'All persons' AND category_type = 'Age band' AND category = 'All ages'
UNION ALL
SELECT 'Excluding Q2', SUM(set_quit_date), SUM(quit), ROUND(100 * SUM(quit) / SUM(set_quit_date), 1)
FROM vw_outcomes WHERE org_name = 'Oxfordshire' AND sex = 'All persons' AND category_type = 'Age band' AND category = 'All ages' AND quarter <> 2;

-- O3. Benchmark table: Oxfordshire vs bordering authorities vs South East vs England (pooled, not averaged)
SELECT grp_name, COUNT(*) AS areas, SUM(total_referred) AS referred, SUM(set_quit_date) AS set_quit_date, SUM(quit) AS quit,
       ROUND(100 * SUM(quit) / SUM(set_quit_date), 1)                                            AS quit_rate_pct,
       ROUND(100 * SUM(set_quit_date) / SUM(total_referred), 1)                                  AS conversion_pct,
       ROUND(100 * SUM(quit_co) / SUM(quit), 1)                                                  AS co_validation_pct,
       ROUND(SUM(CASE WHEN spend_total > 0 THEN spend_total END) / SUM(CASE WHEN spend_total > 0 THEN quit END)) AS cost_per_quitter
FROM (
  SELECT '1 Oxfordshire' AS grp_name, a.* FROM vw_la_annual a WHERE peer_group = 'Oxfordshire'
  UNION ALL SELECT '2 Bordering authorities', a.* FROM vw_la_annual a WHERE peer_group = 'Bordering authority'
  UNION ALL SELECT '3 South East', a.* FROM vw_la_annual a WHERE region_name = 'South East'
  UNION ALL SELECT '4 England', a.* FROM vw_la_annual a) x
GROUP BY grp_name ORDER BY grp_name;

-- O4. Where does Oxfordshire rank? (England / South East / bordering authorities)
--     Ranks are 1 + the number of areas with a strictly higher quit rate (same as RANK(), portable everywhere).
SELECT o.org_name, o.quit_rate_pct,
       1 + (SELECT COUNT(*) FROM vw_la_annual a WHERE a.set_quit_date > 0 AND a.quit_rate_pct > o.quit_rate_pct)                         AS rank_england,
       (SELECT COUNT(*) FROM vw_la_annual a WHERE a.set_quit_date > 0)                                                                 AS n_england,
       1 + (SELECT COUNT(*) FROM vw_la_annual a WHERE a.set_quit_date > 0 AND a.region_name = o.region_name AND a.quit_rate_pct > o.quit_rate_pct) AS rank_south_east,
       (SELECT COUNT(*) FROM vw_la_annual a WHERE a.set_quit_date > 0 AND a.region_name = o.region_name)                               AS n_south_east,
       1 + (SELECT COUNT(*) FROM vw_la_annual a WHERE a.peer_group = 'Bordering authority' AND a.quit_rate_pct > o.quit_rate_pct)      AS rank_among_bordering_plus_oxon,
       1 + (SELECT COUNT(*) FROM vw_la_annual a WHERE a.peer_group = 'Bordering authority')                                            AS n_bordering_plus_oxon
FROM vw_la_annual o WHERE o.org_name = 'Oxfordshire';

-- O5. League table of Oxfordshire and its neighbours (colour-code in Power BI)
SELECT org_name, peer_group, region_name, set_quit_date, quit_rate_pct, co_validation_pct, cost_per_quitter,
       RANK() OVER (ORDER BY quit_rate_pct DESC) AS rank_in_group
FROM vw_la_annual WHERE peer_group IN ('Oxfordshire', 'Bordering authority') AND set_quit_date > 0
ORDER BY quit_rate_pct DESC;

-- O6. Is Oxfordshire's quit rate unusual? Funnel z-score, binomial and overdispersion-adjusted (phi = 24.92 from Python)
WITH eng AS (SELECT SUM(quit) / SUM(set_quit_date) AS p FROM vw_la_annual)
SELECT org_name, set_quit_date, quit_rate_pct,
       ROUND((quit / set_quit_date - p) / SQRT(p * (1 - p) / set_quit_date), 2)            AS z_binomial,
       ROUND((quit / set_quit_date - p) / SQRT(24.92 * p * (1 - p) / set_quit_date), 2)    AS z_adjusted,
       CASE WHEN ABS((quit / set_quit_date - p) / SQRT(24.92 * p * (1 - p) / set_quit_date)) > 3.09 THEN 'Outside 99.8% limits'
            WHEN ABS((quit / set_quit_date - p) / SQRT(24.92 * p * (1 - p) / set_quit_date)) > 1.96 THEN 'Outside 95% limits'
            ELSE 'Within expected range' END                                              AS funnel_verdict
FROM vw_la_annual CROSS JOIN eng WHERE org_name = 'Oxfordshire';

-- O7. Segment gaps: Oxfordshire vs England with z-test (two-proportion, Oxfordshire vs rest of England)
WITH ox AS (
  SELECT category_type, category, SUM(set_quit_date) AS n, SUM(quit) AS x FROM vw_outcomes
  WHERE org_name = 'Oxfordshire' AND sex = 'All persons' AND category <> 'All ages'
    AND category_type IN ('Age band','Socio-economic classification','Pharmacotherapy received','Intervention type','Intervention setting')
  GROUP BY category_type, category),
en AS (
  SELECT category_type, category, SUM(set_quit_date) AS n, SUM(quit) AS x FROM vw_outcomes
  WHERE org_type = 'National' AND sex = 'All persons' AND category <> 'All ages'
    AND category_type IN ('Age band','Socio-economic classification','Pharmacotherapy received','Intervention type','Intervention setting')
  GROUP BY category_type, category)
SELECT ox.category_type, ox.category, ox.n AS oxon_n, ROUND(100 * ox.x / ox.n, 1) AS oxon_rate, ROUND(100 * en.x / en.n, 1) AS england_rate,
       ROUND(100 * (ox.x / ox.n - en.x / en.n), 1) AS gap_pp,
       ROUND((ox.x / ox.n - (en.x - ox.x) / (en.n - ox.n)) /
             SQRT(((en.x) / en.n) * (1 - en.x / en.n) * (1 / ox.n + 1 / (en.n - ox.n))), 2) AS z_approx,
       CASE WHEN ox.n < 50 THEN 'Too few to judge (n<50)' ELSE 'see z' END AS note
FROM ox JOIN en USING (category_type, category)
WHERE ox.n >= 50 ORDER BY ox.category_type, gap_pp DESC;

-- O8. The employment gap (Oxfordshire vs England) - pivoted
SELECT 'Oxfordshire' AS area,
       ROUND(100 * SUM(CASE WHEN category = 'Managerial and professional occupations' THEN quit END) / SUM(CASE WHEN category = 'Managerial and professional occupations' THEN set_quit_date END), 1) AS managerial_pct,
       ROUND(100 * SUM(CASE WHEN category = 'Never worked or unemployed for over 1 year' THEN quit END) / SUM(CASE WHEN category = 'Never worked or unemployed for over 1 year' THEN set_quit_date END), 1) AS unemployed_pct
FROM vw_outcomes WHERE org_name = 'Oxfordshire' AND sex = 'All persons' AND category_type = 'Socio-economic classification'
UNION ALL
SELECT 'England',
       ROUND(100 * SUM(CASE WHEN category = 'Managerial and professional occupations' THEN quit END) / SUM(CASE WHEN category = 'Managerial and professional occupations' THEN set_quit_date END), 1),
       ROUND(100 * SUM(CASE WHEN category = 'Never worked or unemployed for over 1 year' THEN quit END) / SUM(CASE WHEN category = 'Never worked or unemployed for over 1 year' THEN set_quit_date END), 1)
FROM vw_outcomes WHERE org_type = 'National' AND sex = 'All persons' AND category_type = 'Socio-economic classification';

-- O9. Service mix: share of quit dates by support type and by setting, Oxfordshire vs England
SELECT 'Intervention type' AS dimension, category,
       ROUND(100 * SUM(CASE WHEN org_name = 'Oxfordshire' THEN set_quit_date END) / SUM(SUM(CASE WHEN org_name = 'Oxfordshire' THEN set_quit_date END)) OVER (), 1) AS oxon_share_pct,
       ROUND(100 * SUM(CASE WHEN org_type = 'National'    THEN set_quit_date END) / SUM(SUM(CASE WHEN org_type = 'National'    THEN set_quit_date END)) OVER (), 1) AS england_share_pct
FROM vw_outcomes WHERE (org_name = 'Oxfordshire' OR org_type = 'National') AND sex = 'All persons' AND category_type = 'Intervention type'
GROUP BY category
UNION ALL
SELECT 'Intervention setting', category,
       ROUND(100 * SUM(CASE WHEN org_name = 'Oxfordshire' THEN set_quit_date END) / SUM(SUM(CASE WHEN org_name = 'Oxfordshire' THEN set_quit_date END)) OVER (), 1),
       ROUND(100 * SUM(CASE WHEN org_type = 'National'    THEN set_quit_date END) / SUM(SUM(CASE WHEN org_type = 'National'    THEN set_quit_date END)) OVER (), 1)
FROM vw_outcomes WHERE (org_name = 'Oxfordshire' OR org_type = 'National') AND sex = 'All persons' AND category_type = 'Intervention setting'
GROUP BY category
ORDER BY dimension, oxon_share_pct DESC;

-- O10. Money: Oxfordshire spend, mix and cost per quitter vs peers
SELECT org_name, peer_group, allocation, spend_total, ROUND(spend_vs_allocation_pct, 1) AS spend_vs_alloc_pct,
       ROUND(100 * spend_delivery / spend_total, 1) AS delivery_pct, ROUND(100 * spend_aids / spend_total, 1) AS aids_pct,
       ROUND(100 * spend_other / spend_total, 1) AS other_pct, cost_per_quitter,
       RANK() OVER (ORDER BY cost_per_quitter) AS cheapest_rank
FROM vw_la_annual WHERE spend_total > 0 AND quit > 0 AND (peer_group IN ('Oxfordshire','Bordering authority'))
ORDER BY cost_per_quitter;

-- O11. Oxfordshire data-quality checks (run before trusting any Oxfordshire number)
SELECT 'Quarters identical to the previous quarter (age-band all-ages row)' AS check_name, COUNT(*) AS value
FROM (SELECT quarter,
             total_referred = LAG(total_referred) OVER w AND set_quit_date = LAG(set_quit_date) OVER w
             AND quit = LAG(quit) OVER w AND not_quit = LAG(not_quit) OVER w AND quit_co = LAG(quit_co) OVER w AS same
      FROM vw_outcomes WHERE org_name = 'Oxfordshire' AND sex = 'All persons' AND category_type = 'Age band' AND category = 'All ages'
      WINDOW w AS (ORDER BY quarter)) t WHERE same = 1
UNION ALL SELECT 'Ethnicity "Not stated" quit dates (all quarters)', SUM(set_quit_date) FROM vw_outcomes
  WHERE org_name = 'Oxfordshire' AND sex = 'All persons' AND category_type = 'Ethnicity grouped' AND category = 'Not stated'
UNION ALL SELECT 'Quit dates with no medication recorded', SUM(set_quit_date) FROM vw_outcomes
  WHERE org_name = 'Oxfordshire' AND sex = 'All persons' AND category = 'Did not use any licensed medication or unlicensed NRT'
UNION ALL SELECT 'Oxfordshire spend reported (GBP)', spend_total FROM vw_la_annual WHERE org_name = 'Oxfordshire';
