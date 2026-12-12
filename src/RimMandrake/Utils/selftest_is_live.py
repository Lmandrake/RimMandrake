#!/usr/bin/env python3
"""selftest_is_live.py: one "is this thing live?" test for every reaper (RIMMANDRAKE_CLEAN_ONE_LIVE_TEST_FOR_EVERY_REAPER;
page design/specs/2026-12-11-one-live-test/boundary.md). One case for each promise of the page:

  a-done-items-note-keeps-no-clone        a done item's note that names a clone does not keep the clone
  a-dead-tests-marked-dir-is-a-fixture    a seat-tmp folder whose owner marker names a gone process is a fixture
  the-three-signals-read-three-answers    item_state, process_state and judge
  every-named-reaper-reads-one-live-test  scratch_reap, selftest_own_dirs and detached_helper decide through is_live

The first two are the two open entries of class 2 of design/specs/2026-12-02-brittle-tools-cleanup/record.md; both read
red on the parent of the fix. Pure: temp trees, real git, a child process; no live ledger, no real seat tmp.
`--case <name>` runs one case."""
import argparse
import contextlib
import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "rimflow")]
import scratch_reap as R  # noqa: E402
import selftest_own_dirs as O  # noqa: E402

FAILS = []
ENV_KEYS = ("SCRATCH_REAP_ROOTS", "SCRATCH_REAP_STATE", "SCRATCH_REAP_TMP", "SCRATCH_REAP_CORPUS")
GIT_ENV = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        FAILS.append(what)


@contextlib.contextmanager
def env(**kv):
    saved = {k: os.environ.get(k) for k in ENV_KEYS}
    os.environ.update(kv)
    try:
        yield
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def iso(t):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def git(d, *a, check_=True):
    return subprocess.run(["git", "-C", str(d), *a], check=check_, env=GIT_ENV, capture_output=True, text=True)


def gone_pid():
    """-> (pid, start) of a process that ran and was reaped: provably gone."""
    p = subprocess.Popen(["true"])
    start = None
    with contextlib.suppress(OSError, IndexError):
        start = open(f"/proc/{p.pid}/stat").read().rpartition(")")[2].split()[19]
    p.wait()
    return p.pid, start


# ---------------------------------------------------------------- a-done-items-note-keeps-no-clone

def t_a_done_items_note_keeps_no_clone():
    """The entry of 2026-12-04: a PROGRESS note on a done item named scratch/BENCH/cx-…, and the reaper refused the clone."""
    now = time.time()
    clone = Path("/home/mandrake/rm/scratch/BENCH/cx-selftest-is-live-old-job-1796149974")
    sess = Path("/home/mandrake/.seat-tmp/BENCH/claude-1001/proj/44d031a5-88e0-4c82-ac45-9d1da5906ad8")
    with tempfile.TemporaryDirectory(prefix="selftest_is_live_corpus_") as td:
        st = Path(td) / "infrastructure" / "state"
        shard = st / "ledger" / "events" / "BENCH.jsonl"
        shard.parent.mkdir(parents=True)
        (st / "items" / "closed").mkdir(parents=True)
        (st / "items" / "closed" / "DONE_PROSE_ITEM_ONE.md").write_text("# done\n")
        (st / "items" / "OPEN_PROSE_ITEM_ONE.md").write_text("# open\n")

        def note(item, path, ago=3600):
            return json.dumps({"seat": "BENCH", "event": "note", "id": item, "ts": iso(now - ago),
                               "text": "PROGRESS: theory: ... | reading: idle clone %s | next: ..." % path})

        def life(item, event, ago):
            return json.dumps({"seat": "BENCH", "event": event, "id": item, "ts": iso(now - ago)})

        def pins(lines, path, kind):
            shard.write_text("\n".join(lines) + "\n")
            R._CORPUS, R._VOCAB = None, None
            if hasattr(R, "_ENDED"):
                R._ENDED = None
            with env(SCRATCH_REAP_CORPUS=td):
                return R.ledger_mentions(path, kind, now)

        got = pins([note("DONE_PROSE_ITEM_ONE", clone)], clone, "clone")
        check(got == [], "a-done-items-note-keeps-no-clone: a note on an item whose prose is closed keeps no clone (%r)" % got)
        got = pins([life("LEDGER_DONE_ITEM_ONE", "claim", 9000), note("LEDGER_DONE_ITEM_ONE", clone),
                    life("LEDGER_DONE_ITEM_ONE", "close", 1800)], clone, "clone")
        check(got == [], "a-done-items-note-keeps-no-clone: a note on an item whose last ledger event is close keeps no "
                         "clone (%r)" % got)
        got = pins([note("OPEN_PROSE_ITEM_ONE", clone)], clone, "clone")
        check(bool(got), "a-done-items-note-keeps-no-clone: the same note on an open item keeps the clone")
        got = pins([life("LEDGER_REOPENED_ITEM_ONE", "close", 9000), note("LEDGER_REOPENED_ITEM_ONE", clone),
                    life("LEDGER_REOPENED_ITEM_ONE", "claim", 1800)], clone, "clone")
        check(bool(got), "a-done-items-note-keeps-no-clone: a note on an item claimed again after its close keeps the clone")
        got = pins([note("UNPLACED_ITEM_ONE", clone)], clone, "clone")
        check(bool(got), "a-done-items-note-keeps-no-clone: a note on an item the corpus cannot place keeps the clone")
        got = pins([note("DONE_PROSE_ITEM_ONE", sess)], sess, "session")
        check(bool(got), "a-done-items-note-keeps-no-clone: a done item's note that names a session still keeps the "
                         "session (selftest_scratch_reap_session_stamp's meaning)")
        # the closed item's own prose names the clone: no pin for a clone either
        (st / "items" / "closed" / "DONE_PROSE_ITEM_ONE.md").write_text("# done\nidle clone %s\n" % clone)
        got = pins([], clone, "clone")
        check(got == [], "a-done-items-note-keeps-no-clone: a closed item's prose that names a clone keeps no clone (%r)"
              % got)
        R._CORPUS, R._VOCAB = None, None
        if hasattr(R, "_ENDED"):
            R._ENDED = None


