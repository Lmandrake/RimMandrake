#!/usr/bin/env python3
"""selftest_ledger_landing.py: a rimflow write lands the paths it wrote (boundary
design/specs/2026-11-22-ledger-write-lands-its-shard/boundary.md). One case per promise, named as the promise.

    python3 src/RimMandrake/rimflow/selftest_ledger_landing.py            the promises, recorded sample included
    python3 src/RimMandrake/rimflow/selftest_ledger_landing.py --all      the equivalence on EVERY event in this tree
    python3 src/RimMandrake/rimflow/selftest_ledger_landing.py --freeze   rewrite the recorded sample from this tree

The end-to-end cases drive the real CLI against a temp clone of a temp bare repo: nothing here touches this repo's
ledger, its origin or any game. The equivalence replays recorded ledger events through `model.append` (a temp ledger)
and compares the shard the new home records with the shard the event lives in, and with what the two old paths named:
the detached brief's prose rule ("the seat's shard; OWNER.jsonl too after --per-ruling, --owner-said or --by-card") and
`detached_helper.publish_command`'s filed-nowhere route (seat shard + OWNER.jsonl, always both).
"""
import collections
import copy
import glob
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
CLI = os.path.join(HERE, "cli.py")
SAMPLE = os.path.join(HERE, "selftest_ledger_landing_recorded.jsonl")
EVENTS_REL = "infrastructure/state/ledger/events"
LEDGER_REL = "infrastructure/state/ledger/events.jsonl"
ITEMS_REL = "infrastructure/state/items"
FLAGS = ("ownerSaid", "byCard", "perRuling")
sys.path.insert(0, os.path.dirname(HERE))
from rimflow import ledger_landing as LL, model  # noqa: E402

FAIL = []
TMP = tempfile.mkdtemp(prefix="selftest_ledger_landing_")


def check(cond, what):
    print(("ok    " if cond else "FAIL  ") + what)
    if not cond:
        FAIL.append(what)


