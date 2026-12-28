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


def a_family_by_pattern(td: Path, origin: Path):
    """One pattern names each lander clone, the next one too. Guardian, 2026-12-27: lander-g came an hour after lander-a to
    lander-f were named one by one, and it held 15 GB that no name covered."""
    disk = td / "disk3"
    (disk / "scratch").mkdir(parents=True)
    old = [clone(origin, disk / n) for n in ("lander-a", "lander-g", "lander-b-pass", ".reaping-4242-lander-c")]
    young = clone(origin, disk / "lander-h")
    families = [
        ("archive-*", clone(origin, disk / "archive-idle"), clone(origin, disk / "archives-idle")),
        ("worker-[ab]", clone(origin, disk / "worker-a"), clone(origin, disk / "worker-c")),
    ]
    for c in old + [c for _, match, neighbor in families for c in (match, neighbor)]:
        age(c)
    os.environ.update(SCRATCH_REAP_ROOTS=str(disk / "scratch"), SCRATCH_REAP_SCAN=str(disk),
                      SCRATCH_REAP_CLONES=os.pathsep.join(str(disk / pattern)
                                                          for pattern in ["lander-?", *(p for p, _, _ in families)]))
    rc, rows = run_reaper("--apply")
    v = {k: r["verdict"] for k, r in rows.items()}
    os.environ.pop("SCRATCH_REAP_CLONES")
    check(rc == 0 and all(v.get(c.name) == "DELETED" and not c.exists() for c in (old[0], old[1], old[3])),
          f"a pattern judges each clone of the family, and one renamed aside (rc={rc}, {v})")
    check(v.get("lander-h") == "YOUNG" and young.exists(), f"the age rule holds for a clone a pattern finds ({v})")
    check("lander-b-pass" not in v and old[2].exists(), f"a folder the pattern does not match is not judged ({v})")
    for pattern, match, neighbor in families:
        check(v.get(match.name) == "DELETED" and not match.exists(), f"{pattern} reaps its idle match ({v})")
        check(neighbor.name not in v and neighbor.exists(), f"{pattern} leaves its idle nonmatching neighbor ({v})")


def own_unit_line(td: Path, origin: Path):
    """The list itself stands in the reaper's own drop-in, and the reaper reads the units for clones in use. Guardian's first
    real run (2026-12-27 6:22 AM PST) refused all six named clones: "90-stevedesktop.conf names 'runs/reclamation_hs'"."""
    disk, home = td / "disk2", td / "home"
    (disk / "scratch").mkdir(parents=True)
    listed, worked_in = clone(origin, disk / "idle_listed"), clone(origin, disk / "listed_but_worked_in")
    own_workdir = clone(origin, disk / "listed_but_own_workdir")
    for c in (listed, worked_in, own_workdir):
        age(c)
    units = home / ".config/systemd/user"
    (units / "rm-scratch-reap.service.d").mkdir(parents=True)
    names = os.pathsep.join(map(str, (listed, worked_in, own_workdir)))
    (units / "rm-scratch-reap.service.d/90-host.conf").write_text(
        f"[Service]\nEnvironment=SCRATCH_REAP_CLONES={names}\nWorkingDirectory={own_workdir}\n")
    (units / "rm-other.service").write_text(f"[Service]\nWorkingDirectory={worked_in}\n")
    os.environ.update(SCRATCH_REAP_ROOTS=str(disk / "scratch"), SCRATCH_REAP_SCAN=str(disk), SCRATCH_REAP_CLONES=names)
    corpus, was = os.environ.pop("SCRATCH_REAP_CORPUS"), (R.HOME, R.DEFAULT_CORPUS)
    R.HOME, R.DEFAULT_CORPUS = home, [Path(corpus)]          # no SCRATCH_REAP_CORPUS: the run reads the units, as the timer does
    try:
        rc, rows = run_reaper("--apply")
    finally:
        (R.HOME, R.DEFAULT_CORPUS), os.environ["SCRATCH_REAP_CORPUS"] = was, corpus
    v = {k: (r["verdict"], r["why"]) for k, r in rows.items()}
    check(rc == 0 and v.get("idle_listed", ("",))[0] == "DELETED" and not listed.exists(),
          f"the reaper's own SCRATCH_REAP_CLONES line is no use of the clone (rc={rc}, {v.get('idle_listed')})")
    check(v.get("listed_but_worked_in", ("",))[0] == "REFUSE" and worked_in.exists(),
          f"a clone that a unit works in stays, listed or not ({v.get('listed_but_worked_in')})")
    check(v.get(own_workdir.name, ("",))[0] == "REFUSE" and own_workdir.exists(),
          f"the reaper still honors WorkingDirectory in its own drop-in ({v.get(own_workdir.name)})")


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
        a_family_by_pattern(td, origin)
        own_unit_line(td, origin)
    print(f"{len(T.FAILS)} failed" + (": " + "; ".join(T.FAILS) if T.FAILS else " (ALL PASS)"))
    return 1 if T.FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
