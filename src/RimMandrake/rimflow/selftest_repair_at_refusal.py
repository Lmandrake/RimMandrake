#!/usr/bin/env python3
"""selftest_repair_at_refusal.py — a fault of form is repaired where it is found; the fault loop counts substance only.

    python3 src/RimMandrake/rimflow/selftest_repair_at_refusal.py

Page: design/specs/2026-11-21-repair-at-the-refusal/boundary.md (each promise is a t_<name> below).
Item RIMMANDRAKE_REPAIR_AT_THE_REFUSAL_NO_STOP_FOR_UNTIED_SHOES. The refusal texts below are the night of 2026-11-20's,
as the dispatch state recorded them (mods.<Mod>.system_faults).
Exit 0 when every check passes; 1 otherwise (each failure named).
"""
import io
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import form_fault as FF             # noqa: E402
import maturation_autonomy as AUT   # noqa: E402
import maturation_dispatch as MD    # noqa: E402
import run_void as RV               # noqa: E402

FAILS = []
NOW = 1795300000.0


def check(ok, line):
    print("%s  %s" % ("PASS" if ok else "FAIL", line))
    if not ok:
        FAILS.append(line)


# ---- the night's refusals (2026-11-20), as recorded ---------------------------------------------------------------
DRAIN = ("refused: the account system is draining (switching plan notice since 2026-11-20T18:00:00-08:00): live runs "
         "finish on it and no new run starts until the switch. Launch again after it (`python3 "
         "src/RimMandrake/Utils/switching_plan.py status` shows it). Why: system at 3.0% is at or under its 3% line")
VISIT_CHECK = ("filed RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_TWO; publish: pushed; REFUSED: Pyrelands's in-game visit 2 "
               "would play a game copy not checked against the repo: the game's copy of Pyrelands differs from the "
               "repo's (1 developer script of another mod, 9 unused textures)")
VISIT_NAME = ("spawn refused: RUNNER spawns only for BENCH or FOUNDRY with needs offline or for OWNER with needs owner "
              "(the steward's escalations), or the maturation dispatch's in-game visit for BENCH with needs game "
              "(RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT is not such a name)")
LOCK_FILE = ("RuntimeError: land.sh exited 1: The following paths are ignored by one of your .gitignore files:\n"
             "design/concepts/FlowWorks/.stage_move.lock\nhint: Use -f if you really want to add them.")
LONG_NAME = ("spawn refused: RIMMANDRAKE_ROUTE_GIMMESOMESLACK_VISIT_ONE_FAILURES_BACK_RUN_THREE is not a new-style item "
             "name:\n  - 66 chars; too long, the cap is 64\n\nNew items are PROJECT_VERB_INTENTION_TWIST (owner")
CARD_PASTE = ("road-back item filed by the steward; refused: RIMMANDRAKE_REBUILD_FLOWWORKS_PITS_AS_RELATIVE_TERRAIN was "
              "decided by card, and the brief does not carry the picked option's description verbatim: |   «What")
LAUNCH_REFUSALS = {"1-drain": ("fixers", DRAIN), "2-visit-check": ("ingame_auto", VISIT_CHECK),
                   "3-visit-name": ("ingame_auto", VISIT_NAME), "4-lock-file": ("steward", LOCK_FILE),
                   "5-long-name": ("steward", LONG_NAME), "6-card-paste": ("fixers", CARD_PASTE)}


def never_started(book, text, tries=3):
    x = {"item": "RIMMANDRAKE_SOME_ITEM", "unit": None, "at": NOW - 60, "failed": text, "tries": tries}
    if AUT.wait_refusal(text):
        x["wait"] = True
    return x


def state_with(book, x):
    s = {}
    if book in ("steward", "fixers"):
        s[book] = {"k1": x}
    else:
        s[book] = [x]
    return {"mods": {"FakeFlow": s}}, s


def sync(st):
    cfg = {"launch_tries": 3, "_code": "c1", "seat": "BENCH"}
    RV.sync_system(st, lambda u: None, keep_failed=lambda b, x: MD.still_retried(cfg, b, x, "FakeFlow"), now=NOW)


# ---- the mechanism ------------------------------------------------------------------------------------------------

def t_form_note_repairs_and_continues():
    buf, ev = io.StringIO(), {}
    n = FF.repaired("the item name was 66 chars", "cut to RIMMANDRAKE_X_Y_Z", event=ev, stream=buf)
    line = buf.getvalue()
    check(line.startswith(FF.NOTE_HEAD) and line.count("\n") == 1 and ev.get("form_notes") == [n]
          and n == {"what": "the item name was 66 chars", "how": "cut to RIMMANDRAKE_X_Y_Z"},
          "form-note-repairs-and-continues: one NOTE line (%r), the note on the event (%s)" % (line[:60], ev))


def t_form_refusal_names_its_repair():
    t = FF.refusal("the brief does not carry the card text", "add the card's words: card_capture.py show X")
    try:
        FF.refusal("no repair given", "  ")
        raised = False
    except ValueError:
        raised = True
    check(FF.FORM_HEAD + "the brief" in t and FF.repair_of(t) == "add the card's words: card_capture.py show X"
          and raised and FF.fault_class(t) == "form",
          "form-refusal-names-its-repair: head, REPAIR line read back, an empty repair raises (%s)" % raised)

    repair = "add the card text\nrepeat the launch"
    check(FF.repair_of(FF.refusal("the brief is incomplete", repair)) == repair,
          "form-refusal-names-its-repair: a multiline repair reads back whole")


def t_every_brief_carries_the_repair_line():
    import detached_helper as DH
    import role_launch as RL
    foot = DH.FOOTER.format(clone="/c", item="SOME_ITEM_X", seat="BENCH", bound_text="no wall-time bound")
    role = {"clone": "/nonexistent/clone", "model": "opus", "name": "designer", "seat": "BENCH", "run_max_s": 1800}
    try:
        argv = RL.launch_argv(role, "rm-role-x", "do the work", "/tmp/o", "/tmp/e", "/usr/bin/claude")
        msg = argv[argv.index("-p", argv.index("--")) + 1] if "-p" in argv[argv.index("--"):] else ""
    except Exception as e:      # noqa: BLE001
        msg = "launch_argv raised %s" % e
    check(FF.BRIEF_LINE in foot and FF.BRIEF_LINE.strip() in msg,
          "every-brief-carries-the-repair-line: the detached footer %s, a role run's message %s" % (
              FF.BRIEF_LINE in foot, FF.BRIEF_LINE.strip() in msg))


def t_a_launch_that_never_started_is_form():
    texts = {"machine": "LAUNCH FAILED rm-detached-x: pool full",
             "lock-outlasted": "refused: X is not on origin/main; publish infrastructure/state/ledger/events/RUNNER.jsonl",
             "anything": "REFUSED: a rule said no", "no-text-holder": None}
    out = {}
    for k, text in texts.items():
        book = "holder_road_back" if text is None else "steward"
        st, s = state_with(book, never_started(book, text))
        sync(st)
        out[k] = (RV.faults(s), len([r for r in s.get("form_repairs") or [] if r.get("state") == "owed"]))
    ctl = FF.fault_class("REFUSED rm-detached-x by control: pipe off FlowWorks")
    check(out == {k: (0, 1) for k in texts} and ctl == "wait" and FF.fault_class(DRAIN) == "wait",
          "a-launch-that-never-started-is-form: (faults, repairs owed) %s; a control stop %s" % (out, ctl))


def t_a_repair_launch_refused_names_the_conductor():
    st, s = state_with("steward", never_started("steward", LOCK_FILE))
    sync(st)
    calls = []

    def refuse(*args, **kwargs):
        calls.append(args)
        return False, "LAUNCH FAILED rm-x: pool full", None

    fx = {"repair_launch": refuse, "record": lambda u: None, "live": lambda r: "running"}

    def tick():
        rows = [{"mod": "FakeFlow", "decision": "launch", "why": "owed"}]
        MD.form_repair_step("/nonexistent", {}, st, rows, ["FakeFlow"], NOW, True, fx)
        return rows[0]

    for _ in range(MD.CS.setting("mod_pipeline.repair_launch_most") - 1):
        tick()
    last_attempt = tick()
    check(len(calls) == MD.CS.setting("mod_pipeline.repair_launch_most") and not last_attempt.get("need"),
          "a-repair-launch-refused-names-the-conductor: the last allowed try is made before asking")
    stopped = tick()
    check(stopped["decision"] == "repairing" and "Conductor" in (stopped.get("need") or "")
          and len(calls) == MD.CS.setting("mod_pipeline.repair_launch_most") and RV.faults(s) == 0,
          "a-repair-launch-refused-names-the-conductor: %d refused launches, decision %s, need %s" % (
              len(calls), stopped["decision"], stopped.get("need")))


def t_the_launch_refusals_count_no_fault():
    out = {}
    for case, (book, text) in sorted(LAUNCH_REFUSALS.items()):
        st, s = state_with(book, never_started(book, text))
        sync(st)
        st2 = json.loads(json.dumps(st))
        rows = [{"mod": "FakeFlow", "decision": "launch", "why": "owed"}]
        la = MD.system_fault_stop({}, st2, rows, ["FakeFlow"])
        owed = [r for r in s.get("form_repairs") or [] if r.get("state") == "owed"]
        out[case] = (RV.faults(s), rows[0]["decision"], len(owed))
    # the drain is a wait; the tick's own bad name is re-made by the tick's namer on the next tick (a wait), so neither
    # owes a repair run
    want = {c: (0, "launch", 0 if c in ("1-drain", "5-long-name") else 1) for c in LAUNCH_REFUSALS}
    check(out == want, "the-launch-refusals-count-no-fault: (faults, decision, repairs owed) per case: %s" % out)


def t_a_dead_run_still_counts_one():
    st = {"mods": {"FakeFlow": {"ingame_auto": [{"item": "I", "unit": "rm-detached-x", "at": NOW - 600}]}}}
    s = st["mods"]["FakeFlow"]
    rec = {"status": "finished", "result": "killed", "exit_status": "KILL", "rc": None}
    RV.sync_system(st, lambda u: rec if u == "rm-detached-x" else None, now=NOW)
    check(RV.faults(s) == 1 and not s.get("form_repairs"),
          "a-dead-run-still-counts-one: a killed run counts %d fault(s), owes %d repair(s)" % (
              RV.faults(s), len(s.get("form_repairs") or [])))


