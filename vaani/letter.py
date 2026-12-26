"""Write to your employer, by voice.

Most fixes this check finds are the employer's to make (a TDS return to correct). So the person can say, in
their own language, what they want to tell HR. Dictate turns that voice note into clean text, and Sarvam 105B
turns it into a short, polite email that carries the exact amounts from the findings and no others.
"""
from __future__ import annotations

import re

from .explain import _numbers
from .sarvam import as_dict

LETTER = ("Write a short, polite email in English from a salaried employee in India to their employer's HR or payroll team. "
          "Use the findings for the facts and the employee's own words (they may be in any Indian language) for the tone and anything they ask for. "
          "At most 120 words, plain text, start with 'Subject:' on the first line, then the body, then 'Thanks,' and leave "
          "the name as [Your name]. Keep every amount exactly as written. Do not add any number, date, section or rule "
          "that is not in the findings or in the employee's words.")


def dictate(c, audio: bytes, filename: str = "voice_note.mp3", lang: str = "auto") -> dict:
    r = as_dict(c.dictate.transcribe(file=(filename, audio), language_code=lang, mode="transcribe",
                                     style={"preset": "clean"}))
    out = (r.get("output") or {}).get("text") or r.get("text") or r.get("transcript") or ""
    return {"text": out.strip(), "raw": (r.get("transcript") or "").strip(), "language": r.get("language_code"),
            "degraded": r.get("degraded")}


def draft_letter(c, items: list, said: str) -> dict:
    findings = "\n".join("- " + x["text"] for x in items if x["kind"] in ("fix", "check"))
    allowed = _numbers(findings) | _numbers(said) | {"16"}
    try:
        r = c.chat.completions(model="sarvam-105b", reasoning_effort="low", max_tokens=8000, temperature=0.2,
                               messages=[{"role": "system", "content": LETTER},
                                         {"role": "user", "content": f"Findings:\n{findings}\n\nWhat the employee said:\n{said}"}])
        text = (as_dict(r)["choices"][0]["message"].get("content") or "").strip()
    except Exception as e:
        return {"text": "", "source": "none", "why": f"105B call failed: {type(e).__name__}"}
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    extra = _numbers(text) - allowed
    if not text or extra:
        return {"text": "", "source": "none", "why": f"105B added numbers: {sorted(extra)}" if extra else "empty answer"}
    return {"text": text, "source": "sarvam-105b"}
