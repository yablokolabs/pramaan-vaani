"""Print what Document AI's Parse returns for one pack, so label matching can be fitted to it.

usage: SARVAM_API_KEY=... python scripts/dump_parse.py --pack pack_000
"""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vaani.sarvam import client, as_dict
from vaani.doc_reader import _wait, blocks_to_markdown

ap = argparse.ArgumentParser()
ap.add_argument("--samples", default="data/samples")
ap.add_argument("--pack", default="pack_000")
a = ap.parse_args()
c = client()
out = {}
for page in ("form16_part_a", "form16_part_b", "ais"):
    img = Path(a.samples, a.pack, f"{page}.png")
    with open(img, "rb") as f:
        job = c.doc_ai.parse(file=[(img.name, f, "image/png")], language="en-IN", output_format="md")
    jid = as_dict(job).get("job_id")
    state = _wait(c, jid)
    res = as_dict(c.doc_ai.get_results(job_id=jid))
    out[page] = res
    print(f"===== {page} state={state} keys={list(res.keys())}")
    docs = res.get("documents") or []
    if docs:
        pg = (docs[0].get("pages") or [{}])[0]
        print("page keys:", list(pg.keys()))
        for b in (pg.get("blocks") or [])[:3]:
            print("block sample:", json.dumps({k: v for k, v in b.items() if k != "text"}, default=str)[:400])
    print("----- joined text -----")
    print(blocks_to_markdown(res))
Path("out").mkdir(exist_ok=True)
Path("out/parse_dump.json").write_text(json.dumps(out, indent=1, default=str))