def _tick_repair(st, rows, launches, apply=True, record=None, launched=None):
    calls = launched if launched is not None else []

    def rl(root, cfg, mod, recs, kind="form"):
        calls.append((mod, kind, [r.get("what") for r in recs]))
        return True, "DETACHED rm-detached-repair-%d" % len(calls), "rm-detached-repair-%d" % len(calls)
    fx = {"repair_launch": rl, "record": record or (lambda u: {"status": "running"}), "live": lambda rec: "running"}
    MD.repair_sync(st, NOW, fx)
    la = MD.form_repair_step("/nonexistent", {}, st, rows, launches, NOW, apply, fx)
    return la, calls


def t_form_refusal_is_repaired_not_resent():
    st, s = state_with("steward", never_started("steward", LOCK_FILE))
    sync(st)
    rows = [{"mod": "FakeFlow", "decision": "launch", "why": "steward owed"}]
    la, calls = _tick_repair(st, rows, ["FakeFlow"])
    first = (la, rows[0]["decision"], rows[0].get("why", "")[:40], len(calls))
    rows = [{"mod": "FakeFlow", "decision": "launch", "why": "steward owed"}]
    la2, _ = _tick_repair(st, rows, ["FakeFlow"], launched=calls)
    second = (la2, rows[0]["decision"], len(calls))
    rows = [{"mod": "FakeFlow", "decision": "launch", "why": "steward owed"}]
    la3, _ = _tick_repair(st, rows, ["FakeFlow"], record=lambda u: {"status": "finished"}, launched=calls)
    third = (la3, rows[0]["decision"], len(calls))
    check(first[0] == [] and first[1] == "repairing" and first[2].startswith("repairing: ") and first[3] == 1
          and second == ([], "repairing", 1) and third == (["FakeFlow"], "launch", 1),
          "form-refusal-is-repaired-not-resent: tick 1 %s; tick 2 (repair live) %s; tick 3 (repair ended) %s" % (
              first, second, third))


def t_a_repair_that_did_not_hold_counts_once():
    st, s = state_with("steward", never_started("steward", LOCK_FILE))
    sync(st)
    _tick_repair(st, [{"mod": "FakeFlow", "decision": "launch"}], ["FakeFlow"])
    _tick_repair(st, [{"mod": "FakeFlow", "decision": "launch"}], ["FakeFlow"], record=lambda u: {"status": "finished"})
    s["steward"] = {"k1": never_started("steward", LOCK_FILE.replace("stage_move", "stage_move"))}
    sync(st)
    causes = [f.get("cause") for f in s.get("system_faults") or []]
    check(RV.faults(s) == 1 and causes and "did not hold" in causes[-1],
          "a-repair-that-did-not-hold-counts-once: faults %d, cause %s" % (RV.faults(s), (causes or ["-"])[-1][:80]))


def t_a_repair_acts_again_on_its_fixed_code():
    """RIMMANDRAKE_REPAIR_GRAFFITI_FORM_REFUSAL_AT_THE_RUN_TWO (2026-12-05 9:01 PM PST): Graffiti's first repair run
    published its fix (dca31056d5) and ended; the tick marked it done and sent the same autocard again at once, but the
    dispatch clone runs the verified pointer's code (9d0e46b533, before the fix), so the same refusal came back, was
    booked "did not hold" and cost a second repair run. Promise: after a repair run ends, the mod's own work waits,
    `repairing:` and named, until the code the tick runs holds the tip of main as the repair ended; then it acts again.
    A landing that cannot be read is the same named wait, never a launch."""
    st, s = state_with("steward", never_started("steward", LOCK_FILE))
    sync(st)
    calls = []
    _tick_repair(st, [{"mod": "FakeFlow", "decision": "launch"}], ["FakeFlow"], launched=calls)
    seen = []

    def step(landed, record):
        rows = [{"mod": "FakeFlow", "decision": "launch", "why": "steward owed"}]
        fx = {"repair_launch": lambda *a, **k: calls.append(a) or (True, "x", "rm-detached-repair-x"),
              "record": record, "live": lambda rec: "running"}
        MD.repair_sync(st, NOW, fx)

        def landing(rec):
            seen.append(dict(rec))
            return landed
        try:
            la = MD.form_repair_step("/nonexistent", {}, st, rows, ["FakeFlow"], NOW, True, fx, landing=landing)
        except TypeError as e:      # the parent has no landing reader: it launches the mod at once
            la = MD.form_repair_step("/nonexistent", {}, st, rows, ["FakeFlow"], NOW, True, fx)
            rows[0]["_no_landing"] = str(e)
        return la, rows[0]
    fin = lambda u: {"status": "finished"}      # noqa: E731
    la1, r1 = step((False, "the verified pointer 9d0e46b533 does not hold tip dca31056d5"), fin)
    la2, r2 = step((None, "could not look: git merge-base: boom"), fin)
    la3, r3 = step((True, "the code holds it"), fin)
    la4, r4 = step((False, "must not be read again"), fin)
    check(la1 == [] and r1.get("decision") == "repairing" and "9d0e46b533" in str(r1.get("why")) and len(calls) == 1,
          "a-repair-acts-again-on-its-fixed-code: the repair ended, its fix not in the running code: no launch, "
          "`repairing:` naming the code, no second repair run (%s, %s: %s; repair runs %d)" % (
              la1, r1.get("decision"), str(r1.get("why"))[:160], len(calls)))
    check(la2 == [] and r2.get("decision") == "repairing" and "could not look" in str(r2.get("why")),
          "a-repair-acts-again-on-its-fixed-code: a landing that cannot be read is the same named wait (%s, %s: %s)" % (
              la2, r2.get("decision"), str(r2.get("why"))[:160]))
    check(la3 == ["FakeFlow"] and r3.get("decision") == "launch" and la4 == ["FakeFlow"] and len(seen) == 3,
          "a-repair-acts-again-on-its-fixed-code: once the code holds the fix the mod acts, and the landing is not "
          "read again (%s, %s, %s; reads %d)" % (la3, r3.get("decision"), la4, len(seen)))
    rec = (s.get("form_repairs") or [{}])[-1]
    check(rec.get("state") == "done" and rec.get("landed_at") == NOW and FF.open_repair(s) is None,
          "a-repair-acts-again-on-its-fixed-code: the record stays done (never an open repair) and says when it landed "
          "(%s, landed_at %s)" % (rec.get("state"), rec.get("landed_at")))
    # a record written before this promise (done, no landing mark) waits for nothing
    st2, s2 = state_with("steward", never_started("steward", LOCK_FILE))
    s2["form_repairs"] = [{"fp": FF.fingerprint(LOCK_FILE), "what": "x", "text": LOCK_FILE, "state": "done",
                           "unit": "u", "ended_at": NOW - 9}]
    rows = [{"mod": "FakeFlow", "decision": "launch"}]
    try:
        la5 = MD.form_repair_step("/nonexistent", {}, st2, rows, ["FakeFlow"], NOW, True, {},
                                  landing=lambda rec: (False, "x"))
    except TypeError:
        la5 = MD.form_repair_step("/nonexistent", {}, st2, rows, ["FakeFlow"], NOW, True, {})
    check(la5 == ["FakeFlow"], "a-repair-acts-again-on-its-fixed-code: an old done record with no landing mark waits "
          "for nothing (%s)" % la5)


def _git(repo, *a):
    import subprocess
    who = {"GIT_AUTHOR_NAME": "selftest", "GIT_AUTHOR_EMAIL": "selftest@example.invalid",
           "GIT_COMMITTER_NAME": "selftest", "GIT_COMMITTER_EMAIL": "selftest@example.invalid"}
    import time_budget as TB
    r = subprocess.run(["git", "-C", repo, *a], capture_output=True, text=True, timeout=TB.CALL_S,  # hang guard (class call)
                       env=dict(os.environ, **who))
    if r.returncode:
        raise RuntimeError("git %s: %s" % (a[0], r.stderr.strip()))
    return r.stdout.strip()


