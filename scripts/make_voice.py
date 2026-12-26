"""Run the whole check on sample packs, explain the result with Sarvam 105B, translate it with Mayura into
10 Indian languages and read it aloud with Bulbul. Writes a small static demo into docs/demo/.

usage: SARVAM_API_KEY=... python scripts/make_voice.py --only pack_000,pack_006,pack_007
"""
import argparse, json, shutil, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vaani.sarvam import client
from vaani.pipeline import check_pack
from vaani.explain import LANGS, explain, facts, speak, translate
from vaani.review import review

ap = argparse.ArgumentParser()
ap.add_argument("--samples", default="data/samples")
ap.add_argument("--only", default="pack_000,pack_006,pack_007")
ap.add_argument("--out", default="docs/demo")
a = ap.parse_args()
c = client()
index = {i["pack"]: i for i in json.loads(Path(a.samples, "index.json").read_text())}
summary = {}
for pack in a.only.split(","):
    t0 = time.time()
    res = check_pack(c, Path(a.samples, pack))
    items = facts(res)
    note = explain(c, items)
    if note["source"] == "sarvam-105b":  # second opinion from an open model on Token Factory
        note["review"] = review(items, note["text"])
        if note["review"]["agrees"] is False:
            note = {"text": " ".join(x["text"] for x in items), "source": "fixed",
                    "why": "Token Factory review: " + note["review"]["problem"], "review": note["review"]}
    print(pack, index[pack]["stress"], "explained by", note["source"], note.get("why", ""))
    print("  EN:", note["text"])
    d = Path(a.out, pack)
    shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True, exist_ok=True)
    langs = {}
    for lang in LANGS:
        try:
            tr = translate(c, note["text"], lang)
            (d / f"{lang}.mp3").write_bytes(speak(c, tr["text"], lang))
            langs[lang] = {**tr, "audio": f"{lang}.mp3"}
            print(f"  {lang}: ok model={tr['model']} numbers_kept={tr['numbers_kept']} missing={tr.get('missing')}")
        except Exception as e:
            langs[lang] = {"error": f"{type(e).__name__}: {e}"[:200]}
            print(f"  {lang}: FAILED {langs[lang]['error']}")
    counts = {}
    for p, dd in res["decided"].items():
        for x in dd["decisions"].values():
            counts[x["status"]] = counts.get(x["status"], 0) + 1
    summary[pack] = {"stress": index[pack]["stress"], "facts": items, "note": note, "langs": langs,
                     "issues": res["issues"], "counts": counts,
                     "guard": {p: dd["guard"] for p, dd in res["decided"].items()},
                     "pages": {p: f"demo/{pack}/{p}.png" for p in res["decided"]}}
    for p in res["decided"]:
        shutil.copy(Path(a.samples, pack, f"{p}.png"), d / f"{p}.png")
    print(f"  {time.time() - t0:.0f}s")
Path(a.out).mkdir(parents=True, exist_ok=True)
Path(a.out, "results.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False, default=str))
print("wrote", a.out)
