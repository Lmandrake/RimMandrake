#!/usr/bin/env python3
"""provision.py - every staged walk and test scene is provisioned: food and water for its colonists, needs full.

The owner, 2026-12-20 (S20261221T033737Z-981c): "For review walks, it is obvious that you would provide them with all the
food and water they could possibly need unless you are testing hunger and thirst, right? That's just obvious... same for
mode testing scenarios." The danger: a walk whose crew has nothing to drink. WreckedMachines review 005 (WM5-1): FlowWorks
gives every pawn RM_Thirst, the walk's kit held no drink, and by the next morning every Jawa read thirst 0 and one was in
a psychotic break on the owner's showcase. So provisioning is a property of the staging tools, never a step a run must
remember: scene.open runs it as its `provision` phase, walk_stage.py runs it in its staging, and HanSolo's walk hold and
any hand-built walk run `provision.py apply` (this file is in the HanSolo tools snapshot).

    provide(call, days=DAYS, off=None) -> report   top up the current map to `days` of food (and of water when a colonist
                                                  has RM_Thirst) near the colonists, then set Food, RM_Thirst, Rest and Joy
                                                  of every colonist to full. Idempotent: a map that already holds the
                                                  stock gets nothing more. off="<why>" touches nothing (a scene that tests
                                                  hunger, thirst or scarcity); an off with no reason is refused.
    stock(call, days=DAYS) -> report              read only: is the current map provisioned?
    report["state"]: PROVISIONED | SHORT (read, and below the target) | OFF (opted out, with its why) |
                     NO_COLONISTS (nothing to provision) | COULD_NOT_LOOK (a read failed; never read as provisioned)

    python.exe src/RimMandrake/Utils/provision.py apply [--days N] [--off "<why>"] [--json]   on the game of RM_GAME_INSTANCE
    python.exe src/RimMandrake/Utils/provision.py check [--days N] [--json]
    exit: 0 PROVISIONED, OFF or NO_COLONISTS; 1 SHORT; 2 COULD_NOT_LOOK.

`call(tool, **kw) -> dict` is any bridge funnel (scene.Session._call, walk_stage's call, HanSolo's wm.call).
Placement: nearest free cells to the colonists' middle, read from jawa/list_things and jawa/get_terrain_batch (no bridge
tool places "near"; a new companion tool would mark all five games OLD until each relaunched). A building blocks its cell
and the ring around it (list_things gives a building's centre only); items and plants block their own cell; water,
marsh, lava and chasm terrain block. Page: design/specs/2026-12-20-provisioned-by-default/boundary.md.
Selftest: selftest_provision.py.
"""
import json
import re
import sys

MEAL = "MealSurvivalPack"                 # vanilla packaged survival meal: never rots, stack 10, every pawn eats it
WATER = "RM_Bottle_FreshWater"            # FlowWorks: a thirsty pawn drinks a bottle off the map (JobGiver_RM_Drink)
THIRST = "RM_Thirst"                      # the one thirst NeedDef across our mods and the five expansions (2026-12-20)
BOTTLE_STUFF = "Steel"                    # a bottle is made from a material; with none named the game logs an error for each stack
STACK = {MEAL: 10, WATER: 25}             # the defs' stackLimit (vanilla MealSurvivalPack; RM_LiquidBottles_Base.xml)
DAYS = 7                                  # a walk sitting or a review's two-day trial, with room to spare
MEALS_PER_DAY = 2                         # a pawn eats about 1.6 nutrition a day; a survival meal is 0.9
BOTTLES_PER_DAY = 5                       # thirst falls 0.8/day, up to 3x in heat (2.4/day); a 1.5 L bottle gives 0.5
TOP_UP = ("Food", THIRST, "Rest", "Joy")  # the needs set full at the start; the others are the scene's own
BLOCKING_TERRAIN = re.compile(r"(?i)water|marsh|lava|chasm|void")
SEARCH = 12                               # cells from the colonists' middle searched for free cells
APART = 4                                # a stack lies farther than this from every colonist while there is room: a staged row is there to look at
PROVISIONED, SHORT, OFF, NO_COLONISTS, COULD_NOT_LOOK = "PROVISIONED", "SHORT", "OFF", "NO_COLONISTS", "COULD_NOT_LOOK"