def t_the_tick_reads_the_code_it_runs():
    """The commit whose code the tick runs: HEAD in a plain clone; in a runner clone (verified_pointer.py) whose overlay
    is laid, the pointer. The repair's landing reads the tip against it (True / False), and the tick's code stamp is the
    rimflow tree of that commit, never HEAD's while the overlay runs older code."""
    if not hasattr(MD, "running_code") or not hasattr(MD, "repair_landing"):
        check(False, "the-tick-reads-the-code-it-runs: maturation_dispatch has no running_code / repair_landing")
        return
    import shutil
    import verified_pointer as VP
    d = tempfile.mkdtemp(prefix="rm-selftest-running-code-")
    try:
        _git(d, "init", "-q")
        p = os.path.join(d, "src", "RimMandrake", "rimflow", "x.py")
        os.makedirs(os.path.dirname(p))
        with open(p, "w") as f:
            f.write("old = 1\n")
        _git(d, "add", "-A")
        _git(d, "commit", "-q", "-m", "a")
        a = _git(d, "rev-parse", "HEAD")
        with open(p, "w") as f:
            f.write("fixed = 2\n")
        _git(d, "commit", "-q", "-am", "b")
        b = _git(d, "rev-parse", "HEAD")
        _git(d, "update-ref", "refs/remotes/origin/main", b)     # origin holds HEAD (the repair's tip is read from it)
        plain = MD.running_code(d).value
        # a runner clone with the pointer's bytes laid over HEAD
        _git(d, "config", VP.MARK_KEY, "true")
        with open(p, "w") as f:
            f.write("old = 1\n")
        pblob = _git(d, "hash-object", p)
        hblob = _git(d, "rev-parse", "HEAD:src/RimMandrake/rimflow/x.py")
        with open(os.path.join(d, ".git", VP.OVERLAY_FILE), "w") as f:
            json.dump({"pointer": a, "head": b, "paths": {"src/RimMandrake/rimflow/x.py": {
                "p": pblob, "h": hblob, "mode": "100644"}}}, f)
        laid = MD.running_code(d).value
        behind = MD.repair_landing(d, laid)({"tip": b})
        ahead = MD.repair_landing(d, b)({"tip": b})
        rec = {}
        fresh = MD.repair_landing(d, b)(rec)
        blind = MD.repair_landing(d, None)({"tip": b})
        stamp = MD.pipeline_code(d, laid)
        gone = MD.running_code(os.path.join(d, "no-such-clone"))
        check(plain == b and laid == a and not gone.ok and MD.code_commit(gone)[0] is None,
              "the-tick-reads-the-code-it-runs: HEAD in a plain clone (%s), the pointer under a laid overlay (%s), "
              "could not look where no clone is (%r)" % (plain == b, laid == a, gone))
        check(behind[0] is False and ahead[0] is True and fresh[0] is True and rec.get("tip") == b
              and blind[0] is None and "could not look" in blind[1],
              "the-tick-reads-the-code-it-runs: the landing reads False behind, True at the tip, takes the tip from origin/main "
              "once, could not look without the code (%s %s %s %s %s)" % (behind, ahead, fresh, rec.get("tip"), blind))
        check(stamp == _git(d, "rev-parse", a + ":src/RimMandrake/rimflow") != _git(d, "rev-parse", "HEAD:src/RimMandrake/rimflow"),
              "the-tick-reads-the-code-it-runs: the code stamp is the running commit's rimflow tree (%s)" % stamp)
        _check_tick_repair_landing(d, p, a, b)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def _check_tick_repair_landing(repo, path, pointer, head):
    """The landing gate uses the code loaded before an applying tick syncs the clone."""
    from unittest.mock import patch
    import control as C

    mod = "FakeFlow"
    st = {"mods": {mod: {"form_repairs": [
        {"state": "running", "unit": "rm-detached-repair-x", "what": "ignored lock file"}
    ]}}}
    cfg = {"enabled": True, "advancing": [mod]}
    fx = {"autonomy": False, "running_code": lambda: MD.running_code(repo),
          "record": lambda unit: {"status": "finished"}, "facts": dict,
          "account": lambda: (True, "test"), "releases": lambda: ([], 0),
          "pause": lambda now: {}, "pins": dict, "known": set,
          "convergence": lambda root, rd: None}

    def forecast():
        return MD.tick(repo, cfg, False, fx=fx, now=NOW)

    def sync_clone():
        with open(path, "w") as f:
            f.write("fixed = 2\n")
        return "sync: IN SYNC " + head[:9]

    fx.update(sync_clone=sync_clone, clone=lambda: (0, 0), clone_head=lambda: head)

    code_at_decide = []

    def decide(cfg, *args, **kwargs):
        code_at_decide.append(cfg.get("_code"))
        return [{"mod": mod, "decision": "launch", "why": "steward owed"}], [mod]

    # Give the tick one act to send, independent of stage logic or the host's live controls.
    with (patch.object(MD, "sdir", return_value=repo),
          patch.object(MD, "REPO", repo),
          patch.object(MD, "read_state", return_value=st),
          patch.object(MD.OH, "load", side_effect=dict),
          patch.object(C, "heartbeat", return_value=None),
          patch.object(C, "queue_apply", side_effect=list),
          patch.object(MD.PC, "state", return_value={}),
          patch.object(MD.PC, "off", return_value=None),
          patch.object(MD, "execute") as execute,
          patch.object(MD, "decide", side_effect=decide)):
        behind_rd = forecast()
        behind = behind_rd["mods"][mod]
        applied_rd = MD.tick(repo, cfg, True, fx=fx, now=NOW)
        sent = execute.call_args.args[4]
        applied_stamp = code_at_decide[-1]
        # the files an applying tick writes (the sealed fresh read of 33d8ea675d37: a tick that set running_code on its
        # returned dict only, or wrote the post-sync HEAD to a file, passed this test)
        with open(os.path.join(repo, "reading.json")) as f:
            on_disk = json.load(f)
        with open(os.path.join(repo, "ticks.jsonl")) as f:
            last_tick = json.loads(f.read().strip().splitlines()[-1])
        # The sync laid HEAD's bytes, which the next tick loads.
        caught_up_rd = forecast()
        caught_up = caught_up_rd["mods"][mod]
    why = str(behind["why"])
    check(behind["decision"] == "repairing" and why.startswith("repairing: ")
          and pointer[:12] in why and head[:12] in why and caught_up["decision"] == "would_launch",
          "the-tick-reads-the-code-it-runs: tick waits on the overlay and resumes at HEAD (%s, %s; %s)" % (
              behind["decision"], caught_up["decision"], why))
    applied = applied_rd["mods"][mod]
    check(applied_rd.get("running_code") == pointer and applied["decision"] == "repairing" and not sent,
          "the-tick-reads-the-code-it-runs: applying tick still uses the pre-sync pointer (%s, %s, sent %s)" %
          (applied_rd.get("running_code"), applied["decision"], sent))
    pointer_stamp = _git(repo, "rev-parse", pointer + ":src/RimMandrake/rimflow")
    check(applied_stamp == pointer_stamp,
          "the-tick-reads-the-code-it-runs: applying tick gives decide the pre-sync rimflow tree (%s, expected %s)"
          % (applied_stamp, pointer_stamp))
    check(on_disk.get("running_code") == pointer and last_tick.get("running_code") == pointer[:10],
          "the-tick-reads-the-code-it-runs: reading.json and ticks.jsonl carry the pre-sync pointer (%r, %r)" % (
              on_disk.get("running_code"), last_tick.get("running_code")))
    # RIMMANDRAKE_HUNT_TICK_KEPT_RENAME_STOP_AFTER_FIX_WRECKEDMACHINES (2026-12-05 7:32 PM PST): the reading and the
    # clone status line must carry running_code so a runner clone overlaid behind HEAD never reads as if HEAD ran.
    sl = "\n".join(MD.status_lines(dict(behind_rd, clone={"measured": True, "behind": 0, "ahead": 0}), NOW))
    check(behind_rd.get("running_code") == pointer and caught_up_rd.get("running_code") == head
          and ("running code " + pointer[:10]) in sl,
          "the-tick-reads-the-code-it-runs: reading and status line record running_code (%r, %r, %r)" % (
              behind_rd.get("running_code"), caught_up_rd.get("running_code"), sl))


def t_the_repair_tip_is_a_commit_origin_holds():
    """RIMMANDRAKE_MAKE_THE_MOD_TICK_S_REPAIR_WAIT_NAME_A (2026-12-07 4:45 AM PST): Ignition read `repairing:` for 85 minutes
    after its repair was in the code the tick ran, because the tip came from the runner clone's HEAD, a local ledger commit
    (e09fd16a622d) that no pointer can ever hold. Promise: the tip a repair record stores is a commit origin/main holds
    (the clone's refs/remotes/origin/main); a record that stores a tip origin/main does not hold is corrected at its next
    read, with a note; an origin/main that cannot be read is could not look."""
    import shutil
    d = tempfile.mkdtemp(prefix="rm-selftest-repair-tip-")
    try:
        _git(d, "init", "-q")
        p = os.path.join(d, "x.txt")
        with open(p, "w") as f:
            f.write("a\n")
        _git(d, "add", "-A")
        _git(d, "commit", "-q", "-m", "a")
        a = _git(d, "rev-parse", "HEAD")
        # origin's repair: a commit on a that the clone knows as origin/main (as a fetch leaves it)
        repair = _git(d, "commit-tree", a + "^{tree}", "-p", a, "-m", "the repair, published")
        # the runner clone's HEAD: a local commit (a ledger note) that origin never holds
        with open(p, "w") as f:
            f.write("local\n")
        _git(d, "commit", "-q", "-am", "ledger: DISPATCHER notes (0)")
        local = _git(d, "rev-parse", "HEAD")
        none_yet = MD.repair_landing(d, repair)({})
        origin = os.path.join(d, "origin.git")
        _git(d, "init", "-q", "--bare", origin)
        _git(d, "push", "-q", origin, repair + ":refs/heads/main")
        _git(d, "remote", "add", "origin", origin)
        # The last sync saw a; origin has moved on, and the tick is still running a.
        _git(d, "update-ref", "refs/remotes/origin/main", a)
        pending = {}
        behind = MD.repair_landing(d, a)(pending)
        tracked = _git(d, "rev-parse", "refs/remotes/origin/main")
        check(behind[0] is False and pending.get("tip") == repair and tracked == repair,
              "the-repair-tip-is-a-commit-origin-holds: first read fetches the published repair and waits "
              "(landing %s, tip %s, tracking ref %s)" % (behind, pending.get("tip"), tracked))
        rec = {}
        got = MD.repair_landing(d, repair)(rec)
        # a record written by the old code: its tip is the local commit
        old = {"tip": local}
        fixed = MD.repair_landing(d, repair)(old)
        held = {"tip": a}
        keeps = MD.repair_landing(d, repair)(held)
        check(none_yet[0] is None and "could not look" in none_yet[1],
              "the-repair-tip-is-a-commit-origin-holds: no origin/main to read is could not look (%s)" % (none_yet,))
        check(got[0] is True and rec.get("tip") == repair,
              "the-repair-tip-is-a-commit-origin-holds: the tip is origin/main's head, not the local HEAD %s, and the "
              "wait ends once the code holds it (%s, tip %s)" % (local[:10], got, str(rec.get("tip"))[:10]))
        check(fixed[0] is True and old.get("tip") == repair and local[:12] in str(old.get("tip_note"))
              and "origin/main" in str(old.get("tip_note")),
              "the-repair-tip-is-a-commit-origin-holds: a stored tip origin/main does not hold is corrected at its next "
              "read and a note says so (%s, tip %s, note %r)" % (fixed, str(old.get("tip"))[:10], old.get("tip_note")))
        check(keeps[0] is True and held.get("tip") == a and not held.get("tip_note"),
              "the-repair-tip-is-a-commit-origin-holds: a stored tip origin/main holds is left alone (%s, tip %s)" % (
                  keeps, str(held.get("tip"))[:10]))
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t_a_killed_repair_run_is_no_repair():
    """failure_class: a repair run killed from outside repaired nothing. Its refusal coming back is no fault of substance,
    it is none of the FAULT_REPAIRS_MOST runs, and it resets no count."""
    dead = {"status": "finished", "result": "killed: signal (exited 143)"}
    st, s = state_with("steward", never_started("steward", LOCK_FILE))
    sync(st)
    _tick_repair(st, [{"mod": "FakeFlow", "decision": "launch"}], ["FakeFlow"])
    _tick_repair(st, [{"mod": "FakeFlow", "decision": "launch"}], ["FakeFlow"], record=lambda u: dead)
    s["steward"] = {"k1": never_started("steward", LOCK_FILE)}
    sync(st)
    check(RV.faults(s) == 0 and [x["state"] for x in s["form_repairs"]] == ["void", "owed"]
          and "KILLED" in s["form_repairs"][0].get("void", ""),
          "a-killed-repair-run-is-no-repair: form: faults %d, %s" % (RV.faults(s), [x["state"] for x in s["form_repairs"]]))
    s = {"system_faults": [{"at": NOW - 30 * i, "book": "launches", "unit": "rm-u%d" % i, "cause": "it timed out",
                            "n": 1} for i in range(3)]}
    st, calls = {"mods": {"FakeFlow": s}}, []

    def tick(rec, now=NOW):
        def rl(root, cfg, mod, recs, kind="form"):
            calls.append(kind)
            return True, "DETACHED rm-fix-%d" % len(calls), "rm-fix-%d" % len(calls)
        fx = {"repair_launch": rl, "record": rec, "live": lambda r: "running"}
        MD.repair_sync(st, now, fx)
        rows = [{"mod": "FakeFlow", "decision": "launch", "why": "owed"}]
        MD.system_fault_stop({}, st, rows, ["FakeFlow"])
        MD.fault_repair_step("/nonexistent", {}, st, rows, now, True, fx)
        return rows[0]
    tick(lambda u: {"status": "running"})
    r2 = tick(lambda u: dead)
    check(RV.faults(s) == 3 and len(calls) == 1 and "KILLED" in r2["why"] and not r2.get("need"),
          "a-killed-repair-run-is-no-repair: fault loop: the count stands, the next run waits (%s)" % r2["why"][-140:])
    for k in range(1, 4):
        tick(lambda u: dead, now=NOW + k * 4000)
    r5 = tick(lambda u: dead, now=NOW + 5 * 4000)
    check(len(calls) == 3 and not r5.get("need"), "a-killed-repair-run-is-no-repair: three killed runs name no Conductor "
          "(%d launched, need %s)" % (len(calls), r5.get("need")))


