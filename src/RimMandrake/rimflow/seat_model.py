#!/usr/bin/env python3
"""seat_model.py — store-backed model and effort for interactive seat windows (Conductor, Messenger).

Item RIMMANDRAKE_SET_SEAT_MODEL_IN_STORE_NO_PUBLISH; boundary page
design/specs/2026-12-09-seat-model-in-store/boundary.md; tests
src/RimMandrake/Utils/selftest_seat_model_from_store.py.

Holds each interactive seat window's model and effort in the control store (control_settings.py step
`seat-window-models`: `seat_windows.<seat>.model` and `seat_windows.<seat>.effort`), updated in under one second with
`./pipe model <seat> <model> [effort] --why "..."` (no git commit, no publish) and read at launch by
`seat_restart.py`, `dispatcher.py`, `effort.py`, `install_wt_seat_profiles.py`, `messenger_loop.sh`, and `seat_loop.sh`.

    python3 src/RimMandrake/rimflow/seat_model.py values --seat conductor|messenger
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import control as C  # noqa: E402
import control_settings as CS  # noqa: E402
import effort as EF  # noqa: E402
import probe_result as PR  # noqa: E402
import role_launch as RL  # noqa: E402

STEP = "seat-window-models"

SEATS = {
    "conductor": {
        "schedule_key": "BENCH",
        "display": "Conductor",
        "aliases": ("conductor", "bench"),
        "model_setting": "seat_windows.conductor.model",
        "effort_setting": "seat_windows.conductor.effort",
        "default_model": "claude-fable-5-2",
        "default_effort": "medium",
    },
    "messenger": {
        "schedule_key": "MESSENGER",
        "display": "Messenger",
        "aliases": ("messenger",),
        "model_setting": "seat_windows.messenger.model",
        "effort_setting": "seat_windows.messenger.effort",
        "default_model": "sonnet",
        "default_effort": "low",
    },
}

_ALIAS_TO_SEAT = {
    alias: canon
    for canon, info in SEATS.items()
    for alias in (canon, info["schedule_key"].lower(), *info["aliases"])
}


def normalize_seat(name):
    """-> canonical seat key ('conductor' | 'messenger'), or None when `name` is not a seat window."""
    raw = str(name or "").strip().lower()
    if raw.startswith("seat:"):
        raw = raw[5:].strip()
    return _ALIAS_TO_SEAT.get(raw)


def resolve_seat_arg(target):
    """-> canonical seat key when `target` names a seat window, None when it is not a seat target.
    Raises control.Refused when `target` uses an explicit `seat:` prefix for an unknown seat."""
    raw = str(target or "").strip()
    low = raw.lower()
    if low.startswith("seat:"):
        body = low[5:].strip()
        canon = _ALIAS_TO_SEAT.get(body)
        if canon is None:
            raise C.Refused("unknown seat %r; known seats: conductor (bench), messenger" % body)
        return canon
    return _ALIAS_TO_SEAT.get(low)


def seat_for_schedule_key(seat):
    """-> canonical seat key for a schedule/tile key (BENCH, CONDUCTOR, MESSENGER), else None."""
    return normalize_seat(seat)


def valid_model_text():
    return "%s, or a versioned claude-<tier>-... id" % EF.valid_model_names("claude")


def validate_model(model, seat=None):
    """Validate and resolve a seat window's Claude model name.
    Bare tier 'fable' resolves to its full id (ANTHROPIC_DEFAULT_FABLE_MODEL or effort.RUNGS[3]['claude']['model']) so
    a launch never passes bare `--model fable`. 'default' resets to the seat's shipped default. Refuses unknown or
    banned models (such as haiku) by name."""
    raw = str(model or "").strip()
    if not raw:
        raise C.Refused("seat model cannot be empty; valid names: %s" % valid_model_text())
    low = raw.lower()
    if low == "default":
        if seat not in SEATS:
            raise C.Refused("seat 'default' model requires a known seat")
        low = SEATS[seat]["default_model"]
    hit = EF._claude_known_entry(low)
    if hit is None:
        raise C.Refused("unknown Claude model %r for seat window; valid names: %s" % (raw, valid_model_text()))
    _rung, entry, _emb = hit
    fam = entry["family"]
    if low == fam:
        env_id = RL.model_id(fam)
        if env_id:
            return env_id
        return entry["model"]
    return low


def validate_effort(lvl, seat=None):
    """Validate a seat window's effort level against effort.LEVELS (or 'default' for the seat's shipped default).
    Seat windows are named exceptions and may run at any CLI effort level."""
    raw = str(lvl or "").strip()
    if not raw:
        raise C.Refused("seat effort cannot be empty; valid efforts: %s" % ", ".join(EF.LEVELS))
    low = raw.lower()
    if low == "default":
        if seat not in SEATS:
            raise C.Refused("seat 'default' effort requires a known seat")
        return SEATS[seat]["default_effort"]
    if low not in EF.LEVELS:
        raise C.Refused("unknown effort %r for seat window; valid efforts: %s" % (raw, ", ".join(EF.LEVELS)))
    return low


def read_seat(seat, p=None):
    """-> {'seat', 'schedule_key', 'display', 'model', 'effort'} from the control store.
    Always fails closed: raises SettingUnreadable / control.Unreadable on an unreadable store, and SettingMissing
    before `control_settings.py migrate seat-window-models`."""
    canon = normalize_seat(seat)
    if canon is None:
        raise C.Refused("unknown seat %r; known seats: conductor (bench), messenger" % seat)
    info = SEATS[canon]
    names = (info["model_setting"], info["effort_setting"])
    vals = CS.read_snapshot(names, p=p)
    return {
        "seat": canon,
        "schedule_key": info["schedule_key"],
        "display": info["display"],
        "model": vals[info["model_setting"]],
        "effort": vals[info["effort_setting"]],
    }


def probe_seat(seat, p=None):
    """-> probe_result.Answer: value(dict) when stored, empty() when unmigrated (SettingMissing); raises
    SettingUnreadable / control.Unreadable on an unreadable store."""
    try:
        return PR.value(read_seat(seat, p=p))
    except CS.SettingMissing:
        return PR.empty()


def probe_seat_effort(seat, p=None):
    """-> probe_result.Answer: value(effort) when stored, empty() when unmigrated or not a store seat; raises
    SettingUnreadable / control.Unreadable on an unreadable store."""
    canon = normalize_seat(seat)
    if canon is None:
        return PR.empty()
    key = SEATS[canon]["effort_setting"]
    try:
        return PR.value(CS.setting(key, p=p))
    except CS.SettingMissing:
        return PR.empty()


def set_seat(seat, *, model=None, effort=None, why, owner_said=None, per_ruling=None, by_card=None, idem=None, p=None):
    """Update a seat window's model and/or effort in the control store in one atomic act (no git commit, no publish).
    -> {'seat', 'display', 'before', 'after', 'changed_model', 'changed_effort', 'act', 'replayed'}."""
    canon = normalize_seat(seat)
    if canon is None:
        raise C.Refused("unknown seat %r; known seats: conductor (bench), messenger" % seat)
    if model is None and effort is None:
        raise C.Refused("give a model, --effort <level>, or both for seat %s" % canon)
    if not isinstance(why, str) or not why.strip():
        raise C.Refused("--why is required")
    info = SEATS[canon]
    new_model = validate_model(model, seat=canon) if model is not None else None
    new_effort = validate_effort(effort, seat=canon) if effort is not None else None

    if idem:
        with C.txn(p) as conn:
            hit = C._idem_hit(conn, idem)
            if hit:
                cur = read_seat(canon, p=p)
                return {
                    "seat": canon,
                    "display": info["display"],
                    "before": {"model": cur["model"], "effort": cur["effort"]},
                    "after": {"model": cur["model"], "effort": cur["effort"]},
                    "changed_model": new_model is not None,
                    "changed_effort": new_effort is not None,
                    "act": hit,
                    "replayed": True,
                }

    cur = read_seat(canon, p=p)
    changes = {}
    if new_model is not None:
        changes[info["model_setting"]] = new_model
    if new_effort is not None:
        changes[info["effort_setting"]] = new_effort
    act = CS.set_values(changes, why, owner_said=owner_said, by_card=by_card, per_ruling=per_ruling, idem=idem, p=p)
    after_model = new_model if new_model is not None else cur["model"]
    after_effort = new_effort if new_effort is not None else cur["effort"]
    return {
        "seat": canon,
        "display": info["display"],
        "before": {"model": cur["model"], "effort": cur["effort"]},
        "after": {"model": after_model, "effort": after_effort},
        "changed_model": new_model is not None,
        "changed_effort": new_effort is not None,
        "act": act,
        "replayed": False,
    }


def format_write_lines(res):
    """-> at most 3 lines for `./pipe model <seat> ...`, naming old -> new and stating it applies at next restart."""
    display = res["display"]
    b, a = res["before"], res["after"]
    if res["replayed"]:
        return ["%s seat: already applied as %s (idempotency key); nothing changed" % (display, res["act"]["id"])]
    if res["changed_model"] and res["changed_effort"]:
        head = "%s seat: model %s -> %s, effort %s -> %s; applies at the next seat restart" % (
            display, b["model"], a["model"], b["effort"], a["effort"])
    elif res["changed_model"]:
        head = "%s seat: model %s -> %s (effort %s); applies at the next seat restart" % (
            display, b["model"], a["model"], a["effort"])
    else:
        head = "%s seat: effort %s -> %s (model %s); applies at the next seat restart" % (
            display, b["effort"], a["effort"], a["model"])
    act = res["act"]
    return [
        head,
        "act %s rev %s at %s; no git commit" % (act["id"], act["rev"], act.get("at_pacific")),
        'undo: ./pipe undo %s --why "..."' % act["id"],
    ]


def format_show_line(seat, p=None):
    cur = read_seat(seat, p=p)
    return "%s seat: model %s, effort %s (control store; changes apply at the next seat restart)" % (
        cur["display"], cur["model"], cur["effort"])


def main(argv=None):
    ap = argparse.ArgumentParser(description="Read seat window model and effort from the control store.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("values", help="print '<model>\\t<effort>' for a seat window (for shell loop wrappers)")
    v.add_argument("--seat", required=True)
    args = ap.parse_args(argv)
    try:
        cur = read_seat(args.seat)
    except (C.Refused, C.Unreadable) as exc:
        print("seat_model: %s" % exc, file=sys.stderr)
        return C.UNREADABLE if isinstance(exc, C.Unreadable) else C.REFUSED
    print("%s\t%s" % (cur["model"], cur["effort"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
