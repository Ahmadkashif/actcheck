"""Roles and names: what a screen reader is told an element is, and what it is called.

The role tables come from the WAI-ARIA 1.2 standard. Names follow the main steps of W3C's
"Accessible Name and Description Computation", without the rare cases.
"""
from __future__ import annotations

import json
import re
from importlib.resources import files

from .page import BLOCK, Element, Page

ARIA = json.loads((files("actcheck") / "aria.json").read_text(encoding="utf-8"))
ROLES: dict[str, dict] = ARIA["roles"]
ATTRIBUTES: dict[str, dict] = ARIA["attributes"]


def _more(name: str, parent: str, **changes) -> None:
    ROLES[name] = {**ROLES[parent], "parents": [parent], "abstract": False, "owns": {}, "needs": [], "inside": [], **changes}


# From W3C's Digital Publishing and Graphics modules, and the draft of WAI-ARIA 1.3.
for _n in "abstract acknowledgments afterword appendix bibliography chapter conclusion credits endnotes epilogue errata foreword glossary index introduction pagelist part preface prologue toc".split():
    _more(f"doc-{_n}", "region" if _n not in ("index", "pagelist", "toc") else "navigation")
for _n in "colophon credit dedication epigraph example footnote pullquote qna tip notice pageheader pagefooter".split():
    _more(f"doc-{_n}", "section")
for _n in "backlink biblioref glossref noteref".split():
    _more(f"doc-{_n}", "link")
_more("doc-cover", "img")
_more("doc-pagebreak", "separator")
_more("doc-subtitle", "sectionhead")
_more("doc-biblioentry", "listitem")
_more("doc-endnote", "listitem")
_more("graphics-document", "document")
_more("graphics-object", "group")
_more("graphics-symbol", "img")
_more("image", "img")
for _n in "suggestion comment mark sectionheader sectionfooter".split():
    _more(_n, "section")
for _n, _g in {"aria-description": True, "aria-braillelabel": True, "aria-brailleroledescription": True, "aria-colindextext": False, "aria-rowindextext": False}.items():
    ATTRIBUTES.setdefault(_n, {"kind": "string", "values": [], "global": _g})
for _r in ROLES.values():
    if "aria-label" in _r["banned"]:
        _r["banned"].append("aria-braillelabel")
    if "aria-roledescription" in _r["banned"]:
        _r["banned"].append("aria-brailleroledescription")
    if "aria-colindex" in _r["props"]:
        _r["props"] += ["aria-colindextext", "aria-rowindextext"]

GLOBAL = {name for name, a in ATTRIBUTES.items() if a["global"]}
EMPTY_ROLES = ("none", "presentation")
INPUTS = {"button": "button", "submit": "button", "reset": "button", "image": "button", "checkbox": "checkbox", "radio": "radio", "range": "slider", "number": "spinbutton", "search": "searchbox"}
NO_ROLE_INPUTS = ("color", "date", "datetime-local", "file", "month", "password", "time", "week")
PLAIN = {"article": "article", "aside": "complementary", "blockquote": "blockquote", "button": "button", "caption": "caption", "code": "code", "datalist": "listbox", "del": "deletion", "details": "group", "dialog": "dialog", "dfn": "term", "em": "emphasis", "fieldset": "group", "figure": "figure", "hr": "separator", "html": "document", "ins": "insertion", "main": "main", "math": "math", "menu": "list", "meter": "meter", "nav": "navigation", "ol": "list", "optgroup": "group", "option": "option", "output": "status", "p": "paragraph", "progress": "progressbar", "search": "search", "strong": "strong", "sub": "subscript", "sup": "superscript", "table": "table", "tbody": "rowgroup", "textarea": "textbox", "tfoot": "rowgroup", "thead": "rowgroup", "time": "time", "tr": "row", "ul": "list", **{f"h{i}": "heading" for i in range(1, 7)}}
FIELDS = ("button", "input", "meter", "output", "progress", "select", "textarea")
FIELD_ROLES = {"checkbox", "combobox", "listbox", "menuitemcheckbox", "menuitemradio", "radio", "searchbox", "slider", "spinbutton", "switch", "textbox"}


def is_a(role: str | None, kind: str) -> bool:
    """Whether a role is this role or is based on it."""
    return bool(role) and (role == kind or any(is_a(p, kind) for p in ROLES.get(role, {}).get("parents", []) if p != role))


