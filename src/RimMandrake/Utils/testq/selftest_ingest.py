#!/usr/bin/env python3
"""selftest_ingest.py - finished testq jobs become RUNNER verify/finding/note events (ingest.py), once.

A temp queue holds hand-made done/ records; rimflow writes a temp ledger (RIMFLOW_LEDGER / RIMFLOW_ITEMS), and the
git step is off (TESTQ_INGEST_PUSH=0). Proves: DONE with FAIL rows -> verify fail plus one finding per FAIL;
all PASS -> pass; PASS + UNMEASURED -> partial; INVALID -> a note; a lane-pausing outcome (red canary) -> one
finding item for BENCH even with no job item; no item with a FAIL row -> a fail verify on the standing filler host
plus one finding per FAIL row (TESTQ_FILLER_DIAGNOSE_FAILS_NOBODY_HEARD); no item, no FAIL -> nothing; an unknown item -> retried,
not marked, no crash; a second ingest writes nothing; an ingest that died before marking the record reuses its
run and findings instead of writing them twice; an item filed late is verified on the retry; an item never filed is
marked with its error after the last try; a non-DONE note refused for an item not filed yet is retried and lands
once. publish() in a sandbox (bare origin + clone): a pull --rebase that
conflicts is aborted and stops publication with the commit kept local on its branch (the old code pushed origin's
own tip and reported "pushed"); origin moving on another file is rebased over and pushed; shard lines a publish
left uncommitted make the next ingest publish though it has nothing new (the old ahead-only check never retried).
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
CLI = os.path.join(REPO, "src", "RimMandrake", "rimflow", "cli.py")
sys.path.insert(0, HERE)
import schema as S  # noqa: E402

FAILS = []
ITEM = "SOME_ITEM_FIX_IT"
LANE = "STEVE_LANE_MONITOR_PAUSE_FINDINGS"
FILL = "STEVE_FILLER_MONITOR_FAIL_FINDINGS"
LATE = "LATE_ITEM_FIX_AFTER"
MANY_A, MANY_B = "MANY_ROWS_FIX_ALPHA", "MANY_ROWS_FIX_BETA"
NOTE_LATE = "LATE_NOTE_FIX_AFTER"


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


def done_rec(item, outcome="DONE", cause=None, rows=(("r1", "PASS"), ("r2", "FAIL"), ("r3", "FAIL")), row_items=None):
    job = S.make_job("Mock", {"rows": [r for r, _ in rows]}, "fix", "BENCH", "abc1234", item=item,
                     row_items=row_items or {})
    rws = [{"chain": "c1", "row": r, "verdict": v, "detail": "d"} for r, v in rows]
    res = {"schema": S.RESULT_SCHEMA, "job": job["id"], "attempt": job["id"] + ".a1", "outcome": outcome,
           "cause": cause, "rows": rws if outcome == "DONE" else [], "counts": S.count_verdicts(rws),
           "runner_sha": "def5678", "artifacts": [{"path": "/x/Mock_1.json"}, {"path": "/x/Mock_1.html"}],
           "note": "why"}
    return {"job": job, "result": res, "attempts": [res["attempt"]], "finished": S.utcnow()}


LINT_CLEAN = 'print("ledger_lint: 0 findings over 1 commit")\n'
LINT_REFUSE = 'import sys\nprint("NOT_APPEND events/RUNNER.jsonl")\nprint("ledger_lint: 1 finding over 1 commit")\nsys.exit(1)\n'


def publish_sandbox(conflict, lint=LINT_CLEAN):
    """Bare origin + a dispatch clone + a rival clone that pushes first. Returns (publish result, dispatch dir, sh)."""
    import ingest as I
    root = tempfile.mkdtemp(prefix="rf_pub_")
    bare, disp, rival = (os.path.join(root, n) for n in ("origin.git", "dispatch", "rival"))

    def sh(*a, cwd=None):
        return subprocess.run(["git"] + list(a), cwd=cwd, capture_output=True, text=True, timeout=60)
    ident = ["-c", "user.email=st@x", "-c", "user.name=st"]
    sh("init", "-q", "--bare", "-b", "main", bare)
    sh("clone", "-q", bare, rival)
    shard = I.SHARD_REL
    os.makedirs(os.path.join(rival, os.path.dirname(shard)))
    with open(os.path.join(rival, shard), "w") as f:
        f.write('{"a":1}\n')
    sh("add", shard, cwd=rival)
    sh(*ident, "commit", "-qm", "init", cwd=rival)
    sh("push", "-q", "origin", "HEAD:main", cwd=rival)
    sh("clone", "-q", bare, disp)
    for d in (disp, rival):
        sh("config", "user.email", "st@x", cwd=d)
        sh("config", "user.name", "st", cwd=d)
    with open(os.path.join(disp, shard), "a") as f:
        f.write('{"runner":"ingest"}\n')
    target = shard if conflict else "other.txt"   # no .gitattributes here: a same-shard append conflicts
    with open(os.path.join(rival, target), "a") as f:
        f.write('{"rival":"line"}\n')
    sh("add", target, cwd=rival)
    sh("commit", "-qm", "rival", cwd=rival)
    sh("push", "-q", "origin", "HEAD:main", cwd=rival)
    lint_py = os.path.join(disp, "src", "RimMandrake", "Utils", "ledger_lint.py")   # untracked: a stand-in lint
    os.makedirs(os.path.dirname(lint_py))
    with open(lint_py, "w") as f:
        f.write(lint)
    old = I.REPO
    I.REPO = disp
    try:
        out = I.publish(1)
    finally:
        I.REPO = old
    return out, root, disp, sh


def leftover_checks():
    import time
    """Review S F2/F3: a rebase left half done is aborted and a stale index.lock cleared before publish adds."""
    import ingest as I
    d = tempfile.mkdtemp(prefix="rf_left_")
    try:
        def sh(*a):
            return subprocess.run(["git", "-C", d, "-c", "user.email=a@b", "-c", "user.name=t"] + list(a),
                                  capture_output=True, text=True, timeout=60)
        sh("init", "-q", "-b", "main")
        f = os.path.join(d, "f.txt")
        for br, txt in (("main", "base\n"), ("x", "x\n"), ("main", "m\n")):
            if br == "x":
                sh("checkout", "-qb", "x")
            elif txt == "m\n":
                sh("checkout", "-q", "main")
            with open(f, "w") as fh:
                fh.write(txt)
            sh("add", "f.txt")
            sh("commit", "-qm", txt.strip())
        sh("checkout", "-q", "x")
        sh("rebase", "main")                       # conflicts: leaves .git/rebase-merge, detached HEAD
        gdir = os.path.join(d, ".git")
        check(os.path.isdir(os.path.join(gdir, "rebase-merge")), "setup: an interrupted rebase exists")
        lock = os.path.join(gdir, "index.lock")
        open(lock, "w").close()
        old = I.REPO
        I.REPO = d
        try:
            g = lambda *a: subprocess.run(["git", "-C", d] + list(a), capture_output=True, text=True, timeout=60)
            young = I.clear_leftovers(g, procs=lambda: [])
            check(young and young.startswith("publish stopped") and os.path.exists(lock),
                  "a young index.lock is left alone and stops the publish: %r" % young)
            later = time.time() + I.STALE_LOCK_S + 60
            held = I.clear_leftovers(g, now=later, procs=lambda: [4242])
            check(held.startswith("publish stopped") and "4242" in held and os.path.exists(lock),
                  "a stale lock with a live git process is NOT deleted: %r" % held)
            done = I.clear_leftovers(g, now=later, procs=lambda: [])
            check(not os.path.exists(lock) and "removed stale index.lock" in done, "a stale lock with no git is removed and logged: %r" % done)
            check("aborted a leftover rebase" in done and not os.path.isdir(os.path.join(gdir, "rebase-merge")),
                  "the leftover rebase is aborted before add: %r" % done)
            check(sh("symbolic-ref", "-q", "--short", "HEAD").stdout.strip() == "x", "back on a branch, not detached")
        finally:
            I.REPO = old
    finally:
        shutil.rmtree(d, ignore_errors=True)


def fresh_lock_checks():
    """RIMMANDRAKE_RETRY_JUDGE_LAUNCH_GIT_LOCK_SPENT_THE_CYCLE: an unlocked reader in the dispatch clone (`git status
    --porcelain` refreshing the index from rm-dispatcher, testq-tick, testq-steward-watch, the metronome; testq-tick's
    ExecStartPre pull) holds index.lock for well under a second (measured 2026-11-15 10:35 PST, 7 of 3500 50 ms samples
    over 180 s). publish's clear_leftovers stopped on it at once ("index.lock present (0 s old ...)"), before the add's
    wait (c77730479f) could run: it now waits it out the same bounded way, and a lock that stays still stops."""
    import threading
    import time
    import ingest as I
    d = tempfile.mkdtemp(prefix="rf_fresh_")
    try:
        subprocess.run(["git", "-C", d, "init", "-q", "-b", "main"], capture_output=True, timeout=60)
        lock = os.path.join(d, ".git", "index.lock")
        g = lambda *a: subprocess.run(["git", "-C", d] + list(a), capture_output=True, text=True, timeout=60)
        old = I.REPO
        I.REPO = d
        try:
            open(lock, "w").close()
            threading.Timer(1.0, lambda: os.path.exists(lock) and os.remove(lock)).start()
            t0 = time.time()
            got = I.clear_leftovers(g, procs=lambda: [])
            took = time.time() - t0
            check(not str(got or "").startswith("publish stopped") and "waited" in str(got or "") and took < 5,
                  "a fresh index.lock another git releases after 1 s: publish waits it out and goes on (%r, %.1f s)"
                  % (got, took))
            open(lock, "w").close()
            t0 = time.time()
            got = I.clear_leftovers(g, procs=lambda: [])
            took = time.time() - t0
            check(str(got or "").startswith("publish stopped") and os.path.exists(lock)
                  and took <= getattr(I, "FRESH_LOCK_WAIT_S", 10) + 3,
                  "a fresh index.lock that stays: the wait is bounded (%.1f s) and the publish still stops, the lock left "
                  "alone (%r)" % (took, got))
        finally:
            I.REPO = old
    finally:
        shutil.rmtree(d, ignore_errors=True)


def publish_checks():
    # a long finding keeps its head (code, path, start of the line): its tail alone named nothing on 2026-12-10, when a
    # refused HEAD held the dispatch clone 15 min and the cause could not be read back
    long = ('print("NOT_APPEND events/RUNNER.jsonl:7 " + "x" * 900)\nprint("FROZEN events/OWNER.jsonl:0 y")\n'
            'print("ledger_lint: 2 findings over 1 commit")\nimport sys\nsys.exit(1)\n')
    out, root, disp, sh = publish_sandbox(conflict=False, lint=long)
    try:
        check("NOT_APPEND events/RUNNER.jsonl:7" in out and "FROZEN events/OWNER.jsonl:0" in out and len(out) < 900,
              "a long lint finding is named by its head, and so is the next one (%r)" % out[:200])
    finally:
        shutil.rmtree(root, ignore_errors=True)
    out, root, disp, sh = publish_sandbox(conflict=False, lint=LINT_REFUSE)
    try:
        sh("fetch", "-q", "origin", cwd=disp)
        ahead = sh("rev-list", "--count", "origin/main..HEAD", cwd=disp).stdout.strip()
        check(out.startswith("publish stopped: ledger_lint") and "NOT_APPEND" in out and ahead == "1",
              "ledger_lint refusing HEAD withholds the push, the commit stays local (%r ahead=%s)" % (out, ahead))
    finally:
        shutil.rmtree(root, ignore_errors=True)
    out, root, disp, sh = publish_sandbox(conflict=False, lint="import sys\nsys.exit(2)\n")
    try:
        check(out.startswith("publish stopped: ledger_lint") and "exit 2" in out,
              "a lint that cannot finish also withholds the push (unattended pusher): %r" % out)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    out, root, disp, sh = publish_sandbox(conflict=True)
    try:
        rebasing = any(os.path.isdir(os.path.join(disp, ".git", d)) for d in ("rebase-merge", "rebase-apply"))
        branch = sh("symbolic-ref", "-q", "--short", "HEAD", cwd=disp).stdout.strip()
        sh("fetch", "-q", "origin", cwd=disp)
        ahead = sh("rev-list", "--count", "origin/main..HEAD", cwd=disp).stdout.strip()
        tip = sh("log", "-1", "--format=%s", "origin/main", cwd=disp).stdout.strip()
        check(out.startswith("publish stopped"), "a conflicting rebase stops publication: %r" % out)
        check(not rebasing and branch == "main", "the rebase is aborted, back on main (rebasing=%s branch=%r)"
              % (rebasing, branch))
        check(ahead == "1" and tip == "rival", "the RUNNER commit stays local, origin untouched (ahead=%s tip=%r)"
              % (ahead, tip))
    finally:
        shutil.rmtree(root, ignore_errors=True)
    out, root, disp, sh = publish_sandbox(conflict=False)
    try:
        import ingest as I
        with open(os.path.join(disp, I.SHARD_REL), "a") as f:   # a publish that died before its commit
            f.write('{"runner":"stranded"}\n')
        real, ran = I.subprocess.run, []
        def run(cmd, **kw):
            ran.append(cmd)
            return real(cmd, **kw)
        old, I.REPO = I.REPO, disp
        I.subprocess.run = run
        try:
            stranded = I.unpublished()
            I.publish(0)
            left = I.unpublished()
        finally:
            I.REPO = old
            I.subprocess.run = real
        check(ran and not any("pull" in c for c in ran), "publish never pulls: a peer's fetch in the clone gives "
              "FETCH_HEAD a second line and pull --rebase refuses on it")
        check(stranded and not left, "RUNNER lines left uncommitted count as unpublished and the next publish "
              "ships them (before=%s after=%s)" % (stranded, left))
        sh("fetch", "-q", "origin", cwd=disp)
        ahead = sh("rev-list", "--count", "origin/main..HEAD", cwd=disp).stdout.strip()
        check(out == "pushed" and ahead == "0", "origin moved on another file: rebased and pushed (%r ahead=%s)"
              % (out, ahead))
    finally:
        shutil.rmtree(root, ignore_errors=True)
    # RIMMANDRAKE_RETRY_STEWARD_LAUNCH_GIT_LOCK_COUNTED_AS_SPENT: another git in the clone (a `git status` index refresh,
    # testq-tick's unlocked pull) holds index.lock for a second as publish adds: the add waits it out, not "add failed"
    out, root, disp, sh = publish_sandbox(conflict=False)
    try:
        import ingest as I
        import threading
        with open(os.path.join(disp, I.SHARD_REL), "a") as f:
            f.write('{"runner":"locked"}\n')
        lock = os.path.join(disp, ".git", "index.lock")
        real, held = I.subprocess.run, []

        def run(cmd, **kw):
            if "add" in cmd and not held:
                held.append(1)
                open(lock, "w").close()
                threading.Timer(1.5, lambda: os.path.exists(lock) and os.remove(lock)).start()
            return real(cmd, **kw)
        old, I.REPO = I.REPO, disp
        I.subprocess.run = run
        try:
            got = I.publish(0)
        finally:
            I.REPO = old
            I.subprocess.run = real
        check(held and got == "pushed", "a fresh index.lock another git holds for 1.5 s as publish adds: the add "
              "retries and the shard is pushed (read %r)" % got)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def peer_dirty_checks():
    """RIMMANDRAKE_UNJAM_DISPATCH_CLONE_TWO_WRITERS_BLOCK_EACH_REBASE: the dispatch clone has several writers (RUNNER
    ingest, the Dispatcher's notes, the maturation tick's filings, the live sweep), each appending to its own shard and
    publishing it alone. `git rebase` refuses on ANY unstaged file, so one writer's live append stopped every other
    writer's publish, and the clone sat ahead 7 / behind 49 for 40 min (2026-11-15 11:41-12:20 PST) while its timers ran
    stale code. Writer A's publish must land A and leave B's unstaged line where it is, level with origin; also when
    origin has moved B's shard too (a union-merged shard: B's line stays on top of origin's)."""
    import ingest as I
    peer = os.path.join("infrastructure", "state", "ledger", "events", "DISPATCHER.jsonl")
    for upstream_peer in (False, True):
        root = tempfile.mkdtemp(prefix="rf_peer_")
        bare, disp, rival = (os.path.join(root, n) for n in ("origin.git", "dispatch", "rival"))

        def sh(*a, cwd=None):
            return subprocess.run(["git"] + list(a), cwd=cwd, capture_output=True, text=True, timeout=60)
        try:
            sh("init", "-q", "--bare", "-b", "main", bare)
            sh("clone", "-q", bare, rival)
            for d in (rival,):
                sh("config", "user.email", "st@x", cwd=d)
                sh("config", "user.name", "st", cwd=d)
            os.makedirs(os.path.join(rival, os.path.dirname(I.SHARD_REL)))
            for rel, line in ((I.SHARD_REL, '{"a":1}\n'), (peer, '{"d":1}\n'),
                              (".gitattributes", "infrastructure/state/ledger/events/*.jsonl merge=union\n")):
                with open(os.path.join(rival, rel), "w") as f:
                    f.write(line)
                sh("add", rel, cwd=rival)
            sh("commit", "-qm", "init", cwd=rival)
            sh("push", "-q", "origin", "HEAD:main", cwd=rival)
            sh("clone", "-q", bare, disp)
            sh("config", "user.email", "st@x", cwd=disp)
            sh("config", "user.name", "st", cwd=disp)
            with open(os.path.join(disp, I.SHARD_REL), "a") as f:      # writer A: the lines this publish ships
                f.write('{"runner":"ingest"}\n')
            with open(os.path.join(disp, peer), "a") as f:             # writer B: a live append, not committed
                f.write('{"dispatcher":"note"}\n')
            target = peer if upstream_peer else "other.txt"
            with open(os.path.join(rival, target), "a") as f:
                f.write('{"rival":"line"}\n')
            sh("add", target, cwd=rival)
            sh("commit", "-qm", "rival", cwd=rival)
            sh("push", "-q", "origin", "HEAD:main", cwd=rival)
            lint_py = os.path.join(disp, "src", "RimMandrake", "Utils", "ledger_lint.py")
            os.makedirs(os.path.dirname(lint_py))
            with open(lint_py, "w") as f:
                f.write(LINT_CLEAN)
            old, I.REPO = I.REPO, disp
            try:
                out = I.publish(1)
            finally:
                I.REPO = old
            sh("fetch", "-q", "origin", cwd=disp)
            lr = sh("rev-list", "--left-right", "--count", "origin/main...HEAD", cwd=disp).stdout.split()
            on_origin = sh("show", "origin/main:" + I.SHARD_REL, cwd=disp).stdout
            with open(os.path.join(disp, peer)) as f:
                wt = f.read()
            staged = sh("diff", "--cached", "--name-only", cwd=disp).stdout.split()
            want = '{"d":1}\n' + ('{"rival":"line"}\n' if upstream_peer else "") + '{"dispatcher":"note"}\n'
            label = "origin also moved the peer's shard" if upstream_peer else "origin moved another file"
            check(out.endswith("pushed") and '{"runner":"ingest"}' in on_origin,
                  "%s, a peer's shard holds an unstaged append: writer A's publish still lands (%r)" % (label, out))
            check(lr == ["0", "0"], "%s: the clone is level with origin afterwards, so its timers run current code "
                  "(behind/ahead %s)" % (label, lr))
            check(wt == want and peer not in staged and '{"dispatcher":"note"}' in sh("diff", "--", peer, cwd=disp).stdout,
                  "%s: the peer's line stays in its working tree, unstaged and whole, on top of origin's bytes (%r)"
                  % (label, wt))
        finally:
            shutil.rmtree(root, ignore_errors=True)


