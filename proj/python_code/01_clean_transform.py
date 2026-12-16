"""
01_clean_transform.py
Clean the NHS Digital-style Stop Smoking Services (England) 2025-26 extracts and
reshape them into a star schema ready for MySQL, Excel and Power BI.

Inputs : data/raw/*.csv
Outputs: data/processed/{dim_geography,dim_category,dim_quarter,fact_outcomes,fact_finance,la_annual}.csv
         reports/data_quality_log.md
"""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT = ROOT / "data/raw", ROOT / "data/processed"
OUT.mkdir(parents=True, exist_ok=True)

OUTCOMES = RAW / "stat-stop-smok-serv-eng-2025-26-q4.csv"
FINANCE = RAW / "stat-stop-smok-serv-finance-eng-2025-26-q4.csv"

# Publication symbols: ':' = not available, '*' = suppressed (small numbers), 'z' = not applicable
MISSING = [":", "*", "z", ""]
log = []

# ------------------------------------------------------------------ outcomes
raw = pd.read_csv(OUTCOMES, dtype=str, keep_default_na=False)
log.append(f"- Outcomes file: **{len(raw):,} rows x {raw.shape[1]} columns**")

# count symbols before replacing them (documents suppression)
metric_cols = ["Total referred", "Recipients", "Set quit date", "Quit", "Not quit",
               "Not known", "Quit CO", "Unengaged quit"]
sym = {c: raw[c].isin([":", "*", "z"]).sum() for c in metric_cols}

df = raw.rename(columns={
    "FinancialYear": "financial_year", "Quarter": "quarter", "OrgType": "org_type",
    "OrgCode": "org_code", "OrgName": "org_name", "RegionCode": "region_code",
    "RegionName": "region_name", "Sex": "sex", "MonitoringCategoryType": "category_type",
    "MonitoringCategory": "category", "Total referred": "total_referred",
    "Recipients": "recipients", "Set quit date": "set_quit_date", "Quit": "quit",
    "Not quit": "not_quit", "Not known": "not_known", "Quit CO": "quit_co",
    "Unengaged quit": "unengaged_quit",
})
num = ["total_referred", "recipients", "set_quit_date", "quit", "not_quit",
       "not_known", "quit_co", "unengaged_quit"]
for c in num:
    df[c] = pd.to_numeric(df[c].where(~df[c].isin(MISSING)), errors="coerce")
df["quarter"] = df["quarter"].astype(int)

# 'z' (not applicable) is used as the category label for the Swap to Stop slice
df["category"] = df["category"].replace({"z": "Swap to stop", "Swap to stop": "Swap to stop"})
df["org_name"] = df["org_name"].str.strip()
df["category"] = df["category"].str.strip()

# published % columns: keep only to validate my recomputation, then drop
pub = raw[["Quit (%)"]].copy()
pub["quit_pct_pub"] = pd.to_numeric(pub["Quit (%)"].where(~pub["Quit (%)"].isin(MISSING)), errors="coerce")
chk = df["quit"] / df["set_quit_date"] * 100
both = pub["quit_pct_pub"].notna() & df["set_quit_date"].gt(0)
mad = (chk[both].round(1) - pub.loc[both, "quit_pct_pub"]).abs()
log.append(f"- Recomputed quit rate (quit / set quit date) matches the published `Quit (%)` on "
           f"**{(mad <= 0.1).mean():.2%}** of {both.sum():,} comparable rows (max abs diff {mad.max():.2f} pp)")

# integrity: quit cannot exceed set_quit_date
bad = df[df["quit"] > df["set_quit_date"]]
log.append(f"- Rows where quit > set_quit_date: **{len(bad)}**")
# duplicates on the natural key
key = ["quarter", "org_code", "sex", "category_type", "category"]
dups = df.duplicated(key).sum()
log.append(f"- Duplicate natural keys: **{dups}**")


# repeated-quarter check: an organisation whose Q(n) equals Q(n+1) on every comparable row is suspicious
_k = df[(df.org_type == "LA")].copy()
_k["sig"] = _k[num].fillna(-1).astype(int).astype(str).agg("|".join, axis=1)
_w = _k.pivot_table(index=["org_name", "sex", "category_type", "category"], columns="quarter", values="sig", aggfunc="first")
for a, b in [(1, 2), (2, 3), (3, 4)]:
    same = (_w[a] == _w[b]) & (_w[a] != "-1|-1|-1|-1|-1|-1|-1|-1")
    share = same.groupby(level="org_name").mean()
    sus = share[share > 0.9]
    log.append(f"- Quarter {a} vs {b}: organisations with >90% identical rows: **{', '.join(sus.index) if len(sus) else 'none'}**")

# ------------------------------------------------------------------ dimensions
geo = (df[["org_code", "org_name", "org_type", "region_code", "region_name"]]
       .drop_duplicates().sort_values(["org_type", "region_name", "org_name"]).reset_index(drop=True))
geo.insert(0, "geo_key", geo.index + 1)
assert geo.org_code.is_unique

# Peer groups for the Oxfordshire focus. The publication's lowest geography for Oxford is the county
# (Oxfordshire, E10000025): Oxford city is not reported separately. "Bordering" = authorities that share a
# boundary with Oxfordshire (my definition, geography-based, not a statistical-neighbour model).
BORDERING = ["Buckinghamshire", "West Berkshire", "Reading", "Wokingham", "Swindon",
             "Gloucestershire", "Warwickshire", "West Northamptonshire"]
