#!/usr/bin/env python3
"""selftest_act_record.py - the act record of the Conductor's scheduled check and of an Operations alarm run is read
at the run's end (design/specs/2026-12-15-act-record/boundary.md; gaps 3 and 4 of
design/RimMandrake/pipeline_joint_checks_census_2026-12-15.md).

Each planted record (empty, missing, contradictory) must read FAULT; each good one OK; a blind log UNREAD. The wiring
cases drive role_launch.decide_roles and supervise_roles with fake observers: the launch message carries the form and
the act carries `act_kind`; a finished run gets `act_record` on its record and a FAULT raises role:<name>:act_record.
Pure: temp files and fake observers only."""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
os.environ["TZ"] = "UTC"
time.tzset()
import act_record as AR  # noqa: E402
import role_launch as RL  # noqa: E402
import selftest_dispatcher as SD  # noqa: E402

FAILS = []
UNIT = "rm-role-conductor-1797300000"


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        FAILS.append(what)


GOOD_C = """I did the check.

ACT RECORD
read: rulings READ; canon READ; items READ; digest MISSING; accounts UNMEASURED
decided: two direct lines wait for the window; raise the digest failure first
started: RIMMANDRAKE_FIX_THE_DIGEST_PAGE_WRITER
needs_conductor: 1
"""
GOOD_LOG = ("2026-12-15T16:05:00Z — something another writer said\n"
            "2026-12-15 08:05 PST %s — SCHEDULED CHECK 08:00: digest MISSING; filed RIMMANDRAKE_FIX_THE_DIGEST_PAGE_WRITER\n"
            "2026-12-15 08:05 PST %s — NEEDS CONDUCTOR: two direct lines wait. Proposed act: close them.\n"
            "2026-12-15T16:06:00Z — NEEDS CONDUCTOR (judge malformed): another writer's line\n" % (UNIT, UNIT))


def t_a_planted_empty_or_contradictory_scheduled_check_record_reads_fault():
    check(AR.check_conductor(GOOD_C, GOOD_LOG, [UNIT]) == [], "C1 a complete record that agrees with its log lines "
          "reads OK (%r)" % AR.check_conductor(GOOD_C, GOOD_LOG, [UNIT]))
    plants = {
        "an empty final message": ("", GOOD_LOG),
        "a record with no fields": ("done\n\nACT RECORD\n", GOOD_LOG),
        "a record with no line in the log": (GOOD_C, "2026-12-15T16:05:00Z — another writer only\n"),
        "an empty log since the launch": (GOOD_C, ""),
        "only a longer unit names the entries": (GOOD_C, GOOD_LOG.replace(UNIT, UNIT + "1")),
        "the logged item extends the claimed id": (GOOD_C, GOOD_LOG.replace("PAGE_WRITER", "PAGE_WRITER_RETRY")),
        "a record that counts 3 NEEDS CONDUCTOR lines against 1": (GOOD_C.replace("needs_conductor: 1",
                                                                                   "needs_conductor: 3"), GOOD_LOG),
        "a started id that no log line of the run names": (GOOD_C.replace("started: RIMMANDRAKE_FIX_THE_DIGEST_PAGE_WRITER",
                                                                          "started: RIMMANDRAKE_SOMETHING_ELSE_ENTIRELY"),
                                                           GOOD_LOG),
        "a read with a part left out": (GOOD_C.replace("; accounts UNMEASURED", ""), GOOD_LOG),
        "a read with a coined state": (GOOD_C.replace("canon READ", "canon FINE"), GOOD_LOG),
        "an empty decided": (GOOD_C.replace("decided: two direct lines wait for the window; raise the digest failure "
                                            "first", "decided:"), GOOD_LOG),
        "an empty started": (GOOD_C.replace("started: RIMMANDRAKE_FIX_THE_DIGEST_PAGE_WRITER", "started:"), GOOD_LOG),
        "a needs_conductor that is not a number": (GOOD_C.replace("needs_conductor: 1", "needs_conductor: some"),
                                                   GOOD_LOG),
    }
    for what, (text, log) in plants.items():
        f = AR.check_conductor(text, log, [UNIT])
        check(bool(f), "C2 planted: %s reads FAULT (%r)" % (what, f[:2]))
    # A quiet record claims no NEEDS CONDUCTOR line and no started id, so only the no-line-names-the-run check can fault it.
    quiet = GOOD_C.replace("needs_conductor: 1", "needs_conductor: 0").replace(
        "started: RIMMANDRAKE_FIX_THE_DIGEST_PAGE_WRITER", "started: NONE")
    other = "2026-12-15T16:05:00Z \u2014 another writer only\n"
    for what, log in (("an empty log since the launch", ""), ("a log with only another writer's line", other)):
        f = AR.check_conductor(quiet, log, [UNIT])
        check(bool(f), "C11 planted: a quiet record with %s reads FAULT (%r)" % (what, f))
    md = "**ACT RECORD**\n```\n- read: rulings READ; canon READ; items READ; digest READ; accounts READ\n- decided: " \
         "nothing new\n- started: NONE\n- needs_conductor: 0\n```\n"
    log0 = "2026-12-15 20:03 PST %s — SCHEDULED CHECK 20:00: nothing new\n" % UNIT
    check(AR.check_conductor(md, log0, [UNIT]) == [], "C5 a record in markdown marks with started NONE reads OK (%r)"
          % AR.check_conductor(md, log0, [UNIT]))


