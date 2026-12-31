"""Turn the WAI-ARIA 1.2 standard and the IANA language registry into the two small tables the checker uses.

    python scripts/build_tables.py data/spec/aria.html data/spec/lang.txt
"""
import html
import json
import re
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "src" / "actcheck"


def text(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def sections(page: str, kinds: str) -> dict[str, str]:
    starts = list(re.finditer(rf'<section class="(?:{kinds})[^"]*" id="([^"]+)"', page))
    ends = [m.start() for m in re.finditer(r'<section class="(?:role|property|state)[^"]*" id=', page)] + [len(page)]
    return {m[1]: page[m.start():next(x for x in ends if x > m.start())] for m in starts}


def rows(section: str) -> dict[str, str]:
    body = section[section.index("<table"):]
    return {m[1]: m[2] for m in re.finditer(r'<th class="([a-z-]+)-head"[^>]*>.*?</th>\s*<td[^>]*>(.*?)</td>', body, re.S)}


def main(aria: str, languages: str) -> None:
    page = Path(aria).read_text(encoding="utf-8")
    start = page.index('id="global_states"')
    everywhere = sorted(set(re.findall(r'href="#(aria-[a-z]+)"', page[start:page.index("</ul>", start)])))
    roles = {}
    for name, section in sections(page, "role").items():
        if "<table" not in section:  # "none" is only described as another name for "presentation"
            print("no table for the role", name)
            continue
        row = {k: text(v) for k, v in rows(section).items()}
        props = lambda key: re.findall(r"aria-[a-z]+", row.get(key, ""))
        default = set(re.findall(r"Default for (aria-[a-z]+)", " ".join(row.values())))
        owned = {}
        for item in re.findall(r"<li>(.*?)</li>", rows(section).get("role-mustcontain", ""), re.S) or [rows(section).get("role-mustcontain", "")]:
            words = re.findall(r"[a-z]+", text(item))
            if words:
                owned.setdefault(words[0], []).extend(words[1:])
        roles[name] = {
            "abstract": row.get("role-abstract") == "True", "parents": re.findall(r"[a-z]+", row.get("role-parent", "")),
            "needs": [p for p in props("role-required-properties") if p not in default],
            "props": sorted(set(props("role-required-properties") + props("role-properties") + props("role-inherited"))),
            "banned": props("role-disallowed"), "inside": re.findall(r"[a-z]+", row.get("role-scope", "")), "owns": owned,
            "flat": row.get("role-childpresentational") == "True", "from_content": "contents" in row.get("role-namefrom", ""),
        }
    roles["none"] = roles["presentation"]
    attributes = {}
    for name, section in sections(page, "property|state").items():
        kind = text(re.search(r'<th class="(?:property|state)-value-head".*?<td[^>]*>(.*?)</td>', section, re.S)[1])
        values = [text(v).replace(" (default)", "") for v in re.findall(r'<th class="value-name"[^>]*>(.*?)</th>', section, re.S)]
        attributes[name] = {"kind": kind, "values": values, "global": name in everywhere}
    known = sorted(re.findall(r"Type: language\nSubtag: ([a-z]+)\n", Path(languages).read_text(encoding="utf-8")))
    (OUT / "aria.json").write_text(json.dumps({"roles": roles, "attributes": attributes}, indent=0, sort_keys=True), encoding="utf-8")
    (OUT / "languages.txt").write_text("\n".join(known) + "\n", encoding="utf-8")
    print(len(roles), "roles,", len(attributes), "attributes,", len(everywhere), "global,", len(known), "languages")


if __name__ == "__main__":
    main(*sys.argv[1:])
