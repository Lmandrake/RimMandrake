#!/usr/bin/env python3
"""selftest_take_clone_half_made.py - a launch never fails because a pool clone's checkout is incomplete
(RIMMANDRAKE_REPLACE_HALF_MADE_POOL_CLONE_LAUNCH_FAILED_THRICE; design/specs/2026-11-23-half-made-pool-clone/boundary.md).

Real git in a temp dir: an origin with a ./sync at its root, pool clones of it damaged in each way, and take_clone run on
each. Only scratch_clone.py is faked (it refuses an existing path and else `git clone`s origin, as the real one does);
./sync and every git call run for real. Prints the cases it read."""
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import detached_helper as DH  # noqa: E402

FAILS = []
CASES = [0]


def check(ok, msg):
    CASES[0] += 1
    print(("ok   " if ok else "FAIL ") + msg)
    if not ok:
        FAILS.append(msg)


def git(cwd, *a):
    r = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd, capture_output=True,
                       text=True)
    assert r.returncode == 0, (a, r.stderr)
    return r.stdout


class World:
    """origin + pool/clones; `runner` is what take_clone is given."""

    def __init__(self, tmp):
        self.origin = os.path.join(tmp, "origin")
        self.pool = os.path.join(tmp, "pool")
        self.retired = os.path.join(tmp, "retired-trees")
        os.makedirs(self.origin)
        os.makedirs(os.path.join(self.pool, "clones"))
        git(self.origin, "init", "-q", "-b", "main")
        with open(os.path.join(self.origin, "sync"), "w") as fh:
            fh.write("#!/bin/sh\nexit 0\n")
        os.chmod(os.path.join(self.origin, "sync"), 0o755)
        for i in range(12):
            with open(os.path.join(self.origin, "f%02d.txt" % i), "w") as fh:
                fh.write("file %d\n" % i)
        git(self.origin, "add", "-A")
        git(self.origin, "commit", "-q", "-m", "origin")
        self.scratch_calls = 0

    def dest(self, item):
        return os.path.join(self.pool, "clones", item + ".det")

    def runner(self, argv, **kw):
        if "scratch_clone.py" in " ".join(argv):
            self.scratch_calls += 1
            dest = os.path.join(self.pool, "clones", argv[argv.index("--name") + 1])
            if os.path.exists(dest):        # the real scratch_clone: RuntimeError(f"{dest} already exists")
                return subprocess.CompletedProcess(argv, 1, "", "%s already exists" % dest)
            git(self.pool, "clone", "-q", self.origin, dest)
            return subprocess.CompletedProcess(argv, 0, "made", "")
        return subprocess.run(argv, **kw)

    def whole_clone(self, item):
        d = self.dest(item)
        git(self.pool, "clone", "-q", self.origin, d)
        return d

    def take(self, item):
        os.environ["RM_DETACHED_POOL"] = self.pool
        os.environ["RM_RETIRED_TREES"] = self.retired
        try:
            return DH.take_clone(item, runner=self.runner)
        except Exception as e:  # noqa: BLE001
            return None, "RAISED %s: %s" % (type(e).__name__, e)
        finally:
            os.environ.pop("RM_DETACHED_POOL", None)
            os.environ.pop("RM_RETIRED_TREES", None)

    def parked(self, item):
        return (self.aside(self.retired, item)
                + self.aside(os.path.join(self.pool, "clones"), item + ".det.")
                + self.aside(os.path.join(self.pool, "retired-trees"), item))

    def usable(self, d):
        return bool(d) and os.path.isfile(os.path.join(d, "sync")) and os.path.isfile(os.path.join(d, "f05.txt"))

    def aside(self, root, item):
        if not os.path.isdir(root):
            return []
        return [n for n in os.listdir(root) if n.startswith(item)]