def t_another_writers_lines_are_not_the_runs():
    # GOOD_LOG holds another writer's NEEDS CONDUCTOR line beside the run's one: the count of one still agrees
    check(sum("NEEDS CONDUCTOR" in ln for ln in GOOD_LOG.splitlines()) == 2
          and AR.check_conductor(GOOD_C, GOOD_LOG, [UNIT]) == [],
          "C3 another writer's NEEDS CONDUCTOR line in the same window is not counted")
    first = "rm-role-conductor-1797299000"
    check(AR.check_conductor(GOOD_C, GOOD_LOG.replace(UNIT, first), ["rm-role-conductor-1797301000", first]) == [],
          "C4 a resumed run's lines that name its first unit count as its own")


def t_a_prose_mention_of_the_marker_is_not_a_marker_line():
    # MEASURED 2026-12-17T16:03:49Z: run rm-role-conductor-1797523288 wrote `needs_conductor: 0` and the prose line below;
    # the substring count read it as 1 NEEDS CONDUCTOR line and raised a false role:Conductor:act_record alarm.
    prose = "2026-12-17T16:03:01Z — [%s] Raise first with the user: nothing is owed from this check. No NEEDS " \
            "CONDUCTOR line; the fleet stays idle on his count-of-mods-0 order.\n" % UNIT
    rec0 = GOOD_C.replace("needs_conductor: 1", "needs_conductor: 0").replace(
        "started: RIMMANDRAKE_FIX_THE_DIGEST_PAGE_WRITER", "started: NONE")
    f = AR.check_conductor(rec0, prose, [UNIT])
    check(f == [], "C6 a line that only mentions NEEDS CONDUCTOR in its prose is not counted (%r)" % f)
    # The marker lines the Conductor's runs really wrote (conductor log on Archmagi, lines 21722, 21805, 21915), each
    # with a prose mention beside it: each marker line counts, the prose never.
    shapes = ["- 2026-12-15 20:02 PST %s: NEEDS CONDUCTOR: an item is still proposed\n" % UNIT,
              "2026-12-16T16:06:46Z — NEEDS CONDUCTOR [%s] OPS PROPOSAL: proposed act\n" % UNIT,
              "2026-12-15 08:05 PST %s — NEEDS CONDUCTOR: two direct lines wait.\n" % UNIT,
              "%s NEEDS CONDUCTOR: a line with no stamp (the launch form asks for none)\n" % UNIT]
    rec1 = rec0.replace("needs_conductor: 0", "needs_conductor: 1")
    for s in shapes:
        f = AR.check_conductor(rec1, prose + s, [UNIT])
        check(f == [], "C7 a marker line in its place counts once beside a prose mention: %r (%r)" % (s.strip(), f))
    rec2 = rec0.replace("needs_conductor: 0", "needs_conductor: 2")
    f = AR.check_conductor(rec2, prose + shapes[1], [UNIT])
    check(bool(f), "C8 planted: a record that counts the prose mention as a second line reads FAULT (%r)" % f)
    f = AR.check_conductor(rec1, "[%s] nothing new; no NEEDS CONDUCTOR line today\n" % UNIT, [UNIT])
    check(bool(f), "C9 planted: a stampless prose mention is not counted, so a record of 1 reads FAULT (%r)" % f)
    pos_prose = "[%s] SCHEDULED CHECK: reviewed prior NEEDS CONDUCTOR entry; nothing new\n" % UNIT
    f0 = AR.check_conductor(rec0, pos_prose, [UNIT])
    f1 = AR.check_conductor(rec1, pos_prose, [UNIT])
    check(f0 == [] and bool(f1),
          "C10 a prose mention without a preceding 'no' is still not counted as a marker line (%r, %r)" % (f0, f1))


