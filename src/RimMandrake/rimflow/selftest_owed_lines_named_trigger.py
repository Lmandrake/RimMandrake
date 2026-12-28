#!/usr/bin/env python3
"""selftest_owed_lines_named_trigger.py - every owed line names what wakes it, and a hold it names is one the store lists.

Item RIMMANDRAKE_CLASS_EACH_OWED_LINE_OR_NAME_ITS_WAKING_PROGRAM. Page: design/specs/2026-12-11-owed-lines-name-their-trigger/
boundary.md (each t_ function is one promise there, by name).

DANGER GUARDED. On 2026-12-10 34 owed lines sat on the Conductor window, 19 of them 7 to 24 days late: an owed line is its
filer's own act, so no program works it, and a line that names no trigger waits for nobody. Eleven
of them waited on an owner hold that the store no longer listed (design/RimMandrake/owed_list_worked_2026-12-10.md).

RED on the base (seen 2026-12-11): a launched run filed an owed line with no trigger, and the view printed no STALE HOLD.
GREEN: that filing is refused with its REPAIR line; a dated wait, an outcome check, a named timer or a class (SHOW, HIS)
passes; the Conductor's filing goes on with a form note (principal.py); the view marks NO TRIGGER and STALE HOLD.

Offline. The CLI cases run the real cli.py on a throwaway ledger and control store; nothing reaches the real ledger.
    python3 src/RimMandrake/rimflow/selftest_owed_lines_named_trigger.py      # exit 0 and "PASS n/n"
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace as NS

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
CLI = os.path.join(HERE, "cli.py")
sys.path.insert(0, os.path.dirname(HERE))
sys.dont_write_bytecode = True
from rimflow import owed as O  # noqa: E402

NOW = O.model.iso_epoch("2026-12-11T08:00:00Z")
RESULTS = []
# danger: a hung child (cli.py, control.init) holds the test run forever. Measured: control.init 5.5 s alone, over 120 s
# under a 6-worker selftest sweep (2026-12-11); the limit is 10 times that
CHILD_S = 1800
MODS = ("FeverWood", "Contagion", "PyrelandsMechanics", "Cauldron")
OWNER_ROW = {"mod": "PyrelandsMechanics", "date": "2026-11-26", "said": "We are not ready to do faction work yet."}
PIPE_ROW = {"mod": "FeverWood", "date": "2026-12-10", "said": "design-stage mods give way", "control": True,
            "act": "ct_000921"}


def check(ok, what):
    RESULTS.append((bool(ok), what))
    if not ok:
        print("FAIL: %s" % what)


def item(iid, **kw):
    d = dict(id=iid, title="title of " + iid, owner=O.model.canonical("BENCH"), open=True, kind="owed", caused_by=None,
             blocked=False, blocked_reason=None, wait_until=None, wait_reason=None, state="proposed",
             created_at="2026-12-01T08:00:00Z", effect=None, wakes=None)
    d.update(kw)
    return NS(**d)


def world(*items):
    return NS(items={i.id: i for i in items})


# ---- the filing ------------------------------------------------------------------------------------------------------

def t_an_owed_filing_with_no_trigger_is_refused():
    f = O.filing_fault(wait_until=None, effect=None, wakes=None)
    choices = ("--wait-until", "--effect", "--wakes <unit>.timer", "--wakes SHOW", "--wakes HIS")
    check(f is not None and "REPAIR:" in f[1] and all(choice in f[1] for choice in choices),
          "filing: an owed line with no wait, check, timer or class is a fault, and the repair names each way (%r)" % (f,))


def t_each_trigger_or_class_passes():
    check(O.filing_fault(wait_until="2026-12-17", effect=None, wakes=None) is None, "filing: a dated wait passes")
    check(O.filing_fault(wait_until=None, effect="cmd:false", wakes=None) is None, "filing: an outcome check passes")
    for w in ("SHOW", "HIS", "his", "rm-list-effect.timer", "HIS: his act 2 on kept art"):
        check(O.filing_fault(wait_until=None, effect=None, wakes=w) is None, "filing: --wakes %r passes" % w)
    for w in ("soon", "the Conductor", "rm-list-effect.service", ""):
        f = O.filing_fault(wait_until=None, effect=None, wakes=w)
        check(f is not None and "--wakes" in f[0], "filing: --wakes %r is not a timer or class, and is said so" % w)


# ---- the view --------------------------------------------------------------------------------------------------------

def view(*items, holds=({}, None)):
    return O.view(world(*items), "BENCH", NOW, show_all=True, holds=holds, mods=MODS)


def line_of(out, iid):
    return next((x for x in out[1:] if iid in x), "")      # out[0] is the banner: it names the oldest id


def t_a_hold_the_store_does_not_list_is_stale():
    gone = item("GONE", blocked=True, blocked_reason="waits for his FeverWood hold to lift")
    held = item("HELD", blocked=True, blocked_reason="waits on the hold on PyrelandsMechanics")
    out = view(gone, held, holds=({"PyrelandsMechanics": OWNER_ROW}, None))
    check("STALE HOLD" in line_of(out, "GONE") and "FeverWood" in line_of(out, "GONE"),
          "view: a block naming a FeverWood hold the store does not list reads STALE HOLD (%r)" % line_of(out, "GONE"))
    check("STALE HOLD" not in line_of(out, "HELD"), "view: a hold the store lists as his is not stale")
    out = view(gone, holds=({"FeverWood": PIPE_ROW}, None))
    check("STALE HOLD" in line_of(out, "GONE") and "ct_000921" in line_of(out, "GONE"),
          "view: a mod that is only OFF by pipe holds no owner hold; the line names the act (%r)" % line_of(out, "GONE"))
    waited = item("WAITED", wait_until="2026-12-12T08:00:00Z", wait_reason="until the Fever Wood hold is lifted")
    check("STALE HOLD" in line_of(view(waited), "WAITED"), "view: a wait that names a hold reads it too, spaced name too")


def t_a_negated_or_unnamed_hold_is_not_stale():
    for r in ("TRIGGER: no owner hold remains on FeverWood; pipe on FeverWood wakes it",
              "waits for his word on the redraw", "COUNT_CANOPY_ON_HELD_FEVER_WOOD is the sibling"):
        x = item("NEG", blocked=True, blocked_reason=r)
        check("STALE HOLD" not in line_of(view(x), "NEG"), "view: %r names no live hold" % r)


def t_an_unreadable_store_is_said_not_read_as_clear():
    x = item("GONE", blocked=True, blocked_reason="his FeverWood hold")
    out = view(x, holds=(None, "the control store: locked"))
    check(any(ln.startswith("HOLDS: could not look") for ln in out) and "STALE HOLD" not in line_of(out, "GONE"),
          "view: an unreadable store prints one could-not-look line and calls no hold stale")
    out = O.view(world(x), "BENCH", NOW, show_all=True)
    check(not any("HOLDS" in ln or "STALE HOLD" in ln for ln in out), "view: holds not read (None) prints nothing of them")


def t_a_line_with_no_trigger_is_marked():
    bare = item("BARE")
    timed = item("TIMED", wakes="rm-list-effect.timer")
    shown = item("SHOWN", wakes="SHOW")
    checked = item("CHECKED", effect="cmd:false")
    passed = item("PASSED", wait_until="2026-12-05T08:00:00Z", wait_reason="the Conductor reads the sheets")
    ahead = item("AHEAD", wait_until="2026-12-17T08:00:00Z", wait_reason="the Conductor reads the week bar")
    out = view(bare, timed, shown, checked, passed, ahead)
    check("NO TRIGGER" not in line_of(out, "AHEAD"), "view: a wait still ahead is a trigger, in any state")
    check("NO TRIGGER" in line_of(out, "BARE"), "view: an owed line with no trigger is marked NO TRIGGER")
    check("NO TRIGGER" in line_of(out, "PASSED"), "view: a wait whose date passed wakes nothing more: NO TRIGGER")
    check(all("NO TRIGGER" not in line_of(out, i) for i in ("TIMED", "SHOWN", "CHECKED")),
          "view: a timer, a class or a check is a trigger")
    check("wakes rm-list-effect.timer" in line_of(out, "TIMED") and "[SHOW]" in line_of(out, "SHOWN"),
          "view: the line says what wakes it (%r, %r)" % (line_of(out, "TIMED"), line_of(out, "SHOWN")))


# ---- the real cli.py on a throwaway ledger ---------------------------------------------------------------------------

def sandbox():
    tmp = tempfile.mkdtemp(prefix="selftest-owed-trigger-")
    os.makedirs(os.path.join(tmp, "items"))
    hold_file = os.path.join(tmp, "holds.json")
    with open(hold_file, "w") as f:
        json.dump({"holds": [OWNER_ROW]}, f)
    base = {k: v for k, v in os.environ.items() if not k.startswith("RIMFLOW_") and k != "RM_ROLE_UNIT"}
    base.update(RIMFLOW_LEDGER=os.path.join(tmp, "events.jsonl"), RIMFLOW_ITEMS=os.path.join(tmp, "items"),
                RIMFLOW_SEAT="BENCH", RIMFLOW_PROBE="no-reading", PYTHONDONTWRITEBYTECODE="1",
                RM_CONTROL_DB=os.path.join(tmp, "control.db"), RM_OWNER_HOLD_FILE=hold_file, RM_CONTROL_TICK_UNIT="")
    base.pop("RM_CONTROL_SNAPSHOT", None)
    subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, %r); import control; control.init(%r)"
                    % (HERE, base["RM_CONTROL_DB"])], cwd=REPO, env=base, check=True, capture_output=True, timeout=CHILD_S)
    return tmp, base


def run(env, *a):
    r = subprocess.run([sys.executable, CLI] + list(a), cwd=REPO, env=env, capture_output=True, text=True, timeout=CHILD_S)
    return r.returncode, r.stdout + r.stderr


def events(tmp):
    out = []
    for root, _, files in os.walk(tmp):
        for fn in files:
            if fn.endswith(".jsonl"):
                with open(os.path.join(root, fn)) as f:
                    out += [json.loads(x) for x in f if x.strip()]
    return out


def t_the_cli_refuses_a_run_and_notes_the_conductor():
    tmp, env = sandbox()
    try:
        helper = dict(env, RM_ROLE_UNIT="rm-detached-selftest-owed-trigger")
        ids = {k: "RIMMANDRAKE_TEST_OWED_TRIGGER_%s_LINE" % k for k in ("BARE", "WAIT", "CHECK", "HIS", "TIMER", "COND")}
        rc, out = run(helper, "file", ids["BARE"], "--for", "BENCH", "--kind", "owed", "--title", "t", "--why", "selftest")
        check(rc == 2 and "REFUSED (form)" in out and "REPAIR:" in out, "cli: a launched run's bare owed line is refused "
              "with its repair (rc %d: %s)" % (rc, out[-400:]))
        check(not any(e.get("id") == ids["BARE"] for e in events(tmp)), "cli: the refused filing wrote nothing")
        rc, out = run(helper, "file", ids["WAIT"], "--for", "BENCH", "--kind", "owed", "--title", "t", "--why", "selftest",
                      "--wait-until", "2099-01-01", "--wait-reason", "the Conductor reads the week bar")
        check(rc == 0, "cli: a dated wait files (rc %d: %s)" % (rc, out[-300:]))
        rc, out = run(helper, "file", ids["CHECK"], "--for", "BENCH", "--kind", "owed", "--title", "t", "--why", "selftest",
                      "--effect", "cmd:false")
        check(rc == 0, "cli: an outcome check files (rc %d: %s)" % (rc, out[-300:]))
        rc, out = run(helper, "file", ids["HIS"], "--for", "BENCH", "--kind", "owed", "--title", "t", "--why", "selftest",
                      "--wakes", "HIS")
        check(rc == 0 and any(e.get("id") == ids["HIS"] and e.get("wakes") == "HIS" for e in events(tmp)),
              "cli: a class files, and the event carries it (rc %d: %s)" % (rc, out[-300:]))
        timer = "rm-list-effect.timer"
        rc, out = run(helper, "file", ids["TIMER"], "--for", "BENCH", "--kind", "owed", "--title", "t",
                      "--why", "selftest", "--wakes", timer)
        check(rc == 0 and any(e.get("event") == "file" and e.get("id") == ids["TIMER"] and e.get("wakes") == timer
                              for e in events(tmp)),
              "cli: a timer files, and the event carries it (rc %d: %s)" % (rc, out[-300:]))
        rc, out = run(env, "file", ids["COND"], "--for", "BENCH", "--kind", "owed", "--title", "t", "--why", "selftest")
        ev = [e for e in events(tmp) if e.get("id") == ids["COND"] and e.get("event") == "file"]
        check(rc == 0 and ev and any("names no trigger" in n for n in ev[0].get("form_notes", [])),
              "cli: the Conductor's bare owed line goes on, noted (rc %d: %s)" % (rc, out[-300:]))
        rc, out = run(env, "note", ids["COND"], "--text", "WAKES: SHOW the badge pages", "--why", "selftest")
        check(rc == 0, "cli: a WAKES: note is written (rc %d: %s)" % (rc, out[-300:]))
        rc, out = run(env, "block", ids["HIS"], "--kind", "external", "--reason", "waits for his FeverWood hold to lift", "--why", "selftest")
        check(rc == 0, "cli: the planted block on a gone hold is written (rc %d: %s)" % (rc, out[-300:]))
        rc, out = run(env, "queue", "CONDUCTOR", "--owed", "--all")
        check(rc == 0 and "NO TRIGGER" not in next((x for x in out.splitlines() if ids["COND"] in x), "NO TRIGGER"),
              "cli: the WAKES: note gives the line its class (%s)" % out[-600:])
        his = next((x for x in out.splitlines() if ids["HIS"] in x), "")
        check("STALE HOLD" in his and "FeverWood" in his,
              "cli: the view reads the store and marks the FeverWood hold stale (%r)" % his)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    for t in (t_an_owed_filing_with_no_trigger_is_refused, t_each_trigger_or_class_passes,
              t_the_cli_refuses_a_run_and_notes_the_conductor, t_a_line_with_no_trigger_is_marked,
              t_a_hold_the_store_does_not_list_is_stale, t_a_negated_or_unnamed_hold_is_not_stale,
              t_an_unreadable_store_is_said_not_read_as_clear):
        try:
            t()
        except Exception as e:      # a test that cannot run is a failure, named
            check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    ok = sum(1 for r, _ in RESULTS if r)
    print("%s %d/%d" % ("PASS" if ok == len(RESULTS) else "FAIL", ok, len(RESULTS)))
    return 0 if ok == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
