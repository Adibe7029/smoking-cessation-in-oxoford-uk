-- 01_schema.sql  |  MySQL 8.0 (also runs on MariaDB 10.5+)
-- Star schema for England Stop Smoking Services 2025-26
DROP DATABASE IF EXISTS stop_smoking;
CREATE DATABASE stop_smoking CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE stop_smoking;

CREATE TABLE dim_quarter (
  quarter        TINYINT PRIMARY KEY,
  quarter_label  VARCHAR(12) NOT NULL,
  period         VARCHAR(16) NOT NULL,
  quarter_start  DATE NOT NULL,
  quarter_end    DATE NOT NULL
);

CREATE TABLE dim_geography (
  geo_key      SMALLINT PRIMARY KEY,
  org_code     CHAR(9) NOT NULL UNIQUE,
  org_name     VARCHAR(80) NOT NULL,
  org_type     ENUM('National','LARegion','LA') NOT NULL,
  region_code  CHAR(9) NOT NULL,
  region_name  VARCHAR(40) NOT NULL,
  peer_group   VARCHAR(24) NOT NULL,   -- Oxfordshire | Bordering authority | Other South East | Other England | Region | England
  KEY ix_geo_type_region (org_type, region_name),
  KEY ix_geo_peer (peer_group)
);

CREATE TABLE dim_category (
  category_key  SMALLINT PRIMARY KEY,
  category_type VARCHAR(40) NOT NULL,
  category      VARCHAR(100) NOT NULL,
  UNIQUE KEY uq_category (category_type, category)
);

-- Grain: quarter x organisation x sex x monitoring category
-- NULL = suppressed (*), not available (:) or not applicable (z) in the source publication
CREATE TABLE fact_outcomes (
  fact_id         INT PRIMARY KEY,
  quarter         TINYINT  NOT NULL,
  geo_key         SMALLINT NOT NULL,
  sex             ENUM('All persons','Female','Male','Other gender') NOT NULL,
  category_key    SMALLINT NOT NULL,
  total_referred  INT NULL,
  recipients      INT NULL,
  set_quit_date   INT NULL,
  quit            INT NULL,
  not_quit        INT NULL,
  not_known       INT NULL,
  quit_co         INT NULL,
  unengaged_quit  INT NULL,
  UNIQUE KEY uq_grain (quarter, geo_key, sex, category_key),
  KEY ix_geo (geo_key), KEY ix_cat (category_key),
  CONSTRAINT fk_o_q   FOREIGN KEY (quarter)      REFERENCES dim_quarter(quarter),
  CONSTRAINT fk_o_g   FOREIGN KEY (geo_key)      REFERENCES dim_geography(geo_key),
  CONSTRAINT fk_o_c   FOREIGN KEY (category_key) REFERENCES dim_category(category_key)
);

-- Grain: organisation, financial year to date (full year at Q4). GBP.
CREATE TABLE fact_finance (
  geo_key         SMALLINT PRIMARY KEY,
  financial_year  CHAR(7) NOT NULL,
  allocation      DECIMAL(14,0) NOT NULL,
  spend_delivery  DECIMAL(14,0) NOT NULL,
  spend_aids      DECIMAL(14,0) NOT NULL,
  spend_other     DECIMAL(14,0) NOT NULL,
  spend_total     DECIMAL(14,0) NOT NULL,
  CONSTRAINT fk_f_g FOREIGN KEY (geo_key) REFERENCES dim_geography(geo_key)
);
