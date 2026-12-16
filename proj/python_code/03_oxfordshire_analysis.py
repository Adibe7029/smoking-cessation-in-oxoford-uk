"""
03_oxfordshire_analysis.py - Smoking cessation in Oxford, UK (Oxfordshire county, the publication's lowest
geography for Oxford). Benchmarks Oxfordshire against bordering authorities, the South East and England.

Reads data/processed/*.csv. Writes:
  reports/oxford/*.png              charts
  reports/oxford_findings.json      every number quoted in the README
  data/processed/oxford_*.csv       tidy extracts (plain CSV) for Excel / Power BI
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats
from statsmodels.stats.proportion import proportion_confint, proportions_ztest

ROOT = Path(__file__).resolve().parents[1]
P, FIG = ROOT / "data/processed", ROOT / "reports/oxford"
FIG.mkdir(parents=True, exist_ok=True)
BLUE, DARK, TEAL, AMBER, RED, GREY, OX = "#005EB8", "#003087", "#00A499", "#ED8B00", "#DA291C", "#AEB7BD", "#7A0019"
plt.rcParams.update({"font.family": "DejaVu Sans", "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titleweight": "bold", "axes.titlesize": 12, "figure.dpi": 130})

f = pd.read_csv(P / "fact_outcomes.csv"); g = pd.read_csv(P / "dim_geography.csv"); c = pd.read_csv(P / "dim_category.csv")
la = pd.read_csv(P / "la_annual.csv").merge(g[["org_code", "peer_group"]], on="org_code")
fun = pd.read_csv(P / "analysis_funnel.csv")
d = f.merge(g, on="geo_key").merge(c, on="category_key")
OXN = "Oxfordshire"
out = {}

def wilson(x, n):
    lo, hi = proportion_confint(x, n, method="wilson"); return lo * 100, hi * 100

# ------------------------------------------------------------ 1. quarterly (as published + sensitivity)
a = d[(d.org_name == OXN) & (d.sex == "All persons") & (d.category_type == "Age band") & (d.category == "All ages")]
q = a[["quarter", "total_referred", "set_quit_date", "quit", "not_quit", "quit_co"]].astype(int).reset_index(drop=True)
q["quit_rate"] = q.quit / q.set_quit_date * 100
q["conversion"] = q.set_quit_date / q.total_referred * 100
q["suspect_duplicate_of_q1"] = q.quarter == 2
q.to_csv(P / "oxford_quarterly.csv", index=False)
ex = q[q.quarter != 2]
eng_q = d[(d.org_type == "National") & (d.sex == "All persons") & (d.category == "All ages") & (d.category_type == "Age band")]
eng_q = eng_q.groupby("quarter")[["total_referred", "set_quit_date", "quit"]].sum()
eng_q["quit_rate"] = eng_q.quit / eng_q.set_quit_date * 100
q["england_quit_rate"] = q.quarter.map(eng_q.quit_rate)
q.to_csv(P / "oxford_quarterly.csv", index=False)
# Q4 vs Q1+Q3 (Q2 excluded) chi-square
r13 = q[q.quarter.isin([1, 3])][["quit", "set_quit_date"]].sum(); r4 = q[q.quarter == 4].iloc[0]
chi, p_q4, _, _ = stats.chi2_contingency([[r4.quit, r4.set_quit_date - r4.quit], [r13.quit, r13.set_quit_date - r13.quit]])
out["quarterly"] = {
    "as_published": {"referred": int(q.total_referred.sum()), "set_quit_date": int(q.set_quit_date.sum()), "quit": int(q.quit.sum()),
                     "quit_rate": round(q.quit.sum() / q.set_quit_date.sum() * 100, 1)},
    "excluding_q2": {"referred": int(ex.total_referred.sum()), "set_quit_date": int(ex.set_quit_date.sum()), "quit": int(ex.quit.sum()),
                     "quit_rate": round(ex.quit.sum() / ex.set_quit_date.sum() * 100, 1)},
    "q_rates": q.quit_rate.round(1).tolist(), "q4_referral_vs_q3_pct": round((q.total_referred[3] / q.total_referred[2] - 1) * 100, 0),
    "q4_vs_q1q3_p": float(p_q4)}

fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
x = np.arange(4); w = .27; lbl = ["Q1\nApr-Jun", "Q2*\nJul-Sep", "Q3\nOct-Dec", "Q4\nJan-Mar"]
for off, col, lab, key in [(-w, GREY, "Referred", "total_referred"), (0, BLUE, "Set quit date", "set_quit_date"), (w, TEAL, "4-week quitters", "quit")]:
    bars = ax[0].bar(x + off, q[key], w, color=col, label=lab)
    bars[1].set_hatch("//"); bars[1].set_edgecolor("white")
ax[0].set_xticks(x, lbl); ax[0].legend(frameon=False); ax[0].set_title("Oxfordshire: quarterly funnel")
ax[0].text(0.01, -0.28, "*Q2 is identical to Q1 on every published row - likely a reporting error (hatched).", transform=ax[0].transAxes, fontsize=7.5, color=GREY)
ax[1].plot(x, q.quit_rate, "-o", color=OX, lw=2.5, label="Oxfordshire")
ax[1].plot(x, q.england_quit_rate, "--o", color=BLUE, lw=1.8, label="England")
for i, v in enumerate(q.quit_rate): ax[1].annotate(f"{v:.1f}%", (i, v), textcoords="offset points", xytext=(0, 8), ha="center", color=OX, fontsize=9)
ax[1].set_xticks(x, lbl); ax[1].set_ylim(48, 66); ax[1].set_ylabel("Quit rate %"); ax[1].legend(frameon=False, loc="lower left")
ax[1].set_title("Quit rate: Oxfordshire vs England")
fig.tight_layout(); fig.savefig(FIG / "O1_quarterly.png", bbox_inches="tight"); plt.close(fig)

# ------------------------------------------------------------ 2. benchmark table (pooled)
def pooled(df, name):
    s = df[["total_referred", "set_quit_date", "quit", "quit_co", "allocation", "spend_total"]].sum()
    fin = df[df.spend_total > 0]
    return {"group": name, "n_areas": len(df), "total_referred": s.total_referred, "set_quit_date": s.set_quit_date, "quit": s.quit,
            "quit_rate_pct": s.quit / s.set_quit_date * 100, "conversion_pct": s.set_quit_date / s.total_referred * 100,
            "co_validation_pct": s.quit_co / s.quit * 100, "cost_per_quitter": fin.spend_total.sum() / fin.quit.sum(),
            "spend_vs_allocation_pct": fin.spend_total.sum() / fin.allocation.sum() * 100}
grp = [pooled(la[la.org_name == OXN], "Oxfordshire"), pooled(la[la.peer_group == "Bordering authority"], "Bordering authorities (8)"),
       pooled(la[la.region_name == "South East"], "South East (19)"), pooled(la, "England (153)")]
bm = pd.DataFrame(grp); bm.to_csv(P / "oxford_benchmarks.csv", index=False)
out["benchmarks"] = bm.round(1).set_index("group").to_dict("index")

# ranks
ok = la[la.set_quit_date > 0].copy()
ok["rank_quit_rate"] = ok.quit_rate_pct.rank(ascending=False, method="min")
se = ok[ok.region_name == "South East"].copy(); se["rank_se"] = se.quit_rate_pct.rank(ascending=False, method="min")
bd = ok[ok.peer_group.isin(["Bordering authority", "Oxfordshire"])].copy(); bd["rank_bd"] = bd.quit_rate_pct.rank(ascending=False, method="min")
cp = ok[(ok.spend_total > 0)].copy(); cp["rank_cpq"] = cp.cost_per_quitter.rank(ascending=True, method="min")
o = ok[ok.org_name == OXN].iloc[0]
out["ranks"] = {"quit_rate_england": [int(o.rank_quit_rate), len(ok)], "quit_rate_south_east": [int(se[se.org_name == OXN].rank_se.iloc[0]), len(se)],
                "quit_rate_bordering": [int(bd[bd.org_name == OXN].rank_bd.iloc[0]), len(bd)],
                "cost_per_quitter_cheapest_first_england": [int(cp[cp.org_name == OXN].rank_cpq.iloc[0]), len(cp)],
                "funnel": fun[fun.org_name == OXN][["z", "flag"]].round(2).iloc[0].to_dict()}
peers = ok[ok.peer_group.isin(["Oxfordshire", "Bordering authority"]) | (ok.region_name == "South East")].copy()
peers = peers[["org_name", "peer_group", "region_name", "total_referred", "set_quit_date", "quit", "quit_rate_pct", "co_validation_pct",
               "cost_per_quitter", "spend_vs_allocation_pct"]].sort_values("quit_rate_pct", ascending=False)
peers.to_csv(P / "oxford_peers.csv", index=False)

# chart O2: quit rate bars + CPQ
pp = peers[(peers.peer_group.isin(["Oxfordshire", "Bordering authority"]))].sort_values("quit_rate_pct")
fig, ax = plt.subplots(1, 2, figsize=(11, 4.4))
cols = [OX if n == OXN else BLUE for n in pp.org_name]
ax[0].barh(pp.org_name, pp.quit_rate_pct, color=cols)
ax[0].axvline(bm.quit_rate_pct.iloc[3], color=DARK, ls="--"); ax[0].text(bm.quit_rate_pct.iloc[3] + .4, .1, "England", color=DARK, fontsize=8)
for i, v in enumerate(pp.quit_rate_pct): ax[0].text(v + .5, i, f"{v:.1f}%", va="center", fontsize=8)
ax[0].set_xlabel("Quit rate %"); ax[0].set_title("Oxfordshire and bordering authorities")
pc = pp[pp.cost_per_quitter > 0].sort_values("cost_per_quitter")
ax[1].barh(pc.org_name, pc.cost_per_quitter, color=[OX if n == OXN else TEAL for n in pc.org_name])
ax[1].axvline(bm.cost_per_quitter.iloc[3], color=DARK, ls="--")
for i, v in enumerate(pc.cost_per_quitter): ax[1].text(v + 15, i, f"£{v:,.0f}", va="center", fontsize=8)
ax[1].set_xlabel("Spend per 4-week quitter (£)"); ax[1].set_title("Cost per quitter")
fig.tight_layout(); fig.savefig(FIG / "O2_bordering_authorities.png", bbox_inches="tight"); plt.close(fig)

# chart O3: funnel with Oxfordshire and neighbours highlighted
p0 = bm.quit_rate_pct.iloc[3] / 100
z_raw = (fun.quit / fun.set_quit_date - p0) / np.sqrt(p0 * (1 - p0) / fun.set_quit_date)
lo_, hi_ = z_raw.quantile([.1, .9]); phi = float((z_raw.clip(lo_, hi_) ** 2).mean())
n_ = np.geomspace(fun.set_quit_date.min() * .9, fun.set_quit_date.max() * 1.05, 300)
fig, ax = plt.subplots(figsize=(8.8, 5.4))
for zz, ls_ in [(1.96, ":"), (3.09, "--")]:
    for sgn in (1, -1): ax.plot(n_, (p0 + sgn * zz * np.sqrt(phi * p0 * (1 - p0) / n_)) * 100, color=GREY, ls=ls_)
ax.scatter(fun.set_quit_date, fun.quit / fun.set_quit_date * 100, s=18, color="#C9D1D6", zorder=2)
b_ = fun[fun.org_code.isin(g[g.peer_group == "Bordering authority"].org_code)]
ax.scatter(b_.set_quit_date, b_.quit / b_.set_quit_date * 100, s=40, color=BLUE, zorder=3, label="Bordering authorities")
for _, r in b_.iterrows(): ax.annotate(r.org_name, (r.set_quit_date, r.quit / r.set_quit_date * 100), fontsize=7, xytext=(4, 3), textcoords="offset points", color=BLUE)
oo = fun[fun.org_name == OXN].iloc[0]
ax.scatter(oo.set_quit_date, oo.quit / oo.set_quit_date * 100, s=120, color=OX, zorder=4, edgecolor="white", label="Oxfordshire")
ax.annotate("Oxfordshire", (oo.set_quit_date, oo.quit / oo.set_quit_date * 100), fontsize=9, fontweight="bold", color=OX, xytext=(8, 8), textcoords="offset points")
ax.axhline(p0 * 100, color=DARK, lw=1.2); ax.set_xscale("log"); ax.set_ylim(15, 90)
ax.set_xlabel("People who set a quit date (log scale)"); ax.set_ylabel("Quit rate %"); ax.legend(frameon=False, loc="lower right")
ax.set_title("Oxfordshire is within the expected range for England\n(overdispersion-adjusted 95% dotted / 99.8% dashed limits)", loc="left")
fig.tight_layout(); fig.savefig(FIG / "O3_funnel.png", bbox_inches="tight"); plt.close(fig)

# ------------------------------------------------------------ 3. segments: Oxfordshire vs England
RECORDING = {"Not stated", "Unable to code", "Treatment option not recorded", "Did not use any licensed medication or unlicensed NRT"}
types = ["Age band", "Socio-economic classification", "Pharmacotherapy received", "Intervention type", "Intervention setting", "Ethnicity grouped", "Sexual orientation"]
def seg(df):
    s = df[(df.sex == "All persons") & df.category_type.isin(types) & (df.category != "All ages")]
    return s.groupby(["category_type", "category"], as_index=False)[["set_quit_date", "quit"]].sum()
so = seg(d[d.org_name == OXN]); se_ = seg(d[d.org_type == "National"])
m = so.merge(se_, on=["category_type", "category"], suffixes=("_ox", "_eng"))
m = m[m.set_quit_date_ox > 0].copy()
m["rate_ox"] = m.quit_ox / m.set_quit_date_ox * 100; m["rate_eng"] = m.quit_eng / m.set_quit_date_eng * 100
m["ci_lo"], m["ci_hi"] = wilson(m.quit_ox, m.set_quit_date_ox)
m["gap_pp"] = m.rate_ox - m.rate_eng
res = []
for _, r in m.iterrows():
    if r.set_quit_date_ox >= 20:
        z, p = proportions_ztest([r.quit_ox, r.quit_eng - r.quit_ox], [r.set_quit_date_ox, r.set_quit_date_eng - r.set_quit_date_ox])
    else: z, p = np.nan, np.nan
    res.append((z, p))
m["z"], m["p_value"] = zip(*res)
m["verdict"] = np.select([m.set_quit_date_ox < 50, m.p_value < .05], ["Too few to judge (n<50)", np.where(m.gap_pp > 0, "Significantly higher", "Significantly lower")], "No clear difference")
m["recording_quality_flag"] = m.category.isin(RECORDING)
m = m[m.set_quit_date_ox > 0].sort_values(["category_type", "set_quit_date_ox"], ascending=[True, False])
m.to_csv(P / "oxford_segments.csv", index=False)

mi = m.set_index("category")
def rt(cat): return round(float(mi.loc[cat, "rate_ox"]), 1)
sx = d[(d.org_name == OXN) & (d.category == "All ages") & (d.sex.isin(["Male", "Female"]))].groupby("sex")[["set_quit_date", "quit"]].sum()
sxe = d[(d.org_type == "National") & (d.category == "All ages") & (d.sex.isin(["Male", "Female"]))].groupby("sex")[["set_quit_date", "quit"]].sum()
out["segments"] = {
    "unemployed_vs_managerial_oxon": [rt("Never worked or unemployed for over 1 year"), rt("Managerial and professional occupations")],
    "unemployed_vs_managerial_england": [round(float(mi.loc["Never worked or unemployed for over 1 year", "rate_eng"]), 1), round(float(mi.loc["Managerial and professional occupations", "rate_eng"]), 1)],
    "routine_manual_oxon": rt("Routine and manual occupations"),
    "telephone_vs_one_to_one_oxon": [rt("Telephone support"), rt("One-to-one support in person")],
    "single_nrt_oxon": rt("Single NRT only"), "combo_nrt_oxon": rt("Combination of licensed NRTs concurrently"), "varenicline_oxon": rt("Varenicline only"),
    "no_medication_oxon": [rt("Did not use any licensed medication or unlicensed NRT"), int(mi.loc["Did not use any licensed medication or unlicensed NRT", "set_quit_date_ox"])],
    "not_stated_share_of_quit_dates_pct": {"ethnicity": round(float(mi.loc["Not stated"].set_quit_date_ox if False else m[(m.category_type == "Ethnicity grouped") & (m.category == "Not stated")].set_quit_date_ox.iloc[0] / so[so.category_type == "Ethnicity grouped"].set_quit_date.sum() * 100), 1)},
    "sex": {s: round(sx.loc[s, "quit"] / sx.loc[s, "set_quit_date"] * 100, 1) for s in ["Male", "Female"]},
    "sex_england": {s: round(sxe.loc[s, "quit"] / sxe.loc[s, "set_quit_date"] * 100, 1) for s in ["Male", "Female"]},
    "community_share_of_oxon_quit_dates_pct": round(float(m[(m.category_type == "Intervention setting") & (m.category == "Community")].set_quit_date_ox.iloc[0] / so[so.category_type == "Intervention setting"].set_quit_date.sum() * 100), 1),
    "telephone_share_pct": round(float(m[m.category == "Telephone support"].set_quit_date_ox.iloc[0] / so[so.category_type == "Intervention type"].set_quit_date.sum() * 100), 1),
    "telephone_share_england_pct": round(float(m[m.category == "Telephone support"].set_quit_date_eng.iloc[0] / se_[se_.category_type == "Intervention type"].set_quit_date.sum() * 100), 1),
}

# sensitivity: people with no ethnicity recorded (n=117, 3 quitters) - rate if they are removed
_ne = m[(m.category_type == "Ethnicity grouped") & (m.category == "Not stated")].iloc[0]
tot_n, tot_q = out["quarterly"]["as_published"]["set_quit_date"], out["quarterly"]["as_published"]["quit"]
out["sensitivity"] = {"excl_ethnicity_not_stated_rate": round((tot_q - _ne.quit_ox) / (tot_n - _ne.set_quit_date_ox) * 100, 1),
                      "ethnicity_not_stated_n": int(_ne.set_quit_date_ox), "ethnicity_not_stated_quit": int(_ne.quit_ox),
                      "gap_unemployed_vs_managerial_pp": {"oxfordshire": round(out["segments"]["unemployed_vs_managerial_oxon"][1] - out["segments"]["unemployed_vs_managerial_oxon"][0], 1),
                                                          "england": round(out["segments"]["unemployed_vs_managerial_england"][1] - out["segments"]["unemployed_vs_managerial_england"][0], 1)}}

# chart O4: dumbbell for socio-economic + support + medication
def dumbbell(df, title, fname, minn=50):
    s = df[(df.set_quit_date_ox >= minn)].sort_values("rate_ox")
    h = max(3, .42 * len(s) + 1.3)
    fig, ax = plt.subplots(figsize=(8.8, h)); y = np.arange(len(s))
    ax.hlines(y, s.rate_eng, s.rate_ox, color="#C9D1D6", lw=3, zorder=1)
    ax.hlines(y, s.ci_lo, s.ci_hi, color=OX, lw=1, alpha=.5, zorder=2)
    ax.scatter(s.rate_eng, y, color=BLUE, s=50, zorder=3, label="England")
    ax.scatter(s.rate_ox, y, color=OX, s=70, zorder=4, label="Oxfordshire (95% CI line)")
    ax.set_yticks(y, [f"{t[:44]}  (n={int(n)})" for t, n in zip(s.category, s.set_quit_date_ox)], fontsize=8.5)
    ax.set_xlabel("Quit rate %"); ax.set_title(title, loc="left"); ax.legend(frameon=False, loc="lower right", fontsize=8)
    fig.tight_layout(); fig.savefig(FIG / fname, bbox_inches="tight"); plt.close(fig)
clean = m[~m.recording_quality_flag]
dumbbell(clean[clean.category_type == "Socio-economic classification"], "Oxfordshire vs England: quit rate by employment group", "O4_socioeconomic.png")
dumbbell(clean[clean.category_type == "Pharmacotherapy received"], "Oxfordshire vs England: quit rate by medication", "O5_medication.png")
dumbbell(clean[clean.category_type == "Intervention type"], "Oxfordshire vs England: quit rate by support type", "O6_support_type.png")
dumbbell(clean[clean.category_type == "Age band"], "Oxfordshire vs England: quit rate by age", "O7_age.png", minn=20)

# ------------------------------------------------------------ 4. data-quality block for Oxfordshire
ox_all = d[(d.org_name == OXN) & (d.sex == "All persons") & (d.category_type == "Age band") & (d.category == "All ages")]
fin_ox = pd.read_csv(P / "fact_finance.csv").merge(g, on="geo_key").query("org_name == @OXN").iloc[0]
out["finance"] = {"allocation": float(fin_ox.allocation), "spend_total": float(fin_ox.spend_total), "delivery_pct": round(fin_ox.spend_delivery / fin_ox.spend_total * 100, 1),
                  "aids_pct": round(fin_ox.spend_aids / fin_ox.spend_total * 100, 1), "other_pct": round(fin_ox.spend_other / fin_ox.spend_total * 100, 1),
                  "cost_per_quitter": round(float(o.cost_per_quitter), 0),
                  "co_validation_pct": round(float(o.co_validation_pct), 1)}
(ROOT / "reports/oxford_findings.json").write_text(json.dumps(out, indent=2, default=lambda x: x.item() if hasattr(x, "item") else str(x)))
print(json.dumps(out, indent=2, default=lambda x: x.item() if hasattr(x, "item") else str(x)))
