"""Find the line of the file an element came from. The HTML parser doesn't keep it."""
from __future__ import annotations

import re

from .page import Element, Page

TAG = re.compile(r"<!--.*?-->|<(script|style|title|textarea)\b[^>]*>.*?</\1\s*>|<([a-zA-Z][^\s/>]*)", re.S | re.I)


def line_of(page: Page, source: str, e: Element) -> int | None:
    """The line of the element's start tag, or None when the tags can't be matched up."""
    starts = [m.start() for m in TAG.finditer(source) if (m[1] or m[2] or "").lower() == e.tag.lower()]
    alike = [x for x in page.all if x.tag == e.tag]
    if len(starts) != len(alike):
        return None
    return source.count("\n", 0, starts[next(i for i, x in enumerate(alike) if x is e)]) + 1
