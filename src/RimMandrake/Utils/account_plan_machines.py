#!/usr/bin/env python3
"""The account plan's way to another machine: read which account it is on, write its notice, take its mark off, list
its live helper runs, order them to save, stop a run that does not end, carry on the runs that waited, and switch its
account (RIMMANDRAKE_AUTOMATE_STEVEDESKTOP_ACCOUNT_SWITCH_PLAN_SAYS_NEVER,
RIMMANDRAKE_SWITCH_STEVEDESKTOP_PAST_A_RUN_THAT_ONLY_WAITS).

Page: design/specs/2026-11-24-account-plan-one-file/boundary.md (the promises of the machines). account_plan.py decides
(machine_notice, push_machines) and starts no process; this file is the ssh transport, and decides nothing. A machine
that got a notice from here is a following machine: its launch gate (account_plan.launch_gate) reads that notice, and
refuses new runs with COULD NOT LOOK when the notice is missing or older than account_plan.NOTICE_FRESH_S.
"""
import json
import shlex
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rimflow"))
import fulltext  # noqa: E402

REMOTE_DIR = "/mnt/d/ClaudeWork/rimmandrake/switching_plan"     # account_actuator.LIVE_OUT on each machine
SSH = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10"]
# budget: danger=an ssh that hangs holds the timed pass, and the next pass waits on its lock; evidence=a push that is
# budget: cut is could not look (that machine's notice ages and its own gate refuses new runs); longest=0.6s (three
# budget: pushes to stevedesktop-wsl, measured 2026-11-24)
SSH_DEADLINE_S = 120
# budget: danger=the same hang, on the read of that machine's account; evidence=a read that is cut is could not look,
# budget: and that machine then gets a notice that refuses new runs; longest=16.8s (four reads of the switcher's status
# budget: on stevedesktop-wsl over ssh took 4.0, 4.4, 6.7 and 16.8 s, measured 2026-11-24 with 8 Claude processes there)
ACCOUNT_DEADLINE_S = 180

def machine_account(alias, step=None, run=None):
    """-> (the account NEW processes start on at the machine behind `alias`, None) or (None, why): its login, or the
    route there when one names another usable account (design/specs/2026-12-20-per-process-accounts/boundary.md). A
    machine whose code has no route step reads as its login, as before. run: account_live.read's own (its ssh call)."""
    import account_live as AL
    ans = AL.read(target=alias, timeout=ACCOUNT_DEADLINE_S, **({"run": run} if run else {}))
    login = AL.name_of(ans)
    if not login and ans.kind != "empty":       # empty: it answered and ~/.claude there holds no login; a route may
        return login, AL.why_of(ans)
    ok, r = (step or remote_step)(alias, {"do": "route"}, ACCOUNT_DEADLINE_S)
    route = (r.get("route") or {}).get("account") if ok and isinstance(r, dict) and r.get("usable") else None
    return (route or login, None) if route or login else (None, AL.why_of(ans))


def machine_readback(alias, step=None):
    """-> ({"login": the machine login there, "route": the route account there or None, "usable": bool}, None) or
    (None, why) ("login" None: ~/.claude there holds no login): the read-back after a switch of the machine behind `alias`. The login is `claude-account`'s live
    account (what every process with no route, and every Fleet window, runs on); the route is the account NEW routed
    processes start on (design/specs/2026-12-20-per-process-accounts). 2026-12-21: the plan recorded "switched to
    lukas" for SteveDesktop when only its route moved; its login and both Fleet windows stayed on system at 1% left."""
    import account_live as AL
    ans = AL.read(target=alias, timeout=ACCOUNT_DEADLINE_S)
    login = AL.name_of(ans)
    if not login and ans.kind != "empty":
        return None, "its login could not be read: %s" % AL.why_of(ans)
    ok, r = (step or remote_step)(alias, {"do": "route"}, ACCOUNT_DEADLINE_S)
    route = (r.get("route") or {}).get("account") if ok and isinstance(r, dict) else None
    return {"login": login, "route": route, "usable": bool(route) and bool(ok and r.get("usable"))}, None


