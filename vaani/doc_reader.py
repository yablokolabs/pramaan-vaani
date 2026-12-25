"""Read a Form 16 or AIS page twice with Sarvam Document AI.

Read 1, Extract: Document AI fills a JSON schema built from the same field list Pramaan uses, and
returns a confidence (0 to 1) and a page box for every field.
Read 2, Parse: Document AI turns the page into text blocks; we join them as Markdown and pull the
fields out with Pramaan's plain label matching. It shares no prompt with read 1, so the two reads
make different mistakes, which is what makes their agreement worth something.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from pramaan_core.mdparse import extract as md_extract
from pramaan_core.schema import PAGES, normalise

from .sarvam import as_dict

DONE = ("completed", "partially_completed", "failed", "rejected", "error", "cancelled")
JSON_TYPE = {"amount": "string", "pan": "string", "tan": "string", "text": "string", "regime": "string"}


def page_schema(page: str) -> dict:
    """JSON schema for Extract. Amounts are asked for exactly as printed (as strings), because a
    model told to drop commas can also drop the decimal point; we normalise them ourselves."""
    props = {}
    for field, (ftype, question, _section) in PAGES[page].items():
        hint = " Copy it exactly as printed, with commas and decimals." if ftype == "amount" else ""
        props[field] = {"type": JSON_TYPE[ftype], "description": question + hint}
    return {"type": "object", "properties": props}


def _wait(c, job_id: str, timeout_s: int = 600) -> str:
    t0, state = time.time(), ""
    while time.time() - t0 < timeout_s:
        st = as_dict(c.doc_ai.get_status(job_id=job_id))
        state = str(st.get("status", "")).lower()
        if state in DONE:
            return state
        time.sleep(3)
    return state or "timeout"


def _field_annotation(ann: dict, field: str) -> dict:
    """Pull confidence and the first source box for one field, whatever nesting the API uses."""
    a = ann.get(field) if isinstance(ann, dict) else None
    if a is None and isinstance(ann, dict):
        for k in (f"/{field}", f"$.{field}", f"properties.{field}"):
            if k in ann:
                a = ann[k]
                break
    if not isinstance(a, dict):
        return {"confidence": None, "page": None, "bbox": None}
    src = (a.get("sources") or [{}])[0] if isinstance(a.get("sources"), list) else {}
    return {"confidence": a.get("confidence"), "page": src.get("page_num"), "bbox": src.get("bbox_norm")}


def read_extract(c, image: Path, page: str, mime: str = "image/png") -> dict:
    with open(image, "rb") as f:
        job = c.doc_ai.extract(file=[(image.name, f, mime)], schema=json.dumps(page_schema(page)),
                               language="en-IN")
    job_id = as_dict(job).get("job_id")
    state = _wait(c, job_id)
    res = as_dict(c.doc_ai.get_results(job_id=job_id, format="json")) if state.startswith(("completed", "partially")) else {}
    raw = res.get("result") or {}
    ann = res.get("annotations") or {}
    fields = {}
    for field, (ftype, _q, _s) in PAGES[page].items():
        meta = _field_annotation(ann, field)
        fields[field] = {"raw": raw.get(field), "value": normalise(ftype, raw.get(field)), **meta}
    return {"job_id": job_id, "state": state, "fields": fields, "usage": res.get("usage")}


def blocks_to_markdown(res: dict) -> str:
    lines = []
    for doc in res.get("documents") or []:
        for pg in doc.get("pages") or []:
            blocks = sorted(pg.get("blocks") or [], key=lambda b: (b.get("reading_order") is None, b.get("reading_order") or 0))
            lines += [b.get("text") or "" for b in blocks]
    return "\n".join(l for l in lines if l.strip())


def read_parse(c, image: Path, page: str, mime: str = "image/png") -> dict:
    with open(image, "rb") as f:
        job = c.doc_ai.parse(file=[(image.name, f, mime)], language="en-IN", output_format="md")
    job_id = as_dict(job).get("job_id")
    state = _wait(c, job_id)
    md = ""
    if state.startswith(("completed", "partially")):
        # format="md" returns a zip file; the default JSON result carries the text blocks we need
        res = as_dict(c.doc_ai.get_results(job_id=job_id))
        md = res.get("markdown") or res.get("content") or blocks_to_markdown(res)
    values = md_extract(page, md) if md else {f: None for f in PAGES[page]}
    return {"job_id": job_id, "state": state, "markdown": md, "values": values}


def read_page(c, image: Path, page: str) -> dict:
    """Both reads for one page, plus whether they agree field by field."""
    ex = read_extract(c, image, page)
    try:
        pa = read_parse(c, image, page)
    except Exception as e:  # a failed second read must not throw away the first
        pa = {"job_id": None, "state": f"error: {type(e).__name__}: {e}"[:300], "markdown": "",
              "values": {f: None for f in PAGES[page]}}
    agree = {f: (ex["fields"][f]["value"] is not None and ex["fields"][f]["value"] == pa["values"].get(f))
             for f in PAGES[page]}
    return {"page": page, "extract": ex, "parse": pa, "agree": agree}
