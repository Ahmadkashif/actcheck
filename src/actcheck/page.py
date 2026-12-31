"""One web page as the checker sees it: elements, a small part of CSS, and what is hidden, visible or focusable.

Nothing is run and nothing is drawn. Where the answer would need a running browser, `doubt` says why.
"""
from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import unquote, urlparse
from xml.etree import ElementTree

import cssselect2
import html5lib
import tinycss2

SPACES = {"http://www.w3.org/1999/xhtml": "html", "http://www.w3.org/2000/svg": "svg", "http://www.w3.org/1998/Math/MathML": "math"}
PASSED_DOWN = {"visibility", "font-size", "letter-spacing", "word-spacing", "line-height", "font-family", "white-space", "color"}
START = {"display": "inline", "visibility": "visible", "font-size": "16px", "letter-spacing": "normal", "word-spacing": "normal", "line-height": "normal"}
USED = PASSED_DOWN | {"display", "position", "left", "top", "right", "clip", "clip-path", "opacity", "width", "height", "max-width", "overflow", "margin-left", "text-indent", "content"}
NEVER_SHOWN = {"head", "script", "style", "template", "noscript", "title", "meta", "link", "base", "datalist", "param", "source", "track", "area"}
BLOCK = set("address article aside blockquote body dd details dialog div dl dt fieldset figcaption figure footer form h1 h2 h3 h4 h5 h6 header hr html legend li main menu nav ol p pre search section summary table caption tbody thead tfoot tr td th ul optgroup option".split())
WRITES = re.compile(r"attachShadow|innerHTML|outerHTML|insertAdjacent|appendChild|\.append\(|\.prepend\(|replaceWith|createElement|document\.write|document\.title|setAttribute|removeAttribute|toggleAttribute|\.role\s*=|\.hidden\s*=|\.style\.|classList|showModal|\.remove\(")
FONT_WORDS = {"xx-small": 9, "x-small": 10, "small": 13, "medium": 16, "large": 18, "x-large": 24, "xx-large": 32, "smaller": 13, "larger": 19}
HEADING_SIZE = {"h1": 2.0, "h2": 1.5, "h3": 1.17, "h4": 1.0, "h5": 0.83, "h6": 0.67, "small": 0.83}


class Element:
    """One element: its name, its attributes, and its children, which are elements or pieces of text."""

    def __init__(self, tag: str, space: str, attrs: dict[str, str], parent: "Element | None", raw):
        self.tag, self.space, self.attrs, self.parent, self.raw = tag, space, attrs, parent, raw
        self.children: list[Element | str] = []
        self.rules: dict[str, tuple[str, bool]] = {}
        self.before = self.after = ""

    def get(self, name: str) -> str | None:
        return self.attrs.get(name)

    def up(self):
        """This element, then every element around it."""
        here = self
        while here is not None:
            yield here
            here = here.parent

    def walk(self):
        """This element, then every element inside it, in order."""
        yield self
        for child in self.children:
            if isinstance(child, Element):
                yield from child.walk()

    @property
    def elements(self) -> list["Element"]:
        return [c for c in self.children if isinstance(c, Element)]

    @property
    def text(self) -> str:
        return "".join(c if isinstance(c, str) else c.text for c in self.children)

    @property
    def start_tag(self) -> str:
        shown = "".join(f' {k}="{v if len(v) < 60 else v[:57] + "..."}"' for k, v in self.attrs.items())
        return f"<{self.tag}{shown}>"


def pixels(value: str, em: float, whole: float | None = None) -> float | None:
    """A CSS length in pixels, or None when it can't be known without drawing the page."""
    m = re.fullmatch(r"([+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?)(px|em|rem|pt|pc|in|cm|mm|q|ch|ex|vw|vh|%)?", value.strip().lower())
    if not m:
        return None
    n, unit = float(m[1]), m[2] or ("px" if float(m[1]) == 0 else "")
    size = {"px": 1, "em": em, "rem": 16, "pt": 4 / 3, "pc": 16, "in": 96, "cm": 96 / 2.54, "mm": 9.6 / 2.54, "q": 2.4 / 2.54, "ch": em / 2, "ex": em / 2, "vw": 12.8, "vh": 7.2, "%": None if whole is None else whole / 100}.get(unit)
    return None if size is None else n * size


