"""Demo of 'write to your employer, by voice': a sample voice note in Hindi (made with a Bulbul voice; in real
use the person records their own) goes through Dictate, then Sarvam 105B drafts the email to HR.

usage: SARVAM_API_KEY=... python scripts/make_letter.py
"""
import base64, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vaani.sarvam import as_dict, client
from vaani.letter import dictate, draft_letter

OUT = Path("docs/demo/letter"); OUT.mkdir(parents=True, exist_ok=True)
SAID = ("मेरे एचआर को एक मेल लिखो कि अप्रैल से जून की तिमाही का टीडीएस रिटर्न में कम दिख रहा है। "
        "कृपया इसे जल्दी ठीक कर दें, क्योंकि मुझे इसी महीने अपना रिटर्न भरना है।")
c = client()
facts = json.loads(Path("docs/demo/results.json").read_text())["pack_000"]["facts"]
audio = None
for spk in ("rahul", "aditya", "amit", "priya"):
    try:
        r = as_dict(c.text_to_speech.convert(text=SAID, language_code="hi-IN", model="bulbul:v3", speaker=spk, output_audio_codec="mp3"))
        audio = base64.b64decode(r["audios"][0]); break
    except Exception as e:
        print(f"speaker {spk} failed: {type(e).__name__}")
(OUT / "voice_note.mp3").write_bytes(audio)
heard = dictate(c, audio, lang="hi-IN")
print("Dictate:", heard)
letter = draft_letter(c, facts, heard["text"])
print("Letter:", letter)
(OUT / "letter.json").write_text(json.dumps({"said": SAID, "sample_voice": spk, "voice_note": "letter/voice_note.mp3",
                                             "dictate": heard, "letter": letter}, indent=1, ensure_ascii=False))
