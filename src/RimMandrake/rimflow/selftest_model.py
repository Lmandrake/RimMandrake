#!/usr/bin/env python3
"""Selftest for rimflow/model.py and rimflow/priority.py.

⭐ THE REFUSALS ARE THE PRODUCT. Every rule in `FORBIDDEN`, every permission check and
the completeness gate exists because the markdown queues let it happen at least once —
an item reopened after closing, a seat editing another seat's row, a `state: done`
written next to an empty spec. A refusal that does not actually refuse is worse than
no refusal, because the whole design rests on "the tool prevents this, so nobody has
to remember it".

So this file spends most of its cases proving that the forbidden things are forbidden,
and it runs entirely against a throwaway ledger — never the real one.

    python3 src/RimMandrake/rimflow/selftest_model.py
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from rimflow import model, priority                              # noqa: E402

PASS, FAIL = [], []


def case(name, fn):
    try:
        fn()
        PASS.append(name)
        print("ok    %s" % name)
    except AssertionError as e:
        FAIL.append(name)
        print("FAIL  %s\n        %s" % (name, e))
    except Exception as e:
        FAIL.append(name)
        print("FAIL  %s\n        unexpected %s: %s" % (name, type(e).__name__, e))


def refuses(fn, needle, why):
    """Assert fn() raises a LedgerError whose message actually explains itself."""
    try:
        fn()
    except model.LedgerError as e:
        assert needle.lower() in str(e).lower(), (
            "refused, but the message does not mention %r — a refusal nobody can act "
            "on is a wall. Got: %s" % (needle, e))
        return
    raise AssertionError("NOT REFUSED: %s" % why)


def ev(**kw):
    kw.setdefault("ts", "2026-08-20T00:00:00Z")
    return kw


def filed(iid="SANDSTORM_WEATHER_TUNING_1", seat="DECIDE", for_="BUILD", **kw):
    d = dict(seat=seat, event="file", id=iid, title="t", kind="task")
    d["for"] = for_
    d.update(kw)
    return ev(**d)


# --------------------------------------------------------------------------
def t_atomicity_guard():
    # a 5 KB note keeps its text WHOLE in a side file and the line stays under PIPE_BUF
    # (RIMMANDRAKE_STORE_TEXT_WHOLE_NO_CUTS): never a refusal that loses the note, never a silent cut
    os.environ["RM_FULLTEXT_DIR"] = os.path.join(TMP, "fulltext")
    import fulltext
    p = os.path.join(TMP, "e.jsonl")
    text = "".join("word%d " % i for i in range(900))[:5000]
    model.append(ev(seat="BUILD", event="note", id="X_Y_1", text=text), p)
    with open(p, encoding="utf-8") as f:
        raw = f.read().splitlines()[-1]
    assert len(raw.encode("utf-8")) < model.PIPE_BUF, "the spilled line is still over PIPE_BUF"
    kept = json.loads(raw)["text"]
    m = re.search(r"whole text \((\d+) chars\): (\S+)\]$", kept)
    assert kept.startswith("word0 word1") and m and int(m.group(1)) == 5000, kept[-160:]
    assert fulltext.read(m.group(2)) == text, "the side file does not hold the whole 5000 chars"
    # A character count below the argv budget can still exceed Linux MAX_ARG_STRLEN.
    emoji = "😀" * 40000
    arg = fulltext.fit(emoji, fulltext.ARGV_MAX)
    subprocess.run([sys.executable, "-c", "pass", arg], check=True, timeout=30)
    assert len(arg.encode("utf-8")) <= 100_000
    pointer = re.search(r"whole text \(40000 chars\): (.+)\]$", arg)
    assert pointer and fulltext.read(pointer.group(1)) == emoji
    # what cannot be spilled (an owner quote is never moved off the line) is still refused
    big = ev(seat="BUILD", event="note", id="X_Y_1", text="t", ownerSaid="z" * 5000)
    refuses(lambda: model.append(big, os.path.join(TMP, "e.jsonl")),
            "atomic",
            "a 5 KB owner quote was accepted. Above PIPE_BUF the O_APPEND atomicity "
            "guarantee is gone and a concurrent writer can tear the line in half.")


def t_criterion_text_survives_ledger():
    text = "First observation. " * 20 + "Final observation."
    criteria, untagged = model.parse_criteria("- A1 L1: " + text + "\n- A2 L0: short\n- no tag")
    assert criteria[0]["text"] == text, "parse_criteria cut the final observation"
    assert criteria[1]["text"] == "short" and untagged == ["- no tag"]
    p = os.path.join(TMP, "criteria.jsonl")
    model.append(ev(seat="BUILD", event="implemented", id="X_Y_1", sha="598dec613",
                    needs="bridge", criteria=criteria), p)
    assert model.read(p)[0]["criteria"] == criteria, "criteria that fit must stay whole on the ledger"


def t_append_returns_growing_offset():
    p = os.path.join(TMP, "idx.jsonl")
    a = model.append(filed("FIRST_ITEM_HERE_1"), p)
    b = model.append(filed("SECOND_ITEM_HERE_1"), p)
    assert a == 0 and b > a, "offsets were %r,%r" % (a, b)
    assert b == os.path.getsize(p) - len(open(p).readlines()[-1]), (
        "the offset must be where the line STARTS")


def t_append_follows_a_shard_moved_under_its_lock():
    """A writer that opened the shard before relentless level_books renamed it away (under this same flock) must write
    to the file now at the path, never the moved inode, which no longer reaches the ledger."""
    import fcntl
    import threading
    import time
    p = os.path.join(TMP, "moved.jsonl")
    with open(p, "w") as f:
        f.write("")
    gone = p + ".kept"
    holder = os.open(p, os.O_RDWR)
    fcntl.flock(holder, fcntl.LOCK_EX)
    real_open, opened = os.open, threading.Event()

    def spy_open(path, *a, **kw):
        fd = real_open(path, *a, **kw)
        if path == p:
            opened.set()
        return fd
    model.os.open = spy_open
    try:
        t = threading.Thread(target=lambda: model.append(filed("MOVED_UNDER_LOCK_1"), p))
        t.start()
        assert opened.wait(10), "the writer never opened the shard"
        time.sleep(0.2)                 # let it block on the flock, holding the old inode
        os.rename(p, gone)
        with open(p, "w") as f:
            f.write("")
        fcntl.flock(holder, fcntl.LOCK_UN)
        t.join(10)
        assert not t.is_alive(), "the writer hung"
    finally:
        model.os.open = real_open
        os.close(holder)
    assert "MOVED_UNDER_LOCK_1" in open(p).read(), "the event did not reach the file now at the path"
    assert open(gone).read() == "", "the event went to the moved inode"


def t_caused_by_must_be_a_name_not_a_number():
    """🔑 Line indices do not survive the monthly roll; names do."""
    refuses(lambda: model.validate(ev(seat="BUILD", event="note", id="A_B_1",
                                      text="x", caused_by=17)),
            "not a line number",
            "caused_by took a line index — after events.jsonl rolls into "
            "events/2026-08.jsonl every such reference silently points elsewhere")
    model.validate(ev(seat="BUILD", event="note", id="A_B_1", text="x",
                      caused_by="C40/run-3@full-578"))
    model.validate(ev(seat="BUILD", event="note", id="A_B_1", text="x",
                      caused_by="BLACKSTAR_SPAWNS_VESSELLESS_1"))


def t_unknown_verb():
    refuses(lambda: model.validate(ev(seat="BUILD", event="yolo", id="A_B_1")),
            "unknown verb", "an invented verb was accepted")


def t_unknown_field():
    refuses(lambda: model.validate(ev(seat="BUILD", event="note", id="A_B_1",
                                      text="x", severity="high")),
            "no field", "an unknown field was accepted; scalars must live in one place")


def t_id_shape():
    refuses(lambda: model.validate(filed("has spaces")),
            "SUBJECT_INTENT_TWIST", "an id with spaces was accepted")


def t_legacy_id_still_ok():
    model.validate(filed("B58"))          # legacy IDs resolve and are never renamed


# ---- the refusals the plan names, one case each ---------------------------
def _closed_world():
    evs = [filed("CLOSED_ITEM_HERE_1"),
           ev(seat="BUILD", event="claim", id="CLOSED_ITEM_HERE_1"),
           ev(seat="BUILD", event="close", id="CLOSED_ITEM_HERE_1", sha="abc1234")]
    w = model.replay(evs, strict=True)
    assert w.items["CLOSED_ITEM_HERE_1"].state == "done"
    return evs


def t_done_index_is_the_close_receipt():
    """INSTRUMENT_INCIDENT_BUILD_NO_STRIKES: relentless keys a repair's release on the event that made it done; a note
    after the close must not move it (that reran the fixtures on every sweep)."""
    evs = _closed_world()
    w = model.replay(evs, strict=True)
    assert w.items["CLOSED_ITEM_HERE_1"].done_index == 2, w.items["CLOSED_ITEM_HERE_1"].done_index
    w = model.replay(evs + [ev(seat="BUILD", event="note", id="CLOSED_ITEM_HERE_1", text="x")], strict=True)
    assert w.items["CLOSED_ITEM_HERE_1"].done_index == 2, "a note moved the close receipt"
    w = model.replay(evs[:2], strict=True)
    assert w.items["CLOSED_ITEM_HERE_1"].done_index is None, "an open item has no close receipt"


def t_close_then_ready_refused():
    evs = _closed_world() + [ev(seat="BUILD", event="claim", id="CLOSED_ITEM_HERE_1")]
    refuses(lambda: model.replay(evs, strict=True), "cannot be reopened",
            "a closed item was reopened — which erases that it ever closed")


def t_close_then_block_refused():
    evs = _closed_world() + [ev(seat="BUILD", event="block", id="CLOSED_ITEM_HERE_1",
                                reason="x")]
    refuses(lambda: model.replay(evs, strict=True), "closed",
            "a closed item was blocked")


def t_drop_then_ready_refused():
    evs = [filed("DROPPED_ITEM_HERE_1"),
           ev(seat="BUILD", event="drop", id="DROPPED_ITEM_HERE_1", reason="no"),
           ev(seat="BUILD", event="claim", id="DROPPED_ITEM_HERE_1")]
    refuses(lambda: model.replay(evs, strict=True), "revived",
            "a dropped item was revived instead of a new one being filed")


def t_cross_seat_close_is_allowed_and_attributed():
    """Owner's ruling, 2026-09-19 — any seat ends an item it has proven dead.

    ⚠️ The seat boundary still stands on every OTHER verb (`claim`, `start`,
    `block`, `verify`, `reclaim`): those change work in flight. Only the three
    terminal verbs opened, and the closing seat is stamped on the event.
    """
    w = model.replay([filed("OTHER_SEATS_ITEM_1", for_="BUILD"),
                      ev(seat="CHECK", event="close", id="OTHER_SEATS_ITEM_1",
                         sha="abc1234", reason="proven done")], strict=True)
    assert w.items["OTHER_SEATS_ITEM_1"].state == "done"
    assert w.items["OTHER_SEATS_ITEM_1"].owner == "BUILD", (
        "closing does not transfer ownership — the ledger event carries who ruled")


def t_cross_seat_claim_is_still_refused():
    evs = [filed("OTHER_SEATS_ITEM_1", for_="BUILD"),
           ev(seat="CHECK", event="claim", id="OTHER_SEATS_ITEM_1")]
    refuses(lambda: model.replay(evs, strict=True), "belongs to",
            "CHECK took over BUILD's live item")


def t_a_proposed_item_takes_a_wait():
    """RIMMANDRAKE_FILE_TICKET_WITH_ITS_BLOCK_LANE_TOOK_THREE_EARLY: list tickets are filed `proposed` and the lanes take
    them as they stand, so a wait must park a proposed item with no claim. Refusing it made a filing run claim, wait
    and release each of 12 ordered tickets in separate publishes on 2026-11-30, and a lane took one in the gap. A
    finished item still takes no wait."""
    evs = [filed("PROPOSED_OWED_ITEM_1", seat="BUILD", for_="BUILD"),
           ev(seat="BUILD", event="wait", id="PROPOSED_OWED_ITEM_1",
              until="2099-01-01T00:00:00Z", reason="r")]
    w = model.replay(evs, strict=True)
    it = w.items["PROPOSED_OWED_ITEM_1"]
    assert it.state == "proposed" and it.wait_until == "2099-01-01T00:00:00Z", (it.state, it.wait_until)
    done = [filed("FINISHED_ITEM_WAITS_1", seat="BUILD", for_="BUILD"),
            ev(seat="BUILD", event="drop", id="FINISHED_ITEM_WAITS_1", reason="not worth the touch: test"),
            ev(seat="BUILD", event="wait", id="FINISHED_ITEM_WAITS_1", until="2099-01-01T00:00:00Z", reason="r")]
    refuses(lambda: model.replay(done, strict=True), "waits", "a dropped item took a wait")


def t_filing_for_another_seat_is_fine():
    w = model.replay([filed("FILED_BY_DECIDE_1", seat="DECIDE", for_="BUILD")],
                     strict=True)
    assert w.items["FILED_BY_DECIDE_1"].owner == "BUILD"


def t_a_seat_may_retarget_its_own_item():
    """⚠️ `retarget`'s `who` is the mixed tuple ("DECIDE", "owner").

    Treating a tuple as a literal seat list made the "owner" sentinel match nothing,
    so no seat could retarget its own item and only DECIDE and OWNER could retarget at
    all. The model's own tests had exercised only the pure-tuple case; the CLI's
    selftest caught it by trying the thing a seat would actually do.
    """
    evs = [filed("MY_OWN_ITEM_HERE_1", for_="BUILD"),
           ev(seat="BUILD", event="retarget", id="MY_OWN_ITEM_HERE_1",
              to="v2", reason="not v1")]
    w = model.replay(evs, strict=True)
    assert w.items["MY_OWN_ITEM_HERE_1"].target == "v2"


def t_a_seat_may_not_retarget_another_seats_item():
    evs = [filed("NOT_MY_ITEM_HERE_1", for_="BUILD"),
           ev(seat="CHECK", event="retarget", id="NOT_MY_ITEM_HERE_1",
              to="v2", reason="x")]
    refuses(lambda: model.replay(evs, strict=True), "retarget",
            "CHECK retargeted BUILD's item")


def t_decide_may_retarget_anything():
    evs = [filed("ANY_ITEM_HERE_1", for_="BUILD"),
           ev(seat="DECIDE", event="retarget", id="ANY_ITEM_HERE_1",
              to="v2", reason="scope call")]
    assert model.replay(evs, strict=True).items["ANY_ITEM_HERE_1"].target == "v2"


def t_ledger_path_is_redirectable():
    """🔴 The one that protects the production ledger.

    `def read(path=EVENTS)` binds the real file at import, so a test that reassigns
    `model.EVENTS` still reads — and on any write path, APPENDS TO — the real,
    append-only ledger. There is no undo for that file.

    ⚠️ SINCE THE SHARDING the write does not land ON `model.EVENTS`; it lands in that
    ledger's own `events/<SEAT>.jsonl`. The property being protected is unchanged and
    is the reason `shard_dir()` is derived from the ledger in use rather than from the
    module constant: NOTHING may escape into the real repo's ledger — neither its head
    nor its shard directory.
    """
    # ⚠️ IN ITS OWN DIRECTORY. A bare `TMP/redirect.jsonl` shares TMP's own shard
    # directory with this suite's ambient ledger, so the escape check below would
    # false-positive on its own write.
    probe = os.path.join(TMP, "redirect", "events.jsonl")
    real = model.EVENTS
    real_shards = model.shard_dir(real)
    model.EVENTS = probe
    try:
        model.append(filed("REDIRECTED_ITEM_HERE_1"))            # seat DECIDE
        shard = model.shard_path("DECIDE")
        assert os.path.dirname(shard) == os.path.join(TMP, "redirect", "events"), (
            "the shard is not beside the redirected ledger: %s" % shard)
        assert os.path.exists(shard), (
            "append ignored the reassigned model.EVENTS — nothing at %s" % shard)
        assert not os.path.exists(probe), (
            "append wrote the ledger HEAD; events.jsonl is frozen history and every "
            "new event belongs in a per-seat shard")
        assert len(model.read()) == 1, "read ignored the reassigned model.EVENTS"
        assert "REDIRECTED_ITEM_HERE_1" in model.replay().items, (
            "replay ignored the reassigned model.EVENTS")
        model.check(ev(seat="BUILD", event="note", id="REDIRECTED_ITEM_HERE_1",
                       text="x"))
    finally:
        model.EVENTS = real
    for esc in (real, os.path.join(real_shards, "DECIDE.jsonl")):
        assert not os.path.exists(esc) or "REDIRECTED_ITEM_HERE_1" not in \
            open(esc, encoding="utf-8").read(), (
                "🔴 the probe event reached the REAL ledger at %s" % esc)


# ---- the ledger is sharded by seat, and events.jsonl is frozen history -----
# 🔴 WHAT THESE THREE PROTECT. One git-tracked `events.jsonl` that BENCH and FOUNDRY
# both append to and both commit produces a real rebase CONFLICT inside an append-only
# file, resolvable only by manual git plumbing — done twice, and `checkout --ours`
# silently discards a whole seat's events. Sharding by seat makes that conflict class
# impossible, and these cases pin the three properties that buys it.
def t_a_shard_is_a_pure_function_of_the_seat():
    """No registry, no external state: the same seat always names the same file, two
    seats never name the same one, and it is always beside the ledger IN USE."""
    probe = os.path.join(TMP, "shardnames", "events.jsonl")
    real = model.EVENTS
    model.EVENTS = probe
    try:
        seen = {s: model.shard_path(s) for s in model.SEATS}
        assert len(set(seen.values())) == len(model.SEATS), (
            "two seats share a shard file, so two seats can still conflict in one "
            "git-tracked file: %r" % seen)
        for s, p in seen.items():
            assert p == model.shard_path(s), "shard_path is not deterministic for %s" % s
            assert os.path.dirname(p) == os.path.join(os.path.dirname(probe), "events"), (
                "%s's shard is not beside the ledger in use: %s" % (s, p))
        refuses(lambda: model.shard_path("NOT_A_SEAT"), "not one of",
                "an unknown seat produced a shard path — `ev['seat']` is what makes "
                "the filename bounded, and validate() is what guarantees it")
        refuses(lambda: model.shard_path("../escape"), "not one of",
                "a seat carrying a path separator produced a path OUTSIDE the ledger")
    finally:
        model.EVENTS = real


def t_read_merges_frozen_history_with_every_shard_in_ts_order():
    """⭐ (b) `read()` with no path IS the whole ledger.

    The legacy `events.jsonl` is never split or rewritten — it stays exactly as
    committed — so a reader that only looked at the shards would lose all of history
    and a reader that only looked at the head would lose everything since the cutover.
    Both halves are asserted, plus the ORDER, because the order is a design decision:
    `model.canonical_order` — content only, never file or position (since 2026-10-02).
    """
    d = os.path.join(TMP, "merged")
    os.makedirs(os.path.join(d, "events"), exist_ok=True)
    head = os.path.join(d, "events.jsonl")
    real = model.EVENTS
    model.EVENTS = head
    try:
        # frozen history, written as the real one already is: one literal file
        model.append(filed("HISTORICAL_ITEM_HERE_1", seat="BUILD",
                           ts="2026-08-01T00:00:00Z"), head)
        model.append(ev(seat="BUILD", event="note", id="HISTORICAL_ITEM_HERE_1",
                        text="old", ts="2026-09-23T12:00:00Z"), head)
        # and two seats' shards, interleaved in time with each other
        model.append(filed("BENCH_FILED_THIS_ITEM_1", seat="BENCH",
                           ts="2026-09-23T12:00:01Z"))
        model.append(filed("FOUNDRY_FILED_THIS_1", seat="FOUNDRY",
                           ts="2026-09-23T12:00:00Z"))
        model.append(ev(seat="FOUNDRY", event="note", id="FOUNDRY_FILED_THIS_1",
                        text="second", ts="2026-09-23T12:00:00Z"))

        assert sorted(os.listdir(os.path.join(d, "events"))) == \
            ["BENCH.jsonl", "FOUNDRY.jsonl"], os.listdir(os.path.join(d, "events"))
        evs = model.read()
        assert len(evs) == 5, "read() merged %d of 5 events: %r" % (len(evs), evs)
        ids = [(e["ts"], e.get("id") or e.get("text")) for e in evs]
        assert [t for t, _ in ids] == sorted(t for t, _ in ids), (
            "the merged ledger is not in ts order: %r" % ids)
        # 🔑 THE TIE-BREAK, SPELLED OUT (reader invariant, git plan §2.5, 2026-10-02).
        # Three events share 12:00:00Z: one in the frozen head and two in FOUNDRY's
        # shard. The order is by CONTENT — (ts, tsn, subject, VERB_RANK, seat, json) —
        # never by which file or where in it, because union-merged shards have no
        # meaningful position. `append()` stamps `tsn` (ns), so they replay in the
        # order they were WRITTEN: BUILD's note, then FOUNDRY's file, then its note.
        tied = [e for e in evs if e["ts"] == "2026-09-23T12:00:00Z"]
        assert [(e["seat"], e.get("text")) for e in tied] == \
            [("BUILD", "old"), ("FOUNDRY", None), ("FOUNDRY", "second")], (
            "the same-ts tie-break is not write order (tsn): %r"
            % [(e["seat"], e.get("text")) for e in tied])
        # and without `tsn` (every event before 2026-10-02) it falls to content:
        bare = [{k: v for k, v in e.items() if k != "tsn"} for e in tied]
        got = [(e["seat"], e.get("text")) for e in model.canonical_order(bare)]
        assert got == [("FOUNDRY", None), ("FOUNDRY", "second"), ("BUILD", "old")], got
        assert model.read() == evs, "the merge is not deterministic across two reads"
        w = model.replay()
        for iid in ("HISTORICAL_ITEM_HERE_1", "BENCH_FILED_THIS_ITEM_1",
                    "FOUNDRY_FILED_THIS_1"):
            assert iid in w.items, (
                "%s is missing from the replayed world — the merge dropped a whole "
                "source file" % iid)
        # And the frozen file was not touched by any of the sharded appends.
        with open(head, encoding="utf-8") as fh:
            body = fh.read()
        assert body.count("\n") == 2 and "BENCH_FILED_THIS_ITEM_1" not in body, (
            "events.jsonl is FROZEN HISTORY and something appended to it: %r" % body)
    finally:
        model.EVENTS = real


def t_an_explicit_path_is_still_one_literal_file():
    """⭐ (c) The old single-file contract, unchanged — the selftests' sandbox.

    `append(ev, path)` writes exactly `path` and shards nothing; `read(path)` reads
    exactly `path` and merges nothing. That is what `selftest_concurrency.py`'s first
    arm and every fixture in this file are written against, and it is what keeps a
    throwaway ledger airtight.
    """
    d = os.path.join(TMP, "explicit")
    os.makedirs(os.path.join(d, "events"), exist_ok=True)
    one = os.path.join(d, "events.jsonl")
    real = model.EVENTS
    model.EVENTS = one
    try:
        model.append(filed("EXPLICIT_PATH_ITEM_1", seat="BENCH",
                           ts="2026-09-23T13:00:00Z"), one)
        assert os.path.exists(one), "an explicit path was not written literally"
        assert not os.path.exists(os.path.join(d, "events", "BENCH.jsonl")), (
            "an explicit path was SHARDED — the escape hatch is gone and every "
            "single-file fixture in this suite is now writing somewhere else")
        # A shard that exists is invisible to an explicit-path read, and visible to a
        # pathless one. Same directory, two different questions.
        model.append(filed("SHARDED_NEIGHBOUR_ITEM_1", seat="FOUNDRY",
                           ts="2026-09-23T13:00:01Z"))
        got = [e.get("id") for e in model.read(one)]
        assert got == ["EXPLICIT_PATH_ITEM_1"], (
            "read(path) merged the shards; selftests and repair_torn_ledger.py both "
            "need it to answer for ONE file: %r" % got)
        assert [e.get("id") for e in model.read()] == \
            ["EXPLICIT_PATH_ITEM_1", "SHARDED_NEIGHBOUR_ITEM_1"], (
                "read() with no path did not see both sources")
    finally:
        model.EVENTS = real


def t_seat_idle_takes_the_handoff_note():
    """🔑 POLICY.md's 90% ritual instructs this flag BY NAME, and it did not exist.

    `rimflow seat idle --reason context-exhausted --note "<where I stopped>"` errored
    out on an unrecognised argument — a documented ritual nobody could actually follow,
    found by the first seat that tried. The note IS the handoff: a fresh seat reads it
    from the ledger and resumes without re-deriving anything.
    """
    ev_ = ev(seat="BUILD", event="seat", state="idle",
             reason="context-exhausted", note="stopped mid-W6, board renders")
    model.validate(ev_)
    w = model.replay([ev_], strict=True)
    assert w.seats["BUILD"]["state"] == "idle"


def t_only_a_live_window_takes_bridge():
    refuses(lambda: model.replay([ev(seat="BUILD", event="bridge", state="taken")],
                                 strict=True),
            "only a live window", "BUILD took the bridge")
    w = model.replay([ev(seat="CHECK", event="bridge", state="taken")], strict=True)
    assert w.bridge_holder == "CHECK"


def t_only_owner_sets_game():
    refuses(lambda: model.replay([ev(seat="CHECK", event="game", state="UP")],
                                 strict=True),
            "only the owner", "CHECK announced the game state")


def t_owner_overrides_seat_ownership():
    evs = [filed("STUCK_ITEM_HERE_1", for_="BUILD"),
           ev(seat="OWNER", event="drop", id="STUCK_ITEM_HERE_1", reason="owner call")]
    w = model.replay(evs, strict=True)
    assert w.items["STUCK_ITEM_HERE_1"].state == "dropped"


# ---- there is NO completeness gate ---------------------------------------
# 🔴 Owner, 2026-08-21: the gate "was a BAD IDEA, and it's costing us lost knowledge
# when we discover errors." These tests now assert its ABSENCE, so that reinstating it
# breaks the suite rather than passing quietly.
def t_incomplete_item_starts_fine():
    evs = [filed("NO_SPEC_ITEM_HERE_1"),
           ev(seat="BUILD", event="start", id="NO_SPEC_ITEM_HERE_1")]
    w = model.replay(evs, strict=True)
    assert w.items["NO_SPEC_ITEM_HERE_1"].state == "doing", (
        "an item with no spec/verify/criteria was refused — the completeness gate "
        "the owner removed on 2026-08-21 is back")


def t_claim_always_reaches_ready():
    w = model.replay([filed("NO_PROSE_CLAIM_1"),
                      ev(seat="BUILD", event="claim", id="NO_PROSE_CLAIM_1")],
                     strict=True)
    assert w.items["NO_PROSE_CLAIM_1"].state == "ready", (
        "claim parked a prose-less item in `proposed` — the removed gate is back")


def t_why_does_not_reinstate_the_completeness_gate_in_words():
    """🔴 THE GATE SURVIVED IN THE ONE COMMAND A STUCK SEAT RUNS.

    `model` stopped enforcing completeness on 2026-08-21 and the two cases above pin
    it. But until 2026-09-03 `priority.why_not` still answered a thin `proposed` item
    with "items/<ID>.md is missing ## spec and ## verify and ## criteria, so it cannot
    enter `ready`" — a precondition that had not existed for thirteen days, stated to
    the seat asking why it could not work the item. A removed gate that still ANSWERS
    THE QUESTION has not been removed, so the wording is pinned here beside the
    behaviour it used to contradict.

    ⚠️ Asserted as a PROPERTY, not only a string: the same replay proves the claim the
    old sentence denied. A message test alone would let the two drift apart again.
    """
    evs = [filed("THIN_BUT_CLAIMABLE_1", for_="BUILD")]
    w = model.replay(evs, strict=True)
    said = " ".join(priority.why_not(w, "BUILD", "THIN_BUT_CLAIMABLE_1"))
    assert model._missing(w.items["THIN_BUT_CLAIMABLE_1"]), (
        "the fixture grew a prose file; this case needs a THIN item to mean anything")
    assert "cannot enter" not in said and "cannot be claimed" not in said, (
        "`why` still states the completeness gate the owner removed: %s" % said)
    assert "rimflow claim THIN_BUT_CLAIMABLE_1" in said, (
        "`why` named no way forward. The seat ran this command precisely to find out "
        "what to DO, and claiming is the answer: %s" % said)
    # …and the thing the old sentence called impossible:
    w2 = model.replay(evs + [ev(seat="BUILD", event="claim",
                                id="THIN_BUT_CLAIMABLE_1")], strict=True)
    assert w2.items["THIN_BUT_CLAIMABLE_1"].state == "ready", (
        "one claim did NOT reach ready — if this ever fails, the gate is genuinely "
        "back and the message above is the smaller problem")


def t_why_reports_a_thin_item_as_information_not_a_reason():
    """The missing sections still get named — as a heads-up, in the shape cli.py's
    `_nothing` already uses ("offered anyway, but something was left unsaid")."""
    w = model.replay([filed("ALSO_THIN_HERE_1", for_="BUILD")], strict=True)
    said = " ".join(priority.why_not(w, "BUILD", "ALSO_THIN_HERE_1"))
    assert "## spec" in said and "never a precondition" in said, said


def t_complete_item_can_start():
    os.makedirs(model.ITEMS, exist_ok=True)
    with open(os.path.join(model.ITEMS, "FULL_ITEM_HERE_1.md"), "w") as fh:
        fh.write("## spec\nx\n\n## verify\ny\n\n## criteria\nz\n")
    w = model.replay([filed("FULL_ITEM_HERE_1"),
                      ev(seat="BUILD", event="start", id="FULL_ITEM_HERE_1")],
                     strict=True)
    assert w.items["FULL_ITEM_HERE_1"].state == "doing"


# ---- runs are immutable, failures stand ----------------------------------
def t_failed_run_does_not_reopen():
    evs = [filed("VERIFIED_ITEM_HERE_1"),
           ev(seat="BUILD", event="verify", id="VERIFIED_ITEM_HERE_1",
              result="fail", config="full-578"),
           ev(seat="BUILD", event="verify", id="VERIFIED_ITEM_HERE_1",
              result="pass", config="full-578")]
    w = model.replay(evs, strict=True)
    it = w.items["VERIFIED_ITEM_HERE_1"]
    assert len(it.runs) == 2, "runs were collapsed; a failure must stand forever"
    assert it.runs[0].name == "VERIFIED_ITEM_HERE_1/run-1@full-578", it.runs[0].name
    assert it.runs[0].result == "fail", "the failure was rewritten by the later pass"


def t_run_numbering_is_per_config():
    evs = [filed("MULTI_CONFIG_ITEM_1"),
           ev(seat="BUILD", event="verify", id="MULTI_CONFIG_ITEM_1",
              result="pass", config="min-13"),
           ev(seat="BUILD", event="verify", id="MULTI_CONFIG_ITEM_1",
              result="pass", config="full-578")]
    runs = model.replay(evs, strict=True).items["MULTI_CONFIG_ITEM_1"].runs
    assert [r.n for r in runs] == [1, 1], (
        "run numbers must restart per config: a pass on 13 mods and a pass on 578 are "
        "different questions, and run-1 vs run-2 would imply a retry. Got %r"
        % [r.name for r in runs])


# ---- the causal graph ----------------------------------------------------
def t_spawn_needs_no_host_item():
    """⚠️ §4's command is `spawn --from <FINDING> --for BUILD --name <NEW>` — no host.

    `spawn` used to require an `id` naming some existing item, which forced the caller
    to nominate an unrelated host and made the documented command impossible. Its cause
    is `from`; its product is `name`. Passing an `id` is now the error.
    """
    refuses(lambda: model.validate(ev(seat="CHECK", event="spawn", id="ANY_ITEM_HERE_9",
                                      **{"from": "F_1", "for": "BUILD", "name": "N_1"})),
            "drop the id", "spawn still demanded a host item")
    model.validate(ev(seat="CHECK", event="spawn",
                      **{"from": "F_1", "for": "BUILD", "name": "NEW_WORK_HERE_1"}))


def t_spawn_records_its_cause():
    evs = [filed("SOURCE_ITEM_HERE_1", for_="CHECK"),
           ev(seat="CHECK", event="finding", id="SOURCE_ITEM_HERE_1",
              **{"from": "SOURCE_ITEM_HERE_1/run-1@full-578", "type": "integration",
                 "severity": "high", "name": "BLACKSTAR_SPAWNS_VESSELLESS_1"}),
           ev(seat="CHECK", event="spawn",
              **{"from": "BLACKSTAR_SPAWNS_VESSELLESS_1", "for": "BUILD",
                 "name": "BLACKSTAR_VESSEL_DEF_1"})]
    w = model.replay(evs, strict=True)
    assert "BLACKSTAR_SPAWNS_VESSELLESS_1" in w.findings
    new = w.items["BLACKSTAR_VESSEL_DEF_1"]
    assert new.owner == "BUILD", new.owner
    assert new.caused_by == "BLACKSTAR_SPAWNS_VESSELLESS_1", (
        "the spawned item lost its cause; caused_by IS the causal graph, and it names "
        "the finding rather than a line number so it survives the monthly roll. Got %r"
        % new.caused_by)


# ---- needs vs blocked, and the game-state coupling -----------------------
def _ready(iid, needs="offline", **kw):
    """File an item with a complete items/<ID>.md and claim it, so it reaches `ready`.

    ⚠️ The claim must come from the OWNING seat — a seat cannot claim another seat's
    item, and getting that wrong here produced four confusing failures that looked
    like model bugs and were test bugs.
    """
    os.makedirs(model.ITEMS, exist_ok=True)
    with open(os.path.join(model.ITEMS, "%s.md" % iid), "w") as fh:
        fh.write("## spec\nx\n## verify\ny\n## criteria\nz\n")
    owner = kw.get("for_", "BUILD")
    return [filed(iid, needs=needs, **kw), ev(seat=owner, event="claim", id=iid)]


def t_needs_is_not_blocked():
    evs = _ready("BRIDGE_ONLY_ITEM_1", needs="bridge", for_="CHECK")
    w = model.replay(evs, strict=True)
    it = w.items["BRIDGE_ONLY_ITEM_1"]
    assert it.state == "ready" and not it.blocked, "a closed window is not a defect"
    assert priority.next_item(w, "CHECK") is None, "offered while the game is DOWN"
    why = " ".join(priority.why_not(w, "CHECK", "BRIDGE_ONLY_ITEM_1"))
    assert "not blocked" in why.lower(), (
        "why_not must say the window is closed rather than implying breakage: %s" % why)


def t_bridge_item_offered_when_check_holds_it():
    evs = _ready("BRIDGE_ONLY_ITEM_2", needs="bridge", for_="CHECK")
    evs += [ev(seat="OWNER", event="game", state="UP"),
            ev(seat="CHECK", event="bridge", state="taken")]
    w = model.replay(evs, strict=True)
    got = priority.next_item(w, "CHECK")
    assert got and got.id == "BRIDGE_ONLY_ITEM_2", got


def t_going_down_is_a_legal_state_and_the_game_is_still_up():
    """🔴 The owner could not announce a state his own doctrine requires.

    `infrastructure/GAME_STATE_WORKFLOW.md` defines FIVE states and the model accepted
    four, so `rimflow game GOING_DOWN` was refused outright. It is not a synonym for
    DOWN: the game is still running, the bridge still answers, and CHECK is working the
    live list against a closing window. Treating it as down stops offering live work at
    exactly the moment there is least time left.
    """
    evs = _ready("LIVE_WORK_ITEM_HERE_1", needs="bridge", for_="CHECK")
    evs += [ev(seat="OWNER", event="game", state="UP"),
            ev(seat="CHECK", event="bridge", state="taken"),
            ev(seat="OWNER", event="game", state="GOING_DOWN")]
    w = model.replay(evs, strict=True)
    assert w.game == "GOING_DOWN", w.game
    got = priority.next_item(w, "CHECK")
    assert got and got.id == "LIVE_WORK_ITEM_HERE_1", (
        "live work stopped being offered at GOING_DOWN; got %r" % (got and got.id))


def t_this_deployment_survives_going_down():
    """⚠️ The flag is MOST load-bearing at GOING_DOWN, not least.

    Clearing on "any state that is not UP" wiped it at the exact moment CHECK drops
    everything postponable to work the this-deployment list. The doctrine file says
    cleared on entering DOWN, and the doctrine file is right.
    """
    evs = _ready("HOST_ITEM_HERE_4", for_="CHECK")
    evs += [ev(seat="OWNER", event="game", state="UP"),
            ev(seat="CHECK", event="spawn",
               **{"from": "HOST_ITEM_HERE_4", "for": "CHECK",
                  "name": "URGENT_FOLLOWUP_HERE_4", "this_deployment": True}),
            ev(seat="OWNER", event="game", state="GOING_DOWN")]
    w = model.replay(evs, strict=True)
    assert w.items["URGENT_FOLLOWUP_HERE_4"].this_deployment, (
        "the flag was cleared at GOING_DOWN, which is when it matters most")


def t_game_down_clears_this_deployment():
    evs = _ready("HOST_ITEM_HERE_1", for_="CHECK")
    evs += [ev(seat="OWNER", event="game", state="UP"),
            ev(seat="CHECK", event="spawn",
               **{"from": "HOST_ITEM_HERE_1", "for": "CHECK",
                  "name": "URGENT_FOLLOWUP_HERE_1", "this_deployment": True}),
            ev(seat="OWNER", event="game", state="DOWN")]
    w = model.replay(evs, strict=True)
    assert not w.items["URGENT_FOLLOWUP_HERE_1"].this_deployment, (
        "--this-deployment survived the game going down, which turns it into false "
        "urgency nobody can trace to a cause")


# ---- the priority ordering ----------------------------------------------
def t_ordering_is_deterministic_and_correct():
    evs = []
    evs += _ready("THIRD_BY_ROW_1", row="9")
    evs += _ready("FIRST_BY_ROW_1", row="2")
    evs += _ready("UNROWED_ITEM_HERE_1")
    order = [i.id for i in priority.rank(model.replay(evs, strict=True), "BUILD")]
    assert order == ["FIRST_BY_ROW_1", "THIRD_BY_ROW_1", "UNROWED_ITEM_HERE_1"], (
        "unrowed items must sort LAST — a row means someone placed it. Got %r" % order)


def _spawn_urgent(host, name):
    return [ev(seat="OWNER", event="game", state="UP"),
            ev(seat="CHECK", event="spawn",
               **{"from": host, "for": "CHECK", "needs": "game-up",
                  "name": name, "this_deployment": True})]


def t_an_unknown_needs_is_offered_not_hidden():
    """🔴 FAIL OPEN — corrected 2026-08-22. `satisfiable()` used to return False for a
    `needs` value it did not recognise, so a typo or a newly-added value made an item
    invisible to every seat for ever, with nothing reporting it.

    ⛔ Silently unofferable is the worst state this engine can produce: the work exists,
    someone is waiting on it, and no command will ever mention it. ✅ Offering an item
    whose window may be shut costs one seat one look, and `next` names the bad value.
    """
    evs = _ready("BAD_NEEDS_VALUE_HERE_1", for_="BUILD")
    w = model.replay(evs, strict=True)
    w.items["BAD_NEEDS_VALUE_HERE_1"].needs = "whenever-the-moon-is-right"
    assert priority.satisfiable(w.items["BAD_NEEDS_VALUE_HERE_1"], w), (
        "an unrecognised `needs` hid the item instead of being reported")
    assert "whenever-the-moon-is-right" in priority.UNKNOWN_NEEDS, (
        "it was offered but nothing recorded that the value is meaningless")


# ---------------------------------------------------------------------------
# BRIDGE_GATE_HARDCODES_CHECK_1 — the gate used to hardcode CHECK, so with the
# bridge FREE (the normal state) every `needs: bridge` item was invisible to every
# seat, its own owner included, and `why` said the window "will reopen" when it
# never does on its own.

def _bridge_world(owner, game="UP", holder=None):
    evs = [ev(seat="OWNER", event="game", state=game)]
    evs += _ready("BRIDGE_GATED_ITEM_1", needs="bridge", for_=owner)
    if holder:
        evs.append(ev(seat=holder, event="bridge", state="taken"))
    return model.replay(evs, strict=True)


def t_a_free_bridge_offers_the_item_to_check():
    """🔴 THE DEFECT ITSELF. Game UP, nobody holding the lock — the normal state — and
    CHECK was offered nothing, with no command anywhere mentioning its own item."""
    w = _bridge_world("CHECK")
    assert [i.id for i in priority.rank(w, "CHECK")] == ["BRIDGE_GATED_ITEM_1"], (
        "CHECK was not offered its own bridge item while the bridge was FREE")


def t_a_bridge_item_owned_elsewhere_is_not_offered_but_IS_explained():
    """⚠️ Bridge items DO get owned by other seats — the item that exposed this defect
    was one. POLICY.md line 91 means such a seat can never take the lock, so offering it
    would trade a silent withholding for a visible dead end. It must be told to hand the
    item over, not told to wait."""
    w = _bridge_world("BUILD")
    assert priority.rank(w, "BUILD") == [], (
        "BUILD was offered a bridge item it can never take the lock for")
    said = " ".join(priority.why_not(w, "BUILD", "BRIDGE_GATED_ITEM_1"))
    assert "cannot hold the lock" in said, said
    assert "rimflow reassign BRIDGE_GATED_ITEM_1 --to FOUNDRY" in said, (
        "it explained the dead end without naming the way out: %s" % said)


def t_a_held_bridge_still_excludes_every_other_seat():
    """⚠️ The gate is also the mutual exclusion. Opening it must not let four seats
    drive one game — POLICY.md line 91."""
    w = _bridge_world("BUILD", holder="CHECK")
    assert priority.rank(w, "BUILD") == [], (
        "BUILD was offered bridge work while CHECK was driving the game")
    w2 = _bridge_world("CHECK", holder="CHECK")
    assert [i.id for i in priority.rank(w2, "CHECK")] == ["BRIDGE_GATED_ITEM_1"], (
        "the seat HOLDING the bridge was not offered its own bridge item")


def t_a_bridge_item_is_still_shut_out_while_the_game_is_down():
    w = _bridge_world("CHECK", game="DOWN")
    assert priority.rank(w, "CHECK") == [], (
        "a bridge item was offered with the game DOWN, where the bridge cannot answer")


def t_why_never_promises_a_held_bridge_will_reopen_itself():
    """🔑 The message that stranded the item for days. A lock held by another seat is a
    thing to DO — someone must release it — not a window that reopens on its own.
    ⚠️ Only reachable for CHECK, since no other seat is offered bridge work at all."""
    evs = [ev(seat="OWNER", event="game", state="UP")]
    evs += _ready("BRIDGE_GATED_ITEM_1", needs="bridge", for_="CHECK")
    evs.append(ev(seat="CHECK", event="bridge", state="taken"))
    w = model.replay(evs, strict=True)
    w.bridge_holder = "DECIDE"          # a lock held by someone who is not the asker
    said = " ".join(priority.why_not(w, "CHECK", "BRIDGE_GATED_ITEM_1"))
    assert "will NOT reopen" in said and "DECIDE" in said, said
    assert "rimflow bridge release" in said, (
        "it said what was wrong without saying who can fix it: %s" % said)
    # ⚠️ but with the game DOWN the stock wording is TRUE and must be left alone
    down = " ".join(priority.why_not(_bridge_world("CHECK", game="DOWN"),
                                     "CHECK", "BRIDGE_GATED_ITEM_1"))
    assert "will reopen" in down, (
        "a game-DOWN window DOES reopen by itself; that message was not the defect: %s"
        % down)


def t_satisfiable_without_a_seat_still_answers():
    """⚠️ Two-arg callers predate this change and must keep working."""
    w = _bridge_world("CHECK")
    assert priority.satisfiable(w.items["BRIDGE_GATED_ITEM_1"], w), (
        "the old two-argument call broke when `seat` was threaded through")


def t_this_deployment_does_not_jump_straight_to_ready():
    """⭐ Urgency does not skip the CLAIM. It never was about the prose.

    ⚠️ This test used to be called `..._does_not_bypass_the_completeness_gate` and its
    docstring said an unspecced item "stays `proposed` and is never offered". That gate
    was removed by the owner on 2026-08-21 and finally left the offer path on
    2026-08-22 — a thin item IS offered now, and `next` says what is thin about it. The
    assertions below never tested the prose; they test that `rank()` offers only `ready`
    work, which is still true and is the thing worth pinning.

    🔑 What survives, and why it is the case worth having: a spawned
    `--this-deployment` item is the most tempting thing in the system to wave through,
    and marking it urgent still does not make it `ready`. Someone claims it, explicitly,
    and that claim is the handover — under time pressure exactly as at leisure.
    """
    evs = _ready("HOST_ITEM_HERE_3", for_="CHECK")
    evs += _spawn_urgent("HOST_ITEM_HERE_3", "UNSPECCED_URGENT_HERE_1")
    w = model.replay(evs, strict=True)
    assert w.items["UNSPECCED_URGENT_HERE_1"].state == "proposed"
    assert priority.next_item(w, "CHECK") is None or \
        priority.next_item(w, "CHECK").id != "UNSPECCED_URGENT_HERE_1", (
            "an unspecced item was offered because it was marked urgent")


def t_this_deployment_jumps_the_queue():
    evs = _ready("LOW_ROW_ITEM_HERE_1", row="1", for_="CHECK")
    evs += _ready("HOST_ITEM_HERE_2", for_="CHECK")
    evs += _spawn_urgent("HOST_ITEM_HERE_2", "URGENT_FOLLOWUP_HERE_2")
    # The spawned item earns `ready` the same way as everything else.
    with open(os.path.join(model.ITEMS, "URGENT_FOLLOWUP_HERE_2.md"), "w") as fh:
        fh.write("## spec\nx\n## verify\ny\n## criteria\nz\n")
    evs += [ev(seat="CHECK", event="claim", id="URGENT_FOLLOWUP_HERE_2")]
    top = priority.next_item(model.replay(evs, strict=True), "CHECK")
    assert top and top.id == "URGENT_FOLLOWUP_HERE_2", (
        "the live window is closing and row 1 is not; got %r" % (top and top.id))


def t_v2_is_not_offered_but_is_not_broken():
    evs = _ready("V2_ITEM_HERE_1", target="v2")
    w = model.replay(evs, strict=True)
    assert priority.next_item(w, "BUILD") is None
    why = " ".join(priority.why_not(w, "BUILD", "V2_ITEM_HERE_1"))
    assert "planning decision" in why, why


# ---- replay tolerance ----------------------------------------------------
def t_replay_collects_rather_than_dies():
    evs = [filed("GOOD_ITEM_HERE_1"),
           ev(seat="CHECK", event="game", state="UP"),          # refused: not OWNER
           filed("ALSO_GOOD_ITEM_1")]
    w = model.replay(evs)                                        # non-strict
    assert len(w.errors) == 1, w.errors
    assert "GOOD_ITEM_HERE_1" in w.items and "ALSO_GOOD_ITEM_1" in w.items, (
        "one bad event stopped the replay; an append-only file WILL contain mistakes "
        "and every downstream tool must still work")


def t_torn_line_is_reported_not_skipped():
    p = os.path.join(TMP, "torn.jsonl")
    with open(p, "w") as fh:
        fh.write('{"ts":"x","seat":"BUILD","event":"note","id":"A_B_1","text":"ok"}\n')
        fh.write('{"ts":"x","seat":"BUI\n')
    refuses(lambda: model.read(p), "torn",
            "a torn line was skipped silently — the ledger would then lie quietly, "
            "which is the one failure it exists to end")


# ---- reassign must not strand a `doing` item -------------------------------
# 🔴 REASSIGN_STRANDS_DOING_ITEMS_1, ordered fixed by the owner 2026-08-21 after he
# was shown it live: *"Capture that reassign bug and pass it to BUILD to fix!
# That's horrible!"* `reassign` set `item.owner` and nothing else, so an item that
# was `doing` stayed `doing` under its new seat — and `rank()` only offers `ready`.
# The receiving seat could not find it with `next`, so nothing handed them the id.

def _complete_item(iid):
    os.makedirs(model.ITEMS, exist_ok=True)
    with open(os.path.join(model.ITEMS, iid + ".md"), "w") as fh:
        fh.write("## spec\nx\n\n## verify\ny\n\n## criteria\nz\n")


def t_reassign_of_a_doing_item_reaches_the_new_seat():
    _complete_item("HANDED_OVER_MIDFLIGHT_1")
    evs = [filed("HANDED_OVER_MIDFLIGHT_1", for_="BUILD"),
           ev(seat="BUILD", event="start", id="HANDED_OVER_MIDFLIGHT_1"),
           ev(seat="DECIDE", event="reassign", id="HANDED_OVER_MIDFLIGHT_1",
              to="CHECK", reason="handing the live check to CHECK")]
    w = model.replay(evs, strict=True)
    it = w.items["HANDED_OVER_MIDFLIGHT_1"]
    assert it.owner == "CHECK", it.owner
    assert it.state == "ready", (
        "a `doing` item reassigned to CHECK is still %r — rank() only offers "
        "`ready`, so CHECK can never be shown it" % it.state)
    got = priority.next_item(w, "CHECK")
    assert got is not None and got.id == "HANDED_OVER_MIDFLIGHT_1", (
        "`rimflow next --seat CHECK` does not offer the item it was just handed")


def t_reclaim_returns_own_doing_item_to_ready():
    """RIMFLOW_RECLAIM_COMMAND_1: a seat un-sticks its OWN abandoned `doing` item.

    The doing->ready path other than `reassign` (which is BENCH/DECIDE-only), so a
    seat can re-offer its own abandoned work without waiting on BENCH — the fix for
    FOUNDRY_QUEUE_NOT_OFFERING_READY_1's queue starvation."""
    _complete_item("RECLAIMED_BY_OWNER_1")
    evs = [filed("RECLAIMED_BY_OWNER_1", for_="BUILD"),
           ev(seat="BUILD", event="claim", id="RECLAIMED_BY_OWNER_1"),
           ev(seat="BUILD", event="start", id="RECLAIMED_BY_OWNER_1"),
           ev(seat="BUILD", event="reclaim", id="RECLAIMED_BY_OWNER_1",
              reason="I am not actually on this; back to the pool")]
    w = model.replay(evs, strict=True)
    it = w.items["RECLAIMED_BY_OWNER_1"]
    assert it.state == "ready", (
        "a reclaimed `doing` item is still %r — rank() only offers `ready`" % it.state)
    assert it.owner == "BUILD", "reclaim is self-service, not a hand-off: %r" % it.owner
    got = priority.next_item(w, "BUILD")
    assert got is not None and got.id == "RECLAIMED_BY_OWNER_1", (
        "`rimflow next` does not re-offer an item its owner just reclaimed")


