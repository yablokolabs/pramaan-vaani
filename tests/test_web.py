import json

from vaani.web import build_reading, finish, prism_questions, schema_json
from vaani.pipeline import PAGE_NAMES


def _empty(page):
    return build_reading(page, "completed", json.dumps({"result": {}, "annotations": {}}), "failed", "")


def test_schema_has_fields():
    assert "employee_pan" in json.loads(schema_json("form16_part_a"))["properties"]


def test_two_pass_without_reads_has_no_findings():
    readings = {p: _empty(p) for p in PAGE_NAMES}
    asked = json.loads(prism_questions(json.dumps(readings)))
    assert asked == {}
    out = json.loads(finish(json.dumps(readings), "{}"))
    assert all(d["status"] == "abstain" for d in out["decided"]["ais"]["decisions"].values())
    assert any(i["type"] == "tds_unreadable" for i in out["issues"])


def test_borderline_goes_to_prism_then_accepts():
    res = {"result": {"employee_pan": "ABCPD1234E"}, "annotations": {"employee_pan": {"confidence": 0.5}}}
    readings = {p: _empty(p) for p in PAGE_NAMES}
    parse = {"markdown": "Employee PAN ABCPD1234E"}
    readings["form16_part_a"] = build_reading("form16_part_a", "completed", json.dumps(res), "completed", json.dumps(parse))
    asked = json.loads(prism_questions(json.dumps(readings)))
    assert "form16_part_a" in asked
    ans = {"form16_part_a": {"answers": {"employee_pan": {"noul": 0.95}}}}
    out = json.loads(finish(json.dumps(readings), json.dumps(ans)))
    assert out["decided"]["form16_part_a"]["decisions"]["employee_pan"]["status"] == "accept"
