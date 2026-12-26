"""Adds two things to the static demo in docs/demo, without re-running the whole check:

1. review  a second model on Sarvam Token Factory checks each pack's note against its findings
2. ask     sample spoken questions (Hindi and Telugu) are heard by Saaras, answered by Sarvam 105B from the
           findings only, translated back with Mayura and read aloud by Bulbul

The sample question clips are made with Bulbul so the demo has something to listen to; in real use the
person records their own question.

usage: SARVAM_API_KEY=... python scripts/make_extras.py
"""
import base64, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vaani.sarvam import as_dict, client
from vaani.explain import speak, translate
from vaani.review import review, client as tf_client
from vaani.ask import answer, listen

OUT = Path("docs/demo")
QUESTIONS = [
    {"lang": "hi-IN", "pack": "pack_000", "text": "मेरे फॉर्म 16 और एआईएस में टैक्स अलग क्यों दिख रहा है, और अब मुझे क्या करना चाहिए?"},
    {"lang": "te-IN", "pack": "pack_000", "text": "నా ఫారం 16 లో ఉన్న వడ్డీ గురించి ఏమి చేయాలి? నేను దాన్ని రిటర్న్‌లో చూపించాలా?"},
]

c, tf = client(), tf_client()
results = json.loads((OUT / "results.json").read_text())

print("== review (Token Factory)")
for pack, r in results.items():
    rv = review(r["facts"], r["note"]["text"], tf)
    r["review"] = rv
    print(f"  {pack}: agrees={rv['agrees']} model={rv['model']} {rv['problem']}")
(OUT / "results.json").write_text(json.dumps(results, indent=1, ensure_ascii=False, default=str))


def sample_voice(text, lang):
    for spk in ("rahul", "aditya", "amit", "priya"):
        try:
            r = as_dict(c.text_to_speech.convert(text=text, language_code=lang, model="bulbul:v3", speaker=spk,
                                                 output_audio_codec="mp3"))
            return base64.b64decode(r["audios"][0]), spk
        except Exception as e:
            print(f"    speaker {spk} failed: {type(e).__name__}")
    raise SystemExit("no Bulbul speaker worked for the sample question")


print("== ask (Saaras -> 105B -> Mayura -> Bulbul)")
d = OUT / "ask"; d.mkdir(parents=True, exist_ok=True)
asked = []
for i, q in enumerate(QUESTIONS):
    qa, spk = sample_voice(q["text"], q["lang"])
    (d / f"q{i}.mp3").write_bytes(qa)
    heard = listen(c, qa, f"q{i}.mp3")
    facts = results[q["pack"]]["facts"]
    ans = answer(c, facts, heard["text"])
    back = translate(c, ans["text"], q["lang"])
    (d / f"a{i}.mp3").write_bytes(speak(c, back["text"], q["lang"]))
    asked.append({"lang": q["lang"], "pack": q["pack"], "asked": q["text"], "sample_voice": spk,
                  "heard": heard, "answer_en": ans, "answer": back, "question_audio": f"ask/q{i}.mp3",
                  "answer_audio": f"ask/a{i}.mp3"})
    print(f"  {q['lang']}: heard={heard['text']!r} lang={heard['language']}")
    print(f"     answer ({ans['source']}): {ans['text']}")
(d / "ask.json").write_text(json.dumps(asked, indent=1, ensure_ascii=False))
print("wrote", d)
