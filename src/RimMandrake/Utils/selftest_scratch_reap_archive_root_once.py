#!/usr/bin/env python3
"""Selftest: a reap pass reads its archive root once, and a root it cannot read refuses the rows that need it, not the
unit (RIMMANDRAKE_SLIM_SCRATCH_REAP_MEMORY_EIGHT_GIG_EVERY_HOUR; page design/specs/2026-12-01-reap-archive-root-once/
boundary.md).

On Archmagi the reap of 2026-12-01 1:17 AM PST ended with one failure: its call of ~/dev/Lodestar/bin/lib/agent_storage.py
(on drvfs) died with OSError [Errno 12] Cannot allocate memory, so /home/mandrake/.seat-tmp/BENCH/tmpza8ifnsv was not
archived and the unit exited 1. Every ARCHIVE row and the end-of-run manifest started that subprocess again.

Each case's name is a promise of the page. The agent storage read is stubbed; git and the reap itself are real.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import selftest_scratch_reap as T  # noqa: E402
from selftest_own_dirs import own_dir  # noqa: E402
from selftest_scratch_reap import R, age, check, clone, clone_old, commit, git, run_reaper  # noqa: E402

ENOMEM_EXIT = ("leftovers: cannot read agent storage from /home/mandrake/dev/Lodestar/bin/lib/agent_storage.py: "
               "OSError: [Errno 12] Cannot allocate memory: '/home/mandrake/dev/Lodestar/bin/lib'")


class Storage:
    """A stand-in for leftovers.default_archive_root: fails its first `fails` calls as agent_storage.py did."""

    def __init__(self, root: Path, fails: int):
        self.root, self.fails, self.calls = root, fails, 0

    def __call__(self):
        self.calls += 1
        if self.calls <= self.fails:
            raise SystemExit(ENOMEM_EXIT)
        return str(self.root)


def plant(s: Path, origin: Path, tag: str) -> tuple[Path, Path, Path]:
    """Two old clones that each hold an untracked file (ARCHIVE) and one old clean clone (DELETE)."""
    out = []
    for name in (f"{tag}_dirty_a", f"{tag}_dirty_b"):
        c = clone_old(origin, s / name)
        (c / "only_here.txt").write_text("the only copy\n")
        age(c)
        out.append(c)
    clean = clone_old(origin, s / f"{tag}_clean")
    age(clean)
    return out[0], out[1], clean


def with_storage(stub: Storage, *args):
    real, real_sleep = R.leftovers.default_archive_root, R.time.sleep
    R.leftovers.default_archive_root = stub
    R.time.sleep = lambda s: None           # the retry's waits are not under test
    try:
        return run_reaper("--apply", *args)
    finally:
        R.leftovers.default_archive_root, R.time.sleep = real, real_sleep


def last_run(td: Path) -> dict:
    return json.loads((td / "state" / "last_run.json").read_text())


def t_the_root_is_read_once_a_pass(td: Path, s: Path, origin: Path, archive: Path):
    a, b, clean = plant(s, origin, "once")
    stub = Storage(archive, 0)
    rc, rows = with_storage(stub)
    check(rc == 0 and rows["once_dirty_a"]["verdict"] == "DELETED" and rows["once_dirty_b"]["verdict"] == "DELETED"
          and rows["once_dirty_a"].get("archive") and rows["once_dirty_b"].get("archive"),
          "the-root-is-read-once-a-pass: both dirty clones are archived and deleted (rc %s)" % rc)
    check(stub.calls == 1, "the-root-is-read-once-a-pass: two archives and the run manifest read agent storage once "
          "(read %d times)" % stub.calls)


def t_a_short_root_failure_is_retried(td: Path, s: Path, origin: Path, archive: Path):
    a, b, clean = plant(s, origin, "short")
    stub = Storage(archive, 1)
    rc, rows = with_storage(stub)
    check(rc == 0 and rows["short_dirty_a"]["verdict"] == "DELETED" and rows["short_dirty_a"].get("archive"),
          "a-short-root-failure-is-retried: one ENOMEM on the read, then the archive lands (rc %s, %s)"
          % (rc, rows["short_dirty_a"]["verdict"]))
    check(stub.calls == 2, "a-short-root-failure-is-retried: read twice, once failed (read %d times)" % stub.calls)


def t_a_lasting_root_failure_fails_the_rows_not_the_unit(td: Path, s: Path, origin: Path, archive: Path):
    a, b, clean = plant(s, origin, "lasting")
    stub = Storage(archive, 10 ** 6)
    try:
        rc, rows = with_storage(stub)
    except Exception as e:  # noqa: BLE001 - the case is that the run does not die
        check(False, "a-lasting-root-failure-fails-the-rows-not-the-unit: the run died: %s: %s" % (type(e).__name__, e))
        return
    for name, c in (("lasting_dirty_a", a), ("lasting_dirty_b", b)):
        r = rows[name]
        check(r["verdict"] == "REFUSE" and c.exists() and "Cannot allocate memory" in " ".join(r["why"]),
              "a-lasting-root-failure-fails-the-rows-not-the-unit: %s stays, refused with the cause (%s: %s)"
              % (name, r["verdict"], (r["why"] or ["?"])[0][:160]))
    check(rows["lasting_clean"]["verdict"] == "DELETED" and not clean.exists(),
          "a-lasting-root-failure-fails-the-rows-not-the-unit: a clone that needs no archive still goes")
    rec = last_run(td)
    check(rc == 0 and rec.get("ok") is True and not rec.get("failures"),
          "a-lasting-root-failure-fails-the-rows-not-the-unit: the unit exits 0 (rc %s, failures %s)"
          % (rc, rec.get("failures")))
    check("Cannot allocate memory" in str(rec.get("archive_root_error")),
          "a-lasting-root-failure-fails-the-rows-not-the-unit: the run record names the cause once (%s)"
          % str(rec.get("archive_root_error"))[:120])
    check(stub.calls <= len(getattr(R, "ROOT_READ_WAITS_S", ())) + 1,
          "a-lasting-root-failure-fails-the-rows-not-the-unit: the failed read is not repeated per row (read %d times)"
          % stub.calls)
    manifests = list((td / "state" / "manifests").glob("run-*.manifest.json")) if (td / "state" / "manifests").is_dir() else []
    check(any("lasting_clean" in m.read_text() for m in manifests),
          "a-lasting-root-failure-fails-the-rows-not-the-unit: the run manifest lands in the state dir instead")
    shutil.rmtree(a)
    shutil.rmtree(b)


def t_the_unit_holds_a_memory_line():
    """The repo unit's MemoryHigh line: selftest_scratch_reap_unit_priority.py check (2) reads it."""
    r = subprocess.run([sys.executable, str(Path(__file__).resolve().parent / "selftest_scratch_reap_unit_priority.py")],
                       capture_output=True, text=True)
    lines = [ln for ln in r.stdout.splitlines() if ln.startswith(("PASS (2)", "FAIL (2)"))]
    check(r.returncode == 0 and len(lines) == 2 and all(ln.startswith("PASS") for ln in lines),
          "the-unit-holds-a-memory-line: MemoryHigh between 1G and 4G, its danger named (%s)" % "; ".join(lines))


