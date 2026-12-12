#!/usr/bin/env python3
"""Exercise the hydrocarbon corpse diet patch on the installed 1.7 engine, offline.

    python3 src/RimMandrake/Utils/selftest_terminalbiomes_hydrocarbon.py

Compiles the production patch and its kernel with the test, then runs that
entry point under RimWorld's bundled runtime without starting the game.
"""
import errno
import os
from pathlib import Path
import shutil
import tempfile

from game_paths import A_GAME_DIR, WORKSHOP, wsl_to_win
import winbuild

SOURCE = Path(__file__).resolve().parent.parent / "TerminalBiomes" / "Source"


def run(source=SOURCE):
    game = Path(A_GAME_DIR)
    harmony = Path(WORKSHOP) / "2009463077" / "1.7" / "Assemblies"
    runtime = game / "RimWorld.runtimeconfig.json"
    if not (runtime.is_file() and (game / "UnityStubs.dll").is_file()
            and (harmony / "0Harmony.dll").is_file()):
        print("UNMEASURED: RimWorld 1.7 and its Harmony workshop assemblies are required")
        return 2

    dotnet = winbuild.dotnet_exe()
    compilers = sorted(Path(dotnet).resolve().parent.glob("sdk/*/Roslyn/bincore/csc.dll"))
    if not compilers:
        print("UNMEASURED: no Windows .NET SDK compiler found")
        return 2

    build_root = Path(winbuild.BUILD_ROOT)
    build_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="chill_corpse_", dir=build_root) as tmp:
        stage = Path(tmp)
        # The self-contained runtime resolves its libraries beside the test DLL.
        for library in [*game.glob("*.dll"), *harmony.glob("*.dll")]:
            target = stage / library.name
            try:
                os.link(library, target)
            except OSError as error:
                if error.errno not in (errno.EXDEV, errno.EOPNOTSUPP):
                    raise
                shutil.copy2(library, target)

        output = stage / "HydrocarbonCorpse.dll"
        shutil.copyfile(runtime, output.with_suffix(".runtimeconfig.json"))
        refs = ("System.Private.CoreLib", "System.Runtime", "System.Collections",
                "System.Console", "Assembly-CSharp", "UnityStubs", "0Harmony")
        sources = (SOURCE / "SelfTest" / "HydrocarbonCorpse.cs",
                   source / "RM_HydrocarbonLife.cs", source / "Kernel" / "RM_HydrocarbonKernel.cs")
        args = [dotnet, wsl_to_win(str(compilers[-1])), "/nologo", "/noconfig", "/nostdlib",
                "/target:exe", f"/out:{wsl_to_win(str(output))}"]
        args.extend(f"/r:{wsl_to_win(str(stage / (name + '.dll')))}" for name in refs)
        for path in sources:
            staged_source = stage / path.name
            shutil.copyfile(path, staged_source)
            args.append(wsl_to_win(str(staged_source)))
        rc = winbuild.run_interop(args, cwd=stage)
        return rc or winbuild.run_interop([dotnet, wsl_to_win(str(output))], cwd=stage)


if __name__ == "__main__":
    raise SystemExit(run())
