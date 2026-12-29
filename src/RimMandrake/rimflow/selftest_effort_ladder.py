#!/usr/bin/env python3
"""selftest_effort_ladder: each promise of design/specs/2026-11-25-effort-ladder/boundary.md
(RIMMANDRAKE_PASS_EFFORT_ON_EVERY_LAUNCH_STEVEDESKTOP_RAN_MEDIUM; RIMMANDRAKE_ENACT_FABLE_EFFORT_LOW_BY_DEFAULT_RAISES_ITSELF).
Owner by card 2026-11-25: "No medium anywhere"; "Effort up, then model up"; a Fable run on stuck work: "High". Owner
2026-12-03 1:57 PM PST: Fable 5.2 "to Low for routine work, with the ability to escalate itself to Med or High"; the
Messenger window "to low". Opus and Sonnet keep the floor of high.

Hermetic for the ladder (a temp run-record dir, a temp Conductor log, a fake launch, fake gates and a fake projects
dir); the tree check reads this repo as ./publish does.
"""
import json
import os
import re
import runpy
import stat
import subprocess
import sys
import tempfile
from contextlib import chdir
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(HERE, "..", "Utils")
TMP = tempfile.mkdtemp(prefix="selftest_effort_ladder_")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "state")
os.environ["RM_CONDUCTOR_LOG"] = os.path.join(TMP, "conductor.md")
# the account gate reads this machine's live notice otherwise: on a following machine (SteveDesktop) an old notice refused
# every launch of the test (2026-11-25); a test names its own notice folder, which holds none
os.environ["RM_SWITCH_PLAN_DIR"] = os.path.join(TMP, "switching_plan")
os.environ.setdefault("RM_UNDER_SELFTEST", "1")
sys.path.insert(0, HERE)
sys.path.insert(1, UTILS)
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "state")   # this test's own state folder, as before
import effort as EF  # noqa: E402
import launch_permissions as LP  # noqa: E402
import detached_helper as DH  # noqa: E402
import left_open_continue as LOC  # noqa: E402
import time_budget  # noqa: E402  the one hang-guard class (Utils/time_budget.py)

BAD = []
T0 = 1_800_000_000.0
STATE = os.environ["RM_DISPATCHER_STATE"]
LOG = os.environ["RM_CONDUCTOR_LOG"]
PROJECTS = os.path.join(TMP, "projects")
SID = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"


def check(name, ok, got=""):
    print("%s %s%s" % ("PASS" if ok else "FAIL", name, "" if ok else "  got: %s" % (str(got)[:600],)))
    if not ok:
        BAD.append(name)


def raises(f):
    try:
        f()
    except EF.UnderFloor:
        return True
    return False


# ---------------------------------------------------------------- Part 1: the table and the reader
def t_one_table_fable_low_others_high():
    check("Fable reads low; Opus, Sonnet and the default read high (owner 2026-12-03 1:57 PM PST)",
          [EF.level(m) for m in ("sonnet", "opus", "claude-fable-5-2", "fable", None)]
          == ["high", "high", "low", "low", "high"], [EF.level(m) for m in ("sonnet", "opus", "claude-fable-5-2", "fable", None)])
    check("the table names every tier and a default, each at or over its model's floor",
          {"default", "sonnet", "opus", "fable"} <= set(EF.EFFORT) and not EF.check_table())
    check("a table with medium for Opus is refused by name", any("medium" in x for x in EF.check_table({"default": "high",
                                                                                                    "opus": "medium"})))
    for tier in ("opus", "sonnet", "default"):
        faults = EF.check_table(floors=dict(EF.FLOORS, **{tier: "medium"}))
        check("a floor below high is refused for %s" % tier,
              any(fault.startswith(tier + ":") and "floor" in fault for fault in faults), faults)
    check("a call at medium or low for Opus, Sonnet or no tier is refused",
          raises(lambda: EF.effort_args("opus", "medium")) and raises(lambda: EF.level("sonnet", "low"))
          and raises(lambda: EF.level(None, "low")) and raises(lambda: EF.level(None, "turbo")))
    check("a call at low or medium for Fable is taken", EF.level("claude-fable-5-2", "low") == "low"
          and EF.level("fable", "medium") == "medium")
    check("the argv words", EF.effort_args("opus") == ["--effort", "high"] and EF.effort_args("x", "xhigh") ==
          ["--effort", "xhigh"] and EF.effort_args("claude-fable-5-2") == ["--effort", "low"])
    outs = []
    for m in ("sonnet", "claude-fable-5-2"):
        r = subprocess.run([sys.executable, os.path.join(HERE, "effort.py"), "level", "--model", m],
                           capture_output=True, text=True, timeout=time_budget.CALL_S)
        outs.append((r.returncode, r.stdout.strip()))
    check("the shell's door prints the level", outs == [(0, "high"), (0, "low")], outs)
    check("the ladder's steps: high -> xhigh -> none; sonnet -> opus -> Fable 5.2 by its full name -> none",
          (EF.up("high"), EF.up("xhigh"), EF.model_up("sonnet"), EF.model_up("opus"), EF.model_up("claude-fable-5-2"))
          == ("xhigh", None, "opus", "claude-fable-5-2", None))


