#!/usr/bin/env python3
"""Selftest of `detached_helper.py launch --direct` and the end of a direct line's run (part A of the direct line,
owner 2026-12-05: "Known work is done directly; the pipeline is for what must be found out", and his addition of
1:45 PM: "just a record keeping system. NO constant ticket updating, kill agent, new agent nonsense!!!").
Boundary: design/specs/2026-12-05-direct-launch/boundary.md.

    python3 src/RimMandrake/Utils/run_selftests.py --only src/RimMandrake/rimflow/selftest_direct_launch.py

Each check prints its reading. Offline: the rimflow call, the launch and the wake are stand-ins; no unit starts.
"""
import io
import json
import re
import os
import sys
import tempfile
from contextlib import redirect_stdout
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("RM_UNDER_SELFTEST", "1")
TMP = tempfile.mkdtemp(prefix="selftest_direct_launch_")
os.environ.pop("RM_PICKED_ACCOUNT", None)      # a detached run that runs this test hands on its own account
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "state")
os.environ["RM_CONDUCTOR_LOG"] = os.path.join(TMP, "conductor.md")
sys.path.insert(0, HERE)
import detached_helper as DH  # noqa: E402
import model  # noqa: E402

RESULTS = []
T0 = 1_800_000_000.0
CLONE = os.path.join(TMP, "clone")
EVENTS = os.path.join(CLONE, *DH.EVENTS_REL.split("/"))
os.makedirs(EVENTS)
LINE_ID = "RIMMANDRAKE_FIX_THE_SMOKE_SIGN"
TICKET_ID = "RIMMANDRAKE_MAKE_A_FILED_TICKET"
with open(os.path.join(EVENTS, "BENCH.jsonl"), "w", encoding="utf-8") as fh:
    fh.write(json.dumps({"seat": "BENCH", "event": "file", "id": LINE_ID, "kind": "direct", "title": "fix the smoke sign",
                         "for": "BENCH", "mark": "mine"}) + "\n")
    fh.write(json.dumps({"seat": "BENCH", "event": "file", "id": TICKET_ID, "kind": "work", "title": "a ticket",
                         "for": "BENCH"}) + "\n")
    fh.write(json.dumps({"seat": "BENCH", "event": "note", "id": "RIMMANDRAKE_OTHER", "text": LINE_ID + " kind direct"})
             + "\n")


def check(ok, what, reading=""):
    RESULTS.append((bool(ok), what))
    print("%s %s%s" % ("ok  " if ok else "FAIL", what, (" (reading: %s)" % str(reading)[:300]) if reading != "" else ""))


# ---- the brief ----------------------------------------------------------------------------------------------------

def t_a_direct_line_is_read_from_the_clone_ledger():
    check(DH.direct_item(CLONE, LINE_ID) == "fix the smoke sign", "a file event of kind direct gives its one line",
          DH.direct_item(CLONE, LINE_ID))
    check(DH.direct_item(CLONE, TICKET_ID) is None, "a filed work ticket is no direct line", DH.direct_item(CLONE, TICKET_ID))
    check(DH.direct_item(CLONE, "RIMMANDRAKE_OTHER") is None, "a note that names the line files nothing")
    check(DH.direct_item(os.path.join(TMP, "no-clone"), LINE_ID) is None, "no clone reads as no line, never raises")


def t_the_direct_brief_asks_for_no_ceremony():
    d = DH.direct_message("Do it.", LINE_ID, "BENCH", CLONE, None)
    w = DH.brief_message("Do it.", TICKET_ID, "BENCH", CLONE, None, None)
    asks = ("PROGRESS:", "LEFT OPEN:", "claim your item", "--remainder", "relaunches this brief")
    check(all(a in w for a in asks[:2]), "the ordinary footer asks for PROGRESS and LEFT OPEN (the instrument sees them)",
          [a for a in asks if a in w])
    check(not any(a in d for a in asks), "the direct footer asks for no claim, PROGRESS, LEFT OPEN or remainder",
          [a for a in asks if a in d])
    check("direct close %s" % LINE_ID in d and "same run goes on" in d,
          "the direct footer gives the one-line close and says a full context goes on in the same run")
    check(len(d) < len(w), "the direct brief is the shorter", (len(d), len(w)))
    check("`Direct: <what the pipeline did not find>`" in d and "Direct:" not in w,
          "the direct footer asks for the Direct: trailer that ./publish and the per-mod count read; a ticket's does not")


