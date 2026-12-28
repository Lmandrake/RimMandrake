#!/usr/bin/env python3
"""selftest: a ring that was a true reading closes with its evidence and counts no death
(RIMMANDRAKE_COUNT_TRUE_ALARM_RING_NOT_AS_DEAD_FIX, page design/specs/2026-11-29-true-reading-ring/boundary.md).

On 2026-11-29 the ring of OPS_SEAT_CLONE_DIRT_RESTORE_VTLF read real state truly (the Conductor window held work
uncommitted while a card stood open; landed da0b29ebe6). The close gate counted the ring as a death of the fix and asked
for a class guard test that no honest test could be: nothing was broken. `close --ring-class true-reading` takes back
the deaths of the rings since the debt was last settled, once the alarm has read clear since its newest ring. A
`tool-fault` ring, or a close with no class, still owes the guard.

The fold half folds events into a model.World; the cli half writes a temp ledger in a temp git repo through the real
cli (RIMFLOW_LEDGER), never the live one.

    python3 src/RimMandrake/rimflow/selftest_true_reading_ring.py
"""
import os
import shutil
import subprocess as SP
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
sys.path[:0] = [HERE, UTILS]
TMP = tempfile.mkdtemp(prefix="selftest_true_reading_ring_")
os.environ["RM_OPS_WATCH_DIR"] = os.path.join(TMP, "ops")      # nothing here reads or writes the real alarm log
os.environ["RM_UNDER_SELFTEST"] = "1"                         # the lane's tick half: its state and run records in TMP
for _k, _d in (("RM_LIST_DISPATCH_DIR", "ld"), ("RM_WORK_BUNDLE_DIR", "bundles"), ("RM_DISPATCHER_STATE", "state")):
    os.environ[_k] = os.path.join(TMP, _d)
    os.makedirs(os.environ[_k], exist_ok=True)
import model  # noqa: E402
from settings_source import SETTINGS_NAMES  # noqa: E402

FAILS = []
AFTER = "2027-01-01T00:00:%02dZ"
ID = "A_FIX_B"
FILED = {"event": "file", "id": ID, "for": "BENCH", "title": "t", "kind": "task"}
PASS1 = {"event": "verify", "id": ID, "sha": "abcdef1", "level": "L0", "result": "pass", "config": "c", "evidence": "e"}
PASS2, PASS3 = dict(PASS1, sha="abcdef2"), dict(PASS1, sha="abcdef3")
CLOSED = {"event": "close", "id": ID, "sha": "abcdef1", "live": "hook=x.py"}
RECLOSE = {"event": "close", "id": ID, "sha": "abcdef2"}
BROKEN = {"seat": "RUNNER", "event": "live", "id": ID, "result": "broken", "detail": "17 paths dirty"}
KEPT = {"seat": "RUNNER", "event": "live", "id": ID, "result": "kept"}
GUARD = {"event": "guard", "id": ID, "test": "src/selftest_x.py", "testHash": "h", "redExit": 1}
CLEARED = {"seat": "RUNNER", "event": "note", "id": ID, "text": "ops_watch: cleared at 2027-01-01T00:00:00Z (k now 0)"}
TRUE = {"event": "close", "id": ID, "sha": "abcdef3", "ringClass": "true-reading", "noCode": "k = 0; held work landed"}
DIED = (FILED, PASS1, CLOSED, BROKEN)


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


def world(*evs):
    w = model.World()
    for i, e in enumerate(evs):
        model._apply(dict({"ts": AFTER % i, "tsn": i + 1, "seat": "BENCH"}, **e), i, w, True)
    return w


def item(*evs):
    return world(*evs).items[ID]


def refused(*evs):
    try:
        return item(*evs).state != "done"
    except model.LedgerError:
        return True


def t_a_true_reading_close_after_a_clear_reading_counts_no_death():
    it = item(*DIED, CLEARED, PASS3, TRUE)
    check(it.state == "done" and model.deaths(it) == 0 and not model.guard_owed(it),
          "a true-reading close after the sweep's cleared note reaches done, counts no death and owes no guard")
    check(item(*DIED, KEPT, PASS3, TRUE).state == "done", "the sweep's `kept` is a clear reading too")
    it = item(*DIED, CLEARED)
    check(not any(k == "guard" for k, _ in model.close_refusals(model.as_true_reading(it), "abcdef3")),
          "close_refusals over the true-reading class names no guard")
    check(any(k == "guard" for k, _ in model.close_refusals(it, "abcdef3")) and model.deaths(it) == 1,
          "and the item it was read from is unchanged")


