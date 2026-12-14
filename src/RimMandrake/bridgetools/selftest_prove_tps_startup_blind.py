"""selftest_prove_tps_startup_blind.py - prove_tps_startup_no_bg_jit with no hb_*.json (the sampler off, the
instrument blind) is UNMEASURED (exit 2), never a failed clause (exit 1).

Bridge code review 2026-12-13, exit-one-tps-startup-blind. The proof's main() runs with its TPS folder pointed at an
empty folder and its DLL-identity child replaced by fakes that answer FRESH and STALE. Offline.
"""
import io
import os
import subprocess
import sys
import tempfile
import types
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import prove_tps_startup_no_bg_jit as P  # noqa: E402

sys.argv = ["prove_tps_startup_no_bg_jit.py"]
good = []
with tempfile.TemporaryDirectory(prefix="selftest_tps_blind_") as folder:
    P.TPS = folder
    for dll_status, child_code in (("FRESH", 0), ("STALE", 1)):
        P.subprocess = types.SimpleNamespace(
            run=lambda *a, **k: subprocess.CompletedProcess(a, child_code, dll_status + "\n", "")
        )
        out = io.StringIO()
        with redirect_stdout(out):
            code = P.main()
        lines = out.getvalue().splitlines()
        ok = code == 2 and any(line.startswith("UNMEASURED") for line in lines) and not any(
            line.startswith("FAIL") for line in lines
        )
        good.append(ok)
        print("%s no hb_*.json with %s DLL exits %r: %s" % ("ok" if ok else "FAIL", dll_status, code, lines))
sys.exit(0 if all(good) else 1)
