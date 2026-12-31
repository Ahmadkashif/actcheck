"""Read W3C's example pages for the ACT rules, and split them in two halves."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


def part(case_id: str) -> str:
    """Half of the examples are set aside for the final score. A hash of the example's id decides."""
    return "test" if hashlib.sha256(f"actcheck:{case_id}".encode()).digest()[0] % 2 else "dev"


def read(folder: Path, rules, which: str) -> list[dict]:
    """The examples of these rules in one half: rule, id, title, expected outcome and file."""
    listed = json.loads((folder / "testcases.json").read_text(encoding="utf-8"))["testcases"]
    return [{"rule": t["ruleId"], "id": t["testcaseId"], "title": t["testcaseTitle"], "expected": t["expected"], "file": folder / t["relativePath"], "url": t["url"]}
            for t in listed if t["ruleId"] in rules and part(t["testcaseId"]) == which]
