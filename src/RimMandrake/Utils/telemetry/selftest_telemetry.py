#!/usr/bin/env python3
"""Selftest for the telemetry stack (TELEMETRY_BUILD_EVERY_TICK_ACCOUNTED). Offline and deterministic:
every check drives the real code against fixture streams in a temp dir, with a fake VictoriaMetrics.

  python3 src/RimMandrake/Utils/telemetry/selftest_telemetry.py          offline (run_selftests runs this)
  python3 src/RimMandrake/Utils/telemetry/selftest_telemetry.py --live   + the real stack on this machine:
        heartbeat fresh, VM and Grafana answering (via python.exe), alerts file current, no visible windows

Lessons written into this script (debug_process.md: a check for each, plus the false theories):
  * JawaBench `incident`/`awareness` rows repeat the `kind` key; json.loads keeps the LAST one and
    mis-files the row (an incident read as kind "stall"). The ingest keeps the first.            [kind]
  * bridge_calls rotates by rename (.jsonl -> .1). Cursors keyed by path re-read the renamed file;
    keyed by inode they follow it.                                                              [rotate]
  * A .1 backlog bigger than MAX_READ, read in the same pass as the live file, delivered a call's end before
    its start (bucket tool '?', then an unfinished call). Ordered sources stop at a partial file; an end
    that still comes first parks its row and the late start fills it.                              [order]
  * A paused window has tps 0 and tickMs 0: those are "did not tick", not zero speed. Not emitted. [paused]
  * FALSE THEORY: "Grafana windows come from the browser". They came from DETACHED_PROCESS: a detached
    parent has no console, so each gpx_* plugin child opened its own visible console. --live checks
    that no telemetry process owns a window.                                                    [windows]
  * The Store python launcher's pid is not the interpreter's pid; supervise judges telemetryd by its
    own heartbeat, or it restarts it every minute.                                              [heartbeat]
"""
from __future__ import annotations

import gzip
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import time
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
FAILS: list[str] = []
N = 0


def check(name, cond, detail=""):
    global N
    N += 1
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"  -- {detail}"))
    if not cond:
        FAILS.append(name)


def setup():
    tmp = tempfile.mkdtemp(prefix="telemetry_selftest_")
    j = os.path.join
    for d in ("jb/tps/flight", "jb/tps/exc", "jb/health", "scratch", "art", "inbox/changes", "inbox/wsl", "mirror", "ops/series"):
        os.makedirs(j(tmp, d), exist_ok=True)
    c = {"root": tmp, "db": j(tmp, "events.db"), "raw": j(tmp, "raw"), "state": j(tmp, "state"),
         "inbox": j(tmp, "inbox"), "logs": j(tmp, "logs"), "archive": j(tmp, "arch", "telemetry_archive"),
         "jawabench": j(tmp, "jb"), "bridge_calls": j(tmp, "scratch", "bridge_calls.jsonl"),
         "artpipe": j(tmp, "art"), "mirror": j(tmp, "mirror"), "vm_url": "http://fake",
         "game_mods": j(tmp, "rw", "Mods"), "modsconfig": j(tmp, "ModsConfig.xml"), "dirs": {}, "volumes": {},
         "vhdx": j(tmp, "none.vhdx"), "ops_watch_series": j(tmp, "ops", "series")}
    os.makedirs(j(tmp, "arch"), exist_ok=True)
    with open(j(tmp, "cfg.json"), "w") as f:
        json.dump(c, f)
    os.environ["TELEMETRY_CONFIG"] = j(tmp, "cfg.json")
    import tcommon
    tcommon.reset_cfg()
    return tmp, c


class FakeVM:
    def __init__(self):
        self.lines = []
        self.down = False

    def __call__(self, body: bytes):
        if self.down:
            raise ConnectionRefusedError("fake VM down")
        self.lines.extend(json.loads(x) for x in body.decode().splitlines() if x)

    def names(self):
        return {x["metric"]["__name__"] for x in self.lines}

    def of(self, name):
        return [x for x in self.lines if x["metric"]["__name__"] == name]


def iso(ts):
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(ts)) + ".000Z"


def w(path, rows, partial=None):
    with open(path, "a") as f:
        for r in rows:
            f.write((r if isinstance(r, str) else json.dumps(r)) + "\n")
        if partial:
            f.write(partial)


def vm_outage(tmp, now):
    import ingest
    import store
    from tcommon import cfg
    from urllib.error import URLError

    path = os.path.join(tmp, "outage.jsonl")
    db = os.path.join(tmp, "outage.db")
    spool = os.path.join(tmp, "outage_spool")
    source = ingest.Source("outage", lambda: [path],
                           lambda r, E, ref: E.point("rm_outage", {}, r["v"], r["t"]), archive=False)
    vm = FakeVM()
    vm.down = True
    sink = store.VMSink("http://fake", spool, vm)
    sink.MAX_PENDING = 256
    sink._spool = lambda body: False
    con = store.connect(db)
    # An existing store may already have held points in the old tail_state format.
    store.kv_set(con, ingest.TAIL_STATE_KEY, {"points": [["rm_outage", {}, -1, now - 1]]})
    con.commit()
    tailer = ingest.Tailer(con, sink, {})
    check("[tail-state] a legacy tail_state restores its held point", [p[2] for p in sink.points] == [-1])
    w(path, [{"t": now + i, "v": i} for i in range(255)])
    tailer.pass_source(source)
    w(path, [{"t": now + 255, "v": 255}])
    changes = con.total_changes
    tailer.pass_source(source)
    writes = con.total_changes - changes
    size = con.execute("SELECT length(v) FROM kv WHERE k=?", (ingest.TAIL_STATE_KEY,)).fetchone()[0]
    check("[tail-state] a full held queue keeps tail_state small and writes only the delta",
          size < 1024 and writes <= 4, f"tail_state is {size} bytes, {writes} row changes")
    con.close()

    con = store.connect(db)
    vm.down = False
    sink = store.VMSink("http://fake", spool, vm)
    tailer = ingest.Tailer(con, sink, {})
    reread = tailer.pass_source(source)
    tailer.commit_durable()
    con.close()
    con = store.connect(db)
    sink = store.VMSink("http://fake", spool, vm)
    tailer = ingest.Tailer(con, sink, {})
    tailer.commit_durable()
    got = [p["values"][0] for p in vm.of("rm_outage")]
    check("[tail-state] restart drains exactly the retained points without rereading committed rows",
          reread == 0 and got == list(range(256)), (reread, len(got)))

    vm.down = True
    sink._spool = lambda body: False
    w(path, [{"t": now + 256, "v": 256}])
    tailer.pass_source(source)
    con.close()
    import cli
    with patch.dict(cfg(), db=db):
        cli.main(["rebuild", "--since", "7d"])
    con = store.connect(db)
    clock, attempts = [100.0], []
    vm.down = False

    def hung(body):
        attempts.append(clock[0])
        if clock[0] == 100.0:
            raise URLError(TimeoutError("fake VM hung"))
        vm(body)

    sink = store.VMSink("http://fake", spool, hung)
    tailer = ingest.Tailer(con, sink, {})
    check("[tail-state] rebuild clears the held queue with the cursor rewind", not sink.points, len(sink.points))
    vm.lines.clear()
    with patch.object(store.time, "monotonic", lambda: clock[0]):
        tailer.pass_source(source)
        w(path, [{"t": now + 257, "v": 257}])
        tailer.pass_source(source)
        sink.flush()  # daemon's end-of-step flush: even spool replay must wait
        check("[vm-timeout] later passes do not POST during a timeout cooldown",
              attempts == [100.0] and "fake VM hung" in (sink.last_error or ""),
              f"{len(attempts)} POST attempts before the clock moved")
        clock[0] += 60
        sink.flush()
    got = [p["values"][0] for p in vm.of("rm_outage")]
    check("[vm-timeout] retry drains the spool and clears the timeout", got == list(range(258))
          and sink.last_error is None and not os.listdir(spool), (len(got), sink.last_error))
    con.close()