def guard_machine(alias, emergency_pct):
    """account_actuator.route_guard on the machine behind `alias`, by its own code and readings: the detached runs of an
    account at or under `emergency_pct` stop (stop_resume carries them on), and one seat window moves. Its answer holds
    `dead_logins` (account_route.dead_notes there) while a login there is dead."""
    ok, ans = remote_step(alias, {"do": "guard", "emergency_pct": emergency_pct}, SSH_DEADLINE_S)
    return ok, (json.dumps(ans.get("guard")) if ok and isinstance(ans, dict) else ans)


def tell_dead(name, note):
    """One Conductor log line on this machine for a dead login of the machine `name`. Raises when it is not written."""
    import time
    import account_route as AR
    import detached_helper as DH
    import game_names as GN
    DH.conductor_line(AR.note_text(note, GN.show_machine(name)), time.time(), head="NEEDS CONDUCTOR")


def send_notice(alias, n):
    """Write n as the notice of the machine behind `alias`, and the mark that it follows this one. -> (ok, why)."""
    mark = json.dumps({"of": n.get("follows"), "at": n.get("at")})
    cmd = ("mkdir -p {d} && cat > {d}/notice.json.new && printf %s {m} > {d}/follows.json.new && "
           "mv {d}/follows.json.new {d}/follows.json && mv {d}/notice.json.new {d}/notice.json").format(
               d=REMOTE_DIR, m=shlex.quote(mark))
    try:
        r = subprocess.run(SSH + [alias, cmd], input=json.dumps(n), capture_output=True, text=True, timeout=SSH_DEADLINE_S)
    except (OSError, subprocess.SubprocessError) as e:
        return False, "%s: %s" % (type(e).__name__, e)
    return r.returncode == 0, (r.stderr or r.stdout).strip() or "exit %d" % r.returncode


def forget_machine(alias):
    """Take the follower mark and the notice off the machine behind `alias`: it is no machine of the plan any more."""
    try:
        r = subprocess.run(SSH + [alias, "rm -f %s/follows.json %s/notice.json" % (REMOTE_DIR, REMOTE_DIR)],
                           capture_output=True, text=True, timeout=SSH_DEADLINE_S)
    except (OSError, subprocess.SubprocessError) as e:
        return False, "%s: %s" % (type(e).__name__, e)
    return r.returncode == 0, (r.stderr or r.stdout).strip() or ("exit %d" % r.returncode if r.returncode else "")


RUNS_CMD = "cd ~/rm/bench && PATH=$HOME/.local/bin:$PATH python3 src/RimMandrake/rimflow/detached_helper.py status"


def machine_runs(alias):
    """-> (the units of the helper runs that the machine behind `alias` lists as running, None) or (None, why). A line
    whose second field is `running` counts, whatever systemd says, so a doubt keeps the machine from a switch."""
    try:
        r = subprocess.run(SSH + [alias, RUNS_CMD], capture_output=True, text=True, timeout=ACCOUNT_DEADLINE_S)
    except (OSError, subprocess.SubprocessError) as e:
        return None, "%s: %s" % (type(e).__name__, e)
    if r.returncode != 0:
        return None, fulltext.fit((r.stderr or r.stdout).strip(), 200, tail=True) or "exit %d" % r.returncode
    return [ln.split()[0] for ln in r.stdout.splitlines() if len(ln.split()) > 1 and ln.split()[1] == "running"], None