GOOD_A ="""Both alarms answered.

ACT RECORD
alarm: OPS_QUEUE_STALLED_X | read: status.json row, queue journal | decided: FILED the lane never restarts | started: RIMMANDRAKE_RESTART_THE_STALLED_LANE
alarm: alarm:accounts.system.runway@worse2 | read: the meter | decided: NOT REAL the runway is an ESTIMATE | started: NONE
"""
KEYS = ["OPS_QUEUE_STALLED_X", "alarm:accounts.system.runway"]


def t_a_planted_empty_or_contradictory_alarm_record_reads_fault():
    check(AR.check_alarms(GOOD_A, KEYS) == [], "A1 one complete line per given alarm reads OK (%r)"
          % AR.check_alarms(GOOD_A, KEYS))
    plants = {
        "an empty final message": "",
        "a record with no alarm line": "ACT RECORD\n",
        "an alarm left out": GOOD_A.split("alarm: alarm:")[0],
        "an alarm the run was not given": GOOD_A + "alarm: OPS_NOT_GIVEN_TO_IT | read: x | decided: NOTED x | started: NONE\n",
        "one alarm on two lines": GOOD_A + "alarm: OPS_QUEUE_STALLED_X | read: x | decided: NOTED x | started: NONE\n",
        "FILED with no item id": GOOD_A.replace("started: RIMMANDRAKE_RESTART_THE_STALLED_LANE", "started: NONE"),
        "FIXED with neither a sha nor an item id": GOOD_A.replace("decided: FILED", "decided: FIXED").replace(
            "started: RIMMANDRAKE_RESTART_THE_STALLED_LANE", "started: the lane restarted (no commit)"),
        "NOT WORTH THE TOUCH that started an item": GOOD_A.replace("decided: FILED", "decided: NOT WORTH THE TOUCH"),
        "a coined decision": GOOD_A.replace("decided: FILED", "decided: HANDLED"),
        "a nonnumeric worse suffix": GOOD_A.replace("@worse2", "@worsebogus"),
        "a worse marker inside a key": GOOD_A.replace("@worse2", "@worse2.extra"),
        "an empty read": GOOD_A.replace("read: the meter", "read:"),
        "an empty started": GOOD_A.replace("started: NONE", "started:"),
    }
    for what, text in plants.items():
        f = AR.check_alarms(text, KEYS)
        check(bool(f), "A2 planted: %s reads FAULT (%r)" % (what, f[:2]))
    fixed = GOOD_A.replace("decided: FILED", "decided: FIXED").replace(
        "started: RIMMANDRAKE_RESTART_THE_STALLED_LANE", "started: 4f8cd56479")
    check(AR.check_alarms(fixed, KEYS) == [], "A3 FIXED with the fix sha reads OK")
    bare = GOOD_A.replace("alarm: alarm:", "alarm: ")
    check(bare != GOOD_A and AR.check_alarms(bare, KEYS) == [],
          "A3b a key written without its `alarm:` prefix is the same alarm (%r)" % AR.check_alarms(bare, KEYS))
    # The record line of Operations run rm-role-operations-1797540953 (2026-12-17), word for word: a fix by a ledger
    # act (two hand acts folded) makes no commit, so it names the item the fold went on. It read FAULT before.
    fold = ("ACT RECORD\nalarm: OPS_MATURATION_HAND_ACT_UNFOLDED_ZLWA | read: digest.md, alarms.json, "
            "`maturation_hands.py list` (2 open hand_run acts on the DirectSun walk-save rebuild ticket, 17 h and 24 h "
            "old), ticket RIMMANDRAKE_REBUILD_DIRECTSUN_WALK_SAVE_AND_VERIFY_LOOK_READY | decided: FIXED the real alarm; "
            "both acts folded with `maturation_hands.py fold --item` onto the open ticket that owns the work, list now "
            "shows 0 open | started: ledger fold records on RIMMANDRAKE_REBUILD_DIRECTSUN_WALK_SAVE_AND_VERIFY_LOOK_READY "
            "(no code change, so no commit sha)\n")
    f = AR.check_alarms(fold, ["OPS_MATURATION_HAND_ACT_UNFOLDED_ZLWA"])
    check(f == [], "A4 FIXED by a ledger act that names the item it acted on reads OK (%r)" % f)
    noted_and_nwtt = (
        "ACT RECORD\n"
        "alarm: OPS_QUEUE_STALLED_X | read: status.json row | decided: NOT WORTH THE TOUCH transient single-tick blip | started: NONE\n"
        "alarm: alarm:accounts.system.runway@worse2 | read: the meter | decided: NOTED recorded on open ticket | started: NONE\n"
    )
    f = AR.check_alarms(noted_and_nwtt, KEYS)
    check(f == [], "A5 NOT WORTH THE TOUCH and NOTED with started NONE read OK (%r)" % f)


