#!/usr/bin/env python3
"""carry.py - the planet that the game wrote on the small mod list, carried into a new copy of the full save. No game is needed.

    python3 carry.py <full save.rws> <save of the small list.rws> <new save.rws>

The Map Table works on the 33 mods of the planet, and a save made there loses the people, the faiths and the goods of every other mod. So the game
writes the planet there, and this program takes the game's own bytes of four things into a new copy of the full save: each tile (`tile*` of the
surface layer), the landmarks, the names of the regions, and the names of the settlements. Every other byte of the full save stays. It works out no
tile by itself. Neither save that it reads is written, and a new save that is there already is refused.
The proof of the new save is a load of it and a read of the whole planet (HOW_TO_RUN_A_SITTING.md, "The save of the campaign").
"""
import argparse
import os
import re
import sys
import xml.etree.ElementTree as ET


class CannotCarry(SystemExit):
    pass


def one(pattern, text, what):
    """The span of the one place that `pattern` finds; more or none is refused."""
    hits = [m.span() for m in re.finditer(pattern, text, re.S)]
    if len(hits) != 1:
        raise CannotCarry("%s stands %d times in the save, not once" % (what, len(hits)))
    return hits[0]


def tiles(text):
    """{the name of each array of the surface layer: its span}."""
    a = text.index('<li Class="SurfaceLayer">', text.index("<grid>"))
    b = text.index("<li Class=", a + 1)
    if "<def>Surface</def>" not in text[a:b]:
        raise CannotCarry("the first surface layer of the save is not the planet")
    out = {m.group(1): (a + m.start(), a + m.end()) for m in re.finditer(r"<(tile\w+)>.*?</\1>", text[a:b], re.S)}
    if "tileBiomeDeflate" not in out or "tileMutatorDefsDeflate" not in out:
        raise CannotCarry("the surface layer has no tiles in the form that is known: %s" % sorted(out))
    return out


def block(text, tag):
    """The span of <tag><tag>...</tag></tag>, a keeper of the world and its list."""
    return one(r"<%s>\s*<%s>.*?</%s>(?:(?!<%s>).)*?</%s>" % ((tag,) * 5), text, "<%s>" % tag)


def entries(text):
    """(start, the text) of each outermost <li> of `text`, the items inside it blanked out, so that no field of theirs reads as its own."""
    depth, holes = 0, []
    for m in re.finditer(r"<li(?:\s[^<>]*?)?(/?)>|</li>", text):
        if m.group(0) == "</li>":
            depth -= 1
            if depth == 1:
                holes.append((inner, m.end()))
            elif depth == 0:
                own, end = [], start
                for x, y in holes:
                    own += [text[end:x], " " * (y - x)]
                    end = y
                yield start, "".join(own) + text[end:m.end()]
        elif not m.group(1):
            if depth == 0:
                start, holes = m.start(), []
            elif depth == 1:
                inner = m.start()
            depth += 1


def settlements(text):
    """{ID: (tile, the span of the name)} of each settlement that has a name."""
    a, b = block(text, "worldObjects")
    out = {}
    for at, own in entries(text[a:b]):
        if not re.match(r'<li Class="[\w.]*Settlement">', own):
            continue
        ident = re.search(r"<tile>(.*?)</tile>\s*<ID>(\d+)</ID>", own, re.S)
        name = re.search(r"<nameInt>(.*?)</nameInt>", own, re.S)
        if ident and name:
            out[ident.group(2)] = (ident.group(1), (a + at + name.start(1), a + at + name.end(1)))
    return out


def carry(full, small):
    """The text of the full save with the planet of the small one."""
    line = "\r\n" if "\r\n" in full else "\n"
    take = lambda span: small[span[0]:span[1]].replace("\r\n", "\n").replace("\n", line)
    old, new = tiles(full), tiles(small)
    if set(old) != set(new):
        raise CannotCarry("the two saves hold their tiles in another form: %s" % sorted(set(old) ^ set(new)))
    swaps = [(old[k], take(new[k])) for k in old]
    swaps += [(block(full, k), take(block(small, k))) for k in ("landmarks", "features")]
    number = r"(?<=<nextWorldFeatureID>)\d+"
    swaps.append((one(number, full, "nextWorldFeatureID"), take(one(number, small, "nextWorldFeatureID"))))
    was, now = settlements(full), settlements(small)
    if {i: t for i, (t, _) in was.items()} != {i: t for i, (t, _) in now.items()}:
        raise CannotCarry("the settlements of the two saves are not the same ones on the same tiles: this program carries their names alone")
    swaps += [(was[i][1], take(now[i][1])) for i in was]
    out, end = [], 0
    for (a, b), text in sorted(swaps):
        out += [full[end:a], text]
        end = b
    return "".join(out) + full[end:]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("full", help="the save of the campaign; it is only read")
    ap.add_argument("small", help="the save that the Map Table wrote on the small list; it is only read")
    ap.add_argument("new", help="the new save; one that is there already is refused")
    a = ap.parse_args(argv)
    full, small, new = a.full, a.small, a.new
    texts = []
    for p in (full, small):
        with open(p, encoding="utf-8", newline="") as fh:
            texts.append(fh.read())
    text = carry(*texts)
    ET.fromstring(text.lstrip("\ufeff"))
    with open(new, "x", encoding="utf-8", newline="") as fh:
        fh.write(text)
    print("%s: the planet of %s in %s (%d bytes)" % (new, os.path.basename(small), os.path.basename(full), os.path.getsize(new)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
