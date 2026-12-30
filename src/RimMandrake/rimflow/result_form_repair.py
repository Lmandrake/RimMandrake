#!/usr/bin/env python3
"""result_form_repair.py - a detached run whose RESULT is faulty in form is resumed once, for the form only.

The Conductor's decision on gap 6 of the joint-checks census (direct line
RIMMANDRAKE_BUILD_THE_CONDUCTOR_S_DECISION_ON_CENSUS_GAP_6; census
design/RimMandrake/pipeline_joint_checks_census_2026-12-15.md, §Gaps left). At a run's end the launcher reads the
result form (job_result.end_reading). Before this module, a run whose RESULT FORM had faults had ended, and its
malformed RESULT reached the Conductor to be read by hand.

Now detached_helper.finish asks `decide`:
  - a run that ended by itself (`success (...)`, not a spend stop, not a machine restart) whose RESULT FORM reads
    faults is resumed ONCE: finish writes the plan on the record (`form_repair`) and starts the step unit
    `<unit>-form` (`kick`); the step (`run`) resumes the run's own session with the fault list and the REPAIR command.
  - the resumed run (its record has `form_repair_of`) whose form is faulty again is logged on the Conductor's line
    and not resumed: there is no third run.
  - a form of which no fault needs its writer (job_result.needs_the_writer: wording, an empty key) is not resumed: the
    repair would add no fact, and the readers read the result as it stands.
  - an OK form, a form NOT READ (no template line at all, or the check broke) and a run that did not end by itself
    are not resumed.
When that session began on another account than the live one, the step starts a fresh run whose brief holds the ended
run's last message whole (fresh_brief; detached_helper.fresh_for_account decides).
A run whose work a left-open continuation carries on is not resumed for its form: the continuation writes the RESULT
again, and its own end is checked.

Promise and tests: design/specs/2026-12-07-one-decider/job_result_boundary.md,
a_faulty_result_form_resumes_the_run_once_for_form_only (selftest_result_form_repair.py).

    python3 src/RimMandrake/rimflow/result_form_repair.py run --unit <unit>     (the step unit runs this)
    python3 src/RimMandrake/rimflow/result_form_repair.py show --unit <unit>    (the plan on the record)
"""
import argparse
import fcntl
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import detached_helper as DH  # noqa: E402
import job_result as JR  # noqa: E402

HEAD = "FORM REPAIR: "
FAMILY = "result_form_repair"
STEP_SUFFIX = "-form"
CLAIM_S = 900       # budget: danger=two step units launch two resumes of one session; longest=60s (the launch's own timeout)
TEMPLATE = "design/specs/2026-12-07-one-decider/result_template.md"
REPAIR = "python3 src/RimMandrake/rimflow/job_result.py check Transient/RESULT.md"
_FAULTS = re.compile(r"^RESULT FORM: \d+ faults? \(")


def faulty(form_line):
    """True when the end step's line reads faults (`RESULT FORM: <n> fault(s) (...)`); OK and NOT READ are not."""
    return bool(_FAULTS.match(str(form_line or "")))


def decide(rec, st, form_line, faults, capped=False, restart=""):
    """-> None when the form needs nothing (OK, NOT READ), else the plan written on the record:
    {"act": "resume", "why", "form", "faults"} or {"act": "none", "why", "form", "faults"[, "second": True]}.
    Pure: reads only its arguments."""
    if not faulty(form_line):
        return None
    plan = {"form": str(form_line), "faults": [str(f) for f in (faults or [])]}
    if plan["faults"] and not any(JR.needs_the_writer(f) for f in plan["faults"]):
        return dict(plan, act="none", why="a reader reads each fault as it stands: a repair adds no fact")
    if rec.get("form_repair_of"):
        return dict(plan, act="none", second=True,
                    why="the second faulty form: this run is the form repair of %s; logged, not resumed"
                        % rec["form_repair_of"])
    if not str(st).startswith("success ("):
        return dict(plan, act="none", why="the run did not end by itself (%s): a stopped, killed or failed run is not "
                                          "resumed for its form" % " ".join(str(st).split())[:120])  # cut-ok: one line
    if capped:
        return dict(plan, act="none", why="the run ended at its spend stop: a spend stop is not resumed for its form")
    if restart:
        return dict(plan, act="none", why="a machine restart killed the run: its continuation carries it on")
    return dict(plan, act="resume", why="its RESULT is faulty in form: its session is resumed once, for the form only")


def line(plan):
    """-> the plan's one line for the steps and the Conductor's line, or "" for no plan."""
    if not plan:
        return ""
    if plan.get("act") == "resume":
        return HEAD + "resumes this run's session once, for the form only (%d fault%s)" % (
            len(plan.get("faults") or []), "" if len(plan.get("faults") or []) == 1 else "s")
    return HEAD + "not resumed: " + plan.get("why", "-")


