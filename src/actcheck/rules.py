"""The 43 checks. Each one follows the text of a W3C ACT rule: what it applies to, and what must be true.

A check yields one finding for every element it applies to. No findings means the rule does not apply.
"""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from importlib.resources import files

from .page import Element, Page, pixels
from .roles import ATTRIBUTES, FIELD_ROLES, GLOBAL, NO_ROLE_INPUTS, ROLES, Reader, is_a
from .tables import headers_of

PASS, FAIL, ASK, NONE = "pass", "fail", "needs a person", "does not apply"
LANGUAGES = frozenset((files("actcheck") / "languages.txt").read_text(encoding="utf-8").split())


@dataclass(frozen=True)
class Finding:
    verdict: str
    what: str
    element: Element | None = None


@dataclass(frozen=True)
class Rule:
    id: str
    title: str
    needs: str  # the WCAG success criterion, when the rule belongs to one
    check: Callable[[Page, Reader], Iterator[Finding]]
    group: str


RULES: dict[str, Rule] = {}


def rule(id: str, title: str, needs: str, group: str):
    def keep(f):
        RULES[id] = Rule(id, title, needs, f, group)
        return f
    return keep


def judge(ok: bool, good: str, bad: str, e: Element | None = None) -> Finding:
    return Finding(PASS if ok else FAIL, good if ok else bad, e)


# Names

def _named(id: str, title: str, needs: str, pick: Callable[[Page, Reader, Element], bool], what: str, unnamed: str = ""):
    """The checks that ask only: does this thing have a name?"""
    def check(page: Page, read: Reader) -> Iterator[Finding]:
        for e in page.all:
            if pick(page, read, e):
                name = read.name(e)
                yield judge(bool(name) and name != unnamed, f'{what} is called "{name[:80]}"', f"{what} has no name, so a screen reader can't say what it is", e)
    rule(id, title, needs, "names")(check)


_named("97a4e1", "Buttons have a name", "4.1.2", lambda p, r, e: r.role(e) == "button" and not (e.tag == "input" and (e.get("type") or "").lower() == "image") and r.exposed(e) and e.tag != "summary", "This button")
_named("e086e5", "Form fields have a name", "4.1.2", lambda p, r, e: (r.role(e) in FIELD_ROLES or (e.tag == "input" and e.space == "html" and r.role(e) is None and (e.get("type") or "").lower() in NO_ROLE_INPUTS)) and r.exposed(e), "This field")
_named("59796f", "Image buttons have a name", "1.1.1", lambda p, r, e: e.tag == "input" and e.space == "html" and (e.get("type") or "").lower() == "image" and r.exposed(e), "This image button", "Submit Query")
_named("c487ae", "Links have a name", "4.1.2", lambda p, r, e: e.space == "html" and is_a(r.role(e), "link") and r.exposed(e), "This link")
_named("7d6734", "SVG images have a name", "1.1.1", lambda p, r, e: e.space == "svg" and r.explicit(e) in ("img", "graphics-document", "graphics-symbol") and r.exposed(e), "This drawing")
_named("8fc3b6", "Embedded images, sound and video have a name", "1.1.1", lambda p, r, e: e.tag == "object" and e.space == "html" and r.explicit(e) is None and p.embeds(e) in ("image", "audio", "video") and r.exposed(e), "This embedded file")
_named("ffd0e9", "Headings have a name", "", lambda p, r, e: e.space == "html" and r.role(e) == "heading" and r.exposed(e), "This heading")
_named("m6b1q3", "Menu items have a name", "4.1.2", lambda p, r, e: e.space == "html" and r.role(e) == "menuitem" and r.exposed(e), "This menu item")
_named("cae760", "Frames have a name", "4.1.2", lambda p, r, e: e.tag == "iframe" and e.space == "html" and r.explicit(e) not in ("none", "presentation") and (p.tabindex(e) or 0) >= 0 and r.exposed(e), "This frame")
_named("2t702h", "Summary buttons have a name", "4.1.2", lambda p, r, e: e.tag == "summary" and e.space == "html" and e.parent.tag == "details" and p.summary(e.parent) is e and r.role(e) is None and r.exposed(e), "This summary")


