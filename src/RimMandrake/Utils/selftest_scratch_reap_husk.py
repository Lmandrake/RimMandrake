#!/usr/bin/env python3
"""selftest_scratch_reap_husk.py — a clone that is a husk (directories only, no file and no link) is removed, and any
file or link in it keeps it refused (RIMMANDRAKE_GUARDIAN_S_SCRATCH_REAPER_RUNS_FOR_HOURS_FIND).

Guardian 2026-12-31: 918 of 927 "git cannot read it" refusals were such husks, an old age-based clean having taken
every file and left the folders. Refused, each stayed for ever and was walked again by every run."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
FAILS = []


def ok(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def husk(p: Path) -> Path:
    for sub in (".git/objects/info", ".git/refs/heads", ".git/hooks", "src/deep", "design"):
        (p / sub).mkdir(parents=True)
    return p


def main():
    base = Path(tempfile.mkdtemp(prefix="selftest_reap_husk_"))
    try:
        root = base / "scratch"
        empty = husk(root / "a" / "emptyhusk")
        filed = husk(root / "b" / "filedhusk")
        (filed / "src" / "deep" / "work.txt").write_text("only copy\n")
        linked = husk(root / "c" / "linkhusk")
        os.symlink("/nowhere", linked / "design" / "link")
        gitfile = husk(root / "d" / "gitfilehusk")
        (gitfile / ".git" / "ORIG_HEAD").write_text("0" * 40 + "\n")
        # A link to a real folder: os.walk and a following is_dir() both call it a directory.
        (base / "outside" / "sub").mkdir(parents=True)
        dirlinked = husk(root / "e" / "dirlinkhusk")
        os.symlink(base / "outside", dirlinked / "design" / "link")
        (base / "empty" / "infrastructure" / "state" / "ledger" / "events").mkdir(parents=True)
        (base / "empty" / "infrastructure" / "state" / "items").mkdir()
        env = {k: v for k, v in os.environ.items() if not k.startswith(("SCRATCH_REAP_", "RM_RUN_TMP"))}
        env.update(SCRATCH_REAP_ROOTS=str(root), SCRATCH_REAP_SCAN=str(root), SCRATCH_REAP_CORPUS=str(base / "empty"),
                   SCRATCH_REAP_MIRRORS=str(base / "empty"), SCRATCH_REAP_STATE=str(base / "state"), SCRATCH_REAP_TMP="",
                   SCRATCH_REAP_TRANSCRIPTS=str(base / "empty"), SCRATCH_REAP_DISK_PATH=str(base),
                   SCRATCH_REAP_TTL_HOURS="0", LEFTOVERS_ARCHIVE_ROOT=str(base / "archive"), RM_UNDER_SELFTEST="1")
        r = subprocess.run([sys.executable, str(HERE / "scratch_reap.py"), "--apply", "--json"], env=env,
                           capture_output=True, text=True, timeout=600)
        ok(not empty.exists(), "a husk with directories only is removed")
        ok((filed / "src" / "deep" / "work.txt").exists(), "a husk holding a file stays")
        ok(os.path.islink(linked / "design" / "link"), "a husk holding a link stays")
        ok((gitfile / ".git" / "ORIG_HEAD").exists(), "a husk holding a file inside .git stays")
        ok(os.path.islink(dirlinked / "design" / "link"), "a husk holding a link to a folder stays")
        if FAILS:
            print((r.stdout + r.stderr)[-3000:])
        else:
            rec = json.loads((base / "state" / "last_run.json").read_text())
            ok(rec["counts"] == {"DELETED": 1, "REFUSE": 4}, "one removed, four refused (%r)" % rec["counts"])
    finally:
        shutil.rmtree(base, ignore_errors=True)
    print("%d failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
