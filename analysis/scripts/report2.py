import os; os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))  # run from anywhere; paths are relative to analysis/
# Writes analysis/FINDINGS.md from the outputs of analyze.py, sensitivity.py and screening_step1.py.
import pandas as pd, numpy as np
from scipy.stats import spearmanr, mannwhitneyu
def md(d):
    return '| '+' | '.join(d.columns)+' |\n|'+'---|'*len(d.columns)+'\n'+'\n'.join('| '+' | '.join('' if (isinstance(v,float) and np.isnan(v)) else str(v) for v in r)+' |' for r in d.itertuples(index=False))
s=pd.read_csv("step1_unit_price_screening.csv",dtype={"hs":str}); sens=pd.read_csv("sensitivity_table.csv",dtype={"hs":str}).set_index("hs")
ann=pd.read_csv("partner_level_2023_2026.csv",dtype={"hs":str,"year":str})
keep=s[s.keep]
t1=s[["hs","category","unit","n_major_origins","cheapest","second","top2_gap_pct","china_vs_nearest_gap_pct","china_share_2024_pct","keep"]].round(1)
t1.columns=["HS6","Category","Unit","Major origins","Cheapest origin","2nd cheapest","Top-2 gap %","China vs nearest %","China share %","Keep"]
t2=keep[["hs","category","unit_cif_by_origin_2024"]]; t2.columns=["HS6","Category","2024 unit CIF by origin (share)"]
k=sens.loc[keep.hs].reset_index()
t3=k[["hs","category","top2_gap_pct","cheapest_landed_2024","top2_landed_gap_pct","headroom_pp","flip_tariff10","flip_fx10","flip_freight86"]].round(1)
t3.columns=["HS6","Category","Top-2 unit-cost gap %","Cheapest landed 2024","Top-2 landed gap %","Headroom (pp of tariff)","+10 pp tariff on leader flips?","+10% FX on leader flips?","Freight +86% flips?"]
big=sens[~sens.index.isin(keep.hs)]
tight=k[k.top2_landed_gap_pct<=10]; loose=k[k.top2_landed_gap_pct>10]
# freight + insurance as % of FOB for the kept categories' major origins
fk=ann[(ann.year=="2024")&(ann.hs.isin(keep.hs))&(ann.share>=0.03)]; frt_lo,frt_hi=fk.frt_pct.quantile([0.1,0.9])*100
# historical test: does a small 2024 gap predict that the cheapest origin changes over 2023-2026?
m=sens.dropna(subset=["mean_rank_instability"])
rho_i,p_i=spearmanr(m.top2_gap_pct,m.mean_rank_instability); rho_c,p_c=spearmanr(m.top2_gap_pct,m.cheapest_changes)
mk=m[m.index.isin(keep.hs)]; mb=m[~m.index.isin(keep.hs)]
p_mw=mannwhitneyu(mk.mean_rank_instability,mb.mean_rank_instability,alternative="greater").pvalue
t4=sens.loc[keep.hs].reset_index()[["hs","category","cheapest_by_year","cheapest_changes"]]
t4.columns=["HS6","Category","Cheapest unit-cost origin, 2023→2026","Changes"]

