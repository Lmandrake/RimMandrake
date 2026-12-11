#!/usr/bin/env python3
"""Selftest: the ledger reader invariant (git plan §2.5) and concurrent-claim resolution.

Union-merged shards carry duplicate lines and arbitrary interleave, so `model.read()`
must collapse identical events and order by content, never by file position. Runs
against throwaway ledgers only, except two cases that fold the REAL ledger read-only:
one checks the reader projects identically to the append order (`tsn`, else the
pre-2026-10-02 file-position order), the other that shuffling, duplicating and
re-sharding a scratch copy of the real ledger changes nothing.
"""
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from rimflow import model                                        # noqa: E402

PASS, FAIL = [], []


def case(name, fn):
    try:
        fn()
        PASS.append(name)
        print("ok    %s" % name)
    except Exception as e:                                       # noqa: BLE001
        FAIL.append(name)
        print("FAIL  %s\n        %s: %s" % (name, type(e).__name__, e))


def E(ts, verb, iid, seat="FOUNDRY", **kw):
    d = dict(seat=seat, event=verb, id=iid, ts=ts)
    d.update(kw)
    return d


FILE = E("2026-10-02T01:00:00Z", "file", "ALPHA_BETA_GAMMA_1", seat="BENCH",
         title="t", kind="task", **{"for": "FOUNDRY"})
CLAIM = E("2026-10-02T01:00:00Z", "claim", "ALPHA_BETA_GAMMA_1")
START = E("2026-10-02T01:00:00Z", "start", "ALPHA_BETA_GAMMA_1")
NOTE = E("2026-10-02T01:00:05Z", "note", "ALPHA_BETA_GAMMA_1", text="x")


def with_ledger(shards, fn):
    d = tempfile.mkdtemp()
    old = model.EVENTS
    try:
        model.EVENTS = os.path.join(d, "events.jsonl")
        os.makedirs(os.path.join(d, "events"))
        for seat, lines in shards.items():
            with open(os.path.join(d, "events", seat + ".jsonl"), "w") as fh:
                for ev in lines:
                    fh.write(model.event_key(ev) + "\n")
        return fn()
    finally:
        model.EVENTS = old
        shutil.rmtree(d)


def t_identical_duplicates_collapse():
    evs = with_ledger({"BENCH": [FILE], "FOUNDRY": [CLAIM, START, CLAIM, START, NOTE, NOTE]},
                      model.read)
    assert len(evs) == 4, "expected 4 distinct events, got %d" % len(evs)


def t_order_independent_of_position():
    base = [CLAIM, START, NOTE]
    want = [model.event_key(e) for e in model.canonical_order([FILE] + base)]
    rnd = random.Random(7)
    for _ in range(25):
        shuffled = base[:]
        rnd.shuffle(shuffled)
        got = with_ledger({"BENCH": [FILE], "FOUNDRY": shuffled}, model.read)
        assert [model.event_key(e) for e in got] == want, "order followed file position"
    # moving an event to another shard file must not change the order either
    got = with_ledger({"BENCH": [NOTE, FILE], "FOUNDRY": [START, CLAIM]}, model.read)
    assert [model.event_key(e) for e in got] == want


def t_same_second_causal_order():
    got = model.canonical_order([START, CLAIM, FILE])
    assert [e["event"] for e in got] == ["file", "claim", "start"], [e["event"] for e in got]
    w = model.replay(got)
    assert not w.errors, w.errors
    assert w.items["ALPHA_BETA_GAMMA_1"].state == "doing"


def t_tsn_orders_a_same_second_burst_across_files():
    """`game UP` then `game DOWN` in one second, by one writer: only `tsn` (stamped by
    append, i.e. content) can say which came first once position is meaningless."""
    up = dict(seat="OWNER", event="game", state="UP", ts="2026-10-02T02:00:00Z", tsn=1)
    down = dict(seat="OWNER", event="game", state="DOWN", ts="2026-10-02T02:00:00Z", tsn=2)
    got = with_ledger({"OWNER": [down, up]}, model.read)
    assert [e["state"] for e in got] == ["UP", "DOWN"], [e["state"] for e in got]
    d = tempfile.mkdtemp()
    try:
        p = os.path.join(d, "x.jsonl")
        model.append(dict(seat="OWNER", event="game", state="UP", ranBy="BENCH",
                          ownerSaid="game is up"), p)
        e = model._read_one(p)[0]
        assert isinstance(e.get("tsn"), int) and e["tsn"] > 0, e
    finally:
        shutil.rmtree(d)


