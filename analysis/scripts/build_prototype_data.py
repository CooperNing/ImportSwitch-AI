import os; os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))  # run from anywhere; paths are relative to analysis/
# Builds analysis/prototype_data.json (the DATA object in prototype/index.html) and writes it into the page.
#  - HS6 consumer categories: every category kept in Step 1 (step1_unit_price_screening.csv, keep == True),
#    2024 UN Comtrade unit values for every origin with >=3% share, tariffs from analyze.py
#    (tariff2024 = MFN + regime R0, tariff2026 = MFN + regime R2).
#  - HTS10 industrial products: the 5 multi-country near-tied products from the USITC DataWeb screen
#    (hts10_origins_ge3pct_2025.json), with the 2025 effective duty paid per origin.
import json, re, pandas as pd

ann=pd.read_csv("partner_level_2023_2026.csv",dtype={"hs":str,"year":str})
step1=pd.read_csv("step1_unit_price_screening.csv",dtype={"hs":str})
kept=step1[step1.keep].hs.tolist()

HS6_META={  # display name, industry, note shown in the tool
 "610910":("Cotton T-shirts","Apparel",None),
 "611020":("Cotton sweaters & pullovers","Apparel",None),
 "610462":("Women's knit cotton trousers","Apparel",None),
 "640399":("Leather footwear (other)","Footwear",None),
 "640391":("Leather footwear covering the ankle","Footwear",None),
 "940350":("Wooden bedroom furniture","Furniture","China is under a U.S. antidumping order on wooden bedroom furniture (case A-570-890). Antidumping duties are not included here, so China's landed cost is understated."),
}
HTS10_META={  # HTS10 id -> (key shown in the tool, display name, industry, unit)
 "HTS10-8708998105":("8708.99.81","Plastic brake hoses","Automotive parts","unit"),
 "HTS10-8537109130":("8537.10.91","CNC controls for machine tools","Electronics","unit"),
 "HTS10-8516900500":("8516.90.05","Heater and heating-apparatus parts","Electronics","unit"),
 "HTS10-8708106050":("8708.10.60","Motor-vehicle bumper parts","Automotive parts","unit"),
 "HTS10-8708806000":("8708.80.60","Cast-iron suspension parts","Automotive parts","kg"),
}
UNIT={"u":"unit","2u":"pair"}

data={}
for hs in kept:
    name,industry,note=HS6_META[hs]
    b=ann[(ann.hs==hs)&(ann.year=="2024")&(ann.share>=0.03)].sort_values("u_cif")
    mfn=float(b[b.iso!="CHN"].tar_R0.iloc[0])  # R0 adds nothing outside China, so the non-China R0 rate is MFN
    origins=[dict(country=r.partner,share=round(r.share*100,1),fob=round(r.u_fob,2),freight=round(r.u_cif-r.u_fob,2),
                  mfn=round(mfn,1),extra2026=round(r.tar_R2-mfn,1),tariff2026=round(r.tar_R2,1),tariff2024=round(r.tar_R0,1))
             for r in b.itertuples()]
    data[hs]=dict(name=name,unit=UNIT.get(b.unit.iloc[0],"unit"),origins=origins,industry=industry,tsrc="hs6",**({"note":note} if note else {}))

hts=json.load(open("hts10_origins_ge3pct_2025.json"))
for pid,(key,name,industry,unit) in HTS10_META.items():
    origins=[dict(country=o["country"],share=o["share"],fob=o["customs_per_unit"],freight=o["freight_per_unit"],
                  mfn=None,extra2026=None,tariff2026=o["duty_2025_pct"],tariff2024=None) for o in hts[pid]]
    data[key]=dict(name=name,unit=unit,industry=industry,tsrc="hts10",origins=origins)

js=json.dumps(data,ensure_ascii=False)
json.dump(data,open("prototype_data.json","w"),ensure_ascii=False,indent=1)
page="../prototype/index.html"; html=open(page).read()
html,n=re.subn(r"^const DATA=.*?;$",lambda m:"const DATA="+js+";",html,count=1,flags=re.M)
assert n==1,"DATA line not found in prototype/index.html"
open(page,"w").write(html)
print(f"{len(data)} categories:",", ".join(f"{k} {v['name']}" for k,v in data.items()))