def crash_checks():
    """A rimflow timeout leaves the record pending without spending a try, even one try short of the limit. It
    neither stops the records after it nor crashes ingest.py - a crash there failed the unit every tick, so no record
    ever reached its last try and the fill line after it never ran (the rig idled)."""
    import ingest as I
    tmp = tempfile.mkdtemp(prefix="rf_ingest_crash_")
    saved = (I.T.QHOME, I.ingest_one, os.environ.get("TESTQ_INGEST_PUSH"))
    try:
        os.makedirs(os.path.join(tmp, "done"))
        boom, fine = done_rec(ITEM), done_rec(None)
        boom["job"]["id"], fine["job"]["id"] = "A_boom", "B_fine"
        prior_tries = I.MAX_TRIES - 1
        boom["ingest_pending"] = {"tries": prior_tries, "last": 0, "error": "verify refused: no item"}
        for rec in (boom, fine):
            S.dump(rec, os.path.join(tmp, "done", rec["job"]["id"] + ".json"))

        def fake(rec):
            if rec["job"]["id"] == "A_boom":
                raise subprocess.TimeoutExpired("rimflow", 120)
            return {"skipped": "no item"}
        I.T.QHOME, I.ingest_one = tmp, fake
        os.environ["TESTQ_INGEST_PUSH"] = "0"
        try:
            rc = I.main()
        except Exception as ex:     # noqa: BLE001 - the bug under test
            rc = "raised %s" % type(ex).__name__
        a = json.load(open(os.path.join(tmp, "done", "A_boom.json")))
        b = json.load(open(os.path.join(tmp, "done", "B_fine.json")))
        check(rc == 0, "an ingest_one that raises does not crash ingest.py: %s" % rc)
        pending = a.get("ingest_pending") or {}
        check("ingested" not in a and pending.get("tries") == prior_tries
              and "crash: TimeoutExpired" in pending.get("error", ""),
              "a timeout leaves the record pending without spending its last try: %s" % a)
        check("ingested" in b, "the record after it is still ingested")
    finally:
        I.T.QHOME, I.ingest_one = saved[0], saved[1]
        if saved[2] is None:
            os.environ.pop("TESTQ_INGEST_PUSH", None)
        else:
            os.environ["TESTQ_INGEST_PUSH"] = saved[2]
        shutil.rmtree(tmp, ignore_errors=True)