def t_concurrent_claim_earliest_wins():
    c1 = E("2026-10-02T01:00:10Z", "claim", "ALPHA_BETA_GAMMA_1")
    c2 = E("2026-10-02T01:00:40Z", "claim", "ALPHA_BETA_GAMMA_1")
    # the later claim is written FIRST in the file — order must still follow ts
    evs = with_ledger({"BENCH": [FILE], "FOUNDRY": [c2, c1]}, model.read)
    w = model.replay(evs)
    cc = w.contested_claims
    assert len(cc) == 1, cc
    assert cc[0]["winner_ts"] == c1["ts"] and cc[0]["loser_ts"] == c2["ts"], cc
    assert w.items["ALPHA_BETA_GAMMA_1"].claim_ts == c1["ts"]


def t_reclaim_much_later_is_not_contested():
    c1 = E("2026-10-02T01:00:10Z", "claim", "ALPHA_BETA_GAMMA_1")
    c2 = E("2026-10-03T09:00:00Z", "claim", "ALPHA_BETA_GAMMA_1")
    w = model.replay(model.canonical_order([FILE, c1, c2]))
    assert w.contested_claims == [], w.contested_claims


def t_next_tells_the_loser():
    import io
    import contextlib
    from rimflow import cli
    import datetime as dt
    now = dt.datetime.now(dt.timezone.utc)
    f = lambda s: (now - dt.timedelta(seconds=s)).strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa
    fl = dict(FILE, ts=f(120))
    c1 = E(f(100), "claim", "ALPHA_BETA_GAMMA_1")
    c2 = E(f(60), "claim", "ALPHA_BETA_GAMMA_1")
    w = model.replay(model.canonical_order([fl, c2, c1]))
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        cli._warn_contested_claims(w, "FOUNDRY")
    out = buf.getvalue()
    assert "CONTESTED CLAIM" in out and c2["ts"] in out and c1["ts"] in out, out
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        cli._warn_contested_claims(w, "BENCH")
    assert buf.getvalue() == "", "another seat was told about FOUNDRY's race"


def _project(evs):
    w = model.replay(evs)
    return ({k: (i.state, i.owner, i.blocked, i.closed_sha) for k, i in w.items.items()},
            w.bridge_holder, w.game, sorted(e[2][:80] for e in w.errors))


def _assert_same_world(a, b):
    diff = sorted(k for k in set(a[0]) | set(b[0]) if a[0].get(k) != b[0].get(k))
    assert not diff, "items project differently: %s" % diff[:5]
    assert a[1:] == b[1:], "bridge/game/errors differ: %s" % (
        [(x, y) for x, y in zip(a[1:], b[1:]) if x != y],)


def t_real_ledger_projects_as_before():
    """Read-only. The content order must fold the live ledger into the same World as
    the APPEND order — the order the events were actually written in.

    The baseline is built WITHOUT `canonical_order`: a stable sort of the files' events
    (history first, shards by name, file position kept) on `(ts, tsn)`. `tsn` is the
    nanosecond stamp `append()` writes, so where present it IS the append order, across
    files; where absent (every event before 2026-10-02 07:22Z, and no `ts` second mixes
    the two — measured 2026-10-15) the key falls back to `(ts, file rank, position)`,
    exactly the pre-2026-10-02 order this case was first checked against (13,825
    events, 2026-10-02). The reader's own tie-breaks (subject, `VERB_RANK`, seat) are
    absent from the baseline, so a tie-break that reorders causally linked events
    shows up here as a different World.

    History: until 2026-10-15 the baseline was `(ts, file rank)` alone, which orders two
    stamped events in one second by SHARD NAME. BENCH sorts before OWNER, so OWNER's
    11:56:15Z reassign of PIT_POCKET_GRID_BUILD_SLOPES_NEVER_TRAP landed after BENCH's
    same-`ts` lease (its tsn 1.05 s later) and the baseline logged a lease refusal that
    never happened. The reader was right; the baseline was not an append order
    (READER_BASELINE_REPAIR_OLD_ORDER_TRIPS)."""
    files = model.ledger_files()
    if not files:
        print("        (no ledger here — UNMEASURED, not a pass)")
        return
    old = []
    for rank, f in enumerate(files):
        for ev in model._read_one(f):
            tsn = ev.get("tsn")
            tsn = tsn if isinstance(tsn, int) and not isinstance(tsn, bool) else 0
            old.append((str(ev.get("ts") or ""), tsn, rank, ev))
    old.sort(key=lambda t: t[:3])                  # stable: file position breaks ties
    # Invariant 2 applies to the baseline too: a union merge can leave a byte-identical
    # event twice (two `already exists` errors on 2026-10-10), and the old order never
    # collapsed those, so without this the baseline reports a duplicate the reader
    # correctly ignores.
    _seen = set()
    old = [t[3] for t in old
           if not (json.dumps(t[3], sort_keys=True) in _seen or _seen.add(json.dumps(t[3], sort_keys=True)))]
    _assert_same_world(_project(old), _project(model.read()))