def t_reclaim_refused_for_a_non_owner():
    """`reclaim` is owner-self-service only: no seat reclaims another seat's item."""
    _complete_item("NOT_YOURS_TO_RECLAIM_1")
    evs = [filed("NOT_YOURS_TO_RECLAIM_1", for_="BUILD"),
           ev(seat="BUILD", event="claim", id="NOT_YOURS_TO_RECLAIM_1"),
           ev(seat="BUILD", event="start", id="NOT_YOURS_TO_RECLAIM_1"),
           ev(seat="CHECK", event="reclaim", id="NOT_YOURS_TO_RECLAIM_1")]
    try:
        model.replay(evs, strict=True)
    except model.LedgerError:
        return
    raise AssertionError("CHECK reclaiming BUILD's item was NOT refused")


def t_reclaim_leaves_a_non_doing_item_alone():
    """Only `doing` moves — a `ready`/`proposed` item is already discoverable."""
    _complete_item("RECLAIM_NOOP_1")
    evs = [filed("RECLAIM_NOOP_1", for_="BUILD"),
           ev(seat="BUILD", event="claim", id="RECLAIM_NOOP_1"),   # -> ready
           ev(seat="BUILD", event="reclaim", id="RECLAIM_NOOP_1")]
    it = model.replay(evs, strict=True).items["RECLAIM_NOOP_1"]
    assert it.state == "ready", "reclaim disturbed a non-doing item: %r" % it.state


