#!/usr/bin/env python3
"""The live look sc_wall_lamp_looks shows a judge the whole bar wall_lamp_takes_looks, offline.

Danger guarded: a live judge refused the bar (LOOK-GimmeSomeSlack-live_game-1-35e1af, sealed refusal of 2026-12-10) because what
the scene left standing and what its contract (design/concepts/GimmeSomeSlack/version/judge_look_scenes.json) captured and read
could not decide the bar. There was no Industrial wall lamp at any facing, Scrapper was shown at one facing only, and no read
named the line's look or showed a lamp following its line while another lamp kept the look its Restyle button gave it. A live
judge is then asked to pass a bar on evidence that cannot fail it.

This plays northstar/scene_rows.wall_lamp_looks on the fake game of selftest_gss_look_scenes.py, in the builder's order. Each
earlier state that the contract names is staged as its command does: line_industrial is the scene's phase "stage"; master_off
is the master switch off (live_probes/master_switch_live.py off). Then it checks what the judge gets in each state: the things
inside the contract's capture rects and its thing reads.
  1. every look (Scrapper, Industrial, Modern, Futuristic) at every facing (rotation 0..3): a wall lamp that draws that look's
     wall lamp, inside a capture and a thing read of StyleDef, Rotation and Graphic;
  2. the line's look is read: a thing read of PowerConduit StyleDef over the cord the lamps are hooked to;
  3. a lamp follows its line: an earlier state reads the line and the lamp in the line's old look, and the look reads both in
     the line's new look;
  4. a lamp that was given its own look by its Restyle button (probe clamp), hooked to the same line, keeps it across the
     line's restyle, and both states read it;
  5. master off: every wall lamp the look shows is captured and read in the state master_off, and each one draws the vanilla
     wall lamp there.
Exit 0 PASS, 1 FAIL.

    python3 src/RimMandrake/GimmeSomeSlack/selftest_gss_wall_lamp_judge_look.py
"""
import inspect
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "northstar"))
import scene_rows as S  # noqa: E402
import selftest_gss_look_scenes as T  # noqa: E402

CONTRACT = os.path.join(REPO, "design", "concepts", "GimmeSomeSlack", "version", "judge_look_scenes.json")
SCENE = "sc_wall_lamp_looks"
LOOKS = S.LOOK_NAMES
LOOK_MEMBERS = {"StyleDef", "Rotation", "Graphic"}
VANILLA = "Things/Building/Furniture/WallLamp/WallLamp"


class Fake(T.Fake):
    """The fake game, remembering which lamps took their look from their Restyle button (probe clamp)."""

    def __init__(self):
        super().__init__()
        self.buttoned = set()

    def ap(self, cmd):
        r = super().ap(cmd)
        verb, _, rest = cmd.partition(":")
        if verb == "clamp" and r.get("success"):
            x, z = (int(v) for v in rest.split(":")[0].split(","))
            self.buttoned.add((x, z))
        return r


def inside(cell, rect):
    x, z, w, h = rect
    return x <= cell[0] < x + w and z <= cell[1] < z + h


def snapshot(fake):
    """-> {cell: thing} of the game as it stands, each thing with the art it draws now."""
    return {(t["x"], t["z"]): dict(t, drawn=fake.drawn(t)) for t in fake.things.values()}


def read_rects(contract, names, want_def, want_members):
    """-> the rects of the thing reads among `names` that read `want_def` and every member of `want_members`."""
    out = []
    for n in names:
        tr = (contract.get("thing_reads") or {}).get(n)
        if tr and (tr.get("defName") is None or want_def in tr["defName"]) and want_members <= set(tr.get("members") or ()):
            out.append(contract["captures"][tr["rect"]])
    return out


def shown(cell, contract, captures, reads, want_def, want_members):
    return any(inside(cell, contract["captures"][c]) for c in captures) and \
        any(inside(cell, r) for r in read_rects(contract, reads, want_def, want_members))


def play(contract):
    """-> (states {name: snapshot}, look snapshot, fake): the scene staged in the builder's order."""
    fake, rows, states = Fake(), [], {}
    named = set(contract.get("states") or ())
    phased = "phase" in inspect.signature(S.wall_lamp_looks).parameters
    if "line_industrial" in named and phased:
        S.wall_lamp_looks(fake, T.V, rows, [], phase="stage")
        states["line_industrial"] = snapshot(fake)
        S.wall_lamp_looks(fake, T.V, rows, [], phase="finish")
    else:
        S.wall_lamp_looks(fake, T.V, rows, [])
    if "master_off" in named:
        fake.enabled = False
        states["master_off"] = snapshot(fake)
        fake.enabled = True
    return states, snapshot(fake), fake, rows