def t_the_messenger_window_is_low():
    try:
        got = (EF.level("sonnet", window="messenger"), EF.effort_args("sonnet", window="messenger"))
    except Exception as e:      # noqa: BLE001  the parent has no window argument: red, not a crash
        got = repr(e)
    check("the Messenger window reads low, a named exception under the Sonnet floor",
          got == ("low", ["--effort", "low"]), got)
    try:
        EF.level("sonnet", window="nowhere")
        bad = "taken"
    except EF.UnderFloor as e:
        bad = str(e)
    except Exception as e:      # noqa: BLE001
        bad = repr(e)
    check("a window that the table does not name is refused by name", "nowhere" in bad and bad != "taken", bad)
    r = subprocess.run([sys.executable, os.path.join(HERE, "effort.py"), "level", "--model", "sonnet", "--window",
                        "messenger"], capture_output=True, text=True, timeout=time_budget.CALL_S)
    check("the shell's door takes --window", (r.returncode, r.stdout.strip()) == (0, "low"), (r.returncode, r.stdout,
                                                                                           r.stderr[-300:]))


def t_the_conductor_window_is_medium():
    """The owner, 2026-12-05: the Conductor window's default effort is medium. The tile line and the in-tile relaunch
    both read it from WINDOWS, so a restart cannot drop the window back to Fable's low."""
    try:
        got = (EF.level("fable", window="bench"), EF.effort_args("claude-fable-5-2", window="conductor"))
    except Exception as e:      # noqa: BLE001  the parent's table has no such window: red, not a crash
        got = repr(e)
    check("the Conductor window reads medium under both of its names (the seat BENCH, the role Conductor)",
          got == ("medium", ["--effort", "medium"]), got)
    check("a Fable helper with no window still starts at low", EF.level("claude-fable-5-2") == "low")
    try:
        hard = EF.level("fable", hard=True, window="conductor")
    except Exception as e:      # noqa: BLE001
        hard = repr(e)
    check("a hard launch in the Conductor window starts at high", hard == "high", hard)


def t_a_hard_fable_run_starts_high():
    try:
        got = [EF.level(m, hard=True) for m in ("claude-fable-5-2", "opus", "sonnet")]
    except Exception as e:      # noqa: BLE001
        got = repr(e)
    check("a hard run reads at least high on every model", got == ["high", "high", "high"], got)
    check("a hard Fable run floors a valid explicit effort at high",
          EF.level("claude-fable-5-2", "medium", hard=True) == "high")
    r = subprocess.run([sys.executable, os.path.join(HERE, "effort.py"), "level", "--model", "claude-fable-5-2",
                        "--hard", "--window", "messenger"], capture_output=True, text=True, timeout=time_budget.CALL_S)
    check("a hard launch in the Messenger window starts at high",
          (r.returncode, r.stdout.strip()) == (0, "high"), (r.returncode, r.stdout, r.stderr))
    rec = {"clone": TMP, "unit": "rm-detached-x", "seat": "BENCH", "item": "X", "model": "claude-fable-5-2",
           "max_s": None, "budget_usd": 0.0, "out": "/dev/null", "err": "/dev/null", "state": STATE}
    try:
        plain, pilot = DH.effort_of(rec), DH.effort_of(dict(rec, env={DH.AGENT_ENV: "rm-testpilot"}))
    except Exception as e:      # noqa: BLE001
        plain, pilot = repr(e), None
    check("a Fable run with no hard mark states low; a Test Pilot sitting states high", (plain, pilot) == ("low", "high"),
          (plain, pilot))


