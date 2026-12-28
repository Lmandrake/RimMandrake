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
for _k, _d in (("RM_DISPATCHER_STATE", "state"),):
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


def main():
    try:
        for fn in (t_a_true_reading_close_after_a_clear_reading_counts_no_death,
                   t_a_tool_fault_or_unclassed_ring_still_owes_its_guard,
                   t_no_true_reading_close_before_the_alarm_reads_clear,
                   t_only_the_deaths_since_the_debt_was_settled_are_taken_back,
                   t_a_condition_alarm_closed_by_its_reading_reopens_and_closes_on_its_reading,
                   t_a_fix_that_died_still_needs_its_guard,
                   t_an_unknown_ring_class_is_refused,
                   t_the_cli_close_takes_the_class_and_carries_its_evidence):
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
