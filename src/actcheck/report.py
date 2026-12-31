"""The demo page: one self-contained HTML file."""
from __future__ import annotations

import re
from html import escape

from .lines import line_of
from .rules import ASK, FAIL, NONE, PASS, RULES

SIGN = {FAIL: ("no", "Fail"), ASK: ("ask", "Needs a person"), PASS: ("ok", "Pass"), NONE: ("na", "Does not apply")}
GROUPS = {"names": "Names", "roles": "Roles", "page": "Page settings", "spacing": "Text spacing", "forms": "Forms", "tables": "Tables", "focus": "Keyboard", "labels": "Labels", "meaning": "Meaning"}
ANSWER = {"right": "Right", "asked": "Needs a person", "silent": "Not tested", "wrong": "Wrong"}

CSS = """
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;background:#fff;color:#111;font:16px/1.55 "Atkinson Hyperlegible",Verdana,"DejaVu Sans",sans-serif}
.in{max-width:1120px;margin:0 auto;padding:0 24px}
header{background:#ffd60a;border-bottom:8px solid #111}header .in{padding-top:36px;padding-bottom:32px}
h1{font-size:clamp(44px,9vw,92px);line-height:.95;letter-spacing:-.04em;margin:0 0 18px}
header p{font-size:clamp(18px,2.4vw,23px);line-height:1.4;max-width:44ch;margin:0}
h2{font-size:clamp(23px,3.4vw,32px);line-height:1.15;letter-spacing:-.02em;margin:56px 0 8px}
.lead{max-width:68ch;margin:0 0 22px}
.sign{display:inline-block;flex:none;width:1.15em;height:1.15em;vertical-align:-.2em}
.count{display:flex;flex-wrap:wrap;gap:10px 28px;padding:0;margin:0 0 22px;list-style:none;font-weight:700}
.proof{display:grid;grid-template-columns:minmax(0,1.05fr) minmax(0,1fr);gap:28px;align-items:start}
.code{border:3px solid #111;margin:0;padding:10px 0;font:13px/1.6 ui-monospace,"DejaVu Sans Mono",Menlo,monospace;overflow-x:auto}
.code div{display:grid;grid-template-columns:34px 1fr;padding-right:12px;min-width:0}
.code i{font-style:normal;color:#5a5a5a;text-align:right;padding-right:10px}
.code span{white-space:pre-wrap;overflow-wrap:anywhere}
.code .bad{background:#ffe9e6;box-shadow:inset 6px 0 #c8372d}.code .query{background:#fff5d1;box-shadow:inset 6px 0 #eda100}
.found{list-style:none;margin:0;padding:0}
.found li{display:grid;grid-template-columns:28px 1fr;padding:11px 0;border-top:1px solid #bbb}
.found li:first-child{border-top:3px solid #111}
.found b{display:block}.found small,.w3 small{color:#4a4a4a;font-size:14px}
details{border-top:3px solid #111;margin-top:18px;padding-top:12px}summary{font-weight:700;cursor:pointer;padding:6px 0}
.tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:18px 32px}
.tiles h3{margin:0 0 6px;font-size:16px;border-bottom:3px solid #111;padding-bottom:4px}
.tiles ul{list-style:none;margin:0;padding:0}.tiles li{display:flex;gap:8px;font-size:14px;line-height:1.35;padding:4px 0}
.w3{border-top:1px solid #bbb;padding:16px 0;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:6px 28px}
.w3 pre{margin:0;font:13px/1.5 ui-monospace,"DejaVu Sans Mono",Menlo,monospace;white-space:pre-wrap;overflow-wrap:anywhere;background:#f2f2f2;padding:12px}
.w3 p{margin:0 0 6px}
.bars{margin:0;padding:0;list-style:none}
.bars li{display:grid;grid-template-columns:250px 1fr 118px;gap:14px;align-items:center;padding:5px 0;font-size:14px}
.bars .us{font-weight:700}.bar{display:flex;gap:2px;height:18px}.bar span{display:block;min-width:2px}
.bar span:last-child{border-radius:0 4px 4px 0}
.right{background:#1f5fbf}.asked{background:#eda100}.silent{background:#d3d3d3}.wrong{background:#c8372d}
.key{display:flex;flex-wrap:wrap;gap:6px 22px;margin:0 0 12px;padding:0;list-style:none;font-size:14px}.key span{display:inline-block;width:14px;height:14px;margin-right:7px;vertical-align:-2px}
.scroll{overflow-x:auto}table{border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}
th,td{padding:6px 14px 6px 0;text-align:right;border-bottom:1px solid #ccc;font-weight:400}thead th{font-weight:700}th:first-child,td:first-child{text-align:left}
.limits{max-width:72ch;padding-left:20px}.limits li{margin:6px 0}
footer{margin-top:64px;border-top:8px solid #111;padding:20px 0 48px;font-size:14px}a{color:#0b46a0}
a:focus-visible,summary:focus-visible{outline:4px solid #0b46a0;outline-offset:3px}
@media(max-width:800px){.in{padding:0 16px}.proof,.w3{grid-template-columns:minmax(0,1fr)}.bars li{grid-template-columns:1fr auto;gap:2px 10px}.bars .bar{grid-column:1/-1;grid-row:2}.bars li{padding:7px 0}}
"""

