#!/usr/bin/env python3
"""selftest_artboard_instanced_route: the offline half of RIMMANDRAKE_FIX_ARTBOARD_CAPTURE_HIDES_CAMPFIRE_UNDER_A_BLOCK.

Danger guarded: the off-screen capture (jawa/artboard_capture target 'texture', what s.shot takes and the judges read) renders
through the 1.7 engine's MeshBatchRenderer.RecordBatch, which sends every draw to DrawBatch; an instanced draw (a fleck: a
campfire's smoke and glow) then renders as one flat dark block, and a judge refuses a campfire or smoke the player sees whole
(Ignition night order, 2026-12-15: embers refused GROUNDS PLAYER for that block). JawaInstancedRoute (JawaFrameOrderRender.cs)
patches RecordBatch to send instanced draws to DrawBatchInstanced, as the frame's RecordPass does, only during the capture.

Checks: (1) InstancedRouteSelfTest passes on the production JawaFrameOrderRender.cs against the REAL engine (Waylith.dll of the
game folder, Harmony 1.7): both engine methods found, the routing decision on real FinalDrawItem objects, the patch installs
and the patched RecordBatch branches to the correct draw method; (2) Render turns the route on around the texture render and off in a
finally (read in the source: the harness has no Vulkan device to render with); (3) each planted copy goes red for its own unit.
The live proof is src/RimMandrake/Ignition/proof/scene_artboard_campfire.py.
Needs a .NET SDK (dotnet on PATH or ~/.dotnet/dotnet) and the game folder (game_paths.GAME_DIR) with Harmony's 1.7 folder;
without one it is COULD NOT LOOK (exit 1), never a pass.
Run: python3 src/RimMandrake/bridgetools/selftest_artboard_instanced_route.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
HARNESS = os.path.join(HERE, "InstancedRouteSelfTest")
SOURCE = os.path.join(HERE, "JawaBench.BridgeTools", "JawaFrameOrderRender.cs")
UNMEASURED = "UNMEASURED, not a pass or a fail"
# hang guard: one build plus run of this harness took about 5 s on Archmagi (2026-12-15: 23 s for all five); 600 s is far past a real run
TIMEOUT_S = 600
ROUTE_ON = re.compile(r"JawaInstancedRoute\.Active = true;\s*try \{ renderer\.Render\(c\.targetTexture, sorted, view, c\.rect, clear\); \}\s*"
                      r"finally \{ JawaInstancedRoute\.Active = false; \}")
# (planted fault: old -> new in JawaFrameOrderRender.cs, the unit that must go red)
ROUTE_BLOCK = """            JawaInstancedRoute.Active = true;
            try { renderer.Render(c.targetTexture, sorted, view, c.rect, clear); }
            finally { JawaInstancedRoute.Active = false; }"""
PLANTS = [
    (ROUTE_BLOCK, "/*\n" + ROUTE_BLOCK + "\n*/\n            renderer.Render(c.targetTexture, sorted, view, c.rect, clear);",
     "render_turns_route_on"),
    ("OpCodes.Brfalse, plain", "OpCodes.Brtrue, plain", "patched_recordbatch_branch_direction"),
    ("=> Active && draw != null && draw.Instancing != null;", "=> draw != null && draw.Instancing != null;", "route_off_outside_capture"),
    ("=> Active && draw != null && draw.Instancing != null;", "=> Active && draw != null;", "route_plain_stays_plain"),
    ("outList.Add(new CodeInstruction(OpCodes.Call, _instanced));", "outList.Add(new CodeInstruction(OpCodes.Call, _plain));",
     "patched_recordbatch_calls_instanced"),
    ("            JawaInstancedRoute.Active = true;\n", "", "render_turns_route_on"),
]


def dotnet():
    for d in (shutil.which("dotnet"), os.path.expanduser("~/.dotnet/dotnet")):
        if d and os.path.isfile(d) and os.access(d, os.X_OK):
            return d
    return None


def folders():
    """-> (game folder, Harmony 1.7 folder) or (None, why)."""
    try:
        import game_paths
        game, ws = game_paths.GAME_DIR, game_paths.WORKSHOP
    except Exception as e:  # a machine with no game paths: the harness cannot look
        return None, "game_paths: %s" % e
    harmony = os.path.join(ws or "", "2009463077", "1.7", "Assemblies")
    if not game or not os.path.isfile(os.path.join(game, "Waylith.dll")):
        return None, "no Waylith.dll in the game folder %r" % game
    if not os.path.isfile(os.path.join(harmony, "0Harmony.dll")):
        harmony = os.path.join(game, "Mods", "2009463077", "1.7", "Assemblies")
        if not os.path.isfile(os.path.join(harmony, "0Harmony.dll")):
            return None, "no Harmony 1.7 0Harmony.dll in the Workshop folder or the game's Mods copy"
    return (game, harmony), None


def source_units(src):
    """The units read in the source -> list of (ok, unit, line)."""
    # A commented-out activation block can sit beside a live, unrouted render.
    code = re.sub(r'@"(?:""|[^"])*"|"(?:\\.|[^"\\])*"|//[^\n]*|/\*.*?\*/', " ", src, flags=re.S)
    ok = bool(ROUTE_ON.search(code))
    return [(ok, "render_turns_route_on", "Render sets JawaInstancedRoute.Active around renderer.Render and clears it in a finally")]


def run(source_text, exe, game, harmony):
    """Build and run the harness on this text of JawaFrameOrderRender.cs -> (rc, output)."""
    d = tempfile.mkdtemp(prefix="instanced_route_selftest_")
    try:
        os.makedirs(os.path.join(d, "JawaBench.BridgeTools"))
        os.makedirs(os.path.join(d, "InstancedRouteSelfTest"))
        with open(os.path.join(d, "JawaBench.BridgeTools", "JawaFrameOrderRender.cs"), "w", encoding="utf-8") as f:
            f.write(source_text)
        for name in ("InstancedRouteSelfTest.csproj", "Program.cs"):
            shutil.copy(os.path.join(HARNESS, name), os.path.join(d, "InstancedRouteSelfTest"))
        env = dict(os.environ, JAWA_GAME_DIR=game, DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="1", DOTNET_CLI_TELEMETRY_OPTOUT="1",
                   DOTNET_NOLOGO="1")
        p = subprocess.run([exe, "run", "--project", os.path.join(d, "InstancedRouteSelfTest", "InstancedRouteSelfTest.csproj"),
                            "-p:GameDir=" + game, "-p:HarmonyDir=" + harmony],
                           capture_output=True, text=True, timeout=TIMEOUT_S, env=env)
        out = p.stdout + p.stderr
        for ok, unit, line in source_units(source_text):
            out += "\n%s%s: %s" % ("ok   " if ok else "FAIL ", unit, line)
        rc = p.returncode if p.returncode != 0 else (0 if all(u[0] for u in source_units(source_text)) else 1)
        return rc, out
    finally:
        shutil.rmtree(d, ignore_errors=True)


def main():
    exe = dotnet()
    if exe is None:
        print("COULD NOT LOOK: no .NET SDK (dotnet on PATH or ~/.dotnet/dotnet) - " + UNMEASURED)
        return 1
    dirs, why = folders()
    if dirs is None:
        print("COULD NOT LOOK: %s - %s" % (why, UNMEASURED))
        return 1
    game, harmony = dirs
    src = open(SOURCE, encoding="utf-8-sig").read()
    fails = []
    try:
        rc, out = run(src, exe, game, harmony)
    except (OSError, subprocess.TimeoutExpired) as e:
        print("COULD NOT LOOK: the harness could not be built or run: %s - %s" % (e, UNMEASURED))
        return 1
    if "UNMEASURED" in out:
        print("COULD NOT LOOK: " + out[-600:])
        return 1
    if rc == 0 and "ALL PASS" in out:
        print("ok   the harness passes on JawaFrameOrderRender.cs against the game's engine")
    elif "error CS" in out or "Build FAILED" in out:
        print("FAIL the harness does not build on JawaFrameOrderRender.cs:\n" + out[-1500:])
        fails.append("build")
    else:
        print("FAIL the harness is red on JawaFrameOrderRender.cs (rc %d):\n%s" % (rc, out[-1500:]))
        fails.append("production")
    for old, new, unit in PLANTS:
        if src.count(old) != 1:
            print("FAIL the plant's text %r is not in JawaFrameOrderRender.cs once: the plant cannot be placed" % old[:60])
            fails.append("plant")
            continue
        try:
            rc2, out2 = run(src.replace(old, new), exe, game, harmony)
        except (OSError, subprocess.TimeoutExpired) as e:
            print("COULD NOT LOOK: the planted harness could not be built or run: %s - %s" % (e, UNMEASURED))
            return 1
        red = rc2 != 0 and ("FAIL " + unit) in out2 and "error CS" not in out2
        print(("ok   " if red else "FAIL ") + "planted %r goes red (%s)%s" % (new[:50] or "<deleted>", unit,
                                                                      "" if red else ": rc %d\n%s" % (rc2, out2[-800:])))
        if not red:
            fails.append("plant")
    print("selftest_artboard_instanced_route: %s" % ("FAIL " + ", ".join(fails) if fails else "PASS"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
