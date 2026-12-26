"""The live check on the demo page. The browser sends the pages to Document AI and Prism through a
small server that holds the Sarvam key; this file turns those raw results into the same readings,
decisions and findings as the command-line pipeline, by running the same code in the browser
(Pyodide). Nothing here talks to the network."""
from __future__ import annotations

import json

from pramaan_core.mdparse import extract as md_extract
from pramaan_core.schema import PAGES, normalise

from .doc_reader import _field_annotation, blocks_to_markdown, page_schema, tidy_markdown, tidy_values
from .pipeline import PAGE_NAMES, check_pack


def schema_json(page: str) -> str:
    return json.dumps(page_schema(page))


def _ok(state: str) -> bool:
    return str(state or "").lower().startswith(("completed", "partially"))


def build_reading(page: str, extract_state: str, extract_json: str, parse_state: str, parse_json: str) -> dict:
    """The same reading doc_reader.read_page makes, from results the browser fetched."""
    res = json.loads(extract_json or "{}") if _ok(extract_state) else {}
    raw, ann = res.get("result") or {}, res.get("annotations") or {}
    fields = {}
    for field, (ftype, _q, _s) in PAGES[page].items():
        fields[field] = {"raw": raw.get(field), "value": normalise(ftype, raw.get(field)), **_field_annotation(ann, field)}
    ex = {"state": extract_state, "fields": fields}
    md = ""
    if _ok(parse_state):
        pres = json.loads(parse_json or "{}")
        md = pres.get("markdown") or pres.get("content") or blocks_to_markdown(pres)
    md = tidy_markdown(md)
    values = tidy_values(md_extract(page, md)) if md else {f: None for f in PAGES[page]}
    pa = {"state": parse_state, "markdown": md, "values": values}
    agree = {f: (fields[f]["value"] is not None and fields[f]["value"] == values.get(f)) for f in PAGES[page]}
    return {"page": page, "extract": ex, "parse": pa, "agree": agree}


def reading_json(page: str, extract_state: str, extract_json: str, parse_state: str, parse_json: str) -> str:
    return json.dumps(build_reading(page, extract_state, extract_json, parse_state, parse_json), default=str)


class _Decisions:
    """Stands in for client.decisions. First pass: record what Prism would be asked. Second pass:
    hand back the answers the browser got from Prism."""

    def __init__(self, answers: dict | None):
        self.answers, self.asked = answers, {}

    def create(self, model: str, state: str, questions: dict):
        page = json.loads(state).get("document_page")
        if self.answers is None:
            self.asked[page] = {"model": model, "state": state, "questions": questions}
            raise RuntimeError("recorded")
        if page not in self.answers:
            raise RuntimeError("Prism not reached")
        return self.answers[page]


class _Client:
    def __init__(self, answers):
        self.decisions = _Decisions(answers)


def prism_questions(readings_json: str) -> str:
    """Pass 1: which Prism calls the check needs, one per page with borderline fields."""
    c = _Client(None)
    check_pack(c, None, use_prism=True, readings=json.loads(readings_json))
    return json.dumps(c.decisions.asked)


def finish(readings_json: str, answers_json: str) -> str:
    """Pass 2: the full check with Prism's answers. Same output as pipeline.check_pack, without the raw reads."""
    c = _Client(json.loads(answers_json or "{}"))
    out = check_pack(c, None, use_prism=True, readings=json.loads(readings_json))
    out.pop("readings", None)
    return json.dumps(out, default=str)


__all__ = ["PAGE_NAMES", "schema_json", "build_reading", "reading_json", "prism_questions", "finish"]
