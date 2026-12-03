#!/usr/bin/env python3
"""selftest_bulk_accept_kept.py -- bulk_accept_renders.apply never passes his words for him: an install the art ledger
refuses (owner-KEPT, rejected, redo) is reported and nothing else is tried. The tool used to retry with his 2026-10-18
"accept all" quote, which replaced a kept picture on any later run (155 of 271 planned rows were owner-KEPT on
2026-10-19). Also: the artpipe queue is found under ARTPIPE_STATE_DIR, the name state_dir.py reads.

    python3 src/RimMandrake/Utils/art/selftest_bulk_accept_kept.py      exit 0 PASS, 1 FAIL
"""
from __future__ import annotations

import atexit
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TMP = Path(tempfile.mkdtemp(prefix="selftest_bak_"))      # hermetic: no real queue, store or ledger is touched
atexit.register(shutil.rmtree, TMP, True)
os.environ["RM_DATA_ROOT"] = str(TMP / "data")
os.environ["ARTPIPE_STATE"] = str(TMP / "artpipe")
os.environ.pop("BULK_ACCEPT_NO_OWNER_OVERRIDE", None)      # the manual run the docstring documents
sys.path.insert(0, str(HERE))
import bulk_accept_renders as BA  # noqa: E402

FAILS = []


def check(cond, what, detail=""):
    print(("PASS " if cond else "FAIL ") + what + ("" if cond else "  -- %s" % (detail,)))
    if not cond:
        FAILS.append(what)


def refused_install(message):
    """Run apply() on a one-row plan whose install the ledger refuses with `message` -> (install calls, applied log)."""
    calls = []

    def install(mod, rel, sha, **kw):
        calls.append(kw)
        if kw.get("owner_said"):
            return {"status": "installed"}                 # his words WOULD get past the ledger
        raise BA.A.Refused(message)

    png = TMP / "render.png"
    png.write_bytes(b"render")
    plan = TMP / "plan.json"
    plan.write_text(json.dumps({"rows": [{"dest": "src/T/M/Textures/a.png", "job": "j1", "png": str(png)}],
                                "repoint": [], "retire": []}))
    (TMP / "artpipe").mkdir(exist_ok=True)
    real = (BA.A.install, BA.A.locate, BA.A.store_put_bytes, BA.sha_of)
    BA.A.install, BA.A.locate = install, lambda p: ("src/T/M", "a.png")
    BA.A.store_put_bytes, BA.sha_of = lambda b: "0" * 64, lambda p: "0" * 64
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            BA.apply(plan, None, False)
    finally:
        BA.A.install, BA.A.locate, BA.A.store_put_bytes, BA.sha_of = real
    return calls, json.loads(plan.with_suffix(".applied.json").read_text())


def main() -> int:
    for label, msg in (("kept", "x holds abc, an owner-KEPT picture"),
                       ("rejected", "abc was REJECTED by the owner on sheet"),
                       ("redo", "abc is a picture the owner sent back for redo on sheet")):
        calls, log = refused_install(msg)
        check(not any(k.get("owner_said") or k.get("by_card") or k.get("per_ruling") or k.get("ruling_id")
                      for k in calls), f"{label}: no owner authority is passed for him", calls)
        check(log["installed"] == [] and [r["why"] for r in log["refused"]] == [msg],
              f"{label}: the refusal is reported and nothing installed", log)

    env = dict(os.environ, ARTPIPE_STATE_DIR=str(TMP / "queue_b"))
    env.pop("ARTPIPE_STATE")
    r = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]); "
                        "import bulk_accept_renders as B; print(B.ART)", str(HERE)],
                       env=env, capture_output=True, text=True, timeout=300)   # hang guard: an import takes ~1 s
    check(r.returncode == 0 and r.stdout.strip() == str(TMP / "queue_b"),
          "the queue is found under ARTPIPE_STATE_DIR", (r.returncode, r.stdout, r.stderr[-300:]))
    print("selftest_bulk_accept_kept: %s (%d failed)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