def t_a_tool_fault_or_unclassed_ring_still_owes_its_guard():
    check(refused(*DIED, CLEARED, PASS3, dict(TRUE, ringClass="tool-fault")), "a tool-fault ring still needs its guard")
    check(refused(*DIED, CLEARED, PASS3, {k: v for k, v in TRUE.items() if k != "ringClass"}),
          "a close with no ring class still needs its guard")
    check(not refused(*DIED, CLEARED, GUARD, PASS3, dict(TRUE, ringClass="tool-fault")),
          "a tool-fault ring with its guard on record closes")


def t_no_true_reading_close_before_the_alarm_reads_clear():
    check(refused(*DIED, PASS3, TRUE), "no true-reading close while the alarm has not read clear since its ring")
    check(refused(*DIED, CLEARED, BROKEN, PASS3, TRUE), "a ring after the clear reading is not cleared by it")
    check(refused(*DIED, dict(CLEARED, seat="BENCH"), PASS3, TRUE), "a cleared note is the sweep's (RUNNER), not a helper's")
    check(refused(*DIED, dict(CLEARED, text="ops_watch: still over"), PASS3, TRUE), "another RUNNER note is no clear reading")


def t_only_the_deaths_since_the_debt_was_settled_are_taken_back():
    it = item(*DIED, GUARD, PASS2, RECLOSE, BROKEN, CLEARED, PASS3, TRUE)
    check(it.state == "done" and model.deaths(it) == 1 and not model.guard_owed(it), "a guarded earlier death stays counted")
    # OPS_SEAT_CLONE_DIRT_RESTORE_VTLF: the Conductor's act closed a death; the next ring is a true reading
    it = item(*DIED, PASS2, dict(RECLOSE, seat="OWNER", perRuling="X"), BROKEN, CLEARED, PASS3, TRUE)
    check(it.state == "done" and model.deaths(it) == 1 and not model.guard_owed(it),
          "after a death closed by word, a true-reading ring closes and owes nothing")

    # A rebuild reaches built but cannot settle the first new death while the guard is owed.
    rebuild = {"event": "implemented", "id": ID, "sha": "abcdef3"}
    rings = (*DIED, GUARD, PASS2, RECLOSE, BROKEN, KEPT, rebuild, BROKEN)
    it = item(*rings)
    check(model.deaths(it) == 3 and it.open_deaths == 2,
          "two distinct outages leave two unsettled deaths after the guarded death")
    it = item(*rings, CLEARED, PASS3, TRUE)
    check(it.state == "done" and model.deaths(it) == 1 and not model.guard_owed(it),
          "a true-reading close takes back both unsettled deaths and keeps the guarded death")


def t_a_condition_alarm_closed_by_its_reading_reopens_and_closes_on_its_reading():
    # OPS_MACHINE_LOAD_SHED_OVER_LINE_TVCL, 2026-11-30: closed true-reading at 08:05Z, rang again at 08:27Z, read clear;
    # the lane's `close --no-code` was refused for a guard though no fix existed to die
    it = item(*DIED, CLEARED, PASS3, TRUE, BROKEN)
    check(it.state == "ready" and model.deaths(it) == 0 and not model.guard_owed(it),
          "a ring after a true-reading close reopens the item and counts no death")
    check(item(*DIED, CLEARED, PASS3, TRUE, BROKEN, KEPT).state == "done", "the sweep's `kept` puts it back to done")
    lane_close = {"event": "close", "id": ID, "sha": "abcdef3", "noCode": "k = 0"}
    it = item(*DIED, CLEARED, PASS3, TRUE, BROKEN, CLEARED, lane_close)
    check(it.state == "done" and not model.guard_owed(it), "a close with no ring class closes it on its clear reading")
    it = item(*DIED, CLEARED, PASS3, TRUE, BROKEN, CLEARED, lane_close, BROKEN)
    check(it.state == "ready" and it.live_repeats == 3 and model.deaths(it) == 0 and not model.guard_owed(it),
          "another ring after the lane's no-code close reopens it without a death or guard debt")
    it = item(*DIED, CLEARED, PASS3, TRUE, BROKEN, CLEARED, PASS3, TRUE, BROKEN, BROKEN)
    check(model.deaths(it) == 0 and it.live_repeats == 3, "each later ring reopens it again, counted as an outage, never a death")


def t_a_fix_that_died_still_needs_its_guard():
    check(model.guard_owed(item(*DIED)), "a ring after a close with a fix is a death that owes a guard")
    it = item(*DIED, CLEARED, PASS3, TRUE, BROKEN, CLEARED, PASS2, RECLOSE, BROKEN)
    check(model.deaths(it) == 1 and model.guard_owed(it), "a fix closed after a true-reading close dies again on its next ring")
    check(model.guard_owed(item(*DIED, CLEARED, GUARD, PASS3, dict(TRUE, ringClass="tool-fault"), BROKEN)),
          "a ring after a tool-fault close is a death that owes a guard")


