#!/usr/bin/env python3
"""plan.py: which play comes next. Pure: builds and rows go in, one cell comes out; it reads no game and no clock.

A cell is one play: {"kind", "name", "units", "biome", "days", "key", "why"}.
  alone      one mod's own folders and what they need, on a biome of its own (or on the temperate forest)
  again      the same play a second time, where the first one showed an error that is not in the list without the mod: a fault counts
             only when two plays show it
  without    the same list without that mod's folders, for its tick time and for the messages that are not the mod's
  together   every finished mod on one list, on one of three biomes
  pair       two mods that own one thing (owners.py), the heaviest pair first
  part       a part of the whole list, to find the mods behind a fault that no mod shows alone (delta debugging)
The key holds every folder and tree of the list, so a new build of a mod is a new cell and an old reading stays valid for its version.
A cell whose play ends in a fault of the game, not of a mod, is tried TRIES times and then left; the table keeps each try.
"""
import hashlib

TRIES = 2
SCENARIO = "3"                       # a new number makes every reading old: only for a change that alters what a play measures
PLAIN = "TemperateForest"
TOGETHER = ("RM_Stillsand", "RM_Greentide", "RM_TheRot")      # hot sand, wet growth, the cold dark: far apart in what lives there
PART_LIMIT = 40                      # plays that one fault may cost before it is written down as not found


def key(kind, trees, biome, days, extra=""):
    text = "|".join([SCENARIO, kind, biome, str(days), extra] + sorted("%s@%s" % t for t in trees))
    return "%s-%s" % (kind, hashlib.sha1(text.encode()).hexdigest()[:12])


def cell(kind, name, units, trees, biome, days=10, why="", **more):
    return dict(more, kind=kind, name=name, units=sorted(units), biome=biome, days=days, why=why, key=key(kind, trees, biome, days))


def done(rows):
    """{key: [rows]}"""
    out = {}
    for r in rows:
        out.setdefault(r["key"], []).append(r)
    return out


def whole(r):
    """A reading: the play ran to its end, or the list's own fault let no game start."""
    return r.get("ended") == "whole" or str(r.get("ended")).startswith("NO NEW GAME")


def open_cell(c, by_key):
    """A cell still wants a play when none of its plays was whole and it has tries left. A play that was given back is no try."""
    rs = [r for r in by_key.get(c["key"], []) if not str(r.get("ended")).startswith("GIVEN BACK")]
    return not any(whole(r) for r in rs) and len(rs) < TRIES


def faults(row, kinds=("Error",)):
    """-> {signature: message} of the row's messages that came out of the game and not out of the test's own hands."""
    return {m["sig"]: m for m in row.get("messages") or [] if m["kind"] in kinds and not m.get("ours")}


def loading(m):
    return m.get("days") == ["start"]


def own_faults(plays, without, kinds=("Error",)):
    """-> {signature: message} of the plays of one mod's list, less what the same list shows without the mod."""
    out = {}
    for r in plays:
        if whole(r):
            out.update(faults(r, kinds))
    for r in without:
        for s in faults(r, ("Error", "Warning")):
            out.pop(s, None)
    return out


def proved(a, by):
    """a: one row of `alone` -> [(signature, message, [rows that show it])] of the errors that two plays of this very build show; an
    error of the loading list comes at every start, so one play shows it. Nothing is proved before the list without the mod has played.
    The most harmful first."""
    base = by.get(cell("without", a["name"], [], a["without"], PLAIN, days=3)["key"], [])
    plays = [r for b in a["biomes"] or [PLAIN] for k in ("alone", "again") for r in by.get(cell(k, a["name"], a["units"], a["trees"], b)["key"], [])]
    plays = [r for r in plays if whole(r)]
    out = []
    for s, m in own_faults(plays, base).items() if any(whole(r) for r in base) else ():
        at = [r for r in plays if s in faults(r)]
        if len(at) > 1 or loading(m):
            out.append((s, m, at))
    return sorted(out, key=lambda x: (not any(str(r["ended"]).startswith("NO NEW") for r in x[2]), -max(faults(r)[x[0]]["count"] for r in x[2]), x[0]))