def t_reassign_of_a_holed_doing_item_still_lands_in_ready():
    """🔴 Was `..._lands_in_proposed_not_ready`, asserting the completeness gate.

    The owner removed that gate on 2026-08-21 — an item is workable whatever prose it
    carries — so a handover now lands in `ready` regardless. Kept, inverted, so that
    reinstating the gate fails here.
    """
    _complete_item("PROSE_WENT_MISSING_1")
    real, calls = model._sections, []

    def staged(iid):
        calls.append(iid)
        return real(iid) if len(calls) == 1 else set()

    evs = [filed("PROSE_WENT_MISSING_1", for_="BUILD"),
           ev(seat="BUILD", event="start", id="PROSE_WENT_MISSING_1"),
           ev(seat="DECIDE", event="reassign", id="PROSE_WENT_MISSING_1",
              to="CHECK", reason="handing it on")]
    model._sections = staged
    try:
        it = model.replay(evs, strict=True).items["PROSE_WENT_MISSING_1"]
    finally:
        model._sections = real
    assert it.state == "ready", (
        "a handover parked a prose-less item in %r — the removed completeness gate "
        "is back" % it.state)
    assert it.owner == "CHECK", it.owner


def t_reassign_leaves_a_ready_item_exactly_where_it_was():
    """⛔ Only `doing` moves. `proposed` and `ready` are already discoverable, and
    rewriting state nobody asked to change is its own bug."""
    _complete_item("ALREADY_FINDABLE_HERE_1")
    for start_state, evs in (
        ("proposed", [filed("ALREADY_FINDABLE_HERE_1", for_="BUILD")]),
        ("ready", [filed("ALREADY_FINDABLE_HERE_1", for_="BUILD"),
                   ev(seat="BUILD", event="claim", id="ALREADY_FINDABLE_HERE_1")]),
    ):
        before = model.replay(evs, strict=True).items["ALREADY_FINDABLE_HERE_1"].state
        assert before == start_state, "%s != %s" % (before, start_state)
        evs = evs + [ev(seat="DECIDE", event="reassign",
                        id="ALREADY_FINDABLE_HERE_1", to="CHECK",
                        reason="handing it on")]
        it = model.replay(evs, strict=True).items["ALREADY_FINDABLE_HERE_1"]
        assert it.state == start_state, (
            "reassign moved a %s item to %s" % (start_state, it.state))
        assert it.owner == "CHECK", it.owner


