import os; os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))  # run from anywhere; paths are relative to analysis/
import pandas as pd, numpy as np, itertools, json
from scipy.stats import spearmanr, kendalltau, mannwhitneyu
CODES={}
for f in ["raw_data/codes.json","raw_data/codes2.json","raw_data/codes3.json"]: CODES.update(json.load(open(f)))
ann=pd.read_csv("partner_level_2023_2026.csv",dtype={"hs":str,"year":str})
res=pd.read_csv("category_hypothesis_table.csv",dtype={"hs":str}).set_index("hs")
rows=[]
for hs,g in ann.groupby("hs"):
    top=g[(g.year=="2024")&(g.share>=0.03)].sort_values("share",ascending=False).head(6).iso.tolist()
    if len(top)<3: continue
    yrs=[y for y in ["2023","2024","2025","2026"] if (g.year==y).sum()>0]
    # rank vectors by unit CIF (no tariff) for the top origins
    rk={}
    for y in yrs:
        s=g[(g.year==y)&(g.iso.isin(top))].set_index("iso").u_cif
        if s.index.isin(top).sum()==len(top): rk[y]=s[top].rank().values
    # structural closeness in 2024: smallest adjacent gap among the sorted top origins, and gap between the two cheapest
    s24=g[(g.year=="2024")&(g.iso.isin(top))].sort_values("u_cif").u_cif.values
    adj=np.diff(s24)/s24[:-1]*100
    min_adj_gap=adj.min(); top2_gap=adj[0]
    # observed instability: 1 - Kendall tau between consecutive years, and whether the cheapest origin changed
    taus=[]; cheapest=[]
    for y in yrs:
        c=g[(g.year==y)&(g.iso.isin(top))].sort_values("u_cif")
        cheapest.append(c.iso.iloc[0] if len(c) else None)
    pairs=[(a,b) for a,b in zip(yrs[:-1],yrs[1:]) if a in rk and b in rk]
    for a,b in pairs: taus.append(kendalltau(rk[a],rk[b]).statistic)
    n_cheapest_changes=sum(1 for a,b in zip(cheapest[:-1],cheapest[1:]) if a and b and a!=b)
    # shock simulations on 2024 data: does the cheapest origin change?
    # Baseline = landed cost under the 2024 tariffs actually in force (R0), with the duty charged on the
    # customs value (FOB, as U.S. customs does) and freight + insurance added after: the same formula as the prototype.
    # Every shock is compared against this baseline, so a "flip" is caused by the shock alone.
    b24=g[(g.year=="2024")&(g.iso.isin(top))].copy()
    b24["frt"]=b24.u_cif-b24.u_fob
    def landed(fob,frt,tar): return fob*(1+tar/100)+frt
    b24["landed"]=landed(b24.u_fob,b24.frt,b24.tar_R0)
    s_l=b24.sort_values("landed"); base=s_l.iso.iloc[0]; base_partner=s_l.partner.iloc[0]
    is_base=(b24.iso==base).values
    top2_landed_gap=(s_l.landed.iloc[1]-s_l.landed.iloc[0])/s_l.landed.iloc[0]*100
    # headroom: extra tariff (pp) on the cheapest origin at which the runner-up ties it
    headroom_pp=(s_l.landed.iloc[1]-s_l.landed.iloc[0])/s_l.u_fob.iloc[0]*100
    def cheapest_after(cost): return b24.assign(c=cost).sort_values("c").iso.iloc[0]
    tar10=cheapest_after(landed(b24.u_fob,b24.frt,b24.tar_R0+np.where(is_base,10,0)))   # +10 pp tariff on the cheapest origin
    fx10=cheapest_after(landed(b24.u_fob*np.where(is_base,1.10,1.0),b24.frt,b24.tar_R0))  # cheapest origin's currency +10% (FOB +10%)
    frt=cheapest_after(landed(b24.u_fob,b24.frt*1.86,b24.tar_R0))                          # ocean freight +86% on every origin (FBX $1,850 -> $3,440 in 2026)
    rows.append(dict(hs=hs,category=CODES.get(hs,hs),n_top=len(top),min_adjacent_gap_pct=min_adj_gap,top2_gap_pct=top2_gap,
        cn_nearest_gap_pct=res.abs_gap_nearest_pct.get(hs,np.nan),years=len(yrs),
        cheapest_landed_2024=base_partner,top2_landed_gap_pct=top2_landed_gap,headroom_pp=headroom_pp,
        mean_rank_instability=np.mean([1-t for t in taus]) if taus else np.nan,cheapest_changes=n_cheapest_changes,cheapest_by_year=" → ".join(c for c in cheapest if c),
        flip_freight86=frt!=base,flip_fx10=fx10!=base,flip_tariff10=tar10!=base))
