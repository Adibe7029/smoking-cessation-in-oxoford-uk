"""
02_england_context.py  -  England-wide context analysis (benchmarks for the Oxfordshire focus).
Reads data/processed/*.csv, writes figures to reports/figures and summary tables to
data/processed/analysis_*.csv (plain CSV extracts, usable from any tool).
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import statsmodels.api as sm
from scipy import stats
from statsmodels.stats.proportion import proportion_confint, proportions_ztest

ROOT = Path(__file__).resolve().parents[1]
P, FIG = ROOT / "data/processed", ROOT / "reports/figures"
FIG.mkdir(parents=True, exist_ok=True)

BLUE, DARK, TEAL, AMBER, RED, GREY = "#005EB8", "#003087", "#00A499", "#ED8B00", "#DA291C", "#768692"
plt.rcParams.update({"font.family": "DejaVu Sans", "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titleweight": "bold", "axes.titlesize": 12, "figure.dpi": 130})

f = pd.read_csv(P / "fact_outcomes.csv")
g = pd.read_csv(P / "dim_geography.csv")
c = pd.read_csv(P / "dim_category.csv")
la = pd.read_csv(P / "la_annual.csv")
d = f.merge(g, on="geo_key").merge(c, on="category_key")
nat = d[d.org_type == "National"]
findings = {}

def wilson(df):
    lo, hi = proportion_confint(df["quit"], df["set_quit_date"], method="wilson")
    df = df.assign(quit_rate=df.quit / df.set_quit_date * 100, ci_lo=lo * 100, ci_hi=hi * 100)
    return df

# ---------------------------------------------------------------- 1. quarterly trend
q = (nat[(nat.sex == "All persons") & (nat.category == "All ages")]
     .groupby("quarter")[["total_referred", "set_quit_date", "quit", "quit_co"]].sum().reset_index())
q["quit_rate"] = q.quit / q.set_quit_date * 100
q["conversion_rate"] = q.set_quit_date / q.total_referred * 100
q["co_validation"] = q.quit_co / q.quit * 100
q.to_csv(P / "analysis_quarterly.csv", index=False)

# chi-square: Q4 vs Q1-Q3 quit rate
q4 = q[q.quarter == 4].iloc[0]; r = q[q.quarter < 4].sum()
tab = [[q4.quit, q4.set_quit_date - q4.quit], [r.quit, r.set_quit_date - r.quit]]
chi2, p_q4, _, _ = stats.chi2_contingency(tab)
findings["quarterly"] = {"annual_referred": int(q.total_referred.sum()), "annual_set_quit": int(q.set_quit_date.sum()),
                         "annual_quit": int(q.quit.sum()), "annual_quit_rate": round(q.quit.sum() / q.set_quit_date.sum() * 100, 1),
                         "q4_vs_q1": [round(q.quit_rate.iloc[3], 1), round(q.quit_rate.iloc[0], 1)],
                         "q4_set_quit_uplift_vs_q1_3_avg_pct": round((q4.set_quit_date / q.set_quit_date[:3].mean() - 1) * 100, 1),
                         "chi2_q4_vs_rest_p": float(p_q4)}

fig, ax = plt.subplots(1, 2, figsize=(11, 4))
lbl = ["Q1\nApr-Jun", "Q2\nJul-Sep", "Q3\nOct-Dec", "Q4\nJan-Mar"]
x = np.arange(4); w = .27
ax[0].bar(x - w, q.total_referred / 1e3, w, color=GREY, label="Referred")
ax[0].bar(x, q.set_quit_date / 1e3, w, color=BLUE, label="Set quit date")
ax[0].bar(x + w, q.quit / 1e3, w, color=TEAL, label="4-week quitters")
ax[0].set_xticks(x, lbl); ax[0].set_ylabel("Thousands"); ax[0].legend(frameon=False)
ax[0].set_title("Q4 (Jan-Mar) peak in demand")
ax[1].plot(x, q.quit_rate, "-o", color=DARK, lw=2.5)
for i, v in enumerate(q.quit_rate): ax[1].annotate(f"{v:.1f}%", (i, v), textcoords="offset points", xytext=(0, 9), ha="center")
ax[1].set_xticks(x, lbl); ax[1].set_ylim(48, 58); ax[1].set_ylabel("Quit rate (% of set quit date)")
ax[1].set_title("Quit rate rises through the year")
fig.tight_layout(); fig.savefig(FIG / "01_quarterly_trend.png"); plt.close(fig)

# ---------------------------------------------------------------- 2. demographics / interventions
nat_all = nat[nat.sex == "All persons"]
overall = nat_all[(nat_all.category_type == "Age band") & (nat_all.category == "All ages")][["set_quit_date", "quit"]].sum()
p0 = overall.quit / overall.set_quit_date

def slice_(ctype, drop=()):
    s = (nat_all[(nat_all.category_type == ctype) & (~nat_all.category.isin(drop))]
         .groupby("category")[["set_quit_date", "quit"]].sum().reset_index())
    s = wilson(s)
    s["category_type"] = ctype
    # two-proportion z-test vs everyone else
    zs, ps = [], []
    for _, row in s.iterrows():
        rest_n, rest_x = overall.set_quit_date - row.set_quit_date, overall.quit - row.quit
        z, p = proportions_ztest([row.quit, rest_x], [row.set_quit_date, rest_n])
        zs.append(z); ps.append(p)
    s["z_vs_rest"], s["p_value"] = zs, ps
    s["gap_vs_national_pp"] = s.quit_rate - p0 * 100
    return s.sort_values("quit_rate")

def dot(s, title, fname, minn=200, h=None):
    s = s[s.set_quit_date >= minn]
    h = h or max(3, .38 * len(s) + 1.2)
    fig, ax = plt.subplots(figsize=(8.5, h))
    y = np.arange(len(s))
    ax.hlines(y, s.ci_lo, s.ci_hi, color=GREY, lw=2)
    ax.scatter(s.quit_rate, y, s=np.clip(s.set_quit_date / s.set_quit_date.max() * 260, 25, 260),
               color=np.where(s.quit_rate >= p0 * 100, TEAL, AMBER), zorder=3)
    ax.axvline(p0 * 100, color=DARK, ls="--", lw=1.2); ax.text(p0 * 100, len(s) - .3, f" England {p0*100:.1f}%", color=DARK, fontsize=8, va="bottom")
    ax.set_yticks(y, [t[:46] for t in s.category]); ax.set_xlabel("Quit rate % (95% Wilson CI); bubble = volume")
    ax.set_title(title, loc="left"); fig.tight_layout(); fig.savefig(FIG / fname); plt.close(fig)

age = slice_("Age band", ("All ages",)); eth = slice_("Ethnicity grouped"); ses = slice_("Socio-economic classification")
pharm = slice_("Pharmacotherapy received"); itype = slice_("Intervention type"); sett = slice_("Intervention setting")
orient = slice_("Sexual orientation")
for s_, nm in [(age, "age"), (eth, "ethnicity"), (ses, "socioeconomic"), (pharm, "pharmacotherapy"),
               (itype, "intervention_type"), (sett, "setting"), (orient, "sexual_orientation")]:
    pass
allsl = pd.concat([age, eth, ses, pharm, itype, sett, orient])
allsl.to_csv(P / "analysis_segments.csv", index=False)

dot(pharm, "Quit rate by medication used", "03_pharmacotherapy.png")
dot(itype, "Quit rate by type of support", "04_intervention_type.png")
dot(ses[~ses.category.isin(["Prisoners"])], "Quit rate by socio-economic group (excl. prisoners)", "05_socioeconomic.png")
dot(sett[~sett.category.isin(["Prison", "Psychiatric hospital"])], "Quit rate by intervention setting", "06_setting.png", minn=500)
dot(age, "Quit rate by age band", "07_age.png", minn=100)

# sex (z-test female vs male)
sx = (d[(d.org_type == "National") & (d.category == "All ages") & (d.sex != "All persons")]
      .groupby("sex")[["set_quit_date", "quit"]].sum().reset_index())
sx = wilson(sx); sx.to_csv(P / "analysis_sex.csv", index=False)
fm = sx.set_index("sex")
z, p_sex = proportions_ztest([fm.loc["Male", "quit"], fm.loc["Female", "quit"]],
                             [fm.loc["Male", "set_quit_date"], fm.loc["Female", "set_quit_date"]])

findings["segments"] = {
    "male_vs_female": {"male": round(fm.loc["Male", "quit_rate"], 1), "female": round(fm.loc["Female", "quit_rate"], 1), "p": float(p_sex)},
    "age_gap_60plus_vs_18_34_pp": round(age.set_index("category").loc["60 and over", "quit_rate"] - age.set_index("category").loc["18-34", "quit_rate"], 1),
    "best_medication": pharm[pharm.set_quit_date >= 1000].iloc[-1][["category", "quit_rate"]].tolist(),
    "worst_medication_recorded": pharm[pharm.set_quit_date >= 1000].iloc[0][["category", "quit_rate"]].tolist(),
    "no_medication_rate": round(pharm.set_index("category").loc["Did not use any licensed medication or unlicensed NRT", "quit_rate"], 1),
    "unemployed_rate": round(ses.set_index("category").loc["Never worked or unemployed for over 1 year", "quit_rate"], 1),
    "managerial_rate": round(ses.set_index("category").loc["Managerial and professional occupations", "quit_rate"], 1),
    "national_rate": round(p0 * 100, 1),
}
# chi-square across medication categories (homogeneity)
pc = pharm[pharm.set_quit_date >= 500]
chi, p_ph, dof, _ = stats.chi2_contingency(np.c_[pc.quit, pc.set_quit_date - pc.quit])
findings["segments"]["pharmacotherapy_homogeneity_p"] = float(p_ph)

# ---------------------------------------------------------------- 3. regional
reg_la = la[la.spend_total > 0]  # LAs with no reported spend cannot be used for cost metrics
reg = (la.groupby("region_name")[["set_quit_date", "quit"]].sum()
         .join(reg_la.groupby("region_name")[["quit", "spend_total", "allocation"]].sum().add_prefix("fin_"))).reset_index()
reg["quit_rate"] = reg.quit / reg.set_quit_date * 100
reg["cost_per_quitter"] = reg.fin_spend_total / reg.fin_quit
reg["spend_vs_allocation_pct"] = reg.fin_spend_total / reg.fin_allocation * 100
reg = reg.sort_values("quit_rate"); reg.to_csv(P / "analysis_regions.csv", index=False)
fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
ax[0].barh(reg.region_name, reg.quit_rate, color=np.where(reg.quit_rate >= p0 * 100, TEAL, AMBER))
ax[0].axvline(p0 * 100, color=DARK, ls="--"); ax[0].set_xlabel("Quit rate %"); ax[0].set_title("Quit rate by region", loc="left")
for i, v in enumerate(reg.quit_rate): ax[0].text(v + .4, i, f"{v:.1f}", va="center", fontsize=8)
rc = reg.sort_values("cost_per_quitter")
ax[1].barh(rc.region_name, rc.cost_per_quitter, color=BLUE)
for i, v in enumerate(rc.cost_per_quitter): ax[1].text(v + 8, i, f"£{v:,.0f}", va="center", fontsize=8)
ax[1].set_xlabel("Spend per 4-week quitter (£)"); ax[1].set_title("Cost per quitter by region", loc="left")
fig.tight_layout(); fig.savefig(FIG / "02_regions.png"); plt.close(fig)
findings["regions"] = {"highest_quit_rate": reg.iloc[-1][["region_name", "quit_rate"]].tolist(),
                       "lowest_quit_rate": reg.iloc[0][["region_name", "quit_rate"]].tolist(),
                       "cheapest_cpq": rc.iloc[0][["region_name", "cost_per_quitter"]].tolist(),
                       "dearest_cpq": rc.iloc[-1][["region_name", "cost_per_quitter"]].tolist()}

# ---------------------------------------------------------------- 4. LA funnel plot
# Binomial limits are far too tight here (areas differ in case-mix and recording practice), so
# apply Spiegelhalter's (2005) random-effects style overdispersion adjustment: winsorise z at the
# 10th/90th percentiles, estimate phi = mean(z_w^2), and inflate the standard error by sqrt(phi).
fl = la[la.set_quit_date >= 20].copy()
se = np.sqrt(p0 * (1 - p0) / fl.set_quit_date)
fl["z_raw"] = (fl.quit / fl.set_quit_date - p0) / se
lo_, hi_ = fl.z_raw.quantile([.1, .9])
phi = float((fl.z_raw.clip(lo_, hi_) ** 2).mean())
fl["z"] = fl.z_raw / np.sqrt(phi)
fl["flag"] = np.select([fl.z > 3.09, fl.z < -3.09, fl.z > 1.96, fl.z < -1.96],
                       ["Above 99.8% limit", "Below 99.8% limit", "Above 95% limit", "Below 95% limit"], "Within limits")
fl.to_csv(P / "analysis_funnel.csv", index=False)
n_ = np.geomspace(fl.set_quit_date.min() * 0.9, fl.set_quit_date.max() * 1.05, 300)
fig, ax = plt.subplots(figsize=(8.5, 5.2))
for zz, ls_ in [(1.96, ":"), (3.09, "--")]:
    ax.plot(n_, (p0 + zz * np.sqrt(phi * p0 * (1 - p0) / n_)) * 100, color=GREY, ls=ls_)
    ax.plot(n_, (p0 - zz * np.sqrt(phi * p0 * (1 - p0) / n_)) * 100, color=GREY, ls=ls_)
cm = {"Within limits": BLUE, "Above 95% limit": TEAL, "Above 99.8% limit": TEAL, "Below 95% limit": AMBER, "Below 99.8% limit": RED}
ax.scatter(fl.set_quit_date, fl.quit / fl.set_quit_date * 100, c=fl.flag.map(cm), s=28, alpha=.85, edgecolor="white", lw=.4)
ax.axhline(p0 * 100, color=DARK, lw=1.2)
ax.set_xscale("log"); ax.set_ylim(5, 100); ax.set_xlabel("People who set a quit date (log scale)"); ax.set_ylabel("Quit rate %")
ax.set_title("Funnel plot: local authority quit rates vs England\n(overdispersion-adjusted 95% dotted / 99.8% dashed limits)", loc="left")
fig.tight_layout(); fig.savefig(FIG / "08_funnel.png"); plt.close(fig)
findings["funnel"] = fl.flag.value_counts().to_dict() | {"n_las": int(len(fl)), "overdispersion_phi": round(phi, 2)}
findings["funnel"]["top3_above"] = fl.sort_values("z").tail(3)[["org_name", "quit_rate_pct"]].values.tolist()
findings["funnel"]["bottom3_below"] = fl.sort_values("z").head(3)[["org_name", "quit_rate_pct"]].values.tolist()

# ---------------------------------------------------------------- 5. finance
fin = la[(la.spend_total > 0) & (la.quit > 0)].copy()
fin["log_spend"], fin["log_quit"] = np.log(fin.spend_total), np.log(fin.quit)
m = sm.OLS(fin.log_quit, sm.add_constant(fin.log_spend)).fit(cov_type="HC3")
fin["resid"] = m.resid
findings["finance"] = {
    "n_las_with_spend": int(len(fin)), "n_las_zero_spend": int((la.spend_total == 0).sum()),
    "national_spend": float(pd.read_csv(P / "fact_finance.csv").merge(g, on="geo_key").query("org_type=='National'").iloc[0]["spend_total"]),
    "median_cpq": round(float(fin.cost_per_quitter.median()), 0),
    "p10_p90_cpq": [round(float(fin.cost_per_quitter.quantile(.1)), 0), round(float(fin.cost_per_quitter.quantile(.9)), 0)],
    "elasticity": round(float(m.params["log_spend"]), 3), "elasticity_ci": [round(float(x), 3) for x in m.conf_int().loc["log_spend"]],
    "r2": round(float(m.rsquared), 3),
    "corr_cpq_quit_rate": round(float(fin[["cost_per_quitter", "quit_rate_pct"]].corr().iloc[0, 1]), 2),
    "pct_la_overspent": round(float((la.spend_vs_allocation_pct > 100).mean() * 100), 1),
}
fin.to_csv(P / "analysis_finance_la.csv", index=False)
fig, ax = plt.subplots(1, 2, figsize=(11, 4.4))
ax[0].scatter(fin.spend_total / 1e6, fin.quit, c=BLUE, s=22, alpha=.75, edgecolor="white", lw=.4)
xs = np.linspace(fin.spend_total.min(), fin.spend_total.max(), 100)
ax[0].plot(xs / 1e6, np.exp(m.params["const"]) * xs ** m.params["log_spend"], color=RED, lw=2)
ax[0].set_xscale("log"); ax[0].set_yscale("log"); ax[0].set_xlabel("Total spend, £m (log)"); ax[0].set_ylabel("4-week quitters (log)")
ax[0].set_title(f"Spend vs quitters (elasticity {m.params['log_spend']:.2f})", loc="left")
ax[1].hist(fin.cost_per_quitter, bins=24, color=TEAL, edgecolor="white")
ax[1].axvline(fin.cost_per_quitter.median(), color=DARK, ls="--"); ax[1].set_xlabel("Spend per quitter (£)"); ax[1].set_title("Cost per quitter across local authorities", loc="left")
fig.tight_layout(); fig.savefig(FIG / "09_finance.png"); plt.close(fig)

# spend mix
mix = la[la.spend_total > 0][["spend_delivery", "spend_aids", "spend_other"]].sum()
findings["finance"]["mix_pct"] = (mix / mix.sum() * 100).round(1).to_dict()

# efficiency quadrant list for the report / Excel
quad = fin[["org_name", "region_name", "set_quit_date", "quit", "quit_rate_pct", "spend_total", "cost_per_quitter"]].copy()
mq, mc = quad.quit_rate_pct.median(), quad.cost_per_quitter.median()
quad["quadrant"] = np.select([(quad.quit_rate_pct >= mq) & (quad.cost_per_quitter <= mc), (quad.quit_rate_pct >= mq),
                              (quad.cost_per_quitter <= mc)],
                             ["High quit rate / low cost", "High quit rate / high cost", "Low quit rate / low cost"],
                             "Low quit rate / high cost")
quad.to_csv(P / "analysis_quadrants.csv", index=False)
findings["finance"]["quadrants"] = quad.quadrant.value_counts().to_dict()

# ---------------------------------------------------------------- 6. quality indicator
findings["quality"] = {"co_validation_england": round(float(q.quit_co.sum() / q.quit.sum() * 100), 1),
                       "co_validation_la_range": [round(float(la.co_validation_pct.min()), 1), round(float(la.co_validation_pct.max()), 1)]}

(ROOT / "reports/key_findings.json").write_text(json.dumps(findings, indent=2, default=lambda o: o.item() if hasattr(o, "item") else str(o)))
print(json.dumps(findings, indent=2, default=lambda o: o.item() if hasattr(o, "item") else str(o)))
