from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from .lines import line_of
from .page import Page
from .rules import ASK, FAIL, NONE, PASS, RULES, check

ROOT = Path(__file__).resolve().parent.parent.parent
MARK = {FAIL: "FAIL", ASK: "ASK ", PASS: "pass", NONE: "-   "}


def show(page: Page, source: str, result: dict, everything: bool) -> None:
    for verdict in (FAIL, ASK) + ((PASS, NONE) if everything else ()):
        for id, (said, found) in result.items():
            if said != verdict:
                continue
            r = RULES[id]
            print(f"{MARK[verdict]} {r.title}  [{id}{', WCAG ' + r.needs if r.needs else ''}]")
            for f in [f for f in found if f.verdict == verdict][:5]:
                line = line_of(page, source, f.element) if f.element else None
                print(f"       {f'line {line}: ' if line else ''}{f.what}")
            more = sum(f.verdict == verdict for f in found) - 5
            if more > 0:
                print(f"       and {more} more")
    for note in dict.fromkeys(page.notes):
        print("Note:", note)
    count = {v: sum(said == v for said, _ in result.values()) for v in MARK}
    print(f"\n{len(result)} checks: {count[FAIL]} fail, {count[ASK]} need a person, {count[PASS]} pass, {count[NONE]} don't apply.")


def demo() -> int:
    from .report import build
    began = time.perf_counter()
    path = ROOT / "demo/bakery.html"
    page, source = Page.open(path), path.read_text(encoding="utf-8")
    result = check(page)
    show(page, source, result, False)
    print("\nW3C's own examples from the half set aside for the test:")
    tried = []
    for c in json.loads((ROOT / "demo/w3c/index.json").read_text()):
        file = ROOT / "demo/w3c" / c["file"]
        verdict, found = check(Page.open(file), {c["rule"]})[c["rule"]]
        tried.append({**c, "said": verdict, "why": found[0].what if found else "Nothing on the page to check", "source": file.read_text(encoding="utf-8")})
        print(f"  {RULES[c['rule']].title:44} W3C: {c['expected']:7} actcheck: {verdict}")
    out = ROOT / "demo/index.html"
    out.write_text(build(page, source, result, tried, json.loads((ROOT / "study/results.json").read_text())), encoding="utf-8")
    print(f"\nDone in {time.perf_counter() - began:.1f} s. Wrote {out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv == ["demo"]:
        return demo()
    ap = argparse.ArgumentParser(prog="actcheck", description="Check a saved web page for accessibility problems. 'actcheck demo' runs the demo.")
    ap.add_argument("page", nargs="+", type=Path, help="HTML files to check")
    ap.add_argument("--rendered", action="store_true", help="the page was saved from a browser after its scripts ran, so don't doubt what scripts may change")
    ap.add_argument("--root", type=Path, help="folder that addresses starting with / belong to")
    ap.add_argument("--only", nargs="+", metavar="ID", choices=sorted(RULES), help="only these rules")
    ap.add_argument("--all", action="store_true", help="also list the checks that pass or don't apply")
    ap.add_argument("--json", action="store_true", help="print JSON")
    a = ap.parse_args(argv)
    failed, printed = False, []
    for path in a.page:
        if not path.is_file():
            ap.error(f"no such file: {path}")
        try:
            page = Page.open(path, a.root, a.rendered)
        except SyntaxError as e:  # XML that can't be read
            ap.error(f"{path} is not valid XML: {e}")
        source = path.read_text(encoding="utf-8", errors="replace")
        result = check(page, set(a.only) if a.only else None)
        failed |= any(said == FAIL for said, _ in result.values())
        if a.json:
            printed.append({"page": str(path), "notes": page.notes, "checks": [{"rule": id, "title": RULES[id].title, "wcag": RULES[id].needs, "verdict": said,
                            "findings": [{"verdict": f.verdict, "what": f.what, "element": f.element.start_tag if f.element else None, "line": line_of(page, source, f.element) if f.element else None} for f in found]} for id, (said, found) in result.items()]})
        else:
            print(path)
            show(page, source, result, a.all)
    if a.json:
        print(json.dumps(printed, ensure_ascii=False, indent=1))
    return 1 if failed else 0
