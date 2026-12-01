#!/usr/bin/env python3
"""selftest_wrapup_seat_window_carries_claims.py — a claim of an ended seat window is carried while the seat's next
window lives in the seat clone.

OPS_WRAPUP_DRAIN_DEBRIS_PILES_UP_OCTB (2026-11-30T09:06Z): the Conductor window (session bef5718e, seat BENCH, clone
/home/mandrake/rm/bench) claimed the night order RIMMANDRAKE_RUN_NIGHT_OF_NOV_THIRTY_PIPELINE_REPAIR_NO_MOD_WORK at
08:19Z. A seat restart (seat_restart.py) ended that session at 08:56Z and relaunched the CONDUCTOR window in the same
seat clone at once. The SessionEnd wrap-up filed the claim, and row_standing kept it standing for as long as the item
was doing, so wrapup.debris_standing read 1 and the alarm reopened, though the seat's live window carries the item.
A seat clone is shared by every window of its seat (check_clone carries its dirt); the seat's claims are the same.

Cases:
  instance   the bef5718e record, a live seat window of another session in the seat clone -> not standing, in flight
             (so sweep keeps the file: if that window ends too, the row stands again)
  nowindow   no live window in the seat clone -> the claim stands (a window that ended for good left real debris)
  unread     the window reading raises -> the claim stands (never clear on ignorance)
  notseat    the ended session ran in no seat clone -> a live window elsewhere carries nothing
  done       the item left `doing` -> not standing and not in flight (sweep resolves it)
  world      World.seat_window_live on a temp CLAUDE_CONFIG_DIR: this process as a live window in the clone -> True;
             the ended session's own file -> False; a pid whose start time does not match (a reused pid) -> False;
             a window in another clone -> False; no sessions folder -> raises

Run with `--at REV` to replay the incident's standing-row check against wrapup.py at REV.
The parent of 00ae2b3fd7 fails this check by counting the carried claim as debris.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from types import ModuleType

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ["RM_UNDER_SELFTEST"] = "1"
import wrapup  # noqa: E402

FAILS = []
ENDED, NEXT = "bef5718e-2f61-4a53-bd33-22a45f58c6af", "0fec614b-afc3-4fc0-88c3-e55c4d32a699"
ITEM = "RIMMANDRAKE_RUN_NIGHT_OF_NOV_THIRTY_PIPELINE_REPAIR_NO_MOD_WORK"


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        FAILS.append(what)


class Fake(object):
    """doing_claims from a tiny ledger; seat_window_live from a fixed answer (or an exception)."""

    def __init__(self, live, state="doing"):
        self.live, self.state = live, state
        self.asked = []

    def doing_claims(self, seat, since, session=None):
        evs = [{"seat": "BENCH", "event": "claim", "id": ITEM, "ts": "2026-11-30T08:19:01Z", "session": ENDED},
               {"seat": "BENCH", "event": "start", "id": ITEM, "ts": "2026-11-30T08:19:04Z", "session": ENDED}]
        return wrapup.claims_of(evs, {ITEM: self.state}, seat, since, session)

    def seat_window_live(self, clone, not_session):
        self.asked.append((clone, not_session))
        if isinstance(self.live, Exception):
            raise self.live
        return self.live


def rec_for(clone):
    return {"kind": "session", "key": ENDED, "seat": "BENCH", "clones": [clone],
            "rows": [{"kind": "claims", "what": ITEM, "act": "filed",
                      "why": "claimed/started 2026-11-30T08:19:04Z by BENCH in this session, still doing"}]}


def t_carried_claim_is_not_standing(seat, other):
    rec = rec_for(seat)
    row = rec["rows"][0]
    check(not wrapup.row_standing(Fake(True), row, rec),
          "instance: the seat's live next window carries the ended window's claim (not standing)")


def t_seat_window_carries_its_seats_claims(seat, other):
    rec = rec_for(seat)
    row = rec["rows"][0]
    w = Fake(True)
    check(wrapup.row_in_flight(w, row, rec),
          "instance: the carried claim is in flight, so sweep keeps the file until the item leaves doing")
    check(any(c == os.path.realpath(seat) and s == ENDED for c, s in w.asked),
          "instance: the window is looked for in the seat clone, excluding the ended session: %r" % w.asked)
    check(not wrapup.row_standing(Fake(True, state="done"), row, rec), "done: an item no longer doing stands not")
    check(not wrapup.row_in_flight(Fake(True, state="done"), row, rec), "done: and it is not in flight (sweep resolves)")


def t_a_claim_stands_without_a_live_seat_window(seat, other):
    rec = rec_for(seat)
    row = rec["rows"][0]
    check(wrapup.row_standing(Fake(False), row, rec), "nowindow: with no live seat window the claim stands")
    check(not wrapup.row_in_flight(Fake(False), row, rec), "nowindow: and it is not in flight")
    check(wrapup.row_standing(Fake(OSError("no /proc")), row, rec), "unread: a window reading that raises stands")
    orec = rec_for(other)
    check(wrapup.row_standing(Fake(True), orec["rows"][0], orec),
          "notseat: a session that ran in no seat clone is carried by nobody")


def _start_ticks(pid):
    with open("/proc/%d/stat" % pid, encoding="utf-8") as f:
        return f.read().rsplit(")", 1)[1].split()[19]


def t_only_a_live_window_in_the_seat_clone_counts(seat, other):
    home = tempfile.mkdtemp(prefix="rm_wrapup_seatwin_home_")
    old = os.environ.get("CLAUDE_CONFIG_DIR")
    os.environ["CLAUDE_CONFIG_DIR"] = home
    try:
        w = wrapup.World()
        try:
            w.seat_window_live(seat, ENDED)
            check(False, "world: no sessions folder must raise (could not look), it returned")
        except OSError:
            check(True, "world: no sessions folder raises (could not look)")
        os.makedirs(os.path.join(home, "sessions"))
        me = os.getpid()

        def put(pid, sid, cwd, proc):
            with open(os.path.join(home, "sessions", "%d.json" % pid), "w", encoding="utf-8") as f:
                json.dump({"pid": pid, "sessionId": sid, "cwd": cwd, "procStart": proc, "kind": "interactive",
                           "name": "CONDUCTOR"}, f)

        put(me, ENDED, seat, _start_ticks(me))
        check(w.seat_window_live(seat, ENDED) is False, "world: the ended session's own file is not its next window")
        put(me, NEXT, seat, str(int(_start_ticks(me)) + 7))
        check(w.seat_window_live(seat, ENDED) is False, "world: a reused pid (start time differs) is no live window")
        put(me, NEXT, other, _start_ticks(me))
        check(w.seat_window_live(seat, ENDED) is False, "world: a live window in another clone is not the seat's")
        put(me, NEXT, os.path.join(seat, "src"), _start_ticks(me))
        check(w.seat_window_live(seat, ENDED) is True, "world: a live window inside the seat clone is the seat's")
        put(me, NEXT, seat, _start_ticks(me))
        check(w.seat_window_live(seat, ENDED) is True, "world: this process as a live next window in the seat clone")
    finally:
        if old is None:
            os.environ.pop("CLAUDE_CONFIG_DIR", None)
        else:
            os.environ["CLAUDE_CONFIG_DIR"] = old
        shutil.rmtree(home, ignore_errors=True)


def historical_wrapup(rev):
    path = "src/RimMandrake/rimflow/wrapup.py"
    source = subprocess.run(["git", "-C", HERE, "show", "%s:%s" % (rev, path)], capture_output=True,
                            check=True, timeout=60, stdin=subprocess.DEVNULL).stdout
    module = ModuleType("wrapup")
    module.__file__ = os.path.join(HERE, "wrapup.py")
    exec(compile(source, "%s@%s" % (path, rev), "exec"), module.__dict__)
    return module


def main():
    global wrapup
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--at", help="replay the standing-row check with wrapup.py from this revision")
    args = parser.parse_args()
    cases = [t_carried_claim_is_not_standing]
    if args.at:
        wrapup = historical_wrapup(args.at)
    else:
        cases.extend((t_seat_window_carries_its_seats_claims, t_a_claim_stands_without_a_live_seat_window,
                      t_only_a_live_window_in_the_seat_clone_counts))

    root = tempfile.mkdtemp(prefix="rm_wrapup_seatwin_")
    seat, other = os.path.join(root, "bench"), os.path.join(root, "helper")
    os.makedirs(seat)
    os.makedirs(other)
    saved = os.environ.get("RM_WRAPUP_SEAT_CLONES")
    os.environ["RM_WRAPUP_SEAT_CLONES"] = seat
    try:
        for case in cases:
            try:
                case(seat, other)
            except Exception as e:  # noqa: BLE001  a missing seam is a FAIL, not a crash
                check(False, "%s raised %s: %s" % (case.__name__, type(e).__name__, e))
    finally:
        if saved is None:
            os.environ.pop("RM_WRAPUP_SEAT_CLONES", None)
        else:
            os.environ["RM_WRAPUP_SEAT_CLONES"] = saved
        shutil.rmtree(root, ignore_errors=True)
    print("selftest_wrapup_seat_window_carries_claims: %s" % ("FAIL %d" % len(FAILS) if FAILS else "PASS"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