@rule("23a2a8", "Images have a name or are marked as decoration", "1.1.1", "names")
def images(page, read):
    for e in page.all:
        if e.space == "html" and (e.tag == "img" or read.role(e) in ("img", "image")) and not page.hidden(e):
            name = read.name(e)
            good = f'This image is called "{name[:80]}"' if name else "This image is marked as decoration"
            yield judge(bool(name) or read.role(e) == "none", good, "This image has no text description and isn't marked as decoration", e)


@rule("46ca7f", "Decoration really is hidden from screen readers", "", "names")
def decoration(page, read):
    for e in page.all:
        if read.decorative(e) and not page.in_template(e):
            yield judge(page.hidden(e) or read.role(e) == "none", "This is marked as decoration and skipped", "This is marked as decoration, but its focus or an aria attribute means screen readers still announce it", e)


# ARIA roles and attributes

def _ours(e: Element) -> bool:
    return e.space in ("html", "svg")


@rule("674b10", "Roles exist", "4.1.2", "roles")
def roles_exist(page, read):
    for e in page.all:
        if (e.get("role") or "").strip() and _ours(e) and not page.hidden(e):
            yield judge(read.explicit(e) is not None, f'The role "{read.explicit(e)}" exists', f'No role called "{e.get("role").strip()}" exists', e)


def valid_value(name: str, value: str) -> bool:
    a = ATTRIBUTES[name]
    kind, value = a["kind"], value.strip()
    low = value.lower()
    if kind == "true/false":
        return low in ("true", "false")
    if kind == "true/false/undefined":
        return low in ("true", "false", "undefined")
    if kind == "tristate":
        return low in ("true", "false", "mixed", "undefined")
    if kind == "token":
        return low in a["values"] or low == "undefined" and "undefined" in a["values"]
    if kind == "token list":
        known = {w for v in a["values"] for w in v.split()}
        return bool(low) and set(low.split()) <= known
    if kind == "integer":
        return bool(re.fullmatch(r"[+-]?\d+", value))
    if kind == "number":
        return bool(re.fullmatch(r"[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?", low))
    if kind == "ID reference":
        return len(value.split()) == 1
    return True


@rule("6a7281", "ARIA attributes have valid values", "4.1.2", "roles")
def aria_values(page, read):
    for e in page.all:
        for k, v in e.attrs.items():
            if k in ATTRIBUTES and v != "" and _ours(e):
                yield judge(valid_value(k, v), f'{k}="{v}" is a valid value', f'"{v}" is not a value that {k} accepts', e)


@rule("5f99a7", "ARIA attributes exist", "4.1.2", "roles")
def aria_exists(page, read):
    for e in page.all:
        for k in e.attrs:
            if k.startswith("aria-"):
                yield judge(k in ATTRIBUTES, f"{k} exists", f"No attribute called {k} exists", e)


def _explicit_only(page, read, e) -> bool:
    """A role that was written down, and isn't just the element's own role repeated."""
    return _ours(e) and read.explicit(e) is not None and read.role(e) == read.explicit(e) and read.explicit(e) != read.implicit(e) and read.exposed(e)


NATIVE = {"aria-checked": lambda e: e.tag == "input" and (e.get("type") or "").lower() in ("checkbox", "radio"), "aria-level": lambda e: bool(re.fullmatch(r"h[1-6]", e.tag)), "aria-valuenow": lambda e: e.tag in ("progress", "meter") or (e.tag == "input" and (e.get("type") or "").lower() in ("range", "number"))}


