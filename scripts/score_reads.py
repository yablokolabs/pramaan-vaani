"""Score the two Document AI reads against the packs' ground truth.

usage: python scripts/score_reads.py --readings out/readings.json
Prints, per read: share of fields read right; and for fields where both reads agree, how often
the agreed value is right. Also how well Extract's confidence separates right from wrong.
"""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pramaan_core.schema import PAGES, normalise, matches

ap = argparse.ArgumentParser()
ap.add_argument("--readings", default="out/readings.json")
ap.add_argument("--samples", default="data/samples")
a = ap.parse_args()
readings = json.loads(Path(a.readings).read_text())
tot = ex_ok = pa_ok = agree = agree_ok = 0
conf = {"right": [], "wrong": []}
by_stress = {}
for pack, pages in readings.items():
    truth = json.loads(Path(a.samples, pack, "truth.json").read_text())
    s = by_stress.setdefault(truth["stress"], [0, 0])
    for page, r in pages.items():
        if "error" in r:
            continue
        for f, (ftype, _q, _sec) in PAGES[page].items():
            gold = normalise(ftype, truth["fields"][page][f])
            ev = r["extract"]["fields"][f]["value"]
            pv = r["parse"]["values"].get(f)
            tot += 1
            e_right = matches(ftype, ev, gold)
            ex_ok += e_right; pa_ok += matches(ftype, pv, gold)
            s[0] += 1; s[1] += e_right
            if r["agree"].get(f):
                agree += 1; agree_ok += e_right
            c = r["extract"]["fields"][f].get("confidence")
            if isinstance(c, (int, float)):
                conf["right" if e_right else "wrong"].append(c)
pct = lambda x, y: f"{100 * x / y:.1f}%" if y else "n/a"
print(f"fields scored: {tot}")
print(f"Extract read right: {pct(ex_ok, tot)}   Parse read right: {pct(pa_ok, tot)}")
print(f"both reads agree: {pct(agree, tot)} of fields; agreed value right: {pct(agree_ok, agree)}")
for k, v in conf.items():
    if v:
        print(f"Extract confidence when {k}: mean {sum(v) / len(v):.3f}, n={len(v)}")
for k, (n, ok) in by_stress.items():
    print(f"  {k:16s} Extract right {pct(ok, n)} (n={n})")