def t_a_lane_launch_of_a_direct_line_gets_the_short_brief():
    """The dispatcher launches an open line by --item alone (list_dispatch.direct_brief_text): launch() reads the clone
    ledger, marks the record direct and hands the run the direct footer."""
    os.makedirs(os.path.join(CLONE, "src", "RimMandrake", "Utils"), exist_ok=True)
    open(os.path.join(CLONE, "src", "RimMandrake", "Utils", "claude_bounded.sh"), "w").close()
    lines = [json.dumps({"seat": "BENCH", "event": "file", "id": i, "title": "t", "for": "BENCH"}, separators=(",", ":"))
             for i in (LINE_ID, TICKET_ID)]
    calls = []

    def run(argv, **kw):
        if argv[:2] == ["git", "fetch"]:
            return R(0, "")
        if argv[:2] == ["git", "grep"]:
            needle = argv[argv.index("-e") + 1]
            out = [ln for ln in lines if needle in ln]
            return R(0 if out else 1, "\n".join(out))
        calls.append(argv)
        return R(0, "")
    got = {}
    for iid in (LINE_ID, TICKET_ID):
        del calls[:]
        rc, text = DH.launch("BENCH", iid, "Fix the smoke sign; test it.", "opus", 1800, 5, now=T0 + len(got),
                             runner=run, known={LINE_ID, TICKET_ID}, clone=CLONE)
        m = re.search(r"DETACHED (rm-detached-\S+)", text)
        unit = m.group(1) if m else None
        rec = DH.read_record(unit) if unit else None
        brief = ""
        for c in calls:
            f = next((a[len("RM_BRIEF="):] for a in c if a.startswith("RM_BRIEF=")), "") or next(
                (a[len("StandardInput=file:"):] for a in c if a.startswith("StandardInput=file:")), "")
            if f and os.path.isfile(f):
                brief = open(f, encoding="utf-8").read()
        got[iid] = (rc, (rec or {}).get("direct"), "direct close %s" % iid in brief, "PROGRESS:" in brief, text[:200])
    check(got[LINE_ID][:4] == (0, "fix the smoke sign", True, False),
          "a launch by --item of a direct line marks its record direct and hands it the direct footer", got[LINE_ID])
    check(got[TICKET_ID][:4] == (0, None, False, True), "a ticket's launch keeps the ordinary footer", got[TICKET_ID])


# ---- the launch ---------------------------------------------------------------------------------------------------

def _main(argv, opener_rc=0, known=(), prose=None, env_unit=None, router=None, load=None, items=None, launcher=None):
    """-> (rc, printed, opener calls, launch calls)."""
    calls, launched = [], []

    def opener(a):
        calls.append(a)
        if a[1] == "open":
            iid = a[a.index("--id") + 1] if "--id" in a else LINE_ID
            return opener_rc, "direct line %s (%s): x\n  close it in one line" % (iid, a[2])
        return opener_rc, "direct line %s: %s" % (a[2], a[3])

    def stub_launch(*a, **k):
        launched.append((a, k))
        if launcher is not None:
            return launcher(*a, **k)
        return 0, "DETACHED stub"
    saved = (DH.DIRECT_OPENER, DH.DIRECT_KNOWN, DH.launch, DH.OWN_LAUNCH, DH.prose_before, DH.prose_after,
             os.environ.get("RM_ROLE_UNIT"), DH.LOAD_READER, DH.HAND_ROUTER_FX, DH.PARK_READER)
    DH.PARK_READER = items or (lambda: {})  # no provider order or park in these fixtures
    DH.LOAD_READER = load or (lambda: {"cores": 16, "load1": 0.0, "load5": 0.0})   # the machine's load is no fixture
    DH.HAND_ROUTER_FX = router if router is not None else {"router_binds": False}
    DH.DIRECT_OPENER, DH.DIRECT_KNOWN = opener, (lambda: set(known))
    DH.launch = DH.OWN_LAUNCH = stub_launch
    DH.prose_before = (lambda b, i: (None, prose or ""))
    DH.prose_after = (lambda b, i, r=None: "")
    os.environ.pop("RM_ROLE_UNIT", None)
    if env_unit:
        os.environ["RM_ROLE_UNIT"] = env_unit
    try:
        with redirect_stdout(io.StringIO()) as o:
            rc = DH.main(argv)
    finally:
        (DH.DIRECT_OPENER, DH.DIRECT_KNOWN, DH.launch, DH.OWN_LAUNCH, DH.prose_before, DH.prose_after, ru,
         DH.LOAD_READER, DH.HAND_ROUTER_FX, DH.PARK_READER) = saved
        os.environ.pop("RM_ROLE_UNIT", None)
        if ru is not None:
            os.environ["RM_ROLE_UNIT"] = ru
    return rc, o.getvalue(), calls, launched