@rule("4e8ab6", "Roles have the states they need", "4.1.2", "roles")
def needed_states(page, read):
    for e in page.all:
        if not _explicit_only(page, read, e):
            continue
        role = read.explicit(e)
        needs = [] if role == "separator" and not page.focusable(e) else ROLES[role]["needs"]
        missing = [n for n in needs if not (e.get(n) or "").strip() and not NATIVE.get(n, lambda _: False)(e)]
        yield judge(not missing, f'The role "{role}" has every state it needs', f'The role "{role}" needs {" and ".join(missing)}', e)


@rule("kb1m8s", "No forbidden ARIA attributes", "4.1.2", "roles")
def forbidden(page, read):
    for e in page.all:
        if not _ours(e) or not read.exposed(e) and read.role(e) != "none" or page.hidden(e):
            continue
        for k in e.attrs:
            if k in GLOBAL:
                role = read.role(e)
                yield judge(k not in ROLES.get(role or "", {"banned": []})["banned"], f"{k} is allowed here", f"{k} is not allowed on an element with the role \"{role}\", and many screen readers ignore it", e)


@rule("5c01ea", "ARIA attributes fit the role", "4.1.2", "roles")
def fits(page, read):
    for e in page.all:
        if not _ours(e) or page.hidden(e) or (e.tag not in ("html", "body") and not read.exposed(e) and read.role(e) != "none"):
            continue
        role = read.role(e)
        for k in e.attrs:
            if k in ATTRIBUTES:
                stand_in = {"password": "textbox", "date": "textbox", "datetime-local": "textbox", "month": "textbox", "time": "textbox", "week": "textbox"}.get((e.get("type") or "").lower()) if e.tag == "input" and role is None else "button" if e.tag == "summary" and role is None else None
                ok = k in GLOBAL or k in ROLES.get(role or stand_in or "", {"props": []})["props"]
                yield judge(ok, f"{k} belongs here", f'{k} means nothing on an element with {"the role " + repr(role) if role else "no role"}', e)


@rule("ff89c9", "Roles sit inside the parent they need", "1.3.1", "roles")
def needs_parent(page, read):
    for e in page.all:
        if _explicit_only(page, read, e) and ROLES[read.explicit(e)]["inside"]:
            wanted, above = ROLES[read.explicit(e)]["inside"], read.parent(e)
            role = read.role(above) if above else None
            yield judge(role in wanted, f'This {read.explicit(e)} is inside a {role}', f'A {read.explicit(e)} must be directly inside a {" or ".join(wanted)}', e)


@rule("bc4a75", "Containers hold only the parts they allow", "1.3.1", "roles")
def holds(page, read):
    for e in page.all:
        role = read.role(e)
        owns = ROLES.get(role or "", {}).get("owns")
        if not owns or not _ours(e) or not read.exposed(e) or any((a.get("aria-busy") or "").lower() == "true" for a in e.up()):
            continue
        wrong, unsure = "", False
        for c in read.owned(e):
            r = read.role(c)
            if r in owns:
                inner = owns[r]
                bad = next((read.role(x) for x in read.owned(c) if inner and read.role(x) not in inner), None)
                wrong = wrong or (f"a {r} with a {bad or 'plain box'} in it" if bad is not None else "")
            elif role in ROLES.get(r or "", {}).get("inside", []):
                continue
            elif r == "separator" and role in ("menu", "menubar", "group"):
                unsure = True  # allowed from ARIA 1.3 on, not in 1.2
            else:
                wrong = wrong or (f"a {r}" if r not in (None, "generic") else "plain content")
        if unsure and not wrong:
            yield Finding(ASK, "This menu has a separator, which newer versions of the standard allow and older ones don't", e)
        else:
            yield judge(not wrong, f"This {role} holds only what it may", f"This {role} holds {wrong}, where only {' or '.join(owns)} is allowed", e)


# Language, title and page settings

def known_language(value: str) -> bool:
    return value.strip().split("-")[0].lower() in LANGUAGES


@rule("b5c3f8", "The page says its language", "3.1.1", "page")
def has_language(page, read):
    if page.kind == "html":
        yield judge(bool((page.html.get("lang") or "").strip()), "The page gives its language", "The page doesn't say what language it is in", page.html)


