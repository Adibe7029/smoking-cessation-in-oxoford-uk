-- 02_load_data.sql  |  run from the project root:  mysql --local-infile=1 -u root -p < sql/02_load_data.sql
-- (Alternative: python/03_load_mysql.py does the same load with pandas + SQLAlchemy.)
USE stop_smoking;
SET GLOBAL local_infile = 1;
SET FOREIGN_KEY_CHECKS = 0;

LOAD DATA LOCAL INFILE 'data/processed/dim_quarter.csv' INTO TABLE dim_quarter
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES;

LOAD DATA LOCAL INFILE 'data/processed/dim_geography.csv' INTO TABLE dim_geography
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES
  (geo_key, org_code, org_name, org_type, region_code, region_name, peer_group);

LOAD DATA LOCAL INFILE 'data/processed/dim_category.csv' INTO TABLE dim_category
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES
  (category_key, category_type, category);

LOAD DATA LOCAL INFILE 'data/processed/fact_outcomes.csv' INTO TABLE fact_outcomes
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES
  (fact_id, quarter, geo_key, sex, category_key, @tr, @rc, @sq, @q, @nq, @nk, @qc, @uq)
  SET total_referred = NULLIF(@tr,''), recipients = NULLIF(@rc,''), set_quit_date = NULLIF(@sq,''),
      quit = NULLIF(@q,''), not_quit = NULLIF(@nq,''), not_known = NULLIF(@nk,''),
      quit_co = NULLIF(@qc,''), unengaged_quit = NULLIF(@uq,'');

LOAD DATA LOCAL INFILE 'data/processed/fact_finance.csv' INTO TABLE fact_finance
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES
  (geo_key, financial_year, allocation, spend_delivery, spend_aids, spend_other, spend_total);

SET FOREIGN_KEY_CHECKS = 1;
SELECT 'dim_quarter' t, COUNT(*) n FROM dim_quarter UNION ALL SELECT 'dim_geography', COUNT(*) FROM dim_geography
UNION ALL SELECT 'dim_category', COUNT(*) FROM dim_category UNION ALL SELECT 'fact_outcomes', COUNT(*) FROM fact_outcomes
UNION ALL SELECT 'fact_finance', COUNT(*) FROM fact_finance;