def brief(rec, plan):
    """-> the prompt of the resumed session: the fault list, the REPAIR command, the form only."""
    faults = plan.get("faults") or [plan.get("form") or "-"]
    return "\n".join([
        "FORM REPAIR of your run %s on %s. This resume is for the form of your RESULT only." % (rec.get("unit"),
                                                                                              rec.get("item")),
        "",
        "The launcher's end check read your RESULT faulty in form:",
        plan.get("form") or "-",
        "",
        "The faults, whole:",
    ] + ["- " + " ".join(str(f).split()) for f in faults] + [
        "",
        "REPAIR: " + REPAIR,
        "",
        "Do only this:",
        "- Write `Transient/RESULT.md` again, whole, in the form of `%s`, with the facts of the work you already did. "
        "Your clone may be a new clone: when `Transient/RESULT.md` is absent there, write it whole." % TEMPLATE,
        "- Run the REPAIR command until it prints no fault, then give the same text as your final message.",
        "- Change no code, data, art or ledger record, publish nothing and start no other work. A fact you do not know "
        "now is written as the template says for a reading you could not take; never invent one, and never invent a test: a "
        "job that changed no code writes `ACCEPTANCE: %s`." % JR.ACCEPTANCE_NONE,
        "- The launcher checks the form once more when this resume ends. A second faulty form goes to the Conductor's "
        "line and is not resumed.",
    ]) + "\n"


def fresh_brief(rec, plan, why):
    """-> the prompt when the ended run's session may not be resumed (it began on another account): the same form-only
    work, with the ended run's last message whole, the one source of its facts."""
    said = DH.run_report(rec).strip()
    return ("This is a FRESH session, not a resume: %s. The run that ended is `your run` below, and you have no memory of "
            "its work. Take each fact from its last message, which follows the instructions whole. A fact that is not "
            "there is written as the template says for a reading you could not take.\n\n" % why) + brief(rec, plan) + (
        "\n---- the last message of %s, verbatim ----\n%s\n---- end of the last message ----\n" % (
            rec.get("unit"), said or "(UNMEASURED: its result file holds no message)"))


def step_argv(rec):
    """The step as its own unit (--no-block): finish runs inside the run's ExecStopPost, so the launch, which may wait
    for the clone's return, runs in the step unit and never inside finish (as left_open_continue.kick_argv)."""
    import left_open_continue as LOC
    env = ["--setenv", "RM_DISPATCHER_STATE=" + rec["state"], "--setenv", "RIMFLOW_SEAT=" + rec["seat"],
           "--setenv", "AGENT_SEAT=" + rec["seat"]]
    for k in ("RM_DETACHED_POOL", "RM_CONDUCTOR_LOG", "RM_RUNS_ROOT", "PATH", "WSL_INTEROP"):
        if os.environ.get(k):
            env += ["--setenv", "%s=%s" % (k, os.environ[k])]
    env += DH.machine_setenv()
    me = os.path.basename(os.path.abspath(__file__))
    return ["--user", "--quiet", "--collect", "--no-block",
            "-p", "RuntimeMaxSec=10800", "-p", "WorkingDirectory=/", *env,  # budget: class=launch
            "--", *DH.stop_resolver(LOC.candidates(rec, me), ["run", "--unit", rec["unit"]])]


def kick(rec, runner=None):
    """finish's step: start the step unit `<unit>-form` through control's one door. -> one line."""
    import subprocess
    import control as C     # `pipe off family:result_form_repair` stops every form repair
    try:
        r = C.launch_unit(step_argv(rec), {"family": FAMILY, "unit": rec["unit"] + STEP_SUFFIX,
                                           "item": rec.get("item"), "reuse_name": True},
                          # budget: danger=a hung launch holds the run's end; longest=1.3s (admission to start of 1057
                          # budget: runs, control.db, as left_open_continue.kick)
                          runner=runner or subprocess.run, capture_output=True, text=True, timeout=60,
                          stdin=subprocess.DEVNULL)
    except Exception as e:  # noqa: BLE001
        return HEAD + "step NOT started: %s: %s" % (type(e).__name__, e)
    if getattr(r, "refused", False):
        return HEAD + "step refused by control: %s" % r.why
    if r.returncode == 0:
        return HEAD + "step %s%s started" % (rec["unit"], STEP_SUFFIX)
    return HEAD + "step NOT started: %s" % " ".join(((r.stderr or r.stdout or "")).split())[:300]  # cut-ok: one line


