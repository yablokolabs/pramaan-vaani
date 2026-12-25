"""Run the whole check on sample packs and score it against ground truth.

usage: SARVAM_API_KEY=... python scripts/check_packs.py --packs 8
What it reports:
  silent errors   accepted values that are wrong (the number that must be zero)
  accepted        share of fields used without a person looking
  issues          planted Form 16 vs AIS problems found, missed, and false alarms
"""
import argparse, json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pramaan_core.schema import PAGES, matches, normalise
from vaani.sarvam import client
from vaani.pipeline import check_pack

ap = argparse.ArgumentParser()
ap.add_argument("--samples", default="data/samples")
ap.add_argument("--packs", type=int, default=8)
ap.add_argument("--no-prism", action="store_true")
ap.add_argument("--out", default="out/checks.json")
ap.add_argument("--only", default="", help="comma-separated pack names")
a = ap.parse_args()
c = client()
index = json.loads(Path(a.samples, "index.json").read_text())[: a.packs]
if a.only:
    index = [i for i in json.loads(Path(a.samples, "index.json").read_text()) if i["pack"] in a.only.split(",")]
tot = acc = acc_wrong = rev = abst = prism_asked = 0
found = missed = false_alarm = flagged_check = 0
results = {}
for item in index:
    pack = Path(a.samples, item["pack"])
    truth = json.loads((pack / "truth.json").read_text())
    t0 = time.time()
    try:
        r = check_pack(c, pack, use_prism=not a.no_prism)
    except Exception as e:
        print(item["pack"], "ERROR", f"{type(e).__name__}: {e}"[:300]); continue
    pw = 0
    for page, d in r["decided"].items():
        prism_asked += d["prism_asked"]
        for f, x in d["decisions"].items():
            gold = normalise(PAGES[page][f][0], truth["fields"][page][f])
            tot += 1
            if x["status"] == "accept":
                acc += 1
                if not matches(PAGES[page][f][0], x["value"], gold):
                    acc_wrong += 1; pw += 1
                    print("  SILENT ERROR", item["pack"], page, f, "got", x["value"], "want", gold, x.get("why"))
            elif x["status"] == "review":
                rev += 1
            else:
                abst += 1
    # the generator can plant a "TDS mismatch" in a quarter where both sides are 0 (income under the
    # rebate, no tax deducted); there is nothing to find there, so it is not counted
    want = {(i["type"], i.get("quarter")) for i in truth["expected"]["issues"]
            if not (i["type"] == "tds_mismatch" and i.get("form16_tds") == i.get("ais_tds"))}
    got = {(i["type"], i.get("quarter")) for i in r["issues"] if i["status"] == "finding"}
    chk = {(i["type"], i.get("quarter")) for i in r["issues"] if i["status"] == "check"}
    found += len(want & got); missed += len(want - got); false_alarm += len(got - want)
    flagged_check += len((want - got) & chk)
    print(item["pack"], item["stress"], f"issues found {sorted(want & got)} missed {sorted(want - got)}",
          f"false {sorted(got - want)} wrong-accepted {pw} {time.time() - t0:.0f}s")
    for page, d in r["decided"].items():
        st = [x["status"] for x in d["decisions"].values()]
        print(f"   {page}: accept {st.count('accept')} review {st.count('review')} abstain {st.count('abstain')}",
              f"guard={d['guard']}" if d["guard"] else "")
        for f, x in d["decisions"].items():
            if x["status"] != "accept":
                rd = r["readings"][page]
                print(f"     {f}: {x['status']} ({x.get('why')}) read1={rd['extract']['fields'][f]['value']}",
                      f"read2={rd['parse']['values'].get(f)} conf={rd['extract']['fields'][f].get('confidence')}")
    results[item["pack"]] = {k: v for k, v in r.items() if k != "readings"}
pct = lambda x, y: f"{100 * x / y:.1f}%" if y else "n/a"
print(f"\nfields {tot}: accepted {acc} ({pct(acc, tot)}), review {rev}, abstain {abst}; Prism asked on {prism_asked}")
print(f"SILENT ERRORS (accepted but wrong): {acc_wrong}")
print(f"planted issues: found {found}, missed {missed} (of which shown as 'check this': {flagged_check}), false alarms {false_alarm}")
Path(a.out).parent.mkdir(parents=True, exist_ok=True)
Path(a.out).write_text(json.dumps(results, indent=1, default=str))
