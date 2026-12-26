#!/usr/bin/env python3
"""repoint_slot.py -- point one def's texture element at a picture of ours, by the file's own bytes.

Used by bulk_accept_renders.repoint_text. Three things go together, because a path alone draws our picture wrong:
the path; the graphic class, where the borrowed one needs more pictures than we have (Graphic_MealVariants); and the
tint. Our defs tinted a borrowed picture with <color> (a grey leather at (40,34,30) stood for chitin), and the game
multiplies that over ours too, so the tint goes to white and its alpha stays. No other byte of the file changes.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
import xml.parsers.expat
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

TINT_OF = {"iconPath": "iconColor", "uiIconPath": "uiIconColor", "wornGraphicPath": None}     # everything else: <color>


class Node:
    __slots__ = ("tag", "attrs", "up", "kids", "start", "inner", "end", "text")

    def __init__(self, tag, attrs, up, start):
        self.tag, self.attrs, self.up, self.start = tag, attrs, up, start
        self.kids, self.inner, self.end, self.text = [], None, None, ""

    def child(self, tag):
        return next((k for k in self.kids if k.tag == tag), None)

    def walk(self):
        yield self
        for k in self.kids:
            yield from k.walk()


def tree(data: bytes) -> Node:
    """The elements of an XML file with their byte offsets: `inner` is where the content starts, `end` where the
    closing tag starts."""
    top = Node("", {}, None, 0)
    at = [top]
    p = xml.parsers.expat.ParserCreate()

    def mark():
        if at[-1].inner is None:
            at[-1].inner = p.CurrentByteIndex

    def start(tag, attrs):
        mark()
        n = Node(tag, attrs, at[-1], p.CurrentByteIndex)
        at[-1].kids.append(n)
        at.append(n)

    def end(_tag):
        mark()
        at.pop().end = p.CurrentByteIndex

    def chars(s):
        mark()
        at[-1].text += s
    p.StartElementHandler, p.EndElementHandler, p.CharacterDataHandler = start, end, chars
    p.CommentHandler = lambda _s: mark()
    p.Parse(data, True)
    return top


def white(tint: str) -> str:
    """White with the tint's own alpha: (40, 34, 30, 200) -> (255,255,255,200); 0-to-1 colours stay 0-to-1."""
    nums = re.findall(r"[\d.]+", tint)
    one = "1" if nums and all(float(n) <= 1 for n in nums) else "255"      # the game's own rule, alpha included
    return "(" + ",".join([one] * 3 + nums[3:4]) + ")"


def repoint(data: bytes, defname: str, frm: str, to: str, tags: set, cls: str | None = None,
            inherited_tint: bool = False) -> bytes:
    """`data` with every texture element (`tags`) of def `defname` that says `frm` saying `to`. `cls`: the graphic class
    beside it. `inherited_tint`: a parent def tints it, so white is written into this def."""
    edits = []                                      # (from byte, to byte, new bytes)
    for root in tree(data).kids:
        for d in root.kids:
            dn = d.child("defName")
            if dn is None or dn.text.strip() != defname:
                continue
            for el in d.walk():
                if el.tag not in tags or el.kids or el.text.strip() != frm:
                    continue
                edits.append((el.inner, el.end, to.encode()))
                add, tag = "", TINT_OF.get(el.tag, "color")
                own, tint = el.up.child("graphicClass"), el.up.child(tag) if tag else None
                if cls and own is not None:
                    edits.append((own.inner, own.end, cls.encode()))
                elif cls and el.tag == "texPath":
                    add += f"<graphicClass>{cls}</graphicClass>"
                if tint is not None:
                    edits.append((tint.inner, tint.end, white(tint.text).encode()))
                elif inherited_tint and tag and el.tag != "uiIconPath":
                    add += f"<{tag}>(255,255,255)</{tag}>"
                if add:
                    after = data.index(b">", el.end) + 1
                    edits.append((after, after, add.encode()))
    for a, b, new in sorted(set(edits), reverse=True):
        data = data[:a] + new + data[b:]
    return data


class Parents:
    """What a def inherits: the first ParentName ancestor that says it. The game's own defs are read only when a chain
    of ours leads into them (about 1,500 files on the Windows disk)."""

    def __init__(self, game_defs: Path):
        self.game_defs, self.named, self.read_game = game_defs, {}, False

    def add(self, d):
        if d.get("Name"):
            self.named.setdefault((d.tag, d.get("Name")), d)

    def _game(self):
        self.read_game = True

        def one(f):
            try:
                return list(ET.parse(f).getroot())
            except (ET.ParseError, OSError):
                return []
        files = sorted(self.game_defs.glob("*/Defs/**/*.xml")) if self.game_defs.is_dir() else []
        with ThreadPoolExecutor(12) as ex:          # the wait is the Windows disk, not the processor
            for ds in ex.map(one, files):
                for d in ds:
                    if isinstance(d.tag, str):
                        self.add(d)

    def find(self, d, path: str) -> str | None:
        """The value of `path` in `d` or its nearest ancestor. None: nobody says it, or the game's defs are not here."""
        seen = set()
        while d is not None and id(d) not in seen:
            seen.add(id(d))
            v = (d.findtext(path) or "").strip()
            if v:
                return v
            key = (d.tag, d.get("ParentName"))
            if key[1] and key not in self.named and not self.read_game:
                self._game()
            d = self.named.get(key) if key[1] else None
        return None
