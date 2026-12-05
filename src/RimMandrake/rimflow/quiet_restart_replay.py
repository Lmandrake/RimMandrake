#!/usr/bin/env python3
"""quiet_restart_replay.py: replay real Conductor transcripts through the real restart decision, on a fake clock
(item RIMMANDRAKE_FINISH_CONDUCTOR_REBUILD_MISSING_PARTS_CARD_FREEZE_DIGEST_QUIET, parts 3 and 4).

WHY. The soft restart at a quiet moment (his card answer of about 9:17 AM PST 2026-12-04: "Soft restart at a quiet
moment") had never fired on a live window, and its quiet wait (`backstop_quiet_idle_s`, 600 s) was a guess.

WHAT. For each transcript, the records are written in time order into a growing copy, and the Dispatcher's tick
(every TICK_S) is replayed on it: the real readers (`seat_restart.tx_summary`, `seat_restart.last_human`) read the copy,
and the real `seat_restart.decide` takes the reading, with the BENCH restart keys of the schedule. Nothing is signalled
or written outside a temp folder. A restart request is a fire; the replay of that window stops there.
It reports, for each quiet wait asked: the windows where the quiet restart fires before the hard line, and whether his
next typed message came within GRACE_LOOK_S of the fire (he was still at the desk: the fire cut his sitting).

What the replay cannot see (it reads transcripts only): the window's status in its session file (read as idle when
the last record ends a turn), a background command of the window (read as none), the reset switch (read as auto), and
helpers (a subagent is alive from its first record to its last record, a stand-in for `helpers_of`).
Page: design/specs/2026-12-05-conductor-finish/boundary_quiet_replay.md.

    quiet_restart_replay.py run [--since YYYY-MM-DD] [--idle S]... [--dir D] [--min-bytes N]
    quiet_restart_replay.py gaps [--since YYYY-MM-DD] [--dir D]      his reply gaps after an ended turn
"""
import argparse
import datetime
import glob
import json
import os
import shutil
import statistics
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "Utils"))
TMP = tempfile.mkdtemp(prefix="quiet_replay_")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "state")     # decide() writes nothing real
os.environ["RM_SEAT_LOG_DIR"] = os.path.join(TMP, "seat_log")
os.environ["SEAT_RESTART_NO_TICK"] = "1"
import seat_restart as SR  # noqa: E402

TICK_S = 120                 # the Dispatcher's tick (rm-dispatcher.timer)
# budget: danger=a fire read as safe while he was still at the desk; ends no work: it only classes a fire in the report
GRACE_LOOK_S = 1800          # his message this soon after a fire: he was still at the desk
SEAT = "BENCH"
PID, START = 4242, 77


def bench_keys(sch=None):
    """-> the BENCH restart config as decide() reads it (the live schedule's keys over DEFAULTS)."""
    import dispatcher as D
    sch = sch or D.load_schedule(os.path.join(HERE, "dispatcher_schedule.json"))
    return sch, SR.config(sch)[SEAT]


def _schedule(sch, idle):
    s = json.loads(json.dumps(sch))
    s["seat_restart"]["seats"][SEAT]["backstop_quiet_idle_s"] = idle
    s["ledger_notes"] = False
    s["publish"] = False
    return s


def _session(sch, status):
    import session_match as SM
    name = SM.seat_names(SEAT, sch)[0]
    return {"name": name, "status": status, "sessionId": "replay", "pid": PID, "kind": "interactive",
            "cwd": "/replay", "procStart": str(START)}


def _helpers(base, t):
    """Subagents of the window alive at t: from their first to their last record (a stand-in for helpers_of)."""
    out = []
    for p in glob.glob(os.path.join(base, "subagents", "*.jsonl")):
        first = last = None
        try:
            with open(p, "rb") as f:
                for raw in f:
                    try:
                        ts = SR._ts(json.loads(raw).get("timestamp"))
                    except ValueError:
                        continue
                    if ts is not None:
                        first = ts if first is None else first
                        last = ts
        except OSError:
            return None
        if first is not None and first <= t < last:
            out.append({"id": os.path.basename(p), "alive": True, "last_at": last})
    return out


def _reading(sch, tx, lh, helpers, status, work=None, bg=()):
    def no_owner():
        raise AssertionError("the restart read the owner's presence")
    return {"paused": None, "owner": no_owner,
            "agents": {"state": "MEASURED", "sessions": [_session(sch, status)]},
            "seat_restart": {"request": lambda seat: None, "tx": lambda seat, s: tx,
                             "helpers": lambda seat, s: helpers, "killed": lambda seat: None,
                             "start": lambda pid: START, "birth": lambda pid: START,
                             "registered": lambda s: START,
                             "bridge": lambda seat: {"state": "MEASURED", "holders": []},
                             "game": lambda seat: None, "armed": lambda seat: None,
                             "intile": lambda seat, killed_at: None, "work": lambda seat, since: [],
                             "human_since": lambda seat, s, off, after: [],
                             "cursor": lambda seat, s, rs: SR.cursor_scan(work, rs.get("tx_offset")),
                             "last_human": lambda seat, s: lh,
                             "mode": lambda seat, s: {"mode": "auto", "at": None},
                             "pending": lambda seat, s: ["a background command runs (%d)" % len(bg)] if bg else []}}