def _genv(**over):
    e = {k: v for k, v in os.environ.items()
         if k not in ("RIMFLOW_SEAT", "AGENT_SEAT", "CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID", "RM_ROLE_UNIT")
         and not k.startswith("GIT_")}
    e.update(GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
    e.update(over)
    return e


def git(cwd, *a):
    r = subprocess.run(["git", "-C", cwd] + list(a), capture_output=True, text=True, env=_genv(), timeout=60)
    if r.returncode:
        raise RuntimeError("git %s: %s" % (" ".join(a), r.stderr))
    return r.stdout.strip()


def fixture(name):
    """-> a clone of a fresh bare repo holding an empty ledger and items folder, pushed."""
    base = os.path.join(TMP, name)
    bare, clone = os.path.join(base, "bare.git"), os.path.join(base, "clone")
    os.makedirs(base)
    git(base, "init", "-q", "--bare", "-b", "main", bare)
    git(base, "clone", "-q", bare, clone)
    os.makedirs(os.path.join(clone, EVENTS_REL))
    os.makedirs(os.path.join(clone, ITEMS_REL, "closed"))
    open(os.path.join(clone, LEDGER_REL), "w").close()
    open(os.path.join(clone, ITEMS_REL, "closed", ".keep"), "w").close()
    git(clone, "add", "-A")
    git(clone, "commit", "-q", "-m", "seed")
    git(clone, "push", "-q", "origin", "HEAD:main")
    return clone


def cli_env(clone):
    return _genv(RIMFLOW_LEDGER=os.path.join(clone, LEDGER_REL), RIMFLOW_ITEMS=os.path.join(clone, ITEMS_REL),
                 RIMFLOW_PROBE="no-reading", RIMFLOW_SCHEDULE=os.path.join(TMP, "no_schedule.json"),
                 RIMFLOW_DRIVER_LOCK="", RM_HOST="archmagi", RIMFLOW_BRIDGE_LOCK=os.path.join(TMP, "bridge.lock"),
                 RIMFLOW_GIT_CWD=clone, RM_FULLTEXT_DIR=os.path.join(TMP, "fulltext"),
                 RM_PUBLISH_SKIP_TREE_CHECKS="", RM_PUBLISH_SKIP_PIPELINE_CHECKS="",
                 PUBLISH_RM_ROOT=TMP)                 # the machine-wide push lock of the fixture's publishes, not the real one


def rimflow(clone, *args):
    r = subprocess.run([sys.executable, CLI] + list(args), capture_output=True, text=True, env=cli_env(clone),
                       cwd=clone, timeout=600, stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout, r.stderr


def landed(clone):
    """-> the paths origin/main's newest commit changed (fetched fresh)."""
    git(clone, "fetch", "-q", "origin")
    return sorted(git(clone, "show", "--no-renames", "--name-only", "--format=", "origin/main").split())


def origin_sha(clone):
    git(clone, "fetch", "-q", "origin")
    return git(clone, "rev-parse", "origin/main")


def seeded(name):
    """-> a fixture clone holding item ITEM_A (BENCH, published) and a ruling item RULING_A to cite."""
    c = fixture(name)
    for iid in ("RIMMANDRAKE_PROBE_LANDING_FIXTURE_ITEM_ONE", "RIMMANDRAKE_PROBE_LANDING_FIXTURE_RULING_ONE"):
        rc, out, err = rimflow(c, "file", iid, "--for", "BENCH", "--seat", "BENCH", "--why", "fixture", "--title", "fixture")
        assert rc == 0, (rc, out, err)
    git(c, "add", "-A")
    git(c, "commit", "-q", "-m", "items")
    git(c, "push", "-q", "origin", "HEAD:main")
    return c


ITEM = "RIMMANDRAKE_PROBE_LANDING_FIXTURE_ITEM_ONE"
RULING = "RIMMANDRAKE_PROBE_LANDING_FIXTURE_RULING_ONE"
SEAT_SHARD = EVENTS_REL + "/BENCH.jsonl"
OWNER_SHARD = EVENTS_REL + "/OWNER.jsonl"


# ---------------------------------------------------------------------------------------------------------------------
def t_publish_lands_exactly_the_written_paths():
    c = seeded("exact")
    rc, out, err = rimflow(c, "note", ITEM, "--text", "plain", "--seat", "BENCH", "--why", "t", "--publish")
    check(rc == 0 and "PUBLISHED " in out, "publish-lands-exactly-the-written-paths: a plain note publishes (rc %d)" % rc)
    check(landed(c) == [SEAT_SHARD], "publish-lands-exactly-the-written-paths: a plain note lands only %s: %s"
          % (SEAT_SHARD, landed(c)))
    rc, out, err = rimflow(c, "note", ITEM, "--text", "ruled", "--per-ruling", RULING, "--why", "t", "--publish")
    check(rc == 0 and "PUBLISHED " in out, "publish-lands-exactly-the-written-paths: a --per-ruling note publishes")
    check(landed(c) == [OWNER_SHARD], "publish-lands-exactly-the-written-paths: a --per-ruling note lands OWNER.jsonl, "
          "the one shard it wrote: %s" % landed(c))
    check(not git(c, "status", "--porcelain", "--", EVENTS_REL), "publish-lands-exactly-the-written-paths: no shard is "
          "left dirty")


def t_a_ledger_write_waits_for_no_peer_and_takes_no_peer_commit():
    import fcntl
    c = seeded("held")
    with open(os.path.join(c, "peer.txt"), "w") as f:
        f.write("a peer's unpublished work\n")
    git(c, "add", "--", "peer.txt")
    git(c, "commit", "-q", "-m", "peer")
    head = git(c, "rev-parse", "HEAD")
    with open(os.path.join(c, ".git", "publish.lock"), "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        old = os.environ.get("PUBLISH_LOCK_TIMEOUT")
        os.environ["PUBLISH_LOCK_TIMEOUT"] = "2"
        try:
            rc, out, err = rimflow(c, "note", ITEM, "--text", "past the lock", "--seat", "BENCH", "--why", "t", "--publish")
        finally:
            os.environ.pop("PUBLISH_LOCK_TIMEOUT") if old is None else os.environ.update(PUBLISH_LOCK_TIMEOUT=old)
    check(rc == 0 and "PUBLISHED " in out and landed(c) == [SEAT_SHARD], "a-ledger-write-waits-for-no-peer-and-takes-no-"
          "peer-commit: lands with the clone's publish lock held, its shard alone: rc %d %s %s" % (rc, landed(c), out[-200:]))
    check(git(c, "rev-parse", "HEAD") == head, "a-ledger-write-waits-for-no-peer-and-takes-no-peer-commit: the held "
          "clone's branch did not move")


def t_records_the_item_prose_a_write_made():
    c = seeded("prose")
    with open(os.path.join(c, ITEMS_REL, ITEM + ".md"), "w") as f:
        f.write("# prose\n")
    git(c, "add", "--", ITEMS_REL + "/" + ITEM + ".md")
    git(c, "commit", "-q", "-m", "prose")
    git(c, "push", "-q", "origin", "HEAD:main")
    rc, out, err = rimflow(c, "close", ITEM, "--no-code", "fixture", "--seat", "BENCH", "--why", "t", "--publish")
    want = sorted([SEAT_SHARD, ITEMS_REL + "/" + ITEM + ".md", ITEMS_REL + "/closed/" + ITEM + ".md"])
    check(rc == 0 and landed(c) == want, "publish-lands-exactly-the-written-paths / records-the-item-prose-a-write-made: "
          "close lands its shard and both sides of the prose move: rc %d %s" % (rc, landed(c)))
    # publish.py's carried_prose_moves would also add the move for a bare shard; the new home must name it itself
    named = next((ln for ln in out.splitlines() if ln.startswith("PUBLISHED ")), "")
    check(all(p in named.split("(", 1)[-1].rstrip(")").split() for p in want) and "carried with the ledger shard" not in out,
          "records-the-item-prose-a-write-made: the landing itself names both sides of the move: %s" % named)


def t_a_plain_write_runs_no_git():
    c = seeded("plain")
    before = origin_sha(c)
    calls = []
    LL.reset()
    real = subprocess.run
    rc, out, err = rimflow(c, "note", ITEM, "--text", "no publish", "--seat", "BENCH", "--why", "t")
    check(rc == 0 and "PUBLISHED" not in out and origin_sha(c) == before,
          "a-plain-write-runs-no-git: a note without --publish lands nothing")
    check(git(c, "status", "--porcelain", "--", EVENTS_REL).endswith("BENCH.jsonl"),
          "a-plain-write-runs-no-git: the shard stays written, dirty")
    # in process: main without --publish never calls land
    sys.path.insert(0, HERE)
    import rimflow.cli as C
    orig = C.ledger_landing.land
    C.ledger_landing.land = lambda *a, **k: calls.append(a) or 0
    try:
        env = cli_env(c)
        drop = ("RIMFLOW_SEAT", "AGENT_SEAT", "CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID", "RM_ROLE_UNIT")
        old = {k: os.environ.get(k) for k in (*env, *drop)}
        for k in drop:
            os.environ.pop(k, None)
        os.environ.update(env)
        try:
            C.main(["note", ITEM, "--text", "in process", "--seat", "BENCH", "--why", "t"])
        finally:
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
    finally:
        C.ledger_landing.land = orig
    check(calls == [] and real is subprocess.run, "a-plain-write-runs-no-git: main() without --publish never lands")


def t_a_failed_landing_is_named():
    c = seeded("failed")
    git(c, "remote", "set-url", "origin", os.path.join(TMP, "no-such-remote.git"))
    rc, out, err = rimflow(c, "note", ITEM, "--text", "x", "--seat", "BENCH", "--why", "t", "--publish")
    check(rc == LL.LANDING_FAILED, "a-failed-landing-is-named: exit %d on an unreachable origin (got %d)"
          % (LL.LANDING_FAILED, rc))
    check("WRITTEN, NOT PUBLISHED" in out and "./publish -m 'ledger: %s note' %s" % (ITEM, SEAT_SHARD) in out,
          "a-failed-landing-is-named: names the cause and the exact command: %s" % out.strip()[-300:])
    with open(os.path.join(c, EVENTS_REL, "BENCH.jsonl")) as f:
        check('"text":"x"' in f.read(), "a-failed-landing-is-named: the write itself stays")
    # unit: a publish that exits 0 but prints no PUBLISHED line is not a landing
    fake = lambda argv, **k: subprocess.CompletedProcess(argv, 0, "no change in the named paths\n", "")  # noqa: E731
    buf = io.StringIO()
    p = os.path.join(c, SEAT_SHARD)
    rc2 = LL.land("note", ITEM, 0, paths=[p], runner=lambda argv, **k: fake(argv) if "publish.py" in " ".join(argv)
                  else subprocess.run(argv, **k), out=buf)
    check(rc2 == LL.LANDING_FAILED, "a-failed-landing-is-named: exit 0 with no PUBLISHED line is a failed landing")
    buf = io.StringIO()
    rc3 = LL.land("note", ITEM, 0, paths=[os.path.join(TMP, "outside", "x.jsonl")], out=buf)
    check(rc3 == LL.LANDING_FAILED and "not in a git clone" in buf.getvalue(),
          "a-failed-landing-is-named: a path outside any clone is named, not landed: %s" % buf.getvalue().strip())


def t_a_failed_move_source_lookup_stops_landing():
    clone = seeded("failed_move_lookup")
    source = os.path.join(clone, ITEMS_REL, ITEM + ".md")
    destination = os.path.join(clone, ITEMS_REL, "closed", ITEM + ".md")
    with open(source, "w") as f:
        f.write("# prose\n")
    git(clone, "add", "--", os.path.relpath(source, clone))
    os.rename(source, destination)
    calls = []

    def runner(argv, **kw):
        if "ls-files" in argv:
            return subprocess.CompletedProcess(argv, 128, "", "fatal: index file corrupt\n")
        if argv[0] == sys.executable:
            calls.append(argv)
            return subprocess.CompletedProcess(argv, 0, "PUBLISHED 1234567\n", "")
        return subprocess.run(argv, **kw)

    buf = io.StringIO()
    rc = LL.land("close", ITEM, paths=[source, destination], runner=runner, out=buf)
    check(rc == LL.LANDING_FAILED and not calls and "index file corrupt" in buf.getvalue()
          and source in buf.getvalue() and os.path.isfile(destination),
          "a-failed-move-source-lookup-stops-landing: rc=%d calls=%r output=%r" % (rc, calls, buf.getvalue()))


def t_a_write_of_nothing_says_so():
    c = seeded("nothing")
    before = origin_sha(c)
    rc, out, err = rimflow(c, "show", ITEM, "--publish")
    check(rc == 0 and "nothing to publish" in out and origin_sha(c) == before,
          "a-write-of-nothing-says-so: a read with --publish says so and lands nothing (rc %d)" % rc)


def t_a_refused_verb_lands_nothing():
    c = seeded("refused")
    before = origin_sha(c)
    rc, out, err = rimflow(c, "note", "RIMMANDRAKE_PROBE_NO_SUCH_ITEM_ANYWHERE_HERE", "--text", "x", "--seat", "BENCH",
                           "--why", "t", "--publish")
    check(rc != 0 and "PUBLISHED" not in out and origin_sha(c) == before,
          "a-refused-verb-lands-nothing: a refused note lands nothing (rc %d)" % rc)
    buf = io.StringIO()
    rc2 = LL.land("note", ITEM, 2, paths=[os.path.join(c, SEAT_SHARD)], out=buf)
    check(rc2 == 2 and "NOT PUBLISHED (the command exited 2)" in buf.getvalue() and SEAT_SHARD in buf.getvalue(),
          "a-refused-verb-lands-nothing: a refusal after a write names the paths and the command")


def t_records_the_shard_each_append_wrote():
    d = os.path.join(TMP, "records")
    os.makedirs(d)
    saved = model.EVENTS
    model.EVENTS = os.path.join(d, "events.jsonl")
    try:
        LL.reset()
        model.append({"seat": "BENCH", "event": "note", "id": "X_Y_Z", "text": "t"})
        model.append({"seat": "OWNER", "event": "game", "state": "UP", "why": "delegated: t"})
        got = [os.path.basename(p) for p in LL.written()]
        check(got == ["BENCH.jsonl", "OWNER.jsonl"], "records-the-shard-each-append-wrote: seat shard, then OWNER.jsonl "
              "for a flagless OWNER event (./game --why): %s" % got)
        LL.reset()
        try:
            model.append({"seat": "NOBODY", "event": "note", "id": "X_Y_Z", "text": "t"})
        except model.LedgerError:
            pass
        check(LL.written() == [], "records-the-shard-each-append-wrote: a refused append records nothing")
    finally:
        model.EVENTS = saved
        LL.reset()
    import importlib.util
    spec = importlib.util.spec_from_file_location("ledger_landing", os.path.join(HERE, "ledger_landing.py"))
    sys.modules["ledger_landing"] = twin = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(twin)
    twin.wrote("/x/y")
    check(LL.written() == ["/x/y"], "records-the-shard-each-append-wrote: both import names share one record")
    LL.reset()
    del sys.modules["ledger_landing"]


def _in_origin(clone, rel):
    git(clone, "fetch", "-q", "origin")
    r = subprocess.run(["git", "-C", clone, "cat-file", "-e", "origin/main:%s" % rel],
                       capture_output=True, text=True, env=_genv(), timeout=60)
    return r.returncode == 0


def t_a_ledger_write_with_a_local_commit_leaves_its_shard_clean():
    """Record.md 2026-12-03 2:00 AM (dd56585dd): rimflow note --publish in a clone with a local commit left BENCH.jsonl M."""
    c = seeded("local_commit")
    wip = os.path.join(c, "wip.cs")
    with open(wip, "w", encoding="utf-8") as f:
        f.write("class Wip {}\n")
    git(c, "add", "--", "wip.cs")
    git(c, "commit", "-q", "-m", "local wip commit")
    with open(wip, "w", encoding="utf-8") as f:
        f.write("class Wip { int x; }\n")
    rc, out, err = rimflow(c, "note", ITEM, "--text", "mid-work note", "--seat", "BENCH", "--why", "t", "--publish")
    check(rc == 0 and "PUBLISHED " in out, "a-ledger-write-with-a-local-commit-leaves-its-shard-clean: note publishes "
          "(rc %d, out %r, err %r)" % (rc, out[-200:], err[-200:]))
    check(landed(c) == [SEAT_SHARD] and not _in_origin(c, "wip.cs"),
          "a-ledger-write-with-a-local-commit-leaves-its-shard-clean: only the shard lands; local commit stays off origin (%s)"
          % landed(c))
    dirty = git(c, "status", "--porcelain", "--", EVENTS_REL)
    check(dirty == "", "a-ledger-write-with-a-local-commit-leaves-its-shard-clean: shard is clean in writer clone (got %r)" % dirty)
    check(open(wip, encoding="utf-8").read() == "class Wip { int x; }\n" and git(c, "show", "HEAD:wip.cs") == "class Wip {}",
          "a-ledger-write-with-a-local-commit-leaves-its-shard-clean: local commit and dirty edit stay intact")
    rc2, out2, _ = rimflow(c, "show", ITEM)
    check(rc2 == 0 and "mid-work note" in out2,
          "a-ledger-write-with-a-local-commit-leaves-its-shard-clean: published note stays readable in the clone")


def t_a_reap_and_return_ledger_write_takes_no_unlanded_commit():
    """Record.md 2026-12-03 9:11 AM: control.py reap -> detached_helper.finish / return_clone and role_clones.land /
    seat_restart.publish_shard must land only the ledger shard(s) via --ledger, never pushing an unlanded local commit."""
    pool_root = os.path.join(TMP, "reap_pool")
    clones_dir = os.path.join(pool_root, "clones")
    os.makedirs(clones_dir, exist_ok=True)
    c_src = seeded("reap_return")
    c = os.path.join(clones_dir, ITEM + ".det")
    shutil.move(c_src, c)
    wip = os.path.join(c, "wip.txt")
    with open(wip, "w", encoding="utf-8") as f:
        f.write("dead run unlanded work\n")
    git(c, "add", "--", "wip.txt")
    git(c, "commit", "-q", "-m", "dead run unlanded commit")

    env = cli_env(c)
    state_dir = os.path.join(TMP, "reap_state")
    os.makedirs(state_dir, exist_ok=True)
    log_path = os.path.join(state_dir, "conductor.md")
    out_path = os.path.join(state_dir, "out.json")
    err_path = os.path.join(state_dir, "err.log")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"result": "stopped mid-run"}, f)
    open(err_path, "w", encoding="utf-8").close()

    seat_sync_py = os.path.join(os.path.dirname(LL.PUBLISH_PY), "seat_sync.py")
    pub_calls = []

    def real_runner(argv, **kw):
        if argv[:1] == ["systemctl"]:
            return subprocess.CompletedProcess(argv, 0, "inactive\n", "")
        run_env = dict(env)
        run_env.update(RM_DISPATCHER_STATE=state_dir, RM_CONDUCTOR_LOG=log_path,
                       RM_CONTROL_DB=os.path.join(state_dir, "control.db"), RM_DETACHED_POOL=pool_root)
        if argv[:1] == ["./publish"]:
            pub_calls.append(list(argv))
            cmd = [sys.executable, LL.PUBLISH_PY] + list(argv[1:])
            return subprocess.run(cmd, cwd=kw.get("cwd", c), capture_output=True, text=True, env=run_env,
                                  timeout=120, stdin=subprocess.DEVNULL)
        if argv[:1] == ["./sync"]:
            cmd = [sys.executable, seat_sync_py] + list(argv[1:])
            return subprocess.run(cmd, cwd=kw.get("cwd", c), capture_output=True, text=True, env=run_env,
                                  timeout=120, stdin=subprocess.DEVNULL)
        if len(argv) >= 2 and os.path.basename(argv[1]) == "cli.py":
            cmd = [sys.executable, CLI] + list(argv[2:])
            return subprocess.run(cmd, cwd=kw.get("cwd", c), capture_output=True, text=True, env=run_env,
                                  timeout=120, stdin=subprocess.DEVNULL)
        return subprocess.run(argv, cwd=kw.get("cwd", c), capture_output=True, text=True, env=run_env,
                              timeout=120, stdin=subprocess.DEVNULL)

    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import detached_helper as DH
    import role_clones as RC
    import run_store as RS
    import seat_restart as SR

    saved_env = {k: os.environ.get(k) for k in ("RM_DISPATCHER_STATE", "RM_CONDUCTOR_LOG", "RM_CONTROL_DB",
                                                "RM_DETACHED_POOL", "RM_HANDOFF_JOURNAL", "RM_RUN_SPEED_LOG",
                                                "PUBLISH_RM_ROOT")}
    os.environ.update(RM_DISPATCHER_STATE=state_dir, RM_CONDUCTOR_LOG=log_path,
                      RM_CONTROL_DB=os.path.join(state_dir, "control.db"), RM_DETACHED_POOL=pool_root,
                      RM_HANDOFF_JOURNAL=os.path.join(state_dir, "handoffs.jsonl"),
                      RM_RUN_SPEED_LOG=os.path.join(state_dir, "run_speed.jsonl"),
                      PUBLISH_RM_ROOT=TMP)
    try:
        unit = "rm-detached-bench-reap-fixture-1"
        DH.write_record({
            "unit": unit, "item": ITEM, "seat": "BENCH", "model": "sonnet", "clone": c, "clone_how": "made fixture",
            "at": 1796300000, "out": out_path, "err": err_path, "status": "running", "state": state_dir,
        }, state_dir)
        rc, text = DH.finish(unit, now=1796300060, env={"SERVICE_RESULT": "killed", "EXIT_CODE": "killed", "EXIT_STATUS": "9"},
                             runner=real_runner)
        check(rc == 0 and not _in_origin(c, "wip.txt") and landed(c) == [SEAT_SHARD],
              "a-reap-and-return-ledger-write-takes-no-unlanded-commit: finish lands only the shard and keeps wip.txt off "
              "origin (rc %d, landed %s, calls %r)" % (rc, landed(c), pub_calls))
        check(git(c, "status", "--porcelain", "--", EVENTS_REL) == "",
              "a-reap-and-return-ledger-write-takes-no-unlanded-commit: finish leaves the shard clean")

        # Return clone: dirty shard + non-empty bundle note both land only the shard, never pushing wip.txt.
        rc_n, _, _ = rimflow(c, "note", ITEM, "--text", "extra dirty note before return", "--seat", "BENCH", "--why", "t")
        assert rc_n == 0
        orig_inspect = RS.inspect_bundle
        RS.inspect_bundle = lambda b: {"bundle": b, "status": "has_work", "commits": 1, "dirty": 0, "untracked": 0, "paths": ["wip.txt"]}
        try:
            def fake_evictor(item, clone_dir, before):
                before(os.path.join(state_dir, "bundle.tar"))
                return os.path.join(state_dir, "bundle.tar"), None
            rc2, text2 = DH.return_clone(unit, now=1796300120, runner=real_runner, evictor=fake_evictor,
                                         busy=lambda _: False, root=state_dir, log_path=log_path, scan=lambda *a, **k: [])
        finally:
            RS.inspect_bundle = orig_inspect
        check(rc2 == 0 and not _in_origin(c, "wip.txt") and landed(c) == [SEAT_SHARD],
              "a-reap-and-return-ledger-write-takes-no-unlanded-commit: return_clone lands dirty shard and bundle note "
              "without pushing wip.txt (rc %d, text %r, landed %s, calls %r)" % (rc2, text2[-200:], landed(c), pub_calls))
        check(len(pub_calls) >= 3 and all("--ledger" in call for call in pub_calls),
              "a-reap-and-return-ledger-write-takes-no-unlanded-commit: finish and return_clone every publish passes --ledger (%r)"
              % (pub_calls,))

        # role_clones.land also routes through --ledger and never pushes wip.txt.
        rc_n2, _, _ = rimflow(c, "note", ITEM, "--text", "role clone note", "--seat", "BENCH", "--why", "t")
        assert rc_n2 == 0
        rc_calls = []

        def rc_runner(argv, **kw):
            if argv[:1] == ["./publish"]:
                rc_calls.append(list(argv))
            return real_runner(argv, **kw)
        res = RC.land(c, "BENCH", runner=rc_runner, tidy=lambda _c, _s: "nothing to land",
                      exists=lambda p: True, leveller=lambda _c: {"state": "skipped"})
        check(res["ok"] and len(rc_calls) == 1 and "--ledger" in rc_calls[0] and not _in_origin(c, "wip.txt"),
              "a-reap-and-return-ledger-write-takes-no-unlanded-commit: role_clones.land uses --ledger and keeps wip.txt off "
              "origin (%r, %r)" % (res, rc_calls))

        # seat_restart.publish_shard also routes through --ledger.
        sr_calls = []
        orig_sr_run = SR.subprocess.run
        SR.subprocess.run = lambda argv, **kw: (sr_calls.append(list(argv)),
                                                subprocess.CompletedProcess(argv, 0, "PUBLISHED 1234567\n", ""))[1]
        try:
            err_sr = SR.publish_shard("BENCH", clone=c)
        finally:
            SR.subprocess.run = orig_sr_run
        check(err_sr is None and len(sr_calls) == 1 and "--ledger" in sr_calls[0],
              "a-reap-and-return-ledger-write-takes-no-unlanded-commit: seat_restart.publish_shard passes --ledger (%r, %r)"
              % (err_sr, sr_calls))
    finally:
        for k, v in saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def t_a_mid_scene_published_note_keeps_identity_and_cleans_the_shard():
    """Record.md 2026-12-02 / 2026-12-03 (batch b8): a real rimflow note --publish mid-scene lands on origin, leaves
    BENCH.jsonl clean, keeps the scene's identity, and lets the next accept pass; an input edit still loses identity."""
    import contextlib
    import runpy
    utils_dir = os.path.dirname(LL.PUBLISH_PY)
    if utils_dir not in sys.path:
        sys.path.insert(0, utils_dir)
    import scene
    import scene_world

    c = seeded("mid_scene")
    mod_rel = "src/RimMandrake/FixtureMod"
    script_rel = mod_rel + "/proof/one.py"
    source_rel = mod_rel + "/Source/Mod.cs"
    tool_rel = "src/RimMandrake/Utils/scene_core.py"
    for rel, content in (
        (script_rel, "import scene\nprint('SCENE RAN', scene.LAUNCH['commit'])\nmid_scene_hook()\n"),
        (source_rel, "class Fixture {}\n"),
        (tool_rel, "# tool\n"),
    ):
        full = os.path.join(c, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(content)
    git(c, "add", "--", script_rel, source_rel, tool_rel)
    git(c, "commit", "-q", "-m", "fixture scene")
    git(c, "push", "-q", "origin", "HEAD:main")

    note_results = []

    def run_accept(hook):
        orig_repo, orig_world = scene_world.REPO, scene.WORLD
        orig_run_path = runpy.run_path
        saved_launch = dict(scene.LAUNCH)
        scene_world.REPO = c
        scene.WORLD = scene_world.RealWorld()
        buf = io.StringIO()
        try:
            def run_script(*args, **kwargs):
                return orig_run_path(*args, init_globals={"mid_scene_hook": hook}, **kwargs)
            runpy.run_path = run_script
            with contextlib.redirect_stdout(buf):
                rc = scene.main(["accept", os.path.join(c, script_rel)])
        finally:
            runpy.run_path = orig_run_path
            scene_world.REPO = orig_repo
            scene.WORLD = orig_world
            scene.LAUNCH.clear()
            scene.LAUNCH.update(saved_launch)
        return rc, buf.getvalue()

    def publish_note():
        note_results.append(rimflow(c, "note", ITEM, "--text", "mid-scene note", "--seat", "BENCH", "--why", "t", "--publish"))

    rc1, out1 = run_accept(publish_note)
    check(len(note_results) == 1 and note_results[0][0] == 0 and "PUBLISHED " in note_results[0][1],
          "a-mid-scene-published-note-keeps-identity-and-cleans-the-shard: mid-scene note published (%r)" % (note_results,))
    check(rc1 == 0 and "has no identity" not in out1,
          "a-mid-scene-published-note-keeps-identity-and-cleans-the-shard: scene kept identity (rc %d, out %r)"
          % (rc1, out1[-200:]))
    dirty = git(c, "status", "--porcelain", "--", EVENTS_REL)
    check(dirty == "", "a-mid-scene-published-note-keeps-identity-and-cleans-the-shard: shard left clean (got %r)" % dirty)
    rc2, out2 = run_accept(lambda: None)
    check(rc2 == 0 and "TREE_NOT_CLEAN" not in out2,
          "a-mid-scene-published-note-keeps-identity-and-cleans-the-shard: next accept runs clean (rc %d)" % rc2)

    def edit_source():
        with open(os.path.join(c, source_rel), "a", encoding="utf-8") as f:
            f.write("// edited mid-scene\n")

    rc3, out3 = run_accept(edit_source)
    check(rc3 == 1 and "has no identity" in out3,
          "a-mid-scene-published-note-keeps-identity-and-cleans-the-shard: input change still loses identity (rc %d)" % rc3)


def t_a_fetch_race_or_blocked_level_after_ledger_landing_is_handled():
    """A transient ref-lock race on the post-push fetch still levels the clone; a genuine block (detached HEAD) prints
    LANDED, CLONE NOT MOVED with its cause instead of silently leaving the shard dirty."""
    import contextlib
    utils_dir = os.path.dirname(LL.PUBLISH_PY)
    if utils_dir not in sys.path:
        sys.path.insert(0, utils_dir)
    import publish as P

    c = seeded("fetch_race")
    rc_n, _, _ = rimflow(c, "note", ITEM, "--text", "race note", "--seat", "BENCH", "--why", "t")
    assert rc_n == 0
    raced = [False]
    orig_run = P.run

    def flaky_fetch(top, *a, **kw):
        if not raced[0] and a[:1] == ("fetch",):
            raced[0] = True
            return subprocess.CompletedProcess(["git", *a], 1, "",
                                               "error: fetching ref refs/remotes/origin/main failed: incorrect old value provided\n")
        return orig_run(top, *a, **kw)

    old_root = os.environ.get("PUBLISH_RM_ROOT")
    orig_rm_root = P.RM_ROOT
    os.environ["PUBLISH_RM_ROOT"] = TMP
    P.RM_ROOT = TMP
    P.run = flaky_fetch
    try:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            sha = P.land_ledger(c, [SEAT_SHARD], "ledger: fetch race test\n")
    finally:
        P.run = orig_run
        P.RM_ROOT = orig_rm_root
        if old_root is None:
            os.environ.pop("PUBLISH_RM_ROOT", None)
        else:
            os.environ["PUBLISH_RM_ROOT"] = old_root
    dirty = git(c, "status", "--porcelain", "--", EVENTS_REL)
    check(bool(sha) and raced[0] and dirty == "",
          "a-fetch-race-or-blocked-level-after-ledger-landing-is-handled: transient fetch ref race retried and shard clean "
          "(sha=%r raced=%r dirty=%r)" % (sha, raced[0], dirty))

    # Detached HEAD: cannot level main, must print LANDED, CLONE NOT MOVED with cause and leave HEAD untouched.
    c2 = seeded("blocked_level")
    head_before = git(c2, "rev-parse", "HEAD")
    git(c2, "checkout", "-q", "--detach", "HEAD")
    rc_d, out_d, err_d = rimflow(c2, "note", ITEM, "--text", "detached note", "--seat", "BENCH", "--why", "t", "--publish")
    check(rc_d == 0 and "PUBLISHED " in out_d and "LANDED, CLONE NOT MOVED" in (out_d + err_d)
          and git(c2, "rev-parse", "HEAD") == head_before and landed(c2) == [SEAT_SHARD],
          "a-fetch-race-or-blocked-level-after-ledger-landing-is-handled: detached HEAD lands shard and reports CLONE NOT MOVED "
          "(rc %d, out %r, err %r)" % (rc_d, out_d[-250:], err_d[-250:]))


# ---------------------------------------------------------------------------------------------------------------------
def shard_of(path):
    return os.path.basename(path)[:-len(".jsonl")]


def old_brief(ev, helper_seat):
    """The detached brief's prose rule, as written (detached_helper.FOOTER before this item)."""
    return {helper_seat} | ({"OWNER"} if any(ev.get(k) for k in FLAGS) else set())


def old_publish_command(ev, helper_seat):
    """detached_helper.publish_command's filed-nowhere route: the launch seat's shard and OWNER.jsonl, always both."""
    return {helper_seat, "OWNER"}


def tree_events():
    for p in sorted(glob.glob(os.path.join(REPO, EVENTS_REL, "*.jsonl"))):
        with open(p, encoding="utf-8") as f:
            for ln in f:
                if ln.strip():
                    yield shard_of(p), json.loads(ln)


def sample_events():
    with open(SAMPLE, encoding="utf-8") as f:
        for ln in f:
            row = json.loads(ln)
            yield row["shard"], row["event"]


def equivalence(rows, label):
    """Replay each recorded event through model.append into a temp ledger; -> counts by class."""
    d = tempfile.mkdtemp(prefix="eq_", dir=TMP)
    saved = model.EVENTS
    model.EVENTS = os.path.join(d, "events.jsonl")
    n = collections.Counter()
    diffs = collections.Counter()
    try:
        for shard, ev in rows:
            n["events"] += 1
            e = model.from_disk(copy.deepcopy(ev))
            helper = model.canonical(e.get("ranBy") or e.get("seat") or "?")
            if helper == "RELENTLESS":
                helper = "BENCH"
            want = shard        # the file it lives in: from_disk folds CONDUCTOR/RELENTLESS back to the key whose shard it is
            LL.reset()
            try:
                model.append(e)
            except model.LedgerError as x:
                n["not replayable (validate refused today: %s)" % type(x).__name__] += 1
                continue
            got = [shard_of(p) for p in LL.written()]
            n["new exact"] += got == [want]
            if got != [want]:
                diffs["NEW differs: in %s, recorded %s (%s)" % (shard, got, e.get("event"))] += 1
            for name, old in (("brief rule", old_brief), ("publish_command", old_publish_command)):
                s = old(ev, helper)
                if want not in s:
                    diffs["OLD %s misses %s.jsonl (%s, no owner flag)" % (name, want, e.get("event"))] += 1
                elif s != {want}:
                    n["OLD %s over-names (harmless)" % name] += 1
    finally:
        model.EVENTS = saved
        LL.reset()
    print("equivalence on %s: %s" % (label, dict(n)))
    for k, v in sorted(diffs.items()):
        print("    %6d  %s" % (v, k))
    return n, diffs


def t_matches_every_recorded_event(rows=None, label="the frozen sample"):
    n, diffs = equivalence(rows if rows is not None else list(sample_events()), label)
    check(n["events"] > 0, "matches-every-recorded-event: the sample is not empty (%d events)" % n["events"])
    replayed = n["events"] - sum(v for k, v in n.items() if k.startswith("not replayable"))
    check(replayed > 0 and n["new exact"] == replayed, "matches-every-recorded-event: the new home records the event's "
          "own shard for %d of %d replayed" % (n["new exact"], replayed))
    check(not any(k.startswith("NEW") for k in diffs), "matches-every-recorded-event: no NEW difference")
    check(any(k.startswith("OLD brief rule misses OWNER.jsonl") for k in diffs) or label != "the frozen sample",
          "matches-every-recorded-event: the sample holds the case the old brief rule missed (a flagless OWNER event)")


def freeze():
    """Up to 2 newest events per (shard, disk seat, event, flagged) group: every kind the tree holds, small."""
    groups = collections.defaultdict(list)
    for shard, ev in tree_events():
        groups[(shard, ev.get("seat"), ev.get("event"), any(ev.get(k) for k in FLAGS))].append(ev)
    rows = [{"shard": k[0], "event": e} for k in sorted(groups, key=str) for e in groups[k][-2:]]
    with open(SAMPLE, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")
    print("froze %d events from %d groups into %s" % (len(rows), len(groups), SAMPLE))


def main(argv):
    if argv[:1] == ["--freeze"]:
        freeze()
        return 0
    if argv[:1] == ["--all"]:
        t_matches_every_recorded_event(list(tree_events()), "every event in this tree")
    else:
        t_records_the_shard_each_append_wrote()
        t_matches_every_recorded_event()
        t_publish_lands_exactly_the_written_paths()
        t_a_ledger_write_waits_for_no_peer_and_takes_no_peer_commit()
        t_records_the_item_prose_a_write_made()
        t_a_plain_write_runs_no_git()
        t_a_failed_landing_is_named()
        t_a_failed_move_source_lookup_stops_landing()
        t_a_write_of_nothing_says_so()
        t_a_refused_verb_lands_nothing()
        t_a_ledger_write_with_a_local_commit_leaves_its_shard_clean()
        t_a_reap_and_return_ledger_write_takes_no_unlanded_commit()
        t_a_mid_scene_published_note_keeps_identity_and_cleans_the_shard()
        t_a_fetch_race_or_blocked_level_after_ledger_landing_is_handled()
    print("%s: %d failed" % ("FAIL" if FAIL else "PASS", len(FAIL)))
    if not FAIL:
        shutil.rmtree(TMP, ignore_errors=True)      # kept on a red, for the reader
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