def t_real_ledger_survives_union_scramble():
    """Read-only on the real ledger. Copy it to scratch, then do what union merges do —
    shuffle every file's lines, duplicate some, move some to another seat's shard —
    and the reader must fold the copy into the identical World (invariants 2 and 3)."""
    files = model.ledger_files()
    if not files:
        print("        (no ledger here — UNMEASURED, not a pass)")
        return
    want = _project(model.read())
    rnd = random.Random(15)
    lines = {}
    for f in files:
        with open(f, encoding="utf-8") as fh:
            lines[f] = [ln for ln in fh.read().splitlines() if ln.strip()]
    real_head = model.EVENTS
    d = tempfile.mkdtemp()
    try:
        model.EVENTS = os.path.join(d, "events.jsonl")
        os.makedirs(model.shard_dir())
        out = {}
        for f, ls in lines.items():
            dst = model.EVENTS if f == real_head else \
                os.path.join(model.shard_dir(), os.path.basename(f))
            out.setdefault(dst, []).extend(ls)
        dsts = sorted(out)
        for dst in dsts:
            ls = out[dst]
            moved = [ls.pop(rnd.randrange(len(ls))) for _ in range(min(20, len(ls) // 10))]
            out[rnd.choice(dsts)].extend(moved)
        for dst, ls in out.items():
            ls.extend(rnd.sample(ls, min(30, len(ls))))
            rnd.shuffle(ls)
            with open(dst, "w", encoding="utf-8") as fh:
                fh.write("".join(ln + "\n" for ln in ls))
        assert model.ledger_files() != files, "scratch ledger not in use"
        got = _project(model.read())
    finally:
        model.EVENTS = real_head
        shutil.rmtree(d)
    _assert_same_world(want, got)


def t_reads_a_one_pass_iterable():
    """ops_ledger.read_ledger hands canonical_order a generator (9c1f6feefcf made it index its argument: TypeError)."""
    base = [CLAIM, FILE, dict(FILE), START]
    want = model.canonical_order(base)
    assert model.canonical_order(e for e in base) == want, "a generator read differently from the list"


def t_read_as_a_package_import():
    """`from rimflow import model` with only src/RimMandrake on the path (ops_ledger._model, broadcast.py):
    read_clone imports tick_scope, which sits beside model.py (9c1f6feefcf: ModuleNotFoundError)."""
    code = ("import sys; sys.path.insert(0, sys.argv[1]); from rimflow import model; "
            "model.EVENTS = sys.argv[2]; print(len(model.read()))")
    d = tempfile.mkdtemp()
    try:
        r = subprocess.run([sys.executable, "-B", "-c", code, os.path.dirname(os.path.dirname(os.path.abspath(
            model.__file__))), os.path.join(d, "events.jsonl")], capture_output=True, text=True, cwd=d,
            timeout=120)   # danger: a hung child holds the door; longest: one import, under 2 s
        assert r.returncode == 0 and r.stdout.strip() == "0", (r.stdout + r.stderr)[-300:]
    finally:
        shutil.rmtree(d)


for n, f in sorted((k, v) for k, v in globals().items() if k.startswith("t_")):
    case(n, f)
print("\n%d passed, %d failed" % (len(PASS), len(FAIL)))
sys.exit(1 if FAIL else 0)