BASE = ["launch", "--seat", "BENCH", "--brief", "Fix the smoke sign; test it.", "--budget-usd", "5", "--model", "opus"]


def t_the_conductor_opens_a_mine_line_and_launches_it():
    rc, out, calls, launched = _main(BASE + ["--direct", "fix the smoke sign"])
    check(rc == 0 and len(calls) == 1 and calls[0][:3] == ["direct", "open", "mine"] and "--publish" in calls[0],
          "from the Conductor window the line opens mine, published", (rc, calls))
    check(len(launched) == 1 and launched[0][0][1] == LINE_ID
          and (launched[0][1].get("extra") or {}).get("direct") == "fix the smoke sign",
          "its one worker is launched on the new line, its record marked direct", launched and launched[0][1].get("extra"))


def t_an_id_or_a_filed_ticket_is_taken():
    rc, out, calls, launched = _main(BASE + ["--direct", "fix it", "--item", "RIMMANDRAKE_FIX_IT_NOW"])
    check(rc == 0 and "--id" in calls[0] and launched and launched[0][0][1] == "RIMMANDRAKE_FIX_IT_NOW",
          "--item names the new line's id", calls)
    rc, out, calls, launched = _main(BASE + ["--direct", "take it", "--item", TICKET_ID], known={TICKET_ID})
    check(rc == 0 and calls[0][:4] == ["direct", "mark", TICKET_ID, "mine"] and launched
          and launched[0][0][1] == TICKET_ID, "a filed ticket is marked mine and launched, not filed again", calls)


def t_a_second_launch_of_an_open_job_uses_its_line():
    """2026-12-28 12:22 AM: a `timeout` cut a launch to Guardian short while Guardian still started the run; the launch was
    given again, `--direct` opened a second line, and two runs built the same change for an hour."""
    def item(iid, title, kind="direct", state="proposed"):
        it = model.Item(iid, 0)
        it.title, it.kind, it.state = title, kind, state
        it.direct = ("2026-12-28T08:20:38Z", title, "mine", None) if kind == "direct" else None
        return it
    name = "RIMMANDRAKE_START_CRASHED_RUNS_AGAIN"
    go = lambda line, *its, **kw: _main(BASE + ["--direct", line], items=lambda: {i.id: i for i in its}, **kw)  # noqa: E731
    for what, line, it in (("its name", name, item(name, "After a crash a program starts the runs again")),
                           ("its words", "fix the smoke sign", item(LINE_ID, "fix the smoke sign"))):
        rc, out, calls, launched = go(line, it)
        check(rc == 0 and not calls and launched and launched[0][0][1] == it.id and it.id in out,
              "an open line given by %s is used, no second one is opened" % what, (rc, calls, launched, out[-200:]))
    rc, out, calls, launched = go(TICKET_ID, item(TICKET_ID, "a filed ticket", kind="fix"))
    check(rc == 0 and calls and calls[0][:4] == ["direct", "mark", TICKET_ID, "mine"] and launched[0][0][1] == TICKET_ID,
          "a filed ticket given by its name alone is marked mine, not filed again", calls)
    for state in ("done", "dropped"):
        rc, out, calls, launched = go("fix the smoke sign", item("RIMMANDRAKE_OLD_LINE", "fix the smoke sign", state=state))
        check(rc == 0 and calls and calls[0][:3] == ["direct", "open", "mine"], "a %s line's job opens a new line" % state, calls)
    rc, out, calls, launched = go(name, item(name, "x"), env_unit="rm-detached-bench-x-1")
    check(rc == 0 and calls and calls[0][:3] == ["direct", "open", "open"] and not launched,
          "a launched run never takes the Conductor's line", (rc, calls))

    def broken():
        raise OSError("planted")
    with redirect_stdout(io.StringIO()) as o:
        got = DH.open_line_of("fix the smoke sign", broken)
    check(got is None and "could not be read" in o.getvalue(), "a ledger that does not read is said, never read as no line in silence", o.getvalue())