SHAPES = {
    "no": '<rect x="1" y="1" width="18" height="18" fill="#c8372d"/><path d="M6 6l8 8M14 6l-8 8" stroke="#fff" stroke-width="2.6"/>',
    "ask": '<path d="M10 0l10 10-10 10L0 10z" fill="#eda100"/><path d="M7.4 8a2.6 2.6 0 1 1 3.9 2.2c-.9.5-1.3.9-1.3 1.9" fill="none" stroke="#111" stroke-width="1.9"/><circle cx="10" cy="14.6" r="1.2" fill="#111"/>',
    "ok": '<circle cx="10" cy="10" r="9.5" fill="#1f5fbf"/><path d="M5.5 10.4l3 3 6-6.6" fill="none" stroke="#fff" stroke-width="2.4"/>',
    "na": '<circle cx="10" cy="10" r="8" fill="none" stroke="#767676" stroke-width="2"/>',
}


def sign(verdict: str) -> str:
    kind, label = SIGN[verdict]
    return f'<svg class="sign" viewBox="0 0 20 20" role="img" aria-label="{label}">{SHAPES[kind]}</svg>'


def _wrong(t: dict) -> int:
    return t["missed"] + t["false alarm"]


def _bars(clear: dict, total: int) -> str:
    rows = []
    for name, t in sorted(clear.items(), key=lambda x: (-x[1]["right"], _wrong(x[1]), x[0].lower())):
        parts = [("right", t["right"]), ("asked", t["asked"]), ("silent", t["silent"]), ("wrong", _wrong(t))]
        bar = "".join(f'<span class="{k}" style="flex:{n} 0 0" title="{ANSWER[k]}: {n}"></span>' for k, n in parts if n)
        rows.append(f'<li{" class=us" if name == "actcheck" else ""}><span>{escape(name)}</span><span class="bar" aria-hidden="true">{bar}</span><span>{t["right"]} of {total}</span></li>')
    return "".join(rows)


def _table(clear: dict) -> str:
    rows = "".join(f'<tr><th scope="row">{escape(n)}</th><td>{t["right"]}</td><td>{t["missed"]}</td><td>{t["false alarm"]}</td><td>{t["asked"]}</td><td>{t["silent"]}</td></tr>' for n, t in sorted(clear.items(), key=lambda x: -x[1]["right"]))
    return f'<div class="scroll" tabindex="0" role="region" aria-label="Every tool\'s counts"><table><thead><tr><th scope="col">Tool</th><th scope="col">Right</th><th scope="col">Missed</th><th scope="col">False alarm</th><th scope="col">Needs a person</th><th scope="col">Not tested</th></tr></thead><tbody>{rows}</tbody></table></div>'


def _body(source: str) -> str:
    """The part of an example that matters: its body, or its page settings when the body is filler."""
    meta = re.search(r"<meta name=\"viewport\".*?>", source)
    text = meta[0] if meta else source[source.find("<body") + 6:source.find("</body")]
    return "\n".join(line.replace("\t", "  ")[2:] if line.startswith("\t") else line for line in text.strip("\n").splitlines()).strip()