def t_reassign_still_cannot_revive_a_terminal_item():
    """The fix routes through `to()`, so the terminal guard still stands in front
    of it. A closed item handed to another seat stays closed."""
    _complete_item("CLOSED_AND_HANDED_ON_1")
    evs = [filed("CLOSED_AND_HANDED_ON_1", for_="BUILD"),
           ev(seat="BUILD", event="start", id="CLOSED_AND_HANDED_ON_1"),
           ev(seat="BUILD", event="close", id="CLOSED_AND_HANDED_ON_1", sha="abc1234"),
           ev(seat="DECIDE", event="reassign", id="CLOSED_AND_HANDED_ON_1",
              to="CHECK", reason="handing it on")]
    it = model.replay(evs, strict=True).items["CLOSED_AND_HANDED_ON_1"]
    assert it.state == "done", "a closed item came back as %r" % it.state
    assert it.owner == "CHECK", it.owner


def t_game_takes_ran_by():
    """`ranBy` — whose HANDS ran it when the AUTHORITY is the owner's.

    Regression, 2026-08-25. `cmd_game` began writing this field and the `game` verb's
    schema was never taught it, so `./game --said "game is down" down` announced DOWN
    to all four windows and then died on validate. The seats moved, the ledger did not.
    Announcing without stamping is the precise split-brain `./game` exists to prevent.
    """
    model.validate(ev(seat="OWNER", event="game", state="DOWN", ranBy="BUILD"))


