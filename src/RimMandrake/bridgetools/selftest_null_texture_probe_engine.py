#!/usr/bin/env python3
"""selftest_null_texture_probe_engine: jawa/nulltex_probe finds the null-texture warning on the installed 1.7 engine.

Dangers guarded: (1) the probe looks for an engine method that a new engine does not have, does not install, and a reader
takes its 0 for "no null textures" (RimWorld 1.7 removed the 12-argument GUI.DrawTexture that the probe patched); (2) the
probe installs but is blind: a Harmony patch on GUI.DrawTextureImpl counted 0 of 1000 null draws of a caller that the
compiler had already optimised, on the game's own runtime (measured 2026-12-23).

NullTextureProbeSelfTest runs the production JawaBenchNullTextureProbe.cs with the game's own UnityStubs.dll, log chain and
Harmony (no game process, no window, no log file). A second build has a warning text that no engine method holds: the probe
must refuse by name and give no count.
Needs a .NET 10 SDK (dotnet on PATH or ~/.dotnet/dotnet) and the game folder; without one it is COULD NOT LOOK (exit 1).
Run: python3 src/RimMandrake/bridgetools/selftest_null_texture_probe_engine.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

from selftest_artboard_grab_filter import HERE, UNMEASURED, dotnet, game_folder

HARNESS = os.path.join(HERE, "NullTextureProbeSelfTest")
SOURCE = os.path.join(HERE, "JawaBench.BridgeTools", "JawaBenchNullTextureProbe.cs")
WARNING = 'string Warning = "null texture passed to GUI.DrawTexture";'
# hang guard: one build plus run took about 5 s on Archmagi (2026-12-23)
TIMEOUT_S = 600


def harmony_folder(game):
    d = os.path.join(os.path.dirname(os.path.dirname(game)), "workshop", "content", "294100", "2009463077", "1.7", "Assemblies")
    return d if os.path.isfile(os.path.join(d, "0Harmony.dll")) else None


def run(source_text, mode, exe, game, harmony):
    d = tempfile.mkdtemp(prefix="nulltex_selftest_")
    try:
        for name in os.listdir(HARNESS):
            if name.endswith((".cs", ".csproj")):
                shutil.copy(os.path.join(HARNESS, name), d)
        probe = os.path.join(d, "Probe.cs")
        with open(probe, "w", encoding="utf-8") as f:
            f.write(source_text)
        env = dict(os.environ, DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="1", DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1")
        p = subprocess.run([exe, "run", "--project", os.path.join(d, "NullTextureProbeSelfTest.csproj"), "-c", "Release",
                            "-p:ProbeFile=" + probe, "-p:GameDir=" + game, "-p:HarmonyDir=" + harmony, "--", game, harmony, mode],
                           capture_output=True, text=True, timeout=TIMEOUT_S, env=env)
        return p.returncode, p.stdout + p.stderr
    finally:
        shutil.rmtree(d, ignore_errors=True)


def main():
    exe = dotnet()
    game, why = game_folder()
    harmony = harmony_folder(game) if game else None
    if not (exe and harmony):
        print("COULD NOT LOOK: %s - %s" % (why or ("no .NET SDK" if not exe else "no Harmony 1.7 folder"), UNMEASURED))
        return 1
    with open(SOURCE, encoding="utf-8-sig") as f:
        src = f.read()
    fails = 0
    for mode, text in (("engine", src), ("missing", src.replace(WARNING, 'string Warning = "no such warning";'))):
        if mode == "missing" and src.count(WARNING) != 1:
            print("FAIL missing: %s is not in the probe source once" % WARNING)
            fails += 1
            continue
        try:
            rc, out = run(text, mode, exe, game, harmony)
        except (OSError, subprocess.TimeoutExpired) as e:
            print("COULD NOT LOOK: the harness could not be built or run: %s - %s" % (e, UNMEASURED))
            return 1
        good = rc == 0 and "ALL PASS" in out
        print("%s %s (rc %d)\n%s" % ("ok  " if good else "FAIL", mode, rc, out[-6000:].strip()))
        fails += not good
    print("selftest_null_texture_probe_engine: " + ("FAIL" if fails else "PASS"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