def t_the_alarm_names_the_held_item():
    """signal_watch names the item alarms.json holds for SCRATCH_DIRTY_<END>, never the rule's bare base."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "rimflow"))
    import signal_watch as SW
    held = {"SCRATCH_DIRTY_END:disk.scratch_dirty_end": {"name": "OPS_SCRATCH_DIRT_MEASURE_AT_END_YOGQ",
                                                         "item": "OPS_SCRATCH_DIRT_MEASURE_AT_END_YOGQ"}}
    got = SW.sanity_item(held, "end") if hasattr(SW, "sanity_item") else ""
    check(got == "item OPS_SCRATCH_DIRT_MEASURE_AT_END_YOGQ", "the-alarm-names-the-held-item: %r" % got)
    none = SW.sanity_item({}, "end") if hasattr(SW, "sanity_item") else ""
    check("none held yet" in none and "SCRATCH_DIRTY_END" in none,
          "the-alarm-names-the-held-item: with none held it says so and names the rule (%r)" % none)


def main() -> int:
    lock = None if os.environ.get("SCRATCH_REAP_SELFTEST_ONCE") else T.serial_lock()   # noqa: F841 - held to the end
    with own_dir("scratch_reap_archive_root_once", dir="/tmp") as tds:
        td = Path(tds)
        os.environ.update(GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t",
                          GIT_CONFIG_GLOBAL="/dev/null")
        os.environ.pop("LEFTOVERS_ARCHIVE_ROOT", None)          # the stub stands in for agent storage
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
        root = td / "r_root_once"
        s = root / "S"
        s.mkdir(parents=True)
        archive = td / "archive"
        archive.mkdir()
        os.environ.update(SCRATCH_REAP_ROOTS=str(root), SCRATCH_REAP_SCAN=str(root), SCRATCH_REAP_CORPUS=str(td / "corpus"),
                          SCRATCH_REAP_STATE=str(td / "state"), SCRATCH_REAP_TTL_HOURS="24", SCRATCH_REAP_MIRRORS=str(origin),
                          SCRATCH_REAP_TRANSCRIPTS=str(td / "tr"), SCRATCH_REAP_PROTECTED=str(td / "protected"))
        R.Ctx.global_holds = lambda self: []
        t_the_root_is_read_once_a_pass(td, s, origin, archive)
        t_a_short_root_failure_is_retried(td, s, origin, archive)
        t_a_lasting_root_failure_fails_the_rows_not_the_unit(td, s, origin, archive)
    t_the_unit_holds_a_memory_line()
    t_the_alarm_names_the_held_item()
    print("FAILED: " + "; ".join(T.FAILS) if T.FAILS else "ALL PASS")
    return 1 if T.FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
