#!/usr/bin/env python3
"""run_host.py - where a detached list run starts: this machine, or SteveDesktop over ssh.

Boundary page: design/specs/2026-11-24-run-on-steve/boundary.md. Pure: plan(), stop_argv(), record() and parse_unit()
read only their arguments; read_facts() and remote_status() are the functions that touch the network.

The route (measured 2026-11-24): the host's OWN detached_helper.py in ~/rm/bench, reached through the WSL door with
~/.local/bin on PATH. It makes the clone, the footer, the run record, the finish note and the publish there. This side
copies the brief over (stdin), runs that launch, and keeps a record that names host, unit and item.
plan(host, item, brief_path, facts, model, budget, ...) -> {"verdict": LOCAL|REMOTE|REFUSED|COULD NOT LOOK, "why", "argv"}
"""
import json
import os
import re
import shlex
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Utils"))
if __package__:
    from . import game_names
else:
    import game_names

LOCAL_NAMES = ("archmagi", "local", "")
# lower-case name -> ssh target. The bare alias `stevedesktop` lands in Windows PowerShell; WSL is this door.
HOSTS = {"stevedesktop": "mandrake@stevedesktop-wsl"}
STOP_HOSTS = {**HOSTS, "archmagi": "archmagi-wsl"}
NAMES = {k: names[1] for k, names in game_names.MACHINE_NAMES.items()}   # the stored name (a record's `host`, a setting's row)
show = game_names.show_machine                     # the name a line prints
PUSH_ALIAS = "github-rimmandrake-write"            # the host's ssh alias of the write key (its push route)
LOGIN = "export PATH=$HOME/.local/bin:$PATH; "     # claude and claude-account are on PATH only in a login shell
BENCH = "~/rm/bench"                               # the host's own seat clone: its launcher makes the run's clone
BRIEFS = "~/rm/list_briefs"
SYNC_RC = 75                                       # the exit code of a remote command whose `./sync` failed (EX_TEMPFAIL)
SYNC_FAILED = "COULD NOT LAUNCH: the host's seat clone could not sync"
LAUNCHER = "src/RimMandrake/rimflow/detached_helper.py"
LANE_CLONES = tuple(game_names.lane_clone(l) for l in game_names.letters_on("stevedesktop"))   # the test lane's own clones: a session writing there pauses the lane
FACTS = ("reachable", "claude", "account", "picked_account", "push", "launcher", "clone", "free_gb")
LIVE_UNIT = ("active", "activating", "reloading", "deactivating")
FAILED_LAUNCH = {"refused": 2, "launch_failed": 1}


def _norm(host):
    return game_names.machine_key(host) or (host or "").strip().lower()


def door(host):
    return HOSTS.get(_norm(host))


def clone_of(item):
    """The clone the host's launcher makes for a run of `item` (detached_helper's pool clone), as its fast-pool path. On a
    host with two disks a helper's clone stands under the large volume's pool instead (work_disk); this path then names
    the item's clone and its lock, not its disk."""
    return "~/rm/runs/clones/%s.det" % item


def _lane_clone(path):
    p = str(path).replace("\\", "/").rstrip("/")
    return any(p.endswith("/" + c) or p.endswith(c) and p.startswith("~") for c in LANE_CLONES)


def _ssh(target, cmd):
    return ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", target, LOGIN + cmd]


def in_bench(cmd):
    """`cmd` run in the host's seat clone after `./sync` has made it level with origin/main; when the sync fails, `cmd`
    does not run: the command prints SYNC_FAILED and exits SYNC_RC. The one text for every remote launch (a detached
    run here, a lane bundle in work_bundle.remote_argv)."""
    return "cd %s && { ./sync || { echo %s; exit %d; }; } && %s" % (BENCH, shlex.quote(SYNC_FAILED), SYNC_RC, cmd)


