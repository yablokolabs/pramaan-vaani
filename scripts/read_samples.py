"""Read every page of the sample packs with Sarvam Document AI (both reads) and save the readings.

usage: SARVAM_API_KEY=... python scripts/read_samples.py --packs 4 --out out/readings.json
"""
import argparse, json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vaani.sarvam import client
from vaani.doc_reader import read_page

ap = argparse.ArgumentParser()
ap.add_argument("--samples", default="data/samples")
ap.add_argument("--packs", type=int, default=4)
ap.add_argument("--out", default="out/readings.json")
ap.add_argument("--show-raw", action="store_true", help="print the first raw result, to check the response shape")
a = ap.parse_args()
c = client()
index = json.loads(Path(a.samples, "index.json").read_text())[: a.packs]
readings = {}
for n, item in enumerate(index):
    pack = Path(a.samples, item["pack"])
    readings[item["pack"]] = {}
    for page in ("form16_part_a", "form16_part_b", "ais"):
        t = time.time()
        try:
            r = read_page(c, pack / f"{page}.png", page)
        except Exception as e:
            r = {"page": page, "error": f"{type(e).__name__} {getattr(e, 'status_code', '')}: {getattr(e, 'body', e)}"[:800]}
        r["seconds"] = round(time.time() - t, 1)
        readings[item["pack"]][page] = r
        if "error" in r:
            print(item["pack"], page, "ERROR", r["error"])
        else:
            print(item["pack"], page, f"extract={r['extract']['state']} parse={r['parse']['state']}",
                  f"agree={sum(r['agree'].values())}/{len(r['agree'])}", f"{r['seconds']}s")
            if a.show_raw and n == 0 and page == "form16_part_a":
                print("RAW extract fields:", json.dumps(r["extract"]["fields"], default=str)[:1500])
                print("RAW markdown:", r["parse"]["markdown"][:1500])
Path(a.out).parent.mkdir(parents=True, exist_ok=True)
Path(a.out).write_text(json.dumps(readings, indent=1, default=str))
print("saved", a.out)
