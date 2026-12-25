"""Offline tests: a fake Document AI client stands in for Sarvam, so these run with no key."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vaani import doc_reader
from pramaan_core.schema import PAGES

SAMPLES = Path(__file__).resolve().parents[1] / "data" / "samples"


class Job:
    def __init__(self, job_id): self.job_id = job_id
    def model_dump(self): return {"job_id": self.job_id}


class FakeDocAI:
    def __init__(self, result, annotations, blocks):
        self.result, self.annotations, self.blocks = result, annotations, blocks
        self.last_schema = None
    def extract(self, file, schema, language):
        self.last_schema = json.loads(schema); return Job("ex1")
    def parse(self, file, language, output_format):
        return Job("pa1")
    def get_status(self, job_id):
        return {"status": "completed"}
    def get_results(self, job_id, format=None):
        if job_id == "ex1":
            return {"result": self.result, "annotations": self.annotations}
        return {"documents": [{"pages": [{"blocks": self.blocks}]}]}


class FakeClient:
    def __init__(self, doc_ai): self.doc_ai = doc_ai


def test_schema_covers_every_field_and_keeps_amounts_as_printed():
    s = doc_reader.page_schema("form16_part_b")
    assert set(s["properties"]) == set(PAGES["form16_part_b"])
    assert "exactly as printed" in s["properties"]["gross_salary"]["description"]


def test_two_reads_and_agreement_on_a_sample_page():
    truth = json.loads((SAMPLES / "pack_000" / "truth.json").read_text())["fields"]["form16_part_a"]
    result = {"employee_pan": truth["employee_pan"], "employer_tan": truth["employer_tan"],
              "total_tds": f"{truth['total_tds']:,}.00"}
    annotations = {"employee_pan": {"confidence": 0.97, "sources": [{"page_num": 1, "bbox_norm": [0.1, 0.2, 0.3, 0.25]}]}}
    blocks = [{"text": f"PAN of the Employee {truth['employee_pan']}", "reading_order": 1}]
    fake = FakeDocAI(result, annotations, blocks)
    r = doc_reader.read_page(FakeClient(fake), SAMPLES / "pack_000" / "form16_part_a.png", "form16_part_a")
    ex = r["extract"]["fields"]
    assert ex["total_tds"]["value"] == truth["total_tds"]
    assert ex["employee_pan"]["confidence"] == 0.97 and ex["employee_pan"]["page"] == 1
    assert r["agree"]["employee_pan"] is True
    assert r["agree"]["employer_tan"] is False  # parse read never saw the TAN
    assert fake.last_schema["type"] == "object"


def test_failed_job_gives_empty_reads_not_a_crash():
    class Failing(FakeDocAI):
        def get_status(self, job_id): return {"status": "failed"}
    r = doc_reader.read_page(FakeClient(Failing({}, {}, [])), SAMPLES / "pack_000" / "ais.png", "ais")
    assert r["extract"]["state"] == "failed" and all(v["value"] is None for v in r["extract"]["fields"].values())
    assert not any(r["agree"].values())