def t_a_complete_clone_is_reused_unchanged(w):
    d = w.whole_clone("A_COMPLETE")
    ino = os.stat(d).st_ino
    got, line = w.take("A_COMPLETE")
    check(got == d and w.usable(got) and os.stat(d).st_ino == ino and line.startswith("reused ") and
          w.scratch_calls == 0 and not w.aside(os.path.join(w.pool, "clones"), "A_COMPLETE.det.") and
          not w.aside(w.retired, "A_COMPLETE"),
          "complete clone: reused unchanged, nothing moved, no new clone (%s)" % line[:80])


def case_half_no_work(w):
    # the failure that happened: a checkout that died partway: HEAD set, no files, no index, no ./sync
    d = w.dest("B_HALF")
    git(w.pool, "clone", "-q", "--no-checkout", w.origin, d)
    check(not os.path.exists(os.path.join(d, "sync")), "half-made fixture has no ./sync")
    got, line = w.take("B_HALF")
    side = w.parked("B_HALF")
    check(got == d and w.usable(got) and not line.startswith("RAISED"),
          "half-made clone holding no work: the launch ends with a usable clone (%s)" % line[:160])
    check(not side,
          "half-made clone holding no work: deleted, nothing parked beside the pool or in retired-trees (%s)" % side)
    check("half-made" in line and "\n" not in line.strip(), "half-made clone: said in one line (%s)" % line[:160])


def case_half_files_deleted_no_work(w):
    # index populated, working tree emptied (23,639 files missing): deletions alone are not work
    d = w.whole_clone("C_DELETED")
    for n in os.listdir(d):
        if n != ".git":
            os.remove(os.path.join(d, n))
    got, line = w.take("C_DELETED")
    check(got == d and w.usable(got),
          "half-made (every file deleted): usable clone, nothing sent to retired-trees (%s)" % line[:120])
    side = w.parked("C_DELETED")
    check(not side, "half-made (every file deleted): the old checkout is deleted, none parked (%s)" % side)


def case_half_with_commit(w):
    d = w.whole_clone("D_COMMIT")
    with open(os.path.join(d, "mine.txt"), "w") as fh:
        fh.write("local work\n")
    git(d, "add", "mine.txt")
    git(d, "commit", "-q", "-m", "local commit origin lacks")
    sha = git(d, "rev-parse", "HEAD").strip()
    os.remove(os.path.join(d, "sync"))
    got, line = w.take("D_COMMIT")
    kept = w.aside(w.retired, "D_COMMIT")
    holds = bool(kept) and subprocess.run(["git", "cat-file", "-e", sha], cwd=os.path.join(w.retired, kept[0]),
                                          capture_output=True).returncode == 0
    check(got == d and w.usable(got) and "mine.txt" not in os.listdir(got),
          "half-made clone with a local commit: fresh clone used (%s)" % line[:120])
    check(holds, "half-made clone with a local commit: moved to retired-trees with the commit intact (%s)" % kept)


def case_half_with_changed_file(w):
    d = w.whole_clone("E_CHANGED")
    with open(os.path.join(d, "f03.txt"), "w") as fh:
        fh.write("edited by a run\n")
    os.remove(os.path.join(d, "sync"))
    got, line = w.take("E_CHANGED")
    kept = w.aside(w.retired, "E_CHANGED")
    edited = bool(kept) and open(os.path.join(w.retired, kept[0], "f03.txt")).read() == "edited by a run\n"
    check(got == d and w.usable(got) and edited,
          "half-made clone with a changed file: edit kept in retired-trees, fresh clone used (%s)" % line[:120])


def case_half_with_untracked_file(w):
    d = w.whole_clone("F_UNTRACKED")
    with open(os.path.join(d, "notes.md"), "w") as fh:
        fh.write("not committed\n")
    os.remove(os.path.join(d, "sync"))
    got, line = w.take("F_UNTRACKED")
    kept = w.aside(w.retired, "F_UNTRACKED")
    check(got == d and w.usable(got) and kept and os.path.isfile(os.path.join(w.retired, kept[0], "notes.md")),
          "half-made clone with an untracked file: kept in retired-trees (%s)" % line[:120])


