#!/usr/bin/env python3
"""A run that resumes a session of another account starts FRESH and says so; a session of its own account is resumed.

Page: design/specs/2026-12-20-per-process-accounts/boundary.md, a-resume-on-another-account-starts-fresh. Line
RIMMANDRAKE_START_A_RUN_FRESH_FROM_ITS_NOTE_WHEN_ITS: 2026-12-29 the plan moved new runs from lukas to steven, and a
detached run that resumed a session begun on lukas died at once, no work done: "Failed to resume session: This session
was started with another account, and this run would send its history using ...".

Each caller runs for real up to the unit's command line; claude_answers() then gives Claude Code's own answer to that
command: the refusal when the session's owner is not the account the unit starts on. Hermetic: scratch vaults, a scratch
route, scratch transcripts, no systemd, no claude.

    python3 src/RimMandrake/rimflow/selftest_resume_other_account.py
"""
import contextlib
import io
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(os.path.dirname(HERE), "Utils"))
for _k in ("RM_CLAUDE_ACCOUNT", "CLAUDE_CONFIG_DIR", "RM_ACCOUNT_ROUTE", "RM_ACCOUNT_ROUTE_FILE", "RM_RUN_ACCOUNT",
           "RM_PICKED_ACCOUNT", "RM_DETACHED_UNIT", "RM_ROLE_UNIT"):
    os.environ.pop(_k, None)
import selftest_left_open_continue as B  # noqa: E402  its fixtures: temp state dir, make_run, transcripts, gates
from selftest_left_open_continue import DH, LOC, PROJECTS, T0, TMP, check  # noqa: E402

os.environ.update(RM_SWITCH_PLAN_DIR=os.path.join(TMP, "route"), RM_ACCOUNTS_DIR=os.path.join(TMP, "accounts"),
                  RM_CLAUDE_HOME=os.path.join(TMP, "home", ".claude"),
                  RM_CLAUDE_JSON=os.path.join(TMP, "home", ".claude.json"))
import account_route as AR  # noqa: E402
import control as C  # noqa: E402

DH.PROJECTS = PROJECTS
LAUNCH = DH.launch       # the real one, also while a test stands another in for it
UUID = {"lukas": "11111111-aaaa-4aaa-8aaa-000000000001", "steven": "22222222-aaaa-4aaa-8aaa-000000000002"}
SAID = "FRESH instead of --resume"
NOTE = "LEFT OPEN: steps 2-5 are not done; the moat file is half moved"
BRIEF = "# The first brief\n\nMove the moat code."
REPORT = "RESULT: X\nSTATUS: FINISHED\nSUMMARY: the moat stands on sha abc1234."
N = [0]


def world():
    """Two accounts with good vaults, no machine login, new runs on steven."""
    os.makedirs(os.environ["RM_CLAUDE_HOME"], exist_ok=True)
    os.makedirs(os.environ["RM_ACCOUNTS_DIR"], exist_ok=True)
    Path(os.environ["RM_ACCOUNTS_DIR"], "accounts.tsv").write_text(
        "".join("%s %s@example.test\n" % (a, a) for a in UUID))
    for a, u in UUID.items():
        v = Path(os.environ["RM_ACCOUNTS_DIR"], a)
        v.mkdir(exist_ok=True)
        (v / ".credentials.json").write_text(json.dumps({"claudeAiOauth": {"refreshToken": "x"}}))
        (v / ".claude.json").write_text(json.dumps({"oauthAccount": {"emailAddress": a + "@example.test",
                                                                     "accountUuid": u}}))
    AR.write_route("steven", "selftest")


def session(owner):
    """A session of `owner` (None: its transcript names no account) whose small context would be resumed."""
    N[0] += 1
    sid = "aaaaaaaa-1111-4222-8333-%012d" % N[0]
    B.plant_session(sid, 1000)
    t = DH.find_transcript(sid, PROJECTS)
    with open(t, "a", encoding="utf-8") as f:
        if owner:
            f.write(json.dumps({"type": "session-owner", "accountUuid": UUID[owner], "sessionId": sid},
                               separators=(",", ":")) + "\n")
    return sid


