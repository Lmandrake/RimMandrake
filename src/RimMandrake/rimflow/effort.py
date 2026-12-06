#!/usr/bin/env python3
"""effort.py - the one table of the effort that every launch of ours states, and the steps of the stuck-worker ladder
(RIMMANDRAKE_PASS_EFFORT_ON_EVERY_LAUNCH_STEVEDESKTOP_RAN_MEDIUM, RIMMANDRAKE_ENACT_FABLE_EFFORT_LOW_BY_DEFAULT_RAISES_ITSELF;
page design/specs/2026-11-25-effort-ladder/boundary.md).

Effort tells a model how hard to think on each step. The owner, by card 2026-11-25: "No medium anywhere" (the floor
is high); a stuck worker: "Effort up, then model up"; a Fable run on stuck work: "High". The owner, 2026-12-03 1:57 PM
PST, replaced the card for Fable 5.2 and the Messenger window: "Please ask Conductor to change the default Fable 5.2
effort to Low for routine work, with the ability to escalate itself to Med or High when needing to think deeply on a
hard problem, then switch back to Low after complex results are done. Please change the default effort of this window
to low". So Fable starts at low and raises itself with the skills effort-high / effort-medium / effort-low (a skill's
frontmatter `effort:` sets the turn's effort; measured 2026-12-03, CLI 2.1.335); a hard Fable run (the ladder's step to
Fable, a Test Pilot sitting, a Rescue) starts at high; Opus and Sonnet keep the floor of high. Before this table no
launcher passed --effort: each run took its machine's settings file, and in three days SteveDesktop ran all 32 Opus
runs at medium.

    effort.py level [--model M] [--hard] [--window W]   print the level a launch states (claude_bounded.sh reads it)
    effort.py args [--model M] [--hard] [--window W]    print the argv words, `--effort <level>`

Every launch passes `effort_args(model)` (or `--effort` with `level(model)`); launch_permissions.py `effort_scan`
reads every launch in the tree and is red on one that does not.
"""
import argparse
import sys

LEVELS = ("low", "medium", "high", "xhigh", "max")     # the CLI's own order (claude --help, 2.1.326)
FLOOR = "high"      # the floor of Opus, Sonnet and a model of no tier (the card of 2026-11-25 stands for them)
# The ladder stops at xhigh: the fleet rule says max effort rarely pays. Danger guarded by the ladder's end: a run that
# climbs without end on a fault that needs the owner (the step after the top model is the Conductor, never a launch).
TOP = "xhigh"
HARD = "high"       # a run that is a hard problem by definition starts at least here (the ladder's Fable step, a pilot)
# The one table: model tier -> the level a launch of it states. Each value is at or over its tier's floor.
EFFORT = {
    "default": "high",
    "sonnet": "high",
    "opus": "high",
    "fable": "low",     # owner 2026-12-03: low for routine work; the run raises itself (effort-high, effort-medium)
}
# Each tier's floor. Opus, Sonnet and the default stay at FLOOR: check_table refuses a lower one.
FLOORS = {"default": FLOOR, "sonnet": FLOOR, "opus": FLOOR, "fable": "low"}
# Named exceptions: a window whose level is its own, whatever its model's floor (owner 2026-12-03 1:58 PM PST, typed in
# the Messenger window: "Please change the default effort of this window to low").
# The Conductor window, under its seat name and its role name (owner 2026-12-05, typed in the Conductor window: "I said
# to make this window's default effort medium from now on"). Its tile line and its in-tile relaunch both read this row,
# so a restart keeps the level. A Fable helper has no window and still starts at low.
WINDOWS = {"messenger": "low", "bench": "medium", "conductor": "medium"}
# The stuck-worker ladder's model steps: a tier -> the model the next fresh run asks for. Fable is asked for by its
# full name (the fleet rule; the CLI's bare "fable" once launched claude-fable-5-1). Fable has no next tier: its stuck
# run goes to the Conductor, and the fleet allows one Fable attempt on a ticket.
MODEL_UP = {"sonnet": "opus", "opus": "claude-fable-5-2"}


class UnderFloor(ValueError):
    """A level under its model's floor, a word that is no level, or a window that the table does not name."""