def case_half_with_corrupt_git(w):
    # .git exists so git is consulted, but git cannot read it (exits 128, empty stdout): unreadable git counts as work
    d = w.dest("F2_BADGIT")
    os.makedirs(os.path.join(d, ".git"))
    with open(os.path.join(d, ".git", "HEAD"), "w") as fh:
        fh.write("corrupt\n")
    got, line = w.take("F2_BADGIT")
    kept = w.aside(w.retired, "F2_BADGIT")
    beside = w.aside(os.path.join(w.pool, "clones"), "F2_BADGIT.det.")
    check(got == d and w.usable(got) and kept and not beside and
          os.path.isdir(os.path.join(w.retired, kept[0], ".git")),
          "half-made clone with unreadable .git: counts as work and kept in retired-trees (%s)" % line[:120])


def t_a_directory_with_no_git_is_moved_aside_and_replaced(w):
    d = w.dest("G_NOGIT")
    os.makedirs(os.path.join(d, "sub"))
    with open(os.path.join(d, "sub", "x.txt"), "w") as fh:
        fh.write("x\n")
    got, line = w.take("G_NOGIT")
    kept = w.aside(w.retired, "G_NOGIT")
    check(got == d and w.usable(got) and kept and os.path.isfile(os.path.join(w.retired, kept[0], "sub", "x.txt")),
          "directory with no .git: contents moved to retired-trees, fresh clone made (%s)" % line[:120])
    d = w.dest("H_EMPTYDIR")
    os.makedirs(d)
    got, line = w.take("H_EMPTYDIR")
    check(got == d and w.usable(got) and not w.parked("H_EMPTYDIR"),
          "empty directory with no .git: fresh clone made, nothing parked (%s)" % line[:120])


def t_a_stale_lock_file_never_blocks_a_launch(w):
    d = w.whole_clone("I_LOCK")
    code = ("import sys; sys.path.insert(0, %r); import detached_helper as D\n"
            "with D.clone_lock(%r): pass\n") % (HERE, d)
    subprocess.run([sys.executable, "-c", code], check=True)       # the holder ran and died, the file stays
    check(os.path.exists(DH.clone_lock_path(d)), "stale lock fixture: the lock file is left behind")
    t0 = time.time()
    got = None
    with DH.clone_lock(d):      # the dead holder's file never blocks (flock dies with its holder)
        got, line = w.take("I_LOCK")
    check(got == d and w.usable(got) and time.time() - t0 < 30,
          "stale lock file, holder dead: the launch is not blocked (%.1f s)" % (time.time() - t0))


def t_a_half_made_clone_is_replaced_not_failed(w):
    case_half_no_work(w)
    case_half_files_deleted_no_work(w)


def case_half_with_unreadable_git(w):
    d = w.dest("F2_UNREADABLE_GIT")
    git(w.pool, "clone", "-q", "--no-checkout", w.origin, d)

    def broken_git(argv, **kw):
        if argv[:2] == ["git", "status"]:
            return subprocess.CompletedProcess(argv, 128, "", "fatal: corrupt index")
        return w.runner(argv, **kw)

    os.environ["RM_DETACHED_POOL"] = w.pool
    os.environ["RM_RETIRED_TREES"] = w.retired
    try:
        got, line = DH.take_clone("F2_UNREADABLE_GIT", runner=broken_git)
    finally:
        os.environ.pop("RM_DETACHED_POOL", None)
        os.environ.pop("RM_RETIRED_TREES", None)
    kept = w.aside(w.retired, "F2_UNREADABLE_GIT")
    side = w.aside(os.path.join(w.pool, "clones"), "F2_UNREADABLE_GIT.det.")
    check(got == d and w.usable(got) and len(kept) == 1 and not side,
          "half-made clone with unreadable git answer: counts as work, kept in retired-trees (%s)" % line[:120])


def t_a_half_made_clone_holding_work_is_never_destroyed(w):
    case_half_with_commit(w)
    case_half_with_changed_file(w)
    case_half_with_untracked_file(w)
    case_half_with_corrupt_git(w)
    case_half_with_unreadable_git(w)


