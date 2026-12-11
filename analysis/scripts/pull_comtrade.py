import os; os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))  # run from anywhere; paths are relative to analysis/
# Downloads U.S. imports by origin (UN Comtrade public preview API, HS6) for the 36 candidate categories,
# 2023-2025 annual plus 2026 monthly, into raw_data/. The free API is rate-limited: re-run to resume.
# Usage: python pull_comtrade.py [1|2|3]   (default: all three batches)
import json, time, urllib.request, urllib.parse, sys
BASE="https://comtradeapi.un.org/public/v1/preview/C/{freq}/HS"
BATCHES={  # batch -> (suffix of raw_data/codes*.json and comtrade_raw*.json, HS6 -> category)
 "1":("", { "940360":"Wooden furniture (other)","940161":"Upholstered seats, wooden frame","940350":"Wooden bedroom furniture",
 "950300":"Toys","640399":"Leather footwear (other)","420292":"Bags/cases, plastic or textile outer","392410":"Plastic tableware/kitchenware",
 "611020":"Cotton sweaters/pullovers","620342":"Men's cotton trousers","940520":"Electric table/desk/bedside lamps",
 "732393":"Stainless steel kitchenware","851830":"Headphones/earphones"}),
 "2":("2", { "940171":"Upholstered seats, metal frame","940320":"Metal furniture (other)","610910":"Cotton T-shirts","620462":"Women's cotton trousers",
 "640299":"Footwear, rubber/plastic uppers (other)","420222":"Handbags, plastic/textile","691110":"Porcelain tableware","701337":"Glass drinking glasses",
 "950490":"Games (board, etc.)","940540":"Other electric lamps/lighting","940490":"Bedding/quilts/cushions","732399":"Iron/steel kitchenware (other)"}),
 "3":("3", { "640411":"Sports footwear, textile uppers","640419":"Other footwear, textile uppers","640391":"Leather footwear covering ankle","620520":"Men's cotton shirts",
 "620630":"Women's cotton blouses","611030":"Man-made fibre sweaters","610462":"Women's cotton trousers (knit)","420212":"Suitcases/briefcases, plastic/textile",
 "420221":"Handbags, leather","871200":"Bicycles","940429":"Mattresses (other materials)","841451":"Table/floor fans"}),
}
def get(freq, period, cmd):
    q=dict(reporterCode=842, period=period, cmdCode=cmd, flowCode="M", includeDesc="true")
    url=BASE.format(freq=freq)+"?"+urllib.parse.urlencode(q)
    for attempt in range(6):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code==429: time.sleep(3); continue
            print("ERR",cmd,period,e.code,e.read()[:200], file=sys.stderr); return None
        except Exception as e:
            print("retry",cmd,period,e, file=sys.stderr); time.sleep(3)
    return None
def pull(suffix, CODES):
    json.dump(CODES,open(f"raw_data/codes{suffix}.json","w"))
    outfile=f"raw_data/comtrade_raw{suffix}.json"
    out=json.load(open(outfile)) if os.path.exists(outfile) else {}
    periods=[("A","2023"),("A","2024"),("A","2025")]+[("M",f"2026{m:02d}") for m in range(1,10)]
    for freq,period in periods:
        for cmd in CODES:
            key=f"{cmd}_{period}"
            if key in out: continue
            d=get(freq,period,cmd)
            if d is not None:
                out[key]=d.get("data",[]); print(key,"rows",len(out[key]),"count",d.get("count"),flush=True)
                json.dump(out,open(outfile,"w"))
            time.sleep(2.2)
for k in (sys.argv[1:] or BATCHES):
    pull(*BATCHES[k])
print("DONE")