def t_every_field_the_cli_emits_is_in_its_schema():
    """The general form of the bug above, so the next one cannot ship either.

    `cmd_<verb>` and `VERBS[<verb>]` are two hand-kept lists of the same field set,
    which per CLAUDE.md is a drift machine unless something enforces it. Nothing did.
    This reads cli.py's own source and asserts every literal key a `cmd_*` builder puts
    on its event is a field that verb accepts — the one check that fails when the two
    halves are edited apart.
    """
    import ast
    cli_src = os.path.join(HERE, "cli.py")
    tree = ast.parse(open(cli_src, encoding="utf-8").read())
    universal = set(model.UNIVERSAL_FIELDS)     # the one list `_check_verb` accepts on every verb (a hand copy here went stale)
    checked = 0
    for fn in [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]:
        verb = fn.name[4:] if fn.name.startswith("cmd_") else None
        if verb not in model.VERBS:
            continue
        spec = model.VERBS[verb]
        known = set(spec["req"]) | set(spec["opt"]) | universal
        for node in ast.walk(fn):
            keys = []
            ev_verb, ev_known = verb, known
            if isinstance(node, ast.Assign):
                for t in node.targets:
                    if (isinstance(t, ast.Subscript) and isinstance(t.value, ast.Name)
                            and t.value.id == "ev"
                            and isinstance(t.slice, ast.Constant)
                            and isinstance(t.slice.value, str)):
                        keys.append(t.slice.value)
            ev_verb, ev_known = verb, known
            if isinstance(node, ast.Dict):
                # the inline `_emit({...})` form. ⚠️ A builder may emit MORE than its own
                # verb — `cmd_claim` writes `lease` + `claim` + `start` (step 3) — so a
                # dict whose `event` is a literal is checked against THAT verb's schema.
                lits = [k.value for k in node.keys
                        if isinstance(k, ast.Constant) and isinstance(k.value, str)]
                if "event" in lits:
                    keys = [k for k in lits if k != "event"]
                    v = node.values[node.keys.index(next(
                        k for k in node.keys if isinstance(k, ast.Constant)
                        and k.value == "event"))]
                    if isinstance(v, ast.Constant) and v.value in model.VERBS:
                        ev_verb = v.value
                        sp = model.VERBS[ev_verb]
                        ev_known = set(sp["req"]) | set(sp["opt"]) | universal
            for k in keys:
                checked += 1
                assert k in ev_known, (
                    "cmd_%s emits %r but VERBS[%r] does not accept it — the event will "
                    "pass every test that never calls validate() and then be refused at "
                    "the ledger, after any side effect the command already had."
                    % (verb, k, ev_verb))
    assert checked >= 4, "found only %d emitted fields; the walker stopped matching" % checked


