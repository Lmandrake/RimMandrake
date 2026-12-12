#!/usr/bin/env python3
"""machine_closed.py - the one switch that closes a machine to NEW launches (the user's hold).

The user ordered on 2026-12-12: "do NOT launch anything else on SteveDesktop" until its disks are reconfigured
(item RIMMANDRAKE_RECONFIGURE_STEVEDESKTOP_DISKS_TO_STUDY_PICK_A). `./pipe off` has no machine target and the work router
closed a machine only for load, slots or an account gate, so no switch carried the order. This one does:
the control-store setting `machine_closed.machines` is a list of rows (machine, reason, ends_when, date, and who said it).
The work router (`work_router._route_offer`, `workshop_host`) reads it: a closed machine takes no new launch of any
provider or class, pinned or not, from a program or a hand; `--despite-load` and `--despite-off` do not pass it; runs
already live there are not touched. Page: design/specs/2026-12-12-machine-closed/boundary.md.

  python3 src/RimMandrake/rimflow/machine_closed.py show
  python3 src/RimMandrake/rimflow/machine_closed.py close SteveDesktop --reason "<why>" --ends-when "<condition>" --said "<his words>"
  python3 src/RimMandrake/rimflow/machine_closed.py open SteveDesktop --said "<his words>"
  ... close|open ... --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "<act and reason>"   (Conductor window only)

A store with no row yet closes nothing; the first `close` writes the row itself. A store that cannot be read closes the
machine (COULD NOT LOOK): a hold that cannot be read is never read as open.
"""
import argparse
import datetime
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import host_work_switch as HWS

NAME = "machine_closed.machines"
STEP = "machine-closed"
MACHINE = "SteveDesktop"
# The words that make a refusal read as a wait (maturation_autonomy.WAIT_REFUSAL carries the same words).
CLOSED_MARK = "is closed to new launches by"
LIFT = "python3 src/RimMandrake/rimflow/machine_closed.py open %s --said \"<his words>\""


def text(row):
    """-> the one wording of a closed machine: the machine, who said it, why, when it ends and the lift. A wait."""
    m = row["machine"]
    if row.get("said"):
        who = "the user (%s: \"%s\")" % (row.get("date"), row["said"])
    else:
        who = "the Conductor (per ruling %s, %s: %s)" % (row.get("per_ruling"), row.get("date"), row.get("why"))
    return ("%s %s %s: %s; ends when: %s; every provider and class waits, --despite-load and --despite-off do not pass it, "
            "runs already live there are not touched; lift: %s" % (m, CLOSED_MARK, who, row["reason"], row["ends_when"],
                                                                  LIFT % m))


def _unreadable_text(cause):
    return ("%s %s the hold (COULD NOT LOOK: %s): a hold that cannot be read is read as closed; repair the control store"
            % (MACHINE, CLOSED_MARK, " ".join(str(cause).split())[:300]))  # cut-ok: a wait line; the cause is in the store's own error


def rows(p=None):
    """-> (rows, None) or (None, cause). A store with no row yet is ([], None); a store or a row that cannot be read is
    (None, cause)."""
    import control as C
    import control_settings as S
    try:
        got = S.setting(NAME, p=p)
    except S.SettingMissing:
        return [], None
    except (S.SettingUnreadable, C.Unreadable, C.Refused, OSError, ValueError) as e:
        return None, e
    if not isinstance(got, list) or any(not isinstance(r, dict) or "machine" not in r for r in got):
        return None, "the setting is not a list of rows"
    return got, None


def closed_texts(p=None):
    """-> {machine: wait text} for each machine that is closed now; an unreadable store closes the machine."""
    got, cause = rows(p)
    if got is None:
        return {MACHINE: _unreadable_text(cause)}
    return {r["machine"]: text(r) for r in got}


def show_lines(p=None):
    """-> one line per closed machine, for `./pipe show` and `./now`; none when none is closed."""
    return list(closed_texts(p).values())