def claude_answers(argv):
    """Claude Code's answer to a started unit's command, by its own rule."""
    if "--resume" not in argv:
        return "ok"
    owner = AR.session_account(DH.find_transcript(argv[argv.index("--resume") + 1], PROJECTS))
    alone = next((x.split("=", 1)[1] for x in argv if str(x).startswith("RM_RUN_ACCOUNT=")), None)
    here = AR.pick(alone)["account"]
    return "ok" if owner == here else ("Failed to resume session: This session was started with another account (%s), "
                                       "and this run would send its history using %s" % (owner, here))


class Door:
    """DH.launch for real: only systemd, git and the ledger are stood in for."""
    def __init__(self):
        self.units = []

    def _runner(self, item):
        def runner(argv, **kw):
            if argv[:2] == ["git", "grep"]:
                return CompletedProcess(argv, 0, json.dumps({"event": "file", "id": item}, separators=(",", ":")), "")
            return CompletedProcess(argv, 0, "", "")
        return runner

    def launch(self, seat, item, brief, model, max_s, budget, **kw):
        clone = Path(TMP, "pool", "%s-%d" % (item, len(self.units)))
        bound = clone / "src/RimMandrake/Utils/claude_bounded.sh"
        bound.parent.mkdir(parents=True, exist_ok=True)
        bound.touch()
        kw.update(runner=self._runner(item), known={item}, clone=str(clone), events_dir=os.path.join(TMP, "events"))
        with patch.object(C, "launch_unit", lambda argv, spec, **k: self.units.append(argv) or CompletedProcess(
                argv, 0, "", "")), patch.object(DH._RL(), "unit_state", return_value="active"):
            return LAUNCH(seat, item, brief, model, max_s, budget, **kw)


def newest():
    return max(DH.all_records(), key=lambda r: (r.get("at") or 0, r["unit"]))


def brief_text(rec):
    return Path(rec["brief_src"]).read_text(encoding="utf-8")


def judge(name, door, rec, sid, want_fresh, holds=()):
    argv = door.units[-1] if door.units else []
    check(name + ": one unit starts", len(door.units) == 1, str(len(door.units)))
    check(name + ": Claude Code does not refuse the unit", bool(argv) and claude_answers(argv) == "ok",
          claude_answers(argv) if argv else "no unit")
    if not want_fresh:
        check(name + ": the session is resumed", "--resume" in argv and rec.get("resume_session") == sid, str(rec)[:300])
        return
    why = str(rec.get("continue_fresh_why"))
    check(name + ": the record says fresh and names both accounts", rec.get("continue_how") == "fresh"
          and "the session began on account" in why and "this run is on steven" in why
          and rec.get("resume_converted_from") == sid and not rec.get("resume_session"), str(rec)[:500])
    text = brief_text(rec)
    for h in holds:
        check(name + ": the brief holds %r" % h[:40], h in text, text[:600])
    check(name + ": the brief never says that it is the same session", "This is the same session" not in text, text[:600])


CASES = (("lukas", True), ("steven", False), (None, True))


def notes_of(rec):
    """The item's notes as the new run's clone holds them. The launcher's own clone (DH.REPO) is older and lacks them."""
    return lambda clone, item: {"state": "claimed", "notes": [] if clone == DH.REPO else [
        {"event": "note", "id": rec["item"], "ts": DH.iso(rec["at"] + 100), "text": NOTE}]}


