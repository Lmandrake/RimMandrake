#!/usr/bin/env python3
"""machine_limits.py: what each machine refuses to start now, and each hold on a mod or a program, for `./acct limits` and the Ops screen.

    python3 src/RimMandrake/rimflow/machine_limits.py [--json]       this machine alone

Page: design/specs/2026-12-30-machine-limits/boundary.md. It decides nothing. Each limit is the answer of a gate that a launch on that machine asks, asked on that machine:
  load     machine_line.hand_hold       a hand launch, HanSolo's queue and Guardian's idle filler wait at the load line     FULL
  closed   machine_closed.launch_refusal  no launch at all                                                                  CLOSED
  switch   host_work_switch.switched    Claude work is pipeline improvements only                                           PIPELINE ONLY
  account  account_plan.launch_gate     no new run: its account drains or is stopped, or its notice is too old              NO NEW WORK
Nomad starts no runs of ours, only the idle filler's games; its line is the filler's own (idle_play/fill.py `room`, its load over 5
minutes and its free disk), and the answer is the filler's last one, which its tick keeps.   NO IDLE PLAY, or ONE IDLE PLAY
A gate that could not look is named under `could_not_look`; a machine that does not answer has no other word.
The holds are the live switches of the control store on anything but `all` (those limit the accounts: Utils/account_limits.py).

every(plan, now) -> {"machines": {name: {"limits": [limit], "could_not_look": [cause]}}, "holds": {"rows": [limit], "could_not_look": why or None}}
A limit has the fields of account_limits.limit; the words of its sign are in Utils/sign_words.py. Exit 0; 2 when a gate here could not look.
"""
import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (HERE, os.path.join(os.path.dirname(HERE), "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import game_names as GN  # noqa: E402
import sign_words as W  # noqa: E402

REMOTE = "python3 ~/rm/dispatch/src/RimMandrake/rimflow/machine_limits.py --json"      # each machine's deploy clone, level with main
# budget: danger=an ssh that hangs holds the reading of every limit, and the Ops screen with it; longest=5.2s (ten asks of Guardian, the
# budget: other nine under 1 s, 2026-12-30); evidence=a cut ask is could not look, by name
SSH_S = 60
NO_RUNS = "no new run starts here"


def row(what, sign, source, who=None, at=None, ends=None):
    return {"what": what, "sign": sign, "who": who or "unknown", "set_at": at, "ends": ends, "source": source, "old": False}


def here():
    """-> {"limits", "could_not_look"} of this machine, from the gates that a launch here asks."""
    import account_plan as AP
    import host_work_switch as HWS
    import machine_closed as MC
    import machine_line as ML
    rows, blind = [], []

    def ask(name, fn):
        try:
            fn()
        except Exception as e:  # noqa: BLE001  a gate that broke is said by name, and the others are still asked
            blind.append("%s: %s: %s" % (name, type(e).__name__, e))

    def load():
        r = ML.read_local()
        held, note = ML.hand_hold(r, host=GN.machine())
        if held:
            rows.append(row("the load is at or over its line: %s" % ML.over_line(r)[1], W.FULL, "machine_line.hand_hold"))
        elif note:
            blind.append(note)

    def closed():
        said = MC.launch_refusal()
        if said:
            (blind.append(said) if "COULD NOT LOOK" in said else rows.append(row(said, W.CLOSED, "machine_closed.py")))

    def switch():
        said = HWS.switched(GN.machine())
        if said:
            (blind.append(said) if said.startswith(HWS.UNREADABLE) else rows.append(row(said, W.PIPELINE_ONLY, "host_work_switch.py")))

    def account():
        rc, said, role = AP.launch_gate()
        if rc == AP.NO:
            rows.append(row("%s: %s" % (NO_RUNS, said[4:]), W.NO_NEW_WORK, "the launch gate, ./acct can-use"))
        elif rc == AP.COULD_NOT_LOOK:       # a following machine then starts nothing (detached_helper.drain_refusal)
            blind.append(said)
            if role == "follower":
                rows.append(row("%s: %s" % (NO_RUNS, said), W.NO_NEW_WORK, "the launch gate, ./acct can-use"))
    for name, fn in (("the load line", load), ("the closed-machine hold", closed), ("the work switch", switch), ("the account's gate", account)):
        ask(name, fn)
    return {"limits": rows, "could_not_look": blind}


def ask_machine(alias, run=subprocess.run):
    """-> here(), as the machine behind `alias` answers it."""
    try:
        p = run(["ssh", "-n", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", alias, REMOTE], capture_output=True, text=True, timeout=SSH_S)
        got = json.loads(p.stdout)
        return {"limits": list(got["limits"]), "could_not_look": list(got["could_not_look"])}
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as e:
        said = " ".join(p.stderr.split()) if "p" in locals() else ""
        return {"limits": [], "could_not_look": ["it did not answer (%s: %s)%s" % (type(e).__name__, " ".join(str(e).split()), " " + said if said else "")]}


def filler(now, ok=None):
    """-> {"limits", "could_not_look"} of Nomad: what the idle filler's last tick answered about it (fill.py `stamp`)."""
    try:
        if ok is None:
            sys.path.insert(0, os.path.join(os.path.dirname(HERE), "Utils", "idle_play"))
            import fill
            ok = fill.read_json(os.path.join(fill.home(), "ok.json"), {})
        said, at = ok.get("nomad"), ok.get("at")
        if at is None or now - at > 3600:       # its timer ticks every 11 minutes; an older answer says nothing about now
            return {"limits": [], "could_not_look": ["the idle filler has not looked at Nomad in the last hour"]}
        if "nomad" not in ok:       # silence about Nomad is no answer, so it never reads as "no limit"
            return {"limits": [], "could_not_look": ["the idle filler's last tick says nothing of Nomad"]}
        if not said:
            return {"limits": [], "could_not_look": []}
        if said.startswith("COULD NOT LOOK"):
            return {"limits": [], "could_not_look": [said]}
        return {"limits": [row("no further idle play: %s" % said, W.ONE_IDLE_PLAY if ok.get("nomad_lanes") else W.NO_IDLE_PLAY,
                               "idle_play/fill.py, its tick", at=at)], "could_not_look": []}
    except Exception as e:  # noqa: BLE001
        return {"limits": [], "could_not_look": ["the idle filler's answer: %s: %s" % (type(e).__name__, e)]}


def holds(now):
    """-> {"rows", "could_not_look"}: each live switch of the control store on a mod, an item, a family, a role or a game."""
    import control as C
    import temporary_stop as T
    out = []
    try:
        for s in C.switches(now=now):
            if s["scope"] == "all":
                continue
            r = dict(s)
            standing = T.kind(r) == "standing"
            who = "Lukas" if r["layer"] == "owner" or C._said(r) else "agent"
            out.append(dict(row(" ".join(str(r["said"] or r["why"] or "").split()), None, "./pipe show, act %s" % r["act"], who, ends=r["until"]),
                            scope=r["scope"], standing=standing))
    except Exception as e:  # noqa: BLE001
        return {"rows": out, "could_not_look": "%s: %s" % (type(e).__name__, e)}
    return {"rows": out, "could_not_look": None}


def every(plan, now=None, ask=ask_machine):
    now = time.time() if now is None else now
    out = {GN.show_machine(GN.machine()): here()}
    for m, c in (plan.get("machines") or {}).items():
        if GN.show_machine(m) not in out:       # the plan names this machine too: it is read here, never over ssh
            out[GN.show_machine(m)] = ask(c.get("ssh") or m)
    out["Nomad"] = filler(now)
    return {"machines": out, "holds": holds(now)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="what this machine refuses to start now")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    got = here()
    if a.json:
        print(json.dumps(got))
    else:
        for r in got["limits"]:
            print("[%s] %s" % (r["sign"], r["what"]))
        for why in got["could_not_look"]:
            print("COULD NOT LOOK: %s" % why)
        if not got["limits"] and not got["could_not_look"]:
            print("no limit")
    sys.exit(2 if got["could_not_look"] else 0)