def t_the_trip_starts_a_repair():
    s = {"system_faults": [{"at": NOW - 30 * i, "book": "launches", "unit": "rm-u%d" % i, "cause": "it timed out",
                            "n": 1} for i in range(3)]}
    st = {"mods": {"FakeFlow": s}}
    calls = []

    def rl(root, cfg, mod, recs, kind="form"):
        calls.append(kind)
        return True, "DETACHED rm-fix-%d" % len(calls), "rm-fix-%d" % len(calls)

    def tick(rec):
        fx = {"repair_launch": rl, "record": rec, "live": lambda r: "running"}
        MD.repair_sync(st, NOW, fx)
        rows = [{"mod": "FakeFlow", "decision": "launch", "why": "owed"}]
        la = MD.system_fault_stop({}, st, rows, ["FakeFlow"])
        MD.fault_repair_step("/nonexistent", {}, st, rows, NOW, True, fx)
        return la, rows[0]
    la1, r1 = tick(lambda u: {"status": "running"})
    la2, r2 = tick(lambda u: {"status": "finished"})     # the repair run ended: the count resets by itself
    a = (la1, r1["decision"], "repairing" in r1.get("why", ""), calls[:], RV.faults(s))
    s["system_faults"] += [{"at": NOW + 10 + i, "book": "launches", "unit": "rm-v%d" % i, "cause": "it timed out",
                            "n": 1} for i in range(3)]
    la3, r3 = tick(lambda u: {"status": "finished"})
    la4, r4 = tick(lambda u: {"status": "finished"})
    b = (la3, r3["decision"], calls[:], "Conductor" in (r4.get("need") or ""), len(calls))
    check(a == ([], "system_fault", True, ["fault"], 0) and b[0] == [] and b[1] == "system_fault"
          and b[2] == ["fault", "fault"] and b[3] and b[4] == 2,
          "the-trip-starts-a-repair: first trip %s; second trip %s" % (a, b))


def t_a_tick_with_stand_ins_launches_nothing_real():
    st, s = state_with("steward", never_started("steward", LOCK_FILE))
    sync(st)
    rows = [{"mod": "FakeFlow", "decision": "launch", "why": "owed"}]
    fx = {"record": lambda u: None, "live": lambda r: "running", "file": lambda *a, **k: (False, "stand-in")}
    la = MD.form_repair_step("/nonexistent", {}, st, rows, ["FakeFlow"], NOW, True, fx)
    check(MD.repair_launcher(fx) is None and MD.repair_launcher({}) is MD.repair_launch and la == []
          and rows[0]["decision"] == "repairing" and FF.open_repair(s).get("state") == "owed",
          "a-tick-with-stand-ins-launches-nothing-real: no repair launcher in the fixtures means none is run (%s)" % (
              rows[0].get("why", "")[:80]))


def t_a_refused_repair_launch_reuses_its_filed_item():
    st, s = state_with("steward", never_started("steward", LOCK_FILE))
    sync(st)
    calls = []

    def rl(root, cfg, mod, recs, kind="form", item=None):
        calls.append(item)
        if len(calls) == 1:
            return False, ("filed RIMMANDRAKE_REPAIR_FAKEFLOW_FORM_REFUSAL_AT_THE_GATE; publish: publish stopped: fetch "
                           "failed"), None
        return True, "DETACHED rm-detached-repair-x", "rm-detached-repair-x"
    fx = {"repair_launch": rl, "record": lambda u: {"status": "running"}, "live": lambda r: "running"}
    for _ in range(2):
        MD.form_repair_step("/nonexistent", {}, st, [{"mod": "FakeFlow", "decision": "launch"}], ["FakeFlow"], NOW,
                            True, fx)
    check(calls == [None, "RIMMANDRAKE_REPAIR_FAKEFLOW_FORM_REFUSAL_AT_THE_GATE"],
          "a-refused-repair-launch-reuses-its-filed-item: the retry launches the item the first try filed (%s)" % calls)


def t_repairing_is_a_named_wait_never_paused():
    # measured live 2026-11-21 02:28-02:38 PST: GimmeSomeSlack read `repairing` with class `paused` (a pause alarm's
    # class) while the tick's own repair run worked on it
    st = {"mods": {"FakeFlow": {}}}
    row = {"mod": "FakeFlow", "decision": "repairing", "why": "repairing: x (repair run rm-detached-repair-x)",
           "repairing": "repairing: x (repair run rm-detached-repair-x)"}
    AUT.classify({}, st, [row], NOW)
    check(row.get("klass") == "wait" and "repairing" in str(row.get("waits_on")),
          "repairing-is-a-named-wait-never-paused: class %s, waits_on %s" % (row.get("klass"), row.get("waits_on")))


# scratch_clone.pool_admit's refusals, as a launch or a rerun's result carries them (Pyrelands, 2026-11-22 3:34 PM PST;
# GimmeSomeSlack on Steve2, 2026-12-13: disk floor)
POOL_FULL = ("RuntimeError: scratch_clone failed (exit 1): scratch_clone: FAILED: POOL REFUSED: pool full: 16 clones, "
             "cap 16 (no idle clone to reuse); finish or push one, then retry")
POOL_GB = "RuntimeError: scratch_clone failed (exit 1): scratch_clone: FAILED: POOL REFUSED: pool at 106.88 GB, cap 80 GB"
POOL_FLOOR = ("RuntimeError: scratch_clone failed (exit 1): scratch_clone: FAILED: POOL REFUSED: disk floor: 4.44 GB "
              "free on the filesystem for /home/mandrake/rm/runs/clones, less the largest clone (0.0 GB), is under the "
              "210 GB floor (slot_allocator.ops.disk_brake_free_gb in control store); free disk or remove a finished "
              "clone, then retry")
POOL_FLOOR_UNREADABLE = ("RuntimeError: scratch_clone failed (exit 1): scratch_clone: FAILED: POOL REFUSED: the pool's "
                         "disk floor RM_POOL_FLOOR_GB cannot be read: ValueError: could not convert string to float: 'bad'")
CERT = {"rows": [{"test": "T_A", "status": "REFUSED", "clause": "ran_on_this_build", "would_pass": "build b"}]}


def t_a_pool_refusal_is_a_wait():
    got = (FF.fault_class(POOL_FULL), FF.fault_class(POOL_GB), FF.fault_class(POOL_FLOOR),
           FF.fault_class(POOL_FLOOR_UNREADABLE), FF.fault_class(LOCK_FILE))
    check(got == ("wait", "wait", "wait", "form", "form"),
          "a-pool-refusal-is-a-wait: full, over its GB line, disk floor, unreadable floor, a lock file: %s" % (got,))


def t_a_pool_refused_repair_launch_spends_no_try():
    st, s = state_with("steward", never_started("steward", LOCK_FILE))
    sync(st)
    fx = {"repair_launch": lambda *a, **k: (False, "retry of X, filed earlier; publish: pushed; clone failed: " + POOL_FULL,
                                            None), "record": lambda u: None, "live": lambda r: "running"}
    rows = None
    for _ in range(MD.CS.setting("mod_pipeline.repair_launch_most") + 1):
        rows = [{"mod": "FakeFlow", "decision": "launch", "why": "owed"}]
        MD.form_repair_step("/nonexistent", {}, st, rows, ["FakeFlow"], NOW, True, fx)
    rep = FF.open_repair(s) or {}
    check(rows[0]["decision"] == "repairing" and not rows[0].get("need") and not rep.get("repair_tries"),
          "a-pool-refused-repair-launch-spends-no-try: after %d pool refusals: %s, need %s, tries %s" % (
              MD.CS.setting("mod_pipeline.repair_launch_most") + 1, rows[0]["decision"], rows[0].get("need"), rep.get("repair_tries")))


def t_an_owed_pool_refusal_owes_no_repair():
    for label, text in (
        ("pool_full",
         "Pyrelands: in-game visit 6: waiting on its certificate; the zero-token certificate rerun rm-cert-rerun-x on "
         "this build ended (ok None, published nothing, error: %s); the step never reruns the same build" % POOL_FULL),
        ("disk_floor",
         "the walk look of GimmeSomeSlack on this build was tried (%s\n) and no READY or NOT READY look record of it "
         "stands; `maturation_dispatch.py clear GimmeSomeSlack --why ...` un-pauses it" % POOL_FLOOR),
    ):
        s = {}
        st = {"mods": {"FakeFlow": s}}
        FF.owe_repair(s, text, "FakeFlow %s" % label, NOW, book="cert_rerun", key="k")
        calls = []
        fx = {"repair_launch": lambda *a, **k: (calls.append(a), (True, "DETACHED rm-r", "rm-r"))[1],
              "record": lambda u: None, "live": lambda r: "running"}
        rows = [{"mod": "FakeFlow", "decision": "launch", "why": "owed"}]
        la = MD.form_repair_step("/nonexistent", {}, st, rows, ["FakeFlow"], NOW, True, fx)
        records = [(r.get("fp"), r.get("state")) for r in s.get("form_repairs", [])]
        check(la == ["FakeFlow"] and not calls and FF.open_repair(s) is None
              and records == [(FF.fingerprint(text), "wait")],
              "an-owed-pool-refusal-owes-no-repair (%s): launches %s, repair launches %d, records %s" % (
                  label, la, len(calls), records))