def main(argv) -> int:
    tmp, c = setup()
    import analysis
    import ingest
    import store
    from tcommon import loads, parse_ts
    check("[loads] deeply nested JSON is one bad row (None), not a RecursionError that stalls the file",
          loads(b"[" * 100000 + b"]" * 100000) is None)
    check("[parse_ts] a boolean is not a time", parse_ts(True) is None and parse_ts(1.5e9) == 1.5e9)
    check("[parse_ts] an integer past float range is None, not an OverflowError", parse_ts(10 ** 400) is None)
    con = None
    try:
        # ---------------------------------------------------------------- parsing
        r = loads('{"seq":1,"kind":"incident","type":"stall","kind":"stall","gapS":41}')
        check("[kind] duplicate kind keeps the envelope's", r["kind"] == "incident" and r["kind_2"] == "stall", r)
        check("parse_ts Z / offset / epoch-ms", abs(parse_ts("2026-10-11T14:09:43-0700") - parse_ts("2026-10-11T21:09:43Z")) < 1
              and parse_ts(1791754000000) == 1791754000.0)

        # ---------------------------------------------------------------- ingest
        vm = FakeVM()
        sink = store.VMSink(url="http://fake", spool_dir=os.path.join(tmp, "spool"), post=vm)
        con = store.connect()
        latest: dict = {}
        T = ingest.Tailer(con, sink, latest)
        S = {s.name: s for s in ingest.make_sources()}
        t0 = time.time() - 600
        tps = os.path.join(c["jawabench"], "tps", "tps_x_sess_1_000.jsonl")
        base = {"v": 2, "session": "abcdef0123456789"}
        w(tps, [
            {**base, "seq": 1, "utc": iso(t0), "kind": "session", "pid": 1, "modDigest": "d1", "modOrderDigest": "o1",
             "build": "b1", "mods": 26},
            {**base, "seq": 2, "utc": iso(t0 + 5), "kind": "sample", "state": "paused", "dTicks": 0, "tps": 0, "tickMs": 0,
             "ratio": None, "mult": 0, "heapMB": 600, "fps": 60, "gc": 10},
            {**base, "seq": 3, "utc": iso(t0 + 6), "kind": "sample", "state": "run", "dTicks": 300, "tps": 60, "tickMs": 7,
             "ratio": 1.0, "mult": 1, "heapMB": 610, "gc": 12, "tier": "test",
             "attr": {"tick": [300, 2100, 30], "mapComp": [300, 600, 9]}, "worst": [{"ms": 31}, {"ms": 45}],
             "hist": [[1, 250], [4, 48], [27, 2]], "histV": 1,
             "exc": {"n": 7, "sup": 2, "e": 5, "w": 2, "m": 0, "rep": 0, "over": 0, "top": [["E:NRE at #", 5]]},
             "br": {"calls": 3, "mainMs": 4.5, "qMaxMs": 1.2}},
            '{"seq":4,"v":2,"utc":"%s","mono":1,"session":"abcdef0123456789","kind":"incident","type":"stall","kind":"stall","gapS":41}' % iso(t0 + 7),
            {**base, "seq": 5, "utc": iso(t0 + 8), "kind": "context", "maps": [{"id": 0, "biome": "Desert", "pawns": 9, "things": 100}],
             "mapCount": 1, "worldPawns": 4, "workingSetMB": 0},
            {**base, "seq": 6, "utc": iso(t0 + 9), "kind": "flight", "file": "flight_abc_6.jsonl.gz", "trigger": "tick>250ms",
             "tickFrom": 100, "tickTo": 8291, "worstDurUs": 512000},
            {**base, "seq": 7, "utc": iso(t0 + 10), "kind": "mapcomp", "type": "MapComponent_X", "mod": "HugeThings",
             "msPerTick": 70.1, "calls": 900, "maxMs": 120, "ticks": 900},
        ], partial='{"seq":8,"utc":"%s","kind":"sam' % iso(t0 + 11))
        T.pass_source(S["tps"])
        sink.flush()
        names = vm.names()
        check("every game series carries the mod set (A) and versions (B)", all(
            x["metric"].get("mods") == "d1" and x["metric"].get("modver") == "o1" for x in vm.of("rm_game_heap_mb")),
            vm.of("rm_game_heap_mb"))
        check("[paused] a paused window emits no tps/tick_ms point",
              len(vm.of("rm_game_tps")) == 1 and len(vm.of("rm_game_tick_ms")) == 1, vm.of("rm_game_tps"))
        check("sample -> stage, worst tick, heap, running", {"rm_game_stage_ms", "rm_game_worst_tick_ms", "rm_game_heap_mb",
                                                            "rm_game_running"} <= names, names)
        check("P2 fields -> hist / exc / bridge occupancy series",
              {"rm_game_tick_hist", "rm_game_exc", "rm_game_exc_suppressed", "rm_game_bridge_main_ms"} <= names, names)
        les = sorted(x["metric"]["le"] for x in vm.of("rm_game_tick_hist"))
        check("hist buckets -> ms upper edges (bucket 1 = 0.363 ms, 27 = +Inf)", les == ["+Inf", "0.363", "1.11"], les)
        check("context: workingSetMB 0 is not emitted (unread, not zero)", not vm.of("rm_game_working_set_mb"))
        kinds = {r[0] for r in con.execute("SELECT kind FROM events")}
        check("[kind] incident lands as an incident event", "incident" in kinds and "stall" not in kinds, kinds)
        check("flight + mapcomp tables", con.execute("SELECT COUNT(*) FROM flight").fetchone()[0] == 1
              and con.execute("SELECT ms_per_tick FROM mapcomp").fetchone()[0] == 70.1)
        check("exception signature counted", con.execute("SELECT n FROM exc_sigs").fetchone()[0] == 5)
        before = con.execute("SELECT COUNT(*) FROM events").fetchone()[0]
        w(tps, ['ple","session":"abcdef0123456789","state":"run","dTicks":10,"tps":50,"mult":1}'])
        T.pass_source(S["tps"])
        check("partial line waits, then the completed line is read once",
              T.stats["tps"]["bad"] == 0 and con.execute("SELECT COUNT(*) FROM events").fetchone()[0] == before)
        T.pass_source(S["tps"])
        check("idempotent re-pass reads nothing", T.stats["tps"]["rows"] == 8, T.stats["tps"])
        # [rebuild] `telemetry rebuild` forgets cursors and re-reads: counts and raw copies must not double
        T.flush_raw(force=True)
        import cli
        had_state = store.kv_get(con, ingest.TAIL_STATE_KEY) is not None
        cli.main(["rebuild", "--since", "7d"])
        check("[vm-crash] rebuild drops the saved open bridge buckets with the cursors (the re-read counts them again)",
              had_state and store.kv_get(con, ingest.TAIL_STATE_KEY) is None, had_state)
        T.pass_source(S["tps"])
        T.flush_raw(force=True)
        check("[rebuild] re-reading a file does not re-count exception signatures",
              con.execute("SELECT n FROM exc_sigs").fetchone()[0] == 5, con.execute("SELECT n FROM exc_sigs").fetchone()[0])
        with gzip.open(__import__("glob").glob(os.path.join(c["raw"], "tps", "*.gz"))[0], "rt") as f:
            n_raw = sum(1 for _ in f)
        check("[rebuild] re-reading a file does not re-append its raw copy", n_raw == 8, n_raw)

        # [truncate] a file that shrank under its cursor (same inode) is re-read from 0: its new rows sit at old
        # offsets, so a ref of source:basename:offset alone made every INSERT OR IGNORE drop them
        ino = os.stat(tps).st_ino
        ev0 = con.execute("SELECT COUNT(*) FROM events").fetchone()[0]
        resets0 = T.stats["tps"]["resets"]
        with open(tps, "rb") as fh:     # where the old exception sample and incident rows sat
            old = fh.read().split(b"\n")
        offs, pos = {}, 0
        for ln in old:
            offs[json.loads(ln).get("seq") if ln.startswith(b'{"') and b'"seq"' in ln else None] = (pos, len(ln))
            pos += len(ln) + 1
        (x_off, x_len), (i_off, _) = offs[3], offs[4]

        def padded(row, n):     # a row exactly n bytes long, so the next one lands on the old offset too
            t = json.dumps({**row, "pad": ""})
            return json.dumps({**row, "pad": "p" * (n - len(t))})
        new_rows = [padded({"seq": 19, "utc": iso(t0 + 19), "kind": "filler"}, x_off - 1),
                    padded({**base, "seq": 20, "utc": iso(t0 + 20), "kind": "sample", "state": "run", "dTicks": 60,
                            "tps": 60, "tickMs": 5, "mult": 1,
                            "exc": {"n": 3, "sup": 0, "e": 3, "w": 0, "m": 0, "rep": 0, "over": 0,
                                    "top": [["E:NRE at #", 3]]}}, i_off - x_off - 1),
                    json.dumps({**base, "seq": 21, "utc": iso(t0 + 21), "kind": "incident", "type": "stall", "gapS": 12})]
        with open(tps, "w") as fh:  # truncate in place: the new rows sit exactly on the old rows' offsets
            fh.write("\n".join(new_rows) + "\n")
        check("[truncate] fixture: new rows on the old offsets, file shorter than the cursor",
              os.path.getsize(tps) < pos and len(new_rows[0]) == x_off - 1 and len(new_rows[1]) == i_off - x_off - 1,
              (os.path.getsize(tps), pos))
        T.pass_source(S["tps"])
        check("[truncate] the shrunk file kept its inode and was counted as a reset",
              os.stat(tps).st_ino == ino and T.stats["tps"]["resets"] == resets0 + 1, T.stats["tps"])
        n_exc = con.execute("SELECT n FROM exc_sigs").fetchone()[0]
        check("[truncate] an exception count written after the reset is counted, not deduped on an old ref",
              n_exc == 8, n_exc)
        ev1 = con.execute("SELECT COUNT(*) FROM events").fetchone()[0]
        check("[truncate] an event written after the reset lands, not INSERT-OR-IGNOREd on an old ref",
              ev1 > ev0 and con.execute("SELECT COUNT(*) FROM events WHERE kind='incident' AND ts>=?",
                                        (t0 + 20,)).fetchone()[0] == 1, (ev0, ev1))
        cli.main(["rebuild", "--since", "7d"])
        T.pass_source(S["tps"])
        check("[truncate] a rebuild of the new generation stays idempotent",
              con.execute("SELECT n FROM exc_sigs").fetchone()[0] == 8
              and con.execute("SELECT COUNT(*) FROM events").fetchone()[0] == ev1,
              con.execute("SELECT n FROM exc_sigs").fetchone()[0])
        # [replace] a new file under the same name (offset 0 again; Linux may hand back the same inode) is the same trap
        os.remove(tps)
        w(tps, [{**base, "seq": 30, "utc": iso(t0 + 30), "kind": "incident", "type": "stall", "gapS": 13}])
        T.pass_source(S["tps"])
        check("[truncate] a file replaced under the same name lands its rows too",
              con.execute("SELECT COUNT(*) FROM events").fetchone()[0] == ev1 + 1,
              con.execute("SELECT COUNT(*) FROM events").fetchone()[0])
        check("[truncate] row_ref names the row: same place + same bytes = same ref, other bytes = other ref",
              ingest.row_ref("tps", "a.jsonl", 0, b'{"a":1}') == ingest.row_ref("tps", "a.jsonl", 0, b'{"a":1}')
              != ingest.row_ref("tps", "a.jsonl", 0, b'{"a":2}'))
        # [twins] a new generation's row byte-identical to an old row at the same offset: the line hash alone
        # matches the old ref, so only the file generation (inode + resets, cursors.gen) keeps the new row
        twin = {**base, "seq": 30, "utc": iso(t0 + 30), "kind": "incident", "type": "stall", "gapS": 13}

        def put(rows):      # rewrite in place (w() appends): same inode, size = these rows
            with open(tps, "w") as fh:
                fh.write("".join(json.dumps(r) + "\n" for r in rows))

        def tps_gen():
            return con.execute("SELECT gen FROM cursors WHERE src='tps' AND key=?",
                               (f"ino:{os.stat(tps).st_ino}",)).fetchone()[0]
        put([twin, {**base, "seq": 31, "utc": iso(t0 + 31), "kind": "incident", "type": "stall", "gapS": 14}])
        T.pass_source(S["tps"])     # longer than the cursor: an append read; the twin at offset 0 is the row
        ev2, gen0 = con.execute("SELECT COUNT(*) FROM events").fetchone()[0], tps_gen()     # [replace] ingested
        check("[twins] fixture: the twin already sits ingested at offset 0 of this file",
              con.execute("SELECT COUNT(*) FROM events WHERE src_ref LIKE ?",
                              (f"tps:{os.path.basename(tps)}:%:0:%",)).fetchone()[0] >= 1)
        put([twin])         # truncated back under the cursor: the same bytes at offset 0, a new generation
        T.pass_source(S["tps"])
        check("[twins] a byte-identical row at an old offset after a truncation reset is ingested",
              con.execute("SELECT COUNT(*) FROM events").fetchone()[0] == ev2 + 1,
              (ev2, con.execute("SELECT COUNT(*) FROM events").fetchone()[0]))
        check("[twins] the reset is recorded as the cursor's generation", tps_gen() == gen0 + 1, (gen0, tps_gen()))
        n_twin = con.execute("SELECT COUNT(*) FROM events").fetchone()[0]
        put([])             # emptied: nothing to read, but the reset must still be recorded
        T.pass_source(S["tps"])
        def committed_gen():    # through a second connection: only what ingest committed
            ro = store.connect(c["db"], readonly=True)
            try:
                return ro.execute("SELECT gen FROM cursors WHERE src='tps' AND key=?",
                                  (f"ino:{os.stat(tps).st_ino}",)).fetchone()[0]
            finally:
                ro.close()
        def committed_head():
            ro = store.connect(c["db"], readonly=True)
            try:
                return ro.execute("SELECT head FROM cursors WHERE src='tps' AND key=?",
                                  (f"ino:{os.stat(tps).st_ino}",)).fetchone()[0]
            finally:
                ro.close()
        check("[twins] the emptied pass committed its reset (no row, event or point to carry a commit)",
              committed_gen() == gen0 + 2)   # read before the refill pass, whose rows would commit it anyway
        put([twin])         # refilled to exactly the old length with the same bytes
        T.pass_source(S["tps"])
        check("[twins] a file emptied then refilled to its old length lands the twin (the empty pass kept the reset)",
              con.execute("SELECT COUNT(*) FROM events").fetchone()[0] == n_twin + 1 and tps_gen() == gen0 + 2,
              (n_twin, con.execute("SELECT COUNT(*) FROM events").fetchone()[0], tps_gen()))
        put([twin, {**base, "seq": 33, "utc": iso(t0 + 33), "kind": "incident", "type": "stall", "gapS": 16}])
        T.pass_source(S["tps"])
        n_frag = con.execute("SELECT COUNT(*) FROM events").fetchone()[0]
        with open(tps, "w") as fh:  # truncated to a partial line: no whole row to read this pass
            fh.write(json.dumps(twin)[:40])
        T.pass_source(S["tps"])
        check("[twins] the partial-line pass committed its reset", committed_gen() == gen0 + 3, committed_gen())
        put([twin, {**base, "seq": 33, "utc": iso(t0 + 33), "kind": "incident", "type": "stall", "gapS": 16}])
        T.pass_source(S["tps"])     # refilled to the old length with the same bytes
        check("[twins] a file truncated to a partial line then refilled lands both twins",
              con.execute("SELECT COUNT(*) FROM events").fetchone()[0] == n_frag + 2,
              (n_frag, con.execute("SELECT COUNT(*) FROM events").fetchone()[0]))
        with open(tps + ".new", "w") as fh:  # replaced under the same name by a file made while the old one
            fh.write(json.dumps(twin) + "\n")   # still existed: a distinct inode, a fresh cursor at gen 0
        os.replace(tps + ".new", tps)
        T.pass_source(S["tps"])
        ev3 = con.execute("SELECT COUNT(*) FROM events").fetchone()[0]
        check("[twins] a same-name replacement holding the twin row lands it, under the new file's inode",
              ev3 == ev2 + 6 and con.execute("SELECT COUNT(*) FROM events WHERE src_ref LIKE ?",
                                             (f"tps:%:{os.stat(tps).st_ino}.0:0:%",)).fetchone()[0] == 1, (ev2, ev3))
        rows0 = T.stats["tps"]["rows"]
        cli.main(["rebuild", "--since", "7d"])
        T.pass_source(S["tps"])
        check("[twins] a rebuild re-reads the current generation and stays idempotent (rebuild keeps cursors.gen)",
              con.execute("SELECT COUNT(*) FROM events").fetchone()[0] == ev3 and T.stats["tps"]["rows"] > rows0,
              (ev3, con.execute("SELECT COUNT(*) FROM events").fetchone()[0], T.stats["tps"]["rows"] - rows0))
        check("[twins] row_ref carries the generation: same bytes + place, other generation = other ref",
              ingest.row_ref("tps", "a.jsonl", 0, b'{"a":1}', "7.0") != ingest.row_ref("tps", "a.jsonl", 0, b'{"a":1}', "7.1")
              != ingest.row_ref("tps", "a.jsonl", 0, b'{"a":1}', "8.1"))
        old_db = os.path.join(os.path.dirname(c["db"]), "old_schema.db")   # a store made before cursors.gen
        o = sqlite3.connect(old_db)
        o.execute("CREATE TABLE cursors(src TEXT, key TEXT, ino TEXT, offset INTEGER, size INTEGER, mtime REAL, "
                  "done INTEGER DEFAULT 0, PRIMARY KEY(src, key))")
        o.commit(); o.close()
        o = store.connect(old_db)
        check("[twins] an existing store gains cursors.gen on connect",
              "gen" in {r[1] for r in o.execute("PRAGMA table_info(cursors)")})
        check("[twins] an existing store gains cursors.head on connect",
              "head" in {r[1] for r in o.execute("PRAGMA table_info(cursors)")})
        o.close()

        # [regrown] the size check sees nothing when a file comes back at least as long as the cursor between passes:
        # every row before the old offset was skipped. The head fingerprint (cursors.head) is what tells them apart.
        stall = {**base, "kind": "incident", "type": "stall"}

        def row(seq):
            return {**stall, "seq": seq, "utc": iso(t0 + seq), "gapS": seq}

        def landed(*seqs):      # each fixture row has its own ts
            return [con.execute("SELECT COUNT(*) FROM events WHERE kind='incident' AND ts=?",
                                (float(int(t0 + q)),)).fetchone()[0] for q in seqs]

        def tps_cur():
            return con.execute("SELECT offset,gen,head FROM cursors WHERE src='tps' AND key=?",
                               (f"ino:{os.stat(tps).st_ino}",)).fetchone()
        put([row(40)])
        T.pass_source(S["tps"])
        ino, cur0, resets0 = os.stat(tps).st_ino, tps_cur(), T.stats["tps"]["resets"]
        put([row(41), row(42), row(43)])    # same inode, past the old cursor, no pass saw it short
        check("[regrown] fixture: same inode, longer than the cursor",
              os.stat(tps).st_ino == ino and os.path.getsize(tps) > cur0["offset"], (os.path.getsize(tps), tuple(cur0)))
        T.pass_source(S["tps"])
        check("[regrown] a same-inode file regrown past its cursor lands the rows before the old offset",
              landed(41, 42, 43) == [1, 1, 1], landed(41, 42, 43))
        check("[regrown] it was counted as a reset and took a new generation",
              T.stats["tps"]["resets"] == resets0 + 1 and tps_cur()["gen"] == cur0["gen"] + 1, tuple(tps_cur()))
        T.pass_source(S["tps"])
        check("[regrown] the new head is recorded: the next pass is no second reset",
              T.stats["tps"]["resets"] == resets0 + 1 and landed(41, 42, 43) == [1, 1, 1], T.stats["tps"])
        w(tps, [row(44)])
        T.pass_source(S["tps"])
        check("[regrown] plain appends after it are appends: read once, no reset",
              landed(41, 42, 43, 44) == [1, 1, 1, 1] and T.stats["tps"]["resets"] == resets0 + 1, landed(41, 42, 43, 44))
        size_eq = os.path.getsize(tps)
        put([row(45), row(46), row(47), row(48)])   # back to exactly the cursor's length: the early "nothing new" exit
        check("[regrown] fixture: exactly the old length", os.path.getsize(tps) == size_eq, (os.path.getsize(tps), size_eq))
        T.pass_source(S["tps"])
        check("[regrown] a file regrown to exactly its old length lands its rows",
              landed(45, 46, 47, 48) == [1, 1, 1, 1], landed(45, 46, 47, 48))
        # a new file on a dead file's inode. ext4 hands the inode back only sometimes, so the key is pinned: to the
        # tailer that is all an inode is
        fk0, T._file_key = T._file_key, lambda st, path: "ino:recycled"
        try:
            put([row(50)])
            T.pass_source(S["tps"])
            with open(tps + ".new", "w") as fh:
                fh.write("".join(json.dumps(row(q)) + "\n" for q in (51, 52, 53)))
            os.replace(tps + ".new", tps)
            T.pass_source(S["tps"])
            check("[regrown] a new file reusing a deleted file's inode lands its rows",
                  landed(50, 51, 52, 53) == [1, 1, 1, 1], landed(50, 51, 52, 53))
            # a new file on the same inode caught mid-write of its first row: no whole line to fingerprint yet
            with open(tps + ".new", "w") as fh:
                fh.write(json.dumps(row(54)) + " " * 2000)   # past the old cursor, short of HEAD_BYTES
            os.replace(tps + ".new", tps)
            T.pass_source(S["tps"])
            with open(tps, "a") as fh:
                fh.write("\n" + json.dumps(row(55)) + "\n")
            T.pass_source(S["tps"])
            check("[regrown] a new head caught mid-line resets, then lands its rows once it is whole",
                  landed(54, 55) == [1, 1], landed(54, 55))
        finally:
            T._file_key = fk0
        # a same-inode rebuild keeps the fingerprint and must not read as a new file
        put([row(60), row(61)])
        T.pass_source(S["tps"])
        ev_rb, resets_rb = con.execute("SELECT COUNT(*) FROM events").fetchone()[0], T.stats["tps"]["resets"]
        cli.main(["rebuild", "--since", "7d"])
        T.pass_source(S["tps"])
        check("[regrown] a rebuild of an unchanged file is no reset and adds no rows",
              T.stats["tps"]["resets"] == resets_rb and con.execute("SELECT COUNT(*) FROM events").fetchone()[0] == ev_rb,
              (resets_rb, T.stats["tps"]["resets"], ev_rb))
        # a cursor from before cursors.head, on a file with nothing new: its first pass must record the head by
        # itself, or a later regrowth has nothing to differ from (the pass reads no row, so nothing else commits)
        con.execute("UPDATE cursors SET head=NULL WHERE src='tps' AND key=?", (f"ino:{os.stat(tps).st_ino}",))
        con.commit()
        resets_up = T.stats["tps"]["resets"]
        T.pass_source(S["tps"])
        check("[regrown] an old cursor takes the head as it stands: no reset, committed by a pass that read nothing",
              T.stats["tps"]["resets"] == resets_up and committed_head() is not None, committed_head())
        put([row(62), row(63), row(64)])
        T.pass_source(S["tps"])
        check("[regrown] a cursor upgraded from before cursors.head catches the next regrowth",
              landed(62, 63, 64) == [1, 1, 1], landed(62, 63, 64))
        hp = ingest.head_print
        check("[regrown] head_print: None until a whole line or HEAD_BYTES; appends never change a value once set",
              hp(b"") is None and hp(b"abc") is None and hp(b"abc\n") == hp(b"abc\nmore")
              and hp(b"x" * ingest.HEAD_BYTES) == hp(b"x" * ingest.HEAD_BYTES + b"tail\n")
              and hp(b"abc\n") != hp(b"abd\n"))
        raw_big = b"y" * (ingest.HEAD_BYTES + 50) + b"\nz\n"
        seen = [hp(raw_big[:k][:ingest.HEAD_BYTES]) for k in range(len(raw_big) + 1)]
        check("[regrown] head_print is stable for every split of an oversized first row",
              len({v for v in seen if v is not None}) == 1, len(set(seen)))
        small = b'{"a":1}\n{"b":2}\n'
        seen = [hp(small[:k]) for k in range(len(small) + 1)]
        check("[regrown] head_print is stable for every split of an ordinary file",
              len({v for v in seen if v is not None}) == 1 and seen[:7] == [None] * 7, seen)

        # bridge: rotation by rename, buckets
        bc = c["bridge_calls"]
        tb = int(t0 // 10) * 10 + 100
        rows = []
        for i in range(6):
            rows.append({"ev": "start", "cid": f"c{i}", "tool": "jawa/a" if i < 4 else "jawa/b", "t": iso(tb + i)})
            rows.append({"ev": "end", "cid": f"c{i}", "ms": 10 * (i + 1), "success": i != 5, "t": iso(tb + i)})
        w(bc, rows[:6])
        T.pass_source(S["bridge"])
        os.replace(bc, bc + ".1")
        w(bc + ".1", rows[6:8])
        w(bc, rows[8:] + [{"ev": "start", "cid": "late", "tool": "jawa/a", "t": iso(tb + 60)},
                          {"ev": "end", "cid": "late", "ms": 1, "success": True, "t": iso(tb + 60)}])
        T.pass_source(S["bridge"])
        T.pass_source(S["bridge"])
        n_calls = con.execute("SELECT COUNT(*) FROM bridge_calls WHERE ms IS NOT NULL").fetchone()[0]
        check("[rotate] every call read exactly once across the rename", n_calls == 7, n_calls)
        sink.flush()
        a = [x for x in vm.of("rm_bridge_calls") if x["metric"]["tool"] == "jawa/a"]
        check("bridge 10 s bucket: count / sum / max", a and a[0]["values"] == [4.0]
              and vm.of("rm_bridge_ms_max")[0]["values"][0] >= 40, a)
        check("bridge errors counted", sum(x["values"][0] for x in vm.of("rm_bridge_errors")) == 1)
        check("[bridge] when calls stop, an idle pass closes the last open bucket",
              any(x["timestamps"] == [(tb + 60) * 1000] for x in a), [x["timestamps"] for x in a])
        check("[freshness] bridge rows advance the bridge source's freshness",
              abs((T.stats["bridge"]["last_row_ts"] or 0) - (tb + 60)) < 1, T.stats["bridge"])
        hb_ = int(time.time() // 10) * 10    # a bucket the wall clock is still inside: idle passes must not split it
        with patch.object(ingest.time, "time", return_value=hb_ + 5):
            w(bc, [{"ev": "start", "cid": "h1", "tool": "jawa/h", "t": iso(hb_ + 1)},
                   {"ev": "end", "cid": "h1", "ms": 3, "success": True, "t": iso(hb_ + 1)}])
            T.pass_source(S["bridge"])
            T.pass_source(S["bridge"])
            w(bc, [{"ev": "start", "cid": "h2", "tool": "jawa/h", "t": iso(hb_ + 4)},
                   {"ev": "end", "cid": "h2", "ms": 5, "success": True, "t": iso(hb_ + 4)}])
            T.pass_source(S["bridge"])
        ingest.flush_bridge_buckets(ingest.Emit(con, sink, latest), force=True)
        sink.flush()
        hp = [x["values"] for x in vm.of("rm_bridge_calls") if x["metric"]["tool"] == "jawa/h"]
        check("[bridge] an idle pass leaves a bucket the clock is still inside open (one point, both calls)",
              hp == [[2.0]], hp)

        # unknown success (non-dict result) is NULL, not a failure; status decides
        w(bc, [{"ev": "start", "cid": "u1", "tool": "jawa/u", "t": iso(tb + 70)},
               {"ev": "end", "cid": "u1", "ms": 5, "status": "ok", "success": None, "t": iso(tb + 70)},
               {"ev": "start", "cid": "u2", "tool": "jawa/u", "t": iso(tb + 71)},
               {"ev": "end", "cid": "u2", "ms": 5, "status": "error", "success": None, "t": iso(tb + 71)}])
        T.pass_source(S["bridge"])
        import tcommon as _ing
        u = {r[0]: r[1] for r in con.execute("SELECT cid, success FROM bridge_calls WHERE cid IN ('u1','u2')")}
        check("[success] unknown stored NULL; failure judged by status",
              u == {"u1": None, "u2": None} and not _ing.bridge_failed(None, "ok") and _ing.bridge_failed(None, "error")
              and _ing.bridge_failed(0, "ok") and not _ing.bridge_failed(1, "ok"), u)

        # [order] a rotated .1 holding a backlog past MAX_READ: the starts sit in .1's unread tail, the ends in the live
        # file. Reading the live file in the same pass delivered each end first (tool '?', then an unfinished call).
        # The old .1 stays open until the new live file exists: ext4 would hand the freed inode to the new file and
        # this would become a test of the recycled-inode reset ([regrown]) instead of order.
        with open(bc + ".1", "rb"):
            os.replace(bc, bc + ".1")
            w(bc + ".1", [{"ev": "start", "cid": f"o{i}", "tool": "jawa/o", "t": iso(tb + 80),
                                "script": "s" * 250} for i in range(10)])    # fat starts: the ends would outrun them
            time.sleep(0.02)
            w(bc, [{"ev": "end", "cid": f"o{i}", "ms": 2, "success": True, "t": iso(tb + 81)} for i in range(10)])
        mr0, ingest.MAX_READ = ingest.MAX_READ, 400
        try:
            for _ in range(30):     # one ~330-byte start per 400-byte read: 10 starts need 10 passes
                T.pass_source(S["bridge"])
        finally:
            ingest.MAX_READ = mr0
        ingest.flush_bridge_buckets(ingest.Emit(con, sink, latest), force=True)
        sink.flush()
        oc = con.execute("SELECT COUNT(*) FROM bridge_calls WHERE cid LIKE 'o%' AND tool='jawa/o' AND ts IS NOT NULL "
                         "AND ms IS NOT NULL").fetchone()[0]
        qn = [x for x in vm.of("rm_bridge_calls") if x["metric"]["tool"] == "?"]
        check("[order] a .1 backlog past MAX_READ drains before the live file: no call ends before it starts",
              oc == 10 and not qn, (oc, qn))
        # an end that still arrives first (no start yet) is parked in the row; its start fills tool and ts, never lost
        w(bc, [{"ev": "end", "cid": "p1", "ms": 4, "success": True, "t": iso(tb + 90)}])
        T.pass_source(S["bridge"])
        w(bc, [{"ev": "start", "cid": "p1", "tool": "jawa/p", "t": iso(tb + 89)}])
        T.pass_source(S["bridge"])
        p1 = con.execute("SELECT ts, ts_end, tool, ms FROM bridge_calls WHERE cid='p1'").fetchone()
        check("[order] an end before its start keeps the end; the late start fills tool and ts",
              p1 is not None and tuple(p1) == (float(tb + 89), float(tb + 90), "jawa/p", 4.0), p1 and tuple(p1))
        w(bc, [{"ev": "end", "cid": "p2", "ms": 6, "success": True, "t": iso(tb + 91)}])     # its start is lost
        T.pass_source(S["bridge"])
        ingest.flush_bridge_buckets(ingest.Emit(con, sink, latest), force=True)
        sink.flush()
        pv = {x["metric"]["tool"]: x["values"] for x in vm.of("rm_bridge_calls") if x["metric"]["tool"] in ("jawa/p", "?")}
        check("[order] a parked end is counted under its late start's tool; one whose start never comes under '?'",
              pv == {"jawa/p": [1.0], "?": [1.0]} and not ingest._BRIDGE_PARKED, pv)

        # changes inbox + emit helper
        import telemetry_emit
        ok = telemetry_emit.emit_change("deploy", "HugeThings", sha="abc123", detail={"mods": {"HugeThings": 3}})
        T.pass_source(S["changes"])
        d = con.execute("SELECT subject, sha FROM events WHERE kind='deploy'").fetchone()
        check("emit_change -> deploy event", ok and d and d[0] == "HugeThings" and d[1] == "abc123", d)

        # wsl inbox
        w(os.path.join(c["inbox"], "wsl", "wsl_x.jsonl"), [
            {"src": "memwatch_sample", "ts": "2026-10-11T14:09:43-0700", "cgroups": {
                "claude-seats.slice/claude-seat-BENCH-1130.scope": {"current": 5, "stat": {"shmem": 1}, "psi": {}, "events": {}}}},
            {"src": "ledger", "ts": "2026-10-11T20:00:00Z", "event": "bridge", "state": "taken", "seat": "BENCH", "_h": "aa"},
            {"src": "ledger", "ts": "2026-10-11T20:00:00Z", "event": "bridge", "state": "taken", "seat": "BENCH", "_h": "aa"},
            {"src": "wsl_host", "ts": time.time(), "disk_used": 300 << 30, "mem_avail": 1, "mem_total": 2},
        ])
        T.pass_source(S["wsl"])
        sink.flush()
        check("memwatch cgroup label drops the pid", any(x["metric"].get("cg") == "claude-seats.slice/seat-BENCH"
                                                         for x in vm.of("rm_cg_mem_bytes")))
        check("ledger rows dedupe by line hash", con.execute("SELECT COUNT(*) FROM events WHERE kind='bridge_hold'").fetchone()[0] == 1)
        mr0, ingest.MAX_READ = ingest.MAX_READ, 128
        try:    # a row longer than one whole read must not stall the file; a measured 0 is a point, not None
            # a row over 2x MAX_READ whose bytes from 256 on are a valid objstore row: that fragment is the long
            # row's tail and must not land as a row of its own (store_bytes 5 would be a phantom point)
            bad0 = T.stats.get("wsl", {}).get("bad", 0)
            with open(os.path.join(c["inbox"], "wsl", "wsl_long.jsonl"), "wb") as fh:
                fh.write(b"x" * 256 + json.dumps({"src": "objstore", "ts": time.time(), "store_bytes": 5}).encode()
                         + b"\n" + json.dumps({"src": "objstore", "ts": time.time(), "store_bytes": 0,
                                                "store_hardlinked_bytes": 7}).encode() + b"\n")
            for _ in range(8):
                T.pass_source(S["wsl"])
        finally:
            ingest.MAX_READ = mr0
        sink.flush()
        ob = [x["values"] for x in vm.of("rm_objstore_bytes")]
        check("[tail] a row past 2x MAX_READ is skipped, its tail is not a row, the next row still lands; "
              "store_bytes 0 stays 0", ob == [[0.0]], ob)
        check("[tail] the oversized row counts as one bad row, not one per read", T.stats["wsl"]["bad"] - bad0 == 1,
              T.stats["wsl"]["bad"] - bad0)

        # raw copies
        T.flush_raw(force=True)
        raws = {os.path.basename(os.path.dirname(p)) for p in __import__("glob").glob(os.path.join(c["raw"], "*", "*.gz"))}
        check("raw gzip copy per source", {"tps", "bridge", "changes", "wsl"} <= raws, raws)
        with gzip.open(__import__("glob").glob(os.path.join(c["raw"], "bridge", "*.gz"))[0], "rt") as f:
            check("raw bridge copy holds every line", sum(1 for _ in f) == 45)   # 12 + late 2 + u 4 + h 4 + order 23

        # VM spool
        vm.down = True
        sink.add("rm_x", {}, 1, time.time())
        sink.flush()
        check("VM down -> spooled, error recorded", sink.spooled == 1 and sink.last_error and os.listdir(sink.spool_dir))
        vm.down = False
        sink.flush()
        check("VM back -> spool replayed", not os.listdir(sink.spool_dir) and vm.of("rm_x"))

        # ---------------------------------------------------------------- alerts
        now = time.time()
        GB = 1 << 30
        lat = {"host": {"ts": now, "vols": {"C": {"free": 10 * GB, "total": 100 * GB}, "D": {"free": 40 * GB, "total": 1},
                                            "E": {"free": 2000 * GB, "total": 1}},
                        "vhdx": {"alloc": 900 * GB, "size": 1}, "mem": {"commit_total": 95, "commit_limit": 100}},
               "wsl_host": {"disk_used": 300 * GB},
               "tps_hist": [(now - 130 + i * 5, 0.2, "run", 1) for i in range(27)],
               "incidents": [{"ts": now - 60, "gapS": 41.0, "type": "stall"}, {"ts": now - 60, "gapS": 3.0, "type": "stall"}],
               "tps": {"ts": now, "exc": 600, "dReal": 1.0}, "game_running": True, "game_running_since": now - 3600}
        al = {x["id"].split(":")[0] + ":" + x["level"] for x in analysis.evaluate(lat, con, {"tps": {"last_row_ts": now - 300}}, None, now)}
        check("disk red < 20 GB, amber < 50 GB", {"disk:red", "disk:amber"} <= al, al)
        check("no empty-space / image-slack alert exists (owner: not a danger)", not any("slack" in x for x in al), al)
        check("commit > 90 %", "commit:amber" in al)
        lat["host"]["mem"]["phys_avail"] = 2 * GB
        check("extremely low memory -> red", "mem_low:red" in {x["id"] + ":" + x["level"] for x in analysis.evaluate(lat, con, {}, None, now)})
        check("TPS ratio low at normal speed for 2 min", "tps_low:amber" in al, al)
        st_ids = [x["id"] for x in analysis.evaluate(lat, con, {}, None, now) if x["id"].startswith("stall")]
        check("only stalls >= 10 s alert", len(st_ids) == 1, st_ids)
        check("exception storm", "exc_storm:amber" in al)
        l2 = dict(lat, tps={"ts": now, "exc": 24, "dReal": 0.05})
        check("[storm] 24 errors in a 0.05 s window is not a storm",
              "exc_storm" not in {x["id"] for x in analysis.evaluate(l2, con, {}, None, now)})
        l2["tps"] = {"ts": now, "exc": 5, "dReal": 1.0}
        check("[storm] 5 errors is not a storm", "exc_storm" not in {x["id"] for x in analysis.evaluate(l2, con, {}, None, now)})
        l2["incidents"] = [{"ts": now - 60, "gapS": 11.0, "type": "stall"}]
        l2["bridge_holds"] = [(now - 55, 10890)]
        check("[stall] a freeze covered by a bridge main-thread hold is an epoch, not an alert",
              not any(x["id"].startswith("stall") for x in analysis.evaluate(l2, con, {}, None, now)))
        l2["bridge_holds"] = [(now - 55, 300)]
        check("[stall] a freeze with no bridge hold still alerts",
              any(x["id"].startswith("stall") for x in analysis.evaluate(l2, con, {}, None, now)))
        check("blind: game running, TPS record silent", "blind:amber" in al, al)
        lat["tps_hist"] = [(now - 130 + i * 5, 0.2, "run", 1, 0.5 if i % 3 else 0.0) for i in range(27)]
        check("bridge-busy windows are not judged (too few calm windows -> no TPS alarm)",
              "tps_low" not in {x["id"] for x in analysis.evaluate(lat, con, {}, None, now)})
        fired = analysis.evaluate(lat, con, {}, None, now)
        check("each alarm firing is logged once for labelling", analysis.log_firings(con, fired, now) == len(fired)
              and analysis.log_firings(con, fired, now) == 0)
        lat["tps_hist"] = [(now - 130 + i * 5, 0.05, "run", 6) for i in range(27)]
        al2 = {x["id"] for x in analysis.evaluate(lat, con, {}, None, now)}
        check("speed 3 (x6) CPU-bound ratio does not alert", "tps_low" not in al2)
        analysis.push_spark(lat, now)
        check("sparks carry four series", set(lat["sparks"]) == {"tps_ratio", "exc_per_s", "host_free_gb", "min_vol_free_gb"})
        z = {"host": {"ts": now, "vols": {}, "mem": {"phys_avail": 0}}}
        check("[mem] zero bytes available is the reddest reading, not a missing one",
              "mem_low" in {x["id"] for x in analysis.evaluate(z, con, {}, None, now)})
        analysis.push_spark(z, now)
        check("[spark] zero available memory plots as 0", z["sparks"]["host_free_gb"][-1][1] == 0, z["sparks"])
        st_h = {"host": {"ts": now - 3600, "vols": {"C": {"free": 9 * GB}}, "mem": {"phys_avail": 8 * GB}}}
        analysis.push_spark(st_h, now)
        check("[spark] a host reading an hour old is a gap, not a fresh point",
              st_h["sparks"]["host_free_gb"][-1][1] is None and st_h["sparks"]["min_vol_free_gb"][-1][1] is None,
              st_h["sparks"])
        vl = {}
        f1 = analysis.evaluate(vl, con, {}, "URLError: down", now)
        f2 = analysis.evaluate(vl, con, {}, "URLError: down", now + 60)
        n_f = analysis.log_firings(con, f1, now) + analysis.log_firings(con, f2, now + 60)
        f3 = analysis.evaluate(vl, con, {}, None, now + 120)
        f4 = analysis.evaluate(vl, con, {}, "URLError: down", now + 180)
        check("[firing] one continuous VM outage logs one firing; a new outage after recovery is a new one",
              n_f == 1 and not f3 and f4[0]["since"] == now + 180, (n_f, f4))
        old_h = {"host": {"ts": now - 3600, "vols": {"C": {"free": 1 * GB, "total": 100 * GB}},
                          "mem": {"phys_avail": 0}}}
        ids_h = {x["id"] for x in analysis.evaluate(old_h, con, {}, None, now)}
        check("[host] an hour-old host sample raises blind:host, not disk/memory alerts from stale numbers",
              "blind:host" in ids_h and "mem_low" not in ids_h and not any(i.startswith("disk") for i in ids_h), ids_h)
        ws = {}
        analysis.evaluate(ws, con, {"wsl": {"last_row_ts": None}}, None, now)
        late = analysis.evaluate(ws, con, {"wsl": {"last_row_ts": None}}, None, now + analysis.RULES["wsl_blind_s"] + 5)
        check("[blind] an exporter that never wrote a usable row reads blind:wsl", "blind:wsl" in {x["id"] for x in late},
              late)

        # ---------------------------------------------------------------- test-state monitor (vitals rows)
        tv = os.path.join(c["jawabench"], "tps", "tps_x_sess_1_009.jsonl")
        vb = {"v": 2, "session": "abcdef0123456789", "kind": "vitals", "epoch": 0, "row": "r1", "curMap": 0}
        w(tv, [
            {**vb, "seq": 100, "utc": iso(now - 20), "ch": "heartbeat", "what": "arm", "tick": 1000},
            {**vb, "seq": 101, "utc": iso(now - 19), "ch": "pawns", "what": "rollup", "tick": 1000, "pawns": 4,
             "colonistsAlive": 3, "colonistsDowned": 0, "colonistsHostile": 0, "hostiles": 0, "critical": 1,
             "criticalAvailable": 1, "minColonistHealth": 1.0, "minColonistMoodMargin": None,
             "groups": {"humanlike|player": {"alive": 3, "downed": 0, "bleeding": 0, "mental": 0},
                        "animal|neutral": {"alive": 1, "downed": 0, "bleeding": 0, "mental": 0}}},
            {**vb, "seq": 102, "utc": iso(now - 18), "ch": "pawns", "what": "pawn", "pawn": {"id": 5}},
            {**vb, "seq": 103, "utc": iso(now - 17), "ch": "pawns", "what": "trigger",
             "trigger": {"seq": 1, "kind": "hostile_arrival", "severity": "threat", "subject": "Scyther", "detail": "arrived"}},
            {**vb, "seq": 104, "utc": iso(now - 16), "ch": "threats", "what": "threats", "structures": 2, "turrets": 1,
             "spawners": 0, "dormant": 1},
            {**vb, "seq": 105, "utc": iso(now - 15), "ch": "pawns", "what": "rollup", "tick": 1600, "pawns": 3,
             "colonistsAlive": 0, "colonistsHostile": 1, "hostiles": 2, "critical": 1, "criticalAvailable": 0,
             "minColonistHealth": None, "minColonistMoodMargin": None, "groups": {}},
            {**vb, "seq": 106, "utc": iso(now - 14), "ch": "heartbeat", "what": "heartbeat", "disc": 1, "discDeclared": 0,
             "triggers": 4, "modalMaxAgeS": 75.0, "rowsDropped": 0, "faults": 0,
             "meters": {"pawns": {"on": True, "calls": 3, "totalMs": 0.4}, "ui": {"on": True, "calls": 0, "totalMs": None}}},
        ])
        vm.lines.clear()
        T.pass_source(S["tps"])
        sink.flush()
        check("vitals rollup -> rm_game_pawns_* series", {"rm_game_pawns_colonists_alive", "rm_game_pawns_alive",
              "rm_game_pawns_hostile", "rm_game_threat_structures", "rm_game_clock_disc_total", "rm_game_modal_age_s",
              "rm_game_vitals_latched"} <= vm.names(), vm.names())
        check("vitals: n/a mood margin and null health are not emitted as 0",
              all(x["values"][0] != 0 for x in vm.of("rm_game_pawns_min_health")) and not vm.of("rm_game_pawns_min_mood_margin"))
        check("vitals: role and relationship are separate labels",
              {(x["metric"]["cls"], x["metric"]["rel"]) for x in vm.of("rm_game_pawns_alive")} == {("humanlike", "player"), ("animal", "neutral")})
        check("vitals: an UNMEASURED channel cost is not a 0 ms point",
              {x["metric"]["channel"] for x in vm.of("rm_game_vitals_cost_ms")} == {"pawns"})
        check("vitals: no row id on any series", not any("row" in x["metric"] for x in vm.lines))
        check("vitals: trigger lands as an event", con.execute("SELECT COUNT(*) FROM events WHERE kind='vitals_trigger'").fetchone()[0] == 1)
        va = {x["id"]: x["level"] for x in analysis.evaluate(latest, con, {}, None, now)}
        check("vitals alarms: colony dead red, colonist hostile red, hostiles amber, modal stuck amber",
              va.get("vitals:colony_dead") == "red" and va.get("vitals:colonist_hostile") == "red"
              and va.get("vitals:hostiles") == "amber" and va.get("vitals:modal_stuck") == "amber", va)
        quiet_v = {"vitals": {"ts": now, "colonistsAlive": 0, "had_colonists": False, "colonistsHostile": 0, "hostiles": 0}}
        check("vitals: a map that never had colonists is not 'colony dead'",
              not [x for x in analysis.evaluate(quiet_v, con, {}, None, now) if x["id"].startswith("vitals")])
        transient = {"vitals_triggers": [{"ts": now - 30, "kind": "colony_loss", "severity": "damage", "row": "r2",
                                          "detail": "alive colonists 0 on every map"}]}
        tv2 = {x["id"]: x["level"] for x in analysis.evaluate(transient, con, {}, None, now)}
        check("vitals: a latched colony loss alarms even after the rollup recovered", tv2.get("vitals:colony_dead") == "red", tv2)
        stale_v = {"vitals": {**latest["vitals"], "ts": now - 600}, "vitals_hb": {**latest["vitals_hb"], "ts": now - 600}}
        check("vitals: stale monitor rows raise no vitals alarm",
              not [x for x in analysis.evaluate(stale_v, con, {}, None, now) if x["id"].startswith("vitals")])

        # ---------------------------------------------------------------- ops_watch readings -> VM
        ow = os.path.join(c["ops_watch_series"], "disk.jsonl")
        n0 = len(vm.lines)
        w(ow, [{"t": now - 900, "family": "disk", "points": {
                   "disk.free_gb": {"v": 40.5, "m": "MEASURED"}, "disk.ok": {"v": True, "m": "MEASURED"},
                   "disk.gone": {"v": None, "m": "UNMEASURED"}, "disk.guess": {"v": 3, "m": "ESTIMATE"},
                   "disk.word": {"v": "fine", "m": "MEASURED"}, "disk.zero": {"v": 0, "m": "MEASURED"}}},
               {"t": "not a time", "points": {"disk.free_gb": {"v": 1, "m": "MEASURED"}}},
               {"t": float("inf"), "points": {"disk.free_gb": {"v": 1, "m": "MEASURED"}}},
               {"t": float("nan"), "points": {"disk.free_gb": {"v": 1, "m": "MEASURED"}}},
               {"t": 1e308, "points": {"disk.free_gb": {"v": 1, "m": "MEASURED"}}},
               {"t": 1e13, "points": {"disk.free_gb": {"v": 1, "m": "MEASURED"}}}],
          partial='{"t": %f, "points": {"disk.free_gb": {"v": 1' % now)
        T.pass_source(S["ops_watch"])
        sink.flush()
        got = vm.lines[n0:]
        rd = {x["metric"]["key"]: x for x in got if x["metric"]["__name__"] == "rm_ops_reading"}
        um = {x["metric"]["key"]: x["metric"]["m"] for x in got if x["metric"]["__name__"] == "rm_ops_unmeasured"}
        rows_ = [x for x in got if x["metric"]["__name__"] == "rm_ops_rows"]
        check("[ops_watch] MEASURED numbers become rm_ops_reading points, a measured 0 included",
              rd.get("disk.free_gb", {}).get("values") == [40.5] and rd.get("disk.zero", {}).get("values") == [0]
              and rd["disk.free_gb"]["metric"]["fam"] == "disk"
              and rd["disk.free_gb"]["timestamps"] == [int((now - 900) * 1000)], rd)
        check("[ops_watch] a boolean is 0/1 marked vt=bool", rd.get("disk.ok", {}).get("values") == [1.0]
              and rd["disk.ok"]["metric"].get("vt") == "bool", rd.get("disk.ok"))
        check("[ops_watch] UNMEASURED / ESTIMATE / text are blindness markers, never a value",
              set(rd) == {"disk.free_gb", "disk.ok", "disk.zero"}
              and um == {"disk.gone": "UNMEASURED", "disk.guess": "ESTIMATE", "disk.word": "TEXT"}, (sorted(rd), um))
        check("[ops_watch] one rm_ops_rows sample per good row; a bad, non-finite or huge time and a torn tail are "
              "skipped", [x["values"] for x in rows_] == [[6]], rows_)
        lr = (T.stats.get("ops_watch") or {}).get("last_row_ts")
        check("[ops_watch] a rejected time does not pin the source's freshness", lr is not None and abs(lr - (now - 900)) < 1,
              lr)
        bad_sink = store.VMSink(url="http://fake", spool_dir=os.path.join(c["state"], "spool_bad"), post=lambda b: None)
        bad_sink.add("rm_x", {}, 1.0, float("inf"))
        bad_sink.add("rm_x", {}, 2.0, now)
        check("[sink] a non-finite time is dropped at add, the rest of the batch still flushes",
              bad_sink.flush() == 1 and bad_sink.sent == 1, bad_sink.sent)
        w(os.path.join(c["ops_watch_series"], "net.jsonl"), [{"t": now, "family": "net", "points": None}])
        T.pass_source(S["ops_watch"])
        st_ow = T.stats["ops_watch"]
        check("[freshness] a row its parser rejected (points null) does not advance freshness",
              abs(st_ow["last_row_ts"] - (now - 900)) < 1 and st_ow.get("skipped", 0) >= 1, st_ow)
        # [raw-crash] the raw-copy cursor (`done`) is committed only after flush_raw writes the bytes
        T.flush_raw(force=True)
        cp = os.path.join(c["ops_watch_series"], "crash.jsonl")
        w(cp, [{"t": now - 60 + k, "family": "crash", "points": {"crash.n": {"v": k, "m": "MEASURED"}}} for k in range(3)])
        T.pass_source(S["ops_watch"])      # read and buffered; the daemon dies here, before flush_raw

        def crash_cur():
            return con.execute("SELECT offset,done FROM cursors WHERE src='ops_watch' AND ino=?", (cp,)).fetchone()
        cc = crash_cur()
        check("[raw-crash] a pass does not commit `done` for bytes still only in the raw buffer",
              cc["offset"] == os.path.getsize(cp) and cc["done"] == 0, dict(cc))
        T2 = ingest.Tailer(con, sink, latest)      # the restarted daemon: T's buffer is gone
        T2.pass_source(S["ops_watch"])
        T2.flush_raw(force=True)
        T2.pass_source(S["ops_watch"])
        T2.flush_raw(force=True)

        def crash_raw():
            got = []
            for g in __import__("glob").glob(os.path.join(c["raw"], "ops_watch", "*.gz")):
                with gzip.open(g, "rt") as f:
                    got += [json.loads(x) for x in f if '"crash"' in x]
            return sorted(r["points"]["crash.n"]["v"] for r in got)
        cc = crash_cur()
        check("[raw-crash] after a crash before flush_raw, the restart copies the lost bytes to raw/ exactly once, "
              "without re-ingesting their rows", crash_raw() == [0, 1, 2] and cc["done"] == cc["offset"]
              and T2.stats["ops_watch"]["rows"] == 0, (crash_raw(), dict(cc), T2.stats["ops_watch"]))
        # [vm-crash] the cursor commit waits until the pass's VM points are durable and its open bridge buckets
        # are saved with it: committing first lost them to a crash before telemetryd's vm.flush() (the restart
        # resumed past their rows) — TELEMETRY_CURSOR_FIX_AFTER_VM_DURABLE
        cvm = FakeVM()
        csink = store.VMSink(url="http://fake", spool_dir=os.path.join(c["state"], "spool_vmc"), post=cvm)
        CT = ingest.Tailer(con, csink, latest)
        vp = os.path.join(c["ops_watch_series"], "vmcrash.jsonl")
        w(vp, [{"t": now - 30, "family": "vmcrash", "points": {"vmc.n": {"v": 7, "m": "MEASURED"}}}])
        CT.pass_source(S["ops_watch"])      # the daemon dies here, before step()'s vm.flush()
        got = [x for x in cvm.lines if x["metric"].get("fam") == "vmcrash" or "vmcrash" in json.dumps(x)]
        check("[vm-crash] a pass that commits its cursor has already posted its points to VM",
              got and not csink.points, (got, csink.points))
        cvm.down = True
        w(vp, [{"t": now - 20, "family": "vmcrash", "points": {"vmc.n": {"v": 8, "m": "MEASURED"}}}])
        CT.pass_source(S["ops_watch"])
        spooled = [f for f in os.listdir(csink.spool_dir)] if os.path.isdir(csink.spool_dir) else []
        check("[vm-crash] VM down: the pass's points are spooled to disk before its cursor commits",
              spooled and not csink.points, (spooled, csink.points))
        cvm.down = False
        # VM down and the spool refusing (cap or disk): the held points ride in the cursor's own commit
        csink._spool = lambda body: False
        cvm.down = True
        w(vp, [{"t": now - 10, "family": "vmcrash", "points": {"vmc.n": {"v": 9, "m": "MEASURED"}}}])
        CT.pass_source(S["ops_watch"])
        held = len(csink.points)
        rvm = FakeVM()
        rsink = store.VMSink(url="http://fake", spool_dir=os.path.join(c["state"], "spool_vmc2"), post=rvm)
        ingest.Tailer(con, rsink, {})       # the restarted daemon: csink's memory is gone
        rsink.flush()
        check("[vm-crash] points neither VM nor the spool took survive a restart (saved with the cursor)",
              held > 0 and any("vmcrash" in json.dumps(x) for x in rvm.lines), (held, len(rvm.lines)))
        # an open bridge bucket: its rows are behind the committed cursor, so its counts must survive the restart
        store.kv_set(con, ingest.TAIL_STATE_KEY, {})
        con.commit()
        ingest._BRIDGE_OPEN.clear()
        ingest._BRIDGE_PARKED.clear()
        bvm = FakeVM()
        bsink = store.VMSink(url="http://fake", spool_dir=os.path.join(c["state"], "spool_vmc3"), post=bvm)
        blat: dict = {}
        BT = ingest.Tailer(con, bsink, blat)
        hb2 = int(time.time() // 10) * 10    # a bucket the wall clock is still inside: it stays open after the pass
        w(c["bridge_calls"], [{"ev": "start", "cid": "vc1", "tool": "jawa/vc", "t": iso(hb2 + 1)},
                              {"ev": "end", "cid": "vc1", "ms": 6, "success": True, "t": iso(hb2 + 1)},
                              {"ev": "end", "cid": "vc2", "ms": 2, "success": True, "t": iso(hb2 + 2)}])
        BT.pass_source(S["bridge"])
        open_before = dict(ingest._BRIDGE_OPEN)
        ingest._BRIDGE_OPEN.clear()          # the process dies: module state is gone
        ingest._BRIDGE_PARKED.clear()
        b2vm = FakeVM()
        b2sink = store.VMSink(url="http://fake", spool_dir=os.path.join(c["state"], "spool_vmc4"), post=b2vm)
        b2lat: dict = {}
        BT2 = ingest.Tailer(con, b2sink, b2lat)
        w(c["bridge_calls"], [{"ev": "start", "cid": "vc2", "tool": "jawa/vc", "t": iso(hb2 + 2)}])
        BT2.pass_source(S["bridge"])         # the parked end's late start lands after the restart
        ingest.flush_bridge_buckets(ingest.Emit(con, b2sink, b2lat), force=True)
        b2sink.flush()
        vc = [x["values"] for x in b2vm.lines + bvm.lines
              if x["metric"]["__name__"] == "rm_bridge_calls" and x["metric"].get("tool") == "jawa/vc"]
        n_vc1 = con.execute("SELECT COUNT(*) FROM bridge_calls WHERE cid='vc1'").fetchone()[0]
        check("[vm-crash] an open bridge bucket and a parked end survive a restart: one point, both calls, "
              "no row re-read", open_before and vc == [[2.0]] and n_vc1 == 1 and BT2.stats["bridge"]["rows"] == 1,
              (open_before, vc, BT2.stats.get("bridge")))
        inf_post = []
        inf_sink = store.VMSink(url="http://fake", spool_dir=os.path.join(c["state"], "spool_inf"),
                                post=lambda b: inf_post.append(b))
        inf_sink.add("rm_x", {}, float("inf"), now)
        inf_sink.add("rm_x", {}, float("-inf"), now)
        inf_sink.add("rm_x", {}, 5.0, now)
        check("[sink] +-inf values are dropped at add (VM would drop them from the batch, counted as sent)",
              inf_sink.flush() == 1 and b"Infinity" not in b"".join(inf_post), inf_post)
        inf_sink.add("rm_x", {}, 10 ** 400, now)
        inf_sink.add("rm_x", {}, 1.0, now + 3 * 86400)
        inf_sink.add("rm_x", {}, 1.0, 10 ** 400)
        check("[sink] an overflowing value or time and a time days ahead are refused at add, never raised or 'sent'",
              not inf_sink.points and inf_sink.dropped_ts == 2, (inf_sink.points, inf_sink.dropped_ts))
        rpvm = FakeVM()
        rp = store.VMSink(url="http://fake", spool_dir=os.path.join(c["state"], "spool_rp"), post=rpvm)
        rp._spool(b"{}\n")
        rpvm.down = True
        rp.flush()
        err_down = rp.last_error
        rpvm.down = False
        rp.flush()
        check("[spool] a failing replay is a VM error (blind:vm), cleared once the spool drains",
              err_down and "replay" in err_down and rp.last_error is None and not os.listdir(rp.spool_dir),
              (err_down, rp.last_error))
        rpvm.down = True
        rp.add("rm_x", {}, 1.0, now)
        rp.flush()
        rpvm.down = False
        rp.flush()      # nothing new queued: only the replay proves VM is back
        check("[spool] an empty flush whose replay drains clears the earlier transport error",
              rp.last_error is None and not os.listdir(rp.spool_dir), rp.last_error)
        sp = store.VMSink(url="http://fake", spool_dir=os.path.join(c["state"], "spool_many"), post=lambda b: None)
        for k in range(5):
            sp._spool(b"batch%d\n" % k)
        got_sp = sorted(os.listdir(sp.spool_dir))
        check("[spool] back-to-back spools never overwrite one another, and replay order is write order",
              len(got_sp) == 5 and [open(os.path.join(sp.spool_dir, x), "rb").read() for x in got_sp]
              == [b"batch%d\n" % k for k in range(5)], got_sp)
        flaky = FakeVM()
        flaky.down = True
        fs = store.VMSink(url="http://fake", spool_dir=os.path.join(c["state"], "spool_full"), post=flaky)

        def disk_full(body):
            raise OSError(28, "No space left on device")
        fs._spool = disk_full
        fs.add("rm_y", {}, 1.0, now)
        fs.flush()
        held, err_spool = len(fs.points), fs.last_error
        flaky.down = False
        fs.flush()
        check("[spool] VM down and the spool unwritable: the batch stays queued and is sent on the next flush",
              held == 1 and "spool" in (err_spool or "") and fs.sent == 1 and fs.last_error is None
              and [x["values"] for x in flaky.lines] == [[1.0]], (held, err_spool, fs.sent, fs.last_error, flaky.lines))
        # ---------------------------------------------------------------- the VM read path (_get, vm_export)
        import subprocess
        import urllib.error
        import urllib.request
        body = (json.dumps({"metric": {"__name__": "rm_x"}, "timestamps": [3000, 1000, 9000, 2000, 4000, 4500],
                            "values": [3, 1, 9, None, "Infinity", "NaN"]}) + "\n").encode()
        calls = []
        saved = (urllib.request.urlopen, shutil.which, subprocess.run, store.IS_WIN)

        class _Done:
            def __init__(self, rc, out=b"", err=b""):
                self.returncode, self.stdout, self.stderr = rc, out, err

        def refuse(u, timeout=None):
            raise urllib.error.URLError(ConnectionRefusedError("refused"))
        try:
            store.IS_WIN = False
            urllib.request.urlopen = refuse
            shutil.which = lambda n: "/x/curl.exe" if n == "curl.exe" else None
            subprocess.run = lambda a, **k: calls.append(a) or _Done(0, body)
            ex = store.vm_export(["rm_x"], 1.0, 5.0, url="http://127.0.0.1:8428")
            check("[vm read] WSL: a refused local VM is read through curl.exe; export sorts, clips to [start,end], "
                  "drops nulls and +-Inf/NaN", calls and calls[0][0] == "/x/curl.exe" and "-f" in calls[0]
                  and ex == [({"__name__": "rm_x"}, [1.0, 3.0], [1.0, 3.0])], (calls, ex))
            # a systemd --user unit's PATH has no Windows dir: which() misses curl.exe, System32's copy is used
            calls.clear()
            shutil.which = lambda n: None
            saved_wc = store.WIN_CURL
            store.WIN_CURL = sys.executable           # any executable stands in for System32's curl.exe
            try:
                store.vm_export(["rm_x"], 1.0, 5.0, url="http://127.0.0.1:8428")
                fell = calls and calls[0][0] == sys.executable
                store.WIN_CURL = "/nonexistent/curl.exe"
                calls.clear()
                try:
                    store.vm_export(["rm_x"], 1.0, 5.0, url="http://127.0.0.1:8428")
                    gone = None
                except urllib.error.URLError as e:
                    gone = str(e)
            finally:
                store.WIN_CURL = saved_wc
                shutil.which = lambda n: "/x/curl.exe" if n == "curl.exe" else None
            check("[vm read] curl.exe off PATH (a systemd unit) is found at System32; absent there too, the refusal "
                  "is raised", fell and gone and not calls, (calls, gone))
            subprocess.run = lambda a, **k: _Done(22, b"", b"HTTP 400")
            try:
                store.vm_export(["rm_x"], 1.0, 5.0, url="http://127.0.0.1:8428")
                raised = None
            except OSError as e:
                raised = str(e)
            check("[vm read] curl.exe failing raises, never an empty answer", raised and "exit 22" in raised, raised)
            dup = (json.dumps({"metric": {"__name__": "rm_x"}, "timestamps": [2000, 2000, 1000],
                               "values": [1, "NaN", 7]}) + "\n").encode()
            subprocess.run = lambda a, **k: _Done(0, dup)
            try:
                ex2 = store.vm_export(["rm_x"], 1.0, 5.0, url="http://127.0.0.1:8428")
            except TypeError as e:
                ex2 = e
            check("[vm read] a duplicate time holding a number and a NaN string is dropped, not a TypeError",
                  ex2 == [({"__name__": "rm_x"}, [1.0, 2.0], [7.0, 1.0])], ex2)
            calls.clear()
            subprocess.run = lambda a, **k: calls.append(a) or _Done(0, body)
            try:
                store.vm_export(["rm_x"], 1.0, 5.0, url="http://10.0.0.9:8428")
                raised = None
            except urllib.error.URLError as e:
                raised = str(e)
            check("[vm read] a non-local VM is not retried through curl.exe", raised and not calls, (raised, calls))

            def http400(u, timeout=None):
                raise urllib.error.HTTPError(u, 400, "bad selector", {}, None)
            urllib.request.urlopen = http400
            try:
                store.vm_export(["rm_x"], 1.0, 5.0, url="http://127.0.0.1:8428")
                raised = None
            except urllib.error.HTTPError as e:
                raised = e.code
            check("[vm read] an HTTP error from VM is raised as is, not retried", raised == 400 and not calls,
                  (raised, calls))
            urllib.request.urlopen = refuse
            shutil.which = lambda n: None
            check("[vm read] VM unreachable: windows_from_vm is empty, so compare_windows reads UNMEASURED",
                  analysis.windows_from_vm("rm_x", 1.0, 5.0) == []
                  and analysis.compare_windows(analysis.windows_from_vm("rm_x", 1.0, 5.0), [18.0] * 80)["verdict"]
                  == "UNMEASURED")
        finally:
            urllib.request.urlopen, shutil.which, subprocess.run, store.IS_WIN = saved
        # ---------------------------------------------------------------- regression detector + sanity probe
        import random
        rnd = random.Random(7)
        quiet = [18 + rnd.gauss(0, 1.5) for _ in range(80)]
        quiet2 = [18 + rnd.gauss(0, 1.5) for _ in range(80)]
        rot = [93.6 + rnd.gauss(0, 5) for _ in range(80)]   # the Rot-map regression's scale (huge_footprints_perf.md)
        check("sanity probe: known non-regression reads NO_SHIFT", analysis.compare_windows(quiet, quiet2)["verdict"] == "NO_SHIFT")
        check("sanity probe: Rot-map-sized slowdown reads REGRESSION", analysis.compare_windows(quiet, rot)["verdict"] == "REGRESSION")
        check("too few windows reads UNMEASURED, never clean", analysis.compare_windows(quiet[:10], rot)["verdict"] == "UNMEASURED")
        try:   # `telemetry around --metric rm_game_ratio`: a ratio that FELL is the slowdown
            v_ratio = analysis.compare_windows(rot, quiet, metric="rm_game_ratio")["verdict"]
            v_tick = analysis.compare_windows(quiet, rot, metric="rm_game_tick_ms")["verdict"]
        except TypeError as e:
            v_ratio = v_tick = f"TypeError: {e}"
        check("[around] a falling speed ratio reads REGRESSION; a rising tick time still does",
              v_ratio == "REGRESSION" and v_tick == "REGRESSION", (v_ratio, v_tick))
        # proof flips
        pdir = os.path.join(c["mirror"], "src", "RimMandrake", "FlowWorks", "northstar")
        os.makedirs(pdir)
        for i, st in enumerate(("PASS", "FAIL")):
            with open(os.path.join(pdir, f"proof_2026101{i}T000000.json"), "w") as f:
                json.dump({"script": "proof_hose.py", "rows": [{"id": "R1", "status": st}, {"id": "R2", "status": "PASS"}]}, f)
        check("proof results ingested", ingest.ingest_proofs(con) == 2)
        p0 = os.path.join(pdir, "proof_20261010T000000.json")
        mt0 = os.path.getmtime(p0)
        with open(p0, "w") as f:
            json.dump({"script": "proof_hose.py", "rows": [{"id": "R1", "status": "FAIL"}]}, f)
        os.utime(p0, (mt0 + 0.5, mt0 + 0.5))
        check("[proof] a rewrite under a second later is re-ingested", ingest.ingest_proofs(con) == 1
              and con.execute("SELECT n_fail FROM proof_runs WHERE id LIKE '%20261010%'").fetchone()[0] == 1)
        os.utime(p0, (mt0 + 2, mt0 + 2))

        def no_open(*a, **k):
            raise PermissionError(13, "locked")
        ingest.open = no_open
        try:
            r_locked = ingest.ingest_proofs(con)
        finally:
            del ingest.open
        check("[proof] an unreadable proof is not checkpointed: the next pass reads it",
              r_locked == 0 and ingest.ingest_proofs(con) == 1, r_locked)
        with open(p0, "w") as f:
            json.dump({"script": "proof_hose.py", "aborted": True, "rows": []}, f)
        os.utime(p0, (mt0 + 3, mt0 + 3))
        ingest.ingest_proofs(con)
        check("[proof] an empty replacement removes the old verdict instead of leaving it standing",
              not con.execute("SELECT 1 FROM proof_runs WHERE id LIKE '%20261010%'").fetchone()
              and not con.execute("SELECT 1 FROM proof_rows WHERE run_id LIKE '%20261010%'").fetchone())

        # retention
        old = os.path.join(c["raw"], "tps", "2026-01-01.jsonl.gz")
        with gzip.open(old, "wb") as f:
            f.write(b"x\n")
        os.utime(old, (now - 100 * 86400, now - 100 * 86400))
        con.execute("INSERT INTO bridge_calls(cid, ts) VALUES('ancient', ?)", (now - 40 * 86400,))
        rep = analysis.retention(con, now)
        check("raw older than 90 d moves to the archive", rep["moved"] == 1 and os.path.exists(
            os.path.join(c["archive"], "raw", "tps", "2026-01-01.jsonl.gz")), rep)
        check("per-call bridge rows older than 30 d pruned", rep["bridge_rows"] == 1)
        again = os.path.join(c["raw"], "tps", "2026-01-01.jsonl.gz")
        with gzip.open(again, "wb") as f:
            f.write(b"y\n")
        os.utime(again, (now - 100 * 86400, now - 100 * 86400))
        analysis.retention(con, now)
        ad = os.path.join(c["archive"], "raw", "tps")
        check("[retention] a day archived twice keeps both parts (no overwrite)", sorted(os.listdir(ad))
              == ["2026-01-01.jsonl.gz", "2026-01-01~1.jsonl.gz"], os.listdir(ad))
        third = os.path.join(c["raw"], "tps", "2026-01-02.jsonl.gz")
        with gzip.open(third, "wb") as f:
            f.write(b"z\n")
        os.utime(third, (now - 100 * 86400, now - 100 * 86400))
        real_move = analysis.shutil.move

        def full_disk(*a, **k):
            raise OSError(28, "No space left on device")
        analysis.shutil.move = full_disk
        try:
            rep_f = analysis.retention(con, now)
        finally:
            analysis.shutil.move = real_move
        check("[retention] a full archive disk is reported, keeps the hot file, and the pass still prunes rows",
              "error" in rep_f and rep_f["moved"] == 0 and os.path.exists(third) and "bridge_rows" in rep_f, rep_f)

        # [exc-dedupe] exc_seen went at raw_days_hot while exc_sigs.n kept the counts: a 100-day-old sample replayed
        # (rebuild --since 1y over a producer file) after retention counted twice
        E = ingest.Emit(con, sink, latest)
        sess_x = "dedupe0123456789"

        def exc_row(age_d):
            return {"v": 2, "session": sess_x, "utc": iso(now - age_d * 86400), "kind": "sample", "state": "run",
                    "dTicks": 60, "tps": 60, "tickMs": 5, "mult": 1,
                    "exc": {"n": 4, "sup": 0, "e": 4, "w": 0, "m": 0, "rep": 0, "over": 0, "top": [["E:dedupe", 4]]}}

        def n_x():
            r = con.execute("SELECT n FROM exc_sigs WHERE session=?", (sess_x,)).fetchone()
            return r[0] if r else 0
        ingest.parse_tps(exc_row(100), E, "tps:dedupe:0:h100")
        analysis.retention(con, now)
        ingest.parse_tps(exc_row(100), E, "tps:dedupe:0:h100")
        check("[exc-dedupe] a sample replayed after retention passed raw_days_hot is not counted twice",
              n_x() == 4 and con.execute("SELECT 1 FROM exc_seen WHERE src_ref='tps:dedupe:0:h100'").fetchone(), n_x())
        hz = c.get("exc_dedupe_days") or analysis.cfg()["exc_dedupe_days"]
        ingest.parse_tps(exc_row(hz + 1), E, "tps:dedupe:1:hold")
        analysis.retention(con, now)
        ingest.parse_tps(exc_row(hz + 1), E, "tps:dedupe:1:hold")
        check("[exc-dedupe] a sample older than the dedupe horizon (no dedupe row can be kept) is never counted",
              n_x() == 4 and not con.execute("SELECT 1 FROM exc_seen WHERE src_ref='tps:dedupe:1:hold'").fetchone(), n_x())
        con.execute("INSERT INTO exc_seen(src_ref,ts) VALUES('tps:dedupe:2:hgone', ?)", (now - (hz + 1) * 86400,))
        analysis.retention(con, now)
        check("[exc-dedupe] retention still prunes dedupe rows past the horizon",
              not con.execute("SELECT 1 FROM exc_seen WHERE src_ref='tps:dedupe:2:hgone'").fetchone())

        # ---------------------------------------------------------------- wsl exporter tail
        import wsl_export
        f = os.path.join(tmp, "mw.jsonl")
        st: dict = {}
        w(f, [{"a": 1}])
        r1 = wsl_export.tail(f, st, "k")
        w(f, [{"a": 2}])
        os.replace(f, f + ".1")
        w(f, [{"a": 3}])
        r2 = wsl_export.tail(f, st, "k")
        check("[rotate] exporter tail follows rename", [x["a"] for x in r1] == [1] and sorted(x["a"] for x in r2) == [2, 3], (r1, r2))
        g = os.path.join(tmp, "mw_long.jsonl")
        with open(g, "wb") as fh:   # a row over 2x MAX_READ whose tail is a valid row, then a real row
            fh.write(b"x" * 256 + b'{"a": 5}\n{"a": 6}\n')
        st2: dict = {"_seen_g": True}
        mr0, wsl_export.MAX_READ = wsl_export.MAX_READ, 128
        try:
            got = [x["a"] for _ in range(6) for x in wsl_export.tail(g, st2, "g")]
        finally:
            wsl_export.MAX_READ = mr0
        check("[tail] exporter moves past a row longer than MAX_READ and drops its tail", got == [6], got)

        vm_outage(tmp, now)

        # [kick] the watchdog's kick must find schtasks.exe without it being on PATH (systemd user units
        # run with a bare PATH: the bare name raised FileNotFoundError, exit 1, the unit went failed
        # and the stale telemetryd was never kicked; 5 failures 2026-11-23..26)
        import health
        st = c["state"]
        os.makedirs(st, exist_ok=True)
        with open(os.path.join(st, "heartbeat.json"), "w") as f:
            json.dump({"at": time.time() - 600}, f)
        calls = []

        class _R:
            returncode = 0
            stderr = ""

        def fake_run(argv, **kw):
            calls.append(argv[0])
            if os.path.basename(argv[0]) == argv[0]:  # bare name: not on a bare PATH
                raise FileNotFoundError(2, "No such file or directory", argv[0])
            return _R()
        with patch.object(health, "cfg", lambda: c), patch.object(health.subprocess, "run", fake_run), \
                patch("shutil.which", lambda n, *a, **k: None):
            try:
                rc = health.main(["--kick"])
            except FileNotFoundError as e:
                rc = f"crashed: {e}"
        check("[kick] stale heartbeat + schtasks.exe off PATH still kicks (rc 0)", rc == 0 and calls, (rc, calls))
        # heartbeat.json missing `at`, null/bool `at`, or non-dict JSON must kick as missing, not crash with KeyError/TypeError
        for label, payload in (("missing at", {"vm_error": "down"}), ("null at", {"at": None}),
                               ("bool at", {"at": True}), ("non-dict", ["bad"])):
            with open(os.path.join(st, "heartbeat.json"), "w") as f:
                json.dump(payload, f)
            calls.clear()
            with patch.object(health, "cfg", lambda: c), patch.object(health.subprocess, "run", fake_run), \
                    patch("shutil.which", lambda n, *a, **k: None):
                try:
                    rc = health.main(["--kick"])
                except Exception as e:  # noqa: BLE001
                    rc = f"crashed: {type(e).__name__}: {e}"
            check(f"[kick] malformed heartbeat ({label}) kicks instead of crashing", rc == 0 and calls, (rc, calls))

        # [vm] a fresh heartbeat over a dead VictoriaMetrics must fail the unit once the oldest held batch is past
        # VM_DOWN_S: 2026-12-27 VM crashed on every start and this check answered ok each time
        sp = os.path.join(st, "vm_spool")
        shutil.rmtree(sp, ignore_errors=True)
        os.makedirs(sp)
        for label, err, held, want in (("up, nothing held", None, None, 0), ("down 1 min", "URLError: refused", 60, 0),
                                       ("down 20 min", "URLError: refused", 1200, 1),
                                       ("back, still replaying", None, 1200, 0)):
            for fn in os.listdir(sp):
                os.remove(os.path.join(sp, fn))
            if held:
                for back in (held, 5):
                    ns = time.time_ns() - back * 10**9
                    open(os.path.join(sp, f"spool_{ns:020d}_1_000000.jsonl"), "w").close()
            with open(os.path.join(st, "heartbeat.json"), "w") as f:
                json.dump({"at": time.time(), "vm_error": err}, f)
            with patch.object(health, "cfg", lambda: c), patch.dict(os.environ, {"XDG_STATE_HOME": tmp}):
                rc = health.main(["--kick"])
            check(f"[vm] health with VictoriaMetrics {label}: exit {want}", rc == want, rc)
        shutil.rmtree(sp, ignore_errors=True)

        # A failed spool must not hide a sustained outage from the WSL watchdog.
        with patch.object(health, "cfg", lambda: c), patch.dict(os.environ, {"XDG_STATE_HOME": tmp}), \
                patch.object(health.time, "time") as clock:
            for at, err, want in ((1000, "spool full", 0), (1120, "spool full", 0),
                                  (1720, "spool full", 1), (1840, None, 0),
                                  (1960, "spool full again", 0)):
                clock.return_value = at
                with open(os.path.join(st, "heartbeat.json"), "w") as f:
                    json.dump({"at": at, "vm_error": err}, f)
                rc = health.main([])
                check(f"[vm] watchdog without a spool at {at}: exit {want}", rc == want, rc)

        # [supervise] `telemetry down` (supervise.main(["stop"])) must stop the real telemetryd PID from
        # heartbeat.json (not the dead Store python launcher stub PID in pids.json), must not kill an unrelated
        # recycled PID for a dead non-code service, and must still stop services when state/DISABLED is set.
        import supervise
        sv_state = os.path.join(tmp, "sv_state")
        sv_logs = os.path.join(tmp, "sv_logs")
        os.makedirs(sv_state, exist_ok=True)
        os.makedirs(sv_logs, exist_ok=True)
        sv_cfg = {**supervise.cfg(), "state": sv_state, "logs": sv_logs, "bin": os.path.join(tmp, "sv_bin")}
        sv_pids = os.path.join(sv_state, "pids.json")
        sv_hb = os.path.join(sv_state, "heartbeat.json")
        killed: list[int] = []
        live_procs = {"victoria-metrics-windows-amd64-prod.exe": [301], "grafana.exe": []}
        process_started = [time.time() - 30]

        def live_telemetry_pid(pid, observed_at=None):
            return pid == 402 and (observed_at is None or process_started[0] <= observed_at)

        with patch.object(supervise, "cfg", lambda: sv_cfg), \
                patch.object(supervise, "_kill", killed.append), \
                patch.object(supervise.host, "process_pids", lambda names: {k: live_procs.get(k, []) for k in names}), \
                patch.object(supervise.host, "pid_alive", live_telemetry_pid):
            with open(sv_pids, "w") as fh:
                json.dump({"victoriametrics": {"pid": 301}, "grafana": {"pid": 302},
                           "telemetryd": {"pid": 401, "started": time.time() - 300, "code": "abc"}}, fh)
            with open(sv_hb, "w") as fh:
                json.dump({"at": time.time(), "pid": 402, "code": "abc"}, fh)
            rc = supervise.main(["stop"])
            check("[supervise] stop kills telemetryd's heartbeat PID (not the Store launcher stub) and only live services",
                  rc == 0 and sorted(killed) == [301, 402] and json.load(open(sv_pids)) == {}, (rc, killed))

            # state/DISABLED stops the 1-min task from starting services, never `telemetry down` (stop)
            killed.clear()
            with open(os.path.join(sv_state, "DISABLED"), "w") as fh:
                fh.write("disabled\n")
            with open(sv_pids, "w") as fh:
                json.dump({"victoriametrics": {"pid": 301}, "telemetryd": {"pid": 401}}, fh)
            rc_noop = supervise.main([])
            check("[supervise] DISABLED keeps scheduled ensure from running",
                  rc_noop == 0 and not killed and not os.path.exists(os.path.join(sv_state, "supervise.json")),
                  (rc_noop, killed))
            rc_stop = supervise.main(["stop"])
            check("[supervise] stop still stops running services when state/DISABLED exists",
                  rc_stop == 0 and sorted(killed) == [301, 402] and json.load(open(sv_pids)) == {}, (rc_stop, killed))
            os.remove(os.path.join(sv_state, "DISABLED"))

            # ensure() records the real telemetryd heartbeat PID back into pids so pids.json is accurate
            pids_map = {"telemetryd": {"pid": 401, "started": time.time() - 300, "code": "abc"}}
            sp_td = {"exe": sys.executable, "args": [], "cwd": tmp, "log": "td.out", "code": True}
            st_up = supervise.ensure("telemetryd", sp_td, pids_map, "abc")
            check("[supervise] ensure updates pids['telemetryd']['pid'] to the live heartbeat PID",
                  st_up == "up" and pids_map["telemetryd"]["pid"] == 402, (st_up, pids_map))

            killed.clear()
            process_started[0] = time.time() + 1
            with open(sv_pids, "w") as fh:
                json.dump({"telemetryd": {"pid": 402, "started": time.time() - 60}}, fh)
            rc = supervise.main(["stop"])
            check("[supervise] stop never kills a process that reused the heartbeat PID",
                  rc == 0 and not killed, (rc, killed))

            from types import SimpleNamespace

            handles = []

            def fake_spawn(*args, **kwargs):
                handles.append(kwargs["stdout"])
                return SimpleNamespace(pid=403)

            with open(sv_hb, "w") as fh:
                json.dump({"at": None, "pid": 402}, fh)
            pids_map = {"telemetryd": {"pid": 401, "started": None}}
            with patch.object(supervise.subprocess, "STARTUPINFO", lambda: SimpleNamespace(dwFlags=0), create=True), \
                    patch.object(supervise.subprocess, "STARTF_USESHOWWINDOW", 1, create=True), \
                    patch.object(supervise.subprocess, "Popen", fake_spawn):
                try:
                    st_up = supervise.ensure("telemetryd", sp_td, pids_map, "abc")
                except TypeError as exc:
                    st_up = str(exc)
            check("[supervise] null timestamps allow a fresh start and close the parent's inherited log handle",
                  st_up == "started" and pids_map["telemetryd"]["pid"] == 403 and len(handles) == 1
                  and handles[0].closed, (st_up, pids_map, handles))

        from unittest.mock import Mock

        fake_created_at = 1_798_000_000.0
        filetime = int((fake_created_at + 11644473600.0) * 1e7)

        def fake_exit_code(handle, result):
            result._obj.value = 259
            return True

        def fake_get_times(handle, created, exited, kernel, user):
            created._obj.dwHighDateTime = filetime >> 32
            created._obj.dwLowDateTime = filetime & 0xffffffff
            return True

        k32 = SimpleNamespace(OpenProcess=Mock(return_value=123), CloseHandle=Mock(),
                              GetExitCodeProcess=Mock(side_effect=fake_exit_code),
                              GetProcessTimes=Mock(side_effect=fake_get_times))
        with patch.object(supervise.host, "IS_WIN", True), patch.object(
            supervise.host.ctypes, "windll", SimpleNamespace(kernel32=k32), create=True
        ):
            check("[supervise] Windows PID validation rejects a process created after observation",
                  not supervise.host.pid_alive(402, observed_at=fake_created_at - 1))
            check("[supervise] Windows PID validation accepts the same process observed after its creation",
                  supervise.host.pid_alive(402, observed_at=fake_created_at + 1))
            check("[supervise] Windows PID validation closes both process handles", k32.CloseHandle.call_count == 2)

        # dashboards are generated, not hand-edited
        sys.path.insert(0, os.path.join(HERE, "grafana"))
        import build_dashboards
        check("Grafana dashboards match their generator", build_dashboards.main(["--check"]) == 0)
        for fn in os.listdir(build_dashboards.HERE):
            d = json.load(open(os.path.join(build_dashboards.HERE, fn)))
            uids = {p.get("datasource", {}).get("uid") for p in d["panels"] if p["type"] != "row"}
            check(f"{fn}: panels use only the two provisioned datasources", uids <= {"vm", "events"}, uids)
    finally:
        if con is not None:
            con.close()
        shutil.rmtree(tmp, ignore_errors=True)

    if "--live" in argv:
        live()
    print(f"\n{'OK' if not FAILS else 'FAILED'}: {N - len(FAILS)}/{N} passed" + (f"; failing: {FAILS}" if FAILS else ""))
    return 1 if FAILS else 0


def live():
    """The real stack (only with --live; touches nothing, reads state and asks over HTTP)."""
    import subprocess
    st = "/mnt/e/telemetry/state"
    hb = json.load(open(os.path.join(st, "heartbeat.json")))
    check("[heartbeat] live: telemetryd heartbeat < 3 min", 0 <= time.time() - hb["at"] < 180, hb)
    al = json.load(open(os.path.join(st, "alerts.json")))
    check("live: alerts file < 3 min", 0 <= time.time() - al["at"] < 180, al.get("at"))
    code = ("import urllib.request as u\n"
            "for x in ('http://127.0.0.1:8428/health','http://127.0.0.1:3000/api/health'):\n"
            "  print(u.urlopen(x,timeout=5).status)")
    r = subprocess.run(["python.exe", "-c", code], capture_output=True, text=True, timeout=60)
    check("live: VictoriaMetrics and Grafana answer HTTP 200", r.stdout.split() == ["200", "200"], r.stdout + r.stderr)
    # a console a plugin child opens is owned by its conhost.exe (child of the console client), not by gpx_*
    ps = ("$re = 'grafana|gpx_|victoria-metrics'; "
          "$ids = @(Get-CimInstance Win32_Process | Where-Object { $_.Name -match $re } | ForEach-Object { $_.ProcessId }); "
          "$con = @(Get-CimInstance Win32_Process -Filter \"Name='conhost.exe'\" | "
          "Where-Object { $ids -contains $_.ParentProcessId } | ForEach-Object { [int]$_.ProcessId }); "
          "@(Get-Process | Where-Object { ($_.ProcessName -match $re -or $con -contains $_.Id) "
          "-and $_.MainWindowHandle -ne 0 }).Count")
    r = subprocess.run(["powershell.exe", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=60)
    check("[windows] live: no telemetry process owns a visible window", r.stdout.strip() == "0", r.stdout + r.stderr)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
