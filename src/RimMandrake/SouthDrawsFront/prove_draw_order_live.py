"""prove_draw_order_live.py -- live proof that of any two objects whose pictures meet, the one whose foot lies further south draws
in front (owner 2026-12-31: "Can we simply set this to true for ALL objects in the game, that south means above always, forever?").

    python3 src/RimMandrake/SouthDrawsFront/prove_draw_order_live.py [--need bigPlant>smallAnimal,item>person]
    python3 src/RimMandrake/SouthDrawsFront/prove_draw_order_live.py --selftest    # offline: the judge goes red on mutants

Needs a started game that loads RimMandrake South Draws Front, with the things to judge in the camera's view. Two
jawa/static_call to RimMandrake.SouthDrawsFront.SouthDrawsFrontPatches: ProbeStart notes from then on where every picture of every
thing goes (as it is given to the graphics card, or written into the map mesh) and makes the map mesh again; Probe then compares
every two things whose pictures meet and whose feet lie a row apart (a walker: most of one). A pair is right when the LOWEST picture of the
southern thing lies over the HIGHEST of the northern one, so a comp's part or a render node cannot hide. Only what the camera
sees is drawn, so a pawn outside the view is not judged; the map mesh is judged whole.
Holds when no pair on the map is wrong and each pair of kinds that --need names was met. Kinds: person, smallAnimal, bigAnimal
(each also ...Lying), corpse, smallPlant, bigPlant, building (printed), movingBuilding (drawn in real time), door, item, chunk,
fire, other; "south>north".
Exit 0 holds, 1 a northern thing draws in front, 2 UNMEASURED (no bridge answer, setting off, a hook missing, a needed pair not
met). The heights are the mod's own record: a picture settles what the eye sees (stage_draw_order_live.py takes them).
Callers hold the bridge lock; this never takes it.
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))

PASS, FAIL, UNMEASURED = 0, 1, 2
RULE = "RimMandrake.SouthDrawsFront.SouthDrawsFrontPatches"
HOOKS = {"pawnRouted": "a pawn's own random height", "printRouted": "the map mesh of things", "realtimeRouted": "Graphics.DrawMesh",
         "picturesRouted": "the pictures of one pawn", "layersRouted": "other mods' map layers",
         "overRouted": "southern things over a pawn under a dark"}


def parse(text):
    """'setting=1;...;pairs=a>b:3/0,...;wrong=A|B|zS|zN|yS|yN|box of S|box of N;...' -> dict, or None when not that shape."""
    if not isinstance(text, str) or "setting=" not in text:
        return None
    out = {"pairs": {}, "named": []}
    try:
        for part in text.strip().split(";"):
            k, v = part.split("=", 1)
            if k == "pairs":
                for one in filter(None, v.split(",")):
                    name, n = one.rsplit(":", 1)
                    right, wrong = n.split("/")
                    out["pairs"][name] = (int(right), int(wrong))
            elif k == "wrong":
                f = v.split("|")
                out["named"].append((f[0], f[1]) + tuple(float(x) for x in f[2:6]) + tuple(f[6:8]))
            else:
                out[k] = v
    except (ValueError, IndexError):
        return None
    return out


def judge(vals, need=()):
    """Pure. vals: parse() result or None; need: the pairs "south>north" that must have been met -> (code, lines)."""
    if vals is None:
        return UNMEASURED, ["UNMEASURED no readable Probe answer"]
    if vals.get("setting") != "1":
        return UNMEASURED, ["UNMEASURED the setting 'Southern things draw in front' is off"]
    for hook, what in HOOKS.items():
        if vals.get(hook) != "1":
            return UNMEASURED, ["UNMEASURED %s: the hook is not installed (%s=%s)" % (what, hook, vals.get(hook))]
    if vals.get("captured") in (None, "none", "0"):
        return UNMEASURED, ["UNMEASURED nothing was noted: ProbeStart did not run on this map, or no frame was drawn since"]
    pairs = vals["pairs"]
    right, wrong = sum(r for r, _ in pairs.values()), sum(w for _, w in pairs.values())
    lines = ["%s things noted; %d pairs whose pictures meet, of %d pairs of kinds: %d right, %d wrong" % (
        vals["captured"], right + wrong, len(pairs), right, wrong)]
    if vals.get("overPlaces", "none") != "none":
        lines.append("under other mods' pictures: " + vals["overPlaces"])
    if str(wrong) != vals.get("wrongs"):
        return UNMEASURED, lines + ["UNMEASURED the answer is not whole: it names %s wrong pairs" % vals.get("wrongs")]
    if vals.get("left"):
        lines.append("left as the README says, under another mod's dark or on its root: " + vals["left"])
    lines.append("met: " + ", ".join("%s %d" % (k, sum(n)) for k, n in sorted(pairs.items())))
    if wrong:
        lines += ["FAIL %s: %d of %d" % (k, w, r + w) for k, (r, w) in sorted(pairs.items()) if w]
        lines += ["  %s (foot %.2f, lowest %.5f) under %s north of it (foot %.2f, highest %.5f)" % (s, zs, ys, n, zn, yn)
                  + (" [%s] [%s]" % tuple(box) if len(box) == 2 else "") for s, n, zs, zn, ys, yn, *box in vals["named"]]
        return FAIL, lines + ["VERDICT FAIL"]
    absent = [k for k in need if k not in pairs]
    if absent or not pairs:
        return UNMEASURED, lines + ["UNMEASURED no two pictures met of: " + (", ".join(absent) or "anything")]
    return PASS, lines + ["VERDICT PASS"]


def read(call, frames_s=1.5):
    """call(method) -> the static call's string. Starts the record, lets the game draw, reads it."""
    started = call("ProbeStart")
    if "started" not in str(started):
        return None
    time.sleep(frames_s)          # wait-for: the frames in which the game draws what is in view
    return parse(str(call("Probe")).strip().strip('"'))