def t_a_direct_retry_refuses_while_the_line_has_a_live_remote_run():
    import run_host

    it = model.Item(LINE_ID, 0)
    it.title, it.kind, it.state = "fix the smoke sign", "direct", "proposed"
    it.direct = ("2026-12-28T08:20:38Z", it.title, "mine", None)
    unit = "rm-detached-bench-remote-smoke-1800000010"
    DH.write_record({"unit": unit, "item": LINE_ID, "host": "SteveDesktop", "at": T0, "status": "running"})
    utils = os.path.join(CLONE, "src", "RimMandrake", "Utils")
    os.makedirs(utils, exist_ok=True)
    open(os.path.join(utils, "claude_bounded.sh"), "a").close()
    filed = json.dumps({"seat": "BENCH", "event": "file", "id": LINE_ID, "kind": "direct",
                        "title": it.title, "for": "BENCH"}, separators=(",", ":"))
    starts = []
    real_launch = DH.launch

    def run(argv, **kw):
        if argv[:2] == ["git", "fetch"]:
            return R()
        if argv[:2] == ["git", "grep"]:
            needle = argv[argv.index("-e") + 1]
            return R(0, filed) if needle in filed else R(1)
        if argv[0] == "systemd-run":
            starts.append(argv)
        return R()

    def launch(*a, **kw):
        return real_launch(*a, now=T0 + 11, runner=run, known={LINE_ID}, **kw)

    try:
        with patch.object(run_host, "remote_status", return_value=("running", None)):
            rc, out, calls, _ = _main(
                BASE + ["--direct", it.title, "--clone", CLONE, "--skip-launch-checks", "offline fixture"],
                items=lambda: {it.id: it}, launcher=launch,
            )
    finally:
        os.unlink(DH.record_path(unit))

    check(rc == 2 and DH.ONE_RUN in out and unit in out and LINE_ID in out and not calls and not starts,
          "a direct retry meets the live remote run and writes no ledger event or unit start",
          (rc, calls, len(starts), out[-300:]))


def t_a_worker_never_launches_it_opens_an_open_line():
    rc, out, calls, launched = _main(BASE + ["--direct", "fix the smoke sign"], env_unit="rm-detached-bench-x-1")
    check(rc == 0 and calls and calls[0][:3] == ["direct", "open", "open"] and not launched
          and "list lane starts it once" in out,
          "from a launched run nothing starts and nothing is refused: the line opens open for the lane", (rc, calls, out))
    rc, out, calls, launched = _main(["launch", "--seat", "STEVE", "--brief", "b", "--budget-usd", "1",
                                      "--direct", "fix the smoke sign"])
    check(rc == 0 and calls and calls[0][2] == "open" and not launched, "another seat: the same, an open line", calls)


def t_the_wording_check_prints_notes_only_on_a_direct_line():
    rc, out, calls, launched = _main(BASE + ["--direct", "fix the smoke sign"], prose="FAULT: a vague word")
    check(rc == 0 and launched and "FAULT: a vague word" in out and "nothing held" in out,
          "a direct brief with a wording fault still launches, the fault printed as a note", (rc, out[-200:]))
    rc, out, calls, launched = _main(BASE + ["--item", TICKET_ID], prose="FAULT: a vague word")
    check(rc == 5 and not launched, "an ordinary brief with the same fault is returned as before (rc 5)", rc)


def t_a_failed_open_starts_nothing():
    rc, out, calls, launched = _main(BASE + ["--direct", "fix the smoke sign"], opener_rc=1)
    check(rc == 1 and not launched and "could not be opened" in out, "an open that failed starts no run", (rc, out[-200:]))
    rc, out, calls, launched = _main(BASE + ["--direct", "   "])
    check(rc == 2 and not calls and not launched, "an empty line asks for the line or an item", rc)