def new_together(rows, trees):
    """-> [(signature, message, biome, row)] of errors in the newest whole list that no play alone or without a mod shows."""
    known, seen = set(), {}
    for r in rows:
        if r["kind"] in ("alone", "again", "without") and whole(r):
            known |= set(faults(r))
    for r in rows:
        if r["kind"] == "together" and whole(r) and r.get("trees") == trees:
            for s, m in faults(r).items():
                if s not in known:
                    seen.setdefault(s, (s, m, r["biome"], r))
    return list(seen.values())


def ddmin_next(units, has):
    """One step of delta debugging. has(set) -> True, False or None (not played yet).
    -> ("play", set) the next set to play, or ("found", set) a set that shows the fault and none of whose halves or rests does."""
    units, n = sorted(units), 2
    while len(units) > 1:
        size = max(1, len(units) // n + (len(units) % n > 0))
        parts = [units[i:i + size] for i in range(0, len(units), size)]
        tries = parts + ([[u for u in units if u not in p] for p in parts] if len(parts) > 2 else [])
        hit = None
        for t in tries:
            h = has(frozenset(t))
            if h is None:
                return "play", frozenset(t)
            if h:
                hit = t
                break
        if hit is not None:
            n = max(2, n - 1) if hit not in parts else 2
            units = sorted(hit)
        elif len(parts) >= len(units):
            break
        else:
            n = min(len(units), n * 2)
    return "found", frozenset(units)


def cells(units, alone, pairs, rows, trees_of, together=TOGETHER):
    """The open cells, the first the next. units: every unit of the whole list. alone: [{"name", "units", "trees", "without", "biomes"}].
    pairs: [(weight, a, b, [what])]. trees_of(units) -> the list's [(folder, tree)] with all that it needs."""
    by, out = done(rows), []

    def add(c):
        if open_cell(c, by):
            out.append(c)
    seen = set()
    for a in alone:
        c = cell("without", a["name"], [], a["without"], PLAIN, days=3, why="the same list without the mod")
        if c["key"] not in seen:
            seen.add(c["key"])
            add(c)
    for a in alone:
        for b in a["biomes"] or [PLAIN]:
            add(cell("alone", a["name"], a["units"], a["trees"], b, why="each mod alone first"))
    for a in alone:
        base = cell("without", a["name"], [], a["without"], PLAIN, days=3)["key"]
        for b in a["biomes"] or [PLAIN]:
            one = cell("alone", a["name"], a["units"], a["trees"], b)["key"]
            if any(not loading(m) for m in own_faults(by.get(one, []), by.get(base, [])).values()):
                add(cell("again", a["name"], a["units"], a["trees"], b, why="an error of the first play: does it come again?"))
    all_trees = sorted("%s@%s" % t for t in trees_of(units))
    for b in together:
        add(cell("together", "all", units, trees_of(units), b, why="all finished mods on one list"))
    for w, a, b, what in pairs:
        add(cell("pair", "%s + %s" % (a, b), [a, b], trees_of([a, b]), PLAIN, days=5, why="both own: %s" % "; ".join(what[:4]), weight=w))
    for sig, m, biome, row in new_together(rows, all_trees):
        state, s = part_state(units, sig, biome, m, by, trees_of)
        if state == "play":
            out.append(part_cell(s, sig, biome, m, trees_of))
    return out


def part_cell(s, sig, biome, m, trees_of):
    c = cell("part", "part of %d mods" % len(s), s, trees_of(s), biome, days=part_days(m), why="which mods make: %s" % sig[:120])
    return dict(c, target=sig)


def part_days(m):
    first = next((d for d in m.get("days") or [] if isinstance(d, int)), None)
    return 10 if first is None or first > 8 else max(2, first + 1)


def part_state(units, sig, biome, m, by, trees_of):
    """-> ("play", set) | ("found", set) | ("gave up", set) for one fault of the whole list."""
    spent = [0]

    def has(s):
        rs = [r for r in by.get(part_cell(s, sig, biome, m, trees_of)["key"], []) if whole(r)]
        spent[0] += len(rs)
        if any(sig in faults(r) for r in rs):
            return True
        return False if rs or not open_cell(part_cell(s, sig, biome, m, trees_of), by) else None
    state, s = ddmin_next(units, has)
    return ("gave up", s) if state == "play" and spent[0] >= PART_LIMIT else (state, s)