@rule("bf051a", "The page's language exists", "3.1.1", "page")
def page_language(page, read):
    value = page.html.get("lang") or ""
    if page.kind == "html" and value.strip():
        yield judge(known_language(value), f'"{value}" is a real language code', f'"{value}" is not a language code', page.html)


@rule("de46e4", "Languages of parts of the page exist", "3.1.2", "page")
def part_language(page, read):
    if page.kind != "html":
        return

    def says(e: Element) -> bool:
        """Some text or name that has its language from this element."""
        shown = page.visible(e) or read.exposed(e) or not page.hidden(e)
        if shown and any(isinstance(c, str) and c.strip() for c in e.children) and e.tag not in ("script", "style"):
            return True
        if read.exposed(e) and any((e.get(k) or "").strip() for k in ("alt", "aria-label", "title", "placeholder")):
            return True
        return any(says(c) for c in e.elements if not c.get("lang"))

    for e in page.all:
        if e.space == "html" and e.get("lang") and any(a.tag == "body" for a in e.up()) and says(e):
            yield judge(known_language(e.get("lang")), f'"{e.get("lang")}" is a real language code', f'"{e.get("lang")}" is not a language code', e)


@rule("2779a5", "The page has a title", "2.4.2", "page")
def has_title(page, read):
    if page.html.tag == "html" and page.html.space == "html":
        title = next((e for e in page.all if e.tag == "title" and e.space == "html" and not page.in_template(e)), None)
        yield judge(title is not None and bool(title.text.strip()), f'The page is called "{title.text.strip()[:80] if title else ""}"', "The page has no title", title or page.html)


def _refresh(page) -> tuple[Element, int] | None:
    """The first refresh setting a browser would obey, and its delay in seconds."""
    for e in page.all:
        if e.tag == "meta" and (e.get("http-equiv") or "").strip().lower() == "refresh":
            m = re.match(r"[ \t\n\f\r]*(?:(\d+)|(?=\.))[\d.]*(?=[;, \t\n\f\r]|$)", e.get("content") or "")
            if m and (e.get("content") or "").strip():
                return e, int(m[1] or 0)
    return None


@rule("bc659a", "The page doesn't reload or move on by itself", "2.2.1", "page")
def refresh_limit(page, read):
    found = _refresh(page)
    if found:
        yield judge(found[1] == 0 or found[1] > 72000, "The page moves at once, or after more than 20 hours", f"The page reloads or moves on after {found[1]} seconds, with no way to stop it", found[0])


@rule("bisz58", "The page never reloads after a delay", "2.2.4", "page")
def refresh_never(page, read):
    found = _refresh(page)
    if found:
        yield judge(found[1] == 0, "The page moves at once", f"The page reloads or moves on after {found[1]} seconds", found[0])


@rule("b4f0c3", "People can zoom in", "1.4.4", "page")
def zoom(page, read):
    for e in page.all:
        if e.tag != "meta" or (e.get("name") or "").strip().lower() != "viewport" or e.get("content") is None:
            continue
        found = {k.lower(): v.lower() for k, v in re.findall(r"([^\s,;=]+)\s*=\s*([^\s,;=]*)", e.get("content"))}
        if "user-scalable" not in found and "maximum-scale" not in found:
            continue
        limit = found.get("maximum-scale")
        number = re.match(r"[+-]?(\d+\.?\d*|\.\d+)", limit or "")
        most = None if limit is None or limit in ("device-width", "device-height") else float(number[0]) if number else 1.0 if limit == "yes" else 0.1
        small = most is not None and 0 <= most < 2
        fixed = found.get("user-scalable") in ("no", "0")
        yield judge(not (small or fixed), "The page can be zoomed to twice its size", "The page stops people zooming in", e)


# Text spacing

