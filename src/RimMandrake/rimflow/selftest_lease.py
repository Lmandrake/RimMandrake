#!/usr/bin/env python3
"""Selftest for rimflow redesign step 3: expiring claim leases and the dispatcher lock.

    python3 src/RimMandrake/rimflow/selftest_lease.py

Drives the real `cli.py` as subprocesses against a throwaway ledger in a temp dir
(`RIMFLOW_LEDGER`/`RIMFLOW_ITEMS`) and a git FIXTURE (`RIMFLOW_GITINDEX`), so no case reads
this repo's history or writes its ledger. The lock is the redirected-ledger lock beside the
temp ledger (lease.lock_path), never the real git dir's.

Cases: concurrent `next` callers get different items (with a sanity probe proving they DO
race for one top item without the lease); expiry -> re-offer labelled LAPSED, through the
git check, and RECONCILE when git names the item; wrong token refused; renew keeps it,
renew after expiry refused; claim hides the item and the queue view shows it active;
reassign/reclaim revoke; replay judges by event timestamps; an OLD reader (462ad47c30ae, the
last commit before step 3) tolerates every lease event; a drop or supersede of an item under
another run's live lease is refused, and goes on once that lease has lapsed.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CLI = os.path.join(HERE, "cli.py")
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
OLD_REF = "462ad47c30ae"
PKG = "src/RimMandrake/rimflow"
sys.path.insert(0, os.path.dirname(HERE))

from rimflow import lease, model                                  # noqa: E402

PASS, FAIL = [], []
CTX = {}



def _fx(base, n):
    """A fixture id in the SUBJECT_INTENT_TWIST form (`rimflow file` refuses `_N`)."""
    return base + ("_PROBE_FIXTURE" if n == 1 else "_PROBE_N%d" % n)

def case(name, fn):
    try:
        fn()
        PASS.append(name)
        print("ok    %s" % name)
    except AssertionError as e:
        FAIL.append(name)
        print("FAIL  %s\n        %s" % (name, e))
    except Exception as e:                                       # noqa: BLE001
        FAIL.append(name)
        print("FAIL  %s\n        unexpected %s: %s" % (name, type(e).__name__, e))


# ---------------------------------------------------------------------------
def fresh(name, commits=()):
    d = os.path.join(CTX["root"], name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "items"))
    CTX["dir"] = d
    with open(os.path.join(d, "gitfixture.json"), "w") as fh:
        json.dump({"ref": "origin/main", "head": "f" * 40, "commits": list(commits)}, fh)
    return d


def env(seat="FOUNDRY", ttl=None, role_unit=None, now=None):
    e = {k: v for k, v in os.environ.items()
         if k not in ("RIMFLOW_SEAT", "AGENT_SEAT", "CLAUDE_SESSION_ID", "RIMFLOW_GITINDEX",
                      "RIMFLOW_LEASE_TTL", "RIMFLOW_DISPATCH_LOCK", "RIMFLOW_TEST_NOW")}
    e["RIMFLOW_LEDGER"] = os.path.join(CTX["dir"], "events.jsonl")
    e["RIMFLOW_ITEMS"] = os.path.join(CTX["dir"], "items")
    e["RIMFLOW_SCHEDULE"] = os.path.join(CTX["dir"], "no_schedule.json")  # the live seat_focus must not filter fixtures
    e["RIMFLOW_PROBE"] = "no-reading"
    e["RIMFLOW_SEAT"] = seat
    e["RIMFLOW_GITINDEX"] = os.path.join(CTX["dir"], "gitfixture.json")
    if ttl is not None:
        e["RIMFLOW_LEASE_TTL"] = str(ttl)
    if now is not None:                              # the fake clock (model._clock): epoch seconds
        e["RIMFLOW_TEST_NOW"] = str(now)
    # None or "" = no launched run (a window, whose claim prints the renew line these tests read); else that run's unit.
    # The caller's own RM_ROLE_UNIT never leaks in: a launched run's claim prints no renew line (cli._print_lease).
    e.pop("RM_ROLE_UNIT", None)
    if role_unit:
        e["RM_ROLE_UNIT"] = role_unit
    return e


def run(*args, **kw):
    cli = kw.get("cli", CLI)
    if CTX.get("cli_delay"):            # --cli-delay: a CLI start this much slower, as under the ./publish door's load
        time.sleep(CTX["cli_delay"])
    e = env(kw.get("seat", "FOUNDRY"), kw.get("ttl"), kw.get("role_unit"), kw.get("now"))
    e.update(kw.get("extra") or {})
    p = subprocess.run(list(kw.get("via") or ()) + [sys.executable, cli] + list(args), capture_output=True, cwd=REPO,
                       env=e)
    return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


def ok(*args, **kw):
    rc, out, err = run(*args, **kw)
    assert rc == 0, "`%s` exited %d\n  stdout: %s\n  stderr: %s" % (
        " ".join(args), rc, out.strip()[-700:], err.strip()[-700:])
    return out


def refused(needle, *args, **kw):
    rc, out, err = run(*args, **kw)
    assert rc != 0, "`%s` should have been refused:\n%s" % (" ".join(args), out)
    assert needle.lower() in (out + err).lower(), "refused without %r:\n%s%s" % (needle, out, err)
    return err


def ready(iid, seat="FOUNDRY"):
    """Filed, then plain `ready` and unleased (claim + the owning seat's own reclaim)."""
    ok("file", iid, "--for", seat, "--title", "lease test %s" % iid, seat=seat)
    ok("claim", iid, seat=seat)
    ok("reclaim", iid, seat=seat)


def reserved(out):
    """-> (item id, token) a `next`/`claim` reserved, from its printed instructions."""
    m = re.search(r"rimflow renew (\S+) --token (\S+)", out)
    assert m, "nothing was reserved:\n" + out
    return m.group(1), m.group(2)


def events(verb=None):
    out = []
    for root, _d, files in os.walk(CTX["dir"]):
        for f in files:
            if f.endswith(".jsonl"):
                with open(os.path.join(root, f), encoding="utf-8") as fh:
                    out += [json.loads(l) for l in fh if l.strip()]
    return [e for e in out if verb is None or e.get("event") == verb]


def parallel(n, *args, **kw):
    """Run `cli.py *args` n times at once (released together); -> [stdout]."""
    gate = threading.Barrier(n)
    outs = [None] * n

    def one(i):
        gate.wait()
        outs[i] = ok(*args, **kw)
    ts = [threading.Thread(target=one, args=(i,)) for i in range(n)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    return outs


# ---------------------------------------------------------------------------
N = 6


def t_peek_callers_race_for_one_item_sanity_probe():
    """The failure shape, measured: without a reservation every caller gets the SAME top
    item. If this ever stops holding, the concurrency case below proves nothing."""
    fresh("probe")
    for i in range(N):
        ready(_fx("RACE_ITEM_HERE", i + 1))
    outs = parallel(N, "next", "--peek")
    # the top item is the first line that is not a "(...)" header: the header count is per machine (SteveDesktop adds
    # "(companion grant UNMEASURED ...)", because the grant folder is on Archmagi; a fixed line index read "(game")
    # a header is any line whose first word opens with "(", indented or not (a checkout that reads no game lock prints an
    # indented "(game ..." line: the publish tree check read {'(game'} on 2026-11-27)
    tops = {next((ln.split()[0] for ln in o.split("\n") if ln.split() and not ln.split()[0].startswith("(")), None)
            for o in outs}
    assert tops == {"RACE_ITEM_HERE_PROBE_FIXTURE"}, (tops, [o[:300] for o in outs[:1]])


def t_concurrent_next_callers_get_different_items():
    fresh("concurrent")
    for i in range(N):
        ready(_fx("RACE_ITEM_HERE", i + 1))
    outs = parallel(N, "next")
    got = [reserved(o) for o in outs]
    ids = [g[0] for g in got]
    assert len(set(ids)) == N, "two callers were handed the same item: %r" % ids
    assert len({g[1] for g in got}) == N, "tokens must be unique per reservation"
    # exactly one `take` per caller (the fixture's own claim+reclaim leases excluded)
    takes = [e for e in events("lease") if e["token"] in {g[1] for g in got}]
    assert len(takes) == N and all(e["action"] == "take" for e in takes), takes
    # a seventh caller finds every item reserved -> nothing, and says why
    out = ok("next")
    assert "nothing offered" in out and "LEASED" in out, out
    # ...and the state did not move: a reservation is not a start
    w = model.replay(_read())
    assert all(w.items[i].state == "ready" for i in ids), {i: w.items[i].state for i in ids}


def t_concurrent_claimable_offers_are_reserved_too():
    """`next` with nothing ranked offers the oldest PROPOSED item; that is reserved too."""
    fresh("concurrent_proposed")
    for i in range(3):
        ok("file", _fx("PROPOSED_ITEM_HERE", i + 1), "--for", "FOUNDRY", "--title", "p")
    outs = parallel(3, "next")
    ids = sorted(reserved(o)[0] for o in outs)
    assert ids == ["PROPOSED_ITEM_HERE_PROBE_FIXTURE", "PROPOSED_ITEM_HERE_PROBE_N2", "PROPOSED_ITEM_HERE_PROBE_N3"], ids


def t_another_seats_next_is_a_read():
    """A Conductor window reading FOUNDRY's next item takes no lease; FOUNDRY's own window does."""
    fresh("otherseat")
    ready("OTHER_READ_ITEM_PROBE_FIXTURE")
    before = len(events())
    e = env()
    e.pop("RIMFLOW_SEAT")
    e["AGENT_SEAT"] = "BENCH"
    p = subprocess.run([sys.executable, CLI, "next", "--seat", "FOUNDRY"], capture_output=True, cwd=REPO, env=e)
    out = p.stdout.decode("utf-8", "replace")
    assert p.returncode == 0 and "read-only" in out and "OTHER_READ_ITEM_PROBE_FIXTURE" in out, out
    assert len(events()) == before, "a read wrote events: %r" % events()[before:]
    e["AGENT_SEAT"] = "FOUNDRY"
    subprocess.run([sys.executable, CLI, "next", "--seat", "FOUNDRY"], capture_output=True, cwd=REPO, env=e)
    assert len(events()) > before, "sanity: the seat's own next must lease, or this case proves nothing"


def t_wrong_token_refused():
    fresh("wrong_token")
    ready("TOKEN_CHECK_ITEM_PROBE_FIXTURE")
    iid, tok = reserved(ok("next"))
    refused("does not hold", "renew", iid, "--token", "FOUNDRY.someone.deadbeef")
    refused("does not hold", "release", iid, "--token", "FOUNDRY.someone.deadbeef")
    # a token-less claim is a TAKE, and the item is someone else's live lease
    refused("LEASED until", "claim", iid)
    # the holder's own token works, and the claim STARTS it
    out = ok("claim", iid, "--token", tok)
    assert "-> doing" in out, out
    ok("release", iid, "--token", tok)
    refused("already released", "release", iid, "--token", tok)


def t_renew_keeps_it_and_expiry_reoffers_through_the_git_check():
    """On the fake clock (RIMFLOW_TEST_NOW), so a slow CLI start cannot move any step in time. It laid a 6 s TTL out on
    the wall clock before, and a renew that started late under the ./publish door's load found the lease lapsed
    (RIMMANDRAKE_STEADY_LEASE_RENEW_TEST_WALL_CLOCK_SIX_SECONDS). S = the take; TTL 6 s:
      renew   at S+3   -> the renewed expiry is S+9
      check   at S+7   -> the ORIGINAL lease (S+6) has lapsed; the renewed one has not, so nothing may be offered
      expiry  at S+10  -> past the renewed expiry: renew is refused, and `next` offers it again as LAPSED."""
    fresh("renew_expiry")
    ready("RENEWED_ITEM_HERE_PROBE_FIXTURE")
    S = int(time.time())
    iid, tok = reserved(ok("next", ttl=6, now=S))
    out = ok("renew", iid, "--token", tok, ttl=6, now=S + 3)
    assert "renewed" in out, out
    out = ok("next", ttl=6, now=S + 7)
    assert "nothing offered" in out, "a renewed lease was re-offered:\n" + out
    refused("EXPIRED", "renew", iid, "--token", tok, ttl=6, now=S + 10)
    out = ok("next", ttl=6, now=S + 10)
    assert reserved(out)[0] == iid, out
    assert "LAPSED LEASE" in out and "was checked: no unjudged commit" in out, out
    assert "rimflow claim %s --token" % iid in out, out


def t_the_fake_clock_is_refused_on_the_real_ledger():
    """RIMFLOW_TEST_NOW stamps and judges at a false time, so it is honoured only on a test ledger (model._clock)."""
    saved = {k: os.environ.get(k) for k in ("RIMFLOW_TEST_NOW", "RIMFLOW_LEDGER")}
    try:
        os.environ["RIMFLOW_TEST_NOW"] = "1000"
        os.environ.pop("RIMFLOW_LEDGER", None)
        try:
            model.epoch_now()
        except RuntimeError as e:
            assert "not a test ledger" in str(e), e
        else:
            raise AssertionError("RIMFLOW_TEST_NOW was honoured with no test ledger")
        os.environ["RIMFLOW_LEDGER"] = os.path.join(model.REAL_LEDGER, "events.jsonl")
        try:
            model.now()
        except RuntimeError:
            pass
        else:
            raise AssertionError("RIMFLOW_TEST_NOW was honoured on the real ledger")
        os.environ["RIMFLOW_LEDGER"] = os.path.join(CTX["root"], "x", "events.jsonl")
        assert model.epoch_now() == 1000 and model.now() == "1970-01-01T00:16:40Z", (model.epoch_now(), model.now())
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def t_expired_claim_comes_back_as_reconcile_when_git_names_it():
    """(d): a `doing` item whose lease lapsed is offerable again — but git names it, so the
    offer is RECONCILE, never 'build this'."""
    fresh("expiry_reconcile")
    ok("file", "BUILT_THEN_LAPSED_PROBE_FIXTURE", "--for", "FOUNDRY", "--title", "t")
    S = int(time.time())     # the fake clock: the lapse is S+1, read at S+10, so a slow CLI start moves nothing
    out = ok("claim", "BUILT_THEN_LAPSED_PROBE_FIXTURE", ttl=1, now=S)
    assert "-> doing" in out, out
    with open(os.path.join(CTX["dir"], "gitfixture.json"), "w") as fh:
        json.dump({"ref": "origin/main", "head": "f" * 40, "commits": [
            {"sha": "a1b2c3d4e" + "0" * 31, "ts": "2099-01-01T00:00:00Z",
             "subject": "BUILT_THEN_LAPSED_PROBE_FIXTURE: the whole build", "body": "",
             "files": ["src/RimMandrake/X/Defs/X.xml"]}]}, fh)
    out = ok("next", now=S + 10)
    assert "RECONCILE BUILT_THEN_LAPSED_PROBE_FIXTURE" in out, out
    assert "LAPSED LEASE" in out and "judge them before anything is rebuilt" in out, out
    assert "rimflow claim BUILT_THEN_LAPSED_PROBE_FIXTURE --token" not in out, out


def t_claim_hides_the_item_and_the_view_shows_it_active():
    fresh("claim_hides")
    # BENCH: FOUNDRY is retired and its queue view is no longer rendered (FOUNDRY_LITERALS_EXCISE_FROM_CODE)
    ok("file", "CLAIMED_AND_HIDDEN_PROBE_FIXTURE", "--for", "BENCH", "--title", "t", seat="BENCH")
    ok("file", "SECOND_IN_LINE_PROBE_FIXTURE", "--for", "BENCH", "--title", "t", seat="BENCH")
    ok("claim", "CLAIMED_AND_HIDDEN_PROBE_FIXTURE", seat="BENCH")
    out = ok("next", seat="BENCH")
    assert reserved(out)[0] == "SECOND_IN_LINE_PROBE_FIXTURE", out
    view = ok("queue", "BENCH", seat="BENCH")
    prog = view[view.index("# IN PROGRESS"):view.index("# BLOCKED")]
    assert "## CLAIMED_AND_HIDDEN_PROBE_FIXTURE" in prog and "## SECOND_IN_LINE_PROBE_FIXTURE" in prog, prog
    assert prog.count("lease:    LIVE") == 2, prog
    nxt = view[view.index("# NEXT"):view.index("# IN PROGRESS")]
    assert "## " not in nxt, nxt
    # why says who holds it, not "state is ready"
    assert "LEASED until" in ok("why", "SECOND_IN_LINE_PROBE_FIXTURE")


def plant_drain(seat, sid):
    """A window of `seat` whose restart is pending: a `claude` shim (seat_restart.doorbell.claude_ancestor finds it by
    its process name), its session file, and the Dispatcher's state and schedule saying that session drains. -> (the
    argv prefix that runs a command inside that window, the env that points the readers at the plant)."""
    d = os.path.join(CTX["dir"], "drain")
    os.makedirs(os.path.join(d, "home", "sessions"))
    os.makedirs(os.path.join(d, "state"))
    shim = os.path.join(d, "claude")
    with open(shim, "w") as fh:     # not `exec "$@"`: the shim must stay alive as the command's parent
        fh.write('#!/bin/sh\nprintf \'{"pid": %%d, "sessionId": "%s"}\' $$ > "$CLAUDE_CONFIG_DIR/sessions/$$.json"\n'
                 '"$@"\n' % sid)
    os.chmod(shim, 0o755)
    with open(os.path.join(d, "state", "state.json"), "w") as fh:
        json.dump({"seat_restart": {seat: {"session_id": sid, "state": "pending", "reason": "planted drain"}}}, fh)
    with open(os.path.join(d, "schedule.json"), "w") as fh:
        json.dump({"seat_restart": {"enabled": True, "seats": {seat: {}}}}, fh)
    return [shim], {"CLAUDE_CONFIG_DIR": os.path.join(d, "home"), "RM_DISPATCHER_STATE": os.path.join(d, "state"),
                    "RM_SEAT_RESTART_SCHEDULE": os.path.join(d, "schedule.json")}


def t_a_draining_window_still_leases_on_a_test_ledger():
    """A selftest run inside a window whose restart is pending must not read that window's drain. `next` reads the drain
    of the nearest `claude` process, so inside the Conductor window (seat BENCH) during its restart the BENCH `next` of
    t_claim_hides_the_item_and_the_view_shows_it_active printed DRAINING, reserved nothing, and read red at the
    ./publish door (RIMMANDRAKE_STEADY_LEASE_CLAIM_TEST_FLAKED_AT_PUBLISH_DOOR_TONIGHT). A drain binds the real ledger's
    work; a test ledger's `next` leases its own fixtures."""
    fresh("draining_window")
    via, plant = plant_drain("BENCH", "planted-drain-sid")
    # sanity: inside the plant, on the REAL ledger (no RIMFLOW_LEDGER), the window IS draining; else this proves nothing
    probe = ("import os, sys; sys.path.insert(0, %r); os.chdir(%r); import cli; print('DRAIN=%%s' %% cli._draining('BENCH'))"
             % (HERE, HERE))
    e = {k: v for k, v in env("BENCH").items() if k not in ("RIMFLOW_LEDGER", "RIMFLOW_ITEMS")}
    e.update(plant)
    p = subprocess.run(via + [sys.executable, "-c", probe], capture_output=True, cwd=REPO, env=e)
    sout = p.stdout.decode("utf-8", "replace")
    assert "DRAIN=planted drain" in sout, ("the plant does not drain the window", sout, p.stderr.decode()[-500:])
    ok("file", "LEASED_IN_A_RESTART_PROBE_FIXTURE", "--for", "BENCH", "--title", "t", seat="BENCH")
    out = ok("next", seat="BENCH", via=via, extra=plant)
    assert "DRAINING:" not in out and reserved(out)[0] == "LEASED_IN_A_RESTART_PROBE_FIXTURE", out


def t_start_still_works_and_reclaim_revokes():
    fresh("start_reclaim")
    ok("file", "SCRIPTED_START_ITEM_PROBE_FIXTURE", "--for", "FOUNDRY", "--title", "t")
    iid, tok = reserved(ok("next"))
    assert "-> doing" in ok("start", iid), "a bare start must keep working for scripts"
    ok("reclaim", iid)
    refused("does not hold", "renew", iid, "--token", tok)
    out = ok("next")
    assert reserved(out)[0] == iid and "LAPSED" not in out, out


def t_replay_judges_by_event_timestamps():
    """Liveness at replay is the event's own ts vs `expires` — pure over the ledger."""
    def ev(ts, **kw):
        return dict({"ts": ts, "seat": "FOUNDRY", "id": "PURE_REPLAY_ITEM_PROBE_FIXTURE"}, **kw)
    base = [ev("2026-10-07T00:00:00Z", event="file", title="t", kind="task",
               **{"for": "FOUNDRY"}),
            ev("2026-10-07T00:00:01Z", event="lease", action="take", token="FOUNDRY.a.00000001",
               expires="2026-10-07T00:45:01Z")]
    late_renew = ev("2026-10-07T00:46:00Z", event="lease", action="renew",
                    token="FOUNDRY.a.00000001", expires="2026-10-07T01:31:00Z")
    rival = ev("2026-10-07T00:30:00Z", event="lease", action="take",
               token="FOUNDRY.b.00000002", expires="2026-10-07T01:15:00Z")
    after = ev("2026-10-07T00:46:00Z", event="lease", action="take",
               token="FOUNDRY.b.00000002", expires="2026-10-07T01:31:00Z")
    w = model.replay(base + [late_renew])
    assert len(w.errors) == 1 and "EXPIRED" in w.errors[0][2], w.errors
    w = model.replay(base + [rival])
    assert len(w.errors) == 1 and "LEASED until" in w.errors[0][2], w.errors
    w = model.replay(base + [after])
    assert not w.errors and w.items["PURE_REPLAY_ITEM_PROBE_FIXTURE"].lease["token"].endswith("02")
    it = w.items["PURE_REPLAY_ITEM_PROBE_FIXTURE"]
    assert model.lease_status(it, model.epoch("2026-10-07T01:00:00Z")) == "live"
    assert model.lease_status(it, model.epoch("2026-10-07T01:31:00Z")) == "lapsed"
    too_long = ev("2026-10-07T00:00:02Z", event="lease", action="take",
                  token="FOUNDRY.c.00000003", expires="2026-10-08T00:00:00Z")
    w = model.replay(base[:1] + [too_long])
    assert w.errors and "maximum" in w.errors[0][2], w.errors


def t_real_ledger_lock_lives_in_this_clones_git_dir():
    """Computed only — nothing is created in the real git dir by this test."""
    saved = os.environ.pop("RIMFLOW_DISPATCH_LOCK", None)
    ev_saved = model.EVENTS
    try:
        model.EVENTS = os.path.join(model.STATE, "ledger", "events.jsonl")
        p = lease.lock_path()
        assert p == os.path.join(model.ROOT, ".git", lease.LOCK_NAME), p
    finally:
        model.EVENTS = ev_saved
        if saved is not None:
            os.environ["RIMFLOW_DISPATCH_LOCK"] = saved


# ---------------------------------------------------------------------------
# OLD READER — the rimflow package as committed at OLD_REF, on a ledger with leases
# ---------------------------------------------------------------------------
def extract_old_package(dest):
    names = subprocess.check_output(("git", "ls-tree", "--name-only", OLD_REF, PKG + "/"),
                                    cwd=REPO).decode().split()
    pkg = os.path.join(dest, "rimflow")
    os.makedirs(pkg)
    for n in names:
        if n.endswith(".py"):
            blob = subprocess.check_output(("git", "show", "%s:%s" % (OLD_REF, n)), cwd=REPO)
            with open(os.path.join(pkg, os.path.basename(n)), "wb") as fh:
                fh.write(blob)
    return os.path.join(pkg, "cli.py")


def t_old_reader_tolerates_leases():
    fresh("old_reader")
    old_cli = extract_old_package(os.path.join(CTX["dir"], "old"))
    ok("file", "OLD_SEES_CLAIMED_PROBE_FIXTURE", "--for", "FOUNDRY", "--title", "t")
    ready("OLD_SEES_RESERVED_PROBE_FIXTURE")
    ok("claim", "OLD_SEES_CLAIMED_PROBE_FIXTURE")                         # lease take + claim + start
    iid, tok = reserved(ok("next"))                         # lease take only
    assert iid == "OLD_SEES_RESERVED_PROBE_FIXTURE", iid
    ok("renew", iid, "--token", tok)
    code = ("import json,sys; sys.path.insert(0, %r)\n"
            "from rimflow import model, priority\n"
            "model.EVENTS = %r\n"
            "w = model.replay(model.read())\n"
            "print(json.dumps({'items': {k: v.state for k, v in w.items.items()},"
            " 'errors': [e[1] for e in w.errors],"
            " 'rank': [i.id for i in priority.rank(w, 'FOUNDRY')]}))\n"
            % (os.path.dirname(os.path.dirname(old_cli)),
               os.path.join(CTX["dir"], "events.jsonl")))
    p = subprocess.run([sys.executable, "-c", code], capture_output=True)
    assert p.returncode == 0, "the OLD model raised on a lease ledger:\n" + p.stderr.decode()
    r = json.loads(p.stdout.decode())
    CTX["old"] = r
    assert r["errors"] and set(r["errors"]) == {"lease"}, r["errors"]
    assert r["items"]["OLD_SEES_CLAIMED_PROBE_FIXTURE"] == "doing", r["items"]
    # ⚠️ the known gap: a reservation alone is invisible to an old clone
    assert r["items"]["OLD_SEES_RESERVED_PROBE_FIXTURE"] == "ready" and \
        r["rank"] == ["OLD_SEES_RESERVED_PROBE_FIXTURE"], r
    for args in (("next", "--peek"), ("show", iid), ("queue", "FOUNDRY"), ("why", iid)):
        ok(*args, cli=old_cli)


def report():
    r = CTX.get("old")
    if r:
        print("\nOLD CLONE (%s) on a step-3 ledger: %d lease events -> world.errors; "
              "claimed item %s; reserved-only item %s and offered by old rank: %s"
              % (OLD_REF, len(r["errors"]), r["items"]["OLD_SEES_CLAIMED_PROBE_FIXTURE"],
                 r["items"]["OLD_SEES_RESERVED_PROBE_FIXTURE"], ", ".join(r["rank"]) or "none"))


def t_a_live_lease_of_another_run_stops_a_drop():
    """RIMMANDRAKE_GIVE_ONE_MOD_A_DIGEST_HOOK_SO_A_DIRTY_RESET_CAN_SHOW, 2026-11-27: a pipeline sweep run dropped that item as
    not worth the touch 11 minutes after a work-bundle run claimed it; the bundle run built and proved the work, and its close was
    then refused (`dropped` is terminal). A drop or supersede of an item under another run's live lease is refused and names the
    holder; the holder's own drop, a drop with --despite-lease, and a principal's drop (no launched run) go on."""
    fresh("drop_under_lease")
    A, B = "rm-detached-bench-holder-probe", "rm-detached-bench-sweeper-probe"
    # File from the fixture window. The two run identities start at the lease operations.
    for iid in ("HELD_BY_A_DROPPED_BY_B_PROBE_FIXTURE", "HELD_BY_A_DROPPED_BY_A_PROBE_FIXTURE",
                "HELD_BY_A_SUPERSEDED_BY_B_PROBE_FIXTURE", "HELD_BY_A_DROPPED_BY_PRINCIPAL_PROBE_FIXTURE", "REPLACEMENT_PROBE_FIXTURE"):
        ok("file", iid, "--for", "BENCH", "--title", "t", seat="BENCH", role_unit="")
    for iid in ("HELD_BY_A_DROPPED_BY_B_PROBE_FIXTURE", "HELD_BY_A_DROPPED_BY_A_PROBE_FIXTURE",
                "HELD_BY_A_SUPERSEDED_BY_B_PROBE_FIXTURE", "HELD_BY_A_DROPPED_BY_PRINCIPAL_PROBE_FIXTURE"):
        ok("claim", iid, seat="BENCH", role_unit=A)
    err = refused("live lease", "drop", "HELD_BY_A_DROPPED_BY_B_PROBE_FIXTURE", "--reason", "not worth the touch",
                  seat="BENCH", role_unit=B)
    assert A in err and "--despite-lease" in err, "the refusal names the holder and its path to pass:\n" + err
    assert not [e for e in events("drop") if e["id"] == "HELD_BY_A_DROPPED_BY_B_PROBE_FIXTURE"], "a refused drop wrote nothing"
    refused("live lease", "supersede", "HELD_BY_A_SUPERSEDED_BY_B_PROBE_FIXTURE", "--by", "REPLACEMENT_PROBE_FIXTURE",
            seat="BENCH", role_unit=B)
    ok("drop", "HELD_BY_A_DROPPED_BY_B_PROBE_FIXTURE", "--reason", "r", "--despite-lease", "its holder died",
       seat="BENCH", role_unit=B)
    ok("drop", "HELD_BY_A_DROPPED_BY_A_PROBE_FIXTURE", "--reason", "r", seat="BENCH", role_unit=A)
    ok("drop", "HELD_BY_A_DROPPED_BY_PRINCIPAL_PROBE_FIXTURE", "--reason", "r", seat="BENCH", role_unit="")
    dropped = {e["id"] for e in events("drop")}
    assert {"HELD_BY_A_DROPPED_BY_B_PROBE_FIXTURE", "HELD_BY_A_DROPPED_BY_A_PROBE_FIXTURE",
            "HELD_BY_A_DROPPED_BY_PRINCIPAL_PROBE_FIXTURE"} <= dropped, dropped


def t_a_lapsed_lease_of_another_run_does_not_stop_a_drop():
    """The refusal above guards a LIVE lease only: once the holder's lease lapsed (its run died), another run's drop,
    supersede, start and close go on with no --despite-lease. A guard that ignored liveness would strand every item of a
    dead run until a hand passed --despite-lease, and would tell the caller to wait for a lapse that already came."""
    fresh("drop_after_lapse")
    A, B = "rm-detached-bench-holder-probe", "rm-detached-bench-sweeper-probe"
    lapsed_ids = ("LAPSED_THEN_DROPPED_BY_B_PROBE_FIXTURE", "LAPSED_THEN_SUPERSEDED_BY_B_PROBE_FIXTURE",
                  "LAPSED_THEN_STARTED_BY_B_PROBE_FIXTURE", "LAPSED_THEN_CLOSED_BY_B_PROBE_FIXTURE")
    for iid in lapsed_ids + ("REPLACEMENT_PROBE_FIXTURE",):
        ok("file", iid, "--for", "BENCH", "--title", "t", seat="BENCH", role_unit="")
    S = int(time.time())     # the fake clock: the leases lapse at S+1 and are read at S+10
    for iid in lapsed_ids:
        ok("claim", iid, seat="BENCH", role_unit=A, ttl=1, now=S)
    ok("drop", "LAPSED_THEN_DROPPED_BY_B_PROBE_FIXTURE", "--reason", "r", seat="BENCH", role_unit=B, now=S + 10)
    ok("supersede", "LAPSED_THEN_SUPERSEDED_BY_B_PROBE_FIXTURE", "--by", "REPLACEMENT_PROBE_FIXTURE",
       seat="BENCH", role_unit=B, now=S + 10)
    ok("start", "LAPSED_THEN_STARTED_BY_B_PROBE_FIXTURE", seat="BENCH", role_unit=B, now=S + 10)
    ok("close", "LAPSED_THEN_CLOSED_BY_B_PROBE_FIXTURE", "--no-code", "done", seat="BENCH", role_unit=B, now=S + 10)
    assert "LAPSED_THEN_DROPPED_BY_B_PROBE_FIXTURE" in {e["id"] for e in events("drop")}, events("drop")
    starts_b = [e for e in events("start") if e["id"] == "LAPSED_THEN_STARTED_BY_B_PROBE_FIXTURE" and e.get("role_unit") == B]
    assert starts_b, events("start")
    assert "LAPSED_THEN_CLOSED_BY_B_PROBE_FIXTURE" in {e["id"] for e in events("close")}, events("close")


def t_a_live_lease_of_another_run_stops_a_close_and_a_start():
    """RIMMANDRAKE_REFUSE_WORK_ON_A_TICKET_ANOTHER_LANE_LEASED, 2026-12-16: Codex lane jobs, Gemini lane jobs and Conductor
    subagents worked the same tickets at once (RIMMANDRAKE_LIST_DISPATCH_PY_MAKE_THE_TEN_FIXES_OF_ITS closed twice, 03:47Z and
    03:57Z). The drop/supersede guard above left `close` and a bare `start` open: another launched run closed or restarted an
    item a run held under a live lease. Now a launched run's close or start of an item under ANOTHER identity's live lease
    is refused and names the holder and --despite-lease; --despite-lease passes and is stamped in `override`; the holder
    passes; a pipeline service (*.service: it closes on a check that holds), a principal and any window go on with a WARNING line; a
    note goes on with the same WARNING (a note strands nothing)."""
    fresh("close_under_lease")
    A, B, SVC = "rm-detached-bench-holder-probe", "rm-codex-job-sweeperprobe", "rm-list-effect.service"
    ids = ("HELD_CLOSED_BY_B_PROBE_FIXTURE", "HELD_STARTED_BY_B_PROBE_FIXTURE", "HELD_CLOSED_BY_A_PROBE_FIXTURE",
           "HELD_CLOSED_BY_SERVICE_PROBE_FIXTURE", "HELD_CLOSED_BY_PRINCIPAL_PROBE_FIXTURE",
           "HELD_CLOSED_BY_OTHER_WINDOW_PROBE_FIXTURE", "WINDOW_HELD_CLOSED_BY_B_PROBE_FIXTURE",
           "RESERVED_STARTED_BY_B_PROBE_FIXTURE")
    for iid in ids:
        ok("file", iid, "--for", "BENCH", "--title", "t", seat="BENCH", role_unit="")
    for iid in ids[:-2]:
        ok("claim", iid, seat="BENCH", role_unit=A)
    ok("claim", "WINDOW_HELD_CLOSED_BY_B_PROBE_FIXTURE", seat="BENCH", role_unit="")
    # reserve the last unstarted item under A's live lease via `next` (state stays non-`doing`)
    ok("next", seat="BENCH", role_unit=A)
    res_it = model.replay(_read()).items["RESERVED_STARTED_BY_B_PROBE_FIXTURE"]
    assert res_it.state != "doing" and (res_it.lease or {}).get("role_unit") == A, (res_it.state, res_it.lease)

    def closes(iid):
        return [e for e in events("close") if e["id"] == iid]

    def starts(iid):
        return [e for e in events("start") if e["id"] == iid]

    err = refused("live lease", "close", "HELD_CLOSED_BY_B_PROBE_FIXTURE", "--no-code", "done", seat="BENCH", role_unit=B)
    assert A in err and "--despite-lease" in err, "the close refusal names the holder and its path to pass:\n" + err
    assert not closes("HELD_CLOSED_BY_B_PROBE_FIXTURE"), "a refused close wrote nothing"
    starts_before = len(starts("HELD_STARTED_BY_B_PROBE_FIXTURE"))
    err = refused("live lease", "start", "HELD_STARTED_BY_B_PROBE_FIXTURE", seat="BENCH", role_unit=B)
    assert A in err and "--despite-lease" in err, err
    assert len(starts("HELD_STARTED_BY_B_PROBE_FIXTURE")) == starts_before, "a refused start wrote nothing"
    err = refused("live lease", "start", "RESERVED_STARTED_BY_B_PROBE_FIXTURE", seat="BENCH", role_unit=B)
    assert A in err and "--despite-lease" in err, err
    assert not starts("RESERVED_STARTED_BY_B_PROBE_FIXTURE"), "a refused start of a reserved item wrote nothing"
    err = refused("live lease", "close", "WINDOW_HELD_CLOSED_BY_B_PROBE_FIXTURE", "--no-code", "done",
                  seat="BENCH", role_unit=B)
    assert "a window" in err, "a window's lease is named as a window's:\n" + err

    ok("close", "HELD_CLOSED_BY_B_PROBE_FIXTURE", "--no-code", "done", "--despite-lease", "its holder died at 03:00Z",
       seat="BENCH", role_unit=B)
    ev = closes("HELD_CLOSED_BY_B_PROBE_FIXTURE")
    assert ev and "its holder died at 03:00Z" in (ev[-1].get("override") or ""), ev
    ok("close", "HELD_CLOSED_BY_A_PROBE_FIXTURE", "--no-code", "done", seat="BENCH", role_unit=A)
    # a window (no launched run) of any seat closes on the owner's 2026-09-19 ruling (selftest_cli
    # t_cross_seat_close_lands_and_names_the_ruling_seat), with the WARNING
    for iid, unit, st in (("HELD_CLOSED_BY_SERVICE_PROBE_FIXTURE", SVC, "BENCH"),
                          ("HELD_CLOSED_BY_PRINCIPAL_PROBE_FIXTURE", "", "BENCH"),
                          ("HELD_CLOSED_BY_OTHER_WINDOW_PROBE_FIXTURE", "", "CHECK")):
        rc, out, err = run("close", iid, "--no-code", "its check holds", seat=st, role_unit=unit)
        assert rc == 0 and "WARNING" in err and A in err, (iid, rc, out[-400:], err[-600:])
        assert closes(iid), iid
    rc, out, err = run("note", "HELD_STARTED_BY_B_PROBE_FIXTURE", "a line", seat="BENCH", role_unit=B)
    assert rc == 0 and "WARNING" in err and A in err, (rc, out[-400:], err[-600:])
    rc, out, err = run("note", "HELD_STARTED_BY_B_PROBE_FIXTURE", "own line", seat="BENCH", role_unit=A)
    assert rc == 0 and "WARNING" not in err, "the holder's own note warns of nothing:\n" + err
    ok("start", "HELD_STARTED_BY_B_PROBE_FIXTURE", "--despite-lease", "its holder died at 03:05Z",
       seat="BENCH", role_unit=B)
    sev = starts("HELD_STARTED_BY_B_PROBE_FIXTURE")
    assert len(sev) == starts_before + 1 and "its holder died at 03:05Z" in (sev[-1].get("override") or ""), sev


def t_a_relaunched_successor_unit_passes_while_a_concurrent_duplicate_stays_refused():
    """RIMMANDRAKE_LEASE_CODEX_JOBS_AND_PASS_A_RELAUNCHED_SUCCESSOR_UNIT: a re-launched successor unit of the same
    item passes the live-lease guard of 8e55d8829b without --despite-lease when the ledger records the holder ended
    (`DETACHED run <holder> ended ...`), when the local detached record shows the holder finished, or when explicit
    lineage (`continued_from`, `resumed_from`, `form_repair_of`, `resumed_by`) links the successor to the holder. A
    concurrent duplicate detached unit of the same item while the holder is still running (Dec 1 REDRAW_SMELTER /
    SAVE_PRISTINE shape), a continuation of a different item, and a window-held lease stay refused."""
    d = fresh("successor_under_lease")
    disp = os.path.join(d, "dispatcher")
    det = os.path.join(disp, "detached")
    os.makedirs(det, exist_ok=True)
    extra = {"RM_DISPATCHER_STATE": disp}

    def put_rec(unit, **fields):
        with open(os.path.join(det, unit + ".json"), "w", encoding="utf-8") as fh:
            json.dump({"unit": unit, **fields}, fh)

    def closes(iid):
        return [e for e in events("close") if e["id"] == iid]

    # 1. Cross-machine / ledger finish note: holder ended on the ledger (no local DH record needed).
    u_ended = "rm-detached-bench-ledger-ended-1797207158"
    u_succ = "rm-detached-bench-ledger-ended-1797208436"
    iid_ledger = "SUCC_AFTER_LEDGER_END_PROBE_FIXTURE"
    ok("file", iid_ledger, "--for", "BENCH", "--title", "t", seat="BENCH", role_unit="", extra=extra)
    ok("claim", iid_ledger, seat="BENCH", role_unit=u_ended, extra=extra)
    ok("note", iid_ledger, "DETACHED run %s ended success (exited 0) after 400 s." % u_ended,
       seat="BENCH", role_unit=u_ended, extra=extra)
    rc, out, err = run("start", iid_ledger, seat="BENCH", role_unit=u_succ, extra=extra)
    assert rc == 0 and u_ended in err, (rc, out, err)
    rc, out, err = run("close", iid_ledger, "--no-code", "successor finished it",
                       seat="BENCH", role_unit=u_succ, extra=extra)
    assert rc == 0 and closes(iid_ledger), (rc, out, err)

    # 2. Explicit continuation / resume / form-repair / resumed_by lineage (including a 2-hop continuation chain).
    lineage_cases = (
        ("SUCC_CONTINUED_PROBE_FIXTURE", "rm-detached-bench-cont-1", "rm-detached-bench-cont-2",
         "rm-detached-bench-cont-3"),
        ("SUCC_RESUMED_PROBE_FIXTURE", "rm-detached-bench-res-1", "rm-detached-bench-res-2", None),
        ("SUCC_REPAIR_PROBE_FIXTURE", "rm-detached-bench-rep-1", "rm-detached-bench-rep-2", None),
        ("SUCC_RESUMED_BY_PROBE_FIXTURE", "rm-detached-bench-rby-1", "rm-detached-bench-rby-2", None),
    )
    for iid, u1, u2, u3 in lineage_cases:
        ok("file", iid, "--for", "BENCH", "--title", "t", seat="BENCH", role_unit="", extra=extra)
        ok("claim", iid, seat="BENCH", role_unit=u1, extra=extra)
    put_rec("rm-detached-bench-cont-1", item="SUCC_CONTINUED_PROBE_FIXTURE", status="finished")
    put_rec("rm-detached-bench-cont-2", item="SUCC_CONTINUED_PROBE_FIXTURE", status="finished",
            continued_from="rm-detached-bench-cont-1")
    put_rec("rm-detached-bench-cont-3", item="SUCC_CONTINUED_PROBE_FIXTURE", status="running",
            continued_from="rm-detached-bench-cont-2", continue_root="rm-detached-bench-cont-1")
    put_rec("rm-detached-bench-res-2", item="SUCC_RESUMED_PROBE_FIXTURE", status="running",
            resumed_from="rm-detached-bench-res-1")
    put_rec("rm-detached-bench-rep-2", item="SUCC_REPAIR_PROBE_FIXTURE", status="running",
            form_repair_of="rm-detached-bench-rep-1")
    put_rec("rm-detached-bench-rby-1", item="SUCC_RESUMED_BY_PROBE_FIXTURE", status="finished",
            resumed_by="rm-detached-bench-rby-2")
    put_rec("rm-detached-bench-rby-2", item="SUCC_RESUMED_BY_PROBE_FIXTURE", status="running")

    # 2-hop continuation passes start, claim (replaces dead holder's lease with its own), and close.
    ok("start", "SUCC_CONTINUED_PROBE_FIXTURE", seat="BENCH", role_unit="rm-detached-bench-cont-3", extra=extra)
    ok("claim", "SUCC_CONTINUED_PROBE_FIXTURE", seat="BENCH", role_unit="rm-detached-bench-cont-3", extra=extra)
    w = model.replay(_read())
    assert w.items["SUCC_CONTINUED_PROBE_FIXTURE"].lease["role_unit"] == "rm-detached-bench-cont-3", (
        w.items["SUCC_CONTINUED_PROBE_FIXTURE"].lease)
    ok("close", "SUCC_CONTINUED_PROBE_FIXTURE", "--no-code", "done",
       seat="BENCH", role_unit="rm-detached-bench-cont-3", extra=extra)
    for iid, succ in (("SUCC_RESUMED_PROBE_FIXTURE", "rm-detached-bench-res-2"),
                      ("SUCC_REPAIR_PROBE_FIXTURE", "rm-detached-bench-rep-2"),
                      ("SUCC_RESUMED_BY_PROBE_FIXTURE", "rm-detached-bench-rby-2")):
        ok("start", iid, seat="BENCH", role_unit=succ, extra=extra)
        ok("close", iid, "--no-code", "done", seat="BENCH", role_unit=succ, extra=extra)
        assert closes(iid), iid

    # 3. Hand re-launch after holder's local DH record says finished (no continued_from, no ledger end note yet).
    iid_hand = "SUCC_HAND_RELAUNCH_PROBE_FIXTURE"
    u_h1, u_h2 = "rm-detached-bench-hand-1796100846", "rm-detached-bench-hand-1796101811"
    ok("file", iid_hand, "--for", "BENCH", "--title", "t", seat="BENCH", role_unit="", extra=extra)
    ok("claim", iid_hand, seat="BENCH", role_unit=u_h1, extra=extra)
    put_rec(u_h1, item=iid_hand, status="finished", ended=1796101755.0)
    put_rec(u_h2, item=iid_hand, status="running", at=1796101811.0)
    ok("start", iid_hand, seat="BENCH", role_unit=u_h2, extra=extra)
    ok("close", iid_hand, "--no-code", "done", seat="BENCH", role_unit=u_h2, extra=extra)
    assert closes(iid_hand), iid_hand

    # 4. Concurrent duplicate of the SAME item while holder is STILL running: MUST STAY REFUSED!
    iid_dup = "CONCURRENT_DUP_SAME_ITEM_PROBE_FIXTURE"
    u_live, u_dup = "rm-detached-bench-concurrent-dup-1796103086", "rm-detached-bench-concurrent-dup-1796103149"
    ok("file", iid_dup, "--for", "BENCH", "--title", "t", seat="BENCH", role_unit="", extra=extra)
    ok("claim", iid_dup, seat="BENCH", role_unit=u_live, extra=extra)
    put_rec(u_live, item=iid_dup, status="running", at=1796103086.0)
    put_rec(u_dup, item=iid_dup, status="running", at=1796103149.0)
    err = refused("live lease", "start", iid_dup, seat="BENCH", role_unit=u_dup, extra=extra)
    assert u_live in err and "--despite-lease" in err, err
    err = refused("live lease", "close", iid_dup, "--no-code", "dup", seat="BENCH", role_unit=u_dup, extra=extra)
    assert u_live in err and "--despite-lease" in err, err
    refused("LEASED until", "claim", iid_dup, seat="BENCH", role_unit=u_dup, extra=extra)
    assert not closes(iid_dup), "concurrent duplicate must not close"

    # 5. Continuation of a DIFFERENT item must NOT bypass this item's live lease.
    iid_diff = "DIFF_ITEM_CONTINUATION_PROBE_FIXTURE"
    u_a, u_other = "rm-detached-bench-diff-a", "rm-detached-bench-diff-other"
    ok("file", iid_diff, "--for", "BENCH", "--title", "t", seat="BENCH", role_unit="", extra=extra)
    ok("claim", iid_diff, seat="BENCH", role_unit=u_a, extra=extra)
    put_rec(u_a, item=iid_diff, status="finished")
    put_rec(u_other, item="SOME_OTHER_ITEM", status="running", continued_from=u_a)
    refused("live lease", "close", iid_diff, "--no-code", "wrong item", seat="BENCH", role_unit=u_other, extra=extra)
    assert not closes(iid_diff), "continuation of another item must not close"

    # 6. Same launched unit re-claiming without --token renews cleanly instead of colliding with itself.
    iid_self = "SELF_RECLAIM_UNIT_PROBE_FIXTURE"
    u_self = "rm-codex-job-selfreclaim"
    ok("file", iid_self, "--for", "BENCH", "--title", "t", seat="BENCH", role_unit="", extra=extra)
    ok("claim", iid_self, seat="BENCH", role_unit=u_self, extra=extra)
    ok("claim", iid_self, seat="BENCH", role_unit=u_self, extra=extra)
    w = model.replay(_read())
    assert w.items[iid_self].lease["role_unit"] == u_self, w.items[iid_self].lease


def _read():
    saved = model.EVENTS
    try:
        model.EVENTS = os.path.join(CTX["dir"], "events.jsonl")
        return model.read()
    finally:
        model.EVENTS = saved


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="lease selftest")
    ap.add_argument("--only", action="append", default=[], help="run only this case (repeatable)")
    ap.add_argument("--cli-delay", type=float, default=0.0,
                    help="sleep this many seconds before every CLI call: a slow CLI start, as under load")
    opts = ap.parse_args()
    CTX["cli_delay"] = opts.cli_delay
    CTX["root"] = tempfile.mkdtemp(prefix="rimflow_lease_")
    try:
        cases = (t_peek_callers_race_for_one_item_sanity_probe,
                 t_concurrent_next_callers_get_different_items,
                 t_concurrent_claimable_offers_are_reserved_too,
                 t_another_seats_next_is_a_read,
                 t_wrong_token_refused,
                 t_renew_keeps_it_and_expiry_reoffers_through_the_git_check,
                 t_the_fake_clock_is_refused_on_the_real_ledger,
                 t_expired_claim_comes_back_as_reconcile_when_git_names_it,
                 t_claim_hides_the_item_and_the_view_shows_it_active,
                 t_a_draining_window_still_leases_on_a_test_ledger,
                 t_start_still_works_and_reclaim_revokes,
                 t_replay_judges_by_event_timestamps,
                 t_real_ledger_lock_lives_in_this_clones_git_dir,
                 t_old_reader_tolerates_leases,
                 t_a_live_lease_of_another_run_stops_a_drop,
                 t_a_lapsed_lease_of_another_run_does_not_stop_a_drop,
                 t_a_live_lease_of_another_run_stops_a_close_and_a_start,
                 t_a_relaunched_successor_unit_passes_while_a_concurrent_duplicate_stays_refused)
        unknown = set(opts.only) - {fn.__name__ for fn in cases}
        if unknown:
            sys.exit("no such case: %s" % ", ".join(sorted(unknown)))
        for fn in cases:
            if not opts.only or fn.__name__ in opts.only:
                case(fn.__name__, fn)
        report()
    finally:
        shutil.rmtree(CTX["root"], ignore_errors=True)
    print("\n%d/%d passed" % (len(PASS), len(PASS) + len(FAIL)))
    sys.exit(1 if FAIL else 0)