def t_a_refused_launch_writes_no_mark():
    """A Conductor-window --direct launch that the router, the machine's load line or a missing cap refuses writes no
    ledger event: the line opens (or the ticket is marked mine) only after every refusal has passed. 2026-12-12: fifteen
    refused hand launches each published a `direct mark ... mine` (RIMMANDRAKE_FIX_DISPATCHER_CLONES_RUN_OLD_CODE_FILES_REWRITTEN)."""
    shut = {"router_binds": True,
            "router_route": lambda req: {"provider": None, "why": "pinned machine Archmagi is closed: over its line"}}
    rc, out, calls, launched = _main(BASE + ["--direct", "fix the smoke sign"], router=shut)
    check(rc == 2 and not calls and not launched and "pinned machine" in out,
          "a router refusal writes no line and starts nothing", (rc, calls, out[-200:]))
    rc, out, calls, launched = _main(BASE + ["--direct", "take it", "--item", TICKET_ID], known={TICKET_ID}, router=shut)
    check(rc == 2 and not calls and not launched, "a router refusal marks no filed ticket mine", (rc, calls))
    snapshot = {"machines": {}, "accounts": {}, "lanes": {}, "waiting_policy": {"enabled": False}}
    for label, extra_args, known, holds, stops, reason in (
        ("the filed ticket", ["--direct", "take it", "--item", TICKET_ID], {TICKET_ID},
         {"Pyrelands": {"why": "owner hold"}}, "", "owner hold"),
        ("the filed ticket", ["--direct", "take it", "--item", TICKET_ID], {TICKET_ID},
         {}, lambda spec: "pipe off item:" + TICKET_ID if spec["item"] == TICKET_ID else None, "pipe off item:"),
        ("a new direct line", ["--direct", "fix the smoke sign"], (),
         {"Pyrelands": {"why": "owner hold"}}, "", "owner hold"),
        ("a new direct line", ["--direct", "fix the smoke sign"], (),
         {}, lambda spec: "pipe off mod:Pyrelands" if spec["mod"] == "Pyrelands" else None, "pipe off mod:Pyrelands"),
    ):
        rc, out, calls, launched = _main(
            BASE + extra_args + ["--env", "RM_CONTROL_MOD=Pyrelands"],
            known=known,
            router={"router_binds": True, "router_snapshot": snapshot, "holds": holds, "stops": stops},
        )
        check(rc == 2 and reason in out and not calls and not launched,
              "%s refuses %s before any mark or start" % (reason, label), (rc, calls, out[-200:]))
    heavy = (lambda: {"cores": 2, "load1": 90.0, "load5": 90.0, "load15": 90.0})
    rc, out, calls, launched = _main(BASE + ["--direct", "fix the smoke sign"], load=heavy)
    # held, or queued for the dispatcher where a drain runs (hand_queue.QUEUED_RC = 3): either way no line, no start
    check(rc in (2, 3) and not calls and not launched, "a load-line hold writes no line", (rc, calls, out[-200:]))
    nocap = [a for a in BASE if a not in ("--budget-usd", "5")]
    rc, out, calls, launched = _main(nocap + ["--direct", "fix the smoke sign"])
    check(rc == 2 and not calls and not launched, "a launch with no spend cap writes no line", (rc, calls))
    rc, out, calls, launched = _main(BASE + ["--direct", "fix the smoke sign", "--despite-load", "the troubleshooter"],
                                     load=heavy)
    check(rc == 0 and len(calls) == 1 and launched, "--despite-load passes the hold: the line opens once and starts",
          (rc, calls, out[-200:]))


# ---- the end ------------------------------------------------------------------------------------------------------

class R:
    def __init__(self, rc=0, out=""):
        self.returncode, self.stdout, self.stderr = rc, out, ""


def _runner(argv, **kw):
    return R(0, "PUBLISHED abcdef1234567" if argv[:1] == ["./publish"] else "")