# ---------------------------------------------------------------- a-dead-tests-marked-dir-is-a-fixture

def conflicted_repo(d: Path):
    """A repo stopped in a merge conflict: an unmerged index, as a self-test cut mid-merge leaves it."""
    d.mkdir(parents=True)
    git(d, "init", "-q", "-b", "main")
    (d / "a.py").write_text("x = 0\n")
    git(d, "add", "-A")
    git(d, "commit", "-qm", "base")
    git(d, "checkout", "-qb", "side")
    (d / "a.py").write_text("x = 1\n")
    git(d, "commit", "-qam", "side")
    git(d, "checkout", "-q", "main")
    (d / "a.py").write_text("x = 2\n")
    git(d, "commit", "-qam", "main")
    git(d, "merge", "side", check_=False)


def mark(d: Path, pid, start):
    d.mkdir(parents=True, exist_ok=True)
    (d / O.MARK).write_text(json.dumps({"pid": pid, "start": start, "path": str(d), "tag": "gemini_scan_census"}))


def fake_ctx(now):
    ctx = R.Ctx.__new__(R.Ctx)
    ctx.now = now
    ctx.live = type("L", (), {"blind": [], "taken": now, "users": lambda self, p: []})()
    ctx.borrows = type("B", (), {"hold": [], "of": lambda self, p: []})()
    ctx.mounted = lambda p: []
    ctx.global_holds = lambda: []
    return ctx