class Page:
    under = ""  # a part of every address that the local folder leaves out

    def __init__(self, source: str, path: Path | None = None, root: Path | None = None, kind: str = "html", rendered: bool = False):
        self.path, self.root, self.kind = path, root, kind
        self.notes: list[str] = []
        if kind == "html":
            tree = html5lib.parse(source, treebuilder="etree", namespaceHTMLElements=True)
        else:
            tree = ElementTree.fromstring(source)
        self.html = self._copy(tree, None)
        self.all = list(self.html.walk())
        self.ids: dict[str, Element] = {}
        for e in self.all:
            if e.get("id") and not self.in_template(e):
                self.ids.setdefault(e.get("id"), e)
        self._styles()
        self._computed: dict[tuple[int, str], tuple[str, bool]] = {}
        scripts = [e for e in self.all if e.tag == "script" and e.get("type") in (None, "", "module", "text/javascript", "application/javascript")]
        self.doubt = ""
        self.script_text = " ".join(e.text for e in scripts)
        if not rendered:
            if any(e.tag == "template" and e.get("shadowrootmode") for e in self.all):
                self.doubt = "part of this page is in a shadow tree, which is not read"
            elif WRITES.search(self.script_text):
                self.doubt = "a script on this page changes it, and scripts are not run"
            if any(e.get("src") for e in scripts):
                self.notes.append("This page loads scripts, which were not run. Save the page from a browser after it has loaded, and check that copy with --rendered.")

    @classmethod
    def open(cls, path: Path, root: Path | None = None, rendered: bool = False) -> "Page":
        kind = "html" if path.suffix.lower() in (".html", ".htm", "") else "xml"
        return cls(path.read_text(encoding="utf-8", errors="replace"), path, root, kind, rendered)

    def _copy(self, raw, parent):
        space, _, tag = raw.tag[1:].partition("}") if raw.tag.startswith("{") else ("", "", raw.tag)
        attrs = {}
        for k, v in raw.attrib.items():
            name = k.split("}")[-1]
            attrs["xml:lang" if k.startswith("{http://www.w3.org/XML") and name == "lang" else name] = v
        e = Element(tag, SPACES.get(space, space), attrs, parent, raw)
        if raw.text:
            e.children.append(raw.text)
        for child in raw:
            if isinstance(child.tag, str):
                e.children.append(self._copy(child, e))
            if child.tail:
                e.children.append(child.tail)
        return e

    # Files next to the page

    def file(self, address: str) -> Path | None:
        """The local file an address points to, when there is one."""
        parts = urlparse(address)
        if parts.scheme or parts.netloc or not parts.path or self.path is None:
            return None
        base = self.root if parts.path.startswith("/") else self.path.parent
        if base is None:
            return None
        found = (base / unquote(parts.path).removeprefix(self.under).lstrip("/")).resolve()
        inside = (self.root or self.path.parent).resolve()
        return found if found.is_relative_to(inside) and found.is_file() else None

    # CSS

    def _styles(self) -> None:
        matcher, by_raw, order = cssselect2.Matcher(), {id(e.raw): e for e in self.all}, 0

        def add(rules):
            nonlocal order
            for rule in rules:
                if rule.type == "at-rule" and rule.lower_at_keyword == "media" and rule.content is not None:
                    if self._media(tinycss2.serialize(rule.prelude)):
                        add(tinycss2.parse_rule_list(rule.content, skip_comments=True, skip_whitespace=True))
                elif rule.type == "qualified-rule":
                    try:
                        selectors = cssselect2.compile_selector_list(rule.prelude)
                    except cssselect2.SelectorError:
                        continue
                    found = self._declarations(rule.content)
                    for selector in selectors:
                        matcher.add_selector(selector, (order, found))
                    order += 1

        for e in self.all:
            css = None
            if e.tag == "style" and not self.in_template(e) and self._media(e.get("media") or ""):
                css = e.text
            elif e.tag == "link" and "stylesheet" in (e.get("rel") or "").lower().split():
                file = self.file(e.get("href") or "")
                css = file.read_text(encoding="utf-8", errors="replace") if file else None
                if css is None:
                    self.notes.append(f"The stylesheet {e.get('href')} was not read, so text it hides or shows may be judged wrongly.")
            if css:
                add(tinycss2.parse_stylesheet(css, skip_comments=True, skip_whitespace=True))
        winners: dict[int, dict] = {}
        for wrapper in cssselect2.ElementWrapper.from_html_root(self.html.raw).iter_subtree():
            e = by_raw.get(id(wrapper.etree_element))
            if e is None:
                continue
            best: dict[str, tuple] = {}
            for specificity, n, pseudo, (_, found) in matcher.match(wrapper):
                if pseudo in ("before", "after"):
                    content = next((v for name, v, _ in found if name == "content"), None)
                    if content is not None:
                        setattr(e, pseudo, "".join(re.findall(r'"([^"]*)"|\'([^\']*)\'', content)[0]) if re.search(r"[\"']", content) else "")
                elif pseudo is None:
                    for name, value, important in found:
                        self._take(best, name, value, (important, False, specificity, n), False)
            for i, (name, value, important) in enumerate(self._declarations(tinycss2.parse_component_value_list(e.get("style") or ""))):
                self._take(best, name, value, (important, True, (0, 0, 0), i), important)
            e.rules = {name: (value, own) for name, (_, value, own) in best.items()}

    @staticmethod
    def _take(best, name, value, rank, own) -> None:
        if name not in best or rank >= best[name][0]:
            best[name] = (rank, value, own)

    @staticmethod
    def _declarations(tokens) -> list[tuple[str, str, bool]]:
        out = []
        for d in tinycss2.parse_blocks_contents(tokens, skip_comments=True, skip_whitespace=True):
            if d.type == "declaration":
                value = tinycss2.serialize(d.value).strip()
                if d.lower_name in USED and Page._valid(d.lower_name, value.lower()):
                    out.append((d.lower_name, value if d.lower_name in ("content", "font-family") else value.lower(), d.important))
        return out

    @staticmethod
    def _valid(name: str, value: str) -> bool:
        """A browser skips a declaration it can't read, so the checker must too."""
        if name in ("letter-spacing", "word-spacing", "line-height", "font-size") and value not in ("inherit", "initial", "unset", "revert", "revert-layer", "normal") and value not in FONT_WORDS:
            number = re.fullmatch(r"\+?(\d+\.?\d*|\.\d+)", value)
            if number and (name == "line-height" or float(number[1]) == 0):
                return True
            return pixels(value, 16, 16) is not None or value.startswith(("calc(", "var(", "min(", "max(", "clamp("))
        return bool(value)

    @staticmethod
    def _media(query: str) -> bool:
        """Whether a media query holds on a 1280 by 720 screen. A query it can't read doesn't."""
        def one(q: str) -> bool:
            q = q.strip().lower()
            for part in re.split(r"\s+and\s+", q):
                size = re.fullmatch(r"\((min|max)-width:\s*([\d.]+)(px|em|rem)\)", part)
                if size:
                    width = float(size[2]) * (1 if size[3] == "px" else 16)
                    if (size[1] == "min" and width > 1280) or (size[1] == "max" and width < 1280):
                        return False
                elif part not in ("", "all", "screen", "only screen"):
                    return False
            return True
        return any(one(q) for q in query.split(","))

    def style(self, e: Element, name: str) -> tuple[str, bool]:
        """The value of a property, and whether it comes from an !important declaration in a style attribute."""
        key = (id(e), name)
        if key not in self._computed:
            value, own = e.rules.get(name, ("unset", False))
            if value in ("unset", "revert", "revert-layer"):
                value = "inherit" if name in PASSED_DOWN else "initial"
                if name == "font-size" and name not in e.rules and e.space == "html" and e.tag in HEADING_SIZE:
                    value = f"{HEADING_SIZE[e.tag]}em"
            if value == "inherit":
                value, own = self.style(e.parent, name) if e.parent else (START.get(name, ""), False)
            elif value == "initial":
                value = START.get(name, "")
            if name == "font-size":
                around = float(self.style(e.parent, name)[0][:-2]) if e.parent else 16.0
                size = FONT_WORDS.get(value) or pixels(value, around, around)
                value = f"{around if size is None else size}px"
            elif name in ("letter-spacing", "word-spacing", "line-height") and not re.fullmatch(r"\+?[\d.]+", value):
                size = pixels(value, self.font_size(e), self.font_size(e))
                value = value if size is None else f"{size}px"
            self._computed[key] = value, own
        return self._computed[key]

    def font_size(self, e: Element) -> float:
        return float(self.style(e, "font-size")[0][:-2])

    # Hidden, visible, focusable

    @staticmethod
    def in_template(e: Element) -> bool:
        return any(a.tag == "template" for a in e.up())

    def rendered(self, e: Element) -> bool:
        """Whether the element takes part in the page at all."""
        for a in e.up():
            display = a.rules.get("display", ("", False))[0]
            if display == "none" or (a.tag == "template"):
                return False
            if a.space != "html":
                if a.tag in ("title", "desc", "metadata", "defs", "symbol") and a.space == "svg":
                    return False
                continue
            if not display and (a.tag in NEVER_SHOWN - {"area"} or a.get("hidden") is not None or (a.tag == "dialog" and a.get("open") is None) or (a.tag == "input" and (a.get("type") or "").lower() == "hidden")):
                return False
            around = a.parent
            if around is not None and around.space == "html":
                if around.tag == "details" and around.get("open") is None and self.summary(around) is not a:
                    return False
                if around.tag in ("canvas", "audio", "video", "iframe") or (around.tag == "object" and self.embeds(around)):
                    return False
        return True

    @staticmethod
    def summary(details: Element) -> Element | None:
        return next((c for c in details.elements if c.tag == "summary"), None)

    def embeds(self, e: Element) -> str:
        """What an object element shows: "image", "audio", "video", another kind, or nothing."""
        data = e.get("data") or ""
        ending = urlparse(data).path.rpartition(".")[2].lower()
        kinds = {**dict.fromkeys(("png", "jpg", "jpeg", "gif", "svg", "webp", "avif", "bmp", "ico"), "image"), **dict.fromkeys(("mp3", "wav", "ogg", "m4a", "aac", "flac", "oga"), "audio"), **dict.fromkeys(("mp4", "webm", "ogv", "mov", "m4v"), "video")}
        kind = kinds.get(ending) or (e.get("type") or "").partition("/")[0].lower()
        return kind if data else ""

    def hidden(self, e: Element) -> bool:
        """Hidden from assistive technology: the rules call this programmatically hidden."""
        return not self.rendered(e) or self.style(e, "visibility")[0] != "visible" or any((a.get("aria-hidden") or "").strip().lower() == "true" or a.get("inert") is not None for a in e.up())

    def visible(self, e: Element) -> bool:
        """Whether something of the element could be seen, as far as its styles tell."""
        if not self.rendered(e) or self.style(e, "visibility")[0] != "visible" or self.style(e, "color")[0] in ("transparent", "rgba(0,0,0,0)"):
            return False
        for a in e.up():
            em = self.font_size(a)
            now = lambda name: a.rules.get(name, ("", False))[0]
            if re.fullmatch(r"0*\.?0*%?", now("opacity") or "1"):
                return False
            if now("position") in ("absolute", "fixed"):
                if any((pixels(now(side), em, 1280) or 0) <= -900 for side in ("left", "top", "right")):
                    return False
                if re.search(r"rect\(\s*(0|1px)[^,\s]*[,\s]+(0|1px)", now("clip")):
                    return False
            elif now("position") == "relative" and any((pixels(now(side), em, 1280) or 0) <= -900 for side in ("left", "top")):
                return False
            if (pixels(now("margin-left"), em, 1280) or 0) <= -900 or (pixels(now("text-indent"), em, 1280) or 0) <= -900:
                return False
            if re.search(r"inset\(\s*(50|100)%|circle\(\s*0", now("clip-path")):
                return False
            size = [pixels(now(side), em) for side in ("width", "height")]
            if any(s is not None and s <= 1 for s in size) and now("overflow") in ("hidden", "clip", "scroll", "auto"):
                return False
        if e.tag in ("iframe", "img", "canvas", "svg", "video", "object"):
            sizes = [re.match(r"\s*(\d+\.?\d*)\s*(px)?\s*$", e.get(side) or "") for side in ("width", "height")]
            if any(m and float(m[1]) <= 1 for m in sizes):
                return False
        return True

    def disabled(self, e: Element) -> bool:
        if e.space != "html" or e.tag not in ("button", "input", "select", "textarea", "option", "optgroup", "fieldset"):
            return False
        if e.get("disabled") is not None:
            return True
        inside = e
        for a in list(e.up())[1:]:
            if a.tag == "fieldset" and a.get("disabled") is not None:
                legend = next((c for c in a.elements if c.tag == "legend"), None)
                if legend is None or legend is not inside:
                    return True
            inside = a
        return False

    @staticmethod
    def tabindex(e: Element) -> int | None:
        m = re.match(r"[ \t\n\f\r]*([+-]?\d+)", e.get("tabindex") or "")
        return int(m[1]) if m else None

    def native_focus(self, e: Element) -> bool:
        if e.tag == "a" and e.space in ("html", "svg"):
            return e.get("href") is not None
        if e.space != "html":
            return False
        if e.tag in ("button", "select", "textarea", "iframe", "area") or (e.tag == "input" and (e.get("type") or "").lower() != "hidden"):
            return e.tag != "area" or e.get("href") is not None
        if e.tag in ("audio", "video"):
            return e.get("controls") is not None
        if e.tag == "summary":
            return e.parent is not None and e.parent.tag == "details" and self.summary(e.parent) is e
        return (e.get("contenteditable") or "false").lower() != "false" or e.get("contenteditable") == ""

    def focusable(self, e: Element) -> bool:
        if self.disabled(e) or not self.rendered(e) or self.style(e, "visibility")[0] != "visible" or any(a.get("inert") is not None for a in e.up()):
            return False
        return self.native_focus(e) or self.tabindex(e) is not None

    def tabbable(self, e: Element) -> bool:
        """Whether the Tab key reaches it."""
        n = self.tabindex(e)
        return self.focusable(e) and (n is None or n >= 0)

    # Text

    def shown_text(self, e: Element) -> str:
        """The text a person sees inside an element, with a space where a line or a box ends."""
        def read(x: Element) -> str:
            if not self.rendered(x) or (x.space == "html" and x.tag in ("select", "textarea", "input", "svg")):
                return ""
            if x.tag == "br":
                return " "
            seen, out = self.visible(x), []
            for c in x.children:
                out.append((c if seen else " " if c.strip() else c) if isinstance(c, str) else read(c))
            edge = " " if (x.tag in BLOCK and x.space == "html" and x.rules.get("display", ("block",))[0] != "inline") or re.search(r"block|flex|grid|table", x.rules.get("display", ("",))[0]) else ""
            return edge + "".join(out) + edge
        return re.sub(r"\s+", " ", read(e)).strip()
