#!/usr/bin/env python3
"""selftest_launch_fleet_tiles.py - every fleet tile that install_wt_seat_profiles.py makes, launch_fleet.ps1 opens.

The promise: each tile of install_wt_seat_profiles.SEATS (one Windows Terminal profile each) is in launch_fleet.ps1's
default -Seats list, in its $titleFor map under the profile's own name (tile_name_for: the window title the launcher
waits for), and in its $place table. A tile missing from any of the three is a window the boot launch never opens.

Second promise (waste read 95, 2026-12-16): every P/Invoke the Fleet class declares is called, and every variable the
script assigns at its top level is read again. An unread declaration is dead code on the fleet launch path.

Third promise (the owner, 2026-12-25: "the Hansolo terminal [...] should be removed from the shortcut"): a retired tile
(FOUNDRY, HANSOLO) is not in -Seats, has no rect and is refused by name, but keeps its title, so a dead window is still swept.

Item RIMMANDRAKE_ADD_MESSENGER_TO_FLEET_LAUNCH_BOOT_LEFT_IT_OUT: MESSENGER joined the profiles on 2026-12-03 and not the
launcher, so the fleet launch after the WSL power-off of 2026-12-04 started no MESSENGER window (ps, measured).

Exit 0 all checks pass; 1 a check failed (each named); 2 a file could not be read or parsed (cause named).
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PS1 = os.path.join(HERE, "launch_fleet.ps1")
sys.path.insert(0, HERE)

FAILS = []


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        FAILS.append(what)


def block(text, name):
    """-> the body of `$<name> = [ordered]@{ ... }`, or None."""
    m = re.search(r"^\$" + name + r"\s*=\s*\[ordered\]@\{(.*?)^\}", text, re.S | re.M)
    return m.group(1) if m else None


def parse(text):
    """-> (default seats list, titleFor dict, place key set), each None when its shape is not found."""
    m = re.search(r"\[string\[\]\]\$Seats\s*=\s*@\(([^)]*)\)", text)
    # Match comments and quoted names in order so a comment cannot supply a seat.
    seats = None
    if m:
        tokens = re.findall(r"#[^\r\n]*|'((?:''|[^'])*)'", m.group(1))
        seats = [name.replace("''", "'") for name in tokens if name]
    tb = block(text, "titleFor")
    titles = dict(re.findall(r"^\s*([A-Z]+)\s*=\s*'([^']*)'", tb, re.M)) if tb is not None else None
    pb = block(text, "place")
    place = set(re.findall(r"^\s*([A-Z]+)\s*=\s*@\(", pb, re.M)) if pb is not None else None
    return seats, titles, place


# PowerShell automatic variables set for their effect, never read back by the script.
AUTOMATIC = {"erroractionpreference"}


def unused(text):
    """-> (externs declared but never called, top-level variables assigned but never read again)."""
    externs = re.findall(r"\bextern\s+\w+\s+(\w+)\s*\(", text)
    dead_externs = [n for n in externs if len(re.findall(r"\b" + n + r"\s*\(", text)) < 2]
    assigned = set(re.findall(r"^\$(\w+)\s*=", text, re.M)) | set(re.findall(r";\s*\$(\w+)\s*=", text))
    dead_vars = []
    for v in sorted(assigned):
        if v.lower() in AUTOMATIC:
            continue
        uses = re.findall(r"\$" + v + r"\b(?!\s*=[^=])", text, re.I)   # a read, not an assignment
        if not uses:
            dead_vars.append(v)
    return dead_externs, dead_vars


def retired_ok(text, tile, prof):
    """-> True when the launcher never opens TILE, still sweeps its title, and the profile installer removes its profile."""
    seats, titles, place = parse(text)
    m = re.search(r"^\$retired\s*=\s*@\(([^)]*)\)", text, re.M)
    refused = bool(m) and "'%s'" % tile in m.group(1) and "if ($retired -contains $seat)" in text
    return (tile not in seats and tile not in place and tile in titles and refused
            and tile in prof.RETIRED and tile not in prof.SEATS)


def main():
    try:
        text = open(PS1, encoding="utf-8").read()
        import install_wt_seat_profiles as prof
    except (OSError, ImportError) as e:
        print("COULD NOT LOOK: %s: %s" % (type(e).__name__, e))
        return 2
    seats, titles, place = parse(text)
    if seats is None or titles is None or place is None:
        print("COULD NOT LOOK: launch_fleet.ps1 shape not found (Seats %s, titleFor %s, place %s)"
              % (seats is not None, titles is not None, place is not None))
        return 2
    tiles = list(prof.SEATS)
    check(len(tiles) > 0, "install_wt_seat_profiles.SEATS names tiles (%d)" % len(tiles))
    for t in tiles:
        check(t in seats, "%s is in launch_fleet.ps1's default -Seats %s" % (t, seats))
        check(titles.get(t) == prof.tile_name_for(t),
              "%s's titleFor is the profile name %r (launcher has %r)" % (t, prof.tile_name_for(t), titles.get(t)))
        check(t in place, "%s has a placement rect in $place" % t)
    for t in ("FOUNDRY", "HANSOLO"):
        check(retired_ok(text, t, prof), "%s is retired: not opened, refused by name, its dead window swept" % t)
    check(not retired_ok(text.replace("'MESSENGER', 'BENCH'", "'MESSENGER', 'BENCH', 'HANSOLO'"), "HANSOLO", prof),
          "a planted return of HANSOLO to -Seats is seen")
    check(not retired_ok(re.sub(r"^    HANSOLO .*\n", "", text, flags=re.M), "HANSOLO", prof), "a planted loss of its sweep is seen")
    dead_externs, dead_vars = unused(text)
    check(not dead_externs, "every Fleet P/Invoke is called (unused: %s)" % dead_externs)
    check(not dead_vars, "every top-level variable is read (unread: %s)" % dead_vars)
    planted = text.replace("$wt = ", "$wtUnread = 1\n$wt = ", 1)
    check(planted != text and "wtUnread" in unused(planted)[1], "a planted unread variable is seen")
    commented = text.replace("'MESSENGER', 'BENCH'", "# 'MESSENGER',\n        'BENCH'")
    commented_seats, _, _ = parse(commented)
    check(commented != text and commented_seats is not None
          and "MESSENGER" not in commented_seats and "BENCH" in commented_seats,
          "a commented-out MESSENGER is absent from Seats")
    # the parser itself must see a planted fault: drop MESSENGER from each of the three in turn
    for what, bad in (("Seats", text.replace("'EMERGENCY', 'MESSENGER'", "'EMERGENCY'")),
                      ("titleFor", re.sub(r"^\s*MESSENGER\s*=\s*'MESSENGER'\s*$", "", text, flags=re.M)),
                      ("place", re.sub(r"^\s*MESSENGER\s*=\s*@\(.*$", "", text, flags=re.M))):
        s, ti, pl = parse(bad)
        missing = ("MESSENGER" not in s) or (ti.get("MESSENGER") != "MESSENGER") or ("MESSENGER" not in pl)
        check(bad != text and missing, "a planted removal of MESSENGER from %s is seen" % what)
    print("%d failed" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