def t_a_pool_refused_cert_rerun_starts_again():
    key = MD.stale_key(CERT)
    for err in (POOL_FULL, POOL_GB, POOL_FLOOR):
        s = {"cert_rerun": {"key": key, "unit": "rm-cert-rerun-x", "at": NOW - 60, "failed": None, "tries": 1}}
        f = {"certificate": CERT, "cert_rerun_result": {"unit": "rm-cert-rerun-x", "ok": None, "published": None,
                                                         "key_after": None, "error": err}}
        row, put = {"mod": "FakeFlow"}, []
        got = MD.cert_rerun_decide({}, s, f, row, lambda d, w, need=None: put.append(d), NOW)
        st = {"mods": {"FakeFlow": s}}
        up = MD.cert_rerun_launch({}, st, row, NOW, {"cert_rerun": lambda m, k: (0, "STARTED rm-cert-rerun-y",
                                                                                "rm-cert-rerun-y")}) if got == "launch" else None
        check(got == "launch" and row.get("cert_rerun_key") == key and not s.get("form_repairs") and up
              and s["cert_rerun"].get("tries") == 1,
              "a-pool-refused-cert-rerun-starts-again: %s -> %s, owed %d, tries %s" % (
                  err[-40:], got, len(s.get("form_repairs") or []), s["cert_rerun"].get("tries")))


def t_a_raced_cert_rerun_publish_starts_again():
    """Pyrelands, 2026-11-22 4:19 PM PST: the rerun ran 17 deciders green, then its publish met a newer test_table.json
    on origin (a testq-blocks commit landed during its 449 s) and stopped on a conflict. The worker drops its own stamp
    commit (the clone has one owner and the table is derived) and the tick starts the rerun again, no try, no repair."""
    import shutil
    import types
    mod = "FakeFlow"
    rel = "design/concepts/%s/version/test_table.json" % mod
    conflict = ("REFUSED: replaying 45656f037753 onto origin/main stopped on a conflict in: %s. Your commit is intact "
                "on HEAD; this clone has one owner, so merge it by hand, then re-run ./publish" % rel)
    calls = []

    def runner(argv, cwd=None, **kw):
        calls.append(list(argv))
        if "certificate" in argv:
            return types.SimpleNamespace(returncode=0, stdout=json.dumps({"ok": True, "rows": [], "run": {}}), stderr="")
        if argv[:2] == ["git", "status"]:
            return types.SimpleNamespace(returncode=0, stdout=" M %s\n" % rel, stderr="")
        if argv[0] == "./publish":
            return types.SimpleNamespace(returncode=2, stdout="tree checks: 19 green\n" + conflict, stderr="")
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")
    d = tempfile.mkdtemp(prefix="rerunrace_")
    old = MD.rerun_dir
    try:
        MD.rerun_dir = lambda: d
        try:
            res = MD.cert_rerun_worker(mod, "k", "rm-cert-rerun-x", runner=runner, take=lambda item: (d, "made"),
                                       now=lambda: NOW)
        finally:
            MD.rerun_dir = old
        dropped = ["git", "reset", "--hard", "origin/main"] in calls
        check(res.get("race") and dropped and not res.get("published"),
              "a-raced-cert-rerun-publish-starts-again: the worker reads a race %s and drops its commit %s" % (
                  res.get("race"), dropped))
        # A conflict outside the table needs a hand merge, even when the table is also listed.
        table_conflict = conflict
        other_path = "src/RimMandrake/rimflow/cli.py"
        for paths in (other_path, rel + ", " + other_path):
            conflict = table_conflict.replace(rel, paths)
            calls.clear()
            MD.rerun_dir = lambda: d
            try:
                other = MD.cert_rerun_worker(mod, "k", "rm-cert-rerun-x", runner=runner, take=lambda item: (d, "made"),
                                             now=lambda: NOW)
            finally:
                MD.rerun_dir = old
            check(not other.get("race") and ["git", "reset", "--hard", "origin/main"] not in calls
                  and "publish exit" in str(other.get("error")),
                  "a-raced-cert-rerun-publish-starts-again: conflict in %s drops nothing (%s)" % (paths, other))
    finally:
        shutil.rmtree(d, ignore_errors=True)
    key = MD.stale_key(CERT)
    s = {"cert_rerun": {"key": key, "unit": "rm-cert-rerun-x", "at": NOW - 600, "failed": None, "tries": 1}}
    f = {"certificate": CERT, "cert_rerun_result": dict(res, key=key, unit="rm-cert-rerun-x")}
    row = {"mod": mod}
    got = MD.cert_rerun_decide({}, s, f, row, lambda dd, w, need=None: None, NOW)
    check(got == "launch" and not s.get("form_repairs") and row.get("cert_rerun_wait"),
          "a-raced-cert-rerun-publish-starts-again: the tick starts it again (%s), owes %d repair(s)" % (
              got, len(s.get("form_repairs") or [])))
    # a result written before the worker read races (no `race` field) is read by its conflict text on the table
    s = {"cert_rerun": {"key": key, "unit": "rm-cert-rerun-x", "at": NOW - 600, "failed": None, "tries": 1}}
    f = {"certificate": CERT, "cert_rerun_result": {"unit": "rm-cert-rerun-x", "ok": False, "published": None,
                                                     "error": "publish exit 2: tree checks green\n" + table_conflict}}
    row = {"mod": mod}
    got = MD.cert_rerun_decide({}, s, f, row, lambda dd, w, need=None: None, NOW)
    check(got == "launch" and not s.get("form_repairs"),
          "a-raced-cert-rerun-publish-starts-again: an older result's conflict text starts it again (%s)" % got)


WM_STRANDED = ("RuntimeError: reused /pool/clones/RIMMANDRAKE_RERUN_FAKEFLOW_CERTIFICATE.det but its ./sync failed (exit 1): "
               "REFUSED: local commit e1e8fac4078 maturation: FakeFlow certificate rerun on its build (dispatch, zero "
               "tokens) is NOT on origin/main (2 path(s) differ, e.g. design/concepts/FakeFlow/version/evidence/"
               "red_seen.json). Land it first (land.sh <sha> <paths>), then sync")


def t_a_stranded_stamp_commit_is_dropped_and_the_rerun_goes_on():
    """RIMMANDRAKE_REPAIR_WRECKEDMACHINES_FORM_REFUSAL_AT_THE_RUN_NINE (2026-12-12 08:36 PST): the WreckedMachines rerun's
    publish stopped on a conflict in BOTH derived files ("...red_seen.json, ...test_table.json"); the race reader took
    the first path with its comma, read no race, and left the stamp commit on the pool clone, so every later rerun's
    ./sync refused it ("local commit ... is NOT on origin/main") and the tick owed a form repair on each build. Now a
    conflict confined to the derived files is a race, a clone stranded by its own derived stamp commit is reset before
    it syncs, and the tick reads that old refusal as a cause the next worker heals."""
    import shutil
    import subprocess as SP
    import types
    mod = "FakeFlow"
    rel = "design/concepts/%s/version/test_table.json" % mod
    rel_red = "design/concepts/%s/version/evidence/red_seen.json" % mod
    # (a) a conflict in both derived files is a race: the stamp commit is dropped
    both = ("REFUSED: replaying e1e8fac40789 onto origin/main stopped on a conflict in: %s, %s. Your commit is intact "
            "on HEAD.\n" % (rel_red, rel))
    calls = []

    def runner(argv, cwd=None, **kw):
        calls.append(list(argv))
        if "certificate" in argv:
            return types.SimpleNamespace(returncode=0, stdout=json.dumps({"ok": True, "rows": [
                {"status": "REFUSED", "clause": "red_seen", "test": "t1"}], "run": {}}), stderr="")
        if "red-seen" in argv:
            return types.SimpleNamespace(returncode=0, stdout=json.dumps({"replayed": ["t1"]}), stderr="")
        if argv[:2] == ["git", "status"]:
            return types.SimpleNamespace(returncode=0, stdout=" M %s\n M %s\n" % (rel, rel_red), stderr="")
        if argv[0] == "./publish":
            return types.SimpleNamespace(returncode=2, stdout="tree checks: 4 green\n" + both, stderr="")
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")
    d = tempfile.mkdtemp(prefix="rerunstrand_")
    old = MD.rerun_dir
    try:
        MD.rerun_dir = lambda: d
        res = MD.cert_rerun_worker(mod, "k", "rm-cert-rerun-x", runner=runner, take=lambda item: (d, "made"),
                                   now=lambda: NOW)
        check(res.get("race") and ["git", "reset", "--hard", "origin/main"] in calls and not res.get("published"),
              "a-stranded-stamp-commit: a conflict in both derived files is a race, its commit dropped (%s)"
              % res.get("error"))
        # (b) a clone stranded by its own derived stamp commit is reset, then taken again; the rerun goes on
        repo = os.path.join(d, "clone")
        origin = os.path.join(d, "origin.git")
        g = lambda *a, cwd=repo: SP.run(["git", *a], cwd=cwd, capture_output=True, text=True, check=True)  # noqa: E731
        SP.run(["git", "init", "-q", "--bare", "-b", "main", origin], check=True)
        SP.run(["git", "clone", "-q", origin, repo], check=True, capture_output=True)
        g("config", "user.email", "t@t"); g("config", "user.name", "t")
        for pth in (rel, rel_red, "other.txt"):
            os.makedirs(os.path.dirname(os.path.join(repo, pth)) or repo, exist_ok=True)
            open(os.path.join(repo, pth), "w").write("base\n")
        g("add", "-A"); g("commit", "-qm", "base"); g("push", "-q", "origin", "HEAD:main"); g("fetch", "-q")
        base = g("rev-parse", "HEAD").stdout.strip()

        def strand(paths):
            g("reset", "-q", "--hard", base)
            for pth in paths:
                open(os.path.join(repo, pth), "w").write("stamp\n")
            g("commit", "-qam", "maturation: %s certificate rerun on its build (dispatch, zero tokens)" % mod)
        takes = []

        def take(item):
            takes.append(item)
            ahead = g("rev-list", "--count", "refs/remotes/origin/main..HEAD").stdout.strip()
            if ahead != "0":
                raise RuntimeError(WM_STRANDED.replace("RuntimeError: ", "").replace(
                    "/pool/clones/RIMMANDRAKE_RERUN_FAKEFLOW_CERTIFICATE.det", repo))
            return repo, "reused"

        def runner_b(argv, cwd=None, **kw):
            if argv[0] == "git":
                return SP.run(argv, cwd=cwd, capture_output=True, text=True)
            if "certificate" in argv:
                return types.SimpleNamespace(returncode=0, stdout=json.dumps({"ok": True, "rows": [], "run": {}}),
                                             stderr="")
            return types.SimpleNamespace(returncode=0, stdout="", stderr="")
        strand([rel, rel_red])
        res = MD.cert_rerun_worker(mod, "k", "rm-cert-rerun-x", runner=runner_b, take=take, now=lambda: NOW)
        check(len(takes) == 2 and res.get("ok") and not res.get("error") and res.get("healed")
              and g("rev-parse", "HEAD").stdout.strip() == base,
              "a-stranded-stamp-commit: the worker drops its own derived stamp commit and takes the clone again "
              "(takes %d, ok %s, error %s, healed %s)" % (len(takes), res.get("ok"), res.get("error"), res.get("healed")))
        # a stranded commit that touches any other file is kept, and the refusal stands
        takes.clear()
        strand([rel, "other.txt"])
        res = MD.cert_rerun_worker(mod, "k", "rm-cert-rerun-x", runner=runner_b, take=take, now=lambda: NOW)
        check(len(takes) == 1 and "is NOT on origin/main" in str(res.get("error"))
              and g("rev-parse", "HEAD").stdout.strip() != base,
              "a-stranded-stamp-commit: a stranded commit beyond the derived files is kept (%s)" % res.get("error"))
    finally:
        MD.rerun_dir = old
        shutil.rmtree(d, ignore_errors=True)
    # (c) the tick reads the old stranded refusal as a cause the next worker heals: it starts again, owes no repair
    key = MD.stale_key(CERT)
    for err, want in ((WM_STRANDED, "launch"),
                      (WM_STRANDED.replace("maturation: FakeFlow certificate rerun", "some hand commit"), "decided")):
        s = {"cert_rerun": {"key": key, "unit": "rm-cert-rerun-x", "at": NOW - 600, "failed": None, "tries": 1}}
        f = {"certificate": CERT, "cert_rerun_result": {"unit": "rm-cert-rerun-x", "ok": None, "published": None,
                                                         "error": err}}
        row = {"mod": mod}
        got = MD.cert_rerun_decide({}, s, f, row, lambda dd, w, need=None: None, NOW)
        check(got == want and bool(s.get("form_repairs")) == (want == "decided"),
              "a-stranded-stamp-commit: the tick reads %s -> %s (want %s), owes %d repair(s)" % (
                  "its own stranded stamp commit" if want == "launch" else "another stranded commit", got, want,
                  len(s.get("form_repairs") or [])))


