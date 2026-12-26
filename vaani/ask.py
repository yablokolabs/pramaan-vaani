"""Ask a question out loud about your result.

1. listen()  Saaras turns the spoken question into English text (mode "translate"), whatever language it was asked in
2. answer()  Sarvam 105B answers from the findings only; like the note, it may not add any number
3. the answer is translated back with Mayura and read aloud with Bulbul (explain.translate / explain.speak)
"""
from __future__ import annotations

import re

from .explain import _numbers
from .sarvam import as_dict

ANSWER = ("You answer one question from a salaried person in India about the check of their Form 16 against their AIS. "
          "Use only the findings below. At most 60 words, plain words, no markdown. Keep every amount exactly as written. "
          "Do not add any number, date, section or rule that is not in the findings. If the findings do not answer the "
          "question, say so and suggest asking a tax professional.")


def listen(c, audio: bytes, filename: str = "question.mp3") -> dict:
    r = as_dict(c.speech_to_text.translate(file=(filename, audio), model="saaras:v3"))
    return {"text": (r.get("transcript") or "").strip(), "language": r.get("language_code")}


def answer(c, items: list, question: str) -> dict:
    fixed = " ".join(x["text"] for x in items)
    try:
        r = c.chat.completions(model="sarvam-105b", reasoning_effort="low", max_tokens=8000, temperature=0.2,
                               messages=[{"role": "system", "content": ANSWER},
                                         {"role": "user", "content": "Findings:\n" + "\n".join("- " + x["text"] for x in items)
                                          + "\n\nQuestion: " + question}])
        text = (as_dict(r)["choices"][0]["message"].get("content") or "").strip()
    except Exception as e:
        return {"text": fixed, "source": "fixed", "why": f"105B call failed: {type(e).__name__}"}
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    extra = _numbers(text) - _numbers(fixed) - _numbers(question) - {"16"}
    if not text or extra:
        return {"text": fixed, "source": "fixed", "why": f"105B added numbers: {sorted(extra)}" if extra else "empty answer"}
    return {"text": text, "source": "sarvam-105b"}