def t_a_blind_log_reads_unread_never_ok():
    check(AR.kind_for("Conductor", "quick", "2026-12-15 08:00") == AR.CONDUCTOR_CHECK,
          "K1 the Conductor's scheduled slot owes a scheduled-check record")
    check(AR.kind_for("Conductor", "quick", "2026-12-15 run-now 2026-12-15T10:00:00Z") is None,
          "K2 a run-now of the Conductor (an incident) owes none")
    check(AR.kind_for("Operations", "alarm", "alarm OPS_X") == AR.ALARM_RUN, "K3 an Operations alarm run owes one")
    check(AR.kind_for("Operations", "economy", "2026-12-15 07:30") is None, "K4 the economy pass owes none")
    d = tempfile.mkdtemp()
    p = os.path.join(d, "log.md")
    open(p, "w").write("old line\n")
    m = AR.launch_marks(AR.CONDUCTOR_CHECK, p)
    open(p, "a").write("%s new line\n" % UNIT)
    txt, why = AR.read_log_since(p, m.get("log_at"))
    check(m.get("log_at") == 9 and txt == "%s new line\n" % UNIT and why is None,
          "K5 the end reads only what was appended after the launch offset")
    check(AR.launch_marks(AR.CONDUCTOR_CHECK, p, carried=3) == {"log_at": 3}, "K6 a resumed run keeps its first offset")
    r = AR.check_run({"act_kind": AR.CONDUCTOR_CHECK, "unit": UNIT, "log_at": None, "log_at_why": "OSError: x"},
                     GOOD_C, p)
    check(r.startswith("UNREAD"), "K7 a log that did not read at the launch reads UNREAD, never OK (%r)" % r)
    r = AR.check_run({"act_kind": AR.CONDUCTOR_CHECK, "unit": UNIT, "log_at": 10 ** 9}, GOOD_C, p)
    check(r.startswith("UNREAD"), "K8 a log shorter than its launch offset reads UNREAD (%r)" % r)
    check(AR.check_run({"mode": "quick", "unit": UNIT}, GOOD_C, p) is None, "K9 a run with no act_kind is not checked")


