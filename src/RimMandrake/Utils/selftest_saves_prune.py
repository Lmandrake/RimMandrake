#!/usr/bin/env python3
"""selftest_saves_prune.py — pins saves_prune.py's delete gate on a scratch Saves folder (never the real one).

  1. a cited save is KEEP and an uncited old debug save is PRUNE (citation search stubbed: one hit);
  2. --apply deletes the PRUNE row only, never the cited one or a CANONICAL_* save;
  3. a citation search that fails to run (exit 128) makes --apply REFUSE (rc 2) and delete nothing —
     before 2026-10-26 a blind search read as "cited nowhere" and every cited save became PRUNE;
  4. a backup of a save that CANONICAL_SAVE.md guards by name (no CANONICAL_ prefix) is never deleted - before
     2026-11-25 only the start name and CANONICAL_* were guarded, so an uncited `.bak-pre` copy of a guarded save was PRUNE;
  5. a backup suffix before .rws is guarded as well;
  6. a blind citation search in --json reports UNMEASURED and exits 2;
  7. an unreadable guard list refuses --apply and deletes nothing.
"""
import io
import os
import subprocess
import sys
import tempfile
import time
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import saves_prune as sp  # noqa: E402

CITED, UNCITED, CANON = "RM_SelftestCitedSave.rws", "zz_selftest_uncited_debug.rws", "CANONICAL_SELFTEST_X.rws"
GUARDED_BAK = "ASHKARR_DEV_START_2026-10-20_PARITY_QUIET_R3.rws.bak-pre-selftest-20261125"   # in the guard list, not the start
GUARDED_STEM_BAK = "ASHKARR_DEV_START_2026-10-20_PARITY_QUIET_R3_backup.rws"               # backup suffix inside the stem


def fake_run(hit: bool, rc: int):
    def run(cmd, **kw):
        out = ""
        if hit and cmd[0] == "git":
            out = "design/x.md:%s\n" % CITED[:-4]
            return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr="")
        code = 1 if (hit and rc == 0) else rc
        return subprocess.CompletedProcess(cmd, code, stdout=out, stderr="fatal: stub" if code > 1 else "")
    return run


def go(folder: Path, run, argv):
    sp.CITE_ERRORS.clear()
    sp.subprocess.run = run
    os.environ["SAVES_PRUNE_DIR"] = str(folder)
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = sp.main(argv)
    return rc, buf.getvalue(), sorted(os.listdir(folder))


def main() -> int:
    real = subprocess.run
    saved_env = os.environ.get("SAVES_PRUNE_DIR")
    saved_guard = sp.GUARD
    fails = []
    all_files = sorted([CITED, UNCITED, CANON, GUARDED_BAK, GUARDED_STEM_BAK])
    kept_files = sorted([CITED, CANON, GUARDED_BAK, GUARDED_STEM_BAK])
    try:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            old = time.time() - 10 * 86400
            for n in all_files:
                (d / n).write_bytes(b"x")
                os.utime(d / n, (old, old))
            rc, out, _ = go(d, fake_run(True, 0), [])
            if "KEEP" not in next((l for l in out.splitlines() if CITED in l), "") or \
                    "PRUNE" not in next((l for l in out.splitlines() if UNCITED in l), "") or \
                    "HOLD" not in next((l for l in out.splitlines() if GUARDED_BAK in l), "") or \
                    "HOLD" not in next((l for l in out.splitlines() if GUARDED_STEM_BAK in l), ""):
                fails.append("dry run verdicts wrong:\n" + out)
            rc, out, _ = go(d, fake_run(False, 128), ["--json"])
            if rc != 2 or "UNMEASURED" not in out or '"PRUNE"' in out:
                fails.append(f"blind --json did not exit 2 UNMEASURED: {rc=}, {out=}")
            rc, out, left = go(d, fake_run(False, 128), ["--apply"])
            if rc != 2 or "REFUSED" not in out or left != all_files:
                fails.append("blind search did not refuse --apply (rc=%s, left=%s)" % (rc, left))
            with patch.object(sp, "GUARD", None), patch.object(sp, "GUARD_ERROR", "stub unreadable guard", create=True):
                rc, out, left = go(d, fake_run(True, 0), ["--apply"])
            if rc != 2 or "REFUSED" not in out or left != all_files:
                fails.append("unreadable guard list did not refuse --apply (rc=%s, left=%s)" % (rc, left))
            rc, out, left = go(d, fake_run(True, 0), ["--apply"])
            if rc != 0 or left != kept_files:
                fails.append("--apply deleted the wrong set (rc=%s, left=%s)" % (rc, left))
    finally:
        sp.subprocess.run = real
        sp.GUARD = saved_guard
        if saved_env is None:
            os.environ.pop("SAVES_PRUNE_DIR", None)
        else:
            os.environ["SAVES_PRUNE_DIR"] = saved_env
    for f in fails:
        print("FAIL:", f)
    print("selftest_saves_prune: %s" % ("FAIL" if fails else "OK (7/7)"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
