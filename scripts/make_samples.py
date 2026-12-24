"""Make synthetic, fictional Form 16 + AIS packs to test on. No real tax documents are used.

usage: python scripts/make_samples.py --n 8 --out data/samples --seed 2512
Each pack gets one kind of damage (clean, blur, phone photo, photocopy...) applied to all three pages.
"""
import argparse, json, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PIL import Image
from pramaan_core.synth import make_case, write_case
from pramaan_core import stress

ap = argparse.ArgumentParser()
ap.add_argument("--n", type=int, default=8)
ap.add_argument("--out", default="data/samples")
ap.add_argument("--seed", type=int, default=2512)
a = ap.parse_args()
rng = random.Random(a.seed)
out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
index = []
for i in range(a.n):
    cid = f"pack_{i:03d}"
    c = make_case(rng, cid)
    kind = stress.KINDS[i % len(stress.KINDS)]
    meta = write_case(c, out / cid)
    for page, info in meta["pages"].items():
        p = out / cid / info["file"]
        img, _note = stress.apply(Image.open(p).convert("RGB"), kind, rng, info["boxes"])
        img.save(p, optimize=True)
    meta["stress"] = kind
    (out / cid / "truth.json").write_text(json.dumps(meta, indent=1))
    index.append({"pack": cid, "stress": kind, "issues": [x["type"] for x in c.expected["issues"]]})
(out / "index.json").write_text(json.dumps(index, indent=1))
print(f"{len(index)} packs in {out}")