# ---------------------------------------------------------------------------
# THE REFUSAL MUST BE A REFUSAL, NOT A CRASH — code review, 2026-09-03.
#
# 🔴 `replay(strict=False)` catches `LedgerError` and nothing else. That is deliberate
# and it is the whole reason every downstream tool keeps working when the append-only
# file contains a mistake nobody can take back out. It also means any OTHER exception
# raised out of `validate` or `_apply` is not a refusal at all — it is `rimflow next`,
# `rimflow board`, the renderer and every seat's queue view dying together on one bad
# line, with no way to make them start again. Two of those existed.
# ---------------------------------------------------------------------------
def t_spawn_without_a_name_refuses_instead_of_crashing():
    """`validate` read `ev["name"]` before the required-field loop had run."""
    refuses(lambda: model.validate(ev(seat="BUILD", event="spawn",
                                      **{"from": "A_B_1", "for": "BUILD"})),
            "requires --name",
            "a `spawn` with no --name raised KeyError. KeyError is not a LedgerError, "
            "so replay(strict=False) could not collect it and every reader of the "
            "ledger died on that one line")
    # and the shape check itself still bites, now from behind the required-field loop
    refuses(lambda: model.validate(ev(seat="BUILD", event="spawn",
                                      **{"from": "A_B_1", "for": "BUILD",
                                         "name": "has spaces"})),
            "SUBJECT_INTENT_TWIST", "a spawn name with spaces was accepted")


def t_an_event_with_no_ts_is_refused_not_crashed():
    """🔑 `_apply` reads `ev["ts"]` unconditionally — last_seen, created_at, every Run."""
    bare = {"seat": "BUILD", "event": "note", "id": "STAMPLESS_NEIGHBOUR_1", "text": "x"}
    refuses(lambda: model.validate(dict(bare)), "ts",
            "an event with no `ts` was accepted, and `_apply` then raised KeyError — "
            "which replay(strict=False) cannot collect")

    w = model.replay([filed("STAMPLESS_NEIGHBOUR_1"), dict(bare)])   # non-strict
    assert len(w.errors) == 1, w.errors
    assert "STAMPLESS_NEIGHBOUR_1" in w.items, (
        "one stamp-less line took the whole replay down; an append-only file WILL "
        "contain mistakes and every downstream tool must still work")

    # ⚠️ And nothing legitimate ever meets that refusal: both writers stamp first.
    auto = {"seat": "DECIDE", "event": "file", "id": "AUTOSTAMPED_ITEM_HERE_1",
            "title": "t", "kind": "task", "for": "BUILD"}
    model.append(auto, os.path.join(TMP, "stamped.jsonl"))
    assert auto.get("ts"), "append() must STAMP an unstamped event, never refuse it"
    model.check({"seat": "BUILD", "event": "note", "id": "STAMPLESS_NEIGHBOUR_1",
                 "text": "x"}, model.replay([filed("STAMPLESS_NEIGHBOUR_1")]))


# One canonical, valid event per verb. Every verb in VERBS must appear — the assertion
# at the end of the fuzz case is what stops a new verb being added without one.
CANONICAL = {
    "file":      dict(seat="DECIDE", id="A_B_1", title="t", kind="task", **{"for": "BUILD"}),
    "claim":     dict(seat="BUILD", id="A_B_1"),
    "start":     dict(seat="BUILD", id="A_B_1"),
    "block":     dict(seat="BUILD", id="A_B_1", reason="x"),
    "unblock":   dict(seat="BUILD", id="A_B_1"),
    "wait":      dict(seat="BUILD", id="A_B_1", until="2099-01-01T00:00:00Z", reason="r"),
    "unwait":    dict(seat="BUILD", id="A_B_1"),
    "verify":    dict(seat="BUILD", id="A_B_1", result="pass", config="full-578"),
    "finding":   dict(seat="BUILD", id="A_B_1", type="integration", severity="high",
                      name="F_B_1", **{"from": "A_B_1"}),
    "spawn":     dict(seat="BUILD", name="N_B_1", **{"from": "A_B_1", "for": "BUILD"}),
    "retarget":  dict(seat="BUILD", id="A_B_1", to="v2"),
    "needs":     dict(seat="BUILD", id="A_B_1", to="offline"),
    "provider":  dict(seat="BUILD", id="A_B_1", to="codex", reason="his order"),
    "reassign":  dict(seat="DECIDE", id="A_B_1", to="CHECK"),
    "reclaim":   dict(seat="BUILD", id="A_B_1"),
    "close":     dict(seat="BUILD", id="A_B_1", sha="abc1234"),
    "live":      dict(seat="RUNNER", id="A_B_1", result="broken", detail="gone"),
    "guard":     dict(seat="BUILD", id="A_B_1", test="src/selftest_x.py", testHash="h", redExit=1, redTail="FAIL", instance="x"),
    "drop":      dict(seat="BUILD", id="A_B_1", reason="x"),
    "supersede": dict(seat="BUILD", id="A_B_1", by="B_C_1"),
    "note":      dict(seat="BUILD", id="A_B_1", text="x"),
    "raise":     dict(seat="BUILD", id="A_B_1", reason="x"),
    "reconcile": dict(seat="BUILD", id="A_B_1", verdict="partial", sha="598dec613",
                      remaining="x"),
    "seat":      dict(seat="BUILD", state="idle"),
    "bridge":    dict(seat="BENCH", state="taken"),
    "game":      dict(seat="OWNER", state="UP"),
    "capability": dict(seat="BUILD", system="TEST_SYSTEM", function_rung="implemented"),
    # step 2 (selftest_built.py covers the semantics; this fuzzes the field reads)
    "implemented": dict(seat="BUILD", id="A_B_1", sha="598dec613", ref="origin/main",
                        needs="bridge", criteria=[{"id": "O1", "level": "L0", "text": "x"},
                                                  {"id": "A1", "level": "L1"}]),
    # step 3 (selftest_lease.py covers the semantics; this fuzzes the field reads)
    "walk":      dict(seat="BUILD", id="A_B_1", phase="staged", save="s.rws"),
    # list_effect.py (selftest_list_effect.py covers the semantics; this fuzzes the field reads)
    "effect":    dict(seat="BUILD", id="A_B_1", check="cmd:test -f x", seen={"verdict": "fails", "at": 1}),
    # list_home.py (selftest_list_home.py covers the semantics; this fuzzes the field reads)
    "home":      dict(seat="BUILD", id="A_B_1", home="mod:X", group="g", flag="CANNOT TELL", reason="r"),
    # list_shape.py (selftest_list_shape.py covers the semantics; this fuzzes the field reads)
    "shape":     dict(seat="BUILD", id="A_B_1", enter=True, leave=False, size="small", check="cmd:test -f x",
                      seen={"verdict": "fails", "at": 1},
                      parts=[{"name": "a", "effect": "cmd:test -f x", "fooled_by": "x", "route": None}]),
    "lease":     dict(seat="BUILD", id="A_B_1", action="take", token="BUILD.abc.1234abcd",
                      expires="2099-01-01T00:30:00Z"),
}


def t_no_mangled_event_can_raise_anything_but_a_ledger_error():
    """⭐ THE GENERAL FORM OF THE TWO BUGS ABOVE, so the next one cannot ship either.

    Both were the same shape: a check reading `ev["field"]` directly on a field that a
    hand-written or truncated line need not carry. Enumerating them by hand is how the
    first two were missed, so this mangles every field of every verb three ways —
    absent, `None`, and the wrong type — and asserts that whatever comes back out is a
    LedgerError, never a KeyError, TypeError or AttributeError.

    ⚠️ It asserts the same of `replay(strict=False)`, which is where the consequence
    actually lands: not "the caller sees a tidy message" but "the board still renders".
    """
    assert set(CANONICAL) == set(model.VERBS), (
        "every verb needs a canonical event here, and %r has none — a verb nothing "
        "fuzzes is a verb whose next `ev[\"field\"]` read goes untested"
        % sorted(set(model.VERBS) - set(CANONICAL)))
    host = filed("A_B_1", for_="BUILD")
    checked = 0
    for verb, base in sorted(CANONICAL.items()):
        base = ev(event=verb, **base)
        mangled = []
        for f in list(base):
            for bad in ({}, {f: None}, {f: 17}):
                v = dict(base)
                v.pop(f) if not bad else v.update(bad)
                mangled.append(v)
        for v in mangled:
            checked += 1
            try:
                model.validate(dict(v))
            except model.LedgerError:
                pass
            except Exception as e:                                 # noqa: BLE001
                raise AssertionError(
                    "validate(%r) raised %s: %s — only LedgerError is a REFUSAL; "
                    "anything else escapes replay(strict=False) and kills every tool "
                    "that reads the ledger" % (v, type(e).__name__, e))
            try:
                model.replay([dict(host), dict(v)])                # non-strict
            except model.LedgerError as e:
                raise AssertionError(
                    "replay(strict=False) RAISED on %r (%s). Non-strict replay must "
                    "collect, never raise: the event is already in an append-only "
                    "file and cannot be removed" % (v, e))
            except Exception as e:                                 # noqa: BLE001
                raise AssertionError(
                    "replay(strict=False) died with %s on %r: %s"
                    % (type(e).__name__, v, e))
    assert checked >= 150, "the mangler stopped generating variants (%d)" % checked


# ---------------------------------------------------------------------------
# SILENT REPLACEMENT AND SILENT GAPS IN THE PROJECTION
# ---------------------------------------------------------------------------
def t_spawn_onto_a_live_item_is_refused():
    """🔴 `spawn` OVERWROTE. `file` has always refused a duplicate id; `spawn` did not,
    and `world.items[name] = new` simply replaced whatever was there — discarding that
    item's state, history, runs and findings from every derived view while the ledger
    still held both halves. A projection quietly disagreeing with the truth is the one
    failure this whole design exists to end. Never hit live; found by review 2026-09-03.
    """
    evs = [filed("ALREADY_ALIVE_HERE_1", for_="BUILD"),
           ev(seat="BUILD", event="start", id="ALREADY_ALIVE_HERE_1"),
           ev(seat="BUILD", event="spawn",
              **{"from": "ALREADY_ALIVE_HERE_1", "for": "CHECK",
                 "name": "ALREADY_ALIVE_HERE_1"})]
    refuses(lambda: model.replay(evs, strict=True), "already exists",
            "a spawn replaced a live item of the same name")
    it = model.replay(evs).items["ALREADY_ALIVE_HERE_1"]        # non-strict
    assert it.state == "doing" and it.owner == "BUILD", (
        "the refused spawn still clobbered the live item: state %r owner %r"
        % (it.state, it.owner))
    assert len(it.history) == 2, (
        "the live item's history was replaced by the spawn's: %r" % it.history)