def _done_obs(text):
    return {"unit_state": lambda u: "inactive",
            "result": lambda r: {"result": text, "subtype": "success",
                                 "usage": {"input_tokens": 50, "cache_creation_input_tokens": 0,
                                           "cache_read_input_tokens": 0, "output_tokens": 0},
                                 "modelUsage": {"claude-opus-5-5": {"inputTokens": 50, "outputTokens": 0,
                                                                    "cacheReadInputTokens": 0,
                                                                    "cacheCreationInputTokens": 0}}}}


def _supervise(name, run, text, log_path=None):
    st = {"roles": {name: {"done": {}, "runs": [run]}}}
    acts = []
    ob = _done_obs(text)
    if log_path:
        ob["conductor_log"] = lambda: log_path
    RL.supervise_roles({"roles": [{"name": name, "enabled": True, "ledger_item": "I"}]}, st, ob, time.time(),
                       lambda **a: acts.append(a))
    return st["roles"][name]["runs"][0], acts


def t_the_end_of_a_run_writes_the_reading_and_raises_a_fault():
    base = {"state": "running", "at": time.time() - 60, "budget": 10 ** 6, "item": "I", "seat": "BENCH",
            "run_max_s": 1800, "day": RL.day_of(time.time()), "scope": "sc"}
    run = dict(base, unit="rm-role-operations-1", mode="alarm", act_kind=AR.ALARM_RUN, seen=list(KEYS))
    rec, acts = _supervise("Operations", run, GOOD_A)
    check(rec.get("act_record") == "OK" and not [a for a in acts if a.get("kind") == "role:Operations:act_record"],
          "W1 a finished alarm run with a good record: act_record OK on its record, no alarm (%r)" % rec.get("act_record"))
    done = [a for a in acts if a.get("do") == "role_done"]
    check(bool(done) and "ACT RECORD: OK" in done[0]["why"], "W2 the role_done line says the reading")
    run = dict(base, unit="rm-role-operations-2", mode="alarm", act_kind=AR.ALARM_RUN, seen=list(KEYS))
    rec, acts = _supervise("Operations", run, "I looked at the alarms. All fine.")
    al = [a for a in acts if a.get("kind") == "role:Operations:act_record"]
    check(str(rec.get("act_record", "")).startswith("FAULT") and len(al) == 1 and al[0].get("conductor_log")
          and al[0].get("raise_first"),
          "W3 planted: an alarm run that wrote no record reads FAULT and raises role:Operations:act_record to the "
          "Conductor log (%r)" % rec.get("act_record"))
    d = tempfile.mkdtemp()
    p = os.path.join(d, "log.md")
    open(p, "w").write("older text\n")
    off = os.path.getsize(p)
    open(p, "a").write("2026-12-15 08:05 PST %s — SCHEDULED CHECK: nothing new\n" % UNIT)
    run = dict(base, unit=UNIT, mode="quick", act_kind=AR.CONDUCTOR_CHECK, log_at=off)
    rec, acts = _supervise("Conductor", run, GOOD_C, p)
    al = [a for a in acts if a.get("kind") == "role:Conductor:act_record"]
    check(str(rec.get("act_record", "")).startswith("FAULT") and len(al) == 1,
          "W4 planted: a scheduled check whose record claims a NEEDS CONDUCTOR line and a filed item its log lines do "
          "not hold reads FAULT (%r)" % rec.get("act_record"))
    open(p, "a").write("2026-12-15 08:05 PST %s — NEEDS CONDUCTOR: x; filed RIMMANDRAKE_FIX_THE_DIGEST_PAGE_WRITER\n"
                       % UNIT)
    run = dict(base, unit=UNIT, mode="quick", act_kind=AR.CONDUCTOR_CHECK, log_at=off)
    rec, acts = _supervise("Conductor", run, GOOD_C, p)
    check(rec.get("act_record") == "OK" and not [a for a in acts if a.get("kind") == "role:Conductor:act_record"],
          "W5 the same check once its log lines agree reads OK (%r)" % rec.get("act_record"))
    run = dict(base, unit="rm-role-operations-3", mode="economy")
    rec, acts = _supervise("Operations", run, "anything")
    check("act_record" not in rec, "W6 a run that owed no record gets no reading")
    run = dict(base, unit=UNIT, mode="quick", act_kind=AR.CONDUCTOR_CHECK, log_at=None, log_at_why="OSError: x")
    rec, acts = _supervise("Conductor", run, GOOD_C, p)
    done = [a for a in acts if a.get("do") == "role_done"]
    al_u = [a for a in acts if a.get("kind") == "role:Conductor:act_record_unread"]
    al_f = [a for a in acts if a.get("kind") == "role:Conductor:act_record"]
    check(str(rec.get("act_record", "")).startswith("UNREAD") and bool(done) and "ACT RECORD: UNREAD" in done[0]["why"]
          and len(al_u) == 1 and al_u[0].get("note") and not al_u[0].get("raise_first")
          and not al_u[0].get("conductor_log") and not al_f,
          "W7 planted: a blind log reads UNREAD on the run and role_done, and raises role:Conductor:act_record_unread "
          "as a note only (%r)" % rec.get("act_record"))