def build(page, source: str, result: dict, tried: list[dict], results: dict) -> str:
    test = results["halves"]["test"]
    total, clear = test["clear_examples"], test["clear"]
    marks: dict[int, str] = {}
    items = {FAIL: [], ASK: []}
    for id, (_, found) in result.items():
        for f in found:
            if f.verdict in items:
                line = line_of(page, source, f.element) if f.element else None
                items[f.verdict].append((line or 0, f'<li>{sign(f.verdict)}<div><b>{escape(RULES[id].title)}</b>{f"Line {line}. " if line else ""}{escape(f.what)}.<br><small>{"WCAG " + RULES[id].needs + ", " if RULES[id].needs else ""}rule {id}</small></div></li>'.replace("?.<br>", "?<br>").replace("general..<br>", "general.<br>")))
                if line and marks.get(line) != "bad":
                    marks[line] = "bad" if f.verdict == FAIL else "query"
    code = "".join(f'<div{f" class={marks[n]}" if n in marks else ""}><i>{n}</i><span>{escape(line) or " "}</span></div>' for n, line in enumerate(source.rstrip().splitlines(), 1))
    lists = {v: "".join(x for _, x in sorted(items[v])) for v in items}
    counts = {v: sum(said == v for said, _ in result.values()) for v in SIGN}
    count = "".join(f"<li>{sign(v)} {n} {SIGN[v][1].lower()}</li>" for v, n in counts.items())
    tiles = "".join(f'<section><h3>{label}</h3><ul>' + "".join(f"<li>{sign(result[r.id][0])}<span>{escape(r.title)}</span></li>" for r in RULES.values() if r.group == g) + "</ul></section>" for g, label in GROUPS.items())
    words = {"passed": "pass", "failed": "fail", "inapplicable": "does not apply"}
    examples = "".join(f'<div class="w3"><pre>{escape(_body(t["source"]))}</pre><div><p><b>{escape(RULES[t["rule"]].title)}</b></p><p>W3C says: {words[t["expected"]]}. actcheck says: {sign(t["said"])} {t["said"]}.{" <b>Wrong.</b>" if t["said"] in (PASS, NONE) and t["expected"] == "failed" else ""}</p><p><small>{escape(t["why"])}. <a href="{t["url"]}">Example page</a></small></p></div></div>'.replace("?.", "?") for t in tried)
    us, axe, best = clear["actcheck"], clear["Axe-core"], max((n for n in clear if n != "actcheck"), key=lambda n: clear[n]["right"])
    meaning = test["meaning"]["actcheck"]
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>actcheck: 43 accessibility checks on a web page</title><style>{CSS}</style></head><body>
<header><div class="in"><h1>actcheck</h1><p>Finds problems on a web page that shut out disabled people. When a page can't settle the question, it says so and hands it to a person.</p></div></header>
<main class="in">
<h2>One bakery page, checked</h2>
<p class="lead">This order page was made up for the demo. All 43 checks ran on it. Red lines fail, and yellow lines need someone to read them.</p>
<ul class="count">{count}</ul>
<div class="proof"><div class="code">{code}</div><div><ul class="found">{lists[FAIL]}</ul>
<details><summary>{len(items[ASK])} questions for a person</summary><ul class="found">{lists[ASK]}</ul></details></div></div>
<h2>What it looked for</h2>
<p class="lead">Each check follows one of W3C's published test rules. These are the answers for the bakery page.</p>
<div class="tiles">{tiles}</div>
<h2>Six of W3C's own examples</h2>
<p class="lead">W3C publishes small pages for every rule and says what the answer should be. These six come from the half that was set aside, and one of them is a mistake actcheck makes.</p>
{examples}
<h2>Against the tools people already use</h2>
<p class="lead">On {total} set-aside examples from the 37 rules a program can settle, actcheck is right on {us["right"]}, axe-core on {axe["right"]} and {escape(best)} on {clear[best]["right"]}. It missed {us["missed"]} problems, raised {us["false alarm"]} false alarm and asked for a person {us["asked"]} times.</p>
<ul class="key"><li><span class="right"></span>Right</li><li><span class="asked"></span>Needs a person</li><li><span class="silent"></span>Not tested</li><li><span class="wrong"></span>Wrong</li></ul>
<ul class="bars">{_bars(clear, total)}</ul>
<details><summary>The same numbers as a table</summary>{_table(clear)}</details>
<h2>Read this before you trust it</h2>
<ul class="limits">
<li>The other tools' makers send W3C their own reports, and they can see every example while they build. actcheck was scored once on pages it had not been built with.</li>
<li>The gap to axe-core is small, and it could be chance: from {test["lead"]["Axe-core"][0]:+.1f} to {test["lead"]["Axe-core"][1]:+.1f} points when the rules are drawn again at random.</li>
<li>Six more rules ask whether words make sense. There actcheck only finds what to read. On {sum(meaning.values())} examples it sent {meaning["asked"]} to a person and was right that {meaning["right"]} had nothing to check.</li>
<li>Scripts are not run. When a script changes the page, every answer becomes "needs a person".</li>
<li>These examples are small and tidy. Nobody has measured actcheck on whole live sites. Passing all 43 checks does not mean a page is accessible.</li>
</ul>
</main>
<footer><div class="in">Rules and examples: W3C, <a href="https://www.w3.org/WAI/standards-guidelines/act/rules/">ACT Rules</a>. The examples are shown unchanged under the <a href="https://www.w3.org/copyright/software-license-2023/">W3C Software and Document License</a>. No language model is used.</div></footer>
</body></html>"""