def review_r1_checks():
    """Full-file review r1 (consult-20261028-003834-4019862) r2 (consult-20261028-005025-4040039), r3 (consult-20261028-005356-4044166): a finding rimflow refused is retried, never marked done
    without it (row and lane finding); one item not on origin yet blocks no other item's verdict; a replay that fails
    is not "no run recorded" (that verified the attempt twice); two rows of one job never share a finding name; a rebase
    left by a killed publish is cleared BEFORE ingesting (its abort threw away the lines ingested into it)."""
    import ingest as I
    tmp = tempfile.mkdtemp(prefix="rf_ingest_r1_")
    saved = (I.rimflow, I.recorded_run, I.shard_path, I.CLI, I.clear_leftovers, I.ingest_one, I.T.QHOME, I.publish,
             I.unpublished, I.REPO, os.environ.get("TESTQ_INGEST_PUSH"))
    calls = []

    def fake_rimflow(*a):
        calls.append(a)
        if a[0] == "verify":
            return (1, "refused: no item") if a[1].startswith("A_") else (0, "%s/run-1@x recorded" % a[1])
        return (1, "finding refused") if a[0] == "finding" else (0, "ok")
    try:
        I.rimflow, I.recorded_run = fake_rimflow, lambda item, att: None
        I.shard_path = lambda: os.path.join(tmp, "none.jsonl")
        rec = done_rec(ITEM)
        try:
            r = I.ingest_group(rec["job"], rec["result"], ITEM, rec["result"], rec["result"]["attempt"])
        except Exception as ex:     # noqa: BLE001
            r = {"raised": repr(ex)}
        check("error" in r, "a FAIL row's finding that rimflow refuses is an error (retried), not done: %s" % r)
        can = done_rec(None, "INVALID", "CANARY")
        try:
            r = I.ingest_one(can)
        except Exception as ex:     # noqa: BLE001
            r = {"raised": repr(ex)}
        check("error" in r, "a lane finding that rimflow refuses is an error (retried), not done: %s" % r)
        del calls[:]
        many = done_rec(None, rows=(("m1", "PASS"), ("m2", "PASS")), row_items={"m1": "A_FIRST", "m2": "B_SECOND"})
        try:
            r = I.ingest_one(many)
        except Exception as ex:     # noqa: BLE001
            r = {"raised": repr(ex)}
        vs = [c[1] for c in calls if c[0] == "verify"]
        check("error" in r and vs == ["A_FIRST", "B_SECOND"],
              "an item not on origin yet does not stop the next item's verify: verifies %s, %s" % (vs, r))
        I.rimflow, I.recorded_run = saved[0], saved[1]
        fake = os.path.join(tmp, "cli")
        os.makedirs(fake)
        open(os.path.join(fake, "model.py"), "w").write("raise SystemExit('replay broke')\n")
        open(os.path.join(tmp, "shard.jsonl"), "w").write('{"evidence": "ATT.a1"}\n')
        I.CLI, I.shard_path = os.path.join(fake, "cli.py"), lambda: os.path.join(tmp, "shard.jsonl")
        try:
            got = "returned %r" % (I.recorded_run("SOME_ITEM", "ATT.a1"),)
        except Exception as ex:     # noqa: BLE001
            got = "raised " + type(ex).__name__
        check(got.startswith("raised"), "a replay that fails is not 'no run recorded': %s" % got)
        open(os.path.join(fake, "model.py"), "w").write(
            "import types\nEVENTS = None\ndef read():\n    return []\n"
            "def replay(_):\n    run = types.SimpleNamespace(name='R10', evidence='h:/x.html (testq ATT.a10)')\n"
            "    return types.SimpleNamespace(items={'SOME_ITEM': types.SimpleNamespace(runs=[run])})\n")
        open(os.path.join(tmp, "shard.jsonl"), "w").write('{"evidence": "h:/x.html (testq ATT.a10)"}\n')
        got = (I.recorded_run("SOME_ITEM", "ATT.a1"), I.recorded_run("SOME_ITEM", "ATT.a10"))
        check(got == (None, "R10"), "attempt a1 does not reuse attempt a10's run: %s" % (got,))
        I.CLI, I.shard_path = saved[3], saved[2]
        I.rimflow = lambda *a: calls.append(a) or (0, "B_CASE/run-1@x recorded" if a[0] == "verify" else "ok")
        I.recorded_run, I.shard_path = (lambda item, att: None), (lambda: os.path.join(tmp, "none.jsonl"))
        del calls[:]
        cr = done_rec("B_CASE", rows=(("foo", "FAIL"), ("FOO", "FAIL")))
        I.ingest_group(cr["job"], cr["result"], "B_CASE", cr["result"], cr["result"]["attempt"])
        fn = [c[c.index("--name") + 1] for c in calls if c[0] == "finding"]
        check(len(fn) == 2 and len(set(fn)) == 2, "rows only case apart get two findings, two names: %s" % fn)
        del calls[:]                           # review ing_r4: one row id FAILing in two chains is two findings
        cr = done_rec("B_CASE", rows=(("r1", "FAIL"), ("r1", "FAIL")))
        cr["result"]["rows"][1]["chain"] = "c2"
        I.ingest_group(cr["job"], cr["result"], "B_CASE", cr["result"], cr["result"]["attempt"])
        fn = [c[c.index("--name") + 1] for c in calls if c[0] == "finding"]
        check(len(fn) == 2 and len(set(fn)) == 2, "one row id failing in two chains gets two findings: %s" % fn)
        del calls[:]                           # review r5: a disambiguated name may itself collide -> still distinct
        real_fn = I.finding_name
        I.finding_name = lambda mod, row, jid, salt=False, chain=None: (
            "SAME_FAILS_X" if (not salt or "#" not in str(chain)) and row.lower() != "bar" else real_fn(mod, row, jid, salt, chain))
        try:
            cr = done_rec("B_CASE", rows=(("foo", "FAIL"), ("FOO", "FAIL")))
            I.ingest_group(cr["job"], cr["result"], "B_CASE", cr["result"], cr["result"]["attempt"])
        finally:
            I.finding_name = real_fn
        fn = [c[c.index("--name") + 1] for c in calls if c[0] == "finding"]
        check(len(fn) == 2 and len(set(fn)) == 2, "a salted name that collides again is re-salted: %s" % fn)
        root = "/srv/clone"                    # review r6: a git run from elsewhere but aimed at this repo holds its lock
        hit = lambda argv, env, cwd: I.git_targets_repo(argv, env, cwd, root)
        check(hit(["git", "--git-dir=/srv/clone/.git", "update-index"], {}, "/tmp"), "--git-dir=X from elsewhere is ours")
        check(hit(["git", "--git-dir", "/srv/clone/.git", "x"], {}, "/tmp"), "--git-dir X (two args) is ours")
        check(hit(["git", "--work-tree=/srv/clone", "x"], {}, "/tmp"), "--work-tree is ours")
        check(hit(["git", "x"], {"GIT_DIR": "/srv/clone/.git"}, "/tmp"), "GIT_DIR in the environment is ours")
        check(hit(["git", "--git-dir=.git", "x"], {}, "/srv/clone"), "a relative --git-dir resolves against its cwd")
        check(hit(["git", "-C", "/srv/clone", "x"], {}, "/tmp"), "-C into the repo is ours")
        check(hit(["git", "-c", "user.name=Runner", "-C", "/srv/clone", "commit"], {}, "/tmp"), "-c K=V does not end option parsing")
        check(hit(["git", "-C", "/srv", "--git-dir=clone/.git", "--work-tree=clone", "commit"], {}, "/tmp"),
              "a relative --git-dir resolves against the -C before it")
        check(not hit(["git", "--git-dir=/srv/other/.git", "x"], {"GIT_DIR": "/srv/clone2/.git"}, "/tmp"),
              "another repo (even one sharing a name prefix) is not ours")
        I.rimflow, I.recorded_run, I.shard_path = saved[0], saved[1], saved[2]
        names = {I.finding_name("Mock", r, "job_abcdef") for r in ("foo-bar", "foo_bar", "x" * 50 + "1", "x" * 50 + "2")}
        check(len(names) == 4, "two rows of one job never share a finding name: %s" % sorted(names))
        check(I.finding_name("Mock", "r2", "job_abcdef") == "MOCK_R2_FAILS_ABCDEF", "a plain row keeps its old name")
        names = {I.finding_name("Mock", "x" * 50 + r, "job_abcdef") for r in ("270", "554")}
        check(len(names) == 2, "rows whose 4-hex suffixes collide get distinct names: %s" % sorted(names))
        open(os.path.join(tmp, "own.jsonl"), "w").write(json.dumps(
            {"event": "finding", "name": "MOCK_R2_FAILS_ABCDEF", "from": "OTHER_ITEM/run-1@x"}) + "\n")
        I.shard_path = lambda: os.path.join(tmp, "own.jsonl")
        check(not I.filed("MOCK_R2_FAILS_ABCDEF", "SOME_ITEM/run-1@x") and
              I.filed("MOCK_R2_FAILS_ABCDEF", "OTHER_ITEM/run-1@x"),
              "a finding of the same name from another item's run does not pass for this run's")
        I.shard_path = saved[2]
        order = []
        os.makedirs(os.path.join(tmp, "q", "done"))
        S.dump(done_rec(ITEM), os.path.join(tmp, "q", "done", "x.json"))
        repo = os.path.join(tmp, "repo")
        subprocess.run(["git", "init", "-q", repo], check=True, timeout=60)
        os.makedirs(os.path.join(repo, ".git", "rebase-merge"))
        I.REPO, I.T.QHOME = repo, os.path.join(tmp, "q")
        I.clear_leftovers = lambda git, *a, **k: order.append("clear") or "publish stopped: leftover rebase stuck"
        I.ingest_one = lambda rec: order.append("ingest") or {"skipped": "t"}
        I.publish, I.unpublished = (lambda n, *a, **k: order.append("publish") or "pushed"), (lambda *a: False)
        os.environ["TESTQ_INGEST_PUSH"] = "1"
        I.main()
        check(order[:1] == ["clear"] and "ingest" not in order,
              "a leftover rebase is cleared before ingesting, and while it stays nothing is ingested: %s" % order)
        import fcntl
        order.clear()
        shutil.rmtree(os.path.join(repo, ".git", "rebase-merge"))
        S.dump(done_rec(ITEM), os.path.join(tmp, "q", "done", "x.json"))   # review r8: a held clone lock (second queue / Dispatcher) stops ingest
        I.REPO = os.path.join(tmp, "repo")
        os.environ["TESTQ_INGEST_PUSH"] = "0"
        with open(I.repo_lock_path(), "w") as other:
            fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
            I.main()
            check("ingest" not in order, "ingest skips while another caller holds this clone's lock: %s" % order)
        os.environ["TESTQ_INGEST_PUSH"] = "0"
        I.main()
        check("ingest" in order, "setup: without the lock held, the same ingest runs: %s" % order)
        order.clear()
        S.dump(done_rec(ITEM), os.path.join(tmp, "q", "done", "x.json"))
        os.makedirs(os.path.join(repo, ".git", "rebase-merge"), exist_ok=True)
        os.environ["TESTQ_INGEST_PUSH"] = "0"      # review r5: publication off must not ingest into a rebase tree either
        I.main()
        check("ingest" not in order and "clear" not in order,
              "with publication off a rebase in progress still stops ingestion (and nothing is cleared): %s" % order)
    finally:
        (I.rimflow, I.recorded_run, I.shard_path, I.CLI, I.clear_leftovers, I.ingest_one, I.T.QHOME, I.publish,
         I.unpublished, I.REPO) = saved[:10]
        if saved[10] is None:
            os.environ.pop("TESTQ_INGEST_PUSH", None)
        else:
            os.environ["TESTQ_INGEST_PUSH"] = saved[10]
        shutil.rmtree(tmp, ignore_errors=True)