def records(path):
    """-> [(t, raw line)] of the main transcript, in file order; lines with no time keep the time before them."""
    out, t = [], None
    with open(path, "rb") as f:
        for raw in f:
            if not raw.endswith(b"\n"):
                break
            try:
                r = json.loads(raw)
            except ValueError:
                continue
            ts = SR._ts(r.get("timestamp")) if isinstance(r, dict) else None
            t = ts if ts is not None else t
            if t is not None:
                out.append((t, raw))
    return out


def _background(r, bg):
    """Track the window's background commands: a run_in_background tool call or a Monitor starts one; the task
    notification that names its tool-use id ends it (a stand-in for conductor_holds, which reads live processes)."""
    c = (r.get("message") or {}).get("content")
    if r.get("type") == "assistant" and isinstance(c, list):
        for b in c:
            if isinstance(b, dict) and b.get("type") == "tool_use" and (
                    (b.get("input") or {}).get("run_in_background") or b.get("name") == "Monitor") \
                    and not SR.is_conductor_log_watcher(str((b.get("input") or {}).get("command") or "")):
                bg.add(b.get("id"))     # the Conductor log watcher ends with the window (conductor_holds)
    elif r.get("type") in ("user", "attachment") and bg:
        txt = json.dumps(r)            # a notice lands as a user record or as a queued_command attachment
        for i in list(bg):
            if i and ("<tool-use-id>%s</tool-use-id>" % i) in txt:
                bg.discard(i)