def t_the_window_launch_lines_state_their_level():
    import install_wt_seat_profiles as W
    import seat_restart as SR
    import dispatcher as DP

    def eff(words):
        words = list(words)
        return words[words.index("--effort") + 1] if "--effort" in words else None
    try:
        tiles = {s: eff(W.launch_line(s).split()) for s in ("BENCH", "MESSENGER", "HESTIA")}
    except Exception as e:      # noqa: BLE001  the parent has no launch_line: red, not a crash
        tiles = repr(e)
    check("the tile lines: Conductor medium, Messenger low, an Opus tile high",
          tiles == {"BENCH": "medium", "MESSENGER": "low", "HESTIA": "high"}, tiles)
    cfg = {"session_name": "CONDUCTOR", "clone": TMP, "model": "fable", "kind": "conductor"}
    with patch.object(SR, "hard_stop_reason", lambda: None):
        argv = SR.relaunch_argv("BENCH", cfg)
    check("the Conductor's in-tile relaunch carries --effort medium", eff(argv) == "medium", argv)
    seen = []
    DP.recover({"clone": TMP, "seat": "BENCH", "session_name": "CONDUCTOR", "model": "claude-fable-5-2"}, SID, "wake",
               runner=lambda argv, **k: seen.append(argv) or subprocess.CompletedProcess(argv, 0, "", ""))
    check("the Dispatcher's recovery of the Conductor window carries --effort medium",
          seen and eff(seen[0]) == "medium", seen)
    seen.clear()
    DP.recover({"clone": TMP, "seat": "Y", "session_name": "Y", "model": "claude-fable-5-2"}, SID, "wake",
               runner=lambda argv, **k: seen.append(argv) or subprocess.CompletedProcess(argv, 0, "", ""))
    check("the Dispatcher's recovery of any other Fable window carries --effort low",
          seen and eff(seen[0]) == "low", seen)
    seen.clear()
    DP.recover({"clone": TMP, "seat": "X", "session_name": "X", "model": "opus"}, SID, "wake",
               runner=lambda argv, **k: seen.append(argv) or subprocess.CompletedProcess(argv, 0, "", ""))
    check("the Dispatcher's recovery of an Opus window carries --effort high", seen and eff(seen[0]) == "high", seen)


SKILLS = os.path.join(LP.ROOT, "skills")


def t_the_effort_skills_set_their_level():
    for lvl in ("high", "medium", "low"):
        name = "effort-" + lvl
        path = os.path.join(SKILLS, name, "SKILL.md")
        try:
            with open(path, encoding="utf-8") as f:
                text = f.read()
        except OSError as e:
            check("%s exists" % name, False, e)
            continue
        fm = text.split("---", 2)[1] if text.startswith("---") else ""
        m = re.search(r"^effort:\s*(\S+)\s*$", fm, re.M)
        check("%s sets effort: %s in its frontmatter" % (name, lvl), bool(m) and m.group(1) == lvl, fm)
        check("%s names its use: Fable 5.2 runs only" % name, "Fable 5.2" in fm and "only" in fm, fm)
        link = os.path.join(LP.ROOT, ".claude", "skills", name, "SKILL.md")
        check("%s is linked in .claude/skills" % name, os.path.isfile(link), link)


def pyv(src):
    return [v for _l, v in LP.Py(src, "x.py").effort_sites()]


def shv(src):
    return [v for _l, v in LP.shell_effort_sites(src)]


E, NE = "EFFORT", "NO EFFORT"


ROWS = []


def t_the_detached_record_keeps_effort():
    rec = {"clone": TMP, "unit": "rm-detached-x", "seat": "BENCH", "item": "X", "model": "opus", "max_s": None,
           "budget_usd": 0.0, "out": "/dev/null", "err": "/dev/null", "state": STATE}
    argv = DH.launch_argv(dict(rec, effort="xhigh"), "go", "/bin/true")
    check("the run's command carries the record's effort", "--effort xhigh" in " ".join(argv), argv)
    check("a record with no effort takes the table's", "--effort high" in " ".join(DH.launch_argv(rec, "go", "/bin/true"))
          and DH.effort_of(rec) == "high" and DH.effort_of(dict(rec, model="claude-fable-5-2")) == "low")
    got = []
    real = DH.launch
    DH.launch = lambda *a, **k: (got.append(k) or (0, "DETACHED rm-detached-fake"))
    try:
        from contextlib import redirect_stdout
        import io
        with redirect_stdout(io.StringIO()):
            rc_ok = DH.main(["launch", "--seat", "BENCH", "--item", "X", "--brief", "b", "--budget-usd", "0",
                             "--effort", "xhigh"])
        with redirect_stdout(io.StringIO()) as o:
            rc_bad = DH.main(["launch", "--seat", "BENCH", "--item", "X", "--brief", "b", "--budget-usd", "0",
                              "--effort", "medium"])
    finally:
        DH.launch = real
    check("launch --effort xhigh reaches the record", rc_ok == 0 and got and (got[0].get("extra") or {}).get("effort")
          == "xhigh", got)
    check("launch --effort medium is refused before anything starts", rc_bad == 2 and len(got) == 1
          and "floor" in o.getvalue(), (rc_bad, o.getvalue()))


