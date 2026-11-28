#!/usr/bin/env python3
"""selftest_scratch_reap_runner_tmp.py: a test runner's TMPDIR under ~/.seat-tmp/<SEAT> is the fixture sweep's whole,
and the repos a selftest made inside it are not clone rows (LIVE_RESTORE_RM_SCRATCH_REAP, its third outage).

Measured on Archmagi, 2026-11-28: the rm-scratch-reap run of 10:02 AM PST took 5,534 s (apply 4,430 s) and the reading
last_run.json aged 7,489 s past its 2 h line. Its apply time went to 135 ARCHIVE rows, each a 28 KB git fixture that
selftest_scene_library.py had left (before cf0f3c91d0) inside a store_write_census.py test TMPDIR (census_tmp_*), at up
to 295 s a row. 321 more stood under ~/.seat-tmp/BENCH/census_tmp_*. The census sets TMPDIR=census_tmp_* for the one
selftest it runs, as run_selftests.py sets selftest_run_*, so all inside is that selftest's scratch; the census's own
rmtree never ran because the census was killed.

Proves, on a temp root named .seat-tmp (pure: `git init`, `git commit`):
  * a census_tmp_ dir under ~/.seat-tmp/<SEAT> is a fixture dir, and handed_over() leaves it to the fixture sweep;
  * candidates() lists no clone inside a runner-named dir there (census_tmp_, selftest_run_);
  * sweep_fixtures (dry run, three days on) removes both runner dirs;
  * controls: a clone outside any runner dir stays a clone candidate, and a census_tmp_ dir in /tmp holding a repo is
    still handed to the clone judgment (in /tmp anyone can pick the name).

`--instance <dir>` (a real ~/.seat-tmp/<SEAT>/census_tmp_* dir): copies it whole into a temp ~/.seat-tmp/BENCH and
passes when the copy is a fixture dir and no clone inside it is a candidate; the real dir is only read."""
import contextlib
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "rimflow")]
import scratch_reap as R  # noqa: E402

FAILS = []
ENV_KEYS = ("SCRATCH_REAP_ROOTS", "SCRATCH_REAP_STATE", "SCRATCH_REAP_TMP")


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        FAILS.append(what)


def repo(d: Path):
    """A selftest_scene_library-shaped fixture: tmpXXXXXXXX/{s/*.py, .git} with one commit."""
    (d / "s").mkdir(parents=True)
    (d / "s" / "good.py").write_text("x = 1\n")
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@t")
    for a in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "x"]):
        subprocess.run(["git", "-C", str(d)] + a, check=True, env=env, stdout=subprocess.DEVNULL)


def fake_ctx(now):
    ctx = R.Ctx.__new__(R.Ctx)
    ctx.now = now
    ctx.live = type("L", (), {"blind": [], "taken": now, "users": lambda self, p: []})()
    ctx.borrows = type("B", (), {"hold": [], "of": lambda self, p: []})()
    ctx.mounted = lambda p: []
    return ctx


def with_env(env, fn):
    saved = {k: os.environ.get(k) for k in ENV_KEYS}
    os.environ.update(env)
    try:
        return fn()
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def t_a_census_tmpdir_is_a_fixture_dir(f):
    check(f["census"] in set(R.fixture_dirs()),
          "a-census-tmpdir-is-a-fixture-dir: a census_tmp_ dir under ~/.seat-tmp/<SEAT> is listed")
    check(not R.handed_over(f["census"]),
          "a-census-tmpdir-is-a-fixture-dir: handed_over leaves the census TMPDIR to the fixture sweep")
    check(not R.handed_over(f["runner"]),
          "a-census-tmpdir-is-a-fixture-dir: handed_over leaves a selftest_run_ TMPDIR to the fixture sweep")


