"""Check the Sarvam key works for every product this project uses.

usage: SARVAM_API_KEY=... python scripts/smoke.py
Calls Sarvam 105B (chat), Mayura (translate), Bulbul (text-to-speech) and Document AI (extract).
"""
import base64, json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vaani.sarvam import api_key, client
from vaani.doc_reader import read_extract

key = api_key()
print(f"key check: set={bool(key)} length={len(key)}")
c = client()
out = Path("out/smoke"); out.mkdir(parents=True, exist_ok=True)
report = {}

def step(name, fn):
    t = time.time()
    try:
        report[name] = {"ok": True, "result": fn()}
    except Exception as e:
        report[name] = {"ok": False, "error": f"{type(e).__name__} {getattr(e, 'status_code', '')}: {getattr(e, 'body', e)}"[:600]}
    print(name, "ok" if report[name]["ok"] else "FAILED: " + report[name]["error"], f"({time.time() - t:.1f}s)")

step("sarvam_105b", lambda: c.chat.completions(model="sarvam-105b", reasoning_effort="none", max_tokens=60,
     messages=[{"role": "user", "content": "In one short sentence: what is Form 16 in India?"}]).choices[0].message.content)
step("mayura", lambda: c.text.translate(input="Your employer filed less TDS than your Form 16 shows.",
     source_language_code="en-IN", target_language_code="kn-IN", model="mayura:v1").translated_text)

def tts():
    r = c.text_to_speech.convert(text="Your Form 16 and AIS match.", language_code="en-IN", model="bulbul:v3", speaker="priya")
    (out / "tts.wav").write_bytes(base64.b64decode(r.audios[0]))
    return "audio ok"
step("bulbul", tts)

def doc():
    r = read_extract(c, Path("data/samples/pack_000/form16_part_a.png"), "form16_part_a")
    return {k: v["value"] for k, v in list(r["fields"].items())[:4]} | {"state": r["state"]}
step("document_ai", doc)
print(json.dumps({k: v["ok"] for k, v in report.items()}))
