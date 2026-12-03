#!/usr/bin/env python3
"""Offline selftest of seat_restart.py's reads: one test per promise on design/specs/2026-11-19-seat-restart-reads/
boundary.md, each named after it (boundary_check.py reads that).

    python3 src/RimMandrake/rimflow/selftest_seat_restart_reads.py                 every test; exit 0 PASS, 1 FAILED
    python3 src/RimMandrake/rimflow/selftest_seat_restart_reads.py --only t_x ...  those alone
"""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import seat_restart as SR  # noqa: E402

TMP = tempfile.mkdtemp(prefix="selftest_seat_restart_reads_")
FAILS = []


def check(ok, what, got=None):
    print("%s %s%s" % ("ok  " if ok else "FAIL", what, "" if ok or got is None else "  got: %r" % (got,)))
    if not ok:
        FAILS.append(what)


def write(rel, text):
    p = os.path.join(TMP, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)
    return p


def t_unreadable_transcript_is_no_reading():
    """A transcript path that cannot be read (absent, or a directory) is None from every transcript reader; a read
    transcript with no human input is an answer of its own."""
    for blind, what in ((os.path.join(TMP, "absent.jsonl"), "an absent transcript"), (TMP, "a directory")):
        got = (SR.tx_summary(blind), SR.cursor_scan(blind, 0, peers=()), SR.unanswered(blind, 0, peers=()),
               SR.human_since_offset(blind, 0, peers=()), SR.last_human(blind, peers=()))
        check(got == (None,) * 5, "%s reads None from all five readers" % what, got)
    rec = {"type": "assistant", "timestamp": "2026-11-19T00:00:00Z",
           "message": {"role": "assistant", "content": [{"type": "text", "text": "hi"}], "stop_reason": "end_turn"}}
    p = write("quiet.jsonl", json.dumps(rec) + "\n")
    lh = SR.last_human(p, peers=())
    check(isinstance(lh, tuple) and lh[:3] == (None, None, None) and lh[3] == os.path.getsize(p),
          "a read transcript he never typed in is (None, None, None, size), not None", lh)
    check(SR.human_since_offset(p, 0, peers=()) == [], "and holds no human input: [], not None",
          SR.human_since_offset(p, 0, peers=()))


def t_blind_bridge_reading_holds():
    """bridge_hold: an empty or UNMEASURED bridge reading holds the restart with a reason; a measured free bridge does
    not."""
    for br in ({}, {"state": "UNMEASURED", "holders": [], "why": "planted"}):
        h = SR.bridge_hold("BENCH", br, 1)
        check(isinstance(h, str) and "unreadable" in h, "a blind reading %r holds" % (br,), h)
    free = SR.bridge_hold("BENCH", {"state": "MEASURED", "holders": [], "bridge": []}, 1)
    check(free is None, "a measured free bridge holds nothing", free)


def t_unreadable_shard_is_no_reading():
    """work_since: no shard is [] (no work); a shard that cannot be read, or holds a line that is not JSON, is None."""
    clone = os.path.join(TMP, "clone")
    os.makedirs(clone, exist_ok=True)
    check(SR.work_since(clone, "BENCH", 0) == [], "no shard yet reads [] (no work)", SR.work_since(clone, "BENCH", 0))
    shard = os.path.join(clone, "infrastructure", "state", "ledger", "events", "BENCH.jsonl")
    os.makedirs(shard)                       # a directory where the shard should be: it cannot be read
    check(SR.work_since(clone, "BENCH", 0) is None, "an unreadable shard reads None", SR.work_since(clone, "BENCH", 0))
    os.rmdir(shard)
    write(os.path.relpath(shard, TMP), '{"seat": "BENCH", "event": "claim", "ts": "2026-11-19T00:00:00Z"}\nnot json\n')
    check(SR.work_since(clone, "BENCH", 0) is None, "a shard with a bad line reads None",
          SR.work_since(clone, "BENCH", 0))