def t_filing_is_the_items_first_history_entry():
    """⚠️ `spawn` records its own creating event and `file` did not, so a just-filed
    item rendered `history (0 events)` while plainly existing — a gap in the record
    rather than its beginning, which is the exact wording the spawn branch already
    carried. Three live items were in that state on 2026-09-03. It also silently cost
    `cli._distress`'s reassign-direction heuristic: that loop seeds the previous owner
    from an event carrying a `for`, and for a FILED item the only such event was the
    one missing from the list.
    """
    lone = model.replay([filed("ONLY_EVER_FILED_HERE_1")],
                        strict=True).items["ONLY_EVER_FILED_HERE_1"]
    assert lone.history == [0], (
        "a just-filed item reports `history (%d events)` — its own filing is missing"
        % len(lone.history))
    evs = [filed("HAS_A_BEGINNING_HERE_1", for_="BUILD"),
           ev(seat="BUILD", event="claim", id="HAS_A_BEGINNING_HERE_1")]
    it = model.replay(evs, strict=True).items["HAS_A_BEGINNING_HERE_1"]
    assert it.history == [0, 1], it.history
    assert it.history[0] == it.created_index, (
        "history must OPEN with the creating event, the way spawn's does")


# ---------------------------------------------------------------------------
# TERMINAL MEANS TERMINAL — the general rule, not a list of pairs
# ---------------------------------------------------------------------------
def t_block_is_refused_on_every_terminal_state():
    """⚠️ `block` does not route through the transition gate (blocked is a FLAG, not a
    state), so it carried its own guard — hardcoded to `done`. A `dropped` or
    `superseded` item was therefore blockable, which is precisely the failure the
    comment over `TERMINAL` names: a list of pairs fails open on the pair nobody thought
    of. Corrected to the terminal SET, 2026-09-03.
    """
    for verb, kw, state, needle in (
            ("close", {"sha": "abc1234"}, "done", "closed"),
            ("drop", {"reason": "no"}, "dropped", "terminal"),
            ("supersede", {"by": "SUCCESSOR_ITEM_HERE_1"}, "superseded", "terminal")):
        iid = "TERMINAL_%s_ITEM_1" % state.upper()
        evs = [filed(iid, for_="BUILD"), ev(seat="BUILD", event=verb, id=iid, **kw)]
        assert model.replay(evs, strict=True).items[iid].state == state
        blocked = evs + [ev(seat="BUILD", event="block", id=iid, reason="x")]
        refuses(lambda e=blocked: model.replay(e, strict=True), needle,
                "a %s item was blocked — blocking says work is STUCK, and this "
                "item's record is finished" % state)


def t_transition_is_a_unit_and_terminal_means_terminal():
    """The state machine, lifted out of `_apply` so it can be exercised on a bare Item.

    🔑 The value of it being a unit is exactly this case: every terminal state against
    every reopening target, with no ledger, no world and no seat rules in the way — and
    the assertion that a REFUSED transition leaves the item where it was.
    """
    for term in model.TERMINAL:
        for target in ("proposed", "ready", "doing"):
            it = model.Item("BARE_ITEM_HERE_1", 0)
            it.state = term
            try:
                model._transition(it, target)
            except model.TransitionError:
                assert it.state == term, (
                    "the refusal still moved the item to %r" % it.state)
                continue
            raise AssertionError("%s -> %s was allowed" % (term, target))
    it = model.Item("BARE_ITEM_HERE_2", 0)
    for s in ("ready", "doing", "done"):
        model._transition(it, s)
    assert it.state == "done", it.state
    # 🔴 REPEATING A TERMINAL STATE IS A REFUSAL, and this line pinned it as a no-op
    # until 2026-09-03. It was pinning the short-circuit the lift-out inherited, not a
    # ruling: `state == item.state` returned before the terminal check, so a SECOND
    # `close` fell through to `item.closed_sha = ev["sha"]` and the projection quietly
    # adopted the newer sha (a second `supersede`, the newer successor) while the
    # ledger kept both events — and `rimflow close X` on an item another seat closed
    # days ago exited 0 printing "closed at <sha>". Four such events are in the live
    # ledger. Terminal has to fail closed on the pair nobody thought of, which is what
    # the comment over `model.TERMINAL` says and what the `block` fix did the same day.
    try:
        model._transition(it, "done")
    except model.TransitionError:
        assert it.state == "done"
    else:
        raise AssertionError("done -> done was allowed: a second close silently "
                             "replaces the recorded sha")
    # A NON-terminal repeat stays a no-op — `claim` on an already-`ready` item, and
    # `reassign`'s `to('ready')`, both land here and must not refuse.
    live = model.Item("BARE_ITEM_HERE_3", 0)
    model._transition(live, "ready")
    model._transition(live, "ready")
    assert live.state == "ready", live.state


def t_a_refused_claim_on_a_terminal_item_changes_nothing_in_the_projection():
    """🔴 `claim` used to set owner/claim_ts BEFORE the terminal gate refused it, so the
    non-strict projection (what every board renders) showed a closed item re-owned.
    The ledger keeps the refused event; the projection must not act on it."""
    for verb, kw, state in (("close", {"sha": "abc1234"}, "done"),
                            ("drop", {"reason": "no"}, "dropped")):
        iid = "TERMINAL_CLAIM_%s_1" % state.upper()
        evs = [filed(iid, for_="BUILD"),
               ev(seat="BUILD", event="claim", id=iid, ts="2026-08-20T00:00:00Z"),
               ev(seat="BUILD", event=verb, id=iid, ts="2026-08-20T01:00:00Z", **kw)]
        before = model.replay(evs).items[iid]
        owner, cts = before.owner, before.claim_ts
        w = model.replay(evs + [ev(seat="OWNER", event="claim", id=iid,
                                   ts="2026-08-21T00:00:00Z")])    # non-strict
        it = w.items[iid]
        assert len(w.errors) == 1, "the terminal claim was not refused: %r" % w.errors
        assert it.state == state, it.state
        assert (it.owner, it.claim_ts) == (owner, cts), (
            "a refused claim on a %s item still changed the projection: owner %r->%r "
            "claim_ts %r->%r" % (state, owner, it.owner, cts, it.claim_ts))
        assert not w.contested_claims, w.contested_claims


# ---------------------------------------------------------------------------
# THE OVERRIDE NOTICE MUST DESCRIBE **THIS** EVENT
# ---------------------------------------------------------------------------
def t_check_reports_only_the_candidates_own_override():
    """🔴 `check()` cleared OVERRIDE_NOTICES and THEN replayed the ledger into it.

    `_may` appends a notice for every OWNER override it sees, and `replay` walks the
    whole file — so the list `check()` handed back opened with a historical override,
    possibly years old, and `_emit` reads `OVERRIDE_NOTICES[0]`. It would have stamped
    an unrelated rule onto the `override` field of a permanent ledger event: the one
    field this system treats as evidence that a boundary was crossed on purpose,
    carrying the wrong boundary. Not reachable through today's CLI — every `_emit` hands
    `check()` a world it already replayed — which is exactly why it survived.
    """
    p = os.path.join(TMP, "overrides.jsonl")
    model.append(filed("AN_OLD_OVERRIDE_HERE_1", for_="BUILD"), p)
    # ⚠️ The verb here is `claim`, not `drop`. `drop`/`close`/`supersede` became
    # any-seat on 2026-09-19 (owner's ruling) and so no longer produce an override
    # notice at all; this test is about the NOTICE LIST leaking history, so it needs a
    # verb that still has a seat boundary for the OWNER to cross.
    model.append(ev(seat="OWNER", event="claim", id="AN_OLD_OVERRIDE_HERE_1"), p)
    model.append(filed("THE_CANDIDATES_ITEM_1", for_="BUILD"), p)

    model.check(ev(seat="OWNER", event="claim", id="THE_CANDIDATES_ITEM_1"), path=p)
    notices = list(model.OVERRIDE_NOTICES)
    assert len(notices) == 1, (
        "check() returned %d notices; the ledger's own history leaked into the list "
        "the CLI stamps onto the event: %r" % (len(notices), notices))
    assert "THE_CANDIDATES_ITEM_1" in notices[0], (
        "the notice names %r, not the event being checked — `_emit` stamps "
        "OVERRIDE_NOTICES[0] onto the ledger as the rule that was crossed"
        % notices[0])


def t_replay_keeps_no_historical_override_notice():
    """A replay of the whole ledger leaves OVERRIDE_NOTICES as it found it: `_may` appends a notice for every historical
    OWNER override it folds, and a long-lived reader (the Dispatch tick replays the ledger on each read) kept every one.
    Measured 2026-11-29 on Archmagi: one replay left 7,386 notices of about 3.3 KB, 24 MB of the tick's peak, one more
    copy on each replay (RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG). A notice made before the replay
    stays, and check() still reports the candidate's own notice (the case above)."""
    p = os.path.join(TMP, "overrides_replayed.jsonl")
    model.append(filed("AN_OLD_OVERRIDE_TO_FOLD_1", for_="BUILD"), p)
    model.append(ev(seat="OWNER", event="claim", id="AN_OLD_OVERRIDE_TO_FOLD_1"), p)
    del model.OVERRIDE_NOTICES[:]
    model.OVERRIDE_NOTICES.append("a notice made before the replay")
    model.replay(path=p)
    model.replay(path=p)
    left = list(model.OVERRIDE_NOTICES)
    del model.OVERRIDE_NOTICES[:]
    assert left == ["a notice made before the replay"], (
        "two replays left %d notice(s) on the module list: %r" % (len(left), left[:3]))


def t_append_honors_environment_ledger():
    """The documented environment redirect takes default writes and reads, before the real-ledger guard."""
    from unittest.mock import patch
    head = os.path.join(TMP, "env-ledger", "events.jsonl")
    rebound = os.path.join(TMP, "rebound-ledger", "events.jsonl")
    with patch.dict(os.environ, {"RIMFLOW_LEDGER": head}), patch.object(model, "EVENTS", model.DEFAULT_EVENTS if hasattr(model, "DEFAULT_EVENTS") else os.path.join(model.LEDGER, "events.jsonl")):
        model.append(filed("ENV_LEDGER_REDIRECT_1"))
        assert model.read()[0]["id"] == "ENV_LEDGER_REDIRECT_1"
        assert model.ledger_files() == [os.path.join(os.path.dirname(head), "events", "DECIDE.jsonl")]
        with patch.object(model, "EVENTS", rebound):
            model.append(filed("REBOUND_LEDGER_REDIRECT_1"))
            assert model.read()[0]["id"] == "REBOUND_LEDGER_REDIRECT_1"
        from types import SimpleNamespace
        heads = []
        def current(source, **kwargs):
            heads.append(source.head)
            return SimpleNamespace(events=[], world=model.World())
        with patch.object(model._LI, "sharing", return_value=True), patch.object(model._LI, "current", side_effect=current):
            model.read_clone(None)
            model.replay_clone()
        assert heads == [head, head], heads


def t_refused_true_reading_close_preserves_deaths():
    for refusal in ("unchecked", "fail", "terminal"):
        w = model.replay([filed("TRUE_READING_REFUSAL_1")])
        it = w.items["TRUE_READING_REFUSAL_1"]
        it.state = "done" if refusal == "terminal" else "built"
        it.deaths = it.open_deaths = 1
        it.ring_clear = True
        if refusal != "unchecked":
            it.runs.append(model.Run(it.id, 1, "test", "fail" if refusal == "fail" else "pass",
                                     "test", "abc1234", "2026-12-12T00:00:00Z", 1, level="L0"))
        close = ev(seat="BUILD", event="close", id=it.id, sha="abc1234", ringClass="true-reading",
                   ts="2026-12-12T00:00:00Z")
        model._fold([close], w, False, None, 0)
        assert len(w.errors) == 1, (refusal, w.errors)
        assert (it.deaths, it.open_deaths, it.settled_deaths) == (1, 1, 0), refusal
        assert model.guard_owed(it), refusal