def t_a_left_open_continuation():
    for owner, fresh in CASES:
        sid, door = session(owner), Door()
        item = "RIMMANDRAKE_MOVE_THE_MOAT_%d" % N[0]
        rec = B.resumable(item=item, brief=BRIEF, session=sid, out={"session_id": sid, "result": "saved", "usage": {}})
        now = rec["at"] + 700
        notes = notes_of(rec)(None, None)
        plan = LOC.plan(rec, notes, {}, now=now, gates=B.Gates().as_dict())
        r = DH.read_record(rec["unit"])
        r["continue_plan"] = plan
        DH.write_record(r)
        got = LOC.run(rec["unit"], now=now + 5, launch_fn=door.launch, gates=B.Gates().as_dict(),
                      reader=B.open_reader(), projects=PROJECTS)
        new = DH.read_record(got.get("new") or "none") or {}
        judge("left open, session of %s" % owner, door, new, sid, fresh, (NOTE, "Move the moat code."))
        line = [ln for ln in B.log_text().splitlines() if str(got.get("new")) in ln][-1:]
        check("left open, session of %s: the Conductor's line says it" % owner,
              bool(line) and ("this run is on steven" in line[0]) == fresh, str(line))


def t_a_stopped_run():
    import stop_resume as SR
    for kind in ("switch", "crash"):
        for owner, fresh in CASES:
            sid, door = session(owner), Door()
            item = "RIMMANDRAKE_STOPPED_%s_%d" % (kind.upper(), N[0])
            rec = B.make_run(item=item, brief=BRIEF, result="killed: signal", session=sid)
            x = {"unit": rec["unit"], "item": item, "act": "resume", "session": sid, "brief": None, "why": "the same session",
                 "stop": {"kind": kind, "ts": rec["ended"], "what": "steven", "boot": rec["ended"]}}
            with patch.object(DH, "read_item", notes_of(rec)):
                got = SR.resume(rec, x, rec["ended"] + 60, None, DH.REPO, PROJECTS, door.launch, B.LOG)
            new = DH.read_record(got.get("new") or "none") or {}
            name = "stopped by a %s, session of %s" % (kind, owner)
            judge(name, door, new, sid, fresh, (NOTE, "Move the moat code."))
            check(name + ": the old record says how", DH.read_record(rec["unit"]).get("resume_how") ==
                  ("brief" if fresh else "session"), str(DH.read_record(rec["unit"]).get("resume_how")))


def t_a_form_repair():
    import result_form_repair as RFR
    for owner, fresh in CASES:
        sid, door = session(owner), Door()
        item = "RIMMANDRAKE_FORM_%d" % N[0]
        rec = B.make_run(item=item, brief=BRIEF, session=sid, out={"session_id": sid, "result": REPORT, "usage": {}},
                         form_repair={"act": "resume", "why": "faulty", "form": "RESULT FORM: 1 fault (x)",
                                      "faults": ["MALFORMED STATUS"]})
        got = RFR.run(rec["unit"], now=rec["ended"] + 60, launch_fn=door.launch, projects=PROJECTS, log_path=B.LOG)
        new = DH.read_record(got.get("new") or "none") or {}
        judge("form repair, session of %s" % owner, door, new, sid, fresh, (REPORT, "MALFORMED STATUS", RFR.REPAIR))
        check("form repair, session of %s: no second repair" % owner, new.get("form_repair_of") == rec["unit"], str(new)[:200])


def t_the_conductors_launch_resume():
    for planned in (False, True):
        for owner, fresh in CASES:
            sid, door = session(owner), Door()
            item = "RIMMANDRAKE_HAND_%d" % N[0]
            rec = B.make_run(item=item, brief=BRIEF, session=sid)
            out = io.StringIO()
            with patch.object(DH, "launch", door.launch), patch.object(DH, "read_item", notes_of(rec)), \
                    patch.object(LOC, "CONDUCTOR_PROJECTS", PROJECTS), contextlib.redirect_stdout(out):
                DH.main(["launch", "--seat", "BENCH", "--item", item, "--brief", "Carry on.", "--budget-usd", "3",
                         "--resume", sid] + (["--planned-resume"] if planned else []))
            m = [ln.split()[1] for ln in out.getvalue().splitlines() if ln.startswith("DETACHED ")]
            new = DH.read_record(m[0]) if m else {}
            name = "launch --resume%s, session of %s" % (" --planned-resume" if planned else "", owner)
            judge(name, door, new or {}, sid, fresh, ("Carry on.", NOTE, "Move the moat code."))
            check(name + ": the printed answer says it", (SAID in out.getvalue()) == fresh, out.getvalue()[:400])