def t_the_one_launcher_adds_a_forgotten_effort():
    with tempfile.TemporaryDirectory() as d:
        for n, body in (("claude", '#!/bin/sh\nprintf "%s\\n" "$@"\n'), ("systemd-run", "#!/bin/sh\nexit 1\n"),
                        ("systemctl", "#!/bin/sh\nexit 0\n"), ("sleep", "#!/bin/sh\nexit 0\n")):
            with open(os.path.join(d, n), "w") as f:
                f.write(body)
            os.chmod(os.path.join(d, n), stat.S_IRWXU)

        def bounded(*a):
            r = subprocess.run(["bash", os.path.join(UTILS, "claude_bounded.sh"), *a], capture_output=True, text=True,
                               timeout=time_budget.CALL_S, stdin=subprocess.DEVNULL,
                               env=dict(os.environ, PATH=d + ":" + os.environ["PATH"], HOME=d, SEAT_TMP_ROOT=d + "/t",
                                        XDG_CONFIG_HOME=d + "/c"))
            check("claude_bounded forwards %r successfully" % (a,), r.returncode == 0, (r.returncode, r.stderr))
            return r.stdout.splitlines()
        a = bounded("-p", "go now")
        check("claude_bounded adds the table's effort when the caller gave none", a[-4:] == ["--effort", "high", "-p", "go now"]
              or ("--effort" in a and a[a.index("--effort") + 1] == "high"), a)
        b = bounded("-p", "x", "--effort", "xhigh")
        check("claude_bounded leaves the caller's effort alone", b.count("--effort") == 1 and "xhigh" in b, b)
        c = bounded("-p", "x", "--effort=xhigh")
        check("the --effort=L form counts as given", "--effort" not in c and "--effort=xhigh" in c, c)
        for args in (("auth", "status"), ("remote-control", "--name", "S"), ("-p", "/usage"), ("update",)):
            got = bounded(*args)
            expected = list(args)
            if args[0] == "remote-control":
                expected[1:1] = ["--permission-mode", "bypassPermissions"]
            elif args[0] == "-p":
                expected.insert(0, "--dangerously-skip-permissions")
            check("claude_bounded forwards %s without effort" % " ".join(args), got == expected, got)


# ---------------------------------------------------------------- Part 2: the ladder
LAUNCHES = []
N = [0]


def fake_launch(seat, item, brief, model, max_s, budget, **kw):
    LAUNCHES.append({"seat": seat, "item": item, "brief": brief, "model": model, **kw})
    unit = "rm-detached-bench-ladder-%d" % len(LAUNCHES)
    rec = {"unit": unit, "seat": seat, "item": item, "model": model, "at": kw.get("now") or T0, "state": STATE,
           "status": "running", "budget_usd": budget}
    rec.update(kw.get("extra") or {})
    DH.write_record(rec)
    return 0, "DETACHED %s\n  item %s" % (unit, item)


def gates():
    # landed: no work commit, so only the ladder carries a continuation on (left_open_continue.landed)
    return {"paused": lambda m: None, "held": lambda m: None, "voided": lambda u: False, "blocked": lambda s: None,
            "landed": lambda rec, now: (0, "test: no work commit landed", [])}


def plant_session(context=60000):
    d = os.path.join(PROJECTS, "-old-clone")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, SID + ".jsonl"), "w", encoding="utf-8") as f:
        f.write(json.dumps({"type": "user", "message": {"content": "brief"}}) + "\n")
        f.write(json.dumps({"type": "assistant", "message": {"usage": {
            "input_tokens": 10, "cache_creation_input_tokens": 0, "cache_read_input_tokens": context - 20,
            "output_tokens": 10}}}) + "\n")


