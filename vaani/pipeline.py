"""Read a Form 16 + AIS pack, decide what can be trusted, then reconcile Form 16 against AIS."""
from __future__ import annotations

from pathlib import Path

from pramaan_core.reconcile import reconcile

from .decide import cross_checks, decide_page
from .doc_reader import read_page

PAGE_NAMES = ("form16_part_a", "form16_part_b", "ais")


def check_pack(c, pack: Path, use_prism: bool = True, readings: dict | None = None) -> dict:
    readings = readings or {p: read_page(c, Path(pack) / f"{p}.png", p) for p in PAGE_NAMES}
    decided = {p: decide_page(c, p, readings[p], use_prism) for p in PAGE_NAMES}
    a, b, ais = (decided[p] for p in PAGE_NAMES)
    # Form 16 and AIS must be about the same person
    pa, pc = a["decisions"]["employee_pan"]["value"], ais["decisions"]["ais_pan"]["value"]
    if pa and pc and pa != pc:
        for d in (a, ais):
            d["guard"].append("PAN differs between Form 16 and AIS")
            for f, x in d["decisions"].items():
                if x["status"] == "accept":
                    x.update(status="review", why="PAN differs between Form 16 and AIS")
    issues = reconcile(a, b, ais)
    return {"readings": readings, "decided": decided, "issues": issues, "form16_issues": cross_checks(a, b)}