def t_unreadable_schedule_is_not_empty():
    """An unreadable schedule or control store is never read as an empty schedule {}: peer messages are not mistaken
    for human input, and commands report UNMEASURED instead of saying the seat is unconfigured."""
    import contextlib
    import io
    peer_rec = {
        "type": "user", "timestamp": "2026-12-02T10:00:00Z", "uuid": "u-peer-1",
        "origin": {"kind": "peer", "name": "CONDUCTOR"},
        "message": {"role": "user", "content": '<cross-session-message from="CONDUCTOR">status</cross-session-message>'},
    }
    end_rec = {
        "type": "assistant", "timestamp": "2026-12-02T10:00:05Z",
        "message": {"role": "assistant", "content": [{"type": "text", "text": "ok"}], "stop_reason": "end_turn"},
    }
    tx = write("peer_talk.jsonl", json.dumps(peer_rec) + "\n" + json.dumps(end_rec) + "\n")
    empty_sched = write("empty_schedule.json", "{}\n")
    bad_sched = write("bad_schedule.json", "{not json\n")
    keep = {k: os.environ.get(k) for k in ("RM_SEAT_RESTART_SCHEDULE", "RM_CONTROL_DB")}
    try:
        os.environ["RM_SEAT_RESTART_SCHEDULE"] = empty_sched
        os.environ.pop("RM_CONTROL_DB", None)
        check(SR._schedule() == {} and SR.peer_names() == [],
              "a readable empty schedule {} returns {} and []", (SR._schedule(), SR.peer_names()))
        for label, env in (
            ("unparseable RM_SEAT_RESTART_SCHEDULE", {"RM_SEAT_RESTART_SCHEDULE": bad_sched, "RM_CONTROL_DB": None}),
            ("missing RM_CONTROL_DB", {"RM_SEAT_RESTART_SCHEDULE": None, "RM_CONTROL_DB": os.path.join(TMP, "no.db")}),
        ):
            for k, v in env.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
            raised_sch = False
            try:
                SR._schedule()
            except Exception as e:  # noqa: BLE001
                raised_sch = type(e).__name__ == "ScheduleUnreadable"
            check(raised_sch, "%s: _schedule raises ScheduleUnreadable, not {}" % label)
            raised_peers = False
            try:
                SR.peer_names()
            except Exception as e:  # noqa: BLE001
                raised_peers = type(e).__name__ == "ScheduleUnreadable"
            check(raised_peers, "%s: peer_names raises ScheduleUnreadable, not []" % label)
            readers = (SR.tx_summary(tx), SR.cursor_scan(tx, 0), SR.human_since_offset(tx, 0),
                       SR.unanswered(tx, 0), SR.last_human(tx), SR.last_goodbye(tx, lambda _: True))
            check(readers == (None,) * 6,
                  "%s: transcript readers return None instead of counting CONDUCTOR as human" % label, readers)
            for argv, forbidden in (
                (["mode", "--seat", "BENCH"], "has no reset switch"),
                (["words", "--seat", "BENCH"], "is not a Conductor seat"),
                (["request", "--seat", "BENCH", "--ticket", "T1", "--now"], "is not a restartable window"),
                (["last-reply", "--seat", "BENCH"], None),
                (["status"], None),
            ):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = SR.main(argv)
                out = buf.getvalue()
                check(rc != 0 and ("UNMEASURED" in out or "schedule_unreadable" in out)
                      and (not forbidden or forbidden not in out),
                      "%s: %s reports unreadable schedule (rc=%d)" % (label, argv[0], rc), (rc, out))
            check(SR.handoff_drain("BENCH", "s1") is False and SR.drain_of("BENCH", "s1") is None
                  and SR._live_window("BENCH") is True,
                  "%s: drain readers fail open and _live_window fails closed" % label)
    finally:
        for k, v in keep.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    only = set(argv[argv.index("--only") + 1:]) if "--only" in argv else None
    for t in (t_unreadable_transcript_is_no_reading, t_blind_bridge_reading_holds, t_unreadable_shard_is_no_reading,
              t_unreadable_schedule_is_not_empty):
        if only is not None and t.__name__ not in only:
            continue
        print("== %s" % t.__name__)
        try:
            t()
        except Exception as e:      # noqa: BLE001
            check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    shutil.rmtree(TMP, ignore_errors=True)
    if FAILS:
        print("FAILED %d: %s" % (len(FAILS), "; ".join(FAILS[:8])))
        return 1
    print("PASS selftest_seat_restart_reads")
    return 0


if __name__ == "__main__":
    sys.exit(main())
