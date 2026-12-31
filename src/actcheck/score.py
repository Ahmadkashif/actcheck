"""Score the checker on W3C's examples, and the other tools on the same examples."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from . import cases
from .page import Page
from .rules import ASK, FAIL, NONE, PASS, RULES, check

SAME = {PASS: "passed", FAIL: "failed", NONE: "inapplicable", ASK: "cantTell"}


def judged(expected: str, said: str) -> str:
    """right, missed (a problem it let through), false alarm, asked, or silent.

    W3C counts a tool as right on a rule when it fails the failing examples and nothing else,
    so "passed" and "inapplicable" count as the same answer.
    """
    if said == "cantTell":
        return "asked"
    if said == "untested":
        return "silent"
    if expected == "failed":
        return "right" if said == "failed" else "missed"
    return "false alarm" if said == "failed" else "right"


def ours(folder: Path, which: str) -> list[dict]:
    out, Page.under = [], "/WAI"
    for c in cases.read(folder, set(RULES), which):
        page = Page.open(c["file"], root=folder.parents[1])
        verdict, found = check(page, {c["rule"]})[c["rule"]]
        out.append({**c, "said": SAME[verdict], "why": found[0].what if found else ""})
    return out


def theirs(folder: Path, wanted: list[dict]) -> dict[str, dict[str, str]]:
    """What each other tool said about each example, from the reports W3C publishes."""
    out = {}
    for file in sorted(folder.glob("*.json")):
        report, said = json.loads(file.read_text(encoding="utf-8")), {}
        for r in report["actRuleMapping"]:
            for t in r["testCaseResults"]:
                kinds = {o for p in t["procedureResults"] for o in p["outcomes"]}
                said[r["ruleId"], t["testcaseId"]] = next((k for k in ("failed", "cantTell", "passed", "inapplicable") if k in kinds), "untested")
        out[report["name"]] = {(c["rule"], c["id"]): said.get((c["rule"], c["id"]), "untested") for c in wanted}
    return out


def tally(wanted: list[dict], said: dict) -> dict[str, int]:
    kinds = Counter(judged(c["expected"], said[c["rule"], c["id"]]) for c in wanted)
    return {k: kinds[k] for k in ("right", "missed", "false alarm", "asked", "silent")}