def t_a_test_never_writes_the_real_retired_trees(w):
    # the failure that happened (2026-12-01..08): a selftest that named no RM_RETIRED_TREES left twelve
    # SOME_ITEM_TO_BUILD.det.halfcheckout-<time> folders in the agent storage root's retired-trees. Here the "real" root is
    # a fixture (AGENT_STORAGE_ROOT), and a clone holding work is set aside with no RM_RETIRED_TREES named.
    fake_root = os.path.join(os.path.dirname(w.pool), "agent-storage")
    os.makedirs(fake_root)
    d = w.dest("K_NO_RETIRED_ENV")
    git(w.pool, "clone", "-q", "--no-checkout", w.origin, d)
    with open(os.path.join(d, "untracked.txt"), "w") as fh:
        fh.write("work\n")
    saved = {k: os.environ.pop(k, None) for k in ("RM_RETIRED_TREES", "AGENT_STORAGE_ROOT")}
    os.environ["AGENT_STORAGE_ROOT"] = fake_root
    os.environ["RM_DETACHED_POOL"] = w.pool
    try:
        root = DH.retired_trees_root()
        got, line = DH.take_clone("K_NO_RETIRED_ENV", runner=w.runner)
    finally:
        for k in ("RM_DETACHED_POOL", "AGENT_STORAGE_ROOT"):
            os.environ.pop(k, None)
        for k, v in saved.items():
            if v is not None:
                os.environ[k] = v
    real = os.path.join(fake_root, "retired-trees")
    kept = [n for r in (root, os.path.join(w.pool, "retired-trees")) for n in w.aside(r, "K_NO_RETIRED_ENV")]
    check(not os.listdir(fake_root) and not root.startswith(fake_root) and w.usable(got) and len(kept) == 1,
          "a-test-never-writes-the-real-retired-trees: a test naming no RM_RETIRED_TREES sets aside into %s, not %s; "
          "the real one holds %s (%s)" % (root, real, os.listdir(fake_root), line[:120]))


def t_a_half_made_clone_is_never_copied_to_another_disk(w):
    """The measured case (2026-12-09, Archmagi): retired-trees on another filesystem than the pool; the move must be a rename
    on the pool's own disk, never a file-by-file copy."""
    import shutil
    shm = tempfile.mkdtemp(prefix="half_made_other_fs_", dir="/dev/shm") if os.path.isdir("/dev/shm") else None
    if shm is None or os.stat(shm).st_dev == os.stat(w.pool).st_dev:
        check(False, "UNMEASURED: no second filesystem here (/dev/shm) to plant the cross-device case")
        return
    d = w.whole_clone("L_OTHERFS")
    with open(os.path.join(d, "notes.md"), "w") as fh:
        fh.write("not committed\n")
    os.remove(os.path.join(d, "sync"))
    old_retired, copied = w.retired, []
    real_copytree, real_copy2 = shutil.copytree, shutil.copy2
    shutil.copytree = lambda *a, **k: copied.append(a) or real_copytree(*a, **k)
    shutil.copy2 = lambda *a, **k: copied.append(a) or real_copy2(*a, **k)
    w.retired = os.path.join(shm, "retired-trees")
    try:
        got, line = w.take("L_OTHERFS")
    finally:
        shutil.copytree, shutil.copy2 = real_copytree, real_copy2
        shutil.rmtree(shm, ignore_errors=True)
        w.retired = old_retired
    kept = w.aside(os.path.join(w.pool, "retired-trees"), "L_OTHERFS")
    check(not copied, "retired-trees on another filesystem: no file is copied (%d copy call(s))" % len(copied))
    check(got == d and w.usable(got) and kept and
          os.path.isfile(os.path.join(w.pool, "retired-trees", kept[0], "notes.md")) and
          os.path.isdir(os.path.join(w.pool, "retired-trees", kept[0], ".git")) and
          "retired-trees" in line and "\n" not in line.strip(),
          "retired-trees on another filesystem: the work is renamed into <pool>/retired-trees, whole, said in one line (%s)"
          % line[:160])