def _set(nxt, said, per_ruling, why, p, now_text):
    import control_settings as S
    S.set_values({NAME: nxt}, why.strip() if not (isinstance(said, str) and said.strip()) else now_text,
                 owner_said=said.strip() if isinstance(said, str) and said.strip() else None,
                 per_ruling=None if (isinstance(said, str) and said.strip()) else HWS.CONDUCTOR_ACT, p=p)


def _current(p):
    import control_settings as S
    try:
        return list(S.setting(NAME, p=p))
    except S.SettingMissing:
        S.migrate(STEP, p=p)          # the first row of a setting declared after its store was made
        return list(S.setting(NAME, p=p))


def _machine(name):
    if HWS.host_key(name) != "stevedesktop":
        raise ValueError("only %s can be closed (the Workshop lane starts its Archmagi tickets without the router)" % MACHINE)
    return MACHINE


def close(machine, reason, ends_when, said=None, per_ruling=None, why=None, p=None, env=None, today=None):
    """Close MACHINE to new launches. -> the row. ValueError on a missing or wrong authority, an unknown machine or an
    empty reason or end condition."""
    his = HWS._authority(said, per_ruling, why, env)
    m = _machine(machine)
    if not (isinstance(reason, str) and reason.strip() and isinstance(ends_when, str) and ends_when.strip()):
        raise ValueError("give --reason (why it is closed) and --ends-when (what ends it)")
    row = {"machine": m, "reason": reason.strip(), "ends_when": ends_when.strip(),
           "date": today or datetime.date.today().isoformat()}
    row.update({"said": said.strip()} if his else {"per_ruling": HWS.CONDUCTOR_ACT, "why": why.strip()})
    nxt = [r for r in _current(p) if r["machine"] != m] + [row]
    _set(nxt, said, per_ruling, why or "", p, "machine_closed close %s: %s" % (m, (said or "").strip()))
    return row


def lift(machine, said=None, per_ruling=None, why=None, p=None, env=None):
    """Lift the closure of MACHINE. -> the row it lifted. KeyError when it is not closed."""
    HWS._authority(said, per_ruling, why, env)
    m = _machine(machine)
    cur = _current(p)
    gone = [r for r in cur if r["machine"] == m]
    if not gone:
        raise KeyError("%s is not closed" % m)
    _set([r for r in cur if r["machine"] != m], said, per_ruling, why or "", p,
         "machine_closed open %s: %s" % (m, (said or "").strip()))
    return gone[0]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="verb", required=True)
    sub.add_parser("show")
    for verb in ("close", "open"):
        v = sub.add_parser(verb)
        v.add_argument("machine")
        if verb == "close":
            v.add_argument("--reason", default=None, help="why the machine is closed")
            v.add_argument("--ends-when", default=None, help="what ends it")
        v.add_argument("--said", default=None, help="his words")
        v.add_argument("--per-ruling", default=None, help="the Conductor's act: %s" % HWS.CONDUCTOR_ACT)
        v.add_argument("--why", default=None, help="the Conductor's reason (with --per-ruling)")
    o = ap.parse_args(argv)
    import control as C
    if o.verb == "show":
        got, cause = rows()
        if got is None:
            print("COULD NOT LOOK: %s" % cause)
            return 3
        print("\n".join(text(r) for r in got) if got else "no machine is closed: every machine takes new launches")
        return 0
    try:
        if o.verb == "close":
            row = close(o.machine, o.reason, o.ends_when, said=o.said, per_ruling=o.per_ruling, why=o.why)
        else:
            row = lift(o.machine, said=o.said, per_ruling=o.per_ruling, why=o.why)
    except C.Unreadable as e:
        print("COULD NOT LOOK: %s" % e)
        return 3
    except (ValueError, KeyError, C.Refused) as e:
        print("REFUSED: %s" % (e.args[0] if e.args else e))
        return 1
    print("%s %s" % ("CLOSED" if o.verb == "close" else "OPENED", row["machine"]))
    print("written to the control store (binds at once)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