def plan(host, item, brief_path, facts, model="sonnet", budget=None, seat="BENCH", next_act_owner=None, env=(), effort=None,
         by_program=None, despite_load=None, despite_park=None, despite_off=None, ordered_fix=None, why_chosen=None,
         role_unit=None):
    """`role_unit`: the caller's RM_ROLE_UNIT (a launched run), set on the host's launcher. An ssh login carries none of
    this machine's environment, so without it the host's launcher read `--seat BENCH` as the Conductor window and gave
    a launched run's launch the Conductor's launch order (detached_helper.launch_order; line
    RIMMANDRAKE_THE_CONDUCTOR_S_LAUNCH_ORDER_OF_5A1EF942F55E). With it the host decides who launched as this machine
    does (principal.who)."""
    h = _norm(host)
    if h in LOCAL_NAMES:
        return {"verdict": "LOCAL", "why": "this machine", "argv": []}
    if h not in HOSTS:
        return {"verdict": "REFUSED", "why": "unknown host %r (known: Archmagi, %s)" % (host, ", ".join(map(show, HOSTS))), "argv": []}
    if budget is None:
        return {"verdict": "REFUSED", "why": "a spend cap is required: --budget-usd <USD>, or 0 for none", "argv": []}
    facts = facts or {}
    unread = [k for k in FACTS if facts.get(k) is None]
    if unread:
        return {"verdict": "COULD NOT LOOK", "why": "could not read: " + ", ".join(unread), "argv": []}
    if facts["reachable"] is False:
        return {"verdict": "COULD NOT LOOK", "why": "%s is not reachable" % show(host), "argv": []}
    if facts["account"] != facts["picked_account"]:
        return {"verdict": "REFUSED", "why": "login %s is not the pick %s" % (facts["account"], facts["picked_account"]),
                "argv": []}
    if not facts["push"]:
        return {"verdict": "REFUSED", "why": "no push route (%s) on %s" % (PUSH_ALIAS, show(host)), "argv": []}
    if not facts["launcher"]:
        return {"verdict": "REFUSED", "why": "%s has no %s/%s" % (show(host), BENCH, LAUNCHER), "argv": []}
    if _lane_clone(facts["clone"]):
        return {"verdict": "REFUSED", "why": "clone %s is the test lane's own" % facts["clone"], "argv": []}
    q = shlex.quote
    brief = "%s/%s.md" % (BRIEFS, re.sub(r"[^A-Za-z0-9_.-]", "-", item))
    launch = ["python3", LAUNCHER, "launch", "--seat", seat, "--item", item, "--brief-file", brief, "--model", model,
              "--budget-usd", "%g" % budget]
    if next_act_owner:
        launch += ["--next-act-owner", next_act_owner]
    if by_program:      # the program that launched it here: the host's launcher admits it as that program's
        launch += ["--by-program", by_program]
    if despite_load:    # the host's launcher holds a hand launch over its own load line; the reason passes it there
        launch += ["--despite-load", despite_load]
    if despite_park:    # the host's launcher refuses a hand launch of a parked ticket; the Conductor's reason passes it
        launch += ["--despite-park", despite_park]
    if despite_off:     # the host's control refuses a launch while `all` is off; the Conductor's reason passes it there
        launch += ["--despite-off", despite_off]
    if ordered_fix:     # the host's control refuses a run of a switched-off mod; the owner's order passes it there
        launch += ["--ordered-fix", ordered_fix]
    if effort:          # else the host's own launcher states its table's level (rimflow/effort.py)
        launch += ["--effort", effort]
    if why_chosen:      # the router's or caller's reason for this start: carried to the host's record and journal
        launch += ["--why-chosen", why_chosen]
    for kv in env or ():
        launch += ["--env", kv]
    # ~ stays unquoted so the host's shell expands it; every other word is quoted
    caller = "RM_ROLE_UNIT=%s " % q(role_unit) if (role_unit or "").strip() else ""
    cmd = "mkdir -p %s && cat > %s && %s" % (BRIEFS, brief, in_bench(caller + " ".join(
        w if w.startswith("~/") else q(w) for w in launch)))
    return {"verdict": "REMOTE", "why": "launch on %s in %s" % (show(host), facts["clone"]), "argv": _ssh(HOSTS[h], cmd),
            "stdin_path": brief_path}


def put_file(host, name, text, runner=subprocess.run):
    """Write `text` to BRIEFS/<name> on `host` (a blind judge's sealed section travels beside its brief: stage_host).
    -> (the file's absolute path on the host, None) or (None, why it could not be written)."""
    target = door(host)
    if not target:
        return None, "no ssh door to %s" % show(host)
    name = re.sub(r"[^A-Za-z0-9_.-]", "-", name)
    cmd = "mkdir -p %s && cat > %s/%s && echo \"%s/%s\"" % (BRIEFS, BRIEFS, name, BRIEFS.replace("~", "$HOME", 1), name)
    try:
        r = runner(_ssh(target, cmd), input=text, capture_output=True, text=True, timeout=120)  # budget: class=ssh (hang guard)
    except (OSError, subprocess.SubprocessError) as e:
        return None, "writing %s on %s: %s: %s" % (name, show(host), type(e).__name__, e)
    path = (r.stdout or "").strip().splitlines()[-1:] if r.returncode == 0 else []
    if not path or not path[0].startswith("/"):
        return None, "writing %s on %s exited %s: %s" % (name, show(host), r.returncode, ((r.stderr or "") + (r.stdout or "")).strip())
    return path[0], None