def t_the_cert_rerun_writes_the_derived_testq_blocks():
    """RIMMANDRAKE_FIX_STAGE_SIX_CHECKS_SELFTEST_RED_ON_MAIN_PYRELANDS (2026-11-29): Pyrelands reached Stage 6 with 4
    takeable checks and no testq block, and selftest_stage6_checks went red on main; the fifth hand resync of a file a
    tool makes (e06bd5f6e5, 4f0fba6d6a, be36a0c846, a1b784d9b0). The rerun unit already publishes the table, so it
    applies the derived blocks after `certificate --run` and before it looks for a change to publish."""
    import shutil
    import types
    mod = "FakeFlow"
    rel = "design/concepts/%s/version/test_table.json" % mod
    calls = []
    apply_rc = [0]

    def runner(argv, cwd=None, **kw):
        calls.append(list(argv))
        if "certificate" in argv:
            return types.SimpleNamespace(returncode=0, stdout=json.dumps({"ok": True, "rows": [], "run": {}}), stderr="")
        if "apply" in argv:
            return types.SimpleNamespace(returncode=apply_rc[0], stdout="", stderr="boom" if apply_rc[0] == 1 else "")
        if argv[:2] == ["git", "status"]:
            return types.SimpleNamespace(returncode=0, stdout=" M %s\n" % rel, stderr="")
        if argv[0] == "./publish":
            return types.SimpleNamespace(returncode=0, stdout="PUBLISHED 0123abcd\n", stderr="")
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")
    d = tempfile.mkdtemp(prefix="rerunblocks_")
    old = MD.rerun_dir
    MD.rerun_dir = lambda: d
    try:
        runs = {}
        for rc in (0, 2, 1):
            calls.clear()
            apply_rc[0] = rc
            res = MD.cert_rerun_worker(mod, "k", "rm-cert-rerun-x", runner=runner, take=lambda item: (d, "made"),
                                       now=lambda: NOW)
            runs[rc] = (res, list(calls))
    finally:
        MD.rerun_dir = old
        shutil.rmtree(d, ignore_errors=True)
    res, seq = runs[0]
    cert = [i for i, a in enumerate(seq) if "certificate" in a]
    tq = [i for i, a in enumerate(seq) if any(str(x).endswith("testq_blocks.py") for x in a) and "apply" in a]
    st = [i for i, a in enumerate(seq) if a[:2] == ["git", "status"]]
    check(cert and tq and st and cert[0] < tq[0] < st[0] and seq[tq[0]][-1] == mod and res.get("published") == "0123abcd",
          "the-cert-rerun-writes-the-derived-testq-blocks: apply MOD after the certificate, before the publish look (%s)"
          % seq)
    check(not runs[2][0].get("testq_error") and runs[2][0].get("published") == "0123abcd",
          "the-cert-rerun-writes-the-derived-testq-blocks: exit 2 (before blind) is no error and the publish goes on")
    check("exit 1" in str(runs[1][0].get("testq_error")) and runs[1][0].get("published") == "0123abcd",
          "the-cert-rerun-writes-the-derived-testq-blocks: another exit is said in testq_error, the stamps still land "
          "(%s)" % runs[1][0].get("testq_error"))


def t_a_router_wait_on_the_card_look_is_a_wait():
    """The router found no host with room for the blind look (WreckedMachines, 2026-12-09): self-ending router causes
    (capacity, hold, ./pipe stop, held game) raise RouteWait and return WAIT_MARK (a wait, no repair). Router answers
    that never end by themselves (ROUTER_FAULT) raise non-RouteWait Refused and stay a fault of form."""
    import judge_beside as JB
    from unittest import mock
    waits = (
        ("capacity", "wait for a Claude host with room on its plan account"),
        ("hold", "FakeFlow is held: owner hold on biome mods"),
        ("pipe stop", "pipe off FakeFlow"),
        ("held game", "pinned game ArchBig is held by rm-driver-x"),
    )
    faults = (
        ("refused", "refused: stated model 'gpt-5' belongs to codex, not ordered provider claude"),
        ("unknown model", "unknown model 'nosuch' (not in effort.py); valid names: opus, sonnet"),
        ("blind boundary", "blind boundary: judge route cannot reuse a maker session"),
        ("pin conflict", "pinned game ArchBig runs on Archmagi, not pinned machine SteveDesktop"),
        ("unreadable order", "COULD NOT LOOK: the ticket's order is unreadable"),
    )

    def route_exc(why):
        try:
            JB.route_judge_look("FakeFlow", "blind_round", model="opus", binds=True,
                                router_fn=lambda req, w=why: {"provider": None, "why": w})
        except JB.Refused as exc:
            return exc
        return None

    wait_bad, fault_bad = [], []
    with mock.patch.object(MD.RC, "git_head", lambda root: "a" * 40), \
            mock.patch.object(JB, "built_or_refuse", lambda *a, **k: None):
        for name, why in waits:
            exc = route_exc(why)
            fx = {"router_binds": lambda: True, "router_route": lambda req, w=why: {"provider": None, "why": w}}
            rc, text, unit = MD.launch_card_look("/nonexistent", "FakeFlow", "opus", 1, 1000, NOW, router_fx=fx)
            if not (isinstance(exc, JB.RouteWait) and rc == 2 and unit is None and text.startswith(MD.M.WAIT_MARK)
                    and AUT.wait_refusal(text) and FF.fault_class(text) == "wait" and why in text):
                wait_bad.append((name, type(exc).__name__, rc, unit, FF.fault_class(text), text))
        for name, why in faults:
            exc = route_exc(why)
            fx = {"router_binds": lambda: True, "router_route": lambda req, w=why: {"provider": None, "why": w}}
            rc, text, unit = MD.launch_card_look("/nonexistent", "FakeFlow", "opus", 1, 1000, NOW, router_fx=fx)
            if not (isinstance(exc, JB.Refused) and not isinstance(exc, JB.RouteWait) and rc == 2 and unit is None
                    and not text.startswith(MD.M.WAIT_MARK) and not AUT.wait_refusal(text)
                    and FF.fault_class(text) == "form" and why in text):
                fault_bad.append((name, type(exc).__name__, rc, unit, FF.fault_class(text), text))
    check(not wait_bad, "a-router-wait-on-the-card-look-is-a-wait: self-ending causes raise RouteWait and return "
          "WAIT_MARK (%s)" % (wait_bad or "all 4 ok"))
    check(not fault_bad, "a-router-wait-on-the-card-look-is-a-wait: ROUTER_FAULT causes raise non-RouteWait Refused "
          "and stay form (%s)" % (fault_bad or "all 5 ok"))


