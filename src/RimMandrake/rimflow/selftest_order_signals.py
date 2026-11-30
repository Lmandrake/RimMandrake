#!/usr/bin/env python3
"""selftest_order_signals.py: the order promises of design/specs/2026-11-30-file-carries-its-order/boundary.md.

Item RIMMANDRAKE_ASK_ORDER_AT_FILING_WHEN_FACTS_SUSPECT_ONE. The replay test folds a fixture ledger with the real
model.replay; every other test runs the real cli.py (and the real Stop hook) on a throwaway ledger, a throwaway
dispatcher state and a throwaway check root.

    python3 src/RimMandrake/rimflow/selftest_order_signals.py [test name ...]
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
TMP = tempfile.mkdtemp(prefix="selftest_order_signals_")
os.environ.setdefault("RM_CONDUCTOR_LOG", os.path.join(TMP, "conductor.log"))

import model  # noqa: E402
import time_budget  # noqa: E402

UNIT = "rm-detached-bench-order-signals-fixture-run-1796050000"
OPEN = "RIMMANDRAKE_BUILD_THE_SETTINGS_TABLE_FIRST"
NEW = "RIMMANDRAKE_RESTORE_THE_TABLE_FROM_ITS_ACTS"
NEW2 = "RIMMANDRAKE_DIGEST_THE_ACTS_OF_THE_TABLE"
PARENT = "RIMMANDRAKE_WRITE_THE_STORE_PAGE_AND_ITS_TICKETS"
MADE = "fixture/control_table.py"          # made by OPEN; absent from the check root
NOTNOW = ("--not-now", "independent: a selftest filing")


class Led:
    """One throwaway ledger, dispatcher state and check root, and the real cli on them."""
    n = 0

    def __init__(self):
        Led.n += 1
        self.dir = os.path.join(TMP, "l%d" % Led.n)
        self.items = os.path.join(self.dir, "items")
        os.makedirs(os.path.join(self.items, "closed"))
        self.state = os.path.join(self.dir, "state")
        self.root = os.path.join(self.dir, "root")
        os.makedirs(self.state)
        os.makedirs(self.root)
        self.path = os.path.join(self.dir, "events.jsonl")

    def env(self, seat="BENCH", unit=UNIT):
        env = {k: v for k, v in os.environ.items()
               if k not in ("RIMFLOW_SEAT", "AGENT_SEAT", "CLAUDE_SESSION_ID", "RM_ROLE_UNIT", "RIMFLOW_GITINDEX")}
        env.update(RIMFLOW_LEDGER=self.path, RIMFLOW_ITEMS=self.items, RIMFLOW_SEAT=seat, AGENT_SEAT=seat,
                   RM_DISPATCHER_STATE=self.state, RM_LIST_EFFECT_ROOT=self.root,
                   RM_LIST_EFFECT_DIR=os.path.join(self.dir, "effect"), RM_STOP_BLOCKS_DIR=os.path.join(self.dir, "stop"))
        if unit:
            env["RM_ROLE_UNIT"] = unit
        return env

    def cli(self, *args, seat="BENCH", unit=UNIT, why=True):
        r = subprocess.run([sys.executable, os.path.join(HERE, "cli.py"), *args] + (["--why", "selftest"] if why else []),
                           cwd=REPO, env=self.env(seat, unit), capture_output=True, text=True, timeout=time_budget.CALL_S)
        return r.returncode, r.stdout + r.stderr

    def ok(self, *args, **kw):
        rc, out = self.cli(*args, **kw)
        assert rc == 0, "%s -> %d: %s" % (" ".join(args), rc, out[-1200:])
        return out

    def events(self, iid=None):
        model.EVENTS = self.path
        return [e for e in model.read() if not iid or e.get("id") == iid]

    def world(self):
        model.EVENTS = self.path
        return model.replay(model.read())

    def hook(self):
        """The real Stop hook, as a first stop (its block counter cleared, so its bound of two blocks never answers)."""
        shutil.rmtree(os.path.join(self.dir, "stop"), ignore_errors=True)
        r = subprocess.run([sys.executable, os.path.join(REPO, ".claude", "hooks", "filing_refusal_before_stop.py")],
                           input="{}", cwd=REPO, env=self.env(), capture_output=True, text=True,
                           timeout=time_budget.CALL_S)
        assert r.returncode == 0, r.stderr
        return json.loads(r.stdout) if r.stdout.strip() else None


def _open_ticket(led):
    led.ok("file", OPEN, "--for", "BENCH", "--title", "the settings table", *NOTNOW,
           "--effect", "path-has:%s::TABLE" % MADE)


# ------------------------------------------------------------------------------------------------------------ tests

def t_the_replay_counts_each_signal_and_its_true_orders():
    import order_signals as O
    day = 86400
    now = time.time()
    t = lambda h: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - 3 * day + h * 3600))
    f = lambda iid, h, **kw: dict({"seat": "BENCH", "event": "file", "id": iid, "title": kw.pop("title", "a ticket"),
                                  "kind": "task", "for": "BENCH", "ts": t(h)}, **kw)
    evs = [
        f(PARENT, 0),
        f("RIMMANDRAKE_FIXTURE_ALPHA_MAKES_THE_TABLE", 1, effect="path-has:%s::X" % MADE),
        f("RIMMANDRAKE_FIXTURE_BRAVO_READS_THE_TABLE", 2, effect="cmd:test -f %s" % MADE,
          title="after RIMMANDRAKE_FIXTURE_ALPHA_MAKES_THE_TABLE"),
        {"seat": "BENCH", "event": "block", "id": "RIMMANDRAKE_FIXTURE_BRAVO_READS_THE_TABLE", "reason": "order",
         "on": "RIMMANDRAKE_FIXTURE_ALPHA_MAKES_THE_TABLE", "kind": "item", "ts": t(2.5)},
        f("RIMMANDRAKE_FIXTURE_CHARLIE_STEP_ONE", 3, caused_by=PARENT, role_unit=UNIT, title="step 1: the table"),
        f("RIMMANDRAKE_FIXTURE_DELTA_STEP_TWO", 3.1, caused_by=PARENT, role_unit=UNIT, title="step 2: the acts"),
        f("RIMMANDRAKE_FIXTURE_ECHO_ALONE", 4),
        {"seat": "BENCH", "event": "block", "id": "RIMMANDRAKE_FIXTURE_ECHO_ALONE", "reason": "late order",
         "on": PARENT, "kind": "item", "ts": t(4 + 50)},
    ]
    prose = {"RIMMANDRAKE_FIXTURE_ALPHA_MAKES_THE_TABLE": "## refs\n\nfile: src/x/shared.py\n",
             "RIMMANDRAKE_FIXTURE_BRAVO_READS_THE_TABLE": "## refs\nfile: `src/x/shared.py`\nfile: src/x/other.py\n"}
    res = O.replay(evs, model, days=14, now=now, prose_of=lambda i: prose.get(i, ""),
                   gone_fn=lambda asks: {a for a in asks if a[1] == MADE})
    tb = res["table"]
    assert res["filings"] == 6, res["filings"]
    for k in ("shared-files", "reads-made", "named-ticket"):
        assert tb[k] == {"fired": 1, "within-1d": 1, "block-names-it": 1}, (k, tb[k])
    assert tb["step-in-set"] == {"fired": 1, "never": 1}, tb["step-in-set"]
    # PARENT, ALPHA, CHARLIE: no signal and never blocked; ECHO: no signal, blocked two days later
    assert res["none"] == {"fired": 4, "never": 3, "later": 1}, res["none"]
    text = O.table_text(res)
    assert "reads-made | 1 | 1 | 0 | 0 | 1" in text, text


def t_a_suspected_order_is_returned_to_the_filer():
    led = Led()
    _open_ticket(led)
    rc, out = led.cli("file", NEW, "--for", "BENCH", "--title", "restore the table", *NOTNOW,
                      "--effect", "cmd:test -f %s" % MADE)
    assert rc == 6, (rc, out[-1200:])
    for want in ("reads-made", OPEN, MADE, "--blocked-on %s" % OPEN, "--independent"):
        assert want in out, (want, out[-1200:])
    assert not led.events(NEW), "a returned filing writes nothing"
    import filing_gate
    assert NEW in {r["id"] for r in filing_gate.unresolved(UNIT, led.state)}, "the return is recorded for the Stop hook"
    # the two ways to pass
    led.ok("file", NEW, "--for", "BENCH", "--title", "restore the table", *NOTNOW, "--effect", "cmd:test -f %s" % MADE,
           "--blocked-on", OPEN)
    assert led.world().items[NEW].blocked_on == OPEN
    led.ok("file", NEW2, "--for", "BENCH", "--title", "digest the acts", *NOTNOW, "--effect", "cmd:test -f %s" % MADE,
           "--independent", "the digest reads the table only when it exists, and says so")
    fe = [e for e in led.events(NEW2) if e["event"] == "file"][0]
    assert fe.get("independent", "").startswith("the digest"), fe
    assert not filing_gate.unresolved(UNIT, led.state), filing_gate.unresolved(UNIT, led.state)
    # a step in a set: the second ticket of one run under one parent, a step word in a title
    led.ok("file", PARENT, "--for", "BENCH", "--title", "the page", *NOTNOW)
    led.ok("file", "RIMMANDRAKE_MOVE_STEP_ONE_OF_THE_STORE", "--for", "BENCH", "--title", "step 1: the lane", *NOTNOW,
           "--caused-by", PARENT)
    rc, out = led.cli("file", "RIMMANDRAKE_MOVE_STEP_TWO_OF_THE_STORE", "--for", "BENCH", "--title",
                      "step 2: the pipeline", *NOTNOW, "--caused-by", PARENT)
    assert rc == 6 and "step-in-set" in out and "RIMMANDRAKE_MOVE_STEP_ONE_OF_THE_STORE" in out, (rc, out[-1200:])
    # no signal: the filing is as before
    led.ok("file", "RIMMANDRAKE_FIX_A_LONE_THING_NOTHING_SHARED", "--for", "BENCH", "--title", "alone", *NOTNOW)


def t_the_owner_and_conductor_file_with_a_note():
    led = Led()
    _open_ticket(led)
    out = led.ok("file", NEW, "--for", "BENCH", "--title", "restore the table", "--effect", "cmd:test -f %s" % MADE,
                 unit=None)
    notes = [e for e in led.events(NEW) if e["event"] == "note"]
    assert len(notes) == 1 and notes[0]["text"].startswith("ORDER SUSPECTED:"), notes
    for want in ("reads-made", OPEN, MADE):
        assert want in notes[0]["text"], (want, notes[0]["text"])
    assert "ORDER SUSPECTED" in out, out[-800:]


def t_file_prints_the_order_that_holds():
    led = Led()
    _open_ticket(led)
    out = led.ok("file", NEW, "--for", "BENCH", "--title", "restore", *NOTNOW, "--blocked-on", OPEN)
    assert "order now: %s waits on %s; nothing waits on it" % (NEW, OPEN) in out, out[-800:]
    out = led.ok("file", NEW2, "--for", "BENCH", "--title", "alone", *NOTNOW)
    assert "order now: %s waits on nothing; nothing waits on it" % NEW2 in out, out[-800:]


def _plan(led, tickets, name="plan.json"):
    p = os.path.join(led.dir, name)
    with open(p, "w") as f:
        json.dump({"caused_by": None, "not_now": "independent: a selftest filing", "tickets": tickets}, f)
    return p


def t_a_set_files_with_its_order_as_one_act():
    led = Led()
    A, B, C = ("RIMMANDRAKE_BUILD_SET_TABLE_FIRST_ONE", "RIMMANDRAKE_MOVE_SET_LANE_SECOND_ONE",
               "RIMMANDRAKE_MOVE_SET_PLAN_THIRD_ONE")
    T = lambda i, **kw: dict({"id": i, "for": "BENCH", "title": "set ticket %s" % i[-14:]}, **kw)
    # refused, nothing written: a ticket with neither an edge nor independent
    p = _plan(led, [T(A), T(B, blocked_on=[A]), T(C)], "bad1.json")
    rc, out = led.cli("file-set", p)
    assert rc != 0 and C in out and "independent" in out, (rc, out[-800:])
    assert not led.events(), "a refused set writes nothing"
    # refused, nothing written: a cycle inside the set
    p = _plan(led, [T(A, blocked_on=[C]), T(B, blocked_on=[A]), T(C, blocked_on=[B])], "bad2.json")
    rc, out = led.cli("file-set", p)
    assert rc != 0 and "cycle" in out, (rc, out[-800:])
    assert not led.events()
    # filed: a chain, listed out of order (the tool files each predecessor first)
    p = _plan(led, [T(C, blocked_on=[B]), T(A, independent="the table needs nothing"), T(B, blocked_on=[A])])
    out = led.ok("file-set", p)
    evs = led.events()
    assert [(e["event"], e["id"]) for e in evs if e["event"] in ("file", "block")] == [
        ("file", A), ("file", B), ("block", B), ("file", C), ("block", C)], [(e["event"], e["id"]) for e in evs]
    sets = {e.get("set") for e in evs if e["event"] == "file"}
    assert len(sets) == 1 and None not in sets, sets
    w = led.world()
    assert w.items[B].blocked_on == A and w.items[C].blocked_on == B
    assert {w.items[i].file_set for i in (A, B, C)} == sets, "the set has a record a close can read"
    assert "order now: %s waits on nothing; %s waits on it" % (A, B) in out, out[-800:]


def OPEN_PARENT(led):
    """A second parent, filed once on `led`."""
    iid = "RIMMANDRAKE_JUDGE_THE_CYCLE_OF_THE_FIXTURE_MOD"
    if iid not in led.world().items:
        led.ok("file", iid, "--for", "BENCH", "--title", "the cycle", *NOTNOW)
    return iid


def t_a_run_with_an_unordered_set_is_held_at_its_end():
    led = Led()
    led.ok("file", PARENT, "--for", "BENCH", "--title", "the page", *NOTNOW)
    X1, X2 = "RIMMANDRAKE_BUILD_HELD_SET_FIRST_TICKET", "RIMMANDRAKE_BUILD_HELD_SET_SECOND_TICKET"
    led.ok("file", X1, "--for", "BENCH", "--title", "one", *NOTNOW, "--caused-by", PARENT)
    led.ok("file", X2, "--for", "BENCH", "--title", "two", *NOTNOW, "--caused-by", PARENT)
    got = led.hook()
    assert got and got.get("decision") == "block", got
    assert X1 in got["reason"] and X2 in got["reason"] and "--independent" in got["reason"], got["reason"]
    assert "INDEPENDENT:" in got["reason"] and PARENT in got["reason"], got["reason"]
    # the repair: X2 follows X1 (X1 is then ordered as its predecessor)
    led.ok("block", X2, "--on", X1, "--reason", "two follows one")
    assert led.hook() is None, "an ordered set lets the run end"
    # the one-act repair: a note on the parent by the same run covers its whole set; another run's note does not
    Y1, Y2 = "RIMMANDRAKE_FIND_ONE_THING_IN_THE_CYCLE", "RIMMANDRAKE_FIND_TWO_THING_IN_THE_CYCLE"
    led.ok("file", Y1, "--for", "BENCH", "--title", "a finding", *NOTNOW, "--caused-by", OPEN_PARENT(led))
    led.ok("file", Y2, "--for", "BENCH", "--title", "another", *NOTNOW, "--caused-by", OPEN_PARENT(led))
    led.ok("note", OPEN_PARENT(led), "--text", "INDEPENDENT: two unrelated findings", unit="rm-another-run-1796050001")
    got = led.hook()
    assert got and Y1 in got["reason"], "another run's note covers nothing of this run"
    led.ok("note", OPEN_PARENT(led), "--text", "INDEPENDENT: two unrelated findings of the cycle")
    assert led.hook() is None, "the run's own INDEPENDENT: note on the parent covers the set"


TESTS = [v for k, v in sorted(globals().items()) if k.startswith("t_")]


def main(names):
    run = [t for t in TESTS if not names or t.__name__ in names]
    if names and len(run) != len(set(names)):
        print("unknown test name(s): %s" % ", ".join(sorted(set(names) - {t.__name__ for t in TESTS})))
        return 2
    bad = 0
    for t in run:
        try:
            t()
            print("PASS %s" % t.__name__)
        except Exception as e:  # noqa: BLE001
            bad += 1
            print("FAIL %s: %s: %s" % (t.__name__, type(e).__name__, str(e)[:1500]))
    shutil.rmtree(TMP, ignore_errors=True)
    print("%d of %d passed" % (len(run) - bad, len(run)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
