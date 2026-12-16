"""
04_load_mysql.py - load the processed star schema into MySQL with pandas + SQLAlchemy.
Usage:  export MYSQL_URL="mysql+pymysql://user:password@localhost:3306/stop_smoking"
        python python/04_load_mysql.py
Run sql/01_schema.sql first (creates the empty tables, keys and constraints).
Credentials are read from the environment so they are never committed to Git.
"""
import os
from pathlib import Path
import pandas as pd
from sqlalchemy import create_engine, text

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "data/processed"
url = os.environ.get("MYSQL_URL")
if not url:
    raise SystemExit("Set MYSQL_URL, e.g. mysql+pymysql://root:pw@localhost:3306/stop_smoking")
engine = create_engine(url)

order = ["dim_quarter", "dim_geography", "dim_category", "fact_outcomes", "fact_finance"]
with engine.begin() as con:
    con.execute(text("SET FOREIGN_KEY_CHECKS = 0"))
    for t in reversed(order):
        con.execute(text(f"TRUNCATE TABLE {t}"))
    for t in order:
        df = pd.read_csv(P / f"{t}.csv")
        df = df.astype(object).where(df.notna(), None)          # NaN -> NULL
        df.to_sql(t, con, if_exists="append", index=False, chunksize=10_000, method="multi")
        print(f"loaded {t:15s} {len(df):>8,} rows")
    con.execute(text("SET FOREIGN_KEY_CHECKS = 1"))

with engine.connect() as con:                      # row-count reconciliation: database vs CSV
    for t in order:
        n_db = con.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar()
        n_csv = len(pd.read_csv(P / f"{t}.csv"))
        assert n_db == n_csv, f"{t}: {n_db} rows in MySQL vs {n_csv} in CSV"
    print("reconciled: all tables match the CSV row counts. Now run sql/03_views.sql")