def t_a_card_look_waits_for_the_push_of_its_commit():
    """Ignition 2026-12-07 08:52 PST: the tick launched its card look on d75dd3de3023, its own 'ledger: DISPATCHER notes'
    commit made 7 s before and not yet on origin/main. The look unit exited 2 at once ('look commit must be on
    origin/main in this clone'), wrote no record, and the tick read 'the automatic cycle ended and wrote no record':
    the visit's one cycle spent by a race. A HEAD that origin/main does not hold yet is a wait (WAIT_MARK, no try); a
    HEAD it holds starts the look."""
    import shutil
    import subprocess
    import judge_beside as JB
    from unittest import mock
    repo = tempfile.mkdtemp(prefix="cardlook_push_", dir=os.environ.get("TMPDIR") or None)
    try:
        _git(repo, "init", "-q", "-b", "main")
        with open(os.path.join(repo, "a.txt"), "w") as f:
            f.write("a\n")
        _git(repo, "add", "a.txt")
        _git(repo, "commit", "-q", "-m", "pushed")
        pushed = _git(repo, "rev-parse", "HEAD")
        _git(repo, "update-ref", "refs/remotes/origin/main", pushed)
        with open(os.path.join(repo, "a.txt"), "a") as f:
            f.write("ledger\n")
        _git(repo, "commit", "-q", "-am", "ledger: DISPATCHER notes (1)")
        local = _git(repo, "rev-parse", "HEAD")
        started = []

        def runner(argv, **kw):
            started.append(argv)
            return subprocess.CompletedProcess(argv, 0, "", "")

        with mock.patch.dict(os.environ, {"RM_CARDS_LOOK_STORE": os.path.join(repo, "look_store")}), \
                mock.patch.object(JB, "built_or_refuse", lambda *a, **k: None), \
                mock.patch.object(JB, "dry_room_or_refuse", lambda *a, **k: None):     # this test reads the push wait only
            rc1, text1, unit1 = MD.launch_card_look(repo, "ExplosiveKnockback", "opus", 1, 1000, NOW, runner=runner)
            n1 = len(started)
            _git(repo, "update-ref", "refs/remotes/origin/main", local)
            rc2, text2, unit2 = MD.launch_card_look(repo, "ExplosiveKnockback", "opus", 1, 1000, NOW, runner=runner)
        check(rc1 == 2 and unit1 is None and n1 == 0 and text1.startswith(MD.M.WAIT_MARK) and AUT.wait_refusal(text1)
              and FF.fault_class(text1) == "wait" and local[:12] in text1,
              "a-card-look-waits-for-the-push-of-its-commit: an unpushed HEAD starts no unit and returns WAIT_MARK "
              "(rc=%s, started=%s, class=%s, %s)" % (rc1, n1, FF.fault_class(text1), text1))
        check(rc2 == 0 and unit2 and unit2.endswith(local[:12]) and len(started) == 1,
              "a-card-look-waits-for-the-push-of-its-commit: once origin/main holds HEAD the look starts on it "
              "(rc=%s, unit=%s, started=%s, %s)" % (rc2, unit2, len(started), text2))
    finally:
        shutil.rmtree(repo, ignore_errors=True)


def t_cert_refusal_waits_for_repair_landing():
    """RIMMANDRAKE_REPAIR_WRECKEDMACHINES_FORM_REFUSAL_AT_THE_RUN_FOUR (2026-12-10 PST): WreckedMachines's form repair
    runs TWO and THREE ended done (`landing: True`) while the dispatch clone ran the older verified pointer. On the
    same tick `repair_sync` marked the repair done, `decide()` ran `cert_rerun_decide` before `form_repair_step` ->
    `landing_wait`, saw the certificate still stale under the old pointer code, called `FF.owe_repair`, booked a false
    'did not hold' system fault, and immediately owed and launched the next repair run without ever reaching
    `landing_wait`. Promise: `_tick` resolves pending form-repair landings before `decide()`; while the running code
    does not hold the tip (or cannot be read), `cert_rerun_decide` owes no repair and books no fault, and the row waits
    on `repairing:` with no `need` line; once the running code holds the tip, `landed_at` is set before `decide()`, so
    a refusal that genuinely persists on the fixed code books one 'did not hold' fault and starts the next repair."""
    import shutil
    from unittest.mock import patch
    import control as C

    mod = "FakeFlow"
    cert_rows = {"ok": False, "rows": [{"bar": "bar_a", "test": "T_A", "status": "REFUSED",
                                        "clause": "ran_on_this_build", "observed": "old build",
                                        "would_pass": "build b", "smallest_fix": "certificate FakeFlow --run"}]}
    key = MD.stale_key(cert_rows)
    why_cert = MD.JC.summary(cert_rows) + "; bar_a/T_A ran_on_this_build: old build"
    said = ("%s: blind cycle 1: waiting on its certificate, which refuses (%s); nothing goes in until "
            "`maturation.py certificate %s --to blind_challenge` exits 0. Smallest fix: "
            "certificate FakeFlow --run; the certificate rerun rm-cert-rerun-x left its own build stale "
            "(a decider that changes what it reads?); the step never reruns the same build" % (mod, why_cert, mod))
    base_state = {
        "mods": {
            mod: {
                "cert_rerun": {"key": "prior-key", "unit": "rm-cert-rerun-x", "at": NOW - 600,
                               "failed": None, "tries": 1},
                "form_repairs": [{
                    "fp": FF.fingerprint(said), "what": FF.what_of(said), "text": said,
                    "where": "%s certificate" % mod, "book": "cert_rerun", "key": key,
                    "at": NOW - 500, "state": "running", "unit": "rm-detached-repair-1",
                    "item": "RIMMANDRAKE_REPAIR_FAKEFLOW_FORM_REFUSAL_AT_THE_RUN_TWO", "seen": 1,
                }],
            }
        }
    }
    fact_refusing = {
        mod: {
            "mod": mod, "stage": "blind_challenge", "version": "0.1.0", "cycle": 1, "visit_first": 1,
            "owed": "cycle", "live_units": [], "exit": {}, "certificate": cert_rows,
            "cert_rerun_result": {"unit": "rm-cert-rerun-x", "ok": False, "published": "1111aaaa",
                                  "key_after": key, "error": None},
        }
    }
    fact_ok = {
        mod: {
            "mod": mod, "stage": "blind_challenge", "version": "0.1.0", "cycle": 1, "visit_first": 1,
            "owed": "cycle", "live_units": [], "exit": {}, "certificate": {"ok": True, "rows": []},
            "cert_rerun_result": {"unit": "rm-cert-rerun-x", "ok": False, "published": "1111aaaa",
                                  "key_after": key, "error": None},
        }
    }
    d = tempfile.mkdtemp(prefix="cert_landing_wait_")
    try:
        def run_case(st_case, facts_seq, landings_seq):
            repair_calls = []
            landing_calls = []
            idx = [0]

            def rl(root, cfg, m, recs, kind="form", item=None):
                repair_calls.append((m, kind, len(recs)))
                return True, "DETACHED rm-detached-repair-%d" % (len(repair_calls) + 1), \
                    "rm-detached-repair-%d" % (len(repair_calls) + 1)

            def landing_fn(rec):
                landing_calls.append(dict(rec))
                return landings_seq[idx[0]]

            cfg = {"enabled": True, "advancing": [mod], "cap_tokens": 1000000}
            rds = []
            with (patch.object(MD, "sdir", return_value=d),
                  patch.object(MD, "read_state", return_value=st_case),
                  patch.object(MD.OH, "load", side_effect=dict),
                  patch.object(C, "heartbeat", return_value=None),
                  patch.object(C, "queue_apply", side_effect=list),
                  patch.object(MD.PC, "state", return_value={}),
                  patch.object(MD.PC, "off", return_value=None),
                  patch.object(MD, "execute", return_value=[])):
                for step_i, facts_i in enumerate(facts_seq):
                    idx[0] = step_i
                    fx = {
                        "autonomy": False,
                        "facts": lambda f=facts_i: f,
                        "record": lambda u: {"status": "finished"},
                        "live": lambda rec: "running",
                        "repair_launch": rl,
                        "repair_landed": landing_fn,
                        "account": lambda: (True, "test"),
                        "releases": lambda: ([], 0),
                        "pause": lambda now: {},
                        "pins": dict,
                        "known": set,
                        "code": lambda: "code1",
                        "convergence": lambda root, rd: None,
                        "clone": lambda: (0, 0),
                        "clone_head": lambda: "a" * 40,
                        "sync_clone": lambda: "sync: IN SYNC",
                    }
                    rds.append(MD.tick(d, cfg, True, fx=fx, now=NOW + step_i * 60))
            return rds, repair_calls, landing_calls

        # Case 1: repair ended, pointer behind (False), then unreadable (None), then fixed code holds tip (True) and
        # certificate now passes -> 0 faults, 0 second repairs, 1 landing call per behind/unreadable/caught-up tick.
        st1 = json.loads(json.dumps(base_state))
        rds1, calls1, lcalls1 = run_case(
            st1,
            [fact_refusing, fact_refusing, fact_ok],
            [(False, "the code this tick runs (b8c434fe053d) does not hold a93a2e5afb64"),
             (None, "could not look: git merge-base: boom"),
             (True, "the code this tick runs (a93a2e5afb64) holds a93a2e5afb64")],
        )
        s1 = st1["mods"][mod]
        r_behind, r_unreadable, r_ok = (rd["mods"][mod] for rd in rds1)
        check(len(s1["form_repairs"]) == 1 and s1["form_repairs"][0].get("state") == "done"
              and s1["form_repairs"][0].get("landed_at") == NOW + 120
              and RV.faults(s1) == 0 and not calls1 and len(lcalls1) == 3,
              "cert-refusal-waits-for-repair-landing: behind and unreadable wait without booking 'did not hold' or "
              "launching a second repair (repairs=%d, faults=%d, calls=%d, landing_calls=%d, landed_at=%s)" % (
                  len(s1["form_repairs"]), RV.faults(s1), len(calls1), len(lcalls1),
                  s1["form_repairs"][0].get("landed_at")))
        check(r_behind.get("decision") == "repairing" and "b8c434fe053d" in str(r_behind.get("why"))
              and not r_behind.get("need") and r_unreadable.get("decision") == "repairing"
              and "could not look" in str(r_unreadable.get("why")) and not r_unreadable.get("need")
              and r_ok.get("decision") != "repairing",
              "cert-refusal-waits-for-repair-landing: rows read repairing with reason and no need while waiting, "
              "then resume once fixed code holds tip (%s, %s, %s; needs=%r,%r)" % (
                  r_behind.get("decision"), r_unreadable.get("decision"), r_ok.get("decision"),
                  r_behind.get("need"), r_unreadable.get("need")))

        # Case 2 (stays green): once the running code DOES hold the tip (True), a certificate refusal that genuinely
        # persists on the fixed code still books 1 'did not hold' fault and starts the next repair run.
        st2 = json.loads(json.dumps(base_state))
        rds2, calls2, _ = run_case(
            st2,
            [fact_refusing, fact_refusing],
            [(False, "the code this tick runs (b8c434fe053d) does not hold a93a2e5afb64"),
             (True, "the code this tick runs (a93a2e5afb64) holds a93a2e5afb64")],
        )
        s2 = st2["mods"][mod]
        causes2 = [f.get("cause") for f in s2.get("system_faults") or []]
        check(RV.faults(s2) == 1 and causes2 and "did not hold" in causes2[-1]
              and len(s2["form_repairs"]) == 2 and s2["form_repairs"][0].get("landed_at") == NOW + 60
              and s2["form_repairs"][1].get("state") == "running" and len(calls2) == 1,
              "cert-refusal-waits-for-repair-landing: a refusal that still fails once the fixed code lands books one "
              "'did not hold' fault and starts one new repair (faults=%d, repairs=%s, calls=%d)" % (
                  RV.faults(s2), [x.get("state") for x in s2["form_repairs"]], len(calls2)))
    finally:
        shutil.rmtree(d, ignore_errors=True)


