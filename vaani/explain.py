"""Turn the check's findings into what the person should do, in their language, read aloud.

1. facts()      plain, fixed sentences built from the findings (no model involved)
2. explain()    Sarvam 105B rewrites them as a short, friendly note. Every number in its answer must
                appear in the facts; if one does not, we use the fixed sentences instead, so the model can
                never invent an amount.
3. translate()  Mayura translates the note into an Indian language, digits kept as digits
4. speak()      Bulbul reads it aloud
"""
from __future__ import annotations

import base64
import re

from .sarvam import as_dict

LANGS = {  # the 10 Indian languages both Mayura and Bulbul cover, plus English
    "en-IN": "English", "hi-IN": "Hindi", "bn-IN": "Bengali", "ta-IN": "Tamil", "te-IN": "Telugu",
    "kn-IN": "Kannada", "ml-IN": "Malayalam", "mr-IN": "Marathi", "gu-IN": "Gujarati",
    "pa-IN": "Punjabi", "od-IN": "Odia",
}


def rupees(n: int) -> str:
    """Indian digit grouping: 112476 -> 1,12,476."""
    s = str(abs(int(n)))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        head = re.sub(r"(\d)(?=(\d\d)+$)", r"\1,", head)
        s = f"{head},{tail}"
    return ("-" if n < 0 else "") + "Rs " + s


QUARTER = {"Q1": "the April to June quarter", "Q2": "the July to September quarter",
           "Q3": "the October to December quarter", "Q4": "the January to March quarter"}


def facts(result: dict) -> list:
    """One plain sentence per finding, plus what is safe and what needs a look."""
    out = []
    for i in result["issues"]:
        sure = i["status"] == "finding"
        if i["type"] == "tds_mismatch":
            gap = abs(i["form16_tds"] - i["ais_tds"])
            s = (f"For {QUARTER.get(i['quarter'], i['quarter'])}, your Form 16 shows tax deducted of {rupees(i['form16_tds'])}, "
                 f"but your AIS shows {rupees(i['ais_tds'])}, a gap of {rupees(gap)}. "
                 "Ask your employer to correct its TDS return so the full credit shows in your AIS before you file.")
            out.append({"kind": "fix" if sure else "check", "text": s if sure else "Please check this: " + s})
        elif i["type"] == "undeclared_income":
            other = (f"other income of {rupees(i['form16_other_income'])}" if i["form16_other_income"]
                     else "no other income")
            s = (f"Your AIS shows savings interest of {rupees(i['ais_amount'])}, but your Form 16 shows {other}. "
                 "Declare this interest under Income from Other Sources in your return.")
            out.append({"kind": "fix" if sure else "check", "text": s if sure else "Please check this: " + s})
        elif i["type"] == "pan_mismatch":
            out.append({"kind": "fix" if sure else "check",
                        "text": "The PAN on your Form 16 is different from the PAN on your AIS. Make sure both documents are yours."})
        elif i["type"] == "tds_unreadable":
            out.append({"kind": "check", "text": f"We could not read the tax deducted for {QUARTER.get(i['quarter'], i['quarter'])} clearly. Please check it on your documents."})
    review = sorted({f for d in result["decided"].values() for f, x in d["decisions"].items() if x["status"] == "review"})
    blocked = [p for p, d in result["decided"].items() if any("instruction" in g for g in d["guard"])]
    if blocked:
        out.append({"kind": "warn", "text": "One of your documents contains hidden text that tries to instruct a computer. "
                    "We did not trust anything on it. Please get a fresh copy from the source."})
    elif review:
        out.append({"kind": "check", "text": f"We were not fully sure about {len(review)} values, so we did not use them. Please look at them yourself."})
    if not any(x["kind"] in ("fix", "check", "warn") for x in out):
        out.append({"kind": "ok", "text": "Your Form 16 and your AIS match. You can file with these figures."})
    return out


def _numbers(text: str) -> set:
    return {n.replace(",", "") for n in re.findall(r"\d[\d,]*", text)}


def _amounts(text: str) -> set:
    """Rupee amounts only (three digits or more), the numbers a translation must never lose."""
    return {n for n in _numbers(text) if len(n) >= 3}


SYSTEM = ("You help salaried people in India before they file their income tax return. Rewrite the findings below "
          "as a short, warm note to the taxpayer: at most 90 words, plain words, no jargon, no headings, no markdown. "
          "Keep every amount exactly as written (for example 'Rs 2,700'). Do not add any number, date, section or rule "
          "that is not in the findings. Say what to do first.")


def explain(c, items: list) -> dict:
    fixed = " ".join(x["text"] for x in items)
    try:
        r = c.chat.completions(model="sarvam-105b", reasoning_effort="low", max_tokens=8000, temperature=0.2,
                               messages=[{"role": "system", "content": SYSTEM},
                                         {"role": "user", "content": "Findings:\n" + "\n".join("- " + x["text"] for x in items)}])
        ch = as_dict(r)["choices"][0]
        text = (ch["message"].get("content") or "").strip()
        finish = ch.get("finish_reason")
    except Exception as e:
        return {"text": fixed, "source": "fixed", "why": f"105B call failed: {type(e).__name__}"}
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    extra = _numbers(text) - _numbers(fixed) - {"16"}
    if not text or extra:
        return {"text": fixed, "source": "fixed",
                "why": f"105B added numbers not in the findings: {sorted(extra)}" if extra else f"empty answer (finish={finish})"}
    return {"text": text, "source": "sarvam-105b"}


def translate(c, text: str, lang: str) -> dict:
    """Mayura first; if any rupee amount went missing, try Sarvam Translate; flag it if both lose one."""
    if lang == "en-IN":
        return {"text": text, "numbers_kept": True, "model": None}
    want, best = _amounts(text), None
    for model in ("mayura:v1", "sarvam-translate:v1"):
        kw = {"numerals_format": "international"} if model == "mayura:v1" else {}
        r = as_dict(c.text.translate(input=text, source_language_code="en-IN", target_language_code=lang, model=model, **kw))
        out = r.get("translated_text", "")
        missing = sorted(want - _amounts(out))
        best = best or {"text": out, "numbers_kept": not missing, "missing": missing, "model": model}
        if not missing:
            return {"text": out, "numbers_kept": True, "missing": [], "model": model}
    return best


def speak(c, text: str, lang: str) -> bytes:
    r = as_dict(c.text_to_speech.convert(text=text[:2400], language_code=lang, model="bulbul:v3", speaker="priya",
                                         output_audio_codec="mp3"))
    return base64.b64decode(r["audios"][0])