def parse_unit(text):
    m = re.search(r"^DETACHED (\S+)", text or "", re.M)
    return m.group(1) if m else None


def record(host, item, unit, model, budget, now=None, seat="BENCH", next_act_owner=None, env=None, account=None, attempt=None):
    """The run record on this machine for a run that lives on `host`: the host's own record holds its end state. env:
    the launch's RM_ variables, kept as a local run's record keeps them, so a reader here places the run on its mod and
    stage (maturation_now reads RM_CONTROL_MOD and RM_CONTROL_STAGE; design/specs/2026-11-29-stage-host)."""
    rec = {"unit": unit, "item": item, "host": host, "status": "running", "at": time.time() if now is None else now,
           "model": model, "budget_usd": budget, "seat": seat, "remote": True,
           "account": account, "attempt": attempt}
    if next_act_owner:
        rec["next_act_owner"] = next_act_owner
    if env:
        rec["env"] = dict(env)
    return rec


def bind_account(picked, reader=None):
    """The host's login at pickup. Unknown is never a match to a requested account."""
    if reader is None:
        import account_live

        reader = lambda: account_live.name_of(account_live.read())
    account = reader() or None
    if picked and picked != account:
        return None, "live account %s is not the picked account %s" % (account or "UNMEASURED", picked)
    return account, None