class Unread(Exception):
    """A read the answer depends on failed: the state is COULD_NOT_LOOK, never PROVISIONED and never SHORT."""


def targets(colonists, thirst, days=DAYS):
    """-> {def: count} the map should hold for `colonists` pawns for `days` days."""
    out = {MEAL: colonists * days * MEALS_PER_DAY}
    if thirst:
        out[WATER] = colonists * days * BOTTLES_PER_DAY
    return out


def _ok(r, what):
    if not isinstance(r, dict) or r.get("success") is False:
        raise Unread("%s: %s" % (what, (r or {}).get("message") or (r or {}).get("error") or r))
    return r


def colonists(call):
    """-> [{id, x, z, needs: {defName: level pct}}] of the player's living humanlike pawns on the current map."""
    r = _ok(call("jawa/list_pawns", faction="player", limit=500), "jawa/list_pawns")
    if not isinstance(r.get("pawns"), list):
        raise Unread("jawa/list_pawns gave no pawn list")
    out = []
    for p in r["pawns"]:
        if p.get("dead") or p.get("spawned") is False or str(p.get("intelligence") or "Humanlike") != "Humanlike":
            continue
        if p.get("isPlayer") is False or p.get("isMechanoid"):
            continue
        n = _ok(call("jawa/pawn_need", pawn=p["id"], action="list"), "jawa/pawn_need list %s" % p["id"])
        rows = n.get("needs")
        if not isinstance(rows, list):
            raise Unread("jawa/pawn_need list %s gave no needs list" % p["id"])
        needs = {x.get("need"): x.get("pct") for x in rows if isinstance(x, dict)}
        out.append({"id": p["id"], "x": int(p.get("x", -1)), "z": int(p.get("z", -1)), "needs": needs})
    return out


def on_map(call, defs):
    """-> {def: count of that def lying on the current map}."""
    r = _ok(call("jawa/list_things", defName=",".join(defs), limit=2000), "jawa/list_things %s" % ",".join(defs))
    if r.get("isCompleteList") is False or not isinstance(r.get("things"), list):
        raise Unread("jawa/list_things %s gave no complete list" % ",".join(defs))
    have = {d: 0 for d in defs}
    for t in r["things"]:
        d = next((k for k in defs if k.lower() == str(t.get("def")).lower()), None)
        if d:
            have[d] += int(t.get("stackCount") or 1)
    return have