def harness_checks(env):
    """Owner ruling by card 2026-10-31: a harness row is no verdict, and each cause files one repair."""
    import ingest
    import retest as R
    os.environ.update(env)
    ingest._REPAIR_ITEMS[0], calls = None, []

    def fake(*a):
        calls.append(a)
        return 0, "HX/run-1@steve-targeted recorded"
    saved = ingest.rimflow, ingest.recorded_run, ingest.note_once, ingest.FM.load
    ingest.rimflow, ingest.recorded_run = fake, lambda *a: None
    ingest.FM.load = lambda: ([], None)     # hermetic: the real queue's fault windows must not decide a filing
    ingest.note_once = lambda it, needle, text: calls.append(("note", it, text)) or True
    try:
        dead = {"row": "r9", "chain": "c1", "verdict": "UNMEASURED", "detail": "canary red, chain body not run"}
        ok = {"row": "r1", "chain": "c2", "verdict": "PASS", "detail": ""}
        rec = done_rec(ITEM)
        rec["job"].update(mod="FlowWorks")
        rec["result"].update(rows=[dead, ok], counts={"UNMEASURED": 1, "PASS": 1})
        out = ingest.ingest_one(rec)
        verify = [c for c in calls if c[0] == "verify"]
        spawn = [c for c in calls if c[0] == "spawn"]
        check(len(verify) == 1 and verify[0][verify[0].index("--result") + 1] == "pass",
              "a harness chain is left out of the verify: the measured rows carry the verdict: %s" % (out,))
        check(len(spawn) == 1 and "BENCH" in spawn[0] and "FOUNDRY" not in spawn[0],
              "a FlowWorks cause files one repair for BENCH: FOUNDRY is retired")
        del calls[:]
        ingest.ingest_one(rec)
        check(not [c for c in calls if c[0] == "spawn"], "the same cause files nothing twice")
        del calls[:]
        rec = done_rec(ITEM)
        rec["result"].update(rows=[dead], counts={"UNMEASURED": 1})
        out = ingest.ingest_one(rec)
        check(not [c for c in calls if c[0] == "verify"] and out.get("result") == "harness",
              "a run of harness rows alone records no verify, least of all a partial: %s" % (out,))
        ingest._REPAIRED.clear()
        ingest._REPAIR_ITEMS[0] = {}
        rec = done_rec(None, "INVALID", "HARNESS")
        rec["result"]["note"] = "modcheck exit 5 and no sheet JSON: x"
        del calls[:]
        out = ingest.ingest_one(rec)
        spawn = [c for c in calls if c[0] == "spawn"]
        check(len(spawn) == 1 and "BENCH" in spawn[0] and "skipped" in out, "an item-less dead job still files its repair")
        check(spawn[0][spawn[0].index("--name") + 1] == R.repair_base(R.job_cause(rec["result"])), "named for the cause")
    finally:
        ingest.rimflow, ingest.recorded_run, ingest.note_once, ingest.FM.load = saved
        ingest._REPAIR_ITEMS[0] = None
        ingest._REPAIRED.clear()


def quarantine_repair_checks(env):
    """MODCHECK_DIAGNOSE_EXIT_FIVE_NO_SHEET: a job quarantined into a fault window also notes the repair item its harness
    fault filed (or was noted on), and no other attempt's repair item."""
    import ingest
    os.environ.update(env)
    qhome, ingest.T.QHOME = ingest.T.QHOME, env["TESTQ_QUEUE"]    # hermetic: never the real queue's tick.log
    shard = ingest.shard_path()
    att, other = "JQ1.a1", "JQ2.a1"
    with open(shard, "a", encoding="utf-8") as f:
        for e in ({"seat": "RUNNER", "event": "spawn", "name": "HARNESS_REPAIR_CAUSE_AAAA0001",
                   "title": "harness fault, no verdict (testq %s, FlowWorks): access violation" % att},
                  {"seat": "RUNNER", "event": "note", "id": "HARNESS_REPAIR_CAUSE_AAAA0002",
                   "text": "seen again in testq %s: modcheck exit 5" % att},
                  {"seat": "RUNNER", "event": "spawn", "name": "HARNESS_REPAIR_CAUSE_AAAA0003",
                   "title": "harness fault, no verdict (testq %s, FlowWorks): x" % other}):
            f.write(json.dumps(e) + "\n")
    check(ingest.repairs_of(att) == ["HARNESS_REPAIR_CAUSE_AAAA0001", "HARNESS_REPAIR_CAUSE_AAAA0002"],
          "repairs_of finds the repair spawned for and noted with this attempt only: %s" % ingest.repairs_of(att))
    calls, moved = [], []
    saved = ingest.note_once, ingest.FM.rerun_job, ingest.FM.quarantine_move
    ingest.note_once = lambda it, needle, text: calls.append((it, text)) or True
    ingest.FM.rerun_job = lambda rec: None
    ingest.FM.quarantine_move = lambda rec, w, extra: moved.append(extra)
    try:
        rec = done_rec(ITEM, "INVALID", "HARNESS")
        rec["result"]["attempt"] = att
        ingest.quarantine_one(rec, {"id": "F1", "start": "s", "first_bad": "b"})
        noted = sorted(c[0] for c in calls)
        check(noted == sorted([ITEM, "HARNESS_REPAIR_CAUSE_AAAA0001", "HARNESS_REPAIR_CAUSE_AAAA0002"])
              and all("host fault" in t for i, t in calls if i.startswith("HARNESS_REPAIR_")),
              "quarantine notes the job's item and its repair items as a host fault: %s" % noted)
        check(moved and "HARNESS_REPAIR_CAUSE_AAAA0001" in moved[0]["items"], "the quarantine record lists the repairs")
    finally:
        ingest.note_once, ingest.FM.rerun_job, ingest.FM.quarantine_move = saved
        ingest.T.QHOME = qhome


class _Item:
    def __init__(self, state):
        self.state = state