# The acts on that machine's own control store and run records, run there by its own code (~/rm/bench) with functions
# that every clone since 2026-11-24 holds: the same orders, stops and carry-on as on this machine, never a second kind.
REMOTE_PY = "cd ~/rm/bench && PATH=$HOME/.local/bin:$PATH python3 - %s"
REMOTE_STEP = r"""
import json, sys
sys.path[:0] = ["src/RimMandrake/rimflow", "src/RimMandrake/Utils"]
a = json.loads(sys.argv[1])
out = {}
if a["do"] == "order":          # account_end's save order at the line: no void, no kill (control.order_runs)
    import account_end as AE, control as C
    units = sorted(set(AE.Orders().store_runs()) | set(a.get("units") or []))
    out = {"ok": True, "units": units, "act": C.order_runs(units, "at_easy_spot", a["text"])["id"] if units else None}
elif a["do"] == "stop":         # pipe stop UNIT --write-now: the trial voided, the order, the kill at its deadline
    import control as C
    rows = []
    for u in a["units"]:
        r = C.stop(u, "write_now", a["why"], per_ruling=a.get("per_ruling"),
                   deadline_s=getattr(C, "ACCOUNT_STOP_DEADLINE_S", 300))   # the account end's own deadline
        rows += [{"unit": x.get("unit"), "ok": x.get("ok", True), "said": x.get("said")} for x in r.get("units", ())]
        rows += [{"unit": c, "ok": True, "said": "cancelled before start"} for c in r.get("cancelled", ())]
    out = {"ok": bool(rows) and all(x["ok"] for x in rows), "units": rows}
elif a["do"] == "probe":        # read only: the code there holds each function that the acts above call
    import account_end as AE, control as C, left_open_continue as LOC, stop_resume as SR
    has = {k: callable(getattr(mod, f, None)) for k, mod, f in (("order_runs", C, "order_runs"), ("stop", C, "stop"),
           ("kick_waiting", LOC, "kick_waiting"), ("store_runs", AE.Orders, "store_runs"), ("sr_kick", SR, "kick"))}
    out = {"ok": all(has.values()), "has": has, "echo": a.get("echo")}
elif a["do"] == "route":        # the account new processes start on there (per-process accounts): read it, or set it
    import account_route as AR
    if a.get("set"):
        bad = None if a["set"] == AR.login() else AR.vault_problem(a["set"])
        ok, dead = AR.login_answers(a["set"]) if not bad and hasattr(AR, "login_answers") else (None, "")
        if bad:
            out = {"ok": False, "why": bad}
        elif ok is False:
            out = {"ok": False, "dead": True, "why": "the login of %s there is dead: %s" % (a["set"], dead)}
        else:
            out = {"ok": True, "route": AR.write_route(a["set"], a.get("why") or "", by="plan")}
    else:
        r = AR.read_route()
        out = {"ok": True, "route": r, "usable": bool(r) and AR.usable(r["account"]), "login": AR.login()}
elif a["do"] == "guard":        # the end of an account there, per process (account_actuator.route_guard)
    import account_actuator as ACT
    g = ACT.route_guard(ACT.levelled(ACT.meter_now()), {"account_end": {"emergency_pct": a["emergency_pct"]}})
    import account_route as AR      # the login that the route there names still works, else the route moves (mend)
    dead = AR.mend() if hasattr(AR, "mend") else {}
    out = {"ok": True, "guard": {**(g or {}), "dead_logins": dead} if dead else g}
elif a["do"] == "kick":         # the continuations that waited for the switch, and the runs a stop killed there
    import left_open_continue as LOC, stop_resume as SR
    out = {"ok": True, "said": "%s; %s" % (SR.kick(plan_dir=a["plan_dir"]), LOC.kick_waiting(plan_dir=a["plan_dir"]))}
print("REMOTE_STEP " + json.dumps(out))
"""


def remote_step(alias, args, timeout, runner=None):
    """One act of REMOTE_STEP on the machine behind `alias`. -> (ok, its answer dict or the cause as text). Its answer
    is the one line that starts REMOTE_STEP: a run that printed none did not answer (could not look)."""
    try:
        r = (runner or subprocess.run)(SSH + [alias, REMOTE_PY % shlex.quote(json.dumps(args))], input=REMOTE_STEP,
                           capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError) as e:
        return False, "%s: %s" % (type(e).__name__, e)
    got = [ln[len("REMOTE_STEP "):] for ln in r.stdout.splitlines() if ln.startswith("REMOTE_STEP ")]
    if r.returncode != 0 or not got:
        return False, fulltext.fit((r.stderr or r.stdout).strip(), 300, tail=True) or "exit %d, no answer" % r.returncode
    try:
        ans = json.loads(got[-1])
    except ValueError as e:
        return False, "its answer is no JSON (%s)" % e
    return bool(ans.get("ok")), ans


