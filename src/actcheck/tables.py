"""Which header cells belong to which cells: the HTML standard's own steps for tables."""
from __future__ import annotations

from .page import Element


def _number(value: str | None, start: int = 1) -> int:
    digits = (value or "").strip()
    return min(int(digits), 1000) if digits.isascii() and digits.isdigit() else start


def grid(reader, table: Element) -> tuple[dict[tuple[int, int], Element], dict[int, tuple[int, int, int, int]]]:
    """Every slot of the table, and each cell's left, top, width and height."""
    if id(table) not in reader.grids:
        reader.grids[id(table)] = _grid(reader, table)
    return reader.grids[id(table)]


def _grid(reader, table: Element):
    if table.tag == "table":
        ordered = []
        for child in table.elements:
            if child.tag == "tr":
                ordered.append((child, None))
            elif child.tag in ("thead", "tbody", "tfoot"):
                ordered += [(r, child) for r in child.elements if r.tag == "tr"]
        lines = [([c for c in r.elements if c.tag in ("td", "th")], group) for r, group in ordered]
    else:
        lines = [([c for c in r.walk() if reader.role(c) in ("cell", "gridcell", "columnheader", "rowheader")], None) for r in table.walk() if reader.role(r) == "row"]
    slots: dict[tuple[int, int], Element] = {}
    places: dict[int, tuple[int, int, int, int]] = {}
    for y, (cells, group) in enumerate(lines):
        x = 0
        left = next((i for i in range(len(lines) - y) if group is not lines[min(y + i, len(lines) - 1)][1]), len(lines) - y)
        for c in cells:
            while (x, y) in slots:
                x += 1
            wide = max(1, _number(c.get("colspan") or c.get("aria-colspan")))
            tall = _number(c.get("rowspan") or c.get("aria-rowspan"))
            tall = left if tall == 0 else min(tall, max(left, 1))
            places[id(c)] = (x, y, wide, tall)
            for dx in range(wide):
                for dy in range(tall):
                    slots.setdefault((x + dx, y + dy), c)
            x += wide
    return slots, places


def is_header(c: Element) -> bool:
    role = (c.get("role") or "").lower().split()[:1]
    return role[0] in ("columnheader", "rowheader") if role else c.tag == "th"


def _facing(c: Element, slots, places) -> str | None:
    """Whether a header cell heads its column or its row."""
    role = (c.get("role") or "").lower().split()[:1]
    if role and role[0] in ("columnheader", "rowheader"):
        return role[0]
    scope = (c.get("scope") or "").lower()
    if scope in ("col", "colgroup"):
        return "columnheader"
    if scope in ("row", "rowgroup"):
        return "rowheader"
    x, y, wide, tall = places[id(c)]
    if not any(not is_header(o) for (_, oy), o in slots.items() if y <= oy < y + tall):
        return "columnheader"
    if not any(not is_header(o) for (ox, _), o in slots.items() if x <= ox < x + wide):
        return "rowheader"
    return None


def header_direction(reader, table: Element, cell: Element) -> str | None:
    slots, places = grid(reader, table)
    return _facing(cell, slots, places) if id(cell) in places else None


def _scan(cell: Element, slots, places, start: tuple[int, int], step: tuple[int, int]) -> list[Element]:
    x, y = start
    found, block, opaque = [], [], []
    in_block = is_header(cell)
    if in_block:
        block.append(cell)
    while True:
        x, y = x + step[0], y + step[1]
        if x < 0 or y < 0:
            return found
        c = slots.get((x, y))
        if c is None:
            continue
        if is_header(c):
            in_block = True
            block.append(c)
            cx, cy, wide, tall = places[id(c)]
            facing = _facing(c, slots, places)
            if step[0] == 0:
                blocked = any(places[id(o)][0] == cx and places[id(o)][2] == wide for o in opaque) or facing != "columnheader"
            else:
                blocked = any(places[id(o)][1] == cy and places[id(o)][3] == tall for o in opaque) or facing != "rowheader"
            if not blocked:
                found.append(c)
        elif in_block:
            in_block = False
            opaque += block
            block = []


def headers_of(reader, table: Element) -> dict[int, list[Element]]:
    """The header cells of every cell in the table."""
    slots, places = grid(reader, table)
    cells = {id(c): c for c in slots.values()}
    out = {}
    for key, c in cells.items():
        found: list[Element] = []
        if c.get("headers") is not None:
            found = [cells[id(h)] for i in c.get("headers").split() if (h := reader.page.ids.get(i)) is not None and id(h) in cells]
        else:
            x, y, wide, tall = places[key]
            for row in range(y, y + tall):
                found += _scan(c, slots, places, (x, row), (-1, 0))
            for column in range(x, x + wide):
                found += _scan(c, slots, places, (column, y), (0, -1))
            top = {id(h) for h in found}
            for h in cells.values():  # headers for a whole group of rows or columns
                scope = (h.get("scope") or "").lower()
                hx, hy, hw, hh = places[id(h)]
                if id(h) in top or not is_header(h) or scope not in ("rowgroup", "colgroup"):
                    continue
                if scope == "rowgroup" and hx <= x and hy <= y and _group(h) is not None and _group(h) is _group(c):
                    found.append(h)
                if scope == "colgroup" and hx <= x < hx + hw and hy <= y:
                    found.append(h)
        out[key] = [h for h in found if h is not c and h.text.strip() or h is not c and any(True for _ in h.elements)]
    return out


def _group(c: Element) -> Element | None:
    return next((a for a in c.up() if a.tag in ("thead", "tbody", "tfoot")), None)