def _say(text, now, log_path):
    try:
        DH.conductor_line(text, now, log_path, head="FORM REPAIR")
        return ""
    except Exception as e:  # noqa: BLE001  the record keeps the outcome; the miss is said
        return "; conductor log NOT written (%s: %s)" % (type(e).__name__, e)


def run(unit, now=None, launch_fn=None, projects=None, log_path=None, root=None):
    """The step unit's work: resume the run's own session once with the repair brief. -> {act, why[, new]}."""
    now = now or time.time()
    # write_record replaces the record inode. Keep the lock on a stable path beside it.
    with open(DH.record_path(unit, root) + ".form.lock", "a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return {"act": "none", "why": "another step is claiming %s" % unit}
        rec = DH.read_record(unit, root)
        if not rec:
            return {"act": "none", "why": "no record of %s" % unit}
        p = dict(rec.get("form_repair") or {})
        if p.get("act") != "resume":
            return {"act": "none", "why": "no form repair planned on %s (%s)" % (unit, p.get("why") or "no plan")}
        if p.get("by"):
            return {"act": "none", "why": "already resumed as %s" % p["by"]}
        if p.get("claim") and now - p["claim"] < CLAIM_S:
            return {"act": "none", "why": "another step claimed it at %s" % DH.iso(p["claim"])}
        p["claim"] = now
        rec["form_repair"] = p
        DH.write_record(rec, root)
    import left_open_continue as LOC
    sid, transcript = LOC.ended_transcript(rec, projects)
    if not transcript:
        why = "no transcript of its session was found (session %s)" % (sid or "unknown")
        return _refused(unit, rec, p, why, now, log_path, root)
    env = dict(rec.get("env") or {})
    for k in ("RM_PICKED_ACCOUNT", "RM_ATTEMPT_ID", "RM_GAME_INSTANCE"):    # this launch's own; no game for a form
        env.pop(k, None)
    extra = {"form_repair_of": unit}
    if rec.get("direct"):
        extra["direct"] = rec["direct"]
    try:
        code, out = (launch_fn or DH.launch)(
            rec.get("seat"), rec["item"], brief(rec, p), rec.get("model"), rec.get("max_s") or "none",
            rec.get("budget_usd") or 0.0, now=now, env=env or None, extra=extra,
            skip_launch_checks="form repair of %s: the same work, whose launch checks already ran" % unit,
            resume_session=sid, projects=projects, fresh_brief=lambda why, clone: fresh_brief(rec, p, why))
    except Exception as e:  # noqa: BLE001
        code, out = 1, "%s: %s" % (type(e).__name__, e)
    m = re.match(r"DETACHED (\S+)", str(out or ""))
    if code == 0 and m:
        rec = DH.read_record(unit, root) or rec
        p.update(by=m.group(1), at=now)
        p.pop("claim", None)
        rec["form_repair"] = p
        DH.write_record(rec, root)
        other = DH.started_fresh(out)
        how = "a fresh run started once" if other else "its session %s resumed once" % sid
        miss = _say("%s on %s ended with its RESULT faulty in form (%s); %s as %s, for the form only%s. A second faulty "
                    "form is logged and not resumed." % (unit, rec["item"], p.get("form"), how, m.group(1),
                                                         " (%s)" % other if other else ""), now, log_path)
        return {"act": "resumed", "new": m.group(1), "why": p.get("why", "") + miss}
    return _refused(unit, rec, p, " ".join(str(out).split()), now, log_path, root)


def _refused(unit, rec, p, why, now, log_path, root):
    rec = DH.read_record(unit, root) or rec
    p.pop("claim", None)
    p["refused"] = {"at": now, "why": why}
    rec["form_repair"] = p
    DH.write_record(rec, root)
    miss = _say("%s on %s ended with its RESULT faulty in form (%s); its form repair was NOT resumed: %s"
                % (unit, rec.get("item"), p.get("form"), why), now, log_path)
    return {"act": "refused", "why": why + miss}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, help_text in (("run", "the step unit's work: resume the run's session once for its form"),
                            ("show", "read-only: the form repair plan on the run's record")):
        s = sub.add_parser(name, help=help_text)
        s.add_argument("--unit", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "show":
        rec = DH.read_record(a.unit)
        if not rec:
            print("could not look: no record of %s" % a.unit)
            return 5
        p = rec.get("form_repair")
        print(line(p) + (" (by %s)" % p["by"] if p and p.get("by") else "") if p else
              "no form repair: the RESULT FORM of %s read %s" % (a.unit, rec.get("result_form") or "nothing"))
        return 0
    x = run(a.unit)
    print("%s %s: %s" % (x.get("act"), a.unit, x.get("why")))
    return 0 if x.get("act") in ("resumed", "none") else 1


if __name__ == "__main__":
    sys.exit(main())