out=f"""# ImportSwitch AI — Analysis storyline (data pulled 2026-11-06; analysis revised {pd.Timestamp.today():%Y-%m-%d})

**Premise.** When the average import cost of a product is nearly the same across source countries, a tariff change, a currency move or a freight swing can change which origin is cheapest. Those are the categories where a Stay / Switch / Renegotiate tool earns its keep. So: **Step 1** screen real U.S. import data for categories whose cross-origin unit costs are close, **Step 2** measure how big a shock it takes to change the cheapest origin and check the premise against history, **Step 3** build the tool for the kept set.

**Data.** UN Comtrade (U.S. reporter; same Census source as USITC DataWeb), HS6 × origin, 2023–2025 annual + Jan–Feb 2026. Unit CIF = CIF value ÷ reported quantity; freight+insurance = CIF − FOB. Only lines where the U.S. reports a physical quantity are usable ({len(s)} of 36 pulled); toys, bags of 4202.92, kitchenware, games, lamps, bedding, porcelain and glassware report weight only and were dropped (Comtrade back-fills their quantity with one uniform unit value, so every origin looks identical). Tariffs: MFN from the USITC HTS API; Section 301 lists; 2025 time-weighted IEEPA rates; 2026 Section 301 forced-labor rates (see `tariff_assumptions.md`).

## Step 1 — Screen by unit-cost closeness (2024, top-6 origins with ≥3% share)

Metric: gap between the two cheapest major origins, and China vs its nearest competitor, on unit CIF before tariffs. **Keep rule: either gap ≤ 10%.**

{md(t1)}

**Kept ({len(keep)}):** {", ".join(f"{r.category} (HS {r.hs})" for r in keep.itertuples())}.

Unit costs behind the kept categories:

{md(t2)}

## Step 2 — How big a shock does it take? (2024 landed cost)

Step 1 compares costs before tariffs. An importer pays landed cost, so Step 2 starts from the **2024 landed cost** of each major origin: FOB × (1 + 2024 tariff) + freight and insurance, the same formula as the tool. The **headroom** is the extra tariff, in percentage points, that the cheapest landed origin can absorb before the runner-up ties it. Three shocks are then applied one at a time: +10 pp tariff on the leader, +10% currency appreciation for the leader (FOB +10%), and ocean freight +86% for every origin (FBX global index $1,850 → $3,440/FEU between Feb and Nov 2026).

{md(t3)}

What this shows, and what it does not:

- **{len(tight)} of the {len(keep)} kept categories are near-tied after tariffs** ({", ".join(tight.category)}): the landed leader holds only until a further **{tight.headroom_pp.min():.1f}–{tight.headroom_pp.max():.1f} pp** of tariff, well inside the tariff moves of 2025–26. In these the leader changes under both the tariff and the FX shock.
- **{len(loose)} kept categories are not** ({", ".join(loose.category)}): they passed Step 1 because China is close to one competitor, but the landed leader has {loose.headroom_pp.min():.0f}–{loose.headroom_pp.max():.0f} pp of headroom. They matter only for an importer already buying from China and weighing that one competitor, not for "which origin is cheapest".
- **The simulation is an illustration, not a test.** Categories were kept for being within about 10%, so a shock of about 10% changing their leader is expected by construction. What it adds is the size of the margin, which is what the tool reports to the user as the break-even tariff.
- Freight alone never changes a leader: freight and insurance are mostly {frt_lo:.0f}–{frt_hi:.0f}% of FOB (10th–90th percentile) for the kept categories' major origins, so an 86% freight jump moves landed cost by a few percent and moves every origin in the same direction. Tariffs and FX are the levers that matter.

**Historical check (the test that could reject the premise).** If closeness made rankings fragile, categories with small 2024 gaps should have seen their cheapest origin change more often in 2023–2026. They did not, in this sample: across {len(m)} categories the Spearman correlation between the 2024 top-2 gap and year-to-year rank instability is ρ = {rho_i:.2f} (p = {p_i:.2f}), and with the number of cheapest-origin changes ρ = {rho_c:.2f} (p = {p_c:.2f}). The cheapest origin changed at least once in {int(mk.cheapest_changes.gt(0).sum())} of {len(mk)} kept categories vs {int(mb.cheapest_changes.gt(0).sum())} of {len(mb)} others (Mann-Whitney p = {p_mw:.2f}). Unit values are annual market averages that mix product grades, and most categories have only 2–4 years, so the test is weak in both directions; it does not support a claim that near-tied categories flip more often in practice.

{md(t4)}

## Step 3 — What the tool should do for these categories

The market data cannot say which origin a given importer should use: averages mix grades, and history does not show closeness predicting switches. What it does show is that in the near-tied categories the margin between origins is a few tariff points. So the tool's job is to (1) take the importer's own supplier quotes, (2) apply the current tariff stack by origin, (3) report the break-even tariff and a Stay / Switch / Renegotiate flag, and (4) let the user stress-test tariffs. Showcase candidates: **Leather footwear (HS 640399, {sens.loc['640399'].cheapest_landed_2024} leads by {sens.loc['640399'].headroom_pp:.1f} pp)** and **Cotton sweaters (HS 611020, {sens.loc['611020'].cheapest_landed_2024} leads by {sens.loc['611020'].headroom_pp:.1f} pp)**.

## Caveats
- Unit values are HS6 market averages, not supplier quotes; closeness can hide product-mix differences.
- Comtrade's free quota ran out before all 2026 months were fetched; 2026 is Jan–Feb only, and 10 categories have 2023–2024 only.
- Tariff rates are reconstructed from CBP's Jan-2026 overview and broker trackers; spot-check before presenting.
- Antidumping and countervailing duties are not modelled. Wooden bedroom furniture from China (HS 940350) is under an antidumping order, so its China landed cost here is understated.

Files: `step1_unit_price_screening.csv` (Step 1 table), `sensitivity_table.csv` / `closeness_ranking.csv` (Step 2), `charts/4_closeness_targets.png` (Step 1 chart), `charts/3_showcase_landed_cost.png`, `partner_level_2023_2026.csv` (origin-level detail), `appendix_hypothesis_test.md` (earlier test of the tariff-switching version of the hypothesis: not supported — share shifts were broad-based and unrelated to the gap).

## Industrial products (USITC DataWeb, HTS10)

A USITC DataWeb extract (49,913 observations for 13 curated HTS10 products in automotive parts, electronics and household products, with actual duties collected; the raw extract is not included, its per-origin 2025 summary is `hts10_origins_ge3pct_2025.json`) was screened with the same rule (origins with ≥3% share; top-2 gap ≤20%; ≥3 origins within 20% of the cheapest) on all origins, not the pre-curated 3–4. Result: 7 near-tied, 5 multi-country: plastic brake hoses (8708.99.81), CNC controls (8537.10.91), heater parts (8516.90.05), bumper parts (8708.10.60), cast-iron suspension parts (8708.80.60). Aluminum road wheels miss by a hair (Morocco, 5% share, is cheapest; only Mexico within 20%). For HTS10 products the tariff applied in the tool is the 2025 effective duty paid per origin (calculated duties ÷ customs value), not a 2026 statutory rate. Files: `step1_hts10_screening_all_origins_ge3pct.csv`, `hts10_origins_ge3pct_2025.json`.

**Prototype set: {len(keep)+5} categories in 5 industries** — the {len(keep)} kept HS6 categories plus the 5 multi-country HTS10 products. Built by `scripts/build_prototype_data.py` into `prototype_data.json`, which is embedded in `prototype/index.html`.
"""
open("FINDINGS.md","w").write(out); print("report2 ok")
