"""A second opinion on the note, from an open model on Sarvam Token Factory.

Sarvam 105B writes the note and a number check makes sure it adds no amount. The number check cannot see
meaning: a note could keep every amount and still tell the person the wrong thing (for example "you owe
Rs 2,700" when the findings say the employer must fix its return). So a different model, reached through
Token Factory's OpenAI-compatible API, reads the findings and the note and says whether the note tells the
person the same thing. If it does not, the fixed sentences are used instead.
"""
from __future__ import annotations

import json
import re

from openai import OpenAI

from .sarvam import api_key

BASE_URL = "https://api.sarvam.ai/v2"
MODEL = "qwen38-27b"

PROMPT = ("You check a note written for an Indian taxpayer against the findings it was written from.\n"
          "Answer with JSON only: {\"agrees\": true or false, \"problem\": \"one short sentence, empty if none\"}.\n"
          "agrees is false if the note tells the person to do something different, changes who must act, "
          "drops a finding, or adds advice that is not in the findings. Wording and order may differ.")


def client() -> OpenAI:
    key = api_key()
    return OpenAI(base_url=BASE_URL, api_key=key, default_headers={"api-subscription-key": key}, timeout=120)


def _json(text: str) -> dict:
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S)
    m = re.search(r"\{.*\}", text, flags=re.S)
    return json.loads(m.group(0)) if m else {}


def review(items: list, note: str, tf: OpenAI | None = None, model: str = MODEL) -> dict:
    """Returns {"agrees": bool | None, "problem": str, "model": str}. None means the check could not run."""
    findings = "\n".join("- " + x["text"] for x in items)
    try:
        r = (tf or client()).chat.completions.create(
            model=model, temperature=0, max_tokens=2000,
            messages=[{"role": "system", "content": PROMPT},
                      {"role": "user", "content": f"Findings:\n{findings}\n\nNote:\n{note}"}])
        out = _json(r.choices[0].message.content)
        return {"agrees": bool(out.get("agrees")), "problem": str(out.get("problem", ""))[:300], "model": model}
    except Exception as e:
        return {"agrees": None, "problem": f"check did not run: {type(e).__name__}", "model": model}
