"""prove_draw_order_live.py -- live proof that the more southern of two overlapping large things draws in front (owner 2026-10-16,
2026-11-08, 2026-12-22: "for all plants and animals in our entire game with size > 1").

    python3 src/RimMandrake/SouthDrawsFront/prove_draw_order_live.py [--need pair,plants,mixed]
    python3 src/RimMandrake/SouthDrawsFront/prove_draw_order_live.py --selftest    # offline: the judge goes red on mutants

Needs a started game that loads RimMandrake South Draws Front, with overlapping large things in the camera's view, drawn at
least once. One read-only jawa/static_call to RimMandrake.SouthDrawsFront.SouthDrawsFrontPatches.Probe, which returns for every
overlapping pair both depths (z) and the altitudes the game drew or printed them at (larger y = in front):
  pair    two large animals, standing, lying or dead      plants  two large plants      mixed   a large plant and a large animal
Holds when in every pair the southern one's y is larger, and each kind that --need names (default: all three) has a pair.
For animals vanilla's SeededYOffset is returned too: a pair that vanilla would have drawn the wrong way round is counted.
Exit 0 holds, 1 a northern thing draws in front, 2 UNMEASURED (no bridge answer, setting off, a hook missing, a needed kind with
no pair). Callers hold the bridge lock; this never takes it.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))

PASS, FAIL, UNMEASURED = 0, 1, 2
KINDS = ("pair", "plants", "mixed")


def parse(text):
    """'setting=1;pawnRouted=1;printRouted=1;big=2;pair=A|B|zS|zN|yS|yN|sS|sN' -> dict, or None when not that shape."""
    if not isinstance(text, str) or "setting=" not in text:
        return None
    out = {"pairs": []}
    try:
        for part in text.strip().split(";"):
            k, v = part.split("=", 1)
            if k in KINDS:
                f = v.split("|")
                out["pairs"].append({"kind": k, "south": f[0], "north": f[1], "zS": float(f[2]), "zN": float(f[3]),
                                     "yS": float(f[4]), "yN": float(f[5]), "seedS": float(f[6]), "seedN": float(f[7])})
            else:
                out[k] = v
    except (ValueError, IndexError):
        return None
    return out


def judge(vals, need=("pair",)):
    """Pure. vals: parse() result or None; need: the kinds that must have a pair -> (code, lines)."""
    if vals is None:
        return UNMEASURED, ["UNMEASURED no readable Probe answer"]
    if vals.get("setting") != "1":
        return UNMEASURED, ["UNMEASURED the setting 'Southern things draw in front' is off"]
    if vals.get("pawnRouted") != "1":
        return UNMEASURED, ["UNMEASURED Pawn_DrawTracker.DrawPos was not patched (see the log line '[RimMandrake South Draws Front]')"]
    for hook, what in (("printRouted", "the plant printer"), ("animalsRouted", "lying and dead animals"), ("plantsOverRouted", "plants over animals")):
        if vals.get(hook) != "1":
            return UNMEASURED, ["UNMEASURED %s: the hook is not installed (%s=%s)" % (what, hook, vals.get(hook))]
    if vals.get("map") == "none":
        return UNMEASURED, ["UNMEASURED no current map"]
    pairs = vals["pairs"]
    absent = [k for k in need if not any(p["kind"] == k for p in pairs)]
    if absent:
        return UNMEASURED, ["UNMEASURED no overlapping %s in view (large animals on the map %s, large plants in view %s)" % (
            " and no ".join(absent), vals.get("big"), vals.get("plantsInView"))]
    out, fails, flipped = [], [], 0
    for p in pairs:
        if p["zS"] >= p["zN"]:
            return UNMEASURED, out + ["UNMEASURED the probe returned a pair out of order: %r" % p]
        if p["kind"] == "pair" and p["seedN"] > p["seedS"]:
            flipped += 1
        line = p["kind"] + ": %s (z %.2f, y %.5f) vs %s north (z %.2f, y %.5f)" % (p["south"], p["zS"], p["yS"], p["north"], p["zN"], p["yN"])
        if p["yS"] > p["yN"]:
            out.append("ok " + line)
        else:
            fails.append("FAIL " + line + ": the northern one draws in front")
    out.append("pairs: %s" % ", ".join("%s %d" % (k, sum(p["kind"] == k for p in pairs)) for k in KINDS))
    out.append("%d of the animal pairs would have drawn north-in-front under vanilla's seed" % flipped)
    code = FAIL if fails else PASS
    return code, out + fails + [{PASS: "VERDICT PASS", FAIL: "VERDICT FAIL"}[code]]


def selftest():
    head = "setting=1;pawnRouted=1;printRouted=1;animalsRouted=1;plantsOverRouted=1;big=2;plantsInView=2"
    good = head + ";pair=Mare|Mare|10.500|11.500|8.70000|8.69880|-0.02|0.03"
    steps = [
        ("good answer holds", judge(parse(good))[0] == PASS),
        ("north in front fails", judge(parse(head + ";pair=Mare|Mare|10.5|11.5|8.69|8.70|0|0"))[0] == FAIL),
        ("equal y fails", judge(parse(head + ";pair=Mare|Mare|10.5|11.5|8.7|8.7|0|0"))[0] == FAIL),
        ("setting off is unmeasured", judge(parse(good.replace("setting=1", "setting=0")))[0] == UNMEASURED),
        ("unpatched is unmeasured", judge(parse(good.replace("pawnRouted=1", "pawnRouted=0")))[0] == UNMEASURED),
        ("no pair is unmeasured", judge(parse(head))[0] == UNMEASURED),
        ("a pair out of order is unmeasured", judge(parse(head + ";pair=A|B|12|11|8.7|8.6|0|0"))[0] == UNMEASURED),
        ("a plant pair and a mixed pair are judged", judge(parse(good + ";plants=T|T|10|12|6.40|6.39|0|0;mixed=T|Mare|10.5|11.5|8.7001|8.7000|0|0"), KINDS)[0] == PASS),
        ("a northern plant in front fails", judge(parse(good + ";plants=T|T|10|12|6.39|6.40|0|0"))[0] == FAIL),
        ("an animal over the plant south of it fails", judge(parse(good + ";mixed=T|Mare|10.5|11.5|6.4|8.7|0|0"))[0] == FAIL),
        ("a needed kind with no pair is unmeasured", judge(parse(good), KINDS)[0] == UNMEASURED),
        ("a missing hook is unmeasured", judge(parse(good.replace("plantsOverRouted=1", "plantsOverRouted=0")))[0] == UNMEASURED),
        ("garbage is unmeasured", judge(parse("nonsense"))[0] == UNMEASURED and judge(None)[0] == UNMEASURED),
    ]
    for n, ok in steps:
        print(("ok   " if ok else "FAIL ") + n)
    return 0 if all(ok for _, ok in steps) else 1


def main():
    if "--selftest" in sys.argv:
        return selftest()
    need = tuple(sys.argv[sys.argv.index("--need") + 1].split(",")) if "--need" in sys.argv else KINDS
    from live_def_check import _bridge
    reply, why = _bridge("jawa/static_call", {"type": "RimMandrake.SouthDrawsFront.SouthDrawsFrontPatches", "method": "Probe", "args": ""}, 60,
                         read_only_static=True)
    if reply is None:
        print("UNMEASURED bridge: " + str(why))
        return UNMEASURED
    if not isinstance(reply, dict) or not reply.get("success"):
        print("UNMEASURED the static call failed: %r" % (reply,))
        return UNMEASURED
    code, lines = judge(parse(str(reply.get("result")).strip().strip('"')), need)
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
