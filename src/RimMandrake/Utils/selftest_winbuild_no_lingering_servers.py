#!/usr/bin/env python3
"""selftest_winbuild_no_lingering_servers.py -- winbuild's dotnet build leaves no MSBuild node or build server alive.

    python3 src/RimMandrake/Utils/selftest_winbuild_no_lingering_servers.py

Danger guarded: a lingering MSBuild node or compiler server kept `dotnet.exe build` alive after "Build succeeded", so
winbuild hit its timeout before the copy-back and the repo DLL stayed stale (exit 124; skills/rimworld-deploy traps), and
a VBCSCompiler server held a HanSolo build lock forever (recall, Stillsand-20261220T004219Z). Builders worked around it
by exporting MSBUILDDISABLENODEREUSE=1 DOTNET_CLI_USE_MSBUILD_SERVER=0 through WSLENV by hand. Offline: the command
winbuild hands to Windows is read, no dotnet runs.
"""
import os
import sys
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import winbuild as WB  # noqa: E402

FAILS = []


def ok(cond, what):
    print(("PASS  " if cond else "FAIL  ") + what)
    if not cond:
        FAILS.append(what)


seen = []
with patch.object(WB, "run_interop", side_effect=lambda cmd, **kw: seen.append(cmd) or 0), \
        patch.object(WB, "dotnet_exe", return_value="dotnet.exe"):
    WB.run_dotnet("x.csproj", "/tmp", "Release", ["--no-incremental"])
cmd = seen[0] if seen else []
ok("-nodeReuse:false" in cmd, "the build asks for no reusable MSBuild node (cmd %r)" % cmd)
ok("--disable-build-servers" in cmd, "the build asks for no MSBuild server or compiler server")
ok(cmd[-1:] == ["--no-incremental"], "the caller's own arguments still come last")
print("\n%s" % ("ALL PASS" if not FAILS else "%d failed" % len(FAILS)))
sys.exit(1 if FAILS else 0)
