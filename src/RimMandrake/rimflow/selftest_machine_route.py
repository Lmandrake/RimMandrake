#!/usr/bin/env python3
"""selftest_machine_route.py: one test per promise of design/specs/2026-12-09-steve-worker-route-to-archmagi/boundary.md. Offline.

Red first on the base: machine_route.py absent; `--host archmagi` read "pinned machine archmagi is unavailable (absent from
router snapshot)" because the pin was compared to the router's `Archmagi` in the case it was typed (measured 2026-12-09).
"""
import argparse
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
import machine_route as MR  # noqa: E402

SPEND_RX = re.compile(r"(?i)spend bound|budget|already used|weighted tokens|\bspent\b|remaining|\$\s?\d")


class Fake:
    """A runner that records its calls and answers once."""

    def __init__(self, rc=0, out="", err="", boom=None):
        self.calls, self.kwargs, self.rc, self.out, self.err, self.boom = [], [], rc, out, err, boom

    def __call__(self, argv, **kw):
        self.calls.append(argv)
        self.kwargs.append(kw)
        if self.boom:
            raise self.boom
        return subprocess.CompletedProcess(argv, self.rc, self.out, self.err)


def t_a_steve_run_is_told_the_route_to_archmagi():
    t = MR.machine_text("SteveDesktop")
    assert "SteveDesktop" in t and "ssh mandrake@archmagi-wsl '<command>'" in t, t
    assert "wsl.exe" not in t, "the Windows side of Archmagi refuses SteveDesktop's key"
    assert "not a reason to stop" in t and "use the route" in t, t
    assert not SPEND_RX.search(t), t
    assert t.count("\n") <= 3, "short"


def t_an_archmagi_run_is_told_the_route_to_steve():
    t = MR.machine_text("Archmagi")
    assert "Archmagi" in t and 'ssh mandrake@stevedesktop-wsl "' in t, t
    assert "not a reason to stop" in t and not SPEND_RX.search(t), t


def t_the_route_check_gives_one_of_four_answers():
    cases = (
        (Fake(0, "Archmagi\n"), MR.OPEN),
        (Fake(255, "", "Mandrake@100.1.2.3: Permission denied (publickey,keyboard-interactive)."), MR.REFUSED),
        (Fake(255, "", "ssh: connect to host 100.1.2.3 port 22: Connection timed out"), MR.UNREACHABLE),
        (Fake(255, "", "ssh: connect to host 100.1.2.3 port 22: No route to host"), MR.UNREACHABLE),
        (Fake(255, "", "ssh: Could not resolve hostname archmagi"), MR.UNREACHABLE),
        (Fake(0, ""), MR.COULD_NOT_LOOK),                       # exit 0 and no host name is not an open route
        (Fake(1, "", "something else"), MR.COULD_NOT_LOOK),
        (Fake(boom=OSError("no ssh")), MR.COULD_NOT_LOOK),
        (Fake(boom=subprocess.TimeoutExpired("ssh", 30)), MR.COULD_NOT_LOOK),
    )
    for fk, want in cases:
        got = MR.check_route("SteveDesktop", runner=fk)
        assert got[0] == want, (fk.rc, fk.err, got)
    assert {c[1] for c in cases} == {"route open", "route refused", "machine not reachable", "could not look"}


def t_a_closed_route_never_refuses_the_launch():
    log = tempfile.mkdtemp()
    path = os.path.join(log, "log.md")
    for fk in (Fake(255, "", "Permission denied (publickey)"), Fake(boom=OSError("x"))):
        r = MR.launch_text("SteveDesktop", runner=fk, now=1.0, log_path=path, tell=lambda t, n, p: open(p, "a").write(t))
        assert "the route to Archmagi is closed now: " in r["text"], r
        assert "ssh mandrake@archmagi-wsl" in r["text"], "the route lines stay when the check fails"
        assert r["answer"] in (MR.REFUSED, MR.COULD_NOT_LOOK) and r["printed"], r
    assert open(path).read().count("route to Archmagi is closed now") == 2, "one log line for each closed check"
    ok = MR.launch_text("SteveDesktop", runner=Fake(0, "Archmagi\n"), now=1.0, log_path=path, tell=lambda *a: 1 / 0)
    assert "closed now" not in ok["text"] and ok["answer"] == MR.OPEN, ok
    # no Conductor log folder on the host: the line is kept in the result, and nothing raises
    nolog = MR.launch_text("SteveDesktop", runner=Fake(255, "", "Permission denied"), now=1.0,
                           log_path="/nonexistent_dir_x/log.md", tell=lambda *a: 1 / 0)
    assert "closed now" in nolog["text"] and nolog["log"] == "kept in the run record: no Conductor log on this host", nolog
    # default _tell path writes via detached_helper.conductor_line (not swallowed by except)
    default_path = os.path.join(log, "conductor.md")
    real = MR.launch_text("SteveDesktop", runner=Fake(boom=subprocess.TimeoutExpired("ssh", 30)), now=1.0,
                          log_path=default_path)
    assert "the route to Archmagi is closed now: could not look" in real["text"], real
    assert real["log"] == "written to " + default_path, real
    written = open(default_path, encoding="utf-8").read()
    assert "ROUTE CHECK" in written and "the route to Archmagi is closed now: could not look" in written, written
    # a failing log write is not a refusal either
    bad = MR.launch_text("SteveDesktop", runner=Fake(255, "", "Permission denied"), now=1.0, log_path=path,
                         tell=lambda *a: 1 / 0)
    assert "closed now" in bad["text"], bad