def _pinned(page, prop: str) -> Iterator[Element]:
    """Elements with visible text whose spacing is fixed by an !important style attribute."""
    for e in page.all:
        if e.space == "html" and page.style(e, prop)[1] and any(isinstance(c, str) and c.strip() for c in e.children) and page.visible(e):
            yield e


def _spacing(id: str, prop: str, least: float, title: str):
    def check(page, read):
        for e in _pinned(page, prop):
            value, size = page.style(e, prop)[0], page.font_size(e)
            amount = 0.0 if value == "normal" else pixels(value, size, size)
            if amount is None:
                yield Finding(ASK, f"The {prop} is worked out by the browser ({value})", e)
            else:
                yield judge(amount >= least * size - 1e-6, f"The fixed {prop} is wide enough", f"The {prop} is fixed at {amount / size:.2f} times the text size, and nobody can widen it to {least}", e)
    rule(id, title, "1.4.12", "spacing")(check)


_spacing("24afc2", "letter-spacing", 0.12, "Letter spacing isn't fixed too tight")
_spacing("9e45ec", "word-spacing", 0.16, "Word spacing isn't fixed too tight")


@rule("78fd32", "Line height isn't fixed too tight", "1.4.12", "spacing")
def line_height(page, read):
    for e in _pinned(page, "line-height"):
        if page.style(e, "white-space")[0] in ("nowrap", "pre"):
            continue
        value, size = page.style(e, "line-height")[0], page.font_size(e)
        number = re.fullmatch(r"\+?([\d.]+)", value)
        height = float(number[1]) * size if number else 1.2 * size if value == "normal" else pixels(value, size, size)
        room = 1264.0
        for a in reversed(list(e.up())):
            for side in ("width", "max-width"):
                limit = pixels(a.rules.get(side, ("", False))[0], page.font_size(a), room)
                room = min(room, limit) if limit is not None else room
        # The width of the text can only be guessed: letters are 0.4 to 0.65 of the text size.
        longest = max((len(line) for line in re.split(r"\n\s*\n", re.sub(r"[ \t]+", " ", page.shown_text(e)))), default=0)
        if longest * 0.65 * size <= room:
            continue
        if height is None:
            yield Finding(ASK, f"The line height is worked out by the browser ({value})", e)
        elif height >= 1.5 * size - 1e-6:
            yield Finding(PASS, "The fixed line height is tall enough", e)
        elif longest * 0.4 * size <= room:
            yield Finding(ASK, "The line height is fixed too tight, if this text takes more than one line", e)
        else:
            yield Finding(FAIL, f"The line height is fixed at {height / size:.2f} times the text size, and nobody can raise it to 1.5", e)


# Forms

NAMES = set("name honorific-prefix given-name additional-name family-name honorific-suffix nickname username new-password current-password one-time-code organization-title organization street-address address-line1 address-line2 address-line3 address-level4 address-level3 address-level2 address-level1 country country-name postal-code cc-name cc-given-name cc-additional-name cc-family-name cc-number cc-exp cc-exp-month cc-exp-year cc-csc cc-type transaction-currency transaction-amount language bday bday-day bday-month bday-year sex url photo".split())
REACH = set("tel tel-country-code tel-national tel-area-code tel-local tel-local-prefix tel-local-suffix tel-extension email impp".split())


def valid_autocomplete(value: str) -> bool:
    words = value.lower().split()
    if words and words[0].startswith("section-"):
        words.pop(0)
    if words and words[0] in ("shipping", "billing"):
        words.pop(0)
    if words and words[-1] == "webauthn" and len(words) > 1:
        words.pop()
    if len(words) == 2 and words[0] in ("home", "work", "mobile", "fax", "pager"):
        return words[1] in REACH
    return len(words) == 1 and words[0] in NAMES | REACH