def withdraw_checks():
    """TESTQ_QUARANTINE_BUILD_WITHDRAW_UNSUPPORTED (plan step 6): a repair rests on its sightings; a quarantine marks
    one invalid and support is recomputed. Two sightings, one invalid: kept; both invalid: dropped, with the evidence
    and a reopen signature. Property: every order of ingest and fault discovery ends in the same state as early
    discovery (per cause: the open tickets and the valid sightings each rests on)."""
    import itertools
    import ingest
    saved_env = {k: os.environ.get(k) for k in ("RIMFLOW_LEDGER", "RIMFLOW_ITEMS")}
    saved = (ingest.rimflow, ingest.ledger_items, ingest.env_window, ingest.FM.rerun_job, ingest.FM.quarantine_move,
             ingest.T.QHOME)
    cause = "access violation in ast.parse"
    base = ingest.R.repair_base(cause)

    def scenario(order, bad):
        """ORDER: events ("ingest", k) / ("discover", k) over sightings 0 and 1; BAD: the sightings inside a window."""
        tmp = tempfile.mkdtemp(prefix="rf_withdraw_")
        os.environ["RIMFLOW_LEDGER"] = os.path.join(tmp, "ledger", "events.jsonl")
        os.environ["RIMFLOW_ITEMS"] = os.path.join(tmp, "items")
        os.makedirs(os.path.join(tmp, "ledger", "events"))
        ingest.T.QHOME = tmp
        led, known, ingested, drops = {}, set(), set(), []
        shard = ingest.shard_path()

        def fake(*a):
            e = {"seat": "RUNNER", "event": a[0]}
            if a[0] == "spawn":
                e.update(name=a[a.index("--name") + 1], title=a[a.index("--title") + 1])
                led[e["name"]] = _Item("open")
            elif a[0] == "note":
                e.update(id=a[1], text=a[a.index("--text") + 1])
            elif a[0] == "drop":
                if led.get(a[1]) is None or led[a[1]].state != "open":
                    return 1, "refused: not open"
                e.update(id=a[1], reason=a[a.index("--reason") + 1])
                led[a[1]].state = "dropped"
                drops.append(e)
            with open(shard, "a", encoding="utf-8") as f:
                f.write(json.dumps(e) + "\n")
            return 0, "ok"
        recs = []
        for k in range(2):
            r = done_rec(ITEM, "INVALID", "HARNESS")
            r["job"]["id"] = "JW%d" % k
            r["job"]["mod"] = "FlowWorks"
            r["result"].update(attempt="JW%d.a1" % k, note=cause)
            recs.append(r)
        win = {"id": "F9", "start": "s", "first_bad": "b"}
        ingest.rimflow, ingest.ledger_items = fake, lambda: dict(led)
        ingest.env_window = lambda rec: ((win, "inside F9") if rec["result"]["attempt"] in known else (None, "none"))
        ingest.FM.rerun_job, ingest.FM.quarantine_move = (lambda rec: None), (lambda rec, w, extra: None)
        ingest._REPAIR_ITEMS[0] = None
        ingest._REPAIRED.clear()
        try:
            for ev, k in order:
                att = recs[k]["result"]["attempt"]
                if ev == "discover":
                    known.add(att)
                    if k in ingested:               # late: the record was ingested before its window was known
                        ingest.quarantine_one(recs[k], win)
                elif att in known:                  # early: the gate quarantines it before ingest_one
                    ingest.quarantine_one(recs[k], win)
                else:
                    ingest.repair(recs[k]["job"], recs[k]["result"], cause, recs[k])
                    ingested.add(k)
            sup = ingest.support()
            end = sorted(tuple(sorted(set(sup.get(n, {}).get("sightings", {})) - set(sup.get(n, {}).get("invalid", {}))))
                         for n, it in led.items() if it.state == "open" and n.startswith(base))
            return end, drops, led
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    try:
        # the two fixtures, late discovery after both sightings
        both = [("ingest", 0), ("ingest", 1)]
        end, drops, led = scenario(both + [("discover", 0)], {0})
        check(end == [("JW1.a1",)] and not drops, "two sightings, one inside a window: the ticket is kept on the "
              "other: %s %s" % (end, drops))
        end, drops, led = scenario(both + [("discover", 0), ("discover", 1)], {0, 1})
        check(end == [] and len(drops) == 1 and drops[0]["id"] == base and led[base].state == "dropped",
              "two sightings, both inside a window: the ticket is dropped: %s" % [d["id"] for d in drops])
        reason = drops[0]["reason"] if drops else ""
        check("JW0.a1 in F9" in reason and "JW1.a1 in F9" in reason and "Reopen signature: cause %s" % base in reason,
              "the drop keeps the evidence (each sighting and its window) and a reopen signature: %s" % reason[:200])
        end, drops, led = scenario([("ingest", 0), ("discover", 0)], {0})
        check(end == [] and len(drops) == 1, "one sighting, quarantined: dropped")
        # property: every interleaving of ingest and discovery ends where early discovery does
        for bad in ({0}, {1}, {0, 1}, set()):
            evs = [("ingest", 0), ("ingest", 1)] + [("discover", k) for k in sorted(bad)]
            early, _, _ = scenario([e for e in evs if e[0] == "discover"] + [e for e in evs if e[0] == "ingest"], bad)
            want = [tuple("JW%d.a1" % k for k in range(2) if k not in bad)] if len(bad) < 2 else []
            check(early == want, "early discovery, bad %s: %s" % (sorted(bad), early))
            diff = [(p, got) for p in itertools.permutations(evs) for got in [scenario(list(p), bad)[0]] if got != early]
            check(not diff, "bad %s: all %d orders of ingest and discovery end as early discovery: %s"
                  % (sorted(bad), len(list(itertools.permutations(evs))), diff[:2]))
        # a refused drop is not lost: withdraw() over the whole shard tries again
        tmp = tempfile.mkdtemp(prefix="rf_withdraw_")
        try:
            os.environ["RIMFLOW_LEDGER"] = os.path.join(tmp, "ledger", "events.jsonl")
            os.makedirs(os.path.join(tmp, "ledger", "events"))
            ingest.T.QHOME = tmp
            with open(ingest.shard_path(), "w", encoding="utf-8") as f:
                for e in ({"event": "spawn", "name": base + "_2", "title": "harness fault, no verdict (testq JX.a1, M): c"},
                          {"event": "note", "id": base + "_2", "text": "testq JX.a1 quarantined: ran in fault window F3"},
                          {"event": "spawn", "name": base + "_3", "title": "harness fault, no verdict (testq JY.a1, M): c"},
                          {"event": "note", "id": base + "_7", "text": "testq JZ.a1 quarantined: fault window F3"}):
                    f.write(json.dumps(e) + "\n")
            dropped = []
            ingest.ledger_items = lambda: {base + "_2": _Item("open"), base + "_3": _Item("open"),
                                           base + "_7": _Item("open")}
            ingest.rimflow = lambda *a: dropped.append(a[1]) or (0, "ok")
            check(ingest.withdraw() == [base + "_2"] and dropped == [base + "_2"],
                  "withdraw() drops only the open repair with no valid sighting; one whose filing it never saw is not "
                  "judged: %s" % dropped)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    finally:
        (ingest.rimflow, ingest.ledger_items, ingest.env_window, ingest.FM.rerun_job, ingest.FM.quarantine_move,
         ingest.T.QHOME) = saved
        ingest._REPAIR_ITEMS[0] = None
        ingest._REPAIRED.clear()
        for k, v in saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def withdraw_ledger_checks(env):
    """The real rimflow, seat RUNNER: withdraw() drops a repair RUNNER spawned whose only sighting was quarantined."""
    import ingest
    os.environ.update(env)
    qhome, ingest.T.QHOME = ingest.T.QHOME, env["TESTQ_QUEUE"]
    rep = "HARNESS_REPAIR_CAUSE_E2E00001"
    try:
        rc1 = ingest.rimflow("spawn", "--from", ITEM, "--for", "BENCH", "--needs", "offline", "--name", rep,
                             "--title", "harness fault, no verdict (testq JE2E.a1, Mock): c")[0]
        rc2 = ingest.rimflow("note", rep, "--text", "testq JE2E.a1 quarantined: this sighting ran inside Steve SIMD "
                             "fault window F7")[0]
        got = ingest.withdraw([rep])
        st = ingest.ledger_items()[rep].state
        check(rc1 == 0 and rc2 == 0 and got == [rep] and st == "dropped",
              "on the real ledger RUNNER withdraws its unsupported repair: rc %s/%s, %s, %s" % (rc1, rc2, got, st))
        check(ingest.withdraw([rep]) == [], "a second recompute drops nothing twice")
    finally:
        ingest.T.QHOME = qhome