def t_close_fold_uses_the_same_refusals_as_the_cli():
    for kind in ("fail", "owed"):
        it = model.Item("CLOSE_GATE_SHARED_1", 0)
        it.state, it.built_sha = "built", "abc1234"
        it.runs.append(model.Run(it.id, 1, "test", "fail" if kind == "fail" else "pass",
                                 "test", "abc1234", "2026-12-12T00:00:00Z", 1, level="L0"))
        if kind == "owed":
            it.criteria = [{"id": "A1", "level": "L1", "text": "scene"}]
            it.outstanding = ["A1"]
        close = ev(seat="BUILD", event="close", id=it.id, sha="abc1234", noCode="records only" if kind == "fail" else False,
                   ts="2026-12-12T00:00:00Z")
        assert model.close_refusals(it, "abc1234", bool(close["noCode"]))[0][0] == kind
        refuses(lambda: model._fold_close_gate(close, it), "earned", kind)
        lifted = dict(close, uncheckedLifted=True)
        refuses(lambda: model._fold_close_gate(lifted, it), "earned",
                "a missing-pass lift excused an independent %s refusal" % kind)
    # Recorded lifts excuse only the missing pass; historical closes retain the old contract.
    it.runs, it.criteria, it.outstanding = [], [], []
    model._fold_close_gate(dict(close, uncheckedLifted=True), it)
    model._fold_close_gate(dict(close, ts="2026-08-20T00:00:00Z"), it)
    model._fold_close_gate(dict(close, ownerSaid="close this item"), it)


def t_retired_items_never_finish_a_held_build():
    for verb, extra, state in (("drop", {"reason": "retired"}, "dropped"),
                               ("supersede", {"by": "SUCCESSOR_ITEM_1"}, "superseded")):
        w = model.replay([filed("RETIRED_HELD_BUILD_1")])
        it = w.items["RETIRED_HELD_BUILD_1"]
        it.state, it.held, it.built_sha = "built", True, "abc1234"
        model._fold([ev(seat="BUILD", event=verb, id=it.id, **extra)], w, True, None, 0)
        assert not it.held, verb
        # Older cached projections may still carry held=True; a late pass remains a record.
        it.held = True
        verify = ev(seat="BUILD", event="verify", id=it.id, config="test", result="pass",
                    sha="abc1234", level="L0", ts="2026-12-12T00:00:00Z")
        model._fold([verify], w, False, None, 0, start=10)
        assert not w.errors, w.errors
        assert it.state == state and it.history[-1] == 10 and len(it.runs) == 1


def t_conductor_reclaims_owner_and_retired_seat_work():
    for owner in ("OWNER", "FOUNDRY", "BENCH"):
        w = model.replay([filed("CONDUCTOR_RECLAIM_WORK_1", for_=owner)])
        it = w.items["CONDUCTOR_RECLAIM_WORK_1"]
        it.state = "doing"
        model.check(ev(seat="BENCH", event="reclaim", id=it.id), world=w)
        model._fold([ev(seat="BENCH", event="reclaim", id=it.id)], w, True, None, 0)
        assert it.state == "ready" and it.owner == owner
    refuses(lambda: model.check(ev(seat="CHECK", event="reclaim", id=it.id), world=w),
            "own", "unrelated seat reclaimed the item")


def t_check_copies_only_the_objects_the_event_can_change():
    import copy
    copied = []
    class CountedItem(model.Item):
        def __deepcopy__(self, memo):
            copied.append(self.id)
            out = model.Item(self.id, self.created_index)
            memo[id(self)] = out
            for key in model.Item.__slots__:
                setattr(out, key, copy.deepcopy(getattr(self, key), memo))
            return out
    w = model.World()
    for i in range(100):
        it = CountedItem("CHECK_COPY_ITEM_%d" % i, i)
        it.owner = "BUILD"
        it.history = list(range(100))
        w.items[it.id] = it
    target = w.items["CHECK_COPY_ITEM_0"]
    model.check(ev(seat="BUILD", event="note", id=target.id, text="candidate"), world=w)
    print("check deepcopy item count:", len(copied), "for", len(w.items), "items")
    assert copied == [target.id], copied
    assert target.history == list(range(100)) and not w.last_seen
    model.check_chain([filed("CHECK_CHAIN_CREATED_1"),
                       ev(seat="BUILD", event="note", id="CHECK_CHAIN_CREATED_1", text="new")], world=w)
    assert "CHECK_CHAIN_CREATED_1" not in w.items
    cap = model.Capability("TEST_SYSTEM")
    w.capabilities[cap.system] = cap
    model.check(ev(seat="BUILD", event="capability", system=cap.system, function_rung="implemented"), world=w)
    assert not cap.history
    model.check(ev(seat="BUILD", event="capability", system=cap.system, retired=True), world=w)
    assert w.capabilities[cap.system] is cap
    target.this_deployment = True
    w.deployment_items.add(target.id)
    model.check(ev(seat="OWNER", event="game", state="DOWN"), world=w)
    assert target.this_deployment


def t_validate_reuses_constant_membership_sets():
    from unittest.mock import patch
    with patch.object(model, "set", wraps=set, create=True) as builds:
        for _ in range(30):
            model.validate(ev(seat="BUILD", event="note", id="VALIDATION_ALLOCATION_1", text="kept"))
        print("validate set constructions for 30 notes:", builds.call_count)
        assert builds.call_count == 0, builds.call_count
    refuses(lambda: model.validate(ev(seat="BUILD", event="note", id="VALIDATION_ALLOCATION_1", text="kept", alien=1)),
            "field", "unknown field accepted")
    for seat in ([], {}, None):
        refuses(lambda: model.validate(ev(seat=seat, event="note", id="VALIDATION_ALLOCATION_1", text="kept")),
                "seat", "invalid seat crashed")


def t_read_releases_raw_lines_as_events_are_parsed():
    from unittest.mock import patch
    raw = [json.dumps(ev(seat="BUILD", event="note", id="READ_MEMORY_PROBE_1", text="x"*500)) + "\n" for _ in range(40)]
    loads = json.loads
    retained = []
    def parse(line):
        retained.append(sum(value is not None for value in raw))
        return loads(line)
    with patch.object(model.os.path, "exists", return_value=True), patch.object(model, "_read_lines", return_value=raw), \
            patch.object(model.json, "loads", side_effect=parse):
        events = model._read_one("throwaway.jsonl")
    assert len(events) == 40 and all(e["text"] == "x"*500 for e in events)
    print("raw lines retained on last parse:", retained[-1], "of", len(raw))
    assert retained[-1] <= 1, retained[-1]
    # Tail retry still uses its original one-based location and reads the completed append.
    good = json.dumps(ev(seat="BUILD", event="note", id="READ_MEMORY_PROBE_1", text="completed"))
    with patch.object(model.os.path, "exists", return_value=True), \
            patch.object(model, "_read_lines", side_effect=[["\n", "{"], ["\n", good]]):
        assert model._read_one("throwaway.jsonl")[0]["text"] == "completed"


def t_game_down_visits_only_current_deployment_items():
    visits = []
    class CountedItems(dict):
        def values(self):
            for it in super().values():
                visits.append(it.id)
                yield it
    w = model.World()
    w.items = CountedItems(("OLD_ITEM_%d" % i, model.Item("OLD_ITEM_%d" % i, i)) for i in range(100))
    spawn = ev(seat="BUILD", event="spawn", name="CURRENT_DEPLOYMENT_1", **{"from": "OLD_ITEM_0", "for": "BUILD"}, this_deployment=True)
    model._fold([spawn], w, True, None, 0)
    model._fold([ev(seat="OWNER", event="game", state="UP")], w, True, None, 0)
    assert w.items["CURRENT_DEPLOYMENT_1"].this_deployment
    for _ in range(5):
        model._fold([ev(seat="OWNER", event="game", state="DOWN")], w, True, None, 0)
    print("game DOWN full-item visits for five events:", len(visits))
    assert not visits, len(visits)
    assert not w.items["CURRENT_DEPLOYMENT_1"].this_deployment
    # A checkpoint from before this index gets one reconstruction, including old true flags.
    del w.deployment_items
    w.items["OLD_ITEM_0"].this_deployment = True
    model._fold([ev(seat="OWNER", event="game", state="DOWN")], w, True, None, 0)
    assert len(visits) == len(w.items) and not w.items["OLD_ITEM_0"].this_deployment
    visits.clear()
    model._fold([ev(seat="OWNER", event="game", state="DOWN")], w, True, None, 0)
    assert not visits


def t_bridge_gate_uses_the_kept_world_without_loading_events():
    from unittest.mock import patch
    w = model.World()
    w.bridge_holder = "BUILD"
    w.bridge_hosts["stevedesktop"] = {"holder": "BUILD"}
    with patch.object(model, "game_a_lock_path", return_value=None), \
            patch.object(model, "read", return_value=[]) as read, \
            patch.object(model, "replay", return_value=w), \
            patch.object(model, "replay_clone", return_value=w) as kept:
        assert model.bridge_gate("BUILD", host=model.DEFAULT_BRIDGE_HOST) is None
        assert model.bridge_gate("BUILD", host="stevedesktop") is None
        print("bridge gates event-list reads:", read.call_count)
        assert read.call_count == 0 and kept.call_count == 2
        assert "does not hold" in model.bridge_gate("CHECK", host="stevedesktop")
        assert model.bridge_gate(None) is None


def t_non_iso_lease_stamp_is_a_collected_schema_refusal():
    for action in ("take", "renew", "release"):
        w = model.replay([filed("LEASE_BAD_STAMP_1")])
        it = w.items["LEASE_BAD_STAMP_1"]
        it.lease = {"token": "BUILD.abc.1234abcd", "seat": "BUILD", "taken": "2026-12-12T00:00:00Z",
                    "expires": "2026-12-12T00:30:00Z"}
        before = dict(it.lease)
        bad = ev(seat="BUILD", event="lease", id=it.id, action=action, token=it.lease["token"],
                 expires="2026-12-12T00:30:00Z", ts="not-an-iso-stamp")
        if action == "release":
            bad.pop("expires")
        model._fold([bad], w, False, None, 0)
        assert len(w.errors) == 1 and "ts" in w.errors[0][2], w.errors
        assert it.lease == before
    assert model.lease_status(it, None) == "lapsed"
    assert model.lease_status(it, model.epoch("2026-12-12T00:01:00Z")) == "live"


def t_canonical_guard_reaches_the_guard_checks_and_fold():
    guard = ev(event="guard", **CANONICAL["guard"])
    model.validate(guard)
    w = model.replay([filed("A_B_1"), guard], strict=True)
    assert w.items["A_B_1"].guard["testHash"] == "h"
    refuses(lambda: model.validate(dict(guard, testHash=None)), "testHash", "guard with no test hash accepted")


CASES = [(k[2:], v) for k, v in sorted(globals().items()) if k.startswith("t_")]

if __name__ == "__main__":
    # 🔴 UNDER THE REPO, NOT /tmp — and this file fell into the exact trap its sibling
    # `selftest_concurrency.py` was written to warn about. `/tmp` is tmpfs here and the
    # repo is on a 9p mount; the two behave differently enough that concurrent appends
    # pass on one and lose 83% of writes on the other. A test that exercises the ledger
    # anywhere but where the ledger lives is measuring the wrong disk.
    TMP = tempfile.mkdtemp(prefix=".rimflow_selftest_",
                           dir=os.path.dirname(os.path.dirname(HERE)))
    model.ITEMS = os.path.join(TMP, "items")
    model.EVENTS = os.path.join(TMP, "events.jsonl")
    try:
        for name, fn in CASES:
            case(name, fn)
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    print("\n%d/%d passed" % (len(PASS), len(PASS) + len(FAIL)))
    sys.exit(1 if FAIL else 0)