def t_a_dead_tests_marked_dir_is_a_fixture():
    """The entry of 2026-12-04: selftest_gemini_scan_census.py, cut, left gscensus_* with an unmerged repo in a seat's
    tmp, and the reaper's run ended "pipe/a.py is unmerged"."""
    with tempfile.TemporaryDirectory(prefix="selftest_is_live_seat_") as td:
        seat = Path(td) / ".seat-tmp" / "CONDUCTOR"
        dead = seat / "gscensus_gi4tmfie"
        live = seat / "gscensus_livelive"
        plain = seat / "gscensus_unmarked"
        in_tmp = Path(td) / "tmp" / "gscensus_intmp000"
        pid, start = gone_pid()
        mark(dead, pid, start)
        conflicted_repo(dead / "pipe")
        mark(in_tmp, pid, start)
        conflicted_repo(in_tmp / "pipe")
        mark(live, os.getpid(), O.proc_start(os.getpid()))
        conflicted_repo(live / "pipe")
        conflicted_repo(plain / "pipe")
        unmerged = git(dead / "pipe", "ls-files", "-u").stdout.strip()
        check(bool(unmerged), "a-dead-tests-marked-dir-is-a-fixture: the fixture's repo holds an unmerged index")
        with env(SCRATCH_REAP_ROOTS=os.pathsep.join([str(Path(td) / ".seat-tmp"), str(Path(td) / "tmp")]),
                 SCRATCH_REAP_STATE=str(Path(td) / "state"),
                 SCRATCH_REAP_TMP=str(Path(td) / "tmp")):
            fx = set(R.fixture_dirs())
            check(dead in fx, "a-dead-tests-marked-dir-is-a-fixture: a marked folder of any name is a fixture folder")
            clones = {p for k, p in R.candidates() if k == "clone"}
            check(dead / "pipe" not in clones,
                  "a-dead-tests-marked-dir-is-a-fixture: its repo is no clone row, so its unmerged index fails no run")
            check(not R.handed_over(dead), "a-dead-tests-marked-dir-is-a-fixture: it is not handed to the clone judgment")
            check(in_tmp in fx and in_tmp / "pipe" not in clones,
                  "a-dead-tests-marked-dir-is-a-fixture: the same holds in the /tmp backstop root")
            check(plain / "pipe" in clones,
                  "a-dead-tests-marked-dir-is-a-fixture: an unmarked folder of the same shape stays a clone row")
            fresh = R.sweep_fixtures(fake_ctx(time.time()), True, 0)
            check(dead.exists() and in_tmp.exists(),
                  "a-dead-tests-marked-dir-is-a-fixture: a newly abandoned fixture is kept (%r)" % fresh)
            if not (dead.exists() and in_tmp.exists()):
                return
            for p in (dead, live, in_tmp):
                for f in p.rglob("*"):
                    os.utime(f, (time.time() - 3 * 86400,) * 2, follow_symlinks=False)
                os.utime(p, (time.time() - 3 * 86400,) * 2)
            saved = R.CTIME_COUNTS
            R.CTIME_COUNTS = False
            try:
                out = R.sweep_fixtures(fake_ctx(time.time()), True, 0)
            finally:
                R.CTIME_COUNTS = saved
            check(not dead.exists(), "a-dead-tests-marked-dir-is-a-fixture: the sweep removes it a day after its last "
                                     "change (%r)" % out)
            check(not in_tmp.exists(), "a-dead-tests-marked-dir-is-a-fixture: and removes the one in /tmp")
            check(live.exists(), "a-dead-tests-marked-dir-is-a-fixture: the same folder whose owner lives is held")
            check(not out["failed"], "a-dead-tests-marked-dir-is-a-fixture: the sweep fails nothing (%r)" % out["failed"])


# ---------------------------------------------------------------- the-three-signals-read-three-answers

def t_the_three_signals_read_three_answers():
    try:
        import is_live as L                                            # noqa: PLC0415
    except ImportError as e:
        check(False, "the-three-signals-read-three-answers: is_live imports (%s)" % e)
        return
    me = os.getpid()
    check(L.process_state(me) == L.LIVE, "the-three-signals-read-three-answers: this process reads LIVE")
    check(L.process_state(me, L.proc_start(me)) == L.LIVE,
          "the-three-signals-read-three-answers: this process with its own start time reads LIVE")
    pid, start = gone_pid()
    check(L.process_state(pid, start) == L.NOT_LIVE, "the-three-signals-read-three-answers: a reaped child reads NOT_LIVE")
    check(L.process_state(me, "1") == L.NOT_LIVE,
          "the-three-signals-read-three-answers: a pid with another start time (reused) reads NOT_LIVE")
    z = subprocess.Popen(["true"])
    try:
        for _ in range(200):
            if L.proc_state_letter(z.pid) == "Z":
                break
            time.sleep(0.01)
        check(L.process_state(z.pid) == L.NOT_LIVE, "the-three-signals-read-three-answers: a zombie reads NOT_LIVE")
    finally:
        z.wait()
    with tempfile.TemporaryDirectory(prefix="selftest_is_live_proc_") as td:
        os.makedirs(os.path.join(td, "77"))
        os.mkdir(os.path.join(td, "77", "stat"))                      # a stat that cannot be read as a file
        check(L.process_state(77, proc_root=td) == L.COULD_NOT_LOOK,
              "the-three-signals-read-three-answers: an unreadable stat reads COULD_NOT_LOOK")
    last = L.lifecycle([json.dumps({"event": "close", "id": "A_ONE", "ts": "2026-12-01T00:00:00Z"}),
                        json.dumps({"event": "claim", "id": "B_ONE", "ts": "2026-12-01T00:00:00Z"}),
                        json.dumps({"event": "close", "id": "C_ONE", "ts": "2026-12-01T00:00:00Z"}),
                        json.dumps({"event": "live", "id": "C_ONE", "ts": "2026-12-02T00:00:00Z"})])
    check(L.item_state("A_ONE", last) == L.NOT_LIVE, "the-three-signals-read-three-answers: a closed item reads NOT_LIVE")
    check(L.item_state("B_ONE", last) == L.LIVE, "the-three-signals-read-three-answers: a claimed item reads LIVE")
    check(L.item_state("C_ONE", last) == L.LIVE,
          "the-three-signals-read-three-answers: an item live again after its close reads LIVE")
    check(L.item_state("D_ONE", last) == L.COULD_NOT_LOOK,
          "the-three-signals-read-three-answers: an item the ledger does not name reads COULD_NOT_LOOK")
    with tempfile.TemporaryDirectory(prefix="selftest_is_live_items_") as td:
        items = Path(td)
        (items / "closed").mkdir()
        (items / "closed" / "B_ONE.md").write_text("x")
        (items / "A_ONE.md").write_text("x")
        check(L.item_state("A_ONE", last, items) == L.LIVE,
              "the-three-signals-read-three-answers: live prose reads LIVE whatever the ledger says")
        check(L.item_state("B_ONE", last, items) == L.NOT_LIVE,
              "the-three-signals-read-three-answers: closed prose reads NOT_LIVE")
        with patch.object(Path, "stat", side_effect=PermissionError("items cannot be searched")):
            check(L.item_state("A_ONE", last, items) == L.COULD_NOT_LOOK,
                  "the-three-signals-read-three-answers: unreadable items override a ledger close")
    check(L.judge(L.NOT_LIVE, L.LIVE) == L.LIVE, "the-three-signals-read-three-answers: judge: any LIVE is LIVE")
    check(L.judge(L.NOT_LIVE, L.COULD_NOT_LOOK) == L.COULD_NOT_LOOK,
          "the-three-signals-read-three-answers: judge: could not look holds over not live")
    check(L.judge(L.NOT_LIVE, L.NOT_LIVE) == L.NOT_LIVE, "the-three-signals-read-three-answers: judge: all NOT_LIVE")
    check(L.judge() == L.COULD_NOT_LOOK, "the-three-signals-read-three-answers: judge of no signal could not look")


