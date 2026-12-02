#!/usr/bin/env python3
"""selftest_atmosphericbase_kernel.py -- build and run the C# kernel selftest of mandrake.rm.atmosphericbase.

    python3 src/RimMandrake/AtmosphericBase/selftest_atmosphericbase_kernel.py   (exit 0 = clean)

Source/SelfTest/Program.cs compiles the REAL RM_AtmosphericKernel.cs and RM_GlowAccess.cs against the shipped
Assembly-CSharp: the hard exclusion list, and snapshot / drive / release over the real CompGlower override fields.
dotnet.exe is Windows-native, so the project and the src tree are staged by Utils/selftest_winstage.py and run with
`dotnet run`. Phase 2 adds the scheme kernel, the change tracker, and the shipped scheme Defs read off disk. No dotnet.exe (the Mac) -> exits 2 saying UNMEASURED; that is neither a pass nor a fail.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", "Utils"))
from winbuild import dotnet_exe, run_interop_captured  # noqa: E402  (WSL dotnet discovery + lost-launch retry)
CSPROJ = os.path.join(HERE, "Source", "SelfTest", "RimMandrakeAtmosphericBase.SelfTest.csproj")
UNMEASURED_PHRASE = "UNMEASURED, not a pass or a fail"


def _find_dotnet():
    """Find dotnet.exe via winbuild (honours WINBUILD_DOTNET, any /mnt/c/Users/*/.dotnet, Program Files, PATH).
    An explicit broken WINBUILD_DOTNET still fails loudly; absent dotnet.exe returns None."""
    if os.environ.get("WINBUILD_DOTNET", "").strip():
        return dotnet_exe()
    try:
        return dotnet_exe()
    except SystemExit:
        return None


def main():
    # The compositor is not compiled into the C# selftest (it needs a live Map): its ember clock/position wiring and
    # hitch counter are checked at source level first (spec §2.6a).
    w = subprocess.run([sys.executable, os.path.join(HERE, "selftest_atmosphericbase_wiring.py")], capture_output=True, text=True)
    sys.stdout.write(w.stdout)
    if w.returncode != 0:
        sys.stderr.write(w.stderr)
        return 1
    dotnet = _find_dotnet()
    if dotnet is None:
        print("%s: dotnet.exe not found; the C# kernel selftest needs the Windows-side .NET SDK" % UNMEASURED_PHRASE)
        return 2
    # selftest_winstage stages the project, this mod (the Phase 2 checks read the shipped
    # Defs/RM_AtmosphericSchemes.xml by walking up from the exe) and the campaign tier's signature folder
    # (NineTests reads src/RimUtinni/UtinniPatches/Defs/AtmosphericBase/RUT_NineSignatures.xml the same way),
    # from an ext4 clone or the /mnt tree alike.
    from selftest_winstage import windows_project_path
    signatures = os.path.normpath(os.path.join(HERE, "..", "..", "RimUtinni", "UtinniPatches", "Defs", "AtmosphericBase"))
    win = windows_project_path(CSPROJ, whole_src=False, extra_dirs=[HERE, signatures])
    r = run_interop_captured([dotnet, "run", "--project", win, "-c", "Release"], capture_output=True, text=True)
    sys.stdout.write(r.stdout.replace("\r\n", "\n"))
    if r.stderr.strip():
        sys.stderr.write(r.stderr)
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