def t_the_check_runs_once_and_only_on_steve():
    fk = Fake(0, "Archmagi\n")
    MR.launch_text("SteveDesktop", runner=fk, now=1.0)
    assert len(fk.calls) == 1 and fk.calls[0][-2:] == ["mandrake@archmagi-wsl", "hostname"] and "BatchMode=yes" in fk.calls[0], fk.calls
    assert "ConnectTimeout=10" in fk.calls[0] and (fk.kwargs[0].get("timeout") or 0) > 0, (fk.calls, fk.kwargs)
    fa = Fake(0, "x\n")
    r = MR.launch_text("Archmagi", runner=fa, now=1.0)
    assert fa.calls == [] and r["answer"] is None and "Archmagi" in r["text"], (fa.calls, r)


def t_the_launch_puts_the_text_in_the_footer():
    import detached_helper as DH
    msg = DH.direct_message("brief", "ITEM_X", "BENCH", "/c", None, machine_text="- MACHINE LINE\n")
    assert "- MACHINE LINE" in msg, "direct run"
    msg = DH.brief_message("brief", "ITEM_X", "BENCH", "/c", None, machine_text="- MACHINE LINE\n")
    assert "- MACHINE LINE" in msg, "ordinary run"
    assert "MACHINE LINE" not in DH.direct_message("brief", "ITEM_X", "BENCH", "/c", None), "default adds nothing"
    src = open(os.path.join(HERE, "detached_helper.py"), encoding="utf-8").read()
    assert "machine_text=" in src.split("def _launch_locked")[1].split("shared_start_plan(rec")[0], "the launch passes it"


SNAP = {"machines": {"Archmagi": {"live_account": "steven", "load_open": True, "gate": True, "free_slots": 3,
                                  "slots_stale": False, "account_stale": False, "claude_pause": None},
                     "SteveDesktop": {}},
        "accounts": {}, "lanes": {}, "route_marks": [], "reservations": []}


def _route(host):
    import detached_helper as DH
    a = argparse.Namespace(host=host, item="X_Y", resume=None, model=None, effort=None, despite_off=None, ordered_fix=None)
    return DH.route_hand_launch(a, {}, router_fx={"on_stevedesktop": False, "router_binds": True, "router_snapshot": SNAP,
                                                  "holds": {}, "stops": {}, "game_lock": {}})


def t_a_machine_pin_in_any_case_is_that_machine():
    for h in ("archmagi", "Archmagi", "ARCHMAGI", "local"):
        why = (_route(h) or {}).get("why") or ""
        assert "absent from router snapshot" not in why and "unavailable" not in why, (h, why)
        assert "pinned machine Archmagi" in why or _route(h)["ok"], (h, why)
    assert "unavailable" in _route("steve9")["why"], "a name that is no machine stays unavailable"
    assert "unavailable" not in _route("stevedesktop")["why"], "SteveDesktop is a machine of the router"
    assert MR.canonical_machine("archmagi") == "Archmagi" and MR.canonical_machine("stevedesktop") == "SteveDesktop"
    assert MR.canonical_machine("local") == "Archmagi" and MR.canonical_machine("steve9") == "steve9"
    # a closed machine still waits: a pin never opens a machine the load line or the account closed
    closed = {"machines": {"Archmagi": dict(SNAP["machines"]["Archmagi"], load_open=False, load_why="load over the line"),
                           "SteveDesktop": {}}, "accounts": {}, "lanes": {}, "route_marks": [], "reservations": []}
    import detached_helper as DH
    a = argparse.Namespace(host="archmagi", item="X_Y", resume=None, model=None, effort=None, despite_off=None,
                           ordered_fix=None)
    r = DH.route_hand_launch(a, {}, router_fx={"on_stevedesktop": False, "router_binds": True,
                                               "router_snapshot": closed, "holds": {}, "stops": {}, "game_lock": {}})
    assert not r["ok"] and "unavailable" not in r["why"], r


def main():
    tests = (t_a_steve_run_is_told_the_route_to_archmagi, t_an_archmagi_run_is_told_the_route_to_steve,
             t_the_route_check_gives_one_of_four_answers, t_a_closed_route_never_refuses_the_launch,
             t_the_check_runs_once_and_only_on_steve, t_the_launch_puts_the_text_in_the_footer,
             t_a_machine_pin_in_any_case_is_that_machine)
    bad = 0
    for f in tests:
        try:
            f()
            print("ok  ", f.__name__)
        except Exception as e:  # noqa: BLE001
            bad += 1
            print("FAIL", f.__name__, type(e).__name__, str(e)[:300])
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