def replay(path, sch, peers, idle, quiet_line):
    """-> {fire_at (the kill), kind, asked_at, cancels, ctx, reason, his_next_s, end_at, peak_ctx} for one window and
    one quiet wait. A request goes through grace to the kill or a cancel on the real decide(), tick by tick."""
    recs = records(path)
    if not recs:
        return None
    s = _schedule(sch, idle)
    work = os.path.join(TMP, "w.jsonl")
    base = path[:-len(".jsonl")]
    st = {"seats": {}, "seat_restart": {}, "wakes": [], "recovers": [], "alarms": {}}
    out = {"fire_at": None, "kind": None, "asked_at": None, "cancels": 0, "end_at": recs[-1][0], "peak_ctx": 0,
           "ctx": None, "reason": None}
    bg = set()
    with open(work, "wb") as w:
        i, t = 0, recs[0][0]
        tick = (int(t) // TICK_S + 1) * TICK_S
        last_end = ctx = None
        while True:
            while i < len(recs) and recs[i][0] <= tick:
                w.write(recs[i][1])
                r = json.loads(recs[i][1])
                if not r.get("isSidechain"):
                    _background(r, bg)
                if r.get("type") == "assistant" and not r.get("isSidechain"):
                    u = (r.get("message") or {}).get("usage") or {}
                    n = sum(int(u.get(k) or 0) for k in ("input_tokens", "cache_read_input_tokens",
                                                         "cache_creation_input_tokens"))
                    ctx = n or ctx
                    out["peak_ctx"] = max(out["peak_ctx"], ctx or 0)
                    last_end = recs[i][0] if (r.get("message") or {}).get("stop_reason") == "end_turn" else None
                elif r.get("type") == "user" and not r.get("isSidechain"):
                    last_end = None
                i += 1
            w.flush()
            pending = (st["seat_restart"].get(SEAT) or {}).get("state") == "pending"
            if i >= len(recs) and not pending and (last_end is None or tick > recs[-1][0] + 4 * 3600):
                break
            if i >= len(recs) and tick > recs[-1][0] + 4 * 3600:
                break
            # cheap gate: decide() can start no restart unless a turn ended and the context is over the soft line;
            # a pending request is ticked whatever the window does (its grace, its cancel, its holds)
            if pending or (last_end is not None and ctx and ctx >= min(quiet_line, 110_000)):
                tx = SR.tx_summary(work, peers=peers)
                lh = SR.last_human(work, peers)
                status = "idle" if tx and tx.get("last_kind") == "assistant_end" else "busy"
                acts = []
                SR.decide(s, st, _reading(s, tx, lh, _helpers(base, tick), status, work, bg), float(tick), True,
                          lambda **kw: acts.append(kw))
                dos = [a.get("do") for a in acts]
                rs = st["seat_restart"].get(SEAT) or {}
                if "restart_request" in dos and out["asked_at"] is None:
                    out.update(asked_at=tick, ctx=(tx or {}).get("ctx_tokens"), reason=rs.get("reason"),
                               kind="quiet" if rs.get("quiet") else ("hard" if rs.get("hard") else "soft"))
                if "restart_cancel" in dos:
                    out["cancels"] += 1
                    out["asked_at"] = None
                if "restart_kill" in dos:
                    out["fire_at"] = tick
                    break
            tick += TICK_S
    if out["fire_at"] is not None:
        nxt = [t for t, raw in recs if t > out["fire_at"] and _his(raw, peers)]
        out["his_next_s"] = (nxt[0] - out["fire_at"]) if nxt else None
    return out


def _his(raw, peers):
    try:
        r = json.loads(raw)
    except ValueError:
        return False
    u = SR._queued_as_user(r) or (r if r.get("type") == "user" else None)
    return bool(u) and not r.get("isSidechain") and SR._is_human_input(u, peers)


def _pst(t):
    from zoneinfo import ZoneInfo
    return datetime.datetime.fromtimestamp(t, ZoneInfo("America/Los_Angeles")).strftime("%Y-%m-%d_%H:%M")


def windows(d, since, min_bytes):
    lo = datetime.datetime.fromisoformat(since).timestamp()
    return sorted(p for p in glob.glob(os.path.join(d, "*.jsonl"))
                  if os.path.getmtime(p) >= lo and os.path.getsize(p) >= min_bytes)


def summary(rows, idle):
    fired = [r for r in rows if r and r["fire_at"] is not None and r["fire_at"] <= r["end_at"] + TICK_S]
    q = [r for r in fired if r["kind"] == "quiet"]
    cut = [r for r in q if r.get("his_next_s") is not None and r["his_next_s"] <= GRACE_LOOK_S]
    early = [(r["end_at"] - r["fire_at"]) / 60.0 for r in q]
    return ("quiet wait %d s: %d window(s) replayed; quiet restart fires in %d, hard %d, soft %d; of the quiet fires, "
            "%d had his next message within %d min (he was still at the desk); median %.0f min before the window's "
            "real end; %d kill(s) after the window's last record not counted; %d request(s) cancelled" % (idle, len([r for r in rows if r]), len(q), sum(1 for r in fired if r["kind"] == "hard"),
                          sum(1 for r in fired if r["kind"] == "soft"), len(cut), GRACE_LOOK_S // 60,
                          statistics.median(early) if early else 0,
                          sum(1 for r in rows if r and r["fire_at"] is not None and r["fire_at"] > r["end_at"] + TICK_S),
                          sum(r["cancels"] for r in rows if r)))


def gaps(paths, peers):
    """-> seconds from each ended turn to his next typed message in the same window (the window's next record of his)."""
    out = []
    for p in paths:
        end = None
        for t, raw in records(p):
            r = json.loads(raw)
            if r.get("isSidechain"):
                continue
            if r.get("type") == "assistant":
                end = t if (r.get("message") or {}).get("stop_reason") == "end_turn" else None
            elif _his(raw, peers):
                if end is not None:
                    out.append(t - end)
                end = None
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--since", default="2026-11-14")
    r.add_argument("--idle", type=int, action="append")
    r.add_argument("--dir")
    r.add_argument("--min-bytes", type=int, default=1 << 20)
    r.add_argument("--rows", action="store_true", help="one line per window")
    g = sub.add_parser("gaps")
    g.add_argument("--since", default="2026-11-14")
    g.add_argument("--dir")
    g.add_argument("--min-bytes", type=int, default=1 << 20)
    a = p.parse_args(argv)
    import answer_first as AF
    d = a.dir or AF.default_dir()
    if not os.path.isdir(d):
        print("COULD NOT LOOK: no transcript folder %s" % d)
        return 3
    peers = SR.peer_names()
    paths = windows(d, a.since, a.min_bytes)
    try:
        if a.cmd == "gaps":
            g = sorted(gaps(paths, peers))
            if not g:
                print("gaps: no ended turn followed by a message of his in %d window(s) (looked)" % len(paths))
                return 0
            pct = lambda q: g[min(len(g) - 1, int(q * (len(g) - 1)))]   # noqa: E731
            print("gaps: %d replies in %d window(s); his reply after an ended turn: median %.0f s, 75%% %.0f s, "
                  "90%% %.0f s, 95%% %.0f s; over 5 min %d, over 10 min %d, over 20 min %d, over 30 min %d"
                  % (len(g), len(paths), pct(.5), pct(.75), pct(.9), pct(.95), sum(x > 300 for x in g),
                     sum(x > 600 for x in g), sum(x > 1200 for x in g), sum(x > 1800 for x in g)))
            return 0
        sch, cfg = bench_keys()
        for idle in a.idle or [cfg["backstop_quiet_idle_s"]]:
            rows = [replay(x, sch, peers, idle, cfg["backstop_quiet_tokens"]) for x in paths]
            if a.rows:
                for x, row in zip(paths, rows):
                    if row:
                        print("  %s peak %d fire %s %s his_next %s cancels %d" % (
                            os.path.basename(x)[:8], row["peak_ctx"], row["kind"] if row["fire_at"] else None,
                            _pst(row["fire_at"]) if row["fire_at"] else "-",
                            "-" if row.get("his_next_s") is None else "%.0f s" % row["his_next_s"], row["cancels"]))
            print(summary(rows, idle))
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
