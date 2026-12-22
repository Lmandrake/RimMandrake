#!/usr/bin/env python3
"""machine_route.py - a worker on one machine that needs the other machine uses the Tailscale route.

Boundary page: design/specs/2026-12-09-steve-worker-route-to-archmagi/boundary.md. Ruling: the user, 2026-12-09: no check
refuses or re-routes such a job; the worker gets the route in its text and finishes the job.
machine_text(machine) -> the footer lines; check_route(machine) -> (answer, detail); launch_text(machine) -> the lines, the
check's answer, and what the launch printed and logged; canonical_machine(name) -> the router's name for a machine.
Pure but check_route (one ssh) and launch_text's log write. No spend figure is ever in the text.
"""
import os
import re
import subprocess

import game_names as GN

ARCH, STEVE = "Archmagi", "SteveDesktop"
OPEN, REFUSED, UNREACHABLE, COULD_NOT_LOOK = "route open", "route refused", "machine not reachable", "could not look"
ANSWERS = (OPEN, REFUSED, UNREACHABLE, COULD_NOT_LOOK)
CONNECT_S = 10        # danger: an ssh that hangs holds the launch; ssh's own ConnectTimeout, 10 s measured as enough on Tailscale
CALL_S = 30           # danger: an ssh that connects and then stalls; 3 times the connect limit
# A machine pin as a launcher is given it (lower case, or `local`) -> the router's name for the machine.
PINS = {"archmagi": ARCH, "local": ARCH, "stevedesktop": STEVE}
# Each machine's WSL is its own Tailscale machine with Tailscale SSH on (no key, no password). From SteveDesktop: the WSL of
# Archmagi, `archmagi-wsl`. From Archmagi: the WSL of SteveDesktop (run_host.HOSTS). The Windows side of Archmagi (`archmagi`)
# refuses SteveDesktop's key; never route through it.
ROUTE_TO = {
    ARCH: "ssh mandrake@archmagi-wsl '<command>'",
    STEVE: 'ssh mandrake@stevedesktop-wsl "<command>"',
}
PROBE_TARGET = {ARCH: "mandrake@archmagi-wsl", STEVE: "mandrake@stevedesktop-wsl"}
_REFUSED_RX = re.compile(r"permission denied", re.I)
_UNREACHABLE_RX = re.compile(r"timed out|no route to host|connection refused|could not resolve|network is unreachable|"
                             r"connection closed|connection reset|name or service not known", re.I)


def canonical_machine(name):
    """-> the router's name for a machine pin in any letter case (`archmagi`, `local`, `StevedeSktop`); any other name unchanged."""
    return PINS.get(GN.machine_key(name) or str(name or "").strip().lower(), name)


def other(machine):
    return STEVE if machine == ARCH else ARCH


def this_machine():
    import control_snapshot as CS
    return STEVE if CS.is_stevedesktop() else ARCH


def machine_text(machine):
    """-> the lines a run on `machine` is given: where it is, the route to the other machine, and that it never stops for it."""
    o = other(machine)
    o_name = GN.show_machine(o)
    acts = "a file on its drives, a systemd unit, a game, a log" if o == ARCH else "its game, its files, its logs"
    return ("- This run is on %s. For an act that needs %s (%s), use the route:\n  `%s`\n"
            "  A job that needs the other machine is not a reason to stop; use the route.\n" % (GN.show_machine(machine), o_name, acts, ROUTE_TO[o]))


def check_route(machine, runner=subprocess.run):
    """-> (answer, detail): one ssh from `machine` to the other that prints its host name. answer is one of ANSWERS."""
    target = PROBE_TARGET[other(machine)]
    argv = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=%d" % CONNECT_S, target, "hostname"]
    try:
        r = runner(argv, capture_output=True, text=True, timeout=CALL_S, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return COULD_NOT_LOOK, "ssh gave no answer in %d s" % CALL_S
    except Exception as e:  # noqa: BLE001 - the call itself failed: no reading, not a closed route
        return COULD_NOT_LOOK, "%s: %s" % (type(e).__name__, e)
    out, err = (r.stdout or "").strip(), (r.stderr or "").strip()
    if r.returncode == 0 and out:
        return OPEN, out.splitlines()[0]
    said = err or out or "exit %s" % r.returncode
    if _REFUSED_RX.search(err + out):
        return REFUSED, said
    if _UNREACHABLE_RX.search(err + out):
        return UNREACHABLE, said
    return COULD_NOT_LOOK, said


def _tell(text, now, path):
    import detached_helper as DH
    DH.conductor_line(text, now, path=path, head="ROUTE CHECK")


def launch_text(machine, runner=subprocess.run, now=0.0, log_path=None, tell=None):
    """-> {"text", "answer", "printed", "log"} for a launch on `machine`. On SteveDesktop the route to Archmagi is checked once;
    a closed route adds one line to the text and one to the Conductor log and refuses nothing. On Archmagi nothing is checked."""
    text, answer, printed, logged = machine_text(machine), None, None, None
    if machine == STEVE:
        answer, detail = check_route(machine, runner)
        printed = "route to %s from %s: %s%s" % (GN.show_machine(other(machine)), GN.show_machine(machine), answer, "" if answer == OPEN else " (%s)" % detail)
        if answer != OPEN:
            line = "the route to %s is closed now: %s" % (GN.show_machine(other(machine)), answer)
            text += "- %s.\n" % line
            try:
                import detached_helper as DH
                path = log_path or DH.conductor_log_path()
                if not os.path.isdir(os.path.dirname(os.path.abspath(path))):
                    logged = "kept in the run record: no Conductor log on this host"
                else:
                    (tell or _tell)("%s (%s run, %s)" % (line, GN.show_machine(machine), detail), now, path)
                    logged = "written to " + path
            except Exception as e:  # noqa: BLE001 - a log that cannot be written never refuses the launch
                logged = "COULD NOT WRITE the Conductor log line (%s: %s)" % (type(e).__name__, e)
    return {"text": text, "answer": answer, "printed": printed, "log": logged}