# ---------------------------------------------------------------- every-named-reaper-reads-one-live-test

def t_every_named_reaper_reads_one_live_test():
    try:
        import is_live as L                                            # noqa: PLC0415
    except ImportError as e:
        check(False, "every-named-reaper-reads-one-live-test: is_live imports (%s)" % e)
        return
    import detached_helper as DH                                       # noqa: PLC0415
    me = os.getpid()
    ident = {"pid": me, "start": O.proc_start(me), "path": "/x"}
    check(O.alive(ident) is True and DH._alive(me) is True,
          "every-named-reaper-reads-one-live-test: this process reads alive in selftest_own_dirs and detached_helper")
    saved = L.process_state
    L.process_state = lambda *a, **k: L.NOT_LIVE
    try:
        check(O.alive(ident) is False, "every-named-reaper-reads-one-live-test: selftest_own_dirs.alive decides through "
                                       "is_live.process_state")
        check(DH._alive(me) is False, "every-named-reaper-reads-one-live-test: detached_helper._alive decides through "
                                      "is_live.process_state")
    finally:
        L.process_state = saved
    with tempfile.TemporaryDirectory(prefix="selftest_is_live_ended_") as td:
        shard = Path(td) / "infrastructure" / "state" / "ledger" / "events" / "BENCH.jsonl"
        shard.parent.mkdir(parents=True)
        (Path(td) / "infrastructure" / "state" / "items").mkdir()
        shard.write_text(json.dumps({"event": "claim", "id": "E_ONE", "ts": "2026-12-01T00:00:00Z"}) + "\n")
        R._CORPUS, R._VOCAB = None, None
        R._ENDED = None
        saved = L.lifecycle
        L.lifecycle = lambda lines: {"E_ONE": ("2026-12-02T00:00:00Z", "close")}
        try:
            with env(SCRATCH_REAP_CORPUS=td):
                got = R.ended_items()
        finally:
            L.lifecycle = saved
            R._CORPUS, R._VOCAB, R._ENDED = None, None, None
        check(got == {"E_ONE"}, "every-named-reaper-reads-one-live-test: scratch_reap.ended_items reads is_live.lifecycle "
                                "(%r)" % (got,))


def main(argv=None) -> int:
    cases = {
        "a-done-items-note-keeps-no-clone": t_a_done_items_note_keeps_no_clone,
        "a-dead-tests-marked-dir-is-a-fixture": t_a_dead_tests_marked_dir_is_a_fixture,
        "the-three-signals-read-three-answers": t_the_three_signals_read_three_answers,
        "every-named-reaper-reads-one-live-test": t_every_named_reaper_reads_one_live_test,
    }
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--case", choices=sorted(cases), help="run one case")
    a = ap.parse_args(argv)
    for name, fn in cases.items():
        if a.case in (None, name):
            try:
                fn()
            except Exception as e:                                     # a case that crashes fails, the rest still run
                check(False, "%s: crashed: %s: %s" % (name, type(e).__name__, e))
    print("%d failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
