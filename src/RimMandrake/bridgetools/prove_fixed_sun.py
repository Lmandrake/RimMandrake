#!/usr/bin/env python3
"""prove_fixed_sun.py - LIVE proof that a map of an Ash'karr biome has one light for ever (JawaBenchFixedSun.cs).
RIMMANDRAKE_EVERY_HANSOLO_TEST_AND_WALK_MAP_GETS_ASH_KARR.

    python3 prove_fixed_sun.py GAME [--out FILE]      GAME: a game you hold, on a map of an Ash'karr biome, no planet mod

Two arms on the current map, each a whole day (60,000 ticks) read every 5,000: the mode `planet` (what every game starts in)
must read one light, and the mode `off` (the game's own turning sun) must read a day and a night. The light is read three ways:
the game's sun method for this tick, the sky that the map draws, and the ground at one unroofed cell. Clear weather is held.
The mode goes back to planet at the end. Prints a line per reading and RESULT PASS|FAIL|UNMEASURED; exit 0, 1, 2."""
import argparse
import json
import sys

from prove_quiet_arrivals import call

DAY, STEP = 60000, 5000
STILL, TURNS = 0.005, 0.5     # a fixed light may differ by float noise; a turning sun goes from 0 to 1


def spread(v):
    return max(v) - min(v)


def judge(on, off):
    """on, off: the readings of each arm, [{glow, sky, ground, lockedBy}] -> (verdict, the reasons)."""
    want = DAY // STEP + 1
    if len(on) != want or len(off) != want:
        return "UNMEASURED", ["%d and %d readings, want %d of each" % (len(on), len(off), want)]
    why = []
    for k in ("glow", "sky", "ground"):
        if spread([r[k] for r in on]) > STILL:
            why.append("with the fix on, %s goes from %.3f to %.3f" % (k, min(r[k] for r in on), max(r[k] for r in on)))
        if spread([r[k] for r in off]) < TURNS:
            why.append("with the fix off, %s only goes from %.3f to %.3f: this map cannot show the difference" % (k, min(r[k] for r in off), max(r[k] for r in off)))
    if any(r["lockedBy"] != "companion" for r in on):
        why.append("with the fix on, the sun is not held by the companion")
    return ("FAIL" if why else "PASS"), why


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("game")
    ap.add_argument("--out", help="write the readings here as JSON")
    a = ap.parse_args(argv)
    g = a.game

    def need(tool, **p):
        r = call(g, tool, timeout=p.pop("_timeout", 120), **p)
        if r.get("_error") or r.get("success") is False:
            raise RuntimeError("%s: %s" % (tool, r.get("_error") or r.get("message") or json.dumps(r)[:200]))
        return r

    def sun():
        r = need("jawa/fixed_sun")
        return r, next((m for m in r["maps"] if m["current"]), None)

    def advance(ticks):
        """Exactly this many ticks. A hurt or fallen colonist stops the game's advance; the light does not ask who is hurt, so the
        rest is run on. An advance that steps no tick ends the proof."""
        left = ticks
        while True:
            s = call(g, "jawa/safe_advance", timeout=300, ticks=left, timeoutMs=240000)
            left -= s.get("executed") or 0
            if s.get("state") == "done" or (s.get("state") == "stopped" and left <= 0):
                return s
            if s.get("state") != "stopped" or not s.get("executed"):
                raise RuntimeError("the advance ended %s with %d ticks left: %s" % (s.get("state"), left, s.get("stopBy") or s.get("_error") or s.get("refused")))
            stops.append((s.get("stopBy") or {}).get("kind"))

    doc = {"game": g}
    stops = doc["stops"] = []
    try:
        r, m = sun()
        doc["start"] = r
        if not m or not m["planetBiome"] or m.get("noSky") or r.get("planetMod") or r.get("installError"):
            print("RESULT UNMEASURED: want a current map of an Ash'karr biome with sky lighting and without the planet mod: %s" % json.dumps(r)[:600])
            return 2
        print("map %s, tile %s, %s: place %s, sun %s degrees, %s" % (m["mapId"], m["tile"], m["biome"], m.get("place"), m.get("sunHeight"), m.get("light")))
        need("jawa/calm_profile", action="arm", driver="prove_fixed_sun", spec=json.dumps({"profile": "standard", "minutes": 60}))
        cell = None
        for x, z in ((20, 20), (30, 30), (60, 20), (20, 60), (100, 100), (80, 40)):
            c = need("jawa/glow_at", cells="%d,%d" % (x, z))["cells"]
            if c and not c[0]["roofed"]:
                cell = "%d,%d" % (x, z)
                break
        if cell is None:
            raise RuntimeError("no unroofed cell among the tried ones")
        for mode in ("planet", "off"):
            need("jawa/fixed_sun", action="mode", mode=mode)
            rows = doc[mode] = []
            for i in range(DAY // STEP + 1):
                s = advance(STEP if i else 60)
                _, m = sun()
                gl = need("jawa/glow_at", cells=cell)
                rows.append({"tick": s.get("tickTo"), "hour": gl["hour"], "glow": m["glowNow"], "sky": gl["skyGlow"],
                             "ground": gl["cells"][0]["groundGlow"], "temp": m["outdoorTemp"], "lockedBy": m["lockedBy"], "light": m.get("light")})
                print("%-6s tick %s hour %5s sun %.3f sky %.3f ground %.3f air %.1f C %s" % (
                    mode, rows[-1]["tick"], rows[-1]["hour"], rows[-1]["glow"], rows[-1]["sky"], rows[-1]["ground"], rows[-1]["temp"], m["lockedBy"]), flush=True)
        verdict, why = judge(doc["planet"], doc["off"])
        doc["verdict"], doc["why"] = verdict, why
        print("RESULT %s%s" % (verdict, ": " + "; ".join(why) if why else ""))
        return {"PASS": 0, "FAIL": 1}.get(verdict, 2)
    except (RuntimeError, KeyError, IndexError, TypeError) as e:
        print("RESULT UNMEASURED: %s: %s" % (type(e).__name__, e))
        return 2
    finally:
        call(g, "jawa/fixed_sun", action="mode", mode="planet")
        call(g, "jawa/calm_profile", action="leave", driver="prove_fixed_sun")
        if a.out:
            with open(a.out, "w", encoding="utf-8") as fh:
                json.dump(doc, fh, indent=1)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