def t_a_resume_is_held_to_the_account_it_was_checked_on():
    sid, door = session("steven"), Door()
    door.launch("BENCH", "RIMMANDRAKE_HELD", "Carry on.", "opus", "none", 0.0, resume_session=sid, projects=PROJECTS)
    AR.write_route("lukas", "the plan switches between the check and the start")
    try:
        check("a switch after the check does not part the unit from its session", claude_answers(door.units[-1]) == "ok",
              claude_answers(door.units[-1]))
    finally:
        AR.write_route("steven", "selftest")


def t_a_blind_role_gets_no_history():
    sid, door = session("lukas"), Door()
    item = "RIMMANDRAKE_BLIND_%d" % N[0]
    rec = B.make_run(item=item, brief=BRIEF, session=sid, env={"RM_FRESH_ROLE": "judge"})
    with patch.object(DH, "read_item", notes_of(rec)):
        door.launch("BENCH", item, "Carry on.", "opus", "none", 0.0, resume_session=sid, projects=PROJECTS)
    text = brief_text(newest_of(item, rec["unit"]))
    check("a blind role that starts fresh gets its assignment and no note", "Move the moat code." in text
          and NOTE not in text, text[:600])


def newest_of(item, not_unit):
    return next(r for r in DH.all_records() if r.get("item") == item and r["unit"] != not_unit)


def t_a_role_run():
    import role_launch as RL
    root = os.path.join(TMP, "roleroot")
    for owner, fresh in CASES:
        sid, units = session(owner), []
        first = "rm-role-designer-%d" % N[0]
        Path(RL.prompt_path(RL.run_paths(root, first)[0])).write_text("Design the salt gate.")
        role = RL.launch_role({"name": "designer", "clone": TMP, "seat": "BENCH", "model": "opus", "enabled": True,
                               "run_max_s": 3600},
                              {"resume": sid, "resume_of": first})
        with patch.object(C, "launch_unit", lambda argv, spec, **k: units.append(argv) or CompletedProcess(argv, 0, "", "")):
            ok, out, fields = RL.launch(role, first + "-b", "You are designer, resumed.", root, "/x/claude",
                                        runner=lambda a, **k: CompletedProcess(a, 0, "", ""))
        name = "role run, session of %s" % owner
        check(name + ": Claude Code does not refuse the unit", ok and claude_answers(units[-1]) == "ok",
              str(out) + claude_answers(units[-1] if units else []))
        check(name + ": resumed only on its own account", ("--resume" in units[-1]) != fresh, str(units[-1])[-400:])
        text = Path(RL.prompt_path(RL.run_paths(root, first + "-b")[0])).read_text()
        check(name + ": the task goes with a fresh start", ("Design the salt gate." in text) == fresh, text[:300])
        check(name + ": the answer and the run say it", (SAID in out) == fresh and bool(fields.get("resumed_fresh")) == fresh,
              str((out, fields)))
        if fresh:
            run = dict(fields, resume_of=first, unit=first + "-b")
            check(name + ": its session is new, and its tokens are all its own", fields.get("session") != sid
                  and RL.session_part({"runs": [{"session": sid, "tokens": 50}, run]}, run, 70, {}) == 70, str(fields))
    role = {"name": "designer", "clone": TMP, "seat": "BENCH", "model": "opus", "resume_session": session("lukas"),
            "resume_of": "rm-role-gone-1"}
    with patch("stop_resume.opening", return_value=(None, None, None)):
        got = RL.fresh_for_account(role, "m", root)
    check("role run whose task cannot be read is not launched, with the cause", got[0] is None and "rm-role-gone-1" in got[2],
          str(got))