@rule("73f2c2", "Autofill hints are valid", "1.3.5", "forms")
def autofill(page, read):
    for e in page.all:
        value = (e.get("autocomplete") or "").strip()
        if e.space != "html" or e.tag not in ("input", "select", "textarea") or not value or value.lower() in ("on", "off"):
            continue
        if page.disabled(e) or any((a.get("aria-disabled") or "").lower() == "true" for a in e.up()):
            continue
        if e.tag == "input" and (e.get("type") or "").lower() in ("hidden", "button", "checkbox", "file", "image", "radio", "reset", "submit"):
            continue
        if not page.visible(e) and page.hidden(e):
            continue
        role = read.role(e)
        if not page.tabbable(e) and not (role is None or is_a(role, "widget")):
            continue
        yield judge(valid_autocomplete(value), f'"{value}" is a valid hint', f'"{value}" is not a hint browsers know, so they can\'t fill this field in', e)


# Tables

@rule("a25f45", "Table cells point at real header cells", "1.3.1", "tables")
def header_ids(page, read):
    for e in page.all:
        if e.space != "html" or e.tag not in ("td", "th") or e.get("headers") is None:
            continue
        table = next((a for a in e.up() if a.tag == "table"), None)
        if table is None or not page.visible(table) or not read.exposed(table) or read.role(table) not in ("table", "grid", "treegrid"):
            continue
        cells = [page.ids.get(i) for i in e.get("headers").split()]
        ok = all(c is not None and c.tag in ("td", "th") and c is not e and next((a for a in c.up() if a.tag == "table"), None) is table for c in cells)
        yield judge(ok, "This cell points at header cells of its own table", f'headers="{e.get("headers")}" points at something that isn\'t another cell of this table', e)


@rule("d0f69e", "Table headers have cells", "1.3.1", "tables")
def header_used(page, read):
    known: dict[int, set[int]] = {}
    for e in page.all:
        if e.space != "html" or read.role(e) not in ("columnheader", "rowheader") or not page.visible(e) or not read.exposed(e):
            continue
        table = next((a for a in list(e.up())[1:] if read.role(a) in ("table", "grid", "treegrid")), None)
        if table is None or not read.exposed(table) or read.role(table) == "treegrid":
            continue
        if id(table) not in known:
            found = headers_of(read, table)
            cells = {id(c): c for c in table.walk()}
            known[id(table)] = {id(h) for key, hs in found.items() if is_a(read.role(cells[key]), "cell") and not page.hidden(cells[key]) for h in hs}
        if id(e) not in known[id(table)] and not e.text.strip() and not e.elements:
            yield Finding(ASK, "This header is empty. If it is only a blank corner, an ordinary cell is better", e)
            continue
        yield judge(id(e) in known[id(table)], "This header has cells", "This header has no cells under it or beside it", e)


# Keyboard focus

@rule("6cfa84", "Hidden content can't take focus", "4.1.2", "focus")
def hidden_focus(page, read):
    for e in page.all:
        if (e.get("aria-hidden") or "").strip().lower() != "true":
            continue
        inside = [x for x in e.walk() if page.tabbable(x) and x.tag != "iframe"]
        moves = [x for x in inside if x.get("onfocus") or (x.get("id") and re.search(r"focus", page.script_text) and x.get("id") in page.script_text)]
        if inside and len(moves) == len(inside):
            yield Finding(ASK, "The Tab key reaches something in here that screen readers can't see, but a script may move the focus on", e)
        else:
            yield judge(not inside, "Nothing in here takes focus", f"The Tab key reaches {inside[0].start_tag if inside else ''}, which screen readers can't see", e)


@rule("307n5z", "Nothing to press inside a button", "4.1.2", "focus")
def nested_focus(page, read):
    for e in page.all:
        role = read.role(e)
        if _ours(e) and ROLES.get(role or "", {}).get("flat") and page.rendered(e) and not page.in_template(e):
            inside = [x for x in e.walk() if x is not e and page.tabbable(x)]
            yield judge(not inside, f"Nothing inside this {role} takes focus", f"Inside this {role} is {inside[0].start_tag if inside else ''}, which screen readers don't announce", e)


