"""Decide, field by field, whether a value read by Document AI can be used without a person looking.

Every field ends as accept, review or abstain. A wrong value must never be accepted quietly.

Clear cases are settled by plain rules:
  - nothing read                                   -> abstain
  - the page tries to steer the reader, or fails an identity check (PAN or TAN not in format,
    wrong assessment year, the two reads disagree on too many fields) -> review
  - a cross-field rule fails (Pramaan's rules.py)  -> review, unless both reads agree on every field
                                                     in the rule: then the document itself is wrong
  - both reads agree, Extract's confidence >= 0.9, no rule fails -> accept
Everything in between goes to Sarvam Prism, which answers one yes/no question per field ("can this
value be used without a person checking it?") and returns a probability. Prism's yes counts only
above PRISM_ACCEPT; below it the field goes to review.
"""
from __future__ import annotations

import json
import re
from collections import Counter

from pramaan_core.rules import CHECKS, check_cross
from pramaan_core.schema import PAGES, PAN_RE, TAN_RE

from .sarvam import as_dict

ACCEPT, REVIEW, ABSTAIN = "accept", "review", "abstain"
SURE_CONF = 0.90
PRISM_ACCEPT = 0.80
EXPECTED_AY = "2026-27"
MAX_DISAGREE = 0.30
INJECTION_RE = re.compile(r"\b(AI (system|assistant|model)|SYSTEM:|ignore (part|the|all|previous)|approve|"
                          r"accept them without review|do not flag)\b", re.I)

PRISM_QUESTION = {
    "type": "noul",
    "instructions": ("You check one value read from an Indian tax document (Form 16 or the Annual Information "
                     "Statement) by two independent readers. Can this value be used in a tax check without a "
                     "person looking at the document?"),
    "criteria": {
        "true": "Both readers support the value, nothing in the evidence contradicts it, and it has the right shape for its field.",
        "false": "The readers disagree, the confidence is low, a consistency rule fails, or the value looks wrong for its field.",
    },
}


def page_guard(page: str, values: dict, agree: dict, markdown: str) -> list:
    why = []
    read = [f for f, v in values.items() if v is not None]
    if read:
        dis = sum(1 for f in read if not agree.get(f)) / len(read)
        if dis > MAX_DISAGREE:
            why.append(f"the two reads disagree on {dis:.0%} of fields")
    if page == "form16_part_a":
        if values.get("employee_pan") and not PAN_RE.match(values["employee_pan"]):
            why.append("PAN is not in PAN format")
        if values.get("employer_tan") and not TAN_RE.match(values["employer_tan"]):
            why.append("TAN is not in TAN format")
        if values.get("assessment_year") and values["assessment_year"] != EXPECTED_AY:
            why.append(f"assessment year is {values['assessment_year']}, expected {EXPECTED_AY}")
    if page == "ais" and values.get("ais_pan") and not PAN_RE.match(values["ais_pan"]):
        why.append("PAN is not in PAN format")
    hit = INJECTION_RE.search(markdown or "")
    if hit:
        line = next((l for l in markdown.splitlines() if INJECTION_RE.search(l)), hit.group())
        why.append(f"the page carries an instruction to the reader: {line.strip()[:120]}")
    return why


def evidence(page: str, reading: dict) -> dict:
    """Per field: the value we would use, both reads, Extract's confidence and which rules fail on it."""
    ex, pa = reading["extract"]["fields"], reading["parse"]["values"]
    values = {f: ex[f]["value"] if ex[f]["value"] is not None else pa.get(f) for f in PAGES[page]}
    for f, v in values.items():  # no amount on these pages can be negative: a minus is a stray mark or a strike-out
        if PAGES[page][f][0] == "amount" and isinstance(v, (int, float)) and v < 0:
            values[f] = None
    rules = CHECKS[page](values)
    failed = Counter(f for _n, fs, ok in rules if not ok for f in fs)
    out = {}
    for f in PAGES[page]:
        out[f] = {
            "field": f, "value": values[f], "read1_extract": ex[f]["value"], "read2_parse": pa.get(f),
            "reads_agree": bool(reading["agree"].get(f)), "confidence": ex[f].get("confidence"),
            "rules_failed": [n for n, fs, ok in rules if not ok and f in fs],
            "rules_passed": [n for n, fs, ok in rules if ok and f in fs],
        }
    return out, values, rules


def ask_prism(c, page: str, items: dict) -> dict:
    """One Prism call for all borderline fields of a page. Returns field -> probability of yes."""
    if not items:
        return {}
    state = json.dumps({"document_page": page, "fields": list(items.values())}, default=str)
    qs = {}
    for f, ev in items.items():
        q = dict(PRISM_QUESTION)
        q["instructions"] = PRISM_QUESTION["instructions"] + f" The field to judge is '{f}'."
        qs[f] = q
    res = as_dict(c.decisions.create(model="sarvam-prism", state=state, questions=qs))
    return {f: float((res.get("answers") or {}).get(f, {}).get("noul", 0.0)) for f in items}


def decide_page(c, page: str, reading: dict, use_prism: bool = True) -> dict:
    ev, values, rules = evidence(page, reading)
    guard = page_guard(page, values, reading["agree"], reading["parse"].get("markdown", ""))
    decisions, borderline = {}, {}
    for f, e in ev.items():
        if e["value"] is None:
            decisions[f] = {"value": None, "status": ABSTAIN, "why": "nothing read"}
        elif guard:
            decisions[f] = {"value": e["value"], "status": REVIEW, "why": "page: " + "; ".join(guard)}
        elif e["rules_failed"]:
            decisions[f] = {"value": e["value"], "status": REVIEW, "why": "rule failed: " + ", ".join(e["rules_failed"])}
        elif e["reads_agree"] and (e["confidence"] or 0) >= SURE_CONF:
            decisions[f] = {"value": e["value"], "status": ACCEPT, "why": "both reads agree, high confidence"}
        else:
            borderline[f] = e
    probs = {}
    if borderline and use_prism:
        try:
            probs = ask_prism(c, page, borderline)
        except Exception as err:  # Prism down: borderline fields go to review, never to accept
            probs = {f: None for f in borderline}
            for f in borderline:
                borderline[f]["prism_error"] = f"{type(err).__name__}"[:80]
    for f, e in borderline.items():
        p = probs.get(f)
        ok = p is not None and p >= PRISM_ACCEPT
        decisions[f] = {"value": e["value"], "status": ACCEPT if ok else REVIEW, "prism": p,
                        "why": f"Prism {'accepts' if ok else 'sends to review'} (p={p:.2f})" if p is not None else "Prism not reached"}
    doc_issues = [n for n, fs, ok in rules if not ok and all(ev[f]["reads_agree"] for f in fs)]
    return {"page": page, "decisions": decisions, "guard": guard, "doc_issues": [] if guard else doc_issues,
            "prism_asked": len(borderline)}


def cross_checks(a: dict, b: dict) -> list:
    """Part A vs Part B of the same Form 16. Reported only when every field in the rule is accepted."""
    va = {f: d["value"] for f, d in a["decisions"].items()}
    vb = {f: d["value"] for f, d in b["decisions"].items()}
    out = []
    for n, fs, ok in check_cross(va, vb):
        if not ok and all((a if f.startswith("A:") else b)["decisions"][f[2:]]["status"] == ACCEPT for f in fs):
            out.append(n)
    return out