def t_a_seat_recovery():
    import dispatcher as D
    for owner, fresh in CASES:
        sid, seen = session(owner), []
        ok, out = D.recover({"seat": "FOUNDRY", "clone": TMP, "model": "opus"}, sid,
                            "Your window was found dead and resumed in the background. Continue.",
                            runner=lambda argv, **k: seen.append(argv) or CompletedProcess(argv, 0, "up", ""))
        name = "seat recovery, session of %s" % owner
        check(name + ": Claude Code does not refuse the window", ok and claude_answers(seen[0]) == "ok", claude_answers(seen[0]))
        check(name + ": resumed only on its own account", ("--resume" in seen[0]) != fresh and (sid in seen[0]) != fresh,
              str(seen[0]))
        check(name + ": the answer and the window's message say it", (SAID in out) == fresh
              and ("This is a FRESH session" in seen[0][-1]) == fresh
              and ("resumed in the background" in seen[0][-1]) != fresh, seen[0][-1])


def t_the_art_judges_second_ask():
    import art_calibration as A
    answer = {"verdicts": [{"verdict": "REDO"}], "contract": {"refusals": [{"clause": "C1"}]}}
    for owner, fresh in CASES:
        sid, seen = session(owner), []

        def runner(argv, cwd):
            seen.append(argv)
            return 0, json.dumps({"structured_output": answer, "session_id": sid, "usage": {}})
        with patch.object(A.spend_watchdog, "wrap", lambda argv, cap: argv), patch.object(A, "given", return_value={}), \
                patch.object(A, "contract_errors", return_value=["no fix"]), patch.object(A, "prompt", return_value="JUDGE IT"):
            _got, detail = A.judge({"id": "c"}, TMP, runner)
        name = "art judge's second ask, session of %s" % owner
        check(name + ": it runs", len(seen) == 2, str(detail))
        check(name + ": Claude Code does not refuse it", claude_answers(seen[-1]) == "ok", claude_answers(seen[-1]))
        check(name + ": resumed only on its own account", ("--resume" in seen[-1]) != fresh, str(seen[-1])[:300])
        check(name + ": a fresh ask holds the task, the first answer and the faults", not fresh or all(
            w in seen[-1][2] for w in ("JUDGE IT", "REDO", "no fix")) and SAID in str(detail.get("reask_fresh")), seen[-1][2])


def t_no_program_overrides_claudes_rule():
    r = subprocess.run(["git", "grep", "-lE", "[\"']--allow-account-switch[\"']", "--", "*.py", "*.sh", "*.json"], cwd=DH.REPO,
                       capture_output=True, text=True, timeout=300)
    hits = [p for p in r.stdout.split() if os.path.basename(p) != os.path.basename(__file__)]
    check("no program passes --allow-account-switch", r.returncode in (0, 1) and not hits, str((r.returncode, hits, r.stderr)))


def main():
    t0 = time.time()
    world()
    for t in (t_a_left_open_continuation, t_a_stopped_run, t_a_form_repair, t_the_conductors_launch_resume,
              t_a_resume_is_held_to_the_account_it_was_checked_on, t_a_blind_role_gets_no_history, t_a_role_run,
              t_a_seat_recovery, t_the_art_judges_second_ask, t_no_program_overrides_claudes_rule):
        try:
            t()
        except Exception as e:  # noqa: BLE001  one case that raises is red, and the others still run
            import traceback
            check(t.__name__ + " runs", False, "".join(traceback.format_exception(e))[-900:])
    print("%d failure(s), %.1f s" % (len(B.FAILS), time.time() - t0))
    return 1 if B.FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
