"""Dub the demo video into Hindi with Sarvam's dubbing (Content Studio), so a Hindi speaker can follow the
whole walkthrough. Writes docs/demo/pramaan_vaani_demo_hi.mp4.

usage: SARVAM_API_KEY=... python scripts/make_dub.py [--target hi-IN]
"""
import argparse, sys, time, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vaani.sarvam import as_dict, client

ap = argparse.ArgumentParser()
ap.add_argument("--src", default="docs/demo/pramaan_vaani_demo.mp4")
ap.add_argument("--target", default="hi-IN")
a = ap.parse_args()
c = client()
job = as_dict(c.dubbing.create(source_language_code="en-IN", target_language_codes=[a.target], export_options=["video"],
                               num_speakers=1, job_name="pramaan-vaani-demo-" + a.target))
d = job["data"]; print("job", d["job_id"], "upload", bool(d.get("upload_url")))
if d.get("upload_url"):
    r = c.dubbing.upload(d["upload_url"], a.src, content_type="video/mp4"); print("upload", r.status_code)
if not d.get("processing_started"):
    try:
        print("start", as_dict(c.dubbing.start(d["job_id"]))["status"])
    except Exception as e:  # the SDK can fail to parse a successful start reply; the status poll below tells us
        print("start reply not parsed:", type(e).__name__)
url = None
for i in range(240):  # up to 2 hours
    s = as_dict(c.dubbing.get_live_status(d["job_id"]))["data"]
    print(f"{i*30:>5}s {s['status']} {s.get('current_step_label') or ''} {s.get('progress')}%", flush=True)
    if s["status"] in ("failed", "deleted"):
        raise SystemExit("dubbing failed: " + str(s.get("error_message")))
    exps = s.get("exports") or ([s["export"]] if s.get("export") else [])
    url = next((e.get("dubbed_video_url") for e in exps if e and e.get("dubbed_video_url")), None)
    if s["status"] in ("completed", "partial_failure") and not url:
        ex = as_dict(c.dubbing.get_export_status(d["job_id"]))["data"]["exports"]
        url = next((e.get("download_url") for e in ex if e.get("download_url") and e.get("export_type") == "video"), None)
    if url:
        break
    time.sleep(30)
if not url:
    raise SystemExit("no dubbed video after waiting")
out = Path(a.src).with_name(Path(a.src).stem + "_" + a.target.split("-")[0] + ".mp4")
urllib.request.urlretrieve(url, out)
print("wrote", out, out.stat().st_size, "bytes")
