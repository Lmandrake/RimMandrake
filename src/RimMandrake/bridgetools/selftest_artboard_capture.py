#!/usr/bin/env python3
"""selftest_artboard_capture: the offline harness of jawa/artboard_capture (ArtboardCaptureSelfTest) on the production source.

Danger guarded (RIMMANDRAKE_REPAIR_ARTBOARD_TEXTURE_CUTTING_SMOKE_AT_SECTIONS): the off-screen capture (target 'texture', what
s.shot takes and the judges read) goes back to Camera.Render(), which on RimWorld 1.7 draws the queued draws in raw submission
order and cut Ignition's smoke and vanilla gas off on 17-cell section lines, so two judges of Explosive Knockback 0.3.0 visit 6
saw a fault in Ignition that is not there; or a capture whose render throws leaves the player's camera moved. The live proof is
src/RimMandrake/Ignition/proof/scene_artboard_smoke_sections.py; this is the offline half.

Checks: (1) the harness passes on JawaBenchArtboardTools.cs as it is (target 'frame' cases, and target 'texture': one render
through JawaFrameOrderRender with depth ranks and scene-grab draws left out, no Camera.Render() of the main camera, cameras and targets put back, also when
the render throws); variants refuse after a map or view change;
(2) each planted copy goes red for its own reason: the texture path without depth ranks, keeping scene-grab draws or on Camera.Render() again, the read-back picture leaked when
the read throws, RenderTexture.active left on the capture's texture. The harness has no RimWorld or Unity reference
(its stand-ins are in Program.cs). Needs a .NET SDK (dotnet on PATH or ~/.dotnet/dotnet); without one it is UNMEASURED.
Run: python3 src/RimMandrake/bridgetools/selftest_artboard_capture.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.abspath(os.path.join(HERE, "..", "Utils"))
if UTILS not in sys.path:
    sys.path.insert(0, UTILS)
import unmeasured_exit as UE  # noqa: E402
HARNESS = os.path.join(HERE, "ArtboardCaptureSelfTest")
SOURCE = os.path.join(HERE, "JawaBench.BridgeTools", "JawaBenchArtboardTools.cs")
# (planted fault: old -> new in JawaBenchArtboardTools.cs, a line the harness must print for it)
PLANTS = [
    ("c => JawaFrameOrderRender.Render(c)", "c => JawaFrameOrderRender.Render(c, false)", "must use transparent depth ranks"),
    ("c => JawaFrameOrderRender.Render(c)", "c => JawaFrameOrderRender.Render(c, true, true)", "must leave out scene-grab draws"),
    ("c => JawaFrameOrderRender.Render(c)", "c => { c.Render(); return -1; }", "must never Camera.Render()"),
    ("if (!read && tex != null) UnityEngine.Object.Destroy(tex);", "", "texture readpixels throw: the Texture2D must be destroyed"),
    ("RenderTexture.active = prevActive;\n                cam.targetTexture = camTarget;", "cam.targetTexture = camTarget;",
     "texture: RenderTexture.active must be restored"),
]
# hang guard: a build plus run of this harness took 25 s on Archmagi (2026-12-14); ten times that is far past a real run
TIMEOUT_S = 600


def dotnet():
    for d in (shutil.which("dotnet"), os.path.expanduser("~/.dotnet/dotnet")):
        if d and os.path.isfile(d) and os.access(d, os.X_OK):
            return d
    return None


def run(source_text, exe):
    """Build and run the harness on this text of JawaBenchArtboardTools.cs -> (rc, output)."""
    d = tempfile.mkdtemp(prefix="artboard_selftest_")
    try:
        os.makedirs(os.path.join(d, "JawaBench.BridgeTools"))
        os.makedirs(os.path.join(d, "ArtboardCaptureSelfTest"))
        with open(os.path.join(d, "JawaBench.BridgeTools", "JawaBenchArtboardTools.cs"), "w", encoding="utf-8") as f:
            f.write(source_text)
        shutil.copy(os.path.join(HERE, "JawaBench.BridgeTools", "JawaBenchMainQueue.cs"), os.path.join(d, "JawaBench.BridgeTools"))
        shutil.copy(os.path.join(HERE, "JawaBench.BridgeTools", "JawaBenchArtboardVariants.cs"), os.path.join(d, "JawaBench.BridgeTools"))
        for name in ("ArtboardCaptureSelfTest.csproj", "Program.cs"):
            shutil.copy(os.path.join(HARNESS, name), os.path.join(d, "ArtboardCaptureSelfTest"))
        env = dict(os.environ, DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="1", DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1")
        p = subprocess.run([exe, "run", "--project", os.path.join(d, "ArtboardCaptureSelfTest", "ArtboardCaptureSelfTest.csproj")],
                           capture_output=True, text=True, timeout=TIMEOUT_S, env=env)
        return p.returncode, p.stdout + p.stderr
    finally:
        shutil.rmtree(d, ignore_errors=True)


def main():
    exe = dotnet()
    if exe is None:
        print("COULD NOT LOOK: no .NET SDK (dotnet on PATH or ~/.dotnet/dotnet) - " + UE.UNMEASURED_PHRASE)
        return UE.UNMEASURED_RC
    src = open(SOURCE, encoding="utf-8-sig").read()
    fails = []
    try:
        rc, out = run(src, exe)
    except (OSError, subprocess.TimeoutExpired) as e:
        print("COULD NOT LOOK: the harness could not be built or run: %s - %s" % (e, UE.UNMEASURED_PHRASE))
        return UE.UNMEASURED_RC
    if rc == 0 and "PASS: all ArtboardCapture" in out:
        print("ok   the harness passes on JawaBenchArtboardTools.cs")
    elif "error CS" not in out and "error NETSDK" in out:
        # the toolchain itself cannot build this project (e.g. error NETSDK1045: no net10.0 SDK on
        # this machine) - no C# error, so this is not the production source's fault: say
        # could-not-look, never FAIL (a wrong SDK is not evidence against the harness). Match
        # `error NETSDK` rather than bare `NETSDK` so a build warning (`warning NETSDK1057`, etc.)
        # followed by a real runtime test failure still reads FAIL.
        print("COULD NOT LOOK: the installed .NET SDK cannot build the harness - %s\n%s" % (UE.UNMEASURED_PHRASE, out[-1500:]))
        return UE.UNMEASURED_RC
    elif "error CS" in out or "build failed" in out.lower():
        print("FAIL the harness does not build on JawaBenchArtboardTools.cs:\n" + out[-1500:])
        fails.append("build")
    else:
        print("FAIL the harness is red on JawaBenchArtboardTools.cs (rc %d):\n%s" % (rc, out[-1500:]))
        fails.append("production")
    for old, new, says in PLANTS:
        if src.count(old) != 1:
            print("FAIL the plant's text %r is not in JawaBenchArtboardTools.cs once: the plant cannot be placed" % old[:60])
            fails.append("plant")
            continue
        try:
            rc2, out2 = run(src.replace(old, new), exe)
        except (OSError, subprocess.TimeoutExpired) as e:
            print("COULD NOT LOOK: the planted harness could not be built or run: %s - %s" % (e, UE.UNMEASURED_PHRASE))
            return 1 if fails else UE.UNMEASURED_RC
        red = rc2 != 0 and says in out2 and "error CS" not in out2
        print(("ok   " if red else "FAIL ") + "planted %r goes red (%s)%s" % (new[:40] or "<deleted>", says,
                                                                      "" if red else ": rc %d\n%s" % (rc2, out2[-800:])))
        if not red:
            fails.append("plant")
    print("selftest_artboard_capture: %s" % ("FAIL " + ", ".join(fails) if fails else "PASS"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