def template_checks(env):
    """TESTQ_REPAIR_FIX_TICKETS_NAME_THEIR_PASS: a repair item is filed with what it builds and how it passes; a run
    inside a fault window (ENVIRONMENT) files nothing; the pass and negative-control instrument decides both ways."""
    import ingest
    import retest as R
    os.environ.update(env)
    items_dir = ingest.items_dir()
    check(items_dir == env["RIMFLOW_ITEMS"], "the template goes to the redirected items dir: %s" % items_dir)
    calls = []

    def fake(*a):
        calls.append(a)
        return 0, "ok"
    saved = ingest.rimflow, ingest.note_once, ingest.FM.load, ingest.recorded_run, ingest.T.QHOME
    ingest.rimflow, ingest.recorded_run, ingest.T.QHOME = fake, (lambda *a: None), env["TESTQ_QUEUE"]
    ingest.note_once = lambda it, needle, text: calls.append(("note", it, text)) or True
    ingest._REPAIR_ITEMS[0], windows = {}, []
    ingest.FM.load = lambda: (windows, {"clean_through_s": 0})
    try:
        dead = {"row": "r9", "chain": "c7", "verdict": "UNMEASURED", "detail": "could not hold the site quiet (3 raids)"}
        rec = done_rec(ITEM, rows=(("r1", "PASS"),))
        rec["result"].update(rows=[dict(dead), {"row": "r1", "chain": "c2", "verdict": "PASS", "detail": ""}],
                             host="stevedesktop", started="2026-11-01T10:00:00Z", finished="2026-11-01T10:20:00Z")
        rec["finished"] = "2026-11-01T10:21:00Z"
        cause = R.causes_of(rec["result"])[0]
        name = R.repair_base(cause)
        path = os.path.join(items_dir, name + ".md")
        # ENVIRONMENT: the run overlaps a known window -> nothing filed, nothing noted, no template
        windows.append({"id": "F9", "start": "2026-11-01T09:00:00Z", "end": "2026-11-01T11:00:00Z"})
        check(ingest.repair(rec["job"], rec["result"], cause, rec) is None and not calls and not os.path.exists(path),
              "a cause inside a fault window is ENVIRONMENT: never filed or noted: %s" % calls)
        windows[:] = [{"id": "F8", "start": "2026-10-30T09:00:00Z", "end": "2026-10-30T11:00:00Z"}]
        # An eligible site-hold repair still writes the same template. Supply the two other jobs.
        for at in ("2026-11-01T10:20:10Z", "2026-11-01T10:20:20Z"):
            supporting = done_rec(None, rows=(("r9", "UNMEASURED"),))
            supporting["result"]["rows"] = [dead]
            supporting["finished"] = at
            S.dump(supporting, ingest.T.q("done", supporting["job"]["id"] + ".json"))
        ingest.repair(rec["job"], rec["result"], cause, rec)
        spawn = [c for c in calls if c[0] == "spawn"]
        check(len(spawn) == 1 and spawn[0][spawn[0].index("--name") + 1] == name, "outside every window it is filed")
        text = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
        secs = re.findall(r"^## (.+)$", text, re.M)
        check(secs == ["spec", "classify", "verify", "negative control", "forbidden", "criteria"],
              "the template has every section: %s" % secs)
        cls = text.split("## classify", 1)[-1].split("## verify", 1)[0]
        kinds = [m for m in re.findall(r"^- (ENVIRONMENT|MOD|SITE|HARNESS)\b", cls, re.M)]
        check(kinds == ["ENVIRONMENT", "MOD", "SITE", "HARNESS"] and "Decide the class FIRST" in cls,
              "## classify names every class, decided first: %s" % kinds)
        for k, needle in (("MOD", "the harness is not changed"), ("SITE", "Fix the staging, not the check"),
                          ("HARNESS", "Fix it here")):
            check(re.search(r"^- %s:.*%s" % (k, re.escape(needle)), cls, re.M) is not None,
                  "the %s class says what it changes (%r)" % (k, needle))
        for needle, what in ((rec["job"]["id"], "the job id"), (rec["result"]["attempt"], "the attempt id"),
                             ("`c7`", "the chain held"), ("testq.py submit Mock --rows r1", "the re-run line"),
                             ("--for-item %s" % ITEM, "the re-run names the item"),
                             ("Prior from the cause kind `site_hold`: SITE", "a class prior"),
                             ("none overlaps the run", "the window check at filing"),
                             ("retest.py passed %s %s` must exit 1" % (rec["job"]["id"], name), "the negative control"),
                             ("heal:", "heal forbidden"), ("tolerance:", "tolerance forbidden"),
                             ("drop the check:", "dropping the check forbidden")):
            check(needle in text, "the template carries %s (%r)" % (what, needle))
        # a second sighting is a note; the template is never rewritten
        open(path, "a").write("KEEP\n")
        rec2 = json.loads(json.dumps(rec))
        rec2["result"]["attempt"] = rec2["job"]["id"] + ".a2"
        del calls[:]
        ingest.repair(rec2["job"], rec2["result"], cause, rec2)
        check([c[0] for c in calls] == ["note"] and open(path).read().endswith("KEEP\n"),
              "a second sighting notes the open item and leaves its template: %s" % calls)
        # end to end: ingest_one hands the record to repair(); here only the RECORD states the run's time
        ingest._REPAIRED.clear()
        ingest._REPAIR_ITEMS[0] = {}
        e2e = done_rec(ITEM, rows=(("r1", "PASS"),))
        e2e["result"].update(rows=[dict(dead), {"row": "r1", "chain": "c2", "verdict": "PASS", "detail": ""}])
        e2e["sent"], e2e["finished"] = "2026-11-02T10:00:00Z", "2026-11-02T10:20:00Z"
        e2e_path = os.path.join(items_dir, R.repair_base(R.causes_of(e2e["result"])[0]) + ".md")
        if os.path.exists(e2e_path):
            os.remove(e2e_path)
        windows[:] = [{"id": "F7", "start": "2026-11-02T09:00:00Z", "end": "2026-11-02T11:00:00Z"}]
        del calls[:]
        ingest.ingest_one(e2e)
        check(not [c for c in calls if c[0] == "spawn"] and not os.path.exists(e2e_path),
              "ingest_one: a cause inside a fault window (time on the record only) files nothing: %s"
              % [c[0] for c in calls])
        windows[:] = []
        del calls[:]
        ingest.ingest_one(e2e)
        check(len([c for c in calls if c[0] == "spawn"]) == 1 and os.path.exists(e2e_path),
              "ingest_one: the same record outside every window files its repair with a template")
        # a spawn that refuses leaves NO template: an orphan items/<NAME>.md sat untracked in ~/rm/dispatch for 4 days
        # (spawn refused 2026-11-15, 6 tries), then another clone filed the same item with fresh prose and every replay
        # there refused on the different untracked file (incident publish-20261120063531)
        ingest._REPAIRED.clear()
        ingest._REPAIR_ITEMS[0] = {}
        orphan = done_rec(ITEM, rows=(("r1", "PASS"),))
        orphan["result"].update(rows=[dict(dead, chain="c8", detail="canary red"), {"row": "r1", "chain": "c2", "verdict": "PASS",
                                                               "detail": ""}], attempt=orphan["job"]["id"] + ".a7")
        o_cause = R.causes_of(orphan["result"])[0]
        o_path = os.path.join(items_dir, R.repair_base(o_cause) + ".md")
        if os.path.exists(o_path):
            os.remove(o_path)
        ingest.rimflow = lambda *a: (calls.append(a) or (1, "name must be <= 64 chars")) if a[0] == "spawn" \
            else fake(*a)
        del calls[:]
        got = ingest.repair(orphan["job"], orphan["result"], o_cause, orphan)
        check(got and "not filed" in got and len([c for c in calls if c[0] == "spawn"]) == 1,
              "a refused spawn is an error to retry: %r" % got)
        check(not os.path.exists(o_path), "a refused spawn leaves no template behind (%s exists: %s)" % (o_path, os.path.exists(o_path)))
        ingest.rimflow = fake
        del calls[:]
        ingest.repair(orphan["job"], orphan["result"], o_cause, orphan)
        check(len([c for c in calls if c[0] == "spawn"]) == 1 and os.path.exists(o_path),
              "the retry after a refused spawn files it with a fresh template")
        # the pass instrument, both ways
        ok, why = R.repaired_by(rec["result"], name)
        check(not ok and "still carries" in why, "negative control: the sighting fails its own repair: %s" % why)
        good = dict(rec["result"], rows=[dict(dead, verdict="PASS", detail=""), {"row": "r1", "chain": "c2",
                                                                                 "verdict": "PASS", "detail": ""}])
        check(R.repaired_by(good, name)[0], "a re-run where the held chain has a verdict passes")
        check(R.repaired_by(dict(good, rows=[dict(dead, verdict="FAIL", detail="x")]), name + "_2")[0],
              "a FAIL is a verdict, and an _N generation is the same cause")
        check(not R.repaired_by({"outcome": "INVALID", "cause": "HANG", "note": "x"}, name)[0],
              "a run with no sheet does not pass")
        check(not R.repaired_by(dict(good, rows=[]), name)[0], "a DONE run with no verdict row does not pass")
        tmpf = os.path.join(os.path.dirname(items_dir), "orig.json")
        with open(tmpf, "w") as f:
            json.dump(rec, f)
        cli = [sys.executable, os.path.join(HERE, "retest.py"), "passed", tmpf, name]
        check(subprocess.run(cli, capture_output=True, timeout=60).returncode == 1, "retest.py passed: sighting exits 1")
        with open(tmpf, "w") as f:
            json.dump(dict(rec, result=good), f)
        check(subprocess.run(cli, capture_output=True, timeout=60).returncode == 0, "retest.py passed: a verdict exits 0")
        # publish carries the template of a spawned repair, and no other
        shard = ingest.shard_path()
        with open(shard, "a", encoding="utf-8") as f:
            f.write(json.dumps({"seat": "RUNNER", "event": "spawn", "name": name}) + "\n")
        st = "?? infrastructure/state/items/%s.md\n?? infrastructure/state/items/HARNESS_REPAIR_CAUSE_NEVERSPAWN.md\n" \
             " M infrastructure/state/items/OTHER_ITEM.md\n" % name

        class G:
            returncode, stdout = 0, st
        check(ingest.repair_prose_paths(lambda *a: G) == ["infrastructure/state/items/%s.md" % name],
              "publish stages the spawned repair's template only: %s" % ingest.repair_prose_paths(lambda *a: G))
    finally:
        ingest.rimflow, ingest.note_once, ingest.FM.load, ingest.recorded_run, ingest.T.QHOME = saved
        ingest._REPAIR_HISTORY[0] = None
        ingest._REPAIR_ITEMS[0] = None
        ingest._REPAIRED.clear()


def publish_prose_checks():
    """A real publish() (temp repo + bare origin, stand-in lint): the pushed commit carries the RUNNER shard AND the
    spawned repair's items/<NAME>.md; a template whose item was never spawned stays behind, untracked."""
    import ingest as I
    root = tempfile.mkdtemp(prefix="rf_prose_")
    bare, disp = os.path.join(root, "origin.git"), os.path.join(root, "dispatch")

    def sh(*a, cwd=disp):
        return subprocess.run(["git"] + list(a), cwd=cwd, capture_output=True, text=True, timeout=60)
    saved_env = {k: os.environ.pop(k) for k in ("RIMFLOW_LEDGER", "RIMFLOW_ITEMS") if k in os.environ}
    old = I.REPO
    try:
        sh("init", "-q", "--bare", "-b", "main", bare, cwd=root)
        sh("clone", "-q", bare, disp, cwd=root)
        sh("config", "user.email", "st@x")
        sh("config", "user.name", "st")
        shard = os.path.join(disp, I.SHARD_REL)
        os.makedirs(os.path.dirname(shard))
        with open(shard, "w") as f:
            f.write('{"a":1}\n')
        sh("add", I.SHARD_REL)
        sh("commit", "-qm", "init")
        sh("push", "-q", "origin", "HEAD:main")
        lint_py = os.path.join(disp, "src", "RimMandrake", "Utils", "ledger_lint.py")   # untracked stand-in lint
        os.makedirs(os.path.dirname(lint_py))
        with open(lint_py, "w") as f:
            f.write(LINT_CLEAN)
        name, nope = "HARNESS_REPAIR_CAUSE_ABCD1234", "HARNESS_REPAIR_CAUSE_NEVERSPAWN"
        with open(shard, "a") as f:
            f.write(json.dumps({"seat": "RUNNER", "event": "spawn", "name": name}) + "\n")
        items = os.path.join(disp, I.ITEMS_REL)
        os.makedirs(items, exist_ok=True)
        for n in (name, nope):
            with open(os.path.join(items, n + ".md"), "w") as f:
                f.write("# %s\n\n## spec\n" % n)
        I.REPO = disp
        out = I.publish(1)
        sh("fetch", "-q", "origin")
        files = sh("show", "--name-only", "--format=", "origin/main").stdout.split()
        rel = (I.ITEMS_REL.replace(os.sep, "/") + "/%s.md")
        check(out == "pushed", "publish of a spawned repair pushes: %r" % out)
        check(I.SHARD_REL.replace(os.sep, "/") in files and rel % name in files,
              "the pushed commit carries the RUNNER shard and the spawned repair's template: %s" % files)
        check(rel % nope not in files and "??" in sh("status", "--porcelain", "--", rel % nope).stdout,
              "a template for an item never spawned stays behind, untracked: %s" % files)
    finally:
        I.REPO = old
        os.environ.update(saved_env)
        shutil.rmtree(root, ignore_errors=True)