def t_a_disk_that_cannot_be_read_is_could_not_look_not_another_disk(w):
    """_same_filesystem: an os.stat that fails is neither "same disk" nor "another disk" (could-not-look); the half-made clone
    stays on the pool's own disk and the line says the disk could not be read."""
    import probe_result as PR
    same = DH._same_filesystem(w.pool, os.path.join(w.pool, "never-made", "deeper"))
    check(isinstance(same, PR.Answer) and same.kind == "value" and same.value is True, "a readable disk: value(True) (%r)" % (same,))
    d = w.whole_clone("L_STATFAIL")
    with open(os.path.join(d, "notes.md"), "w") as fh:
        fh.write("not committed\n")
    os.remove(os.path.join(d, "sync"))
    real_stat, real_same, armed = os.stat, DH._same_filesystem, []

    def stat(p, *a, **k):
        if armed and os.fspath(p) == d:
            raise OSError("planted: cannot stat")
        return real_stat(p, *a, **k)

    def same(*a, **k):      # the stat fails only inside the disk question, not in the clone checks around it
        os.stat = stat
        armed.append(1)
        try:
            return real_same(*a, **k)
        finally:
            armed.clear()
            os.stat = real_stat
    DH._same_filesystem = same
    try:
        blind = same(d, w.retired)
        got, line = w.take("L_STATFAIL")
    finally:
        DH._same_filesystem = real_same
        os.stat = real_stat
    check(getattr(blind, "kind", None) == "could_not_look" and "planted" in (blind.cause or ""),
          "a stat that fails: could_not_look naming the cause, not False (%r)" % (blind,))
    kept = w.aside(os.path.join(w.pool, "retired-trees"), "L_STATFAIL")
    check(got == d and kept and os.path.isfile(os.path.join(w.pool, "retired-trees", kept[0], "notes.md")) and
          "COULD NOT LOOK" in line and "\n" not in line.strip(),
          "a stat that fails: the work is kept whole on the pool's disk and the line says COULD NOT LOOK (%s)" % line[:200])


def t_a_launch_says_what_it_does_before_a_slow_step(w):
    import contextlib
    import io
    orig_runner = w.runner

    def take_recording(item):
        err = io.StringIO()
        seen = {}

        def spy(argv, **kw):
            if "scratch_clone.py" in " ".join(argv) and "checkout" not in seen:
                seen["checkout"] = err.getvalue()
            elif argv[:1] == ["./sync"] and "sync" not in seen:
                seen["sync"] = err.getvalue()
            elif argv[:2] == ["git", "status"] and "aside" not in seen:
                seen["aside"] = err.getvalue()
            return orig_runner(argv, **kw)

        w.runner = spy
        try:
            with contextlib.redirect_stderr(err):
                got, line = w.take(item)
        finally:
            w.runner = orig_runner
        return got, line, err.getvalue(), seen

    got, _line, _all, seen = take_recording("M_QUIET")       # a fresh clone: the slow step is the checkout
    before_checkout = seen.get("checkout", "")
    check(got and "M_QUIET" in before_checkout and len(before_checkout.strip().splitlines()) >= 1,
          "a fresh clone: one line on stderr names it before the checkout (%r)" % before_checkout[:120])

    w.whole_clone("O_QUIET_SYNC")                             # a reused clone: the slow step is ./sync
    got, _line, _all, seen = take_recording("O_QUIET_SYNC")
    before_sync = seen.get("sync", "")
    check(got and "O_QUIET_SYNC" in before_sync and "sync" in before_sync.lower() and
          len(before_sync.strip().splitlines()) >= 1,
          "a reused clone: one line on stderr names it before ./sync (%r)" % before_sync[:120])

    d = w.dest("N_QUIET2")
    git(w.pool, "clone", "-q", "--no-checkout", w.origin, d)
    got, _line, _all, seen = take_recording("N_QUIET2")
    before_aside = seen.get("aside", "")
    before_checkout = seen.get("checkout", "")
    check(got and "half-made" in before_aside,
          "a half-made clone: a line on stderr before it is set aside (%r)" % before_aside[:120])
    check("N_QUIET2" in before_checkout and len(before_checkout.strip().splitlines()) >= 2,
          "a half-made clone: a line on stderr before its fresh checkout (%r)" % before_checkout[:120])
    w.whole_clone("O_QUIET_REUSE")
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        got, _ = w.take("O_QUIET_REUSE")
    check(got and "syncing" in err.getvalue() and "O_QUIET_REUSE" in err.getvalue(),
          "a reused clone: a line on stderr before its ./sync (%r)" % err.getvalue()[:120])


