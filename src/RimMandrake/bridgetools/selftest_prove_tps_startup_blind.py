"""selftest_prove_tps_startup_blind.py - prove_tps_startup_no_bg_jit with no hb_*.json (the sampler off, the
instrument blind) is UNMEASURED (exit 2), never a failed clause (exit 1).

Bridge code review 2026-12-13, exit-one-tps-startup-blind. The proof's main() runs with its TPS folder pointed at an
empty folder and its DLL-identity child replaced by a fake that answers FRESH. Offline.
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

P.TPS = tempfile.mkdtemp(prefix="selftest_tps_blind_")
P.subprocess = types.SimpleNamespace(run=lambda *a, **k: subprocess.CompletedProcess(a, 0, "FRESH\n", ""))
sys.argv = ["prove_tps_startup_no_bg_jit.py"]
out = io.StringIO()
with redirect_stdout(out):
    code = P.main()
ok = code == 2 and "UNMEASURED" in out.getvalue()
print("%s no hb_*.json exits %r: %s" % ("ok  " if ok else "FAIL", code, out.getvalue().strip()[-200:]))
print("selftest_prove_tps_startup_blind: %s" % ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