def lookup_attempt(host, attempt, runner=subprocess.run):
    """A lost SSH reply can recover a run by its stable attempt key."""
    import probe_result as PR

    target = door(host)
    if not target or not re.fullmatch(r"[A-Za-z0-9_-]+", attempt or ""):
        return PR.could_not_look("missing host door or invalid attempt key")
    py = ("import json,sys; sys.path.insert(0,'src/RimMandrake/rimflow'); import detached_helper as D; "
          "keys=('unit','attempt','account','status','ended','why'); unreadable=[]; "
          "record=next(({k:r.get(k) for k in keys} for r in D.all_records(unreadable=unreadable.append) "
          "if not r.get('host') and r.get('attempt')==%r), None); "
          "print(json.dumps(record)); sys.exit(5 if record is None and unreadable else 0)" % attempt)
    cmd = "cd %s && python3 -c %s" % (BENCH, shlex.quote(py))
    try:
        answer = runner(_ssh(target, cmd), stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
        if answer.returncode:
            return PR.could_not_look((answer.stderr or "the host lookup failed").strip())
        record = json.loads(answer.stdout.splitlines()[-1])
    except (OSError, subprocess.SubprocessError, ValueError, IndexError) as exc:
        return PR.could_not_look(str(exc))
    if record is None:
        return PR.empty()
    if not isinstance(record, dict) or record.get("attempt") != attempt or not record.get("unit"):
        return PR.could_not_look("the host returned an invalid attempt record")
    return PR.value(record)


def _state_cmd(unit):
    py = ("import json,sys; sys.path.insert(0,'src/RimMandrake/rimflow'); import detached_helper as D, role_launch as RL; "
          "print(json.dumps({'active':RL.unit_state(%r),'record':D.read_record(%r)}))" % (unit, unit))
    return "cd %s && python3 -c %s" % (BENCH, shlex.quote(py))


def remote_status(rec, runner=subprocess.run, now=None):
    """-> (status, host record or None). A missing old receipt is a failed launch. A failed read leaves the result
    unknown. A dead unit returns the host's terminal record status when available."""
    import detached_helper as D

    target = door(rec.get("host"))
    if not target:
        return D.UNIT_COULD_NOT_LOOK, None
    now = time.time() if now is None else now
    unit = rec["unit"]
    if rec.get("pending_receipt"):
        known = lookup_attempt(rec["host"], rec.get("attempt"), runner=runner)
        if known.kind == "could_not_look":
            return D.UNIT_COULD_NOT_LOOK, None
        if known.kind == "empty":
            if now - (rec.get("at") or 0) < D.LAUNCH_GRACE_S:
                return "launching", None
            return "launch_failed", None
        if known.value.get("status") in FAILED_LAUNCH:
            return known.value["status"], known.value
        unit = known.value["unit"]
    try:
        r = runner(_ssh(target, _state_cmd(unit)), capture_output=True, text=True, timeout=60,
                   stdin=subprocess.DEVNULL)
        d = json.loads((r.stdout or "").strip().splitlines()[-1]) if r.returncode == 0 else None
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        d = None
    if not isinstance(d, dict):
        return D.UNIT_COULD_NOT_LOOK, None
    host_rec = d.get("record") if isinstance(d.get("record"), dict) else None
    if d.get("active") in LIVE_UNIT:
        return "running", host_rec
    if d.get("active") not in D.DEAD_STATES:
        return D.UNIT_COULD_NOT_LOOK, None
    if host_rec and host_rec.get("status") == "launching" and now - (host_rec.get("at") or 0) < D.LAUNCH_GRACE_S:
        return "launching", host_rec
    if host_rec and host_rec.get("status") and host_rec["status"] not in ("launching", "running"):
        return host_rec["status"], host_rec
    return "dead", host_rec


def live_units(host, runner=subprocess.run):
    """-> the host's count of live rm-detached-* Claude units (its -return bookkeeping units left out), every run there
    whoever launched it, or None when the host cannot be read (could not look is no room, never zero)."""
    target = door(host)
    if not target:
        return None
    try:
        r = runner(_ssh(target, "systemctl --user list-units 'rm-detached-*' --state=active --no-legend --plain"),
                   capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    except Exception:  # noqa: BLE001
        return None
    if r.returncode:
        return None
    return sum(1 for ln in (r.stdout or "").splitlines()
               if ln.split() and ln.split()[0].startswith("rm-detached-") and not ln.split()[0].endswith("-return.service"))


def host_gate(host, runner=subprocess.run):
    """-> (True | False | None, its line): the host's own account gate (`./acct can-use` in its seat clone), the gate its
    launcher asks before it starts a run. True: a new run may start (exit 0 yes, or 5 NONE: it follows no plan, and its
    launcher refuses nothing). False: the gate says NO (exit 1: a drain, a stop, a refusing decision). None: could not
    look (exit 2, any other exit, no door, no answer), which the lane reads as no room. One ssh, about 0.5 s (measured
    2026-11-26 6:50 PM PST)."""
    target = door(host)
    if not target:
        return None, "no ssh door to %s" % show(host)
    try:     # timeout: a hang guard (a hung ssh holds the tick with no end); longest 0.52 s, measured 2026-11-26
        r = runner(_ssh(target, "cd %s && ./acct can-use" % BENCH), capture_output=True, text=True, timeout=60,
                   stdin=subprocess.DEVNULL)
    except Exception as e:  # noqa: BLE001
        return None, "%s: %s" % (type(e).__name__, e)
    line = (((r.stdout or "").strip() or (r.stderr or "").strip()).splitlines() or ["no output"])[-1].strip()
    if r.returncode in (0, 5):
        return True, line
    if r.returncode == 1:
        return False, line
    return None, "`./acct can-use` on %s exited %s: %s" % (show(host), r.returncode, line)


# budget: danger=a Conductor log that is trimmed or rotated would have every old host run announced again as new, since
# budget: the host's record folder only grows (35 records in 2 days on SteveDesktop, 2026-11-25); ends no work: a run
# budget: older than this is still in the host's record and `rimflow show`
RELAY_WINDOW_S = 7 * 86400
RELAY_HEAD = "DETACHED RUN ENDED"
# budget: danger=a trimmed or new Conductor log has every host end of RELAY_WINDOW_S relayed again as new, and each one's
# budget: wake carries its whole message: 240 ends, 607,448 characters in one wake, measured 2026-11-29 on SteveDesktop's
# budget: real records against a log that lacked them; ends no work: an older end still gets its log line (the record),
# budget: and the beat that relays a fresh end runs every 5 min (rm-run-alive.timer), 72 beats inside this window
WAKE_WINDOW_S = 6 * 3600
# The fields of the host's own hand-off record of a run end that this machine's journal copies (design.md §7, "A writer on
# SteveDesktop"): the copy keeps the host's kind, outcome, reason and ticket state, so it routes as it routed there.
END_FIELDS = ("key", "kind", "outcome", "reason", "ticket", "ticket_state", "about", "evidence", "to")
# The host's finished records since a time, with the run's report tail for a record that holds no line text (records
# from before conductor_text). The host's own code reads them: one ssh, no model. A run that closed its own ticket
# (its record's quiet_end, detached_helper.self_closed) is left out: it reports to nobody, here as on its own host.
_ENDS_PY = (
    "END_FIELDS=%s\n" % repr(END_FIELDS).replace("%", "%%") +
    "import json,sys; sys.path.insert(0,'src/RimMandrake/rimflow'); import detached_helper as D, role_launch as RL\n"
    "try:\n"
    "    import handoff_record as HR\n"
    "    ER={}\n"
    "    for h in HR.state(HR.read_events()).values():\n"
    "        if h.get('writer')=='detached_helper' and str(h.get('about') or '').startswith('run:'): ER.setdefault(h['about'][4:],h)\n"
    "except Exception: ER={}\n"
    "out=[]\n"
    "for r in D.all_records():\n"
    "    if r.get('status')!='finished' or not isinstance(r.get('ended'),(int,float)) or r['ended']<%r: continue\n"
    "    if r.get('quiet_end'): continue\n"
    "    x={k:r.get(k) for k in ('unit','item','seat','status','at','ended','result','tokens','out','owed_close',"
    "'filing_refusals','conductor_text')}\n"
    "    x['wake_step']=next((s for s in (r.get('steps') or []) if isinstance(s,str) and s.startswith('wake')),None)\n"
    "    h=ER.get(r.get('unit'))\n"
    "    x['end_record']={k:h.get(k) for k in END_FIELDS} if h else None\n"
    "    if not x['conductor_text']:\n"
    "        try: x['tail']=' '.join(D.run_report(r, RL.read_result({'out':r.get('out') or '','err':r.get('err') or ''})).split())\n"
    "        except Exception as e: x['tail']='report UNMEASURED (%%s: %%s)'%%(type(e).__name__,e)\n"
    "    out.append(x)\n"
    "print(json.dumps(out))\n")


def host_ends(host, since, runner=subprocess.run):
    """-> the host's finished run records that ended at `since` or later (a list, [] when none), or None when the host
    cannot be read (could not look is never "no ends")."""
    target = door(host)
    if not target:
        return None
    try:
        r = runner(_ssh(target, "cd %s && python3 -c %s" % (BENCH, shlex.quote(_ENDS_PY % float(since)))),
                   capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)  # budget: class=ssh (hang guard)
        d = json.loads((r.stdout or "").strip().splitlines()[-1]) if r.returncode == 0 else None
    except Exception:  # noqa: BLE001
        return None
    return d if isinstance(d, list) else None


# The whole last message of named host runs, read by the host's own run-end wake reader (run_end_wake.report_of), so
# the wake here carries what its result file there says. One ssh, no model; a unit that it cannot read says why.
_REPORTS_PY = (
    "import json,sys; sys.path.insert(0,'src/RimMandrake/rimflow'); import detached_helper as D, run_end_wake as W\n"
    "out={}\n"
    "for u in %r:\n"
    "    try:\n"
    "        r=D.read_record(u) or {}\n"
    "        out[u]=W.report_of({'unit':u,'result':r.get('out')})\n"
    "    except Exception as e: out[u]={'status':'could_not_look','text':'','why':'%%s: %%s'%%(type(e).__name__,e)}\n"
    "print(json.dumps(out))\n")


def host_reports(host, units, runner=subprocess.run):
    """-> {unit: run_end_wake report} for the host's runs, or None when the host cannot be read."""
    target = door(host)
    if not target:
        return None
    if not units:
        return {}
    try:
        r = runner(_ssh(target, "cd %s && python3 -c %s" % (BENCH, shlex.quote(_REPORTS_PY % list(units)))),
                   capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)  # budget: class=ssh (hang guard)
        d = json.loads((r.stdout or "").strip().splitlines()[-1]) if r.returncode == 0 else None
    except Exception:  # noqa: BLE001
        return None
    return d if isinstance(d, dict) else None


def wakes_here(x):
    """A host run whose end wakes the Conductor window on this machine: a run of the Conductor's seat whose host finish
    wanted a wake and found no live window there (its wake step), or a record from before the wake step was kept. A scan
    run, a run that reports to its launching run, another seat's run, or one that the host's own window took: no wake."""
    step = x.get("wake_step")
    return x.get("seat") == "BENCH" and (step is None or step.startswith("wake none: no live")
                                         or step.startswith("wake FAILED"))


def _default_waker():
    import conductor_log_guard
    if conductor_log_guard.under_test():
        return None
    import run_end_wake
    return run_end_wake.post


def relay_wakes(host, ends, runner=subprocess.run, waker=None):
    """Post the run-end wake here for each of the host's ended runs, with its whole last message read on the host
    (host_reports). A report that cannot be read still wakes the window: it says COULD NOT LOOK with the host's path and
    the cause, and holds the run's short log line (end_line). Never raises. -> its lines."""
    waker = waker or _default_waker()
    if waker is None:
        return "\n  wake: skipped under a selftest"
    got = host_reports(host, [x["unit"] for x in ends], runner)
    out = []
    for x in ends:
        u = x["unit"]
        where = "%s:%s" % (show(host), x.get("out") or "UNMEASURED (no result path in the host record)")
        rep = (got or {}).get(u)
        if not isinstance(rep, dict) or rep.get("status") not in ("value", "empty", "failed", "could_not_look"):
            rep = {"status": "could_not_look", "text": "",
                   "why": "%s: the host's report of this run could not be read over ssh (%s)" % (
                       where, "the host could not be read" if got is None else "no report for this unit")}
        if rep["status"] == "could_not_look" and not rep.get("text"):
            rep = dict(rep, text="its short Conductor log line: " + end_line(host, x))
        owed = "\n".join(y for y in [x.get("owed_close") or ""] + list(x.get("filing_refusals") or []) if y)
        try:
            p = waker(u, x.get("result") or "UNMEASURED", where, x.get("item"), owed, report=rep)
            out.append("wake %s: %s" % (u, p or "none: no live Conductor window (the log line stands)"))
        except Exception as e:  # noqa: BLE001 - the log line is the record
            out.append("wake %s FAILED: %s: %s" % (u, type(e).__name__, e))
    return "".join("\n  " + y for y in out)


def end_line(host, x):
    """The Conductor log text for a host run's end: the host's own line text (its finish keeps it in conductor_text),
    else one made from its record, in the shape detached_helper.finish writes. The machine stands at its head, before the
    outcome: the window shows a cut line, and the paths in the text are on that machine."""
    if x.get("conductor_text"):
        head, colon, rest = x["conductor_text"].partition(": ")
        return "%s on %s%s%s" % (head, show(host), colon, rest)
    import fulltext
    host = show(host)
    tok = x.get("tokens")
    took = int(x["ended"] - x["at"]) if isinstance(x.get("at"), (int, float)) else "UNMEASURED"
    owed = (" OWED: %s." % x["owed_close"]) if x.get("owed_close") else ""
    refused = "".join(" %s." % y for y in (x.get("filing_refusals") or []))
    return ("%s on %s (%s seat) on %s: %s, %s s, %s weighted tokens. %s. Output %s:%s. READ: rimflow show %s.%s%s"
            % (x.get("unit"), x.get("item"), x.get("seat"), host, x.get("result") or "UNMEASURED", took,
               "{:,}".format(tok) if isinstance(tok, (int, float)) else "UNMEASURED",
               fulltext.clip(x.get("tail"), 200, "%s:%s" % (host, x.get("out"))) or "-", host, x.get("out"),
               x.get("item"), owed, refused))


def _class_relayed(x, now):
    """The class that the host's finish kept on the record (detached_helper._class_end), written beside this machine's
    line; a record without one is classed from its own words. Never raises (design/specs/2026-12-04-run-end-class)."""
    try:
        import run_end_class as REC
        c = x.get("end_class") if isinstance(x.get("end_class"), dict) else None
        facts = {"kind": "relayed", "unit": x.get("unit"), "item": x.get("item"), "status": x.get("result"),
                 "owed": x.get("owed_close"), "refusals": x.get("filing_refusals") or [],
                 "report": {"status": "value", "text": str(x.get("tail") or "")}, "item_state": None}
        if c and c.get("class") in (REC.QUIET, REC.READ):
            REC.note_end(dict(facts, given=c), True, now)
        else:
            REC.note_end(facts, True, now)
    except Exception:  # noqa: BLE001 - classing changes no delivery
        pass


def _journal_ends():
    """-> the units whose run end the hand-off journal holds: a live launcher writes no DETACHED RUN ENDED line for a
    record that a program takes (handoff_record.old_line_owed, design.md §7 step 3), so the log alone would relay the
    same end, and post its wake, at every beat. A journal that cannot be read adds nothing (the log still counts)."""
    try:
        import handoff_record as HR
        return {str(r.get("about"))[4:] for r in HR.state(HR.read_events()).values()
                if r.get("writer") == "detached_helper" and str(r.get("about") or "").startswith("run:")}
    except Exception:  # noqa: BLE001 - the relay never fails on the journal
        return set()


def copy_end_record(host, x, text, now):
    """Copy the host's own hand-off record of a run end into this machine's journal, beside its relayed line (design.md
    §7, "A writer on SteveDesktop"): the host's kind, outcome, reason and ticket state, the relayed line as its text, so
    the census matches the line to it. The copy is settled at once: the host's receiver acts on the host's record, and
    no program here acts on the same end twice. -> the copy, or None (no host record, or it could not be written: then
    conductor_line reads the line itself, as before). Never raises."""
    h = x.get("end_record")
    if not isinstance(h, dict) or not h.get("kind"):
        return None
    try:
        import handoff_record as HR
        raw = {k: h.get(k) for k in ("kind", "outcome", "reason", "ticket", "ticket_state", "about", "evidence")}
        raw.update(writer="detached_helper", text="%s: %s" % (RELAY_HEAD, text))
        when = x.get("ended") if isinstance(x.get("ended"), (int, float)) else now
        rec, what = HR.shadow_write(raw, now=when, once_per_run=True)
        if rec and not rec.get("settled"):
            HR.settle(rec["key"], "Conductor", "copy of %s's record %s of this run end: its receiver %s acts there"
                      % (show(host), h.get("key") or "-", h.get("to") or "-"))
        return rec
    except Exception:  # noqa: BLE001 - the relayed line is the delivery
        return None


def relay_ends(host, now=None, runner=subprocess.run, log_path=None, waker=None):
    """Each run that ended on `host` in the last RELAY_WINDOW_S and has no DETACHED RUN ENDED line in this machine's
    Conductor log gets one (the host's own finish cannot write it: the log is on this machine). A new line of a run that
    wakes here (wakes_here) and ended inside WAKE_WINDOW_S also posts ONE run-end wake on this machine (relay_wakes,
    run_end_wake.post or `waker`) with the host's whole last message, and that wake is posted BEFORE any line is written,
    so the window never wakes for the line of an end whose wake is still to come (run_end_wake._wake_carries). The host's
    finish posts to the host's own wake folder, where no Conductor window waits
    (RIMMANDRAKE_WAKE_CONDUCTOR_ON_STEVEDESKTOP_RUN_END_FOUR_UNSEEN). -> (rc, text): 0 looked (n written, maybe none),
    2 unknown host, 5 could not look (nothing written)."""
    import detached_helper as D
    now = time.time() if now is None else now
    if not door(host):
        return 2, "relay ends: unknown host %r" % host
    host = show(host)     # its name in every line, whatever name the caller used
    path = log_path or D.conductor_log_path()
    seen = set()
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                fields = line.partition(RELAY_HEAD + ": ")[2].split(maxsplit=1)
                if fields:
                    seen.add(fields[0].removesuffix(":"))
    except FileNotFoundError:
        pass
    except OSError as e:
        return 5, "relay ends: COULD NOT LOOK at the Conductor log %s: %s" % (path, e)
    seen |= _journal_ends()
    ends = host_ends(host, now - RELAY_WINDOW_S, runner)
    if ends is None:
        return 5, "relay ends: COULD NOT LOOK at %s's run records (ssh)" % host
    new = []
    for x in sorted(ends, key=lambda y: y.get("ended") or 0):
        if x.get("unit") and x["unit"] not in seen:
            seen.add(x["unit"])
            new.append(x)
    woke = [x for x in new if wakes_here(x) and now - (x.get("ended") or 0) <= WAKE_WINDOW_S]
    said = relay_wakes(host, woke, runner, waker) if woke else ""
    for x in new:
        text = end_line(host, x)
        D.conductor_line(text, now, path, head=RELAY_HEAD, record=copy_end_record(host, x, text, now))
        _class_relayed(x, now)
    return 0, "relay ends: %s: %d ended in %d days, %d new line(s) in %s%s%s" % (
        host, len(ends), RELAY_WINDOW_S // 86400, len(new), path, "".join("\n  " + x["unit"] for x in new), said)


def stop_argv(rec, mode="at_easy_spot", why="stopped from Archmagi", end=False, idem=None, options=()):
    """The host's own `./pipe stop <unit>` for a remote run (control.remote_stop runs it). end: the stop ends the work
    (`--end`; named only when set, so a host on older code still takes the default stop)."""
    target = door(rec.get("host"))
    if not target:
        raise ValueError("record names no known host: %r" % rec.get("host"))
    return scope_stop_argv(rec["host"], rec["unit"], mode, why, end=end, idem=idem, options=options)


STOP_HERE = "RM_STOP_HERE"     # set on a host's own stop that a scope stop sent: that stop reaches only its own runs


def scope_stop_argv(host, target, mode="at_easy_spot", why="stopped from Archmagi", end=False, idem=None, options=()):
    """The host's own `./pipe stop <target>` for a stop of an item or a scope (control.host_stops runs it), with
    STOP_HERE set so the host sends no stop on to another machine. Its own seat clone, no ./sync: a stop never waits on a
    sync. Raises ValueError for a host with no stop door."""
    t = STOP_HOSTS.get(_norm(host))
    if not t:
        raise ValueError("no ssh stop door to host %r" % host)
    args = ["./pipe", "stop", target, "--" + mode.replace("_", "-"), "--why=" + why]
    if end:
        args.append("--end")
    if idem:
        args.append("--idem=" + idem)
    return _ssh(t, "cd %s && %s=1 %s" % (BENCH, STOP_HERE, shlex.join([*args, *options])))


def stop_options(deadline, owner_said, per_ruling):
    return [f"{flag}={value}" for flag, value in (("--deadline", deadline), ("--owner-said", owner_said),
                                                ("--per-ruling", per_ruling)) if value is not None]


def peer_end_receipts(units, here, runner=subprocess.run):
    """Read terminal receipts for old orders whose unit is absent from this host's store."""
    ends = {}
    for host in sorted(STOP_HOSTS.keys() - {_norm(here)}):
        ends.update(_ended_units(host, units, runner))
    return ends


def _ended_units(host, units, runner):
    """Read end receipts for named units from the host's local store. An unreadable receipt proves no end."""
    target = STOP_HOSTS.get(_norm(host))
    if not target or not units:
        return {}
    py = ("import json,sys; sys.path.insert(0,'src/RimMandrake/rimflow'); import control as C; "
          "units=json.load(sys.stdin); "
          "print(json.dumps({u:r['ended_at'] for u in units if (r:=C.run_state(u)) and r['ended_at'] is not None}))")
    cmd = "cd %s && python3 -c %s" % (BENCH, shlex.quote(py))
    try:
        answer = runner(_ssh(target, cmd), input=json.dumps(sorted(units)), capture_output=True, text=True,
                        timeout=15)  # budget: class=ssh
        ends = json.loads(answer.stdout) if answer.returncode == 0 else None
    except (OSError, subprocess.SubprocessError, ValueError):
        return {}
    return ({u: at for u, at in ends.items() if u in units and type(at) in (int, float)}
            if isinstance(ends, dict) else {})


def push_route(said):
    """The host's push probe (`ssh -T git@PUSH_ALIAS`) -> True: GitHub took the key; False: a measured no (the key was
    refused, or the host's ssh config has no such alias); None: no answer, or one that names neither (a network fault)."""
    t = (said or "").lower()
    if "successfully" in t:
        return True
    if "permission denied" in t or "could not resolve hostname %s" % PUSH_ALIAS in t:
        return False
    return None


def read_account(host, runner=subprocess.run):
    """-> the host's own live login (account_live: `claude-account --json status` over its door), or None when the host
    has no door or its login cannot be read. One ssh call: a caller that needs only the account (the ticket lane's host
    row) does not pay for the other facts of read_facts. Raises what the reader raises (ssh missing or a bad run)."""
    h = door(host)
    if not h:
        return None
    import account_live as AL       # the one reader of `live` in `claude-account --json status`

    def run_status(argv, timeout):  # its ssh argv, through this door with the login PATH
        r = runner(_ssh(h, argv[-1]), capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
        return r.returncode, r.stdout
    return AL.name_of(AL.read(target=h, run=run_status)) or None


def read_facts(host, item, picked_account=None, runner=subprocess.run):
    """Facts over ssh; a fact that could not be read stays None. picked_account None: the host's own live login."""
    h = door(host)
    f = {k: None for k in FACTS}
    f["clone"] = clone_of(item)
    if not h:
        return f

    def sh(cmd):
        try:
            r = runner(_ssh(h, cmd), capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
        except Exception:  # noqa: BLE001
            return None
        return r.stdout.strip() if r.returncode == 0 else None

    up = sh("echo up")
    f["reachable"] = up == "up"
    if up != "up":
        return f
    f["claude"] = sh("$HOME/.local/bin/claude --version") or None     # its full path: a systemd PATH lacks ~/.local/bin
    f["account"] = read_account(host, runner)
    f["picked_account"] = picked_account or f["account"]
    f["push"] = push_route(sh("ssh -T -o BatchMode=yes git@%s 2>&1; true" % PUSH_ALIAS))
    f["launcher"] = {"yes": True, "no": False}.get(sh("test -f %s/%s && echo yes || echo no" % (BENCH, LAUNCHER)))
    free = sh("df -BG --output=avail / | tail -1 | tr -dc 0-9")
    f["free_gb"] = int(free) if free else None
    return f