def shared_row_name_checks():
    """RIMMANDRAKE_UNJAM_FINDINGS_FOLD_THREE_ITEMS_ONE_NAME: job J20261112T144249Z-2ac601 FAILed one row id
    ("<chain setup, outside any component>") in three chains whose rows belong to three items, and each item's group
    named its finding alone, so all three got one name and findings_fold refused the ledger. Names are minted over the
    whole job: one row id in several groups gets the chain-salted name, and a single-group job keeps its old names."""
    import ingest as I
    saved = (I.rimflow, I.recorded_run, I.shard_path)
    names = {}

    def fake_rimflow(*a):
        if a[0] == "verify":
            return 0, "%s/run-1@x recorded" % a[1]
        if a[0] == "finding":
            names.setdefault(a[2].split("/run-")[0], []).append(a[a.index("--name") + 1])
        return 0, "ok"
    try:
        I.rimflow, I.recorded_run = fake_rimflow, lambda item, att: None
        I.shard_path = lambda: os.path.join(tempfile.gettempdir(), "rf_ingest_no_such_shard.jsonl")
        rec = done_rec(None, rows=(("x", "FAIL"),), row_items={"c1": "IT_A", "c2": "IT_B", "c3": "IT_C"})
        rows = [{"chain": c, "row": "<chain setup, outside any component>", "verdict": "FAIL", "detail": "d"}
                for c in ("c1", "c2", "c3")]
        res = dict(rec["result"], rows=rows, counts=S.count_verdicts(rows))
        r = I.ingest_done(rec["job"], res, None)
        got = [n for it in sorted(names) for n in names[it]]
        check("error" not in r and sorted(names) == ["IT_A", "IT_B", "IT_C"] and len(set(got)) == 3,
              "one row id FAILing in three items' chains gets three finding names: %s %s" % (names, r))
        names.clear()
        one = done_rec(ITEM)
        I.ingest_done(one["job"], one["result"], ITEM)
        want = [I.finding_name("Mock", r_, one["job"]["id"]) for r_ in ("r2", "r3")]
        check(names.get(ITEM) == want, "a single-item job keeps its names: %s vs %s" % (names.get(ITEM), want))
    finally:
        I.rimflow, I.recorded_run, I.shard_path = saved


def tries_checks():
    """a-verdict-is-not-dropped-by-a-crash: a crash or a timeout of the ingest spends none of the record's tries; a
    refusal by rimflow does."""
    sys.path.insert(0, HERE)
    import ingest as I
    f = getattr(I, "tries_after", lambda pend, err: (pend.get("tries", 0) + 1, pend.get("tries", 0) + 1 >= I.MAX_TRIES))
    for err in ("crash: TimeoutExpired: Command 'cli.py verify' timed out after 120 seconds", "crash: OSError: [Errno 5]"):
        check(f({"tries": 5}, err) == (5, False), "a-verdict-is-not-dropped-by-a-crash: %s (got %s)" % (err[:40], f({"tries": 5}, err)))
    check(f({"tries": 5}, "verify refused: no item X on the ledger") == (6, True),
          "a-verdict-is-not-dropped-by-a-crash: the sixth refusal by rimflow marks the record, as before")
    check(f({}, "verify refused: no item X on the ledger") == (1, False), "a-verdict-is-not-dropped-by-a-crash: the first does not")


def window_and_proofs_checks(env, queue, events, ingest):
    """the-ledger-line-names-the-fault-window; a-proofs-jobs-verdict-lands-on-its-item."""
    w_item, p_item = "WINDOW_ITEM_FIX_IT", "PROOFS_ITEM_FIX_IT"
    for it in (w_item, p_item):
        subprocess.run([sys.executable, CLI, "file", it, "--for", "BENCH", "--title", "t", "--seat", "BENCH"], env=env,
                       capture_output=True, text=True, timeout=120)
    win = {"id": "F20261121T032952Z", "mode": "advisory"}
    put = lambda r: S.dump(r, os.path.join(queue, "done", r["job"]["id"] + ".json"))  # noqa: E731
    inside = dict(done_rec(w_item), fault_window=win)
    dead = dict(done_rec(w_item, "INVALID", "HANG"), fault_window=win)
    clean = done_rec(w_item, rows=(("r1", "PASS"),))
    proofs, pdead = done_rec(p_item, rows=(("A1", "FAIL"),)), done_rec(p_item, "INVALID", "HANG", rows=(("A1", "FAIL"),))
    for r in (proofs, pdead):
        r["job"]["selector"], r["job"]["profile"] = {"proofs": ["A1"]}, "tier:mods__base"
    pwin = dict(done_rec(p_item, rows=(("A2", "PASS"),)), fault_window=win)
    pwin["job"]["selector"], pwin["job"]["profile"] = {"proofs": ["A2"]}, "tier:mods__base"
    for r in (inside, dead, clean, proofs, pdead, pwin):
        put(r)
    ingest()
    ev = events()
    has = lambda e: "[inside machine-fault window F20261121T032952Z]" in json.dumps(e)  # noqa: E731
    mine = [e for e in ev if e.get("id") == w_item or str(e.get("from", "")).startswith(w_item)]
    ver = {json.dumps(e.get("evidence")).split("testq ")[1][:28]: has(e) for e in mine if e["event"] == "verify"}
    check(sorted(ver.values()) == [False, True], "the-ledger-line-names-the-fault-window: the inside verify says so, the clean one does not (%s)" % ver)
    fnd = [e for e in mine if e["event"] == "finding"]
    check(len(fnd) == 2 and all(map(has, fnd)), "the-ledger-line-names-the-fault-window: each finding says so")
    check(any(has(e) for e in mine if e["event"] == "note"), "the-ledger-line-names-the-fault-window: a no-verdict note says so")
    pv = [e for e in ev if e["event"] == "verify" and e.get("id") == p_item]
    check(sorted(e["result"] for e in pv) == ["fail", "pass"] and all(e["config"] == "steve-proofs" for e in pv)
          and any("A1 FAIL d" in e["evidence"] for e in pv) and [has(e) for e in pv if e["result"] == "pass"] == [True],
          "a-proofs-jobs-verdict-lands-on-its-item: one verify each, its clause named, its window named (%s)" % pv)
    check(not [e for e in ev if e["event"] == "finding" and str(e.get("from", "")).startswith(p_item)]
          and any(e["event"] == "note" and e.get("id") == p_item and "INVALID/HANG" in e["text"] for e in ev),
          "a-proofs-jobs-verdict-lands-on-its-item: no finding; a job with no verdict is a note")
    n = len(ev)
    for r in (inside, proofs):
        put(r)          # unmarked: the run is reused
    ingest()
    check(len(events()) == n, "a second ingest of them writes nothing")


def t_self_healing_threshold(queue, events, ingest):
    def sight(finish, prior=None):
        rec = done_rec(None, rows=(("surprised", "UNMEASURED"),)) if prior is None else json.loads(json.dumps(prior))
        rec["result"]["rows"][0]["detail"] = "a surprise ended this chain on the threshold fixture"
        rec["finished"] = finish
        if prior:
            rec["result"]["attempt"] = rec["job"]["id"] + ".a2"
        fn = rec["result"]["attempt"] + ".json"
        S.dump(rec, os.path.join(queue, "done", fn))
        before = len(events())
        ingest()
        acts = [(e["event"], e.get("id")) for e in events()[before:]]
        return rec, acts

    sight("2026-11-01T10:00:00Z")
    first, acts = sight("2026-11-02T10:00:01Z")
    check(acts == [("note", FILL)], "one recent self-healing job only notes the filler host: %s" % acts)
    _, acts = sight("2026-11-02T10:00:02Z", prior=first)
    check(acts == [("note", FILL)], "a second attempt of the same job still only notes: %s" % acts)
    _, acts = sight("2026-11-02T10:01:00Z")
    check(acts == [("note", FILL)], "two distinct jobs in 24 h only note: %s" % acts)
    _, acts = sight("2026-11-02T10:02:00Z")
    check([ev for ev, _ in acts] == ["spawn"], "the third distinct job within 24 h files one repair: %s" % acts)


def publish_tool_checks():
    """The danger: publish.replay() reads sys.modules[__name__]; a by-path load that is not registered raises KeyError
    there, and each ledger publish of the test lane, the steward and the alarm filer fails (seen 2026-12-12)."""
    import ingest
    sys.modules.pop("rm_publish_tool", None)
    pub = ingest.load_publish_tool()
    check(sys.modules.get(pub.__name__) is pub,
          "the publish tool that ingest loads by path is registered in sys.modules under its own name")


def nul_byte_note_checks():
    """HARNESS_REPAIR_CAUSE_17704C88_2: UTF-16LE stderr in result.note left NUL bytes that crashed ingest.rimflow()
    with ValueError: embedded null byte on every retry. rimflow() strips NUL bytes from its argv."""
    import ingest as I
    seen = []

    class _P:
        returncode = 0
        stdout = "ok"
        stderr = ""

    real = I.own_cgroup.run
    try:
        I.own_cgroup.run = lambda argv, **kw: (seen.append(list(argv)), _P())[1]
        rc, out = I.rimflow("note", "ITEM_1", "--text", "A\x00 \x00c\x00o\x00n\x00n\x00")
        rc2, _ = I.rimflow("note", "ITEM_1", "--text", "plain note text")
    finally:
        I.own_cgroup.run = real
    check(rc == 0 and seen and all("\x00" not in a for a in seen[0]) and seen[0][-1] == "A conn",
          "ingest.rimflow strips embedded NUL bytes before subprocess execution: %r" % (seen[:1],))
    check(rc2 == 0 and len(seen) >= 2 and seen[1][-1] == "plain note text",
          "STAYS GREEN: ingest.rimflow preserves normal note text unchanged: %r" % (seen[1:2],))


