#!/usr/bin/env python3
"""people_reach.py — how often a player meets each people and each piece of clothing and weapon of ours, read from the defs.
Used only to ORDER art work (worst and most-met first), never as a spawn-rate claim: a xenotype's reach is the sum of its
weights over every xenotypeChances block of ours (a weight >= 1 counts 1), an apparel's reach is 1 per pawn kind that
requires it plus 3 shared over the pool of each kind whose tags admit it, three times as much for a kind that a faction of
ours fields.

    python3 src/RimMandrake/Utils/art/people_reach.py xenotypes | apparel | weapons     the ranked list
"""
from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from collections import Counter
from functools import lru_cache
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]


class Defs:
    """Parsed defs of src/ with ParentName inheritance."""

    def __init__(self, src: Path = REPO / "src"):
        self.defs, self.parents, self.roots = {}, {}, []
        for x in sorted(src.rglob("*.xml")):
            p = x.as_posix()
            if "/Defs/" not in p and "/Patches/" not in p:
                continue
            try:
                root = ET.parse(x).getroot()
            except (ET.ParseError, OSError):
                continue
            self.roots.append(root)
            if "/Defs/" not in p:
                continue
            for d in root:
                if not isinstance(d.tag, str):
                    continue
                if d.get("Name"):
                    self.parents[(d.tag, d.get("Name"))] = d
                n = (d.findtext("defName") or "").strip()
                if n:
                    self.defs[(d.tag, n)] = (d, x)

    def chain(self, d):
        seen = 0
        while d is not None and seen < 20:      # a ParentName cycle must not hang the walk
            yield d
            d, seen = self.parents.get((d.tag, d.get("ParentName"))), seen + 1

    def first(self, d, path):
        return next((f for e in self.chain(d) if (f := e.find(path)) is not None), None)

    def text(self, d, path) -> str:
        f = self.first(d, path)
        return (f.text or "").strip() if f is not None else ""

    def items(self, d, path) -> list[str]:
        out = []
        for e in self.chain(d):
            f = e.find(path)
            if f is not None:
                out += [li.text.strip() for li in f.findall("li") if li.text]
                if f.get("Inherit", "").lower() == "false":
                    break
        return out

    def of_type(self, tag) -> dict:
        return {n: d for (t, n), (d, _) in self.defs.items() if t == tag}


@lru_cache(maxsize=1)
def defs() -> Defs:
    return Defs()


def xenotypes(D: Defs | None = None) -> Counter:
    out = Counter()
    for root in (D or defs()).roots:
        seen = set()
        for block in root.iter("xenotypeChances"):
            key = ET.tostring(block)
            if key in seen:                     # a match/nomatch patch writes the same block twice
                continue
            seen.add(key)
            for e in block:
                name = (e.findtext("xenotype") or "").strip() if e.tag == "li" else e.tag
                try:
                    w = float((e.findtext("chance") if e.tag == "li" else e.text) or 0)
                except (TypeError, ValueError):
                    continue
                if name:
                    out[name] += min(w, 1.0)
    return out


def fielded_kinds(D: Defs, kinds: dict) -> set:
    return {t.tag for f in D.of_type("FactionDef").values() for e in D.chain(f)
            for g in e.findall("pawnGroupMakers") for t in g.iter() if t.tag in kinds}


def weapons(D: Defs | None = None) -> Counter:
    """Every weapon def (its own weaponTags, or a weapon or gun parent), at 3 shared over the pool of each kind."""
    D = D or defs()
    kinds = D.of_type("PawnKindDef")
    tags = {}
    for n, d in D.of_type("ThingDef").items():
        t = set(D.items(d, "weaponTags"))
        if t or any(w in (e.get("ParentName") or "") for e in D.chain(d) for w in ("Weapon", "Gun")):
            tags[n] = t
    fielded, out = fielded_kinds(D, kinds), Counter({n: 0 for n in tags})
    for k, d in kinds.items():
        want = set(D.items(d, "weaponTags"))
        pool = [n for n, t in tags.items() if t & want]
        for n in pool:
            out[n] += 3 * (3 if k in fielded else 1) / len(pool)
    return out


def apparel(D: Defs | None = None) -> Counter:
    D = D or defs()
    kinds = D.of_type("PawnKindDef")
    worn = {n: set(D.items(d, "apparel/tags")) for n, d in D.of_type("ThingDef").items()
            if D.first(d, "apparel") is not None}
    fielded, out = fielded_kinds(D, kinds), Counter({n: 0 for n in worn})
    for k, d in kinds.items():
        w = 3 if k in fielded else 1
        for a in D.items(d, "apparelRequired"):
            if a in worn:
                out[a] += w
        tags = set(D.items(d, "apparelTags"))
        pool = [a for a, t in worn.items() if t & tags]
        for a in pool:
            out[a] += 3 * w / len(pool)
    return out


if __name__ == "__main__":
    fn = {"xenotypes": xenotypes, "apparel": apparel, "weapons": weapons}.get(sys.argv[1] if len(sys.argv) == 2 else "")
    if not fn:
        sys.exit(__doc__)
    for name, w in fn().most_common():
        print(f"{w:8.2f} {name}")
