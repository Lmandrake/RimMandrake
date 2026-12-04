#!/usr/bin/env python3
"""selftest_launch_fleet_tiles.py - every fleet tile that install_wt_seat_profiles.py makes, launch_fleet.ps1 opens.

The promise: each tile of install_wt_seat_profiles.SEATS (one Windows Terminal profile each) is in launch_fleet.ps1's
default -Seats list, in its $titleFor map under the profile's own name (tile_name_for: the window title the launcher
waits for), and in its $place table. A tile missing from any of the three is a window the boot launch never opens.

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