def main():
    fails = []
    contract = json.load(open(CONTRACT, encoding="utf-8"))["scenes"][SCENE]
    try:
        sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
        import judge_beside
        judge_beside.check_scene_contract(contract)
    except Exception as exc:   # a malformed contract is refused by the look itself
        fails.append("the committed contract is refused: %s" % exc)
    states, look, fake, rows = play(contract)
    caps, reads = list(contract["captures"]), list(contract.get("state_reads") or ())
    scene_bad = [r["id"] for r in rows if r["class"] != "LOOK" and r["status"] != "PASS"]
    if scene_bad:
        fails.append("the scene's own rows do not PASS on the good fake game: %s" % scene_bad)

    # 1. every look at every facing
    lamps = {c: t for c, t in look.items() if t["def"] == "WallLamp"}
    for lk in LOOKS:
        for rot in range(4):
            hit = [c for c, t in lamps.items() if t["look"] == lk and t["rot"] == rot
                   and t["drawn"] == "RimMandrake/GimmeSomeSlack/Styles/%s/WallLamp" % lk
                   and shown(c, contract, caps, reads, "WallLamp", LOOK_MEMBERS)]
            if not hit:
                fails.append("1. no %s wall lamp at rotation %d is captured and read in the look" % (lk, rot))

    # 2. the line's look is read
    cords = {c: t for c, t in look.items() if t["def"] == "PowerConduit"}
    line_rects = read_rects(contract, reads, "PowerConduit", {"StyleDef"})
    line_cells = [c for c in cords if any(inside(c, r) for r in line_rects)]
    if not line_cells:
        fails.append("2. no thing read of PowerConduit StyleDef covers the cord in the look")
    run = {(m["x"], m["z"]) for m in fake.run_of(cords[line_cells[0]])} if line_cells else set()
    line_now = {look[c]["look"] for c in line_cells if c in run}
    hooked = {c: t for c, t in lamps.items() if fake.hooked(t, [look[m] for m in run])}

    # 3. and 4. a follower and a lamp with its own look from its Restyle button, read before and after the line's restyle
    before_name = next((n for n, part in (contract.get("states") or {}).items()
                        if read_rects(contract, part.get("state_reads") or (), "PowerConduit", {"StyleDef"})), None)
    if before_name is None or before_name not in states:
        fails.append("3. no earlier state reads the line's look before its restyle")
    else:
        part = contract["states"][before_name]
        bcaps, breads = part["captures"], part.get("state_reads") or ()
        before = states[before_name]
        line_before = {before[c]["look"] for c in line_cells if c in before and
                       any(inside(c, r) for r in read_rects(contract, breads, "PowerConduit", {"StyleDef"}))}
        if len(line_before) != 1 or len(line_now) != 1 or line_before == line_now:
            fails.append("3. the line reads %s before and %s in the look: not one restyle of one line" % (sorted(line_before), sorted(line_now)))
        else:
            (old,), (new,) = line_before, line_now
            both = [c for c in hooked if c in before and shown(c, contract, caps, reads, "WallLamp", LOOK_MEMBERS)
                    and shown(c, contract, bcaps, breads, "WallLamp", LOOK_MEMBERS)]
            follow = [c for c in both if before[c]["look"] == old and look[c]["look"] == new and c not in fake.buttoned]
            own = [c for c in both if c in fake.buttoned and before[c]["look"] == look[c]["look"] not in (old, new)]
            if not follow:
                fails.append("3. no wall lamp hooked to the line is read wearing %s with it and then %s with it" % (old, new))
            if not own:
                fails.append("4. no wall lamp on the line, its look given by its Restyle button, is read keeping that look "
                             "across the line's restyle %s -> %s" % (old, new))
            print("line %s -> %s; following lamps %s; own Restyle look kept %s" % (old, new, follow, own))

    # 5. master off: every wall lamp the look shows draws vanilla in the state master_off
    off = (contract.get("states") or {}).get("master_off")
    shown_lamps = [c for c in lamps if shown(c, contract, caps, reads, "WallLamp", LOOK_MEMBERS)]
    if off is None or "master_off" not in states:
        fails.append("5. the contract names no state master_off")
    else:
        unseen = [c for c in shown_lamps if not shown(c, contract, off["captures"], off.get("state_reads") or (), "WallLamp", {"Graphic"})]
        if unseen:
            fails.append("5. wall lamps shown in the look are not captured and read with the master switch off: %s" % unseen)
        notvanilla = [c for c in shown_lamps if states["master_off"][c]["drawn"] != VANILLA]
        if notvanilla:
            fails.append("5. wall lamps not vanilla with the master switch off: %s" % notvanilla)
    print("look: %d wall lamps, %d shown to the judge; states %s" % (len(lamps), len(shown_lamps), sorted(states)))
    for f in fails:
        print("FAIL " + f)
    print("PASS" if not fails else "FAIL")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