def tier(model):
    """-> sonnet | opus | fable for a model alias or id, else None."""
    low = str(model or "").lower()
    hits = [t for t in ("sonnet", "opus", "fable") if t in low]
    return hits[0] if len(hits) == 1 else None


def floor(model=None, window=None, floors=None):
    """-> the lowest level a launch of `model` (or the named `window`) may state; raises UnderFloor for an unknown
    window."""
    if window is not None:
        if window not in WINDOWS:
            raise UnderFloor("window %r is not in the effort table's WINDOWS (%s)" % (window, ", ".join(sorted(WINDOWS))))
        return WINDOWS[window]
    floors = FLOORS if floors is None else floors
    return floors.get(tier(model) or "default", floors.get("default", FLOOR))


def checked(lvl, model=None, window=None):
    """-> lvl when it is a level at or over the floor of `model` (or `window`); raises UnderFloor by name."""
    if lvl not in LEVELS:
        raise UnderFloor("effort %r is no level of the CLI (%s)" % (lvl, ", ".join(LEVELS)))
    low = floor(model, window)
    if LEVELS.index(lvl) < LEVELS.index(low):
        raise UnderFloor("effort %r is under the floor %r of %s: the owner ruled \"No medium anywhere\" (card "
                         "2026-11-25) for Opus and Sonnet" % (lvl, low, window or model or "a model of no tier"))
    return lvl


def check_table(table=None, floors=None):
    """-> [what is wrong] with the table: no default, a level under its tier's floor, a floor of Opus, Sonnet or the
    default under FLOOR, or a window level that is no level."""
    table = EFFORT if table is None else table
    floors = FLOORS if floors is None else floors
    bad = [] if "default" in table else ["the table has no default"]
    for k in ("default", "sonnet", "opus"):
        if floors.get(k) != FLOOR:
            bad.append("%s: its floor %r is not %r (the card of 2026-11-25 stands for Opus and Sonnet)"
                       % (k, floors.get(k), FLOOR))
    for k, v in sorted(table.items()):
        f = floors.get(k, floors.get("default", FLOOR))
        if v not in LEVELS:
            bad.append("%s: effort %r is no level" % (k, v))
        elif f in LEVELS and LEVELS.index(v) < LEVELS.index(f):
            bad.append("%s: effort %r is under its floor %r" % (k, v, f))
    for w, v in sorted(WINDOWS.items()):
        if v not in LEVELS:
            bad.append("window %s: effort %r is no level" % (w, v))
    return bad


def level(model=None, lvl=None, hard=False, window=None):
    """-> the checked explicit, window, or model level, raised to HARD for a hard run."""
    if lvl:
        got = lvl
    elif window is not None:
        got = floor(model, window)
    else:
        got = EFFORT.get(tier(model) or "default", EFFORT["default"])
    got = checked(got, model, window)
    if hard and LEVELS.index(got) < LEVELS.index(HARD):
        return HARD
    return got


def effort_args(model=None, lvl=None, hard=False, window=None):
    """-> ["--effort", level]: the words every launch carries."""
    return ["--effort", level(model, lvl, hard, window)]


def up(lvl):
    """-> the next level on the ladder, or None at TOP or over it. The ladder climbs Opus and Sonnet from the floor."""
    i = LEVELS.index(checked(lvl))
    return LEVELS[i + 1] if i < LEVELS.index(TOP) else None


def model_up(model):
    """-> the model the next fresh run asks for, or None for the top tier (or a model of no tier)."""
    return MODEL_UP.get(tier(model))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=("level", "args", "check"))
    ap.add_argument("--model")
    ap.add_argument("--hard", action="store_true", help="a run that is a hard problem by definition: at least %s" % HARD)
    ap.add_argument("--window", help="a named window of the table (%s)" % ", ".join(sorted(WINDOWS)))
    a = ap.parse_args(argv)
    if a.cmd == "check":
        bad = check_table()
        print("\n".join(bad) if bad else "OK: every level is at or over its floor")
        return 1 if bad else 0
    try:
        words = effort_args(a.model, hard=a.hard, window=a.window)
    except UnderFloor as e:
        print("REFUSED: %s" % e, file=sys.stderr)
        return 2
    print(words[1] if a.cmd == "level" else " ".join(words))
    return 0


if __name__ == "__main__":
    sys.exit(main())
