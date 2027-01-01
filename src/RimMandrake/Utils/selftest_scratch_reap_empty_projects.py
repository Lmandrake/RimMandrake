#!/usr/bin/env python3
"""selftest_scratch_reap_empty_projects.py — the reap removes an old, empty Claude project folder
(~/.seat-tmp/<SEAT>/claude-<uid>/<project>), and nothing that holds anything
(RIMMANDRAKE_GUARDIAN_S_SCRATCH_REAPER_RUNS_FOR_HOURS_FIND).

It removed a finished session's folder and never the project folder above it: 7,563 stood in Archmagi's seat folder on
2027-01-01, listed again by every run."""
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


def run(base: Path, ttl: str) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("SCRATCH_REAP_", "RM_RUN_TMP"))}
    env.update(SCRATCH_REAP_ROOTS=str(base / "seat-tmp"), SCRATCH_REAP_SCAN=str(base / "seat-tmp"),
               SCRATCH_REAP_CORPUS=str(base / "corpus"), SCRATCH_REAP_MIRRORS=str(base / "corpus"),
               SCRATCH_REAP_STATE=str(base / "state"), SCRATCH_REAP_TMP="", SCRATCH_REAP_TRANSCRIPTS=str(base / "corpus"),
               SCRATCH_REAP_DISK_PATH=str(base), SCRATCH_REAP_TTL_HOURS=ttl, SEAT_TMP_ROOT=str(base / "seat-tmp"),
               LEFTOVERS_ARCHIVE_ROOT=str(base / "archive"), RM_UNDER_SELFTEST="1")
    r = subprocess.run([sys.executable, str(HERE / "scratch_reap.py"), "--apply"], env=env, capture_output=True,
                       text=True, timeout=600)
    try:
        return json.loads((base / "state" / "last_run.json").read_text())
    except (OSError, ValueError):
        print((r.stdout + r.stderr)[-2000:])
        return {}


def main():
    base = Path(tempfile.mkdtemp(prefix="selftest_reap_projects_"))
    try:
        for sub in ("ledger/events", "items"):
            (base / "corpus" / "infrastructure" / "state" / sub).mkdir(parents=True)
        tree = base / "seat-tmp" / "BENCH" / "claude-1000"
        empty, kept = tree / "-home-x-rm-picture-judge-abc", tree / "-home-x-work"
        empty.mkdir(parents=True)
        (kept / "notes").mkdir(parents=True)
        (kept / "notes" / "only.txt").write_text("only copy\n")
        rec = run(base, "24")
        ok(empty.is_dir() and rec.get("empty_projects") == 0, "an empty project folder younger than the line stays")
        rec = run(base, "0")
        ok(not empty.exists() and rec.get("empty_projects") == 1, "an old empty one is removed (%r)" % rec.get("empty_projects"))
        ok((kept / "notes" / "only.txt").exists(), "one that holds anything stays")
        ok(tree.is_dir(), "and the claude-<uid> folder itself stays")
    finally:
        shutil.rmtree(base, ignore_errors=True)
    print("%d failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