def _decide_wiring():
    t = SD.at_local("12:00")
    al = {"QUEUE_STALLED:queues.x": {"state": "OPEN", "item": "OPS_X_ITEM", "clear_seen": 0,
                                     "title": "Ops alarm QUEUE_STALLED x", "since": "2026-11-03T05:37:00Z",
                                     "told": {"v": 26.2}}}
    st = {"roles": {"Operations": {"done": {}, "runs": []}}}
    acts = []
    RL.decide_roles({"roles": [SD.operations(runs_local=["07:30"], economy_pass_local=None)]}, st,
                    SD.robs(SD.ops_status(t, alarms=al)), t, lambda **kw: acts.append(kw), set(), None)
    la = [a for a in acts if a.get("do") == "role_launch" and a.get("mode") == "alarm"]
    check(len(la) == 1 and la[0].get("act_kind") == AR.ALARM_RUN and AR.HEAD in la[0]["message"]
          and "OPS_X_ITEM" in la[0]["message"].split(AR.HEAD)[0].split("one line per alarm")[-1],
          "D1 the alarm run's launch carries act_kind and the record form naming its alarm (%r)"
          % [a.get("act_kind") for a in la])
    form = "\n".join(AR.prompt_lines(AR.ALARM_RUN, la[0]["unit"] if la else "", ["OPS_X_ITEM"]))
    want = ["act_record.py) reads", "OPS_X_ITEM", AR.HEAD, "alarm: <key>", "| read:", "| decided:", "| started:",
            "It is a fault when"]
    check(bool(la) and all(w in form for w in want) and form in la[0]["message"],
          "D1b the alarm run's launch carries the whole record form: that a program reads it, its alarm keys, every "
          "field and its faults (%r)" % [w for w in want if w not in form])
    t8 = SD.at_local("08:00")
    st = {"roles": {"Conductor": {"done": {}, "runs": []}}}
    acts = []
    RL.decide_roles({"roles": [SD.conductor()]}, st, SD.robs(SD.ops_status(t8)), t8, lambda **kw: acts.append(kw),
                    set(), None)
    lc = [a for a in acts if a.get("do") == "role_launch"]
    check(len(lc) == 1 and lc[0].get("act_kind") == AR.CONDUCTOR_CHECK and AR.HEAD in lc[0]["message"]
          and lc[0]["unit"] in lc[0]["message"].split(AR.HEAD)[0],
          "D2 the scheduled check's launch carries act_kind and the form naming its unit (%r)"
          % [a.get("act_kind") for a in lc])
    unit = lc[0]["unit"] if lc else ""
    form = "\n".join(AR.prompt_lines(AR.CONDUCTOR_CHECK, unit))
    want = ["act_record.py) reads", unit, AR.HEAD, "read:", "decided:", "started:", "needs_conductor:",
            "It is a fault when"] + list(AR.PARTS)
    check(bool(lc) and all(w in form for w in want) and form in lc[0]["message"],
          "D2b the scheduled check's launch carries the whole record form: that a program reads it, its unit, every "
          "field and its faults (%r)" % [w for w in want if w not in form])


