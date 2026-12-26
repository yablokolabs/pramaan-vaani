"""End-to-end test of the live check: send one sample pack through the deployed server exactly as
the demo page does, then run the same browser-side code (vaani.web) on the results."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vaani.web import PAGE_NAMES, build_reading, finish, prism_questions, schema_json  # noqa: E402

H = {"Origin": "https://yablokolabs.github.io"}


def start(api, kind, path, page):
    data = {"schema": schema_json(page)} if kind == "extract" else {}
    with open(path, "rb") as f:
        r = requests.post(f"{api}/job/{kind}", files={"file": (path.name, f, "image/png")}, data=data, headers=H, timeout=120)
    print(kind, page, r.status_code, r.text[:200])
    r.raise_for_status()
    return r.json()["job_id"]


def wait(api, job):
    for _ in range(200):
        st = requests.get(f"{api}/job/{job}/status", headers=H, timeout=60).json()
        s = str(st.get("status", "")).lower()
        if s in ("completed", "partially_completed", "failed", "rejected", "error", "cancelled"):
            res = requests.get(f"{api}/job/{job}/results", headers=H, timeout=120).text if s.startswith(("completed", "partially")) else "{}"
            return s, res
        time.sleep(3)
    return "timeout", "{}"


def main(api, pack):
    api, pack = api.rstrip("/"), Path(pack)
    jobs = {p: {k: start(api, k, pack / f"{p}.png", p) for k in ("extract", "parse")} for p in PAGE_NAMES}
    readings = {}
    for p in PAGE_NAMES:
        es, ej = wait(api, jobs[p]["extract"])
        ps, pj = wait(api, jobs[p]["parse"])
        print(p, "extract", es, "parse", ps)
        readings[p] = build_reading(p, es, ej, ps, pj)
    asked = json.loads(prism_questions(json.dumps(readings)))
    answers = {}
    for page, q in asked.items():
        r = requests.post(f"{api}/decide", json={"state": q["state"], "questions": q["questions"]}, headers=H, timeout=120)
        print("prism", page, r.status_code)
        if r.ok:
            answers[page] = r.json()
    out = json.loads(finish(json.dumps(readings), json.dumps(answers)))
    for p, d in out["decided"].items():
        st = [x["status"] for x in d["decisions"].values()]
        print(p, {s: st.count(s) for s in set(st)}, "guard:", d["guard"])
    print("issues:", json.dumps(out["issues"], indent=1))
    truth = json.loads((pack / "truth.json").read_text())
    print("truth keys:", list(truth)[:8])
    assert any(d["decisions"] for d in out["decided"].values())


if __name__ == "__main__":
    main(*sys.argv[1:3])