@rule("akn7bn", "Frames with links or fields can be reached", "2.1.1", "focus")
def frame_focus(page, read):
    for e in page.all:
        if e.tag != "iframe" or e.space != "html" or any(a.get("inert") is not None for a in e.up()) or not page.visible(e):
            continue
        if e.get("srcdoc") is not None:
            inner = Page(e.get("srcdoc"), page.path, page.root)
        elif (file := page.file(e.get("src") or "")) and file.suffix.lower() in (".html", ".htm"):
            inner = Page.open(file, page.root)
        else:
            if e.get("src") and (page.tabindex(e) or 0) < 0:
                yield Finding(ASK, "This frame is out of the Tab order, and its page was not read", e)
            continue
        if any(inner.tabbable(x) and inner.visible(x) for x in inner.all):
            yield judge((page.tabindex(e) or 0) >= 0, "The Tab key can go into this frame", "This frame has things to press, but the Tab key skips it", e)


# Visible labels and names

SHORT = {"st": "street", "ave": "avenue", "rd": "road", "dr": "doctor", "mr": "mister", "vs": "versus", "no": "number", "nr": "number", "tel": "telephone", "info": "information", "max": "maximum", "min": "minimum", "approx": "approximately", "dept": "department", "univ": "university", "blvd": "boulevard", "jan": "january", "feb": "february", "mar": "march", "apr": "april", "jun": "june", "jul": "july", "aug": "august", "sep": "september", "sept": "september", "oct": "october", "nov": "november", "dec": "december", "mon": "monday", "tue": "tuesday", "wed": "wednesday", "thu": "thursday", "fri": "friday", "sat": "saturday", "sun": "sunday", "hr": "hour", "hrs": "hours", "mins": "minutes", "sec": "seconds", "pg": "page", "pp": "pages", "etc": "etcetera", "ca": "california", "ny": "york", "usa": "states", "uk": "kingdom"}


def words(text: str) -> list[str]:
    """The rule's own way to split a label into words."""
    text = unicodedata.normalize("NFKD", re.sub(r"\([^()]*\)", "", text).casefold())
    return "".join(c if unicodedata.category(c)[0] in "LN" else " " for c in text).split()


def contained(label: list[str], name: list[str]) -> bool:
    return any(name[i:i + len(label)] == label for i in range(len(name) - len(label) + 1)) if label else True


def _spelled_otherwise(label: str, name: str) -> bool:
    """A mismatch that comes only from an abbreviation or a hyphen: the rule leaves those out."""
    def squash(t: str) -> str:
        return re.sub(r"[-\u2010-\u2015]\s*", "", t)
    if re.search(r"\w[-\u2010-\u2015]\w", label + " " + name) and contained(words(squash(label)), words(squash(name))):
        return True
    a, b = words(label), words(name)
    for one, other, text in ((a, b, label), (b, a, name)):
        for w in one:
            dotted = re.search(rf"\b{re.escape(w)}\.(?=\s|$)", text, re.I) and not w.isdigit()
            if w not in other and (SHORT.get(w) in other or (dotted and any(o.startswith(w) and o != w for o in other))):
                return True
    return False


@rule("2ee8b8", "The name contains the words people see", "2.5.3", "labels")
def label_in_name(page, read):
    for e in page.all:
        role = read.role(e)
        if not is_a(role, "widget") or not ROLES[role]["from_content"] or not read.exposed(e) or not (e.get("aria-label") is not None or e.get("aria-labelledby") is not None):
            continue
        seen = page.shown_text(e)
        if not seen:
            continue
        name = read.name(e)
        icon = re.search(r"icon|symbol|awesome|dingbat", page.style(e, "font-family")[0], re.I)
        label = [] if icon or seen.strip().lower() in ("x", "\u00d7") else words(seen)
        if not contained(label, words(name)) and _spelled_otherwise(seen, name):
            yield Finding(ASK, f'People see "{seen[:60]}" and the name is "{name[:60]}": an abbreviation or a hyphen may explain the difference', e)
        else:
            yield judge(contained(label, words(name)), f'The name "{name[:60]}" contains what people see', f'People see "{seen[:60]}", but the name is "{name[:60]}", so saying what they see won\'t work with voice control', e)