def t_a_runner_tmpdir_holds_no_clone_row(f):
    inside = sorted(str(p.relative_to(f["td"])) for p in f["clones"]()
                    if f["census"] in p.parents or f["runner"] in p.parents)
    check(not inside, "a-runner-tmpdir-holds-no-clone-row: no clone inside a runner TMPDIR is a clone candidate (%r)"
          % inside)


def t_the_fixture_sweep_removes_a_runner_tmpdir(f):
    out = R.sweep_fixtures(fake_ctx(time.time() + 3 * 86400), False, 0)
    check(out["removed"] >= 2, "the-fixture-sweep-removes-a-runner-tmpdir: both runner TMPDIRs go three days on (%r)" % out)


def t_a_clone_outside_a_runner_dir_stays_a_clone_row(f):
    check(f["work"] in f["clones"](), "a-clone-outside-a-runner-dir-stays-a-clone-row: it is still a clone candidate")


def t_a_runner_name_in_tmp_proves_nothing(f):
    check(R.handed_over(f["tmp_census"]),
          "a-runner-name-in-tmp-proves-nothing: a census_tmp_ dir in /tmp with a repo goes to the clone judgment")


@contextlib.contextmanager
def fixture():
    """A temp root named .seat-tmp with two runner TMPDIRs, a clone beside them and a census_tmp_ dir in a temp /tmp."""
    with tempfile.TemporaryDirectory(prefix="selftest_runner_tmp_") as td:
        top = Path(td) / ".seat-tmp"
        seat = top / "BENCH"
        f = {"td": td, "census": seat / "census_tmp_ab12cd34", "runner": seat / "selftest_run_zz99yy88",
             "work": seat / "work_clone", "tmp_census": Path(td) / "tmp" / "census_tmp_mm11nn22",
             "clones": lambda: {p for k, p in R.candidates() if k == "clone"}}
        for d in (f["census"] / "tmpq1w2e3r4", f["census"] / "tmpa5s6d7f8", f["runner"] / "tmpz1x2c3v4", f["work"],
                  f["tmp_census"] / "tmpk9j8h7g6"):
            repo(d)
        saved = {k: os.environ.get(k) for k in ENV_KEYS}
        os.environ.update(SCRATCH_REAP_ROOTS=str(top), SCRATCH_REAP_STATE=str(Path(td) / "state"),
                          SCRATCH_REAP_TMP=str(Path(td) / "tmp"))
        try:
            yield f
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


def instance(d: Path):
    """The real dir, copied whole into a temp ~/.seat-tmp/BENCH: the copy is judged, the real dir is only read."""
    import shutil                                                     # noqa: PLC0415
    with tempfile.TemporaryDirectory(prefix="selftest_runner_tmp_") as td:
        top = Path(td) / ".seat-tmp"
        c = top / "BENCH" / d.name
        shutil.copytree(d, c, symlinks=True)
        n = sum(1 for _ in c.rglob(".git"))

        def run():
            check(c in set(R.fixture_dirs()), "a copy of %s is a fixture dir" % d)
            check(not R.handed_over(c), "a copy of %s is left to the fixture sweep" % d)
            inside = [p for k, p in R.candidates() if k == "clone" and c in p.parents]
            check(not inside, "no clone inside a copy of %s is a clone candidate (%d of %d repos are)" % (d, len(inside), n))

        with_env({"SCRATCH_REAP_ROOTS": str(top), "SCRATCH_REAP_STATE": str(Path(td) / "state"),
                  "SCRATCH_REAP_TMP": ""}, run)


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) == 2 and argv[0] == "--instance":
        instance(Path(argv[1]))
    else:
        with fixture() as f:
            t_a_census_tmpdir_is_a_fixture_dir(f)
            t_a_runner_tmpdir_holds_no_clone_row(f)
            t_the_fixture_sweep_removes_a_runner_tmpdir(f)
            t_a_clone_outside_a_runner_dir_stays_a_clone_row(f)
            t_a_runner_name_in_tmp_proves_nothing(f)
    print("%d failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