def t_a_half_made_clone_holding_no_work_is_deleted_never_parked(w):
    # the user's order, 2026-12-20: "delete old things period don't just move aside". Three shapes of no work.
    # (1) an empty .git and nothing else: what a test fixture leaves (twelve in the real retired-trees, 2026-12-01..08)
    d = w.dest("M_EMPTYGIT")
    os.makedirs(os.path.join(d, ".git"))
    got, line = w.take("M_EMPTYGIT")
    check(got == d and w.usable(got) and not w.parked("M_EMPTYGIT") and "deleted" in line,
          "an empty .git and nothing else: deleted, nothing parked anywhere (%s)" % line[:140])
    # (2) a checkout of deletions only, with a read-only member: still deleted whole
    d = w.whole_clone("M_READONLY")
    os.remove(os.path.join(d, "sync"))
    os.chmod(os.path.join(d, ".git", "objects"), 0o500)
    got, line = w.take("M_READONLY")
    check(got == d and w.usable(got) and not w.parked("M_READONLY") and "deleted" in line, "a read-only member: the checkout is still deleted (%s)" % line[:140])
    # (3) the line for one holding work says so, and the work stays whole
    d = w.whole_clone("M_WORK")
    with open(os.path.join(d, "notes.md"), "w") as fh:
        fh.write("not committed\n")
    os.remove(os.path.join(d, "sync"))
    got, line = w.take("M_WORK")
    check("HOLDS WORK" in line and "KEPT" in line and w.aside(w.retired, "M_WORK"),
          "a clone holding work: kept, and the line says it holds work (%s)" % line[:160])
    # (4) nothing of any of it reached the real retired-trees: a fixture root stands in for it
    fake_root = os.path.join(os.path.dirname(w.pool), "agent-storage-m")
    os.makedirs(fake_root)
    os.environ["AGENT_STORAGE_ROOT"] = fake_root
    try:
        d = w.dest("M_EMPTYGIT2")
        os.makedirs(os.path.join(d, ".git"))
        os.environ["RM_DETACHED_POOL"] = w.pool
        DH.take_clone("M_EMPTYGIT2", runner=w.runner)
    finally:
        os.environ.pop("RM_DETACHED_POOL", None)
        os.environ.pop("AGENT_STORAGE_ROOT", None)
    check(not w.parked("M_EMPTYGIT2") and os.listdir(fake_root) == [],
          "a no-work checkout leaves nothing parked with the pool or in agent storage (%s)" % os.listdir(fake_root))


def main():
    with tempfile.TemporaryDirectory(prefix="half_made_clone_") as tmp:
        w = World(tmp)
        t_a_complete_clone_is_reused_unchanged(w)
        t_a_half_made_clone_is_replaced_not_failed(w)
        t_a_half_made_clone_holding_work_is_never_destroyed(w)
        t_a_directory_with_no_git_is_moved_aside_and_replaced(w)
        t_a_stale_lock_file_never_blocks_a_launch(w)
        t_a_half_made_clone_holding_no_work_is_deleted_never_parked(w)
        t_a_test_never_writes_the_real_retired_trees(w)
        t_a_half_made_clone_is_never_copied_to_another_disk(w)
        t_a_disk_that_cannot_be_read_is_could_not_look_not_another_disk(w)
        t_a_launch_says_what_it_does_before_a_slow_step(w)
    print("%s: %d failure(s) of %d checks read (cases: complete, half-made no work, all files deleted, local commit, "
          "changed file, untracked file, no .git (full and empty), stale lock, deleted not parked)"
          % ("FAIL" if FAILS else "PASS", len(FAILS), CASES[0]))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