def t_an_unknown_ring_class_is_refused():
    guarded = (*DIED, CLEARED, GUARD, PASS3)
    check(not refused(*guarded, dict(TRUE, ringClass="tool-fault")), "a known class closes with the guard recorded")
    check(refused(*guarded, dict(TRUE, ringClass="true")), "an unknown ring class is refused even with the guard recorded")


def t_the_cli_close_takes_the_class_and_carries_its_evidence():
    repo = os.path.join(TMP, "repo")
    led = os.path.join(TMP, "ledger", "events.jsonl")
    os.makedirs(repo)
    os.makedirs(os.path.dirname(led))
    open(led, "w").close()
    tree = os.path.join(repo, "src", "RimMandrake")
    def _no_live_settings(d, names):    # the copy holds the frozen fixtures, never the fleet's live settings files
        skip = shutil.ignore_patterns("__pycache__", "selftest*", "queue")(d, names)
        return skip | ({n for n in names if n in SETTINGS_NAMES} if os.path.samefile(d, HERE) else set())
    shutil.copytree(HERE, os.path.join(tree, "rimflow"), ignore=_no_live_settings)
    os.makedirs(os.path.join(tree, "Utils"))
    for f in ("rmpaths.py", "bridge_holder.py", "time_budget.py", "shared_append.py"):
        shutil.copy(os.path.join(UTILS, f), os.path.join(tree, "Utils"))
    env = {k: v for k, v in os.environ.items() if k not in ("AGENT_SEAT", "CLAUDE_SESSION_ID", "RIMFLOW_GITINDEX", "RM_ROLE_UNIT")
           and not k.startswith("GIT_")}
    env.update(RIMFLOW_LEDGER=led, RIMFLOW_SEAT="BENCH", RIMFLOW_ITEMS=os.path.join(TMP, "items"), RIMFLOW_PROBE="no-reading",
               RIMFLOW_GITINDEX="off", HOME=os.path.join(TMP, "home"), RM_DATA_ROOT=os.path.join(TMP, "data"),
               GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
    os.makedirs(env["HOME"] + "/.claude/hooks", exist_ok=True)
    open(env["HOME"] + "/.claude/hooks/wired_one.py", "w").close()
    with open(os.path.join(env["HOME"], ".claude", "settings.json"), "w") as fh:
        fh.write('{"hooks": {"x": "wired_one.py"}}')

    def g(*a):
        return SP.run(["git"] + list(a), cwd=repo, env=env, capture_output=True, text=True).stdout.strip()

    def commit(path, name):
        full = os.path.join(repo, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        open(full, "w").write(name + "\n")
        g("add", "-f", path)
        g("commit", "-q", "-m", name)
        g("update-ref", "refs/remotes/origin/main", "HEAD")
        return g("rev-parse", "HEAD")[:12]

    def rf(*a, seat="BENCH"):
        env["RIMFLOW_SEAT"] = seat
        return SP.run([sys.executable, os.path.join(tree, "rimflow", "cli.py")] + list(a), cwd=repo, env=env,
                      capture_output=True, text=True, timeout=1200)   # hang guard: one cli call is ~2 s

    def verified(sha):
        r = rf("verify", "ITEM_FIX_HOTEL", "--sha", sha, "--level", "L0", "--result", "pass", "--config", "c", "--evidence", "e")
        check(r.returncode == 0, "the pass `close` reads " + r.stderr[-200:])

    g("init", "-q", "-b", "main")
    first = commit("src/first.py", "first fix")
    check(rf("file", "ITEM_FIX_HOTEL", "--for", "BENCH", "--title", "t").returncode == 0, "file ITEM_FIX_HOTEL")
    verified(first)
    check(rf("close", "ITEM_FIX_HOTEL", "--sha", first, "--live", "hook=wired_one.py").returncode == 0, "the first close")
    r = rf("live", "ITEM_FIX_HOTEL", "--result", "broken", "--detail", "17 paths dirty", seat="RUNNER")
    check(r.returncode == 0, "the alarm rings " + r.stderr[-200:])
    landed = commit("src/held_work.py", "ITEM_FIX_HOTEL: the held work landed")
    verified(landed)
    r = rf("close", "ITEM_FIX_HOTEL", "--sha", landed, "--ring-class", "true-reading", "--evidence", "k = 0")
    check(r.returncode and "no clear reading" in r.stderr, "no true-reading close before the alarm reads clear " + (r.stdout + r.stderr)[-1500:])
    r = rf("note", "ITEM_FIX_HOTEL", "--text", "ops_watch: cleared at 2027-01-01T00:00:00Z (k now 0)", seat="RUNNER")
    check(r.returncode == 0, "the sweep notes the clear reading " + r.stderr[-200:])
    r = rf("close", "ITEM_FIX_HOTEL", "--sha", landed, "--ring-class", "tool-fault", "--why", "x")
    check(r.returncode and "rimflow guard ITEM_FIX_HOTEL" in r.stderr, "a tool-fault close still needs the guard " + r.stderr[-200:])
    r = rf("close", "ITEM_FIX_HOTEL", "--sha", landed, "--ring-class", "true-reading", "--why", "x")
    check(r.returncode and "--evidence" in r.stderr, "a true-reading close carries its evidence " + r.stderr[-200:])
    check("OWES A GUARD" in rf("show", "ITEM_FIX_HOTEL").stdout, "the refusals changed nothing")
    evidence = "k = 0 since the clear; the ring was held work, landed"
    r = rf("close", "ITEM_FIX_HOTEL", "--sha", landed, "--ring-class", "true-reading", "--evidence", evidence)
    check(r.returncode == 0, "a true-reading close with a clear reading passes with no guard " + (r.stdout + r.stderr)[-1500:])
    events = model.read(path=model.shard_path("BENCH", path=led))
    check(any(e.get("event") == "close" and e.get("id") == "ITEM_FIX_HOTEL" and e.get("sha") == landed
              and e.get("ringClass") == "true-reading" for e in events),
          "the close records its ring class")
    check(any(e.get("event") == "verify" and e.get("id") == "ITEM_FIX_HOTEL" and e.get("sha") == landed
              and e.get("evidence") == evidence for e in events),
          "the close records its evidence through its verify event")
    show = rf("show", "ITEM_FIX_HOTEL").stdout
    check(show.split()[1:2] == ["done"] and "OWES A GUARD" not in show, "it is done and owes no guard " + show.split("\n")[0])
    r = rf("live", "ITEM_FIX_HOTEL", "--result", "broken", "--detail", "17 paths dirty again", seat="RUNNER")
    check(r.returncode == 0, "the alarm rings again " + r.stderr[-200:])
    r = rf("note", "ITEM_FIX_HOTEL", "--text", "ops_watch: cleared at 2027-01-01T01:00:00Z (k now 0)", seat="RUNNER")
    check(r.returncode == 0, "and reads clear again " + r.stderr[-200:])
    r = rf("close", "ITEM_FIX_HOTEL", "--no-code", "k = 0: the reading cleared", "--why", "list_effect: the check holds")
    check(r.returncode == 0, "the lane's close (no ring class) closes the condition alarm on its reading " + (r.stdout + r.stderr)[-1500:])


    iid = "ITEM_FIX_INDIA"
    check(rf("file", iid, "--for", "BENCH", "--title", "t").returncode == 0, "file " + iid)
    r = rf("verify", iid, "--sha", first, "--level", "L0", "--result", "pass", "--config", "c", "--evidence", "e")
    check(r.returncode == 0, "verify the fix before the no-code case " + r.stderr[-200:])
    r = rf("close", iid, "--sha", first, "--live", "hook=wired_one.py")
    check(r.returncode == 0, "close the fix before the no-code case " + r.stderr[-200:])
    r = rf("live", iid, "--result", "broken", "--detail", "17 paths dirty", seat="RUNNER")
    check(r.returncode == 0, "the no-code case alarm rings " + r.stderr[-200:])
    r = rf("note", iid, "--text", "ops_watch: cleared at 2027-01-01T00:00:00Z (k now 0)", seat="RUNNER")
    check(r.returncode == 0, "the no-code case alarm reads clear " + r.stderr[-200:])
    check("OWES A GUARD" in rf("show", iid).stdout, "the cleared alarm still owes a guard before the classed close")
    words = "k = 0: the reading cleared"
    r = rf("close", iid, "--no-code", words, "--ring-class", "true-reading", "--why", "list_effect: the check holds")
    check(r.returncode == 0, "a true-reading close accepts --no-code as its evidence " + (r.stdout + r.stderr)[-1500:])
    events = model.read(path=model.shard_path("BENCH", path=led))
    check(any(e.get("event") == "close" and e.get("id") == iid and e.get("ringClass") == "true-reading"
              and e.get("noCode") == words for e in events), "the no-code close records its class and words")
    show = rf("show", iid).stdout
    check(show.split()[1:2] == ["done"] and "OWES A GUARD" not in show, "the no-code close is done and owes no guard")


LANE_REFUSAL = ("close refused (a guard): close: %s has not earned its close at b4b0efa000: guard this fix died 1 time(s), "
                "so it closes only with a class guard test shown failing on the instance: `rimflow guard %s --test "
                "<selftest*.py> [--instance \"<args>\"]`" % (ID, ID))


def t_the_lane_closes_a_true_alarm_once_ops_watch_clears():
    """RIMMANDRAKE_FIX_ALARM_CLOSE_WAITS_FOR_CLEAR_NOT_CONDUCTOR: on 2026-12-06 OPS_INGAME_VISIT_DRIVE_DPOF rang truly, its
    check held at 22:15Z, the lane's close was refused for the guard (the fix died), and the lane raised NEEDS CONDUCTOR;
    ops_watch's cleared note came at 22:35Z and the Conductor closed it by hand --ring-class true-reading. This replays
    that order through the lane's real decide and execute (fake close, need and launch): ring, check holds, no cleared
    note (a wait, no line), cleared note (the lane closes it true-reading), and a clear that never comes (one line)."""
    import list_dispatch as LD
    cfg = {"enabled": True, "max_live": 2, "max_chain_depth": 2, "max_runs_per_item": 2, "max_never_started": 2,
           "sonnet_cap_usd": 5, "opus_cap_usd": 12, "seat": "BENCH"}
    t0 = 1_800_000_000.0
    facts_of = getattr(LD, "alarm_facts", lambda x: {})
    evs = list(DIED)       # filed, a fix closed it, the alarm rang again: the item is open and its guard is owed
    closes, needs, launched = [], [], []

    close_texts = []

    def fake_close(iid, text, why, ring_class=None):    # the real gate's half that decides: model's fold of `evs`
        closes.append(ring_class)
        close_texts.append(text)
        x = item(*evs)
        if ring_class == "true-reading":
            if model.ring_unclear(x):
                return 1, "close refused (a guard): close: %s. Nothing changed." % model.ring_unclear(x)
            x = model.as_true_reading(x)
        return (1, LANE_REFUSAL) if model.guard_owed(x) else (0, "closed")

    fx = {"close": fake_close, "need": lambda text, now: needs.append(text) or "log",
          "launch": lambda *a, **k: launched.append(a[0]) or (0, "", "u-new")}

    def tick(st, now, runs=None):
        x = item(*evs)
        f = {"state": x.state, "blocked": False, "effect": "cmd:x", "verdict": "holds", "depth": 0, "waits_on": [],
             "out": "holds", "title": "Ops alarm", "events": len(x.history)}
        f.update(facts_of(x))
        facts = {"items": {ID: f}, "runs": runs if runs is not None else {ID: {"ended": ["u-fix"]}}, "other_live": 0}
        rows, launches = LD.decide(dict(cfg), st, facts, now)
        LD.execute(dict(cfg), st, rows, launches, facts, now, fx=fx)
        return rows[0]

    def fresh():        # the earlier close-fix run of the item ended (OPS_INGAME_VISIT_DRIVE_DPOF's of 2026-11-29)
        return {"items": {ID: {"attempts": [{"at": t0 - 86400, "unit": "u-fix", "model": "opus", "cap": 12,
                                              "kind": "close_fix", "failed": None}]}}}

    af = LD.alarm_facts(item(*DIED)) if hasattr(LD, "alarm_facts") else {}
    check(af.get("alarm") is True and af.get("ring_clear") is False,
          "the lane's facts name a rung alarm with no clear reading (%s)" % af)
    check(not facts_of(item(FILED, PASS1, CLOSED)), "an item no alarm rang is no alarm")
    af_kept = facts_of(item(*DIED, KEPT))
    check(af_kept.get("alarm") is True and af_kept.get("ring_clear") is False,
          "a sweep's kept is not this clear reading (%s)" % af_kept)
    st = fresh()
    r = tick(st, t0)
    check(r["decision"] == "close_refused" and closes == [None] and not needs,
          "the check holds: the lane closes; the guard refuses it (%s, %s)" % (r["decision"], closes))
    r = tick(st, t0 + 600)
    check(r["decision"] == "alarm_clear_wait" and not needs and not launched,
          "the check holds, the alarm has not read clear: the lane waits, with no NEEDS CONDUCTOR line and no run "
          "(%s; lines %d; launched %s)" % (r["decision"], len(needs), launched))
    evs.append(KEPT)
    r = tick(st, t0 + 900)
    check(r["decision"] == "alarm_clear_wait" and closes == [None] and not needs,
          "a sweep's kept does not trigger a true-reading close (%s, %s)" % (r["decision"], closes))
    evs.append(CLEARED)
    r = tick(st, t0 + 1200)
    check(r["decision"] == "closed_by_check" and closes[-1] == "true-reading" and not needs,
          "after ops_watch's cleared note (even after a sweep's kept) the lane closes it --ring-class true-reading "
          "(%s, %s, lines %d)" % (r["decision"], closes, len(needs)))
    # Re-ring after true-reading close (2 h later): stale close_refused from the prior outage must not trigger stopped,
    # and the ring, not yet clear, gets no close (a-settled-ring-not-yet-clear-gets-no-plain-close)
    evs.extend([PASS3, TRUE, BROKEN])
    n = len(closes)
    r = tick(st, t0 + 7200)
    check(r["decision"] == "alarm_clear_wait" and len(closes) == n and not needs,
          "a repeat ring of a true-reading-settled alarm waits for its clear with no stale refusal stop (%s, %s, lines %d)"
          % (r["decision"], closes, len(needs)))
    evs.append(CLEARED)
    r = tick(st, t0 + 7800)
    check(r["decision"] == "closed_by_check" and closes[n:] == ["true-reading"] and not needs,
          "the repeat ring closes on its own clear reading (%s, %s, lines %d)" % (r["decision"], closes, len(needs)))
    evs[:] = list(DIED)
    # Hand-closed with a fix that then dies on a new ring 2 h later: stale close_refused must not immediately stop
    st, closes[:], needs[:] = fresh(), [], []
    tick(st, t0)
    evs.extend([GUARD, PASS2, RECLOSE, BROKEN])
    r = tick(st, t0 + 7200)
    check(r["decision"] == "close_refused" and closes[-1] is None and not needs,
          "a new ring after a hand fix-close records a fresh refusal instead of stopping on the old one (%s, lines %d)"
          % (r["decision"], len(needs)))
    r = tick(st, t0 + 7800)
    check(r["decision"] == "alarm_clear_wait" and not needs,
          "after the fresh refusal on the new ring, the lane waits ALARM_CLEAR_TELL_S (%s, lines %d)"
          % (r["decision"], len(needs)))
    # Guard recorded on the refused ring before ops_watch clears: lane closes plain instead of waiting
    evs[:] = list(DIED)
    st, closes[:], needs[:] = fresh(), [], []
    tick(st, t0)
    evs.append(GUARD)
    r = tick(st, t0 + 600)
    check(r["decision"] == "closed_by_check" and closes[-1] is None and not needs,
          "a guard recorded after the refusal lets the lane close plain without waiting for ops_watch (%s, %s)"
          % (r["decision"], closes))
    evs[:] = list(DIED)
    st, closes[:], needs[:] = fresh(), [], []
    tick(st, t0)
    r = tick(st, t0 + 600 + 3601)
    check(r["decision"] == "stopped" and len(needs) == 1 and "clear" in needs[0],
          "a clear that does not come within the hour: one NEEDS CONDUCTOR line that says so (%s, %s)"
          % (r["decision"], needs))
    needs[:] = []
    st = fresh()
    st["items"][ID]["close_refused"] = {"fp": ["cmd:x", len(item(*evs).history)], "at": t0, "why":
                                        "close refused (a guard): close: %s: no clear reading of its alarm since its "
                                        "newest ring" % ID}
    r = tick(st, t0 + 600)
    check(r["decision"] == "alarm_clear_wait" and not needs, "a 'no clear reading' refusal waits the same (%s)" % r["decision"])
    st = fresh()
    st["items"][ID]["close_refused"] = {"fp": ["cmd:x", len(item(*evs).history)], "at": t0,
                                        "why": "close refused (a cause this tool does not know): something odd"}
    r = tick(st, t0 + 600)
    check(r["decision"] != "alarm_clear_wait", "another refusal is not an alarm's wait (%s)" % r["decision"])
    evs.append(CLEARED)
    st = fresh()
    st["items"][ID]["close_refused"] = {"fp": ["cmd:x", len(item(*evs).history)], "at": t0, "why": LANE_REFUSAL,
                                        "ring_class": "true-reading"}
    r = tick(st, t0 + 600)
    check(r["decision"] != "close" and not r.get("ring_class"), "a true-reading close the gate refused is not sent again "
          "unchanged on the next tick (%s)" % r["decision"])
    evs.pop()
    # A repeat ring can meet a stale guard even though its earlier close settled it by its reading.
    evs[:] = [*DIED, CLEARED, PASS3, TRUE, BROKEN]
    st = fresh()
    closes.clear()
    needs.clear()
    launched.clear()
    stale_why = "close refused (a guard): src/selftest_x.py at abcdef3 is not the test shown failing"
    r = tick(st, t0)
    check(r["decision"] == "alarm_clear_wait" and not closes, "the repeat ring sends no plain close (%s)" % r["decision"])
    st["items"][ID]["close_refused"] = {"fp": ["cmd:x", len(item(*evs).history)], "at": t0, "why": stale_why}
    r = tick(st, t0 + 600)
    check(r["decision"] == "alarm_clear_wait" and "refused" in r.get("why", "") and not closes and not needs and not launched,
          "a stale guard on a reading-settled alarm waits silently (%s)" % r["decision"])
    evs.append(CLEARED)
    st["items"][ID]["close_refused"] = {"fp": ["cmd:x", len(item(*evs).history)], "at": t0 + 600, "why": stale_why}
    r = tick(st, t0 + 1200)
    check(r["decision"] == "closed_by_check" and closes == ["true-reading"]
          and CLEARED["text"] in close_texts[-1] and not needs and not launched,
          "after the stale guard, the clear note earns a true-reading close with its evidence (%s)" % r["decision"])
    import list_effect as LE
    from unittest import mock
    seen = []
    with mock.patch.object(LE.subprocess, "run", lambda argv, **k: seen.append(argv) or SP.CompletedProcess(argv, 0, "", "")):
        LE.close_item(ID, "k = 0", "w", False, **({"ring_class": "true-reading"} if "ring_class" in
                                                    LE.close_item.__code__.co_varnames else {}))
    check(bool(seen) and seen[0][-2:] == ["--ring-class", "true-reading"], "the close carries --ring-class true-reading "
          "to rimflow close (%s)" % (seen[0][-4:] if seen else None))


def _acceptance_group(promise):
    """Run the lane's alarm-clear acceptance test for one promise (its tests are listed there under PROMISES)."""
    import subprocess
    r = subprocess.run([sys.executable, os.path.join(HERE, "selftest_list_dispatch_alarm_item_closes_on_its_clear.py"),
                        "--promise", promise], capture_output=True, text=True, timeout=600)
    out = (r.stdout or "") + (r.stderr or "")
    check(r.returncode == 0 and out.rstrip().endswith("PASS"),
          "%s: selftest_list_dispatch_alarm_item_closes_on_its_clear.py --promise reads PASS (rc %s: %s)"
          % (promise, r.returncode, " | ".join(l for l in out.splitlines() if l.startswith("FAIL"))[:600]))


def t_the_lane_closes_a_no_check_alarm_once_it_reads_clear():
    """RIMMANDRAKE_FIND_WHY_CLEARED_ALARM_ITEMS_STAY_READY_FOR_DAYS: OPS_RED_OVERDUE_CHASE_AEUZ_LOAN (no check, no row)
    and OPS_DESIGNER_UNSTICK_READY_AND_WAITING_GZKV (no check, an old route) stayed open after ops_watch read them clear."""
    _acceptance_group("the-lane-closes-a-no-check-alarm-once-it-reads-clear")


def t_cleared_alarm_closes_past_a_walk_wait():
    """RIMMANDRAKE_CLOSE_CLEARED_ALARM_ITEM_THAT_READS_WALK_WAIT: SELFTEST_FIX_FLOWWORKS_PIT_DRAW_CENSUS_KFMH, homed on a
    mod at his_walk, stayed open after ops_watch read it clear."""
    _acceptance_group("cleared-alarm-closes-past-a-walk-wait")


def t_a_sweep_ring_clears_on_the_sweeps_kept():
    """RIMMANDRAKE_FIND_WHY_CLEARED_ALARM_ITEMS_STAY_READY_FOR_DAYS: LIVE_RESTORE_RM_POOL_ROOM, rung by the live sweep,
    waited for an ops_watch note that never comes for a sweep ring, and read stopped after the sweep wrote kept."""
    _acceptance_group("a-sweep-ring-clears-on-the-sweeps-kept")


def t_a_settled_ring_not_yet_clear_gets_no_plain_close():
    """OPS_MATURATION_MOD_PAUSED_FYEB_TQUY, 2026-12-21: its check (a selftest of the alarm's line) held while the alarm
    rang, and a true-reading close had settled it, so no guard refused the plain close: closed and rung again 22 times in
    4 h. The two ticks (list_dispatch, list_effect) now wait for the clear reading. Real decide, execute and tick; fake
    close, need and launch."""
    from unittest import mock
    import list_dispatch as LD
    import list_effect as LE
    cfg = {"enabled": True, "max_live": 2, "max_chain_depth": 2, "max_runs_per_item": 2, "max_never_started": 2,
           "sonnet_cap_usd": 5, "opus_cap_usd": 12, "seat": "BENCH"}
    t0 = 1_800_000_000.0
    evs = [*DIED, CLEARED, PASS3, TRUE, BROKEN]
    x = item(*evs)
    check(x.state != "done" and x.reading_settled and not model.guard_owed(x),
          "fixture: a settled alarm item rang again and owes no guard (%s)" % x.state)
    closes, needs, launched = [], [], []

    def fake_close(iid, text, why, publish=True, ring_class=None, live=None):
        closes.append(ring_class)
        return 0, "closed"

    def lane(st, now):
        x = item(*evs)
        f = {"state": x.state, "blocked": False, "effect": "cmd:x", "verdict": "holds", "depth": 0, "waits_on": [],
             "out": "holds", "title": "Ops alarm", "events": len(x.history), **LD.alarm_facts(x)}
        facts = {"items": {ID: f}, "runs": {ID: {"ended": ["u-fix"]}}, "other_live": 0}
        rows, launches = LD.decide(dict(cfg), st, facts, now)
        LD.execute(dict(cfg), st, rows, launches, facts, now, fx={
            "close": fake_close, "need": lambda text, now: needs.append(text) or "log",
            "launch": lambda *a, **k: launched.append(a[0]) or (0, "", "u-new")})
        return rows[0]

    def effect():
        w = world(*evs)
        w.items[ID].effect = "cmd:x"
        fx = {"pause": lambda now: None, "blocked": lambda i: None, "live_runs": lambda i: [], "bundle_of": lambda i: None,
              "need": lambda text, now: needs.append(text) or "log", "events": lambda: [], "close": fake_close,
              "run_many": lambda effs, root, world=None, write=None: ({e: ("holds", "holds") for e in effs}, {})}
        with mock.patch.object(LE, "_world", lambda: w), mock.patch.object(LE, "close_handoff", lambda *a, **k: None), \
                mock.patch.dict(os.environ, {"RM_LIST_EFFECT_DIR": os.path.join(TMP, "le")}):
            return LE.tick(apply=True, publish=False, root=TMP, fx=fx, now=t0)["items"][ID]

    st = {"items": {}}
    for dt in (0, 600, 4200):
        r = lane(st, t0 + dt)
        check(r["decision"] == "alarm_clear_wait" and not closes and not needs and not launched,
              "+%d s: list_dispatch sends no close, run or line while the alarm rings (%s, closes %s)"
              % (dt, r["decision"], closes))
    r = effect()
    check(r["decision"] == "alarm_clear_wait" and not closes and not needs,
          "list_effect sends no close while the alarm rings (%s, closes %s)" % (r["decision"], closes))
    evs.append(CLEARED)
    r = effect()
    check(r["decision"] == "closed_by_check" and len(closes) == 1,
          "list_effect closes it once the alarm reads clear (%s, closes %s)" % (r["decision"], closes))
    closes.clear()
    r = lane(st, t0 + 4800)
    check(r["decision"] == "closed_by_check" and closes == ["true-reading"] and not needs,
          "list_dispatch closes it --ring-class true-reading once the alarm reads clear (%s, closes %s)"
          % (r["decision"], closes))


def main():
    try:
        for fn in (t_a_true_reading_close_after_a_clear_reading_counts_no_death,
                   t_a_tool_fault_or_unclassed_ring_still_owes_its_guard,
                   t_no_true_reading_close_before_the_alarm_reads_clear,
                   t_only_the_deaths_since_the_debt_was_settled_are_taken_back,
                   t_a_condition_alarm_closed_by_its_reading_reopens_and_closes_on_its_reading,
                   t_a_fix_that_died_still_needs_its_guard,
                   t_an_unknown_ring_class_is_refused,
                   t_the_cli_close_takes_the_class_and_carries_its_evidence,
                   t_the_lane_closes_a_true_alarm_once_ops_watch_clears,
                   t_a_settled_ring_not_yet_clear_gets_no_plain_close,
                   t_the_lane_closes_a_no_check_alarm_once_it_reads_clear,
                   t_cleared_alarm_closes_past_a_walk_wait,
                   t_a_sweep_ring_clears_on_the_sweeps_kept):
            try:
                fn()
            except Exception as e:  # noqa: BLE001  a test that dies is a failing promise, and the others still run
                check(False, "%s died: %s: %s" % (fn.__name__, type(e).__name__, e))
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    print("selftest_true_reading_ring: %s" % ("FAIL %d" % len(FAILS) if FAILS else "PASS"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