def _end(unit, direct, state, closer=None, result="success"):
    out = os.path.join(TMP, unit + ".out.json")
    with open(out, "w") as f:
        json.dump({"result": "Built it; sha abc123.", "usage": {"input_tokens": 10, "output_tokens": 5}}, f)
    rec = {"unit": unit, "item": LINE_ID, "seat": "BENCH", "model": "opus", "clone": CLONE, "out": out,
           "err": out[:-len(".out.json")] + ".err", "at": T0, "status": "running"}
    if direct:
        rec["direct"] = "fix the smoke sign"
    DH.write_record(rec)
    woke, remainders, continued = [], [], []
    import left_open_continue as LOC
    saved = (DH.file_remainder, LOC.at_finish, DH.park_to_mod)
    DH.file_remainder = lambda *a, **k: remainders.append(a) or ""
    DH.park_to_mod = lambda rec, got, *a, **k: (got, [])
    LOC.at_finish = lambda *a, **k: (continued.append(a) or (None, "continue: planned (stand-in)"))
    env = {"SERVICE_RESULT": result, "EXIT_CODE": "exited", "EXIT_STATUS": "0" if result == "success" else "1"}
    try:
        rc, text = DH.finish(unit, now=T0 + 900, env=env, runner=_runner,
                             item_reader=lambda clone, iid: {"state": state, "notes": [],
                                                             "rest": {"unit": closer} if closer else {}},
                             waker=lambda *a: woke.append(a) or "posted")
    finally:
        DH.file_remainder, LOC.at_finish, DH.park_to_mod = saved
    return rc, text, woke, remainders, continued


def t_a_direct_run_ends_with_no_relaunch_and_wakes_the_conductor():
    rc, text, woke, rem, cont = _end("rm-detached-bench-plain-1800000001", False, "doing")
    check(cont and rem is not None, "the ordinary end plans a continuation (the instrument sees it)", (len(cont), text[-200:]))
    rc, text, woke, rem, cont = _end("rm-detached-bench-direct-1800000002", True, "doing")
    check(rc == 0 and not cont and not rem, "a direct line's end plans no continuation and files no remainder",
          (len(cont), len(rem)))
    check("still doing" in text and "direct close %s" % LINE_ID in text and DH.DIRECT_NO_CONTINUE in text,
          "the end says the line is still open, its one-line close, and that nothing relaunches it", text[-400:])
    check(woke and "direct close" in (woke[0][4] or ""), "the Conductor is woken with the owed line", woke)
    rc, text, woke, rem, cont = _end("rm-detached-bench-direct-1800000003", True, "doing", result="failed")
    check(not cont and not rem and "still doing" in text and woke
          and "rimflow direct close %s" % LINE_ID in (woke[0][4] or ""),
          "a failed direct run files no remainder, plans no continuation and reaches the Conductor",
          (len(rem), text[-300:]))


def t_a_direct_line_closed_by_its_own_run_still_wakes():
    unit = "rm-detached-bench-plain-1800000004"
    rc, text, woke, rem, cont = _end(unit, False, "done", closer=unit)
    plain_quiet = "quiet:" in text
    unit = "rm-detached-bench-direct-1800000005"
    rc, text, woke, rem, cont = _end(unit, True, "done", closer=unit)
    check(woke and "quiet:" not in text and "OWED" not in text,
          "a direct line its run closed still wakes the Conductor, with nothing owed (the ordinary self-close is %s)"
          % ("quiet" if plain_quiet else "not quiet here"), text[-300:])


def main():
    tests = (
        t_a_direct_line_is_read_from_the_clone_ledger,
        t_the_direct_brief_asks_for_no_ceremony,
        t_a_lane_launch_of_a_direct_line_gets_the_short_brief,
        t_the_conductor_opens_a_mine_line_and_launches_it,
        t_an_id_or_a_filed_ticket_is_taken,
        t_a_second_launch_of_an_open_job_uses_its_line,
        t_a_direct_retry_refuses_while_the_line_has_a_live_remote_run,
        t_a_worker_never_launches_it_opens_an_open_line,
        t_the_wording_check_prints_notes_only_on_a_direct_line,
        t_a_failed_open_starts_nothing,
        t_a_refused_launch_writes_no_mark,
        t_a_direct_run_ends_with_no_relaunch_and_wakes_the_conductor,
        t_a_direct_line_closed_by_its_own_run_still_wakes,
    )   # named in main(), so boundary_check.py ties each promise of the page to its test
    for fn in tests:
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            check(False, "%s raised %s: %s" % (fn.__name__, type(e).__name__, e))
    bad = [w for ok, w in RESULTS if not ok]
    print("selftest_direct_launch: %s (%d fail of %d checks)" % ("FAIL" if bad else "PASS", len(bad), len(RESULTS)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