def peer(r):
    if r.org_type == "National": return "England"
    if r.org_type == "LARegion": return "Region"
    if r.org_name == "Oxfordshire": return "Oxfordshire"
    if r.org_name in BORDERING: return "Bordering authority"
    if r.region_name == "South East": return "Other South East"
    return "Other England"
geo["peer_group"] = geo.apply(peer, axis=1)
missing = set(BORDERING) - set(geo.org_name)
assert not missing, missing

cat = (df[["category_type", "category"]].drop_duplicates()
       .sort_values(["category_type", "category"]).reset_index(drop=True))
cat.insert(0, "category_key", cat.index + 1)

quarters = pd.DataFrame({
    "quarter": [1, 2, 3, 4],
    "quarter_label": ["Q1 2025-26", "Q2 2025-26", "Q3 2025-26", "Q4 2025-26"],
    "period": ["Apr-Jun 2025", "Jul-Sep 2025", "Oct-Dec 2025", "Jan-Mar 2026"],
    "quarter_start": pd.to_datetime(["2025-04-01", "2025-07-01", "2025-10-01", "2026-01-01"]).date,
    "quarter_end": pd.to_datetime(["2025-06-30", "2025-09-30", "2025-12-31", "2026-03-31"]).date,
})

fact = (df.merge(geo[["geo_key", "org_code"]], on="org_code")
          .merge(cat, on=["category_type", "category"]))
fact = fact[["quarter", "geo_key", "sex", "category_key", *num]].sort_values(
    ["quarter", "geo_key", "category_key", "sex"]).reset_index(drop=True)
fact.insert(0, "fact_id", fact.index + 1)
for c in num:
    fact[c] = fact[c].astype("Int64")

# ------------------------------------------------------------------ finance
fin = pd.read_csv(FINANCE)
fin.columns = ["financial_year", "org_type", "org_code", "org_name", "region_code",
               "region_name", "category_type", "allocation", "spend_delivery",
               "spend_aids", "spend_other"]
fin = fin.merge(geo[["geo_key", "org_code"]], on="org_code", how="left")
log.append(f"- Finance file: **{len(fin)} rows**; unmatched org codes vs outcomes: "
           f"**{fin.geo_key.isna().sum()}**")
fin["spend_total"] = fin[["spend_delivery", "spend_aids", "spend_other"]].sum(axis=1)
fin["spend_vs_allocation_pct"] = np.where(fin.allocation > 0, fin.spend_total / fin.allocation * 100, np.nan)
fin_out = fin[["geo_key", "financial_year", "allocation", "spend_delivery", "spend_aids",
               "spend_other", "spend_total"]]

# LA-level financial reconciliation: do LAs sum to the national line?
la = fin[fin.org_type == "LA"]
nat = fin[fin.org_type == "National"].iloc[0]
for col in ["allocation", "spend_delivery", "spend_aids", "spend_other"]:
    diff = la[col].sum() - nat[col]
    log.append(f"- Finance reconciliation `{col}`: sum of LAs minus national = **{diff:,.0f}**")

# ------------------------------------------------------------------ LA annual analytical table
tot = df[(df.org_type == "LA") & (df.sex == "All persons") & (df.category == "All ages")]
annual = (tot.groupby(["org_code", "org_name", "region_name"], as_index=False)
             .agg(total_referred=("total_referred", "sum"), set_quit_date=("set_quit_date", "sum"),
                  quit=("quit", "sum"), not_quit=("not_quit", "sum"), quit_co=("quit_co", "sum")))
annual = annual.merge(fin[["org_code", "allocation", "spend_delivery", "spend_aids", "spend_other",
                           "spend_total"]], on="org_code", how="left")
annual["quit_rate_pct"] = (annual.quit / annual.set_quit_date * 100).round(2)
annual["co_validation_pct"] = (annual.quit_co / annual.quit * 100).round(2)
annual["cost_per_quitter"] = np.where(annual.quit > 0, annual.spend_total / annual.quit, np.nan).round(2)
annual["cost_per_setquit"] = np.where(annual.set_quit_date > 0, annual.spend_total / annual.set_quit_date, np.nan).round(2)
annual["spend_vs_allocation_pct"] = np.where(annual.allocation > 0, annual.spend_total / annual.allocation * 100, np.nan).round(2)

# ------------------------------------------------------------------ write
geo.to_csv(OUT / "dim_geography.csv", index=False)
cat.to_csv(OUT / "dim_category.csv", index=False)
quarters.to_csv(OUT / "dim_quarter.csv", index=False)
fact.to_csv(OUT / "fact_outcomes.csv", index=False)
fin_out.to_csv(OUT / "fact_finance.csv", index=False)
annual.to_csv(OUT / "la_annual.csv", index=False)

# metric availability by category type (important modelling finding)
avail = (df.groupby("category_type")[num].apply(lambda g: g.notna().mean()).round(2)
           .loc[:, ["total_referred", "set_quit_date", "quit", "not_quit", "quit_co"]])

report = ["# Data quality log", "", *log, "",
          "## Publication symbols converted to NULL (count of cells)",
          *[f"- `{c}`: {v:,}" for c, v in sym.items()], "",
          "## Share of rows populated, by category type",
          avail.to_markdown(), "",
          f"## Output tables", f"- fact_outcomes {len(fact):,} rows, dim_geography {len(geo)}, "
          f"dim_category {len(cat)}, fact_finance {len(fin_out)}, la_annual {len(annual)}"]
(ROOT / "reports/data_quality_log.md").write_text("\n".join(report))
print("\n".join(report))