def make_run(model="opus", effort="high", **extra):
    N[0] += 1
    item = "RIMMANDRAKE_LADDER_CASE_%d_OF_THE_SELFTEST" % N[0]
    unit = "rm-detached-bench-ladder-src-%d" % N[0]
    runs = DH.runs_dir()
    src = os.path.join(runs, unit + ".brief.src.md")
    with open(src, "w", encoding="utf-8") as f:
        f.write("Fix the sprinkler selftest.")
    outp = os.path.join(runs, unit + ".out")
    with open(outp, "w", encoding="utf-8") as f:
        json.dump({"result": "did a part", "usage": {}}, f)
    rec = {"unit": unit, "seat": "BENCH", "item": item, "clone": os.path.join(TMP, "clones", item + ".det"),
           "clone_how": "reused", "model": model, "max_s": None, "budget_usd": 0.0, "at": T0, "state": STATE,
           "status": "finished", "result": "success (exited 0)", "ended": T0 + 600, "brief_src": src, "out": outp,
           "err": outp + ".err", "session": SID}
    if effort:
        rec["effort"] = effort
    rec.update(extra)
    DH.write_record(rec)
    return rec


STUCK = "LEFT OPEN: the fix did not hold: selftest_sprinkler_live still FAILS 2 of 9 after the patch; cause unknown"
OUTSIDE = "LEFT OPEN: the live part waits: ArchBig and ArchSmall are held by other runs at 3:23 PM PST"
PROG = ("PROGRESS: theory: the hold never unfogs | experiment: runner._hold_site with fog off | reading: still red | "
        "next: read src/RimMandrake/FlowWorks/runner.py")


def go(rec, text, extra_notes=(), now=T0 + 700, item_state="claimed", lane_states=None):
    del LAUNCHES[:]
    notes = [{"event": "note", "id": rec["item"], "ts": DH.iso(T0 + 300), "text": t} for t in extra_notes]
    notes.append({"event": "note", "id": rec["item"], "ts": DH.iso(T0 + 500), "text": text})
    p = LOC.plan(rec, {"state": item_state, "notes": notes}, lane_states or {}, now=now, gates=gates())
    if p["act"] == "continue":
        r = DH.read_record(rec["unit"])
        r["continue_plan"] = p
        DH.write_record(r)
        with patch.object(LOC, "account_end_wait", return_value=None):
            res = LOC.run(rec["unit"], now=now + 30, launch_fn=fake_launch, gates=gates(),
                          reader=lambda t: {"state": "claimed", "notes": []}, projects=PROJECTS)
    elif p["act"] == "raise":
        res = LOC.raise_first(rec, p, now)
    else:
        res = p
    return p, res