class Reader:
    """Roles and names on one page."""

    def __init__(self, page: Page):
        self.page = page
        self._roles: dict[int, str | None] = {}
        self._labels: dict[int, list[Element]] = {}
        for label in page.all:
            if label.tag == "label" and label.space == "html" and not page.in_template(label):
                if label.get("for") is not None:
                    field = page.ids.get(label.get("for"))
                else:
                    field = next((x for x in label.walk() if x.space == "html" and x.tag in FIELDS and (x.get("type") or "").lower() != "hidden"), None)
                if field is not None:
                    self._labels.setdefault(id(field), []).append(label)
        self._owners = {}
        for o in page.all:
            for i in (o.get("aria-owns") or "").split():
                if page.ids.get(i) not in (None, o) and not page.hidden(o):
                    self._owners.setdefault(i, o)
        self.grids: dict[int, tuple] = {}

    # Roles

    def explicit(self, e: Element) -> str | None:
        """The first role in the role attribute that exists and isn't abstract."""
        return next((r for r in (e.get("role") or "").lower().split() if r in ROLES and not ROLES[r]["abstract"]), None)

    def role(self, e: Element) -> str | None:
        if id(e) not in self._roles:
            self._roles[id(e)] = None
            self._roles[id(e)] = self._role(e)
        return self._roles[id(e)]

    def _role(self, e: Element) -> str | None:
        given, own = self.explicit(e), self.implicit(e)
        if given in EMPTY_ROLES or (given is None and own == "none"):
            if self.must_show(e):
                return "img" if own == "none" else own
            return "none"
        return given or own

    def must_show(self, e: Element) -> bool:
        """An element that can take focus, or has a global aria attribute, can't be marked as decoration."""
        return self.page.focusable(e) or any(k in GLOBAL and v.strip() and k != "aria-hidden" for k, v in e.attrs.items())

    def implicit(self, e: Element) -> str | None:
        """The role the HTML element has by itself."""
        t, around = e.tag, e.parent
        if e.space == "svg":
            if t == "a":
                return "link" if e.get("href") is not None else "group"
            return {"svg": "graphics-document", "image": "img", "text": "group"}.get(t)
        if e.space != "html":
            return "math" if t == "math" else None
        if t in ("a", "area"):
            return "link" if e.get("href") is not None else "generic"
        if t == "img":
            return "none" if e.get("alt") == "" else "img"
        if t == "input":
            kind = (e.get("type") or "text").lower()
            if kind in NO_ROLE_INPUTS or kind == "hidden":
                return None
            role = INPUTS.get(kind, "textbox")
            return "combobox" if e.get("list") in self.page.ids and role in ("textbox", "searchbox") else role
        if t == "select":
            size = re.match(r"\d+", e.get("size") or "")
            return "listbox" if e.get("multiple") is not None or (size and int(size[0]) > 1) else "combobox"
        if t == "li":
            inside = around is not None and around.tag in ("ul", "ol", "menu")
            return "listitem" if inside and (self.role(around) or "") in ("list", "directory") else "generic"
        if t in ("thead", "tbody", "tfoot", "tr", "td", "th"):
            table = next((a for a in e.up() if a.tag == "table"), None)
            kind = self.role(table) if table else None
            if kind not in ("table", "grid", "treegrid"):
                return "generic"
            if t in ("td", "th"):
                scope = (e.get("scope") or "").lower()
                if t == "td":
                    return "cell" if kind == "table" else "gridcell"
                if scope in ("row", "rowgroup"):
                    return "rowheader"
                if scope in ("col", "colgroup"):
                    return "columnheader"
                from .tables import header_direction
                return header_direction(self, table, e) or ("cell" if kind == "table" else "gridcell")
        if t in ("header", "footer"):
            inside = any(a.tag in ("article", "aside", "main", "nav", "section") for a in list(e.up())[1:])
            return "generic" if inside else {"header": "banner", "footer": "contentinfo"}[t]
        if t in ("section", "form"):
            named = any((e.get(k) or "").strip() for k in ("aria-label", "aria-labelledby", "title"))
            return ("region" if t == "section" else "form") if named else "generic"
        if t == "summary":
            return None
        if t in PLAIN:
            return PLAIN[t]
        return "generic" if t in ("div", "span", "b", "i", "u", "small", "body", "bdi", "bdo", "data", "pre", "q", "samp", "hgroup", "address") else None

    def exposed(self, e: Element) -> bool:
        """Whether a screen reader can reach the element."""
        if self.page.hidden(e) or e.tag in ("html", "body") and e.space == "html":
            return False
        for a in list(e.up())[1:]:
            if ROLES.get(self.role(a) or "", {}).get("flat") and not self.page.focusable(e):
                return False
        return self.role(e) != "none"

    def decorative(self, e: Element) -> bool:
        """Marked as decoration by its author, which can still go wrong."""
        return self.explicit(e) in EMPTY_ROLES or (e.tag == "img" and e.space == "html" and e.get("alt") == "" and self.explicit(e) is None)

    # Names

    def refs(self, e: Element, name: str) -> list[Element]:
        return [self.page.ids[i] for i in (e.get(name) or "").split() if i in self.page.ids]

    def labels(self, e: Element) -> list[Element]:
        """The label elements of a form field."""
        return self._labels.get(id(e), []) if e.space == "html" and e.tag in FIELDS else []

    def name(self, e: Element) -> str:
        """What a screen reader calls the element. Empty when nothing names it."""
        return re.sub(r"\s+", " ", self._name(e, set(), "top")).strip()

    def _name(self, e: Element, seen: set[int], how: str) -> str:
        """`how` is top, ref (named by aria-labelledby), label, or inside (part of another name)."""
        page = self.page
        if id(e) in seen:
            return ""
        if how == "inside" and page.hidden(e):
            return ""
        role = self.role(e)
        if how != "ref" and not (how == "inside" and "ref" in seen):
            named = [self._name(r, {id(e), "ref"}, "ref") for r in self.refs(e, "aria-labelledby")]
            if " ".join(named).strip():
                return " ".join(named)
        seen = seen | {id(e)}
        if how in ("inside",) and role in ("textbox", "searchbox"):
            return e.text if e.tag != "input" else (e.get("value") or "")
        if how == "inside" and role in ("combobox", "listbox") and e.tag == "select":
            options = [x for x in e.walk() if x.tag == "option"]
            return " ".join(o.text for o in ([o for o in options if o.get("selected") is not None] or options[:1]))
        if how == "inside" and role in ("slider", "spinbutton"):
            return e.get("aria-valuetext") or e.get("aria-valuenow") or e.get("value") or ""
        if (e.get("aria-label") or "").strip():
            return e.get("aria-label")
        if self.explicit(e) not in EMPTY_ROLES or role != "none":
            native = self._native(e, seen, how)
            if native is not None and native.strip():
                return native
        takes = ROLES.get(role or "", {}).get("from_content") or how in ("ref", "label") or (how == "inside" and e.tag not in ("iframe", "video", "audio", "object", "canvas")) or (e.space == "html" and e.tag == "summary")
        if takes and not (e.space == "html" and e.tag in ("input", "select", "textarea", "img", "iframe")):
            inside = self._inside(e, seen, how)
            if inside.strip():
                return inside
        return e.get("title") or (e.get("placeholder") if e.tag in ("input", "textarea") else None) or ""

    def _inside(self, e: Element, seen: set[int], how: str) -> str:
        parts = [e.before]
        in_hidden = how == "ref" and self.page.hidden(e)
        for c in e.children:
            if isinstance(c, str):
                parts.append(c)
                continue
            if in_hidden:
                text = c.get("aria-label") or c.get("alt") or (self._inside(c, seen, "ref") if c.tag not in ("script", "style", "template") else "")
            else:
                text = self._name(c, seen, "inside")
            block = c.space == "html" and (c.tag in BLOCK or c.tag in ("br", "input", "select", "textarea", "button", "img")) or re.search(r"block|flex|grid|table", c.rules.get("display", ("",))[0])
            parts.append(f" {text} " if block else text)
        return "".join(parts + [e.after])

    def _native(self, e: Element, seen: set[int], how: str) -> str | None:
        t = e.tag
        if e.space == "svg":
            title = next((c.text for c in e.elements if c.tag == "title"), "")
            return title or (e.get("title") if t == "a" else None)
        if e.space != "html":
            return None
        kind = (e.get("type") or "").lower() if t == "input" else ""
        if how in ("top", "ref", "inside"):
            labels = " ".join(self._name(x, seen, "label") for x in self.labels(e))
            if labels.strip():
                return labels
        if t == "input" and kind in ("button", "submit", "reset"):
            return e.get("value") or {"submit": "Submit", "reset": "Reset"}.get(kind, "") if e.get("value") is None else e.get("value")
        if t == "input" and kind == "image":
            return e.get("alt") or e.get("title") or "Submit Query"
        if t in ("img", "area"):
            return e.get("alt")
        part = {"fieldset": "legend", "table": "caption", "figure": "figcaption"}.get(t)
        if part:
            first = next((c for c in e.elements if c.tag == part), None)
            return self._name(first, seen, "label") if first is not None else None
        if t == "optgroup":
            return e.get("label")
        return None

    def parent(self, e: Element) -> Element | None:
        """The element above it in the tree a screen reader walks."""
        if e.get("id"):
            owner = self._owners.get(e.get("id"))
            if owner is not None and self.page.ids.get(e.get("id")) is e:
                return owner
        for a in list(e.up())[1:]:
            if not self.skipped(a):
                return a
        return None

    def skipped(self, e: Element) -> bool:
        """A plain box with nothing to say has no place in that tree."""
        role = self.role(e)
        if role == "none":
            return True
        return role in ("generic", None) and not any(k in GLOBAL for k in e.attrs) and not self.page.focusable(e)

    def owned(self, e: Element) -> list[Element]:
        """The elements directly below it in that tree. A plain box holding text counts as itself."""
        def below(x: Element) -> list[Element]:
            out = []
            for c in x.elements:
                if self.page.hidden(c) or c.get("id") in self._owners:
                    continue
                if self.skipped(c):
                    inner = below(c)
                    text = any(isinstance(t, str) and t.strip() for t in c.children)
                    out += [c] if text and self.role(c) != "none" else inner
                else:
                    out.append(c)
            return out
        return below(e) + [r for r in self.refs(e, "aria-owns") if not self.page.hidden(r)]
