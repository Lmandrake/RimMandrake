#!/usr/bin/env python3
"""selftest_artboard_grab_filter: the offline half of RIMMANDRAKE_FIX_ARTBOARD_CAPTURE_HIDES_CAMPFIRE_UNDER_A_BLOCK.

Danger guarded: the off-screen capture (jawa/artboard_capture target 'texture', what s.shot takes and the judges read) hands a
draw whose shader samples a scene grab (a campfire's heat-distortion fleck, MoteHeatDistortion, grab 'Distortion') to the 1.7
engine's texture renderer, which records no grab; the draw then paints a patch of the main screen's last grab, an opaque block
over the campfire, and a judge refuses a campfire the player sees whole (Ignition night order, 2026-12-15: embers refused
GROUNDS PLAYER for that block). JawaFrameOrderRender.LeaveOutGrab leaves those draws out and names them.

Checks: (1) GrabFilterSelfTest passes on the production JawaFrameOrderRender.cs against the REAL engine types (Waylith.dll of
the game folder: MeshDrawCommand, Material, Shader, SceneGrabPoint, made without a device): a grab draw is left out, named and
counted, plain draws stay in order, keepGrab keeps all; (2) Render filters the pending draws through LeaveOutGrab before it
sorts and renders (read in the source: the harness has no Vulkan device to render with); (3) each planted copy goes red for its
own unit. The live proof is src/RimMandrake/Ignition/proof/scene_artboard_campfire.py.
Needs a .NET SDK (dotnet on PATH or ~/.dotnet/dotnet) and the game folder (game_paths.GAME_DIR); without one it is
COULD NOT LOOK (exit 1), never a pass.
Run: python3 src/RimMandrake/bridgetools/selftest_artboard_grab_filter.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
HARNESS = os.path.join(HERE, "GrabFilterSelfTest")
SOURCE = os.path.join(HERE, "JawaBench.BridgeTools", "JawaFrameOrderRender.cs")
UNMEASURED = "UNMEASURED, not a pass or a fail"
# hang guard: one build plus run of the harness took about 20 s on Archmagi (2026-12-15); 600 s is far past a real run
TIMEOUT_S = 600
# Follow the filtered list through Render. Reading pending again can put the heat block back.
FILTER_STEP = "var cmds = LeaveOutGrab(pending, keepGrab, out LastGrabSkipped);"
RENDER_STEPS = (
    "MeshDrawSubmission.CopyPendingCommands(pending, c.cullingMask);",
    FILTER_STEP,
    "var idx = new int[cmds.Count];",
    "int q = QueueOf(cmds[i]);",
    "Array.Sort(keys, idx);",
    "foreach (int i in idx) sorted.Add(cmds[i]);",
    "renderer.Render(c.targetTexture, sorted, view, c.rect, clear);",
)
# (planted fault: old -> new in JawaFrameOrderRender.cs, the unit that must go red)
PLANTS = [
    ("sorted.Add(cmds[i]);", "sorted.Add(pending[i]);", "render_filters_grab_draws"),
    ("return cmds;", "if (keepGrab) cmds.Reverse(); return cmds;", "keepgrab_keeps_every_draw"),
    (FILTER_STEP,
     "var cmds = pending; LastGrabSkipped = new List<string>();", "render_filters_grab_draws"),
    ("string grab = keepGrab ? null : GrabOf(cmd);", "string grab = GrabOf(cmd);", "keepgrab_keeps_every_draw"),
    ("return c.Material?.Shader?.SceneGrab?.Name;", "return null;", "grab_draw_left_out"),
    ("if (grab == null) { cmds.Add(cmd); continue; }", "cmds.Add(cmd); if (grab == null) continue;", "grab_draw_left_out"),
]


def dotnet():
    for d in (shutil.which("dotnet"), os.path.expanduser("~/.dotnet/dotnet")):
        if d and os.path.isfile(d) and os.access(d, os.X_OK):
            return d
    return None


def game_folder():
    """-> (game folder, None) or (None, why)."""
    try:
        import game_paths
        game = game_paths.GAME_DIR
    except Exception as e:  # a machine with no game paths: the harness cannot look
        return None, "game_paths: %s" % e
    if not game or not os.path.isfile(os.path.join(game, "Waylith.dll")):
        return None, "no Waylith.dll in the game folder %r" % game
    return game, None


def source_units(src):
    """The units read in the source -> list of (ok, unit, line)."""
    code = re.sub(r'@"(?:""|[^"])*"|"(?:\\.|[^"\\])*"|//[^\n]*|/\*.*?\*/', " ", src, flags=re.S)
    render = code.partition("internal static int Render(")[2].partition("return sorted.Count;")[0]
    filtered = True
    for step in RENDER_STEPS:
        _, found, render = render.partition(step)
        if not found:
            filtered = False
            break
        if step == FILTER_STEP and re.search(r"\bpending\b", render):
            filtered = False
            break
    return [(filtered, "render_filters_grab_draws",
             "Render passes the pending draws through LeaveOutGrab and sorts and renders only what it keeps")]


def run(source_text, exe, game):
    """Build and run the harness on this text of JawaFrameOrderRender.cs -> (rc, output)."""
    d = tempfile.mkdtemp(prefix="grab_filter_selftest_")
    try:
        os.makedirs(os.path.join(d, "JawaBench.BridgeTools"))
        os.makedirs(os.path.join(d, "GrabFilterSelfTest"))
        with open(os.path.join(d, "JawaBench.BridgeTools", "JawaFrameOrderRender.cs"), "w", encoding="utf-8") as f:
            f.write(source_text)
        for name in ("GrabFilterSelfTest.csproj", "Program.cs"):
            shutil.copy(os.path.join(HARNESS, name), os.path.join(d, "GrabFilterSelfTest"))
        env = dict(os.environ, JAWA_GAME_DIR=game, DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="1", DOTNET_CLI_TELEMETRY_OPTOUT="1",
                   DOTNET_NOLOGO="1")
        p = subprocess.run([exe, "run", "--project", os.path.join(d, "GrabFilterSelfTest", "GrabFilterSelfTest.csproj"),
                            "-p:GameDir=" + game], capture_output=True, text=True, timeout=TIMEOUT_S, env=env)
        out = p.stdout + p.stderr
        units = source_units(source_text)
        for ok, unit, line in units:
            out += "\n%s%s: %s" % ("ok   " if ok else "FAIL ", unit, line)
        rc = p.returncode if p.returncode != 0 else (0 if all(u[0] for u in units) else 1)
        return rc, out
    finally:
        shutil.rmtree(d, ignore_errors=True)


def main():
    exe = dotnet()
    if exe is None:
        print("COULD NOT LOOK: no .NET SDK (dotnet on PATH or ~/.dotnet/dotnet) - " + UNMEASURED)
        return 1
    game, why = game_folder()
    if game is None:
        print("COULD NOT LOOK: %s - %s" % (why, UNMEASURED))
        return 1
    src = open(SOURCE, encoding="utf-8-sig").read()
    fails = []
    try:
        rc, out = run(src, exe, game)
    except (OSError, subprocess.TimeoutExpired) as e:
        print("COULD NOT LOOK: the harness could not be built or run: %s - %s" % (e, UNMEASURED))
        return 1
    if "UNMEASURED" in out:
        print("COULD NOT LOOK: " + out[-600:])
        return 1
    if rc == 0 and "ALL PASS" in out:
        print("ok   the harness passes on JawaFrameOrderRender.cs against the game's engine types")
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
            rc2, out2 = run(src.replace(old, new), exe, game)
        except (OSError, subprocess.TimeoutExpired) as e:
            print("COULD NOT LOOK: the planted harness could not be built or run: %s - %s" % (e, UNMEASURED))
            return 1
        red = rc2 != 0 and ("FAIL " + unit) in out2 and "error CS" not in out2
        print(("ok   " if red else "FAIL ") + "planted %r goes red (%s)%s" % (new[:50], unit,
                                                                      "" if red else ": rc %d\n%s" % (rc2, out2[-800:])))
        if not red:
            fails.append("plant")
    print("selftest_artboard_grab_filter: %s" % ("FAIL " + ", ".join(fails) if fails else "PASS"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