d=pd.DataFrame(rows); d["flips_sim"]=d[["flip_freight86","flip_fx10","flip_tariff10"]].sum(axis=1)
d=d.sort_values("top2_gap_pct"); d.to_csv("sensitivity_table.csv",index=False)
pd.set_option("display.width",250)
print(d[["hs","category","top2_gap_pct","top2_landed_gap_pct","headroom_pp","min_adjacent_gap_pct","mean_rank_instability","cheapest_changes","cheapest_by_year","flip_freight86","flip_fx10","flip_tariff10"]].round(2).to_string(index=False))
m=d.dropna(subset=["mean_rank_instability"])
print("\nn=",len(m))
print("Spearman(top-2 gap, rank instability)   rho=%.2f p=%.3f"%spearmanr(m.top2_gap_pct,m.mean_rank_instability))
print("Spearman(min adjacent gap, instability) rho=%.2f p=%.3f"%spearmanr(m.min_adjacent_gap_pct,m.mean_rank_instability))
print("Spearman(top-2 gap, #cheapest changes)  rho=%.2f p=%.3f"%spearmanr(m.top2_gap_pct,m.cheapest_changes))
print("Spearman(headroom pp, rank instability) rho=%.2f p=%.3f"%spearmanr(m.headroom_pp,m.mean_rank_instability))
small=m[m.top2_gap_pct<=10]; big=m[m.top2_gap_pct>10]
print(f"top-2 gap <=10%: n={len(small)}, cheapest origin changed in {small.cheapest_changes.gt(0).mean()*100:.0f}% of categories, mean instability {small.mean_rank_instability.mean():.2f}, sim flips {small.flips_sim.mean():.1f}/3")
print(f"top-2 gap  >10%: n={len(big)}, cheapest origin changed in {big.cheapest_changes.gt(0).mean()*100:.0f}% of categories, mean instability {big.mean_rank_instability.mean():.2f}, sim flips {big.flips_sim.mean():.1f}/3")
print("Mann-Whitney instability small<big p=%.3f"%mannwhitneyu(small.mean_rank_instability,big.mean_rank_instability,alternative="greater").pvalue)

# ---------- closeness ranking (the screening the product targets) + chart 4 ----------
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
d["china_in_top2"]=d.cheapest_by_year.str.split(" → ").str[1].eq("CHN") | d.hs.map(lambda h: res.cn_landed_rank_2024.get(h,9)<=2)
d["closeness_rank"]=d.top2_gap_pct.rank().astype(int)
d.sort_values("top2_gap_pct").to_csv("closeness_ranking.csv",index=False)
C1,C2,GRAY,INK,MUTED="#2a78d6","#eb6834","#b8b7b2","#0b0b0b","#52514e"
plt.rcParams.update({"font.size":10,"axes.spines.top":False,"axes.spines.right":False,"axes.edgecolor":GRAY,"axes.labelcolor":MUTED,"xtick.color":MUTED,"ytick.color":MUTED,"figure.facecolor":"white"})
p=d.sort_values("top2_gap_pct",ascending=False)
fig,ax=plt.subplots(figsize=(8.5,0.38*len(p)+1.6)); y=np.arange(len(p))
cols=[C1 if g<=10 else GRAY for g in p.top2_gap_pct]
ax.barh(y,p.top2_gap_pct.clip(upper=120),color=cols,height=0.62)
for i,(g,h) in enumerate(zip(p.top2_gap_pct,p.headroom_pp)):
    ax.text(min(g,120)+1.5,i,f"{g:.0f}%  ·  landed leader holds until +{h:.0f} pp tariff",va="center",fontsize=8,color=INK)
ax.axvline(10,color=C2,lw=1,ls="--"); ax.text(10.5,len(p)-0.4,"≤10% = target zone",color=C2,fontsize=8.5,va="top")
ax.set_yticks(y); ax.set_yticklabels(p.category); ax.set_xlim(0,175); ax.set_xlabel("2024 unit-CIF gap between the two cheapest major origins (%, capped at 120)")
ax.set_title("Near-tied origin costs: the margin a tariff change has to beat",loc="left",fontsize=12,color=INK,fontweight="bold"); ax.grid(axis="x",color="#ececea",lw=0.6)
fig.tight_layout(); fig.savefig("charts/4_closeness_targets.png",dpi=180); plt.close(); print("chart 4 done")