def middle(pawns):
    xs = sorted(p["x"] for p in pawns if p["x"] >= 0)
    zs = sorted(p["z"] for p in pawns if p["z"] >= 0)
    if not xs or not zs:
        raise Unread("no colonist stands on a cell of the map")
    return xs[len(xs) // 2], zs[len(zs) // 2]


def _terrain_cells(ops):
    """'Def:x,z,w,h;...' (get_terrain_batch's run-length ops) -> {(x, z): def}."""
    out = {}
    for part in str(ops or "").replace("\n", ";").split(";"):
        if ":" not in part:
            continue
        d, nums = part.rsplit(":", 1)
        v = [int(n) for n in nums.split(",")]
        x, z, w, h = (v + [1, 1])[:4]
        for dx in range(w):
            for dz in range(h):
                out[(x + dx, z + dz)] = d
    return out


def free_cells(call, at, radius=SEARCH):
    """-> the free cells around `at`, nearest first: on the map, no blocking terrain, no building within one cell, no item,
    plant or other thing on the cell itself."""
    x0, z0 = max(0, at[0] - radius), max(0, at[1] - radius)
    w, h = at[0] + radius + 1 - x0, at[1] + radius + 1 - z0
    rect = "%d,%d,%d,%d" % (x0, z0, w, h)
    terr = _ok(call("jawa/get_terrain_batch", rects=rect), "jawa/get_terrain_batch")
    cells = {c: d for c, d in _terrain_cells(terr.get("ops")).items() if not BLOCKING_TERRAIN.search(d)}
    pad = "%d,%d,%d,%d" % (max(0, x0 - 3), max(0, z0 - 3), w + 6, h + 6)
    kinds = {}
    for group in (None, "HaulableEver", "Plant", "Filth"):
        kw = {"rect": pad, "limit": 5000}
        if group:
            kw["group"] = group
        r = _ok(call("jawa/list_things", **kw), "jawa/list_things %s" % (group or "every thing"))
        if r.get("isCompleteList") is False or not isinstance(r.get("things"), list):
            raise Unread("jawa/list_things %s near %s gave no complete list" % (group or "every thing", at))
        kinds[group] = r["things"]
    soft = {t.get("id") for g in ("HaulableEver", "Plant", "Filth") for t in kinds[g]}
    filth = {t.get("id") for t in kinds["Filth"]}
    blocked = set()
    for t in kinds[None]:
        c = (int(t.get("x", -1)), int(t.get("z", -1)))
        if t.get("id") in filth:
            continue
        if t.get("id") in soft:
            blocked.add(c)
        else:
            blocked.update((c[0] + dx, c[1] + dz) for dx in (-1, 0, 1) for dz in (-1, 0, 1))
    free = [c for c in cells if c not in blocked]
    return sorted(free, key=lambda c: ((c[0] - at[0]) ** 2 + (c[1] - at[1]) ** 2, c))


def places(call, pawns, stacks):
    """-> the free cells near the pawns' middle, best first: those farther than APART from every pawn, nearest first, then the
    rest. It looks wider, up to 3 x SEARCH, until `stacks` such cells are found. A wider look that cannot be read ends the
    search with the cells of the last one."""
    at, best = middle(pawns), []
    for radius in (SEARCH, 2 * SEARCH, 3 * SEARCH):
        try:
            cells = free_cells(call, at, radius)
        except Unread:
            if not best:
                raise
            break
        crowded = {(p["x"] + dx, p["z"] + dz) for p in pawns for dx in range(-APART, APART + 1) for dz in range(-APART, APART + 1)}
        apart = [c for c in cells if c not in crowded]
        best = apart + [c for c in cells if c in crowded]
        if len(apart) >= stacks:
            break
    return best


def plan(short, cells):
    """-> ([(def, x, z, count)], [def whose shortfall found no cell]): one stack per free cell, meals first."""
    ops, left, cells = [], [], list(cells)
    for d in sorted(short, key=lambda k: (k != MEAL, k)):
        n = short[d]
        while n > 0 and cells:
            k = min(n, STACK.get(d, 1))
            x, z = cells.pop(0)
            ops.append((d, x, z, k))
            n -= k
        if n > 0:
            left.append(d)
    return ops, left


def _report(state, **kw):
    kw["state"] = state
    kw.setdefault("did", [])
    return kw


def stock(call, days=DAYS):
    """Read only -> the report of the current map: PROVISIONED, SHORT, NO_COLONISTS or COULD_NOT_LOOK."""
    try:
        pawns = colonists(call)
        if not pawns:
            return _report(NO_COLONISTS, colonists=0)
        thirst = any(THIRST in p["needs"] for p in pawns)
        want = targets(len(pawns), thirst, days)
        have = on_map(call, list(want))
    except Unread as e:
        return _report(COULD_NOT_LOOK, why=str(e))
    short = {d: want[d] - have[d] for d in want if have[d] < want[d]}
    return _report(SHORT if short else PROVISIONED, colonists=len(pawns), thirst=thirst, want=want, have=have, short=short)


def provide(call, days=DAYS, off=None):
    """Top the current map up to `days` days of food and water near its colonists and set their needs full -> report.
    off: why this scene stays unprovisioned (it tests hunger, thirst or scarcity); then nothing is touched."""
    if off is not None:
        if not str(off).strip():
            raise ValueError("provision off needs its reason: the hunger, thirst or scarcity the scene tests")
        return _report(OFF, why=str(off).strip())
    before = stock(call, days)
    if before["state"] in (NO_COLONISTS, COULD_NOT_LOOK):
        return before
    did = []
    try:
        if before["short"]:
            if WATER in before["short"]:
                d = call("jawa/get_def", defName=WATER)
                if not isinstance(d, dict) or d.get("success") is False:
                    raise Unread("a colonist has %s but %s is not a loaded def: %s" % (THIRST, WATER, (d or {}).get("message")))
            pawns = colonists(call)
            ops, left = plan(before["short"], places(call, pawns, sum(-(-n // STACK.get(d, 1)) for d, n in before["short"].items())))
            if ops:
                r = call("jawa/spawn_batch", ops=";".join("%s:%d,%d,%d" % op for op in ops), stuff=BOTTLE_STUFF)
                if not isinstance(r, dict) or r.get("success") is False:
                    did.append("spawn_batch refused: %s" % ((r or {}).get("message") or (r or {}).get("errors") or r))
                else:
                    did.append("spawned %s near %s" % (", ".join("%s x%d" % (d, sum(o[3] for o in ops if o[0] == d))
                                                                 for d in sorted({o[0] for o in ops})), middle(pawns)))
            if left:
                did.append("no free cell near the colonists for the rest of %s" % ", ".join(left))
        for p in colonists(call):
            for need in TOP_UP:
                if need in p["needs"] and (p["needs"][need] is None or p["needs"][need] < 0.999):
                    r = call("jawa/pawn_need", pawn=p["id"], action="need", need=need, level=1.0)
                    if not isinstance(r, dict) or r.get("success") is False:
                        did.append("%s %s not set: %s" % (p["id"], need, (r or {}).get("message") or r))
        low = ["%s %s %s" % (p["id"], need, p["needs"][need]) for p in colonists(call) for need in TOP_UP
               if need in p["needs"] and not (isinstance(p["needs"][need], (int, float)) and p["needs"][need] >= 0.99)]
    except Unread as e:
        return _report(COULD_NOT_LOOK, why=str(e), did=did)
    after = stock(call, days)
    after["did"] = did + after.get("did", [])
    if after["state"] == PROVISIONED:
        after["did"].append("needs %s read back full" % "/".join(TOP_UP) if not low else "needs not full: %s" % ", ".join(low))
        if low:
            after["state"], after["low_needs"] = SHORT, low
    return after


def line(rep):
    """One line a person reads."""
    s = rep["state"]
    if s == OFF:
        return "provision OFF: %s" % rep["why"]
    if s in (COULD_NOT_LOOK,):
        return "provision COULD NOT LOOK: %s" % rep.get("why")
    if s == NO_COLONISTS:
        return "provision: no colonists on the map, nothing to provision"
    have = ", ".join("%s %d/%d" % (d, rep["have"][d], rep["want"][d]) for d in sorted(rep["want"]))
    return "provision %s for %d colonist(s)%s: %s%s" % (s, rep["colonists"], " (thirst)" if rep.get("thirst") else "",
                                                       have, " | " + "; ".join(rep["did"]) if rep.get("did") else "")


def exit_code(rep):
    return {PROVISIONED: 0, OFF: 0, NO_COLONISTS: 0, SHORT: 1}.get(rep["state"], 2)


def main(argv):
    import argparse
    import os
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("verb", choices=("apply", "check"))
    ap.add_argument("--days", type=int, default=DAYS)
    ap.add_argument("--off", default=None, help="apply only: why this staging stays unprovisioned")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import rimbridge_client as rbc
    try:
        host, port, token = rbc.resolve_endpoint()
        B = rbc.RimBridge(host=host, port=port, token=token).connect()
    except Exception as e:  # noqa: BLE001 - no bridge is could-not-look, said by name
        rep = _report(COULD_NOT_LOOK, why="the bridge: %s: %s" % (type(e).__name__, e))
    else:
        def call(tool, **kw):
            return B.call(tool, kw, check=False) or {}
        try:
            rep = provide(call, a.days, a.off) if a.verb == "apply" else stock(call, a.days)
        except ValueError as e:
            print("REFUSED: %s" % e)
            return 3
    print(json.dumps(rep, sort_keys=True) if a.json else line(rep))
    return exit_code(rep)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
