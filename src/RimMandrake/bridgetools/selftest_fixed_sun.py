#!/usr/bin/env python3
# selftest-timeout: 1800   (seven small harness builds)
"""Selftest: a test map of an Ash'karr biome has the fixed sun of its place (JawaBenchFixedSun*.cs, fixed_sun_places.py).

RIMMANDRAKE_EVERY_HANSOLO_TEST_AND_WALK_MAP_GETS_ASH_KARR. The C# units (FixedSunSelfTest) run the PRODUCTION rules and
places; each plant breaks one rule of a copy and must turn its unit red. The Python checks read what no unit can: the written
places equal the world map, every biome with a Truestore page has a place, the hooks are installed at the start of the game.
An offline test proves the rules, never the light in the game: prove_fixed_sun.py does that. Without a .NET SDK it FAILS as
UNMEASURED. Run: python3 src/RimMandrake/bridgetools/selftest_fixed_sun.py [--no-plants]"""
import contextlib
import glob
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path[:0] = [HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")]
import fixed_sun_places as FP  # noqa: E402
import prove_fixed_sun as PF  # noqa: E402

CS = os.path.join(HERE, "JawaBench.BridgeTools")
CORE, PLACES = "JawaBenchFixedSunCore.cs", "JawaBenchFixedSunPlaces.cs"
CURVE = os.path.join(REPO, "src", "RimMandrake", "CreatureBehaviors", "Source", "RM_TidalSunGlowMath.cs")
PROJ = os.path.join(HERE, "FixedSunSelfTest")
# Truestore pages whose biome has no shipping def yet under a guessable name -> the def that carries it
PAGE_DEF = {"auroral_umbra": "RUT_Umbra", "cracked_lands": "RM_FloodedCanyon"}
PLANTS = [
    ("the planet mod is ignored", "the_planet_mod_keeps_the_sun", "if (planetMod || !surface", "if (!surface"),
    ("every map is locked", "a_map_of_another_biome_keeps_its_own_sun_unless_the_mode_is_all", 'return mode == "all" ? table[""]', 'return true ? table[""]'),
    ("off does nothing", "off_and_space_have_the_games_own_sun", ' || mode == "off"', ""),
    ("dusk is night", "the_light_is_the_campaigns_curve", "if (height <= -DuskBand) return 0f;", "if (height <= 0) return 0f;"),
    ("the sun is under the other side", "a_day_side_biome_has_day_and_a_night_side_biome_has_night", "return 90.0 - Arc(lat, lon);", "return Arc(lat, lon) - 90.0;"),
    ("shadows ignore longitude", "day_percent_follows_longitude_and_clamps", "lon < 0.0 ? -arc : arc", "lon < 0.0 ? arc : -arc"),
    ("shadows drop the sweep", "a_shadow_direction_is_vanillas_at_noon_and_midnight", "x = -15f + 30f * t;", "x = 0f;"),
    ("a turning sun reads fixed", "a_turning_sun_reads_as_moving_and_a_fixed_one_does_not", "hi - lo > 0.001f", "hi - lo > 2f"),
]


class Unmeasured(Exception):
    pass


def read(p):
    with open(p, encoding="utf-8") as fh:
        return fh.read()


def units(core):
    """Build the harness in a temporary copy with this core -> {unit: "ok" | "FAIL why"}."""
    dotnet = next((c for c in (os.environ.get("RM_DOTNET", ""), shutil.which("dotnet"), os.path.expanduser("~/.dotnet/dotnet"))
                   if c and os.path.isfile(c)), None)
    root, win = None, None
    if not dotnet:
        import winbuild
        root, win = winbuild.BUILD_ROOT, winbuild
        os.makedirs(root, exist_ok=True)
    d = tempfile.mkdtemp(prefix="FixedSunSelfTest_", dir=root)
    try:
        for f in glob.glob(os.path.join(PROJ, "*.cs*")) + [os.path.join(CS, PLACES), CURVE]:
            shutil.copy(f, d)
        with open(os.path.join(d, CORE), "w", encoding="utf-8") as fh:
            fh.write(core)
        env = dict(os.environ, DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1", DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="1")
        if win:
            at, args, run = win.win(d) + "\\", [win.dotnet_exe()], lambda c: win.run_interop_captured(c, capture_output=True, text=True, cwd="/mnt/d", timeout=900)
        else:
            at, args, run = d + os.sep, [dotnet], lambda c: subprocess.run(c, capture_output=True, text=True, timeout=900, env=env)
        b = run(args + ["build", at + "FixedSunSelfTest.csproj", "-c", "Release", "-nologo", "-v:q", "-o", at + "out",
                        "-p:CoreDir=" + at, "-p:CurveDir=" + at])
        if b.returncode:
            raise Unmeasured("the harness did not build: " + (b.stdout + b.stderr)[-1200:])
        p = run(args + [at + os.path.join("out", "FixedSunSelfTest.dll")])
    except (OSError, SystemExit, subprocess.TimeoutExpired) as e:
        raise Unmeasured("the harness did not run: %s" % e)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    out = dict(ln[2:].strip().split(" ", 1) for ln in p.stdout.splitlines() if ln.startswith("U "))
    if not out or "U-count %d" % len(out) not in p.stdout:
        raise Unmeasured("the harness did not run whole: %s %s" % (p.stdout[-300:], p.stderr[-600:]))
    return out


def t_the_written_places_are_the_world_maps():
    return "ok" if read(FP.OUT) == FP.source(FP.places()) else "FAIL run fixed_sun_places.py --write"


def t_every_biome_with_a_truestore_page_has_a_place():
    table, miss = FP.places(), []
    for p in glob.glob(os.path.join(REPO, "design", "truestore", "biome_*.md")):
        n = os.path.basename(p)[6:-3]
        d = PAGE_DEF.get(n, "RM_" + "".join(w.capitalize() for w in n.split("_")))
        if d not in table:
            miss.append(d)
    return "ok" if not miss else "FAIL no place for " + ", ".join(sorted(miss))


def t_the_hooks_go_on_when_the_game_starts():
    ctor = re.search(r"public JawaBenchTpsTools\(\)\s*\{(.*?)\n        \}\n", read(os.path.join(CS, "JawaBenchTpsSampler.cs")), re.S)
    return "ok" if ctor and "JawaBenchFixedSun.Install();" in ctor.group(1) else "FAIL JawaBenchTpsTools() does not install it"


def t_the_live_proof_wants_one_light_and_then_a_day_and_a_night():
    def arm(v, by):
        return [{"glow": g, "sky": g, "ground": g, "lockedBy": by} for g in v]
    fixed, turning = arm([1.0] * 13, "companion"), arm([0, 0, 0.3, 0.8, 1, 1, 1, 1, 0.8, 0.3, 0, 0, 0], "none")
    unheld = arm([1.0] * 13, "none")
    got = [PF.judge(fixed, turning)[0], PF.judge(turning, turning)[0], PF.judge(fixed, fixed)[0],
           PF.judge(unheld, turning)[0], PF.judge(fixed[:5], turning)[0]]
    return "ok" if got == ["PASS", "FAIL", "FAIL", "FAIL", "UNMEASURED"] else "FAIL reads %s" % got


def t_the_live_proof_reads_a_reply_that_leaves_out_empty_fields():
    """The bridge drops each null: a game with every hook on sends no installError, and a turning sun sends no light.
    A colonist who falls stops one advance short; the proof runs the rest and the readings stay 5,000 ticks apart."""
    st = {"mode": "planet", "tick": 0}

    def fake_call(_game, tool, **p):
        on = st["mode"] == "planet"
        glow = 1.0 if on else (1.0 if 20000 < st["tick"] % 60000 < 50000 else 0.0)
        if tool == "jawa/fixed_sun":
            st["mode"] = p.get("mode", st["mode"])
            m = {"mapId": 1, "current": True, "tile": 100, "biome": "RM_Miasma", "planetBiome": True, "noSky": False,
                 "lockedBy": "companion" if on else "none", "sunMoves": not on, "glowNow": glow, "outdoorTemp": 20.0}
            return {"success": True, "planetMod": False, "maps": [dict(m, place={"tile": 5040}, sunHeight=38.7, light="day") if on else m]}
        if tool == "jawa/calm_profile":
            return {"success": True}
        if tool == "jawa/glow_at":
            return {"success": True, "hour": 12, "skyGlow": glow, "cells": [{"roofed": False, "groundGlow": glow}]}
        n = min(p["ticks"], 600) if st["tick"] == 10060 else p["ticks"]     # one advance is cut short by a fallen colonist
        st["tick"] += n
        done = n == p["ticks"]
        return dict({"success": done, "state": "done" if done else "stopped", "executed": n, "tickTo": st["tick"]},
                    **({} if done else {"stopBy": {"kind": "downed"}}))

    orig, buf = PF.call, io.StringIO()
    PF.call = fake_call
    try:
        with contextlib.redirect_stdout(buf):
            rc = PF.main(["FakeGame"])
    finally:
        PF.call = orig
    return "ok" if rc == 0 and st["mode"] == "planet" and st["tick"] == 2 * 60060 else "FAIL exit %s: %s" % (rc, buf.getvalue()[-300:])


def t_the_live_proof_refuses_no_sky_maps_as_unmeasured():
    state = {"mode": "planet", "step": 0, "advances": 0}

    def fake_call(_game, tool, **_p):
        if tool == "jawa/fixed_sun":
            if _p.get("action") == "mode":
                state["mode"] = _p["mode"]
            on = state["mode"] == "planet"
            return {"success": True, "planetMod": False, "installError": None, "maps": [{
                "mapId": 1, "current": True, "tile": 100, "biome": "RM_LanternDeeps", "planetBiome": True,
                "noSky": True, "place": {"tile": 5936}, "sunHeight": -35.7, "light": "night",
                "lockedBy": "companion" if on else "none",
                "glowNow": 0.0 if on else (1.0 if state["step"] % 2 else 0.0), "outdoorTemp": -20.0,
            }]}
        if tool == "jawa/calm_profile":
            return {"success": True}
        if tool == "jawa/glow_at":
            return {"success": True, "hour": 12, "skyGlow": 0.0, "cells": [{"roofed": False, "groundGlow": 0.0}]}
        if tool == "jawa/safe_advance":
            state["step"] += 1
            state["advances"] += 1
            return {"success": True, "state": "done", "executed": _p["ticks"], "tickTo": state["step"] * 5000}
        return {"_error": "unexpected tool " + tool}

    orig, buf = PF.call, io.StringIO()
    PF.call = fake_call
    try:
        with contextlib.redirect_stdout(buf):
            rc = PF.main(["FakeGame"])
    finally:
        PF.call = orig
    out = buf.getvalue()
    if rc != 2 or "RESULT UNMEASURED" not in out or state["advances"] != 0:
        return "FAIL rc=%s advances=%d out=%r" % (rc, state["advances"], out.strip().splitlines()[-1] if out.strip() else "")
    return "ok"


def main(argv):
    bad = 0
    try:
        core = read(os.path.join(CS, CORE))
        got = units(core)
        for name, v in got.items():
            bad += v != "ok"
            print("%s %s%s" % ("ok  " if v == "ok" else "FAIL", name, "" if v == "ok" else ": " + v))
        for t in (t_the_written_places_are_the_world_maps, t_every_biome_with_a_truestore_page_has_a_place, t_the_hooks_go_on_when_the_game_starts,
                  t_the_live_proof_wants_one_light_and_then_a_day_and_a_night, t_the_live_proof_reads_a_reply_that_leaves_out_empty_fields,
                  t_the_live_proof_refuses_no_sky_maps_as_unmeasured):
            v = t()
            bad += v != "ok"
            print("%s %s%s" % ("ok  " if v == "ok" else "FAIL", t.__name__[2:], "" if v == "ok" else ": " + v))
        for name, must, old, new in ([] if "--no-plants" in argv else PLANTS):
            hit = core.count(old) == 1 and units(core.replace(old, new)).get(must, "ok") != "ok"
            bad += not hit
            print("%s plant: %s -> %s goes red" % ("ok  " if hit else "FAIL", name, must))
    except (Unmeasured, OSError) as e:
        print("FAIL fixed sun UNMEASURED: %s" % e)
        return 1
    print("fixed sun: %s" % ("PASS" if not bad else "%d FAILED" % bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