def probe_machine(alias, echo=""):
    """Read only: does the machine behind `alias` hold the functions of REMOTE_STEP, and does `echo` come back whole?"""
    return remote_step(alias, {"do": "probe", "echo": echo}, SSH_DEADLINE_S)


def order_machine(alias, units, text):
    """The save order at the line to each live run of the machine behind `alias` (its store's runs and `units`)."""
    ok, ans = remote_step(alias, {"do": "order", "units": list(units or []), "text": text}, SSH_DEADLINE_S)
    return ok, (("act %s to %s" % (ans.get("act"), ", ".join(ans.get("units") or []) or "no run")) if ok else
                ans if isinstance(ans, str) else json.dumps(ans))


def stop_machine_runs(alias, units, why, per_ruling=None):
    """`pipe stop U --write-now` on the machine behind `alias`, for each of `units`: its trial voided, the order said
    by its hook, the kill at the account end's own write-now deadline (control.ACCOUNT_STOP_DEADLINE_S); a run that saved a
    LEFT OPEN note is carried on (control.carry_stop)."""
    ok, ans = remote_step(alias, {"do": "stop", "units": list(units or []), "why": why, "per_ruling": per_ruling},
                          SSH_DEADLINE_S)
    if isinstance(ans, str):
        return False, ans
    return ok, "; ".join("%s: %s" % (x.get("unit"), x.get("said")) for x in ans.get("units") or []) or "no unit"


def kick_machine(alias):
    """stop_resume.kick and left_open_continue.kick_waiting on the machine behind `alias`, each reading its own notice
    there for headroom: the runs a stop killed there (stop_resume parks them while no account has headroom, and their
    return step kicks it only once) and the continuations that waited for its switch. This machine's own pass runs the
    same two (account_actuator.resume_stopped_runs)."""
    ok, ans = remote_step(alias, {"do": "kick", "plan_dir": REMOTE_DIR}, SSH_DEADLINE_S)
    return ok, (ans.get("said") if isinstance(ans, dict) else ans)


def switch_machine(alias, name, account, step=None):
    """Switch the machine behind `alias` (machine name `name`) to `account`. First per process: the route there names
    `account`, so new processes start on it and no window closes (design/specs/2026-12-20-per-process-accounts). Only
    when that machine refuses the route (its vault of `account` cannot carry a process, or its code has no route step):
    the switcher's own non-interactive verb, which closes every Claude window there and relaunches its Fleet.
    -> (ok, its words)."""
    ok, ans = (step or remote_step)(alias, {"do": "route", "set": account,
                                            "why": "the account plan's switch of %s" % name}, SSH_DEADLINE_S)
    if ok:
        return True, "route: new Claude processes on %s start on %s; no window stopped" % (name, account)
    if isinstance(ans, dict) and ans.get("dead"):       # `use` would close every window there for a login that fails
        return False, ans.get("why")
    return fleet_machine(alias, name, account)


def fleet_machine(alias, name, account):
    """`claude-account use <account> --confirm <name>` on the machine behind `alias`: the switcher's own
    non-interactive verb. It closes every Claude window there, moves the machine login to `account` and relaunches its
    Fleet (the Fleet windows start with no route and run on the login). stdin is /dev/null: on 2026-12-21 the
    interactive switcher over ssh hung waiting for the machine name to be typed. -> (ok, its words)."""
    cmd = "PATH=$HOME/.local/bin:$PATH claude-account use %s --confirm %s" % (shlex.quote(account), shlex.quote(name))
    try:
        r = subprocess.run(SSH + [alias, cmd], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           timeout=1800)  # budget: class=call
    except (OSError, subprocess.SubprocessError) as e:
        return False, "%s: %s" % (type(e).__name__, e)
    return r.returncode == 0, (fulltext.fit((r.stdout + r.stderr).strip(), 300, tail=True) or "exit %d" % r.returncode)