def log_text():
    try:
        with open(LOG, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def t_a_stuck_worker_climbs_effort_first():
    plant_session()
    p, res = go(make_run(), STUCK)
    L = LAUNCHES[-1] if LAUNCHES else {}
    x = L.get("extra") or {}
    check("a stuck run at high resumes its own session at xhigh, same model",
          res.get("act") == "continued" and L.get("resume_session") == SID and x.get("effort") == "xhigh"
          and L.get("model") == "opus" and x.get("ladder_step") == "effort", (res, L.get("resume_session"), x))
    check("the xhigh step asks for the note a higher model would start from",
          "PROGRESS:" in L.get("brief", "") and "theory" in L.get("brief", ""), L.get("brief", "")[:800])
    p, res = go(make_run(effort=None), STUCK)
    check("a run with no recorded effort counts as the table's high",
          ((LAUNCHES[-1] if LAUNCHES else {}).get("extra") or {}).get("effort") == "xhigh", LAUNCHES)
    for name, text, kw in (("a cause outside the work", OUTSIDE, {}),
                           ("a spend stop", STUCK, {"result": "exit-code/claude-error (exited 1)"})):
        rec = make_run(**kw)
        if kw:
            with open(rec["out"], "w", encoding="utf-8") as f:
                json.dump({"stopped_by": "spend_watchdog", "result": "Stopped by spend_watchdog."}, f)
            rec = DH.read_record(rec["unit"])
            rec["continue_on_cap"] = 1
            DH.write_record(rec)
        p, res = go(rec, text)
        L = LAUNCHES[-1] if LAUNCHES else {}
        check("%s is not stuck: it continues at the same effort" % name,
              res.get("act") == "continued" and (L.get("extra") or {}).get("effort") == "high"
              and not (L.get("extra") or {}).get("ladder_step") and L.get("model") == "opus", (p.get("why"), res, L.get("extra")))
    for name, kw in (("a blind role", {"env": {"RM_CONTROL_STAGE": "blind_challenge"}}), ("a model of no tier", {"model": None})):
        p, res = go(make_run(**kw), STUCK)
        L = LAUNCHES[-1] if LAUNCHES else {}
        check("%s does not climb: it continues as before" % name, p.get("act") == "continue" and not p.get("ladder")
              and not (L.get("extra") or {}).get("ladder_step"), (p.get("act"), p.get("ladder"), L.get("extra")))
    rec = make_run()
    next_item = "RIMMANDRAKE_LADDER_LANE_NEXT_OF_THE_SELFTEST"
    with open(rec["brief_src"], "w", encoding="utf-8") as f:
        f.write("# Lane effort selftest\n\n- `%s`\n- `%s`\n" % (rec["item"], next_item))
    p, res = go(rec, STUCK, item_state="done", lane_states={next_item: "claimed"})
    L = LAUNCHES[-1] if LAUNCHES else {}
    x = L.get("extra") or {}
    check("a lane hand-on continues on the next item at the same effort",
          res.get("act") == "continued" and L.get("item") == next_item and L.get("model") == "opus"
          and x.get("effort") == "high" and not x.get("ladder_step"), (p, res, L))
    check("stuck_why reads the words", LOC.stuck_why(STUCK)[0] and not LOC.stuck_why(OUTSIDE)[0]
          and not LOC.stuck_why("LEFT OPEN: waits for the owner's walk")[0]
          and not LOC.stuck_why("LEFT OPEN: part 1 holds at 6d96cd1d9d; part 2 is next")[0])


def t_a_refused_set_down_is_stuck():
    import filing_gate as FG
    plant_session()
    rec = make_run()
    FG.record_refusal(rec["unit"], STATE, "RIMMANDRAKE_SET_DOWN_OF_THE_SELFTEST", "a set-down", "task", "no Tried: part")
    p, res = go(rec, OUTSIDE)
    x = ((LAUNCHES[-1] if LAUNCHES else {}).get("extra") or {})
    check("a run that ends with its set-down refused climbs, whatever its note says",
          x.get("ladder_step") == "effort" and x.get("effort") == "xhigh" and "refused" in str(x.get("ladder_why")),
          (p.get("why"), x))
    rec = make_run()
    FG.record_refusal(rec["unit"], STATE, "RIMMANDRAKE_SET_DOWN_OF_THE_SELFTEST", "a set-down", "task", "no Tried: part")
    FG.record_resolution(rec["unit"], STATE, "filed", "RIMMANDRAKE_SET_DOWN_OF_THE_SELFTEST")
    p, res = go(rec, OUTSIDE)
    x = ((LAUNCHES[-1] if LAUNCHES else {}).get("extra") or {})
    check("a refusal that the run resolved makes nothing stuck", not x.get("ladder_step") and x.get("effort") == "high", x)
    rec = make_run()
    os.makedirs(os.path.dirname(FG.refusals_path(rec["unit"], STATE)), exist_ok=True)
    with open(FG.refusals_path(rec["unit"], STATE), "w") as f:
        f.write("not json\n")
    check("an unreadable refusal record decides nothing", LOC.refused_why(rec)[0] is False
          and "could not" in LOC.refused_why(rec)[1], LOC.refused_why(rec))


def t_then_a_higher_model_fresh_from_the_note():
    plant_session()
    p, res = go(make_run(effort="xhigh"), STUCK, extra_notes=[PROG])
    L = LAUNCHES[-1] if LAUNCHES else {}
    x = L.get("extra") or {}
    check("a stuck Opus at xhigh starts fresh on Fable 5.2 by its full name, at high",
          res.get("act") == "continued" and not L.get("resume_session") and L.get("model") == "claude-fable-5-2"
          and x.get("effort") == "high" and x.get("ladder_step") == "model", (res, L.get("model"), x))
    check("the fresh brief carries the worker's progress record and says why it is fresh",
          PROG in L.get("brief", "") and "model" in str(x.get("continue_fresh_why")), (x, L.get("brief", "")[:600]))
    p, res = go(make_run(model="sonnet", effort="xhigh"), STUCK, extra_notes=[PROG])
    L = LAUNCHES[-1] if LAUNCHES else {}
    check("a stuck Sonnet at xhigh starts fresh on Opus at high",
          L.get("model") == "opus" and (L.get("extra") or {}).get("effort") == "high", (res, L.get("model")))


def t_then_the_conductor_raise_first():
    before = log_text()
    rec = make_run(model="claude-fable-5-2", effort="high")
    filings = []
    real_run = subprocess.run

    def record_filing(argv, *args, **kwargs):
        if "file" in argv or "file-set" in argv:
            filings.append(argv)
            return subprocess.CompletedProcess(argv, 0, "", "")
        return real_run(argv, *args, **kwargs)

    with patch.object(subprocess, "run", side_effect=record_filing):
        p, res = go(rec, STUCK, extra_notes=[PROG])
        again = LOC.raise_first(DH.read_record(rec["unit"]), p, T0 + 900)
    new = log_text()[len(before):]
    check("a stuck Fable run launches nothing", not LAUNCHES and p.get("act") == "raise", (p, LAUNCHES))
    check("one RAISE FIRST line in the Conductor log, with the note", "RAISE FIRST" in new and STUCK in new
          and rec["item"] in new, new)
    check("a second pass writes no second line", new.count("RAISE FIRST: " + rec["item"] + " ") == 1
          and again.get("act") == "none", (again, new))
    with patch.object(subprocess, "run", side_effect=record_filing):
        p, res = go(make_run(model="fable", effort="xhigh"), STUCK)
    check("a Fable run at any effort goes to the Conductor", p.get("act") == "raise", p)
    check("raising stuck Fable work and retrying files no ticket", not filings, filings)


def t_a_window_launch_reads_the_store_once():
    """Waste read 82: level(window=...) read the window's effort from the control store twice (floor, then checked)."""
    import seat_model as SEAT_M
    real, n = SEAT_M.read_seat_effort, [0]

    def counted(*a, **k):
        n[0] += 1
        return real(*a, **k)
    with patch.object(SEAT_M, "read_seat_effort", counted):
        got = (EF.level("sonnet", window="messenger"), EF.effort_args("sonnet", window="messenger"))
        reads_level_and_args = n[0]
        n[0] = 0
        explicit = EF.level("sonnet", lvl="high", window="messenger")
        reads_explicit = n[0]
    check("a window launch reads the store once per level, with the same level",
          (got, reads_level_and_args, explicit, reads_explicit) == (("low", ["--effort", "low"]), 2, "high", 1),
          (got, reads_level_and_args, explicit, reads_explicit))


def t_a_launch_without_effort_is_red():
    F = LP.FLAG
    check("an argv with no --effort is red", pyv('run(["claude", "-p", q, "%s"])' % F) == [NE], pyv('run(["claude", "-p", q])'))
    check("an argv with it is green", pyv('run(["claude", "-p", q, "--effort", "high", "%s"])' % F) == [E])
    check("an argv that adds the table's words is green",
          pyv('import effort as EF\nrun(["claude", "-p", q, "%s"] + EF.effort_args("opus"))' % F) == [E]
          and pyv('def f(m):\n cmd = ["claude", "-p", q, "%s"]\n cmd += EF.effort_args(m)\n run(cmd)' % F) == [E])
    check("words added on one branch only are red",
          pyv('def f(a):\n cmd = ["claude", "-p", q]\n if a:\n  cmd += EF.effort_args(m)\n run(cmd)') == [NE])
    check("a command text with no --effort is red, with it green",
          pyv('exe = shutil.which("claude")\nc = "%s -p \\"$(cat %s)\\" ' + F + '" % (exe, b)') == [NE]
          and pyv('exe = shutil.which("claude")\nc = "%s -p \\"$(cat %s)\\" --effort %s ' + F + '" % (exe, b, EF.level())')
          == [E], (pyv('exe = shutil.which("claude")\nc = "%s -p \\"$(cat %s)\\" ' + F + '" % (exe, b)')))
    check("a shell line with no --effort is red, with it green",
          shv('claude -p "$x" %s\n' % F) == [NE] and shv('claude -p "$x" --effort "$(python3 e.py level)" %s\n' % F) == [E])
    check("auth, /usage and the remote-control server are not counted",
          pyv('run(["claude", "auth", "status"])\nrun(["claude", "-p", "/usage"])') == []
          and shv("claude_bounded.sh remote-control --name 'S' --permission-mode bypassPermissions\n") == [])
    check("exit: no effort 1, could not look 3, all good 0",
          (LP.effort_code([E, NE]), LP.effort_code([E, LP.BLIND]), LP.effort_code([E])) == (1, 3, 0))


def t_hansolo_routes():
    check("HanSolo has only the requested lead, readers and picture model",
          EF.HANSOLO_CODEX == {"fable": "gpt-6.3-astra", "opus": "gpt-6.2-sol",
                                "sonnet": "gpt-6.1-sol", "pictures": "gpt-6.1-terra"})
    for role in ("fable", "pictures"):
        check("no general climb to " + role, EF.rung_of("codex", EF.HANSOLO_CODEX[role]) is None)

    # The launcher lives in the separate HanSolo checkout.
    solo = Path(os.environ.get("HANSOLO_HOME", Path.home() / "hansolo"))
    launcher = solo / "harness/codex_bin/codex"
    if not launcher.is_file() and "HANSOLO_HOME" not in os.environ:
        print("SKIP HanSolo lead argv: %s is unavailable" % launcher)
        return

    with tempfile.TemporaryDirectory(dir=TMP) as folder:
        run = Path(folder)
        (run / "CLAUDE.md").touch()
        (run / "run.env").touch()
        (run / "metrics").mkdir()
        env = {"PATH": "/usr/bin", "HS_NUMBER": "1", "HS_TAG": "test", "HS_START": "0"}
        door = SimpleNamespace(launch_home=lambda *_: (run, "", None),
                               child_env=lambda *_: env,
                               find_codex=lambda _: "/fake/codex")
        account = subprocess.CompletedProcess([], 0, "yes: codex has 80% left")
        with (chdir(run),
              patch.object(Path, "home", return_value=run),
              patch.object(sys, "argv", [str(launcher), "lead", "-m", EF.HANSOLO_CODEX["fable"]]),
              patch.object(sys, "path", sys.path.copy()),
              patch.dict(sys.modules, {"gpt_door": door}),
              patch.object(subprocess, "run", return_value=account),
              patch.object(os, "execve") as launch):
            runpy.run_path(str(launcher), run_name="__main__")

    launch.assert_called_once()
    argv = launch.call_args.args[1]
    model = argv[argv.index("-m") + 1]
    effort = [value for flag, value in zip(argv, argv[1:]) if flag == "-c" and value.startswith("model_reasoning_effort=")]
    check("the HanSolo lead launches Astra at high effort",
          (model, effort) == ("gpt-6.3-astra", ['model_reasoning_effort="high"']), (model, effort))


def t_every_launch_in_this_tree_states_effort():
    # the tree is read by the style door on each change and by the row `launch_permissions.py launches` (whole when the
    # reader or a FOLLOWED module changes, and in the nightly); here the reader reads the launches the brief named
    KNOWN = {"src/RimMandrake/" + x for x in ("rimflow/detached_helper.py", "rimflow/role_launch.py", "Utils/guiding_prose.py")}
    if not ROWS:
        ROWS.extend(LP.effort_scan(LP.ROOT, sorted(KNOWN)))
    bad = ["%s:%s %s %s" % r for r in ROWS if r[2] not in (E, LP.EXCEPTION)]
    check("every launch the brief named states --effort (fix: add EF.effort_args(model) to the line named)", not bad, bad)
    seen = {p for p, _l, v, _w in ROWS if v == E}
    check("the reader sees the launches the brief named (a reader gone blind is red)", KNOWN <= seen, KNOWN - seen)
    for p in sorted(seen):
        with open(os.path.join(LP.ROOT, p), encoding="utf-8") as f:
            mut = re.sub(r"\beffort_args\(", "other_args(", f.read()).replace("--effort", "--verbose")
        vs = [v for _l, v in (LP.Py(mut, p).effort_sites() if p.endswith(".py") else LP.shell_effort_sites(mut))]
        check("with --effort taken out, %s is red" % p, E not in vs and NE in vs, vs)


def main():
    for t in (t_hansolo_routes, t_a_launch_without_effort_is_red, t_every_launch_in_this_tree_states_effort,
              t_one_table_fable_low_others_high, t_the_messenger_window_is_low, t_the_conductor_window_is_medium,
              t_a_window_launch_reads_the_store_once,
              t_a_hard_fable_run_starts_high,
              t_the_window_launch_lines_state_their_level, t_the_effort_skills_set_their_level,
              t_the_detached_record_keeps_effort, t_the_one_launcher_adds_a_forgotten_effort,
              t_a_refused_set_down_is_stuck, t_a_stuck_worker_climbs_effort_first,
              t_then_a_higher_model_fresh_from_the_note,
              t_then_the_conductor_raise_first):
        try:
            t()
        except Exception as e:  # noqa: BLE001  a test that crashes is red, by name
            check("%s ran" % t.__name__, False, "%s: %s" % (type(e).__name__, e))
    print("%s: %d failed" % ("RED" if BAD else "GREEN", len(BAD)))
    return 1 if BAD else 0


if __name__ == "__main__":
    sys.exit(main())
