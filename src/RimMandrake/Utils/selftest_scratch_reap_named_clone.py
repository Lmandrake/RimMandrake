#!/usr/bin/env python3
"""selftest_scratch_reap_named_clone.py - SCRATCH_REAP_CLONES: a clone that stands alone in a folder that is no reap root is
judged by its own name (RIMMANDRAKE_KEEP_GUARDIAN_S_SECOND_WORK_DISK_FROM_FILLING). On 2026-12-27 Guardian's ~/rmbig read 0 MB
free while ~/rmbig/cdr_old, a clone idle for 5 days, held 7.6 GB there: its folder ~/rmbig also holds live runs, so it can be
no root, and a root itself is refused. Throwaway fixtures; the live-process gate is stubbed as in the sibling tests.
"""
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import selftest_scratch_reap as T  # noqa: E402
from selftest_own_dirs import own_dir  # noqa: E402
from selftest_scratch_reap import R, age, check, clone, commit, git, run_reaper  # noqa: E402


def cases(td: Path, origin: Path):
    disk = td / "disk"                     # as ~/rmbig: live work and one idle clone side by side; no reap root
    root = disk / "scratch"
    root.mkdir(parents=True)
    (td / "archive").mkdir()
    named, beside, young = (clone(origin, disk / n) for n in ("idle_named", "idle_unnamed", "young_named"))
    crashed = clone(origin, disk / ".reaping-4242-idle_named")      # a killed run left it renamed aside
    guarded = clone(origin, td / "protected" / "named_but_protected")
    for c in (named, beside, crashed, guarded):
        age(c)
    os.environ.update(SCRATCH_REAP_ROOTS=str(root), SCRATCH_REAP_SCAN=str(disk), LEFTOVERS_ARCHIVE_ROOT=str(td / "archive"),
                      SCRATCH_REAP_CLONES=os.pathsep.join(map(str, (named, young, guarded, disk / "gone_before"))))
    rc, rows = run_reaper("--apply")
    v = {k: r["verdict"] for k, r in rows.items()}
    check(rc == 0, f"the run succeeds (rc={rc})")
    check(v.get("idle_named") == "DELETED" and not named.exists(), f"an idle clone named in SCRATCH_REAP_CLONES goes ({v})")
    check(v.get(crashed.name) == "DELETED" and not crashed.exists(), f"what a killed run renamed aside goes too ({v})")
    check(v.get("young_named") == "YOUNG" and young.exists(), f"the age rule holds for a named clone ({v})")
    check("idle_unnamed" not in v and beside.exists(), f"a clone beside it that nobody named is not judged ({v})")
    check(v.get("named_but_protected") == "REFUSE" and guarded.exists(), f"a protected path stays, named or not ({v})")
    check("gone_before" not in v, f"a name that is gone is no row ({v})")
    os.environ.pop("SCRATCH_REAP_CLONES")
    age(young)
    _rc, rows = run_reaper("--apply")
    check(young.exists() and "young_named" not in rows, "with no name set, nothing outside the roots is judged")


def main() -> int:
    lock = None if os.environ.get("SCRATCH_REAP_SELFTEST_ONCE") else T.serial_lock()   # noqa: F841 (held for the run)
    with own_dir("scratch_reap_named_clone", dir="/tmp") as tds:
        td = Path(tds)
        os.environ.update(GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t",
                          GIT_CONFIG_GLOBAL="/dev/null")
        origin = td / "origin.git"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
        seed = clone(origin, td / "seed")
        commit(seed, "a.txt", "a")
        git(seed, "push", "-q", "origin", "HEAD:main")
        st = td / "corpus/infrastructure/state"
        for x in ("handoffs", "ledger/events", "items/closed"):
            (st / x).mkdir(parents=True)
        (st / "canon.yml").write_text("start_savegame: x.rws\n")
        (td / "tr/-proj").mkdir(parents=True)
        (td / "protected").mkdir()
        os.environ.update(SCRATCH_REAP_CORPUS=str(td / "corpus"), SCRATCH_REAP_STATE=str(td / "state"), SCRATCH_REAP_TTL_HOURS="24",
                          SCRATCH_REAP_MIRRORS=str(origin), SCRATCH_REAP_TRANSCRIPTS=str(td / "tr"),
                          SCRATCH_REAP_PROTECTED=str(td / "protected"))
        R.Ctx.global_holds = lambda self: []
        cases(td, origin)
    print(f"{len(T.FAILS)} failed" + (": " + "; ".join(T.FAILS) if T.FAILS else " (ALL PASS)"))
    return 1 if T.FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