# Checks that find the right things to look at, and leave the judgement to a person

VAGUE = {"more", "here", "click here", "read more", "learn more", "link", "this", "go", "details", "info", "menu", "untitled", "image", "photo", "picture", "home page", "new page"}


def _look(name: str) -> str:
    return " It is very general." if name.strip().lower().rstrip(".:") in VAGUE or re.fullmatch(r"\S+\.(png|jpe?g|gif|svg|webp)", name.strip().lower()) else ""


@rule("c4a8a4", "The title describes the page", "2.4.2", "meaning")
def title_fits(page, read):
    title = next((e for e in page.all if e.tag == "title" and e.space == "html" and not page.in_template(e)), None)
    if page.kind == "html" and title is not None and title.text.strip():
        yield Finding(ASK, f'Does the title "{title.text.strip()[:80]}" describe this page?{_look(title.text)}', title)


@rule("qt1vmo", "Image descriptions describe the image", "1.1.1", "meaning")
def image_fits(page, read):
    for e in page.all:
        if (e.tag in ("img", "canvas") and e.space == "html" or e.tag == "svg") and page.visible(e) and not page.hidden(e) and read.role(e) != "none":
            name = read.name(e)
            around = [a for a in list(e.up())[1:] if (a.get("aria-label") or "").strip() or read.refs(a, "aria-labelledby")]
            gone = e.tag == "img" and not (e.get("src") or "").strip()
            if name and not around and not gone:
                yield Finding(ASK, f'Does "{name[:80]}" say what this image says?{_look(name)}', e)


@rule("b49b2e", "Headings describe what follows", "2.4.6", "meaning")
def heading_fits(page, read):
    for e in page.all:
        if read.role(e) == "heading" and read.exposed(e) and read.name(e):
            yield Finding(ASK, f'Does the heading "{read.name(e)[:80]}" fit what follows it?', e)


@rule("cc0f0a", "Field labels describe the field", "2.4.6", "meaning")
def label_fits(page, read):
    for e in page.all:
        field = read.role(e) in FIELD_ROLES or (e.tag == "input" and e.space == "html" and read.role(e) is None and (e.get("type") or "").lower() in NO_ROLE_INPUTS)
        if field and page.visible(e):
            for label in read.labels(e) + read.refs(e, "aria-labelledby"):
                if page.visible(label) and page.shown_text(label):
                    yield Finding(ASK, f'Does "{page.shown_text(label)[:80]}" say what to put in this field?{_look(page.shown_text(label))}', e)


def _links(id: str, title: str, needs: str, asks: str):
    def check(page, read):
        for e in page.all:
            if is_a(read.role(e), "link") and read.exposed(e) and read.name(e):
                yield Finding(ASK, f'{asks.format(read.name(e)[:80])}{_look(read.name(e))}', e)
    rule(id, title, needs, "meaning")(check)


_links("aizyf1", "Links make sense alone", "2.4.9", 'Does "{}" say where this link goes, read alone?')
_links("5effbb", "Links make sense in their sentence", "2.4.4", 'Does "{}" say where this link goes, read with the text around it?')


def check(page: Page, only: set[str] | None = None) -> dict[str, tuple[str, list[Finding]]]:
    """Every rule's verdict on the page, with the findings behind it."""
    read, out = Reader(page), {}
    for r in RULES.values():
        if only and r.id not in only:
            continue
        found = list(r.check(page, read))
        kinds = {f.verdict for f in found}
        verdict = FAIL if FAIL in kinds else ASK if ASK in kinds else PASS if found else NONE
        if page.doubt and verdict != ASK:
            found, verdict = [Finding(ASK, f"Not sure ({verdict}): {page.doubt}")] + found, ASK
        out[r.id] = (verdict, found)
    return out