def selftest():
    head = "setting=1;" + "".join("%s=1;" % h for h in HOOKS) + "movedOwned=9;movedLoose=1;captured=12;"
    good = head + "wrongs=0;pairs=bigPlant>smallAnimal:3/0,item>person:1/0"
    bad = head + "wrongs=1;pairs=bigPlant>smallAnimal:2/1;wrong=RM_Shadespire|RM_Watcher|10.00|12.00|6.31000|8.41463"
    steps = [
        ("a good answer holds", judge(parse(good))[0] == PASS),
        ("a needed pair that was met holds", judge(parse(good), ("item>person",))[0] == PASS),
        ("what the README leaves out is told and is not a fault", judge(parse(good.replace("wrongs=0", "left=item>person:2;wrongs=0")))[0] == PASS
         and any("item>person:2" in x for x in judge(parse(good.replace("wrongs=0", "left=item>person:2;wrongs=0")))[1])),
        ("a needed pair that was not met is unmeasured", judge(parse(good), ("person>item",))[0] == UNMEASURED),
        ("one wrong pair fails, and is named", judge(parse(bad))[0] == FAIL and any("RM_Shadespire" in x for x in judge(parse(bad))[1])),
        ("a wrong pair fails even when a needed one is missing", judge(parse(bad), ("person>item",))[0] == FAIL),
        ("a count that disagrees is unmeasured", judge(parse(good.replace("wrongs=0", "wrongs=2")))[0] == UNMEASURED),
        ("no pair at all is unmeasured", judge(parse(head + "wrongs=0;pairs="))[0] == UNMEASURED),
        ("nothing noted is unmeasured", judge(parse(good.replace("captured=12", "captured=none")))[0] == UNMEASURED),
        ("setting off is unmeasured", judge(parse(good.replace("setting=1", "setting=0")))[0] == UNMEASURED),
        ("garbage is unmeasured", judge(parse("nonsense"))[0] == UNMEASURED and judge(None)[0] == UNMEASURED),
    ] + [("a missing hook is unmeasured: " + h, judge(parse(good.replace(h + "=1", h + "=0")))[0] == UNMEASURED) for h in HOOKS]
    for n, ok in steps:
        print(("ok   " if ok else "FAIL ") + n)
    return 0 if all(ok for _, ok in steps) else 1


def main():
    if "--selftest" in sys.argv:
        return selftest()
    need = tuple(sys.argv[sys.argv.index("--need") + 1].split(",")) if "--need" in sys.argv else ()
    from live_def_check import _bridge
    why = []

    def call(method):
        reply, w = _bridge("jawa/static_call", {"type": RULE, "method": method, "args": ""}, 60, read_only_static=True)
        if not isinstance(reply, dict) or not reply.get("success"):
            why.append("%s: %s" % (method, w or repr(reply)))
            return ""
        return reply.get("result")
    vals = read(call)
    if vals is None and why:
        print("UNMEASURED bridge: " + "; ".join(why))
        return UNMEASURED
    code, lines = judge(vals, need)
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