def _resume_carries():
    run = {"unit": "rm-role-conductor-1", "tokens": 5, "mode": "quick", "slot": "2026-12-15 08:00", "item": "I",
           "act_kind": AR.CONDUCTOR_CHECK, "log_at": 77}
    rec, _ = RL.resume_record(run, {"session_id": "s1", "result": ""}, "limit", 1000.0, {"name": "Conductor"})
    acts = []
    rs = {"resume": dict(rec, due=0)}
    RL.resume_due("Conductor", rs, {"seat": "BENCH", "name": "Conductor", "run_max_s": 1800}, 2000.0, lambda **kw: acts.append(kw),
                  set(), None)
    la = [a for a in acts if a.get("do") == "role_launch"]
    check(len(la) == 1 and la[0].get("act_kind") == AR.CONDUCTOR_CHECK and la[0].get("log_at") == 77,
          "R1 a resumed scheduled check keeps its act_kind and its first launch offset (%r)" % [
              (a.get("act_kind"), a.get("log_at")) for a in la])
    arun = {"unit": "rm-role-operations-1", "tokens": 5, "mode": "alarm", "slot": "alarm OPS_X", "item": "I",
            "act_kind": AR.ALARM_RUN, "seen": list(KEYS)}
    arec, _ = RL.resume_record(arun, {"session_id": "s2", "result": ""}, "limit", 1000.0, {"name": "Operations"})
    acts = []
    rs = {"resume": dict(arec, due=0)}
    RL.resume_due("Operations", rs, {"seat": "BENCH", "name": "Operations", "run_max_s": 1800}, 2000.0,
                  lambda **kw: acts.append(kw), set(), None)
    la = [a for a in acts if a.get("do") == "role_launch"]
    check(len(la) == 1 and la[0].get("act_kind") == AR.ALARM_RUN and la[0].get("seen") == list(KEYS),
          "R2 a resumed alarm run keeps its act_kind and its alarm keys (%r)" % [
              (a.get("act_kind"), a.get("seen")) for a in la])


def _execute_records():
    import selftest_dispatcher_mut as M
    d = tempfile.mkdtemp()
    log = os.path.join(d, "log.md")
    open(log, "w").write("twelve bytes")
    sch = M.sched(roles=[SD.conductor()], no_handoff={"conductor_log": log})
    st = M.fresh()
    M.ex([M._role_act(act_kind=AR.CONDUCTOR_CHECK)], sch=sch, st=st, root=d, role_launch=lambda *x: (True, "s", {}))
    run = st["roles"]["Conductor"]["runs"][0]
    check(run.get("act_kind") == AR.CONDUCTOR_CHECK and run.get("log_at") == 12,
          "E1 execute records the act kind and the Conductor log's size at the launch (%r)" % {
              k: run.get(k) for k in ("act_kind", "log_at", "log_at_why")})
    st = M.fresh()
    M.ex([M._role_act(act_kind=AR.CONDUCTOR_CHECK, log_at=5)], sch=sch, st=st, root=d,
         role_launch=lambda *x: (True, "s", {}))
    check(st["roles"]["Conductor"]["runs"][0].get("log_at") == 5, "E2 a resumed launch keeps the offset it carries")
    st = M.fresh()
    M.ex([M._role_act()], sch=sch, st=st, root=d, role_launch=lambda *x: (True, "s", {}))
    run = st["roles"]["Conductor"]["runs"][0]
    check("act_kind" not in run and "log_at" not in run, "E3 a launch that owes no record records neither")


def t_the_launch_says_the_check_will_run():
    _decide_wiring()
    _resume_carries()
    _execute_records()


def main():
    for t in (t_a_planted_empty_or_contradictory_scheduled_check_record_reads_fault,
              t_a_planted_empty_or_contradictory_alarm_record_reads_fault, t_another_writers_lines_are_not_the_runs,
              t_a_prose_mention_of_the_marker_is_not_a_marker_line,
              t_a_blind_log_reads_unread_never_ok, t_the_end_of_a_run_writes_the_reading_and_raises_a_fault,
              t_the_launch_says_the_check_will_run):
        try:
            t()
        except Exception as e:  # noqa: BLE001
            check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    print("ALL PASS" if not FAILS else "%d FAIL" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