def main():
    tries_checks()
    crash_checks()
    review_r1_checks()
    shared_row_name_checks()
    nul_byte_note_checks()
    tmp = tempfile.mkdtemp(prefix="rf_ingest_")
    try:
        queue, items = os.path.join(tmp, "queue"), os.path.join(tmp, "items")
        led = os.path.join(tmp, "ledger", "events.jsonl")
        for d in (os.path.join(queue, "done"), items, os.path.dirname(led)):
            os.makedirs(d)
        open(led, "w").close()
        env = {k: v for k, v in os.environ.items() if k not in ("RIMFLOW_SEAT", "CLAUDE_PROJECT_DIR")}
        env.update(TESTQ_QUEUE=queue, RIMFLOW_LEDGER=led, RIMFLOW_ITEMS=items, TESTQ_INGEST_PUSH="0")
        r = subprocess.run([sys.executable, CLI, "file", ITEM, "--for", "BENCH", "--title", "t", "--seat", "BENCH"],
                           env=env, capture_output=True, text=True, timeout=120)
        check(r.returncode == 0, "the test item is filed in the temp ledger: %s" % r.stderr[-200:])
        r = subprocess.run([sys.executable, CLI, "file", LANE, "--for", "BENCH", "--title", "t", "--seat", "BENCH"],
                           env=env, capture_output=True, text=True, timeout=120)
        check(r.returncode == 0, "the lane host item is filed in the temp ledger: %s" % r.stderr[-200:])
        for it in (MANY_A, MANY_B, FILL):
            subprocess.run([sys.executable, CLI, "file", it, "--for", "BENCH", "--title", "t", "--seat", "BENCH"],
                           env=env, capture_output=True, text=True, timeout=120)
        shard = os.path.join(tmp, "ledger", "events", "RUNNER.jsonl")

        def events():
            try:
                return [json.loads(x) for x in open(shard)]
            except OSError:
                return []

        def ingest():
            return subprocess.run([sys.executable, os.path.join(HERE, "ingest.py")], env=env, capture_output=True,
                                  text=True, timeout=300)

        recs = {"fail": done_rec(ITEM), "pass": done_rec(ITEM, rows=(("r1", "PASS"),)),
                "partial": done_rec(ITEM, rows=(("r1", "PASS"), ("r4", "UNMEASURED"))),
                "invalid": done_rec(ITEM, "INVALID", "HANG"), "noitem": done_rec(None),
                "noitem_pass": done_rec(None, rows=(("r1", "PASS"), ("r4", "UNMEASURED"))),
                "unknown": done_rec("NO_SUCH_ITEM_HERE"), "late": done_rec(LATE),
                "canary": done_rec(None, "INVALID", "CANARY"),
                # TESTQ_INGEST_FIX_ONE_ITEM_MANY_ROWS: one sheet, two items; ITEM's own row PASSes, MANY's rows FAIL
                "many": done_rec(None, rows=(("m1", "PASS"), ("m2", "FAIL"), ("m3", "PASS")),
                                 row_items={"m1": MANY_A, "m2": MANY_B, "m3": MANY_B})}
        for k, rec in recs.items():
            S.dump(rec, os.path.join(queue, "done", rec["job"]["id"] + ".json"))
        r = ingest()
        check(r.returncode == 0, "ingest runs: %s" % r.stderr[-300:])
        evs = events()
        mv = {e["id"]: e["result"] for e in evs if e["event"] == "verify" and e.get("id") in (MANY_A, MANY_B)}
        check(mv == {MANY_A: "pass", MANY_B: "fail"},
              "one sheet, two items: each verdict comes from that item's own rows only: %s" % mv)
        mf = [e for e in evs if e["event"] == "finding" and e["from"].startswith(MANY_B + "/run-")]
        check(len(mf) == 1 and not [e for e in evs if e["event"] == "finding" and e["from"].startswith(MANY_A)],
              "the FAIL row's finding hangs off its own item's run")
        verifies = [e for e in evs if e["event"] == "verify" and e.get("id") not in (LANE, MANY_A, MANY_B, FILL)]
        check(sorted(e["result"] for e in verifies) == ["fail", "partial", "pass"],
              "one verify per DONE job, results fail/pass/partial: %s" % [e["result"] for e in verifies])
        check({e["result"]: e.get("outcome") for e in verifies} == {"pass": None, "fail": None, "partial": "COULD NOT LOOK"},
              "ingest-says-could-not-look: the partial run, unmeasured rows and no FAIL row, says COULD NOT LOOK: %s"
              % [(e["result"], e.get("outcome")) for e in verifies])
        check(all(e["seat"] == "RUNNER" and e["config"] == "steve-targeted" and e["sha"] == "def5678" and
                  "Mock_1.html" in e["evidence"] for e in verifies), "verifies carry seat, config, sha and the sheet")
        fnd = [e for e in evs if e["event"] == "finding" and e.get("id") != LANE and not e["from"].startswith(("MANY_ROWS", FILL))]
        check(len(fnd) == 2 and all(e["from"].startswith(ITEM + "/run-") and e["type"] == "UNTRIAGED" for e in fnd),
              "one finding per FAIL row, from its run: %s" % [e["name"] for e in fnd])
        notes = [e for e in evs if e["event"] == "note"]
        check(len(notes) == 1 and "INVALID/HANG" in notes[0]["text"], "a non-DONE run is a note, not a verify")
        def rec_of(k):
            return json.load(open(os.path.join(queue, "done", recs[k]["job"]["id"] + ".json")))

        cid = "STEVE_LANE_CANARY_RED_" + recs["canary"]["job"]["id"][-6:].upper()
        lv = [e for e in evs if e["event"] == "verify" and e.get("id") == LANE]
        lf = [e for e in evs if e["event"] == "finding" and e.get("name") == cid]
        check(len(lv) == 1 and lv[0]["result"] == "fail" and lv[0]["config"] == "steve-lane" and len(lf) == 1
              and "paused" in lf[0].get("why", ""),
              "a red canary records one failed lane run on %s and one finding naming the pause, with no job item: %s"
              % (LANE, rec_of("canary").get("ingested")))

        fv = [e for e in evs if e["event"] == "verify" and e.get("id") == FILL]
        ff = [e for e in evs if e["event"] == "finding" and e["from"].startswith(FILL + "/run-")]
        check(len(fv) == 1 and fv[0]["result"] == "fail" and fv[0]["config"] == "steve-filler" and recs["noitem"]["result"]["attempt"] in fv[0]["evidence"]
              and len(ff) == 2 and all(e["type"] == "UNTRIAGED" for e in ff)
              and rec_of("noitem")["ingested"].get("result") == "fail",
              "an item-less job's FAIL rows are heard: one fail verify on %s and one finding per FAIL row: %s"
              % (FILL, rec_of("noitem").get("ingested")))
        check("skipped" in rec_of("noitem_pass")["ingested"],
              "no item and no FAIL row -> skipped: %s" % rec_of("noitem_pass").get("ingested"))
        check(all("ingested" not in rec_of(k) and rec_of(k)["ingest_pending"]["tries"] == 1 for k in ("unknown", "late")),
              "an unknown item -> pending a retry, not marked: %s" % rec_of("unknown").get("ingest_pending"))
        n = len(evs)
        ingest()
        check(len(events()) == n, "a second ingest writes nothing")
        p = os.path.join(queue, "done", recs["fail"]["job"]["id"] + ".json")
        rec = json.load(open(p))
        run = rec["ingested"]["run"]
        del rec["ingested"]
        S.dump(rec, p)
        ingest()
        again = json.load(open(p))["ingested"]
        check(len(events()) == n and again.get("run") == run and len(again.get("findings", [])) == 2,
              "an ingest that died before marking reuses its run and findings: %s" % again)
        r = subprocess.run([sys.executable, CLI, "file", LATE, "--for", "BENCH", "--title", "t", "--seat", "BENCH"],
                           env=env, capture_output=True, text=True, timeout=120)
        check(r.returncode == 0, "the late item is filed: %s" % r.stderr[-200:])
        r = subprocess.run([sys.executable, os.path.join(HERE, "ingest.py")], env=dict(env, TESTQ_INGEST_RETRY_S="0"),
                           capture_output=True, text=True, timeout=300)
        late = [e for e in events() if e.get("id") == LATE]
        check(rec_of("late").get("ingested", {}).get("result") == "fail" and len(late) == 3,
              "an item filed late is verified on the retry, with its findings: %d events, %s %s"
              % (len(late), rec_of("late").get("ingest_pending"), r.stderr[-300:]))
        check(rec_of("unknown")["ingest_pending"]["tries"] == 2, "a never-filed item counts its tries")
        subprocess.run([sys.executable, os.path.join(HERE, "ingest.py")],
                       env=dict(env, TESTQ_INGEST_RETRY_S="0", TESTQ_INGEST_MAX_TRIES="3"),
                       capture_output=True, text=True, timeout=300)
        u = rec_of("unknown")
        check("error" in u.get("ingested", {}) and "ingest_pending" not in u, "the last try marks it with the error")
        t_self_healing_threshold(queue, events, ingest)
        # a standing host (TESTQ_HOST_ITEM) hosts only item-less jobs: a job that names its own item is not noted there
        harness_checks(env)
        quarantine_repair_checks(env)
        withdraw_checks()
        withdraw_ledger_checks(env)
        template_checks(env)
        window_and_proofs_checks(env, queue, events, ingest)
        hr =done_rec(ITEM, "INVALID", "HANG")
        S.dump(hr, os.path.join(queue, "done", hr["job"]["id"] + ".json"))
        subprocess.run([sys.executable, os.path.join(HERE, "ingest.py")], env=dict(env, TESTQ_HOST_ITEM=MANY_A),
                       capture_output=True, text=True, timeout=300)
        hn = [e for e in events() if e["event"] == "note" and hr["result"]["attempt"] in e.get("text", "")
              and not e["id"].startswith("HARNESS_REPAIR_")]
        check([e["id"] for e in hn] == [ITEM], "a non-DONE job with an item notes that item only, not the host: %s"
              % [e["id"] for e in hn])
        # a non-DONE job whose item is not on the ledger yet: the refused note is retried, not lost, and written once
        nl = done_rec(NOTE_LATE, "INVALID", "HANG")
        nlp = os.path.join(queue, "done", nl["job"]["id"] + ".json")
        S.dump(nl, nlp)
        ingest()
        check("ingested" not in json.load(open(nlp)) and json.load(open(nlp))["ingest_pending"]["tries"] == 1,
              "a non-DONE note refused for an unfiled item is pending a retry, not marked: %s"
              % json.load(open(nlp)).get("ingested"))
        subprocess.run([sys.executable, CLI, "file", NOTE_LATE, "--for", "BENCH", "--title", "t", "--seat", "BENCH"],
                       env=env, capture_output=True, text=True, timeout=120)
        for _ in range(2):
            subprocess.run([sys.executable, os.path.join(HERE, "ingest.py")], env=dict(env, TESTQ_INGEST_RETRY_S="0"),
                           capture_output=True, text=True, timeout=300)
            p2 = json.load(open(nlp))
            p2.pop("ingested", None)
            S.dump(p2, nlp)                     # unmark: a re-run must not note twice
        nn = [e for e in events() if e["event"] == "note" and e.get("id") == NOTE_LATE]
        check(len(nn) == 1, "the retried note lands once on the late item: %d notes" % len(nn))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    publish_checks()
    peer_dirty_checks()
    publish_prose_checks()
    leftover_checks()
    fresh_lock_checks()
    publish_tool_checks()
    print("\n%d failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
