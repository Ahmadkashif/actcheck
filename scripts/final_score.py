"""Score actcheck and the other tools on W3C's examples, and save the numbers the README and the demo use.

    uv run python scripts/final_score.py data/w

`data/w` is the folder that scripts/get_data.sh fills.
"""
import hashlib
import json
import random
import sys
from pathlib import Path

from actcheck import score
from actcheck.rules import RULES

HERE = Path(__file__).resolve().parents[1]
CODE = ("cases.py", "page.py", "roles.py", "rules.py", "score.py", "tables.py", "aria.json", "languages.txt")


def main(folder: str) -> None:
    pages = Path(folder) / "content-assets/wcag-act-rules"
    reports = Path(folder) / "_data/wcag-act-rules/implementations"
    code = HERE / "src" / "actcheck"
    out = {"code": {name: hashlib.sha256((code / name).read_bytes()).hexdigest() for name in CODE}, "halves": {}}
    for which in ("dev", "test"):
        rows = score.ours(pages, which)
        said = {"actcheck": {(c["rule"], c["id"]): c["said"] for c in rows}, **score.theirs(reports, rows)}
        said["Always says it is fine"] = {(c["rule"], c["id"]): "passed" for c in rows}
        meaning = [c for c in rows if RULES[c["rule"]].group == "meaning"]
        rest = [c for c in rows if RULES[c["rule"]].group != "meaning"]
        half = {"examples": len(rows), "failing": sum(c["expected"] == "failed" for c in rows), "exact": sum(c["expected"] == c["said"] for c in rows),
                "all": {n: score.tally(rows, s) for n, s in said.items()}, "clear": {n: score.tally(rest, s) for n, s in said.items()}, "meaning": {n: score.tally(meaning, s) for n, s in said.items()},
                "clear_examples": len(rest), "clear_failing": sum(c["expected"] == "failed" for c in rest)}
        half["rules"] = {r: {n: score.tally([c for c in rows if c["rule"] == r], said[n]) for n in ("actcheck", "Axe-core")} for r in RULES}
        ids = sorted({c["rule"] for c in rest})
        gain = {r: {n: sum(score.judged(c["expected"], said["actcheck"][r, c["id"]]) == "right" for c in rest if c["rule"] == r) - sum(score.judged(c["expected"], said[n][r, c["id"]]) == "right" for c in rest if c["rule"] == r) for n in said} for r in ids}
        size = {r: sum(c["rule"] == r for c in rest) for r in ids}
        pick = random.Random(7)
        half["lead"] = {}
        for n in said:
            draws = []
            for _ in range(2000):
                some = pick.choices(ids, k=len(ids))
                draws.append(100 * sum(gain[r][n] for r in some) / sum(size[r] for r in some))
            draws.sort()
            half["lead"][n] = [round(draws[50], 1), round(draws[1949], 1)]
        half["wrong"] = [{"rule": c["rule"], "title": c["title"], "expected": c["expected"], "said": c["said"], "why": c["why"], "url": c["url"]} for c in rows if score.judged(c["expected"], c["said"]) in ("missed", "false alarm")]
        half["unsure"] = [{"rule": c["rule"], "title": c["title"], "expected": c["expected"], "why": c["why"], "url": c["url"]} for c in rest if c["said"] == "cantTell"]
        out["halves"][which] = half
    (HERE / "study" / "results.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    for which, half in out["halves"].items():
        print(which, half["examples"], "examples,", half["exact"], "exact")
        for part in ("all", "clear", "meaning"):
            print(" ", part)
            for n, t in half[part].items():
                print(f"    {n:50}", t)
        print("  wrong:", *(f"{w['rule']} {w['title']}: {w['expected']}, said {w['said']}, {w['why']}" for w in half["wrong"]), sep="\n    ")
        print("  unsure:", *(f"{w['rule']} {w['title']}: {w['expected']}, {w['why'][:100]}" for w in half["unsure"]), sep="\n    ")


if __name__ == "__main__":
    main(*sys.argv[1:])