DS_REFUSED = ("filed RIMMANDRAKE_DRIVE_DIRECTSUN_IN_GAME_ACCEPTANCE_VISIT_TWO; publish: pushed; REFUSED: live account steven "
              "is not the picked account system | whole output (2 lines): /mnt/d/ClaudeWork/rimmandrake/fulltext/a1.txt")
EK_REFUSED = ("filed RIMMANDRAKE_DRIVE_EXPLOSIVEKNOCKBACK_IN_GAME_VISIT_TWO_RUN_THREE; publish: pushed; REFUSED: live account "
              "steven is not the picked account system | whole output (2 lines): /mnt/d/ClaudeWork/rimmandrake/fulltext/b2.txt")


def t_another_mods_repair_of_the_same_refusal_is_shared():
    """RIMMANDRAKE_REPAIR_EXPLOSIVEKNOCKBACK_FORM_REFUSAL_AT_RUN_THREE (2026-12-12 4:07 AM PST): DirectSun's repair run
    of "live account steven is not the picked account system" had ended and its fix (cab58ca07b) waited for the verified
    pointer; ExplosiveKnockback's in-game launch met the same refusal 18 minutes later on the same old code, and the tick
    started a second Opus repair run for a fault already fixed. Promise: a new refusal whose text from REFUSED on is the
    same as another mod's repair that is running, or ended and not yet in the code the tick runs, follows that repair
    (no new repair run; the mod waits on its landing). A repair already in the running code, or another refusal, owes
    the mod its own repair."""
    def state(ds_rec):
        return {"mods": {"DirectSun": {"form_repairs": [ds_rec]}, "ExplosiveKnockback": {}}}

    def ds(**kw):
        return dict({"fp": FF.fingerprint(DS_REFUSED), "what": FF.what_of(DS_REFUSED), "text": DS_REFUSED,
                     "unit": "rm-detached-repair-ds", "at": NOW - 1200, "seen": 1}, **kw)

    def refuse(st, text=EK_REFUSED):
        rows = [{"mod": "ExplosiveKnockback", "stage": "in_game", "decision": "launch_failed", "why": text}]
        MD.form_repair_rows(st, rows, NOW)
        return rows[0], st["mods"]["ExplosiveKnockback"]["form_repairs"][-1]

    def tick(st, landed):
        calls = []
        fx = {"repair_launch": lambda *a, **k: calls.append(a) or (True, "DETACHED rm-x", "rm-x"),
              "record": lambda u: {"status": "running"}, "live": lambda rec: "running"}
        rows = [{"mod": "ExplosiveKnockback", "decision": "launch", "why": "visit owed"}]
        try:
            la = MD.form_repair_step("/nonexistent", {}, st, rows, ["ExplosiveKnockback"], NOW + 60, True, fx,
                                     landing=lambda rec: landed)
        except TypeError:
            la = MD.form_repair_step("/nonexistent", {}, st, rows, ["ExplosiveKnockback"], NOW + 60, True, fx)
        return la, rows[0], calls

    # DirectSun's repair ended, its fix not yet in the code the tick runs
    st = state(ds(state="done", ended_at=NOW - 600, landing=True, tip="cab58ca07b"))
    row, rec = refuse(st)
    la, r2, calls = tick(st, (False, "the code this tick runs (42d96837c0) does not hold cab58ca07b"))
    check(rec.get("state") == "done" and rec.get("landing") and rec.get("unit") == "rm-detached-repair-ds"
          and rec.get("tip") == "cab58ca07b" and rec.get("shared_from") == "DirectSun" and "DirectSun" in str(row.get("why"))
          and la == [] and r2.get("decision") == "repairing" and not calls,
          "another-mods-repair-of-the-same-refusal-is-shared: an ended repair waiting to land is followed, no repair run "
          "(record %s, row %s, next tick %s %s, repair runs %d)" % (
              {k: rec.get(k) for k in ("state", "unit", "tip", "shared_from")}, str(row.get("why"))[:90], la,
              r2.get("decision"), len(calls)))
    la, r3, calls = tick(st, (True, "the code holds it"))
    check(la == ["ExplosiveKnockback"] and not calls,
          "another-mods-repair-of-the-same-refusal-is-shared: once the code holds the shared fix the mod acts (%s, %d)" % (
              la, len(calls)))

    # DirectSun's repair run still live: ExplosiveKnockback's record follows the same unit and both end together
    st = state(ds(state="running"))
    row, rec = refuse(st)
    la, r2, calls = tick(st, (False, "x"))
    check(rec.get("state") == "running" and rec.get("unit") == "rm-detached-repair-ds" and la == [] and not calls
          and "rm-detached-repair-ds" in str(r2.get("why")),
          "another-mods-repair-of-the-same-refusal-is-shared: a live repair run of the same refusal is followed "
          "(record %s, next tick %s, repair runs %d)" % ({k: rec.get(k) for k in ("state", "unit")}, la, len(calls)))
    MD.repair_sync(st, NOW + 120, {"record": lambda u: {"status": "finished"}, "live": lambda r: "running"})
    ds_end = st["mods"]["DirectSun"]["form_repairs"][-1]
    check(ds_end.get("state") == "done" and ds_end.get("landing")
          and rec.get("state") == "done" and rec.get("landing"),
          "another-mods-repair-of-the-same-refusal-is-shared: a shared running repair ends both records together "
          "(DirectSun=%s, ExplosiveKnockback=%s)" % (ds_end.get("state"), rec.get("state")))

    # matching slices from the last REFUSED (an earlier REFUSED prefix differs between mods)
    st = state(ds(state="done", ended_at=NOW - 600, landing=True, tip="cab58ca07b",
                  text="REFUSED earlier wrapper for DirectSun; " + DS_REFUSED))
    row, rec = refuse(st)
    check(rec.get("state") == "done" and rec.get("shared_from") == "DirectSun",
          "another-mods-repair-of-the-same-refusal-is-shared: text matches from its last REFUSED (%s, %s)" % (
              rec.get("state"), rec.get("shared_from")))

    # a text with no REFUSED is never matched across mods
    st = state(ds(state="done", ended_at=NOW - 600, landing=True, tip="cab58ca07b",
                  fp=FF.fingerprint(LOCK_FILE), what=FF.what_of(LOCK_FILE), text=LOCK_FILE))
    row, rec = refuse(st, LOCK_FILE)
    check(FF.core(LOCK_FILE) is None and rec.get("state") == "owed" and not rec.get("shared_from"),
          "another-mods-repair-of-the-same-refusal-is-shared: a text with no REFUSED is never matched across mods "
          "(core=%r, state=%s, shared_from=%r)" % (FF.core(LOCK_FILE), rec.get("state"), rec.get("shared_from")))

    # already in the running code: the fix did not cover this mod, it owes its own repair
    st = state(ds(state="done", ended_at=NOW - 600, landing=True, tip="cab58ca07b", landed_at=NOW - 300))
    row, rec = refuse(st)
    check(rec.get("state") == "owed" and not rec.get("shared_from"),
          "another-mods-repair-of-the-same-refusal-is-shared: a repair already in the running code is not followed (%s)"
          % rec.get("state"))

    # another refusal owes its own repair
    st = state(ds(state="done", ended_at=NOW - 600, landing=True, tip="cab58ca07b"))
    row, rec = refuse(st, EK_REFUSED.replace("live account steven is not the picked account system",
                                             "pinned game ArchBig runs on Archmagi, not pinned machine SteveDesktop"))
    check(rec.get("state") == "owed" and not rec.get("shared_from"),
          "another-mods-repair-of-the-same-refusal-is-shared: another refusal owes its own repair (%s)" % rec.get("state"))


    # Free text never shares a repair, even when both mods received identical output.
    plain = "LAUNCH FAILED rm-detached-x: systemd-run exited 1"
    st = state(ds(state="running", text=plain, fp=FF.fingerprint(plain), what=FF.what_of(plain)))
    row, rec = refuse(st, plain)
    check(rec.get("state") == "owed" and not rec.get("shared_from"),
          "another-mods-repair-of-the-same-refusal-is-shared: identical text without REFUSED owes its own repair (%s)"
          % rec.get("state"))

    # Earlier REFUSED clauses can differ. Only the final refusal identifies the shared repair.
    ds_nested = "REFUSED: DirectSun preflight; " + DS_REFUSED
    ek_nested = "REFUSED: ExplosiveKnockback launch wrapper; " + EK_REFUSED
    st = state(ds(state="running", text=ds_nested, fp=FF.fingerprint(ds_nested), what=FF.what_of(ds_nested)))
    row, rec = refuse(st, ek_nested)
    check(rec.get("state") == "running" and rec.get("shared_from") == "DirectSun"
          and rec.get("unit") == "rm-detached-repair-ds",
          "another-mods-repair-of-the-same-refusal-is-shared: same final REFUSED clause follows DirectSun (%s, %s)"
          % (rec.get("state"), rec.get("shared_from")))


def main():
    for t in (t_form_note_repairs_and_continues, t_form_refusal_names_its_repair, t_every_brief_carries_the_repair_line,
              t_a_launch_that_never_started_is_form, t_a_repair_launch_refused_names_the_conductor,
              t_the_launch_refusals_count_no_fault, t_a_dead_run_still_counts_one,
              t_form_refusal_is_repaired_not_resent, t_a_repair_that_did_not_hold_counts_once,
              t_a_repair_acts_again_on_its_fixed_code, t_the_tick_reads_the_code_it_runs,
              t_the_repair_tip_is_a_commit_origin_holds,
              t_a_killed_repair_run_is_no_repair, t_the_trip_starts_a_repair, t_a_tick_with_stand_ins_launches_nothing_real,
              t_a_refused_repair_launch_reuses_its_filed_item, t_repairing_is_a_named_wait_never_paused,
              t_a_pool_refusal_is_a_wait, t_a_pool_refused_repair_launch_spends_no_try,
              t_an_owed_pool_refusal_owes_no_repair, t_a_pool_refused_cert_rerun_starts_again,
              t_a_raced_cert_rerun_publish_starts_again, t_a_stranded_stamp_commit_is_dropped_and_the_rerun_goes_on,
              t_the_cert_rerun_writes_the_derived_testq_blocks,
              t_a_router_wait_on_the_card_look_is_a_wait, t_a_card_look_waits_for_the_push_of_its_commit,
              t_cert_refusal_waits_for_repair_landing, t_another_mods_repair_of_the_same_refusal_is_shared):
        try:
            t()
        except Exception as e:      # noqa: BLE001  one test's crash is that test's FAIL
            check(False, "%s crashed: %s: %s" % (t.__name__, type(e).__name__, e))
    print("%d failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
