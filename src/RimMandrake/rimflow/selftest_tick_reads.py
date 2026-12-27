#!/usr/bin/env python3
"""selftest_tick_reads.py: the promises of design/specs/2026-12-11-dispatch-tick-reads/boundary.md.

    python3 src/RimMandrake/rimflow/selftest_tick_reads.py
    python3 src/RimMandrake/rimflow/selftest_tick_reads.py --ledger <root>   the same questions, also on a frozen copy
                                                                               of a real clone's ledger (by hand)

Offline: throwaway directories only; no live ledger, unit, game or model is read. The ledger questions outside a tick
scope are the line scans as they stood before the index (maturation.py's own code path), so each comparison below is
the code of before against the code of now, on one input.
"""
import argparse
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))

import tick_reads as TR  # noqa: E402
import tick_scope as TS  # noqa: E402
import ledger_index as LI  # noqa: E402
import maturation as M  # noqa: E402
import model  # noqa: E402

FAILS = []


def check(cond, what):
    print("%s  %s" % ("PASS" if cond else "FAIL", what))
    if not cond:
        FAILS.append(what)


# ---- the fixture ledger -------------------------------------------------------------------------------------------

def _ev(i, verb, ts, tsn, **kw):
    e = {"event": verb, "ts": ts, "seat": "BENCH"}
    if tsn is not None:
        e["tsn"] = tsn
    if i is not None:
        e["id"] = i
    e.update(kw)
    return e


def fixture_events():
    """-> {file name: [line text]}: events of every kind the questions read, spread over two shards and the head,
    with a plain note first for some ids, ties in time, a reopen, a torn line and a line that is not JSON."""
    A, B, C, D, E = ("RIMMANDRAKE_FIX_ONE_THING_A", "RIMMANDRAKE_FIX_ONE_THING_B", "RIMMANDRAKE_FIX_ONE_THING_C",
                     "RIMMANDRAKE_FIX_ONE_THING_D", "RIMMANDRAKE_FIX_ONE_THING_E")
    V = "RIMMANDRAKE_DRIVE_FLOWWORKS_IN_GAME_VISIT_TWO"
    head = [_ev(A, "file", "2026-10-01T00:00:00Z", None, title="old A", caused_by=V, needs="BENCH"),
            _ev("RIMMANDRAKE_OLD_HEAD_ONLY_ITEM", "note", "2026-10-01T00:00:01Z", None, text="old")]
    bench = [
        _ev(C, "note", "2026-12-01T00:00:00Z", 10, text="a plain note first"),
        _ev(C, "retitle", "2026-12-01T00:00:01Z", 11, title="C retitled before its file"),
        _ev(B, "file", "2026-12-01T00:00:02Z", 12, title="B first", caused_by=V, needs="RUNNER"),
        _ev(C, "file", "2026-12-01T00:00:03Z", 13, title="C filed", caused_by=V),
        _ev(B, "needs", "2026-12-01T00:00:04Z", 14, to="BENCH"),
        _ev(B, "home", "2026-12-01T00:00:05Z", 15, home="mod:FlowWorks"),
        _ev(B, "close", "2026-12-01T00:00:06Z", 16),
        _ev(B, "live", "2026-12-01T00:00:07Z", 17, result="broken"),
        _ev(D, "file", "2026-12-01T00:00:08Z", 18, title="D", caused_by="RIMMANDRAKE_SOMETHING_ELSE_ENTIRELY"),
        _ev(D, "verify", "2026-12-01T00:00:09Z", 19),
        _ev(D, "implemented", "2026-12-01T00:00:10Z", 20, sha="abc123", needs="FOUNDRY"),
        _ev(E, "note", "2026-12-01T00:00:11Z", 21, text="LEFT OPEN: ran out", role_unit="rm-detached-x-1"),
        _ev(E, "note", "2026-12-01T00:00:12Z", 22, text="TESTPILOT_SAT: sat"),
        _ev(E, "note", "2026-12-01T00:00:13Z", 23, text="LEFT OPEN: again", role_unit="rm-detached-x-2"),
        _ev(E, "note", "2026-12-01T00:00:14Z", 24, text="LEFT OPEN: same run", role_unit="rm-detached-x-2"),
        _ev(E, "wait", "2026-12-01T00:00:15Z", 25, until="2099-01-01T00:00:00Z", reason="later"),
        _ev(A, "wait", "2026-12-01T00:00:16Z", 26, until="not a date", reason="bad"),
        _ev(None, "spawn", "2026-12-01T00:00:17Z", 27, name="RIMMANDRAKE_SPAWNED_BY_NAME_ONLY"),      # as the ledger writes one: no id, no caused_by
    ]
    runner = [
        _ev(B, "home", "2026-12-01T00:00:05Z", 15, home="pipeline:dispatch"),      # a tie in time with BENCH's home
        _ev(A, "close", "2026-12-01T00:00:20Z", 30),
        _ev(A, "note", "2026-12-01T00:00:21Z", 31, text="after close"),
        _ev(E, "unwait", "2026-12-01T00:00:22Z", 32),
        _ev(E, "wait", "2026-12-01T00:00:23Z", 33, until="2099-02-01T00:00:00Z", reason="again"),
        _ev(C, "drop", "2026-12-01T00:00:24Z", None),
        _ev(D, "live", "2026-12-01T00:00:25Z", 35, result="kept"),
    ]
    lines = {"events.jsonl": [json.dumps(e) for e in head],
             "events/BENCH.jsonl": [json.dumps(e) for e in bench] + ["this line is not JSON"],
             "events/RUNNER.jsonl": [json.dumps(e) for e in runner]}
    return lines, (A, B, C, D, E, V)


def write_ledger(root, lines, torn=None):
    base = os.path.join(root, "infrastructure", "state", "ledger")
    os.makedirs(os.path.join(base, "events"), exist_ok=True)
    for name, ls in lines.items():
        with open(os.path.join(base, name), "w", encoding="utf-8") as f:
            f.write("".join(x + "\n" for x in ls))
            if torn and name == torn:
                f.write('{"event": "note", "id": "TORN')       # a write caught mid-line: no newline
    return base


def answers(root, ids, now=1796000000.0):
    """-> every ledger question's answer for these ids (and a named set), as one comparable dict."""
    ids = list(ids)
    named = ids[: max(1, len(ids) // 2)]
    out = {
        "ended": sorted(M.ledger_ended(root, ids)),
        "caused_by_items": M.ledger_items_caused_by(root, ids),
        "caused_by_items_named": M.ledger_items_caused_by(root, ids, ended_too=True, named=named),
        "caused_by_items_only_named": M.ledger_items_caused_by(root, [], named=named),
        "needs": M.ledger_needs(root, ids),
        "homes": M.ledger_homes(root, ids),
        "caused_by": M.ledger_caused_by(root, ids),
        "live_endings": M.ledger_live_endings(root, ids),
        "waits": M.ledger_waits(root, ids, now=now),
        "titles": M.ledger_titles(root, ids),
        "implemented": M.ledger_implemented(root, ids),
    }
    return json.loads(json.dumps(out, sort_keys=True, default=sorted))


def visit_causes(root, mods):
    return {m: sorted(M._ledger_visit_causes(root, m)) for m in mods}


def in_scope(fn, kept_dir=None):
    with TS.scope(kept_dir=kept_dir):
        return fn()


def all_ids(root):
    ids = set()
    for f in LI.shard_files(root) + [LI.head_path(root)]:
        if os.path.isfile(f):
            with open(f, encoding="utf-8") as fh:
                for ln in fh:
                    try:
                        e = json.loads(ln)
                    except ValueError:
                        continue
                    if isinstance(e, dict) and e.get("id"):
                        ids.add(e["id"])
    return sorted(ids)


# ---- the promises -------------------------------------------------------------------------------------------------

def t_instrument_counts_opens_and_scans():
    with tempfile.TemporaryDirectory() as d:
        a, b, c = (os.path.join(d, n) for n in ("a.jsonl", "b.jsonl", "c.jsonl"))
        for p, n in ((a, 1048576), (b, 2 * 1048576), (c, 10)):
            with open(p, "w") as f:
                f.write("x" * n)
        rr = TR.Reads()
        for p in (a, b, a, b, a):
            rr.hook("open", (p, "r", os.O_RDONLY))
        rr.hook("open", (c, "a", os.O_WRONLY | os.O_APPEND))      # an append is no read
        rr.hook("open", (c, None, os.O_WRONLY | os.O_CREAT))      # os.open for writing is no read
        rr.hook("open", (3, "r", os.O_RDONLY))                    # a descriptor names no path
        check(rr.opens[a] == 3 and rr.opens[b] == 2, "opens counted per path: %s" % dict(rr.opens))
        check(c not in rr.opens, "a write open is not counted as a read")
        check(abs(rr.mb[a] - 3.0) < 1e-6 and abs(rr.mb[b] - 4.0) < 1e-6, "megabytes summed per open: %s" % dict(rr.mb))
        led = rr.ledger([a, b])
        check(led["ledger_scans_min"] == 2 and led["ledger_scans_max"] == 3 and led["ledger_opens"] == 5,
              "whole scans = opens of the least-opened ledger file: %s" % led)
        check(rr.ledger([a, b, c])["ledger_scans_min"] == 0, "a ledger file never opened means no whole scan")
        rr.hook("subprocess.Popen", ("git", ["git", "rev-parse", "HEAD", "--x"], None, None))
        check(rr.procs == ["git rev-parse HEAD"], "subprocess heads recorded: %s" % rr.procs)


def t_instrument_counts_selected_clone():
    import maturation_dispatch as MD

    with tempfile.TemporaryDirectory() as root:
        base = write_ledger(root, {"events.jsonl": [], "events/BENCH.jsonl": []})
        head = os.path.join(base, "events.jsonl")
        files = model.ledger_files(head)

        def dry_tick(selected, cfg, apply):
            assert selected == root and not apply
            for path in files:
                audit.call_args.args[0]("open", (path, "r", os.O_RDONLY))
            return {}

        with patch.object(sys, "addaudithook") as audit, patch.object(TR, "_wrap"), \
                patch.object(MD, "load_cfg", return_value={}), patch.object(MD, "tick", side_effect=dry_tick), \
                patch.object(model, "EVENTS", os.path.join(root, "other", "events.jsonl")):
            result = TR.one(root, False)
        check(result["ledger_files"] == 2 and result["ledger_opens"] == 2 and result["ledger_scans_min"] == 1,
              "the instrument counts ledger scans of the selected clone")


def t_known_items_keeps_line_scan_selection():
    import helper_checkpoint as HC

    with tempfile.TemporaryDirectory() as root:
        write_ledger(root, {"events/BENCH.jsonl": [
            '{"event": "file", "id": "KNOWN_NORMAL_ITEM"}',
            '{"event":\t"file", "id": "KNOWN_TAB_ITEM"}',
        ]})
        expected = HC.known_items(root)
        check(expected == {"KNOWN_NORMAL_ITEM"} and in_scope(lambda: HC.known_items(root)) == expected,
              "known items use the same event filter in and out of a tick")


def t_kept_ledger_checks_unterminated_line():
    with tempfile.TemporaryDirectory() as root:
        base = write_ledger(root, {"events/BENCH.jsonl": ['{"event":"file","id":"FIRST_FILE_ITEM"}']})
        path = os.path.join(base, "events", "BENCH.jsonl")

        def write_last(title, suffix=b""):
            with open(path, "ab") as f:
                f.write(json.dumps({"event": "file", "id": "LAST_FILE_ITEM", "title": title}).encode() + suffix)

        write_last("Old")
        initial, _ = LI._record(path, None, False)
        prefix = initial["upto"]

        def replace_last(prior, title, suffix=b""):
            with open(path, "r+b") as f:
                f.truncate(prefix)
            write_last(title, suffix)
            st = os.stat(path)
            os.utime(path, ns=(st.st_atime_ns, prior["mtime_ns"] + 1_000_000_000))
            return LI._record(path, prior, False)

        edited, how = replace_last(initial, "New")
        check(how == "whole" and edited["rest"]["slim"][0][1]["title"] == "New",
              "an in-place edit to the unterminated line parses the whole shard")
        _, how = replace_last(edited, "Alt", b"\n")
        check(how == "whole", "a shard that grew with changed unterminated bytes parses whole")
        prior, _ = LI._record(path, None, False)
        write_last("App")
        prior, _ = LI._record(path, prior, False)
        with open(path, "ab") as f:
            f.write(b"\n")
        completed, how = LI._record(path, prior, False)
        check(how == "tail" and completed["done"]["slim"][-1][1]["title"] == "App",
              "an append can complete the unchanged unterminated line")


def t_kept_save_recovers_malformed_entry():
    import pickle

    with tempfile.TemporaryDirectory() as root:
        save = os.path.join(root, "test.rws")
        store = os.path.join(root, "saves.pickle")
        with open(save, "w", encoding="utf-8") as f:
            f.write("current")
        with open(store, "wb") as f:
            pickle.dump({save: ()}, f)

        def read_save():
            with open(save, encoding="utf-8") as f:
                return f.read()

        try:
            with TS.scope(kept_dir=root):
                got = TS.across("saves", save, read_save)
        except IndexError:
            got = None
        check(got == "current", "an unreadable save cache entry is made again")


def compare_questions(root, label, id_sets, mods=("FlowWorks",)):
    """The questions outside a scope (the line scans) and inside one (the index) give the same answers."""
    for ids in id_sets:
        before = answers(root, ids)
        now = in_scope(lambda: answers(root, ids))
        check(before == now, "%s: the index answers as the scans do for %d id(s)%s" % (
            label, len(ids), "" if before == now else ": %s" % _diff(before, now)))
    before = visit_causes(root, mods)
    check(before == in_scope(lambda: visit_causes(root, mods)), "%s: visit causes the same" % label)
    import helper_checkpoint as HC
    k0 = HC.known_items(root)
    check(k0 == in_scope(lambda: HC.known_items(root)) and k0, "%s: known items the same (%d)" % (label, len(k0)))


def _diff(a, b):
    return [k for k in a if a.get(k) != b.get(k)]


def t_ledger_questions_from_one_index():
    with tempfile.TemporaryDirectory() as root:
        lines, ids = fixture_events()
        write_ledger(root, lines, torn="events/RUNNER.jsonl")
        A, B, C, D, E, V = ids
        before = answers(root, [A, B, C, D, E])
        check(before["ended"] == [A, C] and before["needs"].get(B) == "BENCH" and before["homes"].get(B)
              and before["live_endings"][E]["ends"] and before["waits"].get(E) and before["implemented"].get(D),
              "the fixture reaches every question's branch: %s" % before["ended"])
        compare_questions(root, "fixture", [[A, B, C, D, E], [A], [C], [B, "RIMMANDRAKE_NOT_IN_THE_LEDGER_AT_ALL"],
                                            [V], []])
        # the scope reads every shard once however many questions it answers
        rr = TR.Reads()
        opened = []
        real_open = open

        def counting_open(p, *a, **k):
            opened.append(os.path.abspath(p) if isinstance(p, str) else p)
            return real_open(p, *a, **k)
        import builtins
        builtins.open = counting_open
        try:
            in_scope(lambda: [answers(root, [A, B, C, D, E]) for _ in range(3)])
        finally:
            builtins.open = real_open
        for shard in LI.shard_files(root):
            check(opened.count(shard) == 1, "a scope with 33 questions opens %s once (%d)" %
                  (os.path.basename(shard), opened.count(shard)))
        del rr


def t_ledger_read_and_replayed_once():
    with tempfile.TemporaryDirectory() as root:
        lines, _ = fixture_events()
        lines = {k: [x for x in v if x.startswith("{")] for k, v in lines.items()}    # model.read refuses a bad line
        base = write_ledger(root, lines)
        was = model.EVENTS
        model.EVENTS = os.path.join(base, "events.jsonl")
        calls = {"one": 0, "fold": 0}
        real_one, real_fold = model._read_one, model._replay_fresh

        def one(p):
            calls["one"] += 1
            return real_one(p)

        def fold(*a):
            calls["fold"] += 1
            return real_fold(*a)
        model._read_one, model._replay_fresh = one, fold
        try:
            out_evs = model.read()
            out_world = model.replay(out_evs)
            n_files = len(model.ledger_files())
            calls.update(one=0, fold=0)
            with TS.scope():
                e1, e2 = model.read(), model.read_clone(model.EVENTS)
                w1, w2 = model.replay(e1), model.replay()
            check(e1 is e2 and calls["one"] == n_files, "in a scope the ledger is parsed once (%d file reads for %d "
                  "files)" % (calls["one"], n_files))
            check(w1 is w2 and calls["fold"] == 1, "in a scope it is folded once (%d folds)" % calls["fold"])
            check(e1 == out_evs and [model.event_key(x) for x in e1] == [model.event_key(x) for x in out_evs],
                  "the scope's events equal the events read outside it, in the same order")
            check({k: (v.state, v.title) for k, v in w1.items.items()} ==
                  {k: (v.state, v.title) for k, v in out_world.items.items()}, "the scope's World equals the fold "
                  "outside it")
            calls.update(one=0, fold=0)
            with TS.scope():
                w1 = model.replay(model.read())
                TS.forget("ledger")
                reads_before = calls["one"]
                w2 = model.replay_clone(model.EVENTS)
                check(w2 is w1 and calls["one"] == reads_before and calls["fold"] == 1
                      and not any(k[0] == "ledger" for k in TS._KEPT),
                      "after the events are let go, replay_clone gives the kept World with no read or fold "
                      "(%d reads, %d folds)" % (calls["one"], calls["fold"]))
            check({k: (v.state, v.title) for k, v in model.replay_clone().items.items()} ==
                  {k: (v.state, v.title) for k, v in out_world.items.items()}, "replay_clone outside a scope folds "
                  "the same World")
            calls.update(one=0, fold=0)
            model.read(), model.read()
            check(calls["one"] == 2 * n_files, "outside a scope nothing is kept: each read parses again")
            with TS.scope():
                e1 = model.read()
                longer = e1 + [dict(e1[-1], tsn=999999999)]
                check(model.replay(longer) is not model.replay(e1), "a list that is not the shared one is folded "
                      "on its own")
                with open(os.path.join(base, "events", "BENCH.jsonl"), "a") as f:
                    f.write(json.dumps(_ev("RIMMANDRAKE_FIX_ONE_THING_A", "note", "2026-12-02T00:00:00Z", 99,
                                           text="appended in the scope")) + "\n")
                e3 = model.read()
                check(e3 is not e1 and len(e3) == len(e1) + 1, "a ledger file that changed is read again")
            # canonical order: the run-wise collapse equals the whole-key collapse (the code of before)
            evs = [json.loads(x) for x in lines["events/BENCH.jsonl"] if x.startswith("{")]
            evs += [dict(e) for e in evs[:5]] + [_ev("X_Y_Z", "note", "2026-12-01T00:00:00Z", 10, text=t)
                                                for t in ("b", "a", "b")]
            random.Random(7).shuffle(evs)
            check(model.canonical_order(evs) == _canonical_order_before(evs),
                  "canonical_order collapses and orders as before (ties, duplicates)")
        finally:
            model._read_one, model._replay_fresh = real_one, real_fold
            model.EVENTS = was


def _canonical_order_before(events):
    """model.canonical_order as it stood before 2026-12-11 (the reference)."""
    seen = {}
    for ev in events:
        k = model.event_key(ev)
        if k not in seen:
            seen[k] = ev
    return [ev for _, ev in sorted(((model._order_key(ev, k), ev) for k, ev in seen.items()), key=lambda t: t[0])]


def t_kept_value_checked_against_its_source():
    with tempfile.TemporaryDirectory() as root:
        lines, ids = fixture_events()
        base = write_ledger(root, lines)
        kd = os.path.join(root, "kept")
        bench = os.path.join(base, "events", "BENCH.jsonl")

        def hows():
            with TS.scope(kept_dir=kd):
                ix = LI.index(root)
                return {os.path.basename(p): h for p, h in ix.hows.items()}, answers(root, list(ids))
        h1, a1 = hows()
        check(set(h1.values()) == {"whole"} and os.listdir(kd), "the first tick parses every file whole and keeps "
              "the index (%s)" % h1)
        h2, a2 = hows()
        check(set(h2.values()) == {"kept"} and a2 == a1, "the next tick reads no unchanged file (%s)" % h2)
        with open(bench, "a") as f:
            f.write(json.dumps(_ev(ids[0], "drop", "2026-12-03T00:00:00Z", 500)) + "\n")
        h3, a3 = hows()
        check(h3["BENCH.jsonl"] == "tail" and h3["RUNNER.jsonl"] == "kept", "an appended shard has only its tail "
              "parsed (%s)" % h3)
        check(a3 == answers(root, list(ids)), "the tail-parsed index answers as the scans do")
        with open(bench, encoding="utf-8") as f:
            text = f.read()
        with open(bench, "w", encoding="utf-8") as f:     # an edit in place, not an append: same length, new bytes
            f.write(text.replace("B first", "B FIRST"))
        h4, a4 = hows()
        check(h4["BENCH.jsonl"] == "whole" and a4 == answers(root, list(ids)) and a4 != a3,
              "a shard edited in place is parsed whole, never trusted from its record (%s)" % h4)
        with open(bench, "w", encoding="utf-8") as f:     # an edit at the start that also makes the file longer
            f.write(text.replace("B first", "B first, retold at length") + json.dumps(
                _ev(ids[1], "note", "2026-12-04T00:00:00Z", 600, text="x")) + "\n")
        h5, a5 = hows()
        check(h5["BENCH.jsonl"] == "whole" and a5 == answers(root, list(ids)),
              "a shard that grew but whose old bytes changed is parsed whole (%s)" % h5)
        for name in os.listdir(kd):
            with open(os.path.join(kd, name), "wb") as f:
                f.write(b"not a pickle")
        h6, a6 = hows()
        check(set(h6.values()) == {"whole"} and a6 == a5, "a kept record that cannot be read is made again (%s)" % h6)
        st = TS.stamp([bench, os.path.join(root, "no_such_file")])
        check(st is not None and st[1][1] == "absent", "a missing source is stamped absent, never unknown")


def t_kept_files_across_ticks():
    """A savegame reading (tick_scope.across), an About.xml parse (modset_builder) and the asserted-checks record
    (conductor_assert) are made again when their file's size or time moved, and never kept outside a scope."""
    sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
    import modset_builder as MB
    import conductor_assert as CA
    import brief_text as BT
    with tempfile.TemporaryDirectory() as root:
        kd = os.path.join(root, "kept")
        save = os.path.join(root, "a.rws")
        with open(save, "w") as f:
            f.write("one")
        made = []

        def make():
            made.append(1)
            with open(save) as f:
                return f.read()
        with TS.scope(kept_dir=kd):
            a = TS.across("saves", save, make)
        with TS.scope(kept_dir=kd):
            b = TS.across("saves", save, make)
        check(a == b == "one" and len(made) == 1, "a save unchanged since the last tick is not read again (%d reads)"
              % len(made))
        with open(save, "w") as f:
            f.write("two!")
        with TS.scope(kept_dir=kd):
            c = TS.across("saves", save, make)
        check(c == "two!" and len(made) == 2, "a save whose size or time moved is read again")
        TS.across("saves", save, make)
        check(len(made) == 3, "outside a scope nothing is kept")
        # walk_twins._read_save uses tick_scope.across across ticks
        import walk_twins as WT
        rws = os.path.join(root, "walk.rws")
        rws_v1 = ("<savegame><game><jawaBenchTuned>False</jawaBenchTuned></game>"
                  "<thing Class=\"ThingWithComps\"><title>SIGN 1 Demo START</title>"
                  "<pos>(1, 0, 2)</pos></thing></savegame>")
        rws_v2 = ("<savegame><game><jawaBenchTuned>True</jawaBenchTuned></game>"
                  "<thing Class=\"ThingWithComps\"><title>SIGN 1 Demo START</title>"
                  "<pos>(1, 0, 2)</pos></thing></savegame>")
        with open(rws, "w", encoding="utf-8") as f:
            f.write(rws_v1)
        WT._of_save.cache_clear()
        with TS.scope(kept_dir=kd):
            w1 = WT._read_save(rws)
        m1 = WT._of_save.cache_info().misses
        WT._of_save.cache_clear()
        with TS.scope(kept_dir=kd):
            w2 = WT._read_save(rws)
        m2 = WT._of_save.cache_info().misses
        check(w1 == w2 and w1[1] == () and m1 == 1 and m2 == 0,
              "walk_twins._read_save reuses its kept reading across ticks (%d then %d misses)" % (m1, m2))
        with open(rws, "w", encoding="utf-8") as f:
            f.write(rws_v2)
        WT._of_save.cache_clear()
        with TS.scope(kept_dir=kd):
            w3 = WT._read_save(rws)
        m3 = WT._of_save.cache_info().misses
        check(w3[1] == ("jawaBenchTuned",) and m3 == 1,
              "walk_twins._read_save parses again when the save changed (%d misses)" % m3)
        WT._of_save.cache_clear()
        w4 = WT._read_save(rws)
        m4 = WT._of_save.cache_info().misses
        check(w4 == w3 and m4 == 1, "walk_twins._read_save keeps nothing outside a scope (%d misses)" % m4)
        # About.xml
        mods = os.path.join(root, "Mods")
        os.makedirs(os.path.join(mods, "One", "About"))
        about = os.path.join(mods, "One", "About", "About.xml")
        with open(about, "w") as f:
            f.write("<ModMetaData><packageId>a.one</packageId><name>One</name></ModMetaData>")
        os.makedirs(os.path.join(mods, "NoAbout"))
        parsed = []
        real = MB.read_about

        def counting(p):
            parsed.append(p)
            return real(p)
        MB.read_about = counting
        try:
            plain = MB._scan_base(mods)
            for _ in range(2):
                with TS.scope(kept_dir=kd):
                    kept = MB._scan_base(mods)
            check(plain == kept and len(parsed) == 2, "an About.xml unchanged since the last tick is not parsed "
                  "again, and the scan is the same (%d parses)" % len(parsed))
            with open(about, "w") as f:
                f.write("<ModMetaData><packageId>a.one</packageId><name>One renamed</name></ModMetaData>")
            with TS.scope(kept_dir=kd):
                kept = MB._scan_base(mods)
            check(kept["a.one"]["name"] == "One renamed" and len(parsed) == 3, "a changed About.xml is parsed again")
            # the trust window: a folder that only Steam or a game patch writes is not stat'ed again for ABOUT_TRUST_S
            # (1,526 stats on /mnt/c cost 7.4 s of a 54 s tick, Archmagi 2026-12-13); the Mods folder a deploy writes is not
            with TS.scope(kept_dir=kd):
                MB._scan_base(mods, trust_s=900)            # stamps the entry at now
            with open(about, "w") as f:
                f.write("<ModMetaData><packageId>a.one</packageId><name>One by Steam</name></ModMetaData>")
            real_stat, seen = os.stat, []

            def watching(p, *a, **k):
                seen.append(p)
                return real_stat(p, *a, **k)
            with patch.object(MB.os, "stat", watching), TS.scope(kept_dir=kd):
                inside = MB._scan_base(mods, trust_s=900)
            check(inside["a.one"]["name"] == "One renamed" and about not in seen,
                  "an About.xml seen inside its trust window is neither stat'ed nor read (%d stats of it)" % seen.count(about))
            with TS.scope(kept_dir=kd):
                check(MB._scan_base(mods)["a.one"]["name"] == "One by Steam",
                      "the same folder read with no trust (a deploy's Mods folder) sees the change at once")
            with patch.object(time, "time", return_value=1000), TS.scope(kept_dir=kd):
                MB._scan_base(mods, trust_s=900)
            with open(about, "w") as f:
                f.write("<ModMetaData><packageId>a.one</packageId><name>One after the Steam update</name></ModMetaData>")
            parses_before_expiry = len(parsed)
            with patch.object(time, "time", return_value=1901), TS.scope(kept_dir=kd):
                late = MB._scan_base(mods, trust_s=900)
            check(late["a.one"]["name"] == "One after the Steam update" and len(parsed) == parses_before_expiry + 1,
                  "a changed About.xml is read again once its trust window is over")
        finally:
            MB.read_about = real
        # the asserted-checks record
        rec = CA.record_path(root, "Mod")
        os.makedirs(os.path.dirname(rec))
        with open(rec, "w") as f:
            f.write(json.dumps({"check": "a", "kind": "x"}) + "\n")
        with TS.scope():
            r1, _ = CA.read_rows(root, "Mod")
            r1[0]["check"] = "changed by a caller"
            r2, _ = CA.read_rows(root, "Mod")
            check(r2 == [{"check": "a", "kind": "x"}], "each caller of the kept record gets its own rows")
            with open(rec, "a") as f:
                f.write(json.dumps({"check": "b", "kind": "x"}) + "\n")
            r3, _ = CA.read_rows(root, "Mod")
            check(len(r3) == 2, "an appended record is read again in the same tick")
        # a brief file's counted bytes: the same in a scope as out of one
        src = open(os.path.join(HERE, "tick_scope.py"), "rb").read()
        out = BT.rule_bytes("rimflow/tick_scope.py", src)
        with TS.scope():
            check(BT.rule_bytes("rimflow/tick_scope.py", src) == out == BT.rule_bytes("rimflow/tick_scope.py", src),
                  "a brief file's counted bytes are the same in a scope (made once) as outside it")


def t_owner_lines_decoded_line_by_line():
    """concept_tree.owner_lines gives the lines the whole-text read gave (the code of before, below), with origin/main's
    copy skipped only when the file begins with all of it."""
    import concept_tree as CT

    def before(*repos):
        seen, out, read = set(), [], False
        for repo in dict.fromkeys(r for r in repos if r):
            texts = []
            try:
                with open(os.path.join(repo, CT.OWNER_SHARD), encoding="utf-8", errors="replace") as f:
                    texts.append(f.read())
            except OSError:
                pass
            texts.append(CT.origin_shard(repo))
            for t in texts:
                if t is None:
                    continue
                read = True
                for ln in t.splitlines():
                    if ln.strip() and ln not in seen:
                        seen.add(ln)
                        out.append(ln)
        return out if read else None
    body = (b'{"tsn": "1", "text": "plain"}\r\n{"tsn": "2", "text": "\xf0\x9f\x98\x80 wide"}\n\n'
            b'{"tsn": "3", "text": "x\xe2\x80\xa8y"}\n{"tsn": "4", "bad": "\xff"}\n')
    real = CT.origin_shard_bytes
    real_lines = CT._text_lines
    with tempfile.TemporaryDirectory() as repo:
        os.makedirs(os.path.dirname(os.path.join(repo, CT.OWNER_SHARD)))
        with open(os.path.join(repo, CT.OWNER_SHARD), "wb") as f:
            f.write(body + b'{"tsn": "5", "text": "last, no newline"}')
        try:
            cases = [
                (None, 1),
                (body, 1),
                (body[:20], 2),
                (b'{"tsn": "9", "text": "only on origin"}\n', 2),
                (b"", 1),
            ]
            for origin, want_decodes in cases:
                decodes = [0]

                def counting_lines(data, _d=decodes):
                    _d[0] += 1
                    return real_lines(data)

                CT.origin_shard_bytes = lambda r, _o=origin: _o
                CT._text_lines = counting_lines
                got, want = CT.owner_lines(repo), before(repo)
                check(got == want, "owner_lines as before with origin %r (%d lines)" % (
                    origin if origin is None else origin[:12], len(want or [])))
                check(decodes[0] == want_decodes, "owner_lines decodes %d copy/copies for origin %r (got %d)" % (
                    want_decodes, origin if origin is None else origin[:12], decodes[0]))
            CT._text_lines = real_lines
            CT.origin_shard_bytes = lambda r: None
            check(CT.owner_lines(os.path.join(repo, "none")) is None, "no copy readable at all: None, as before")
        finally:
            CT._text_lines = real_lines
            CT.origin_shard_bytes = real


def t_tick_gathers_what_it_decides_on():
    """maturation_now.gather(tick=True) makes each mod's name, runs and boxes as the page's gather does (fixture mods,
    live reads off), and leaves out the page's sections."""
    import selftest_maturation_dispatch as SMD
    import maturation_now as MN
    root = tempfile.mkdtemp(prefix="tick_gather_")
    try:
        for mod in SMD.FOUR:
            for rel in SMD.COPY:
                data = SMD.fixture(mod, rel)
                if data is not None:
                    dst = os.path.join(root, "design", "concepts", mod, rel)
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    with open(dst, "wb") as f:
                        f.write(data)
        stubs = {"door_time": lambda r: None, "bundle_page": lambda now: None, "monitor_page": lambda: None,
                 "read_concepts": lambda r: None, "convergence": lambda r, e: None}
        was = {k: getattr(MN, k) for k in stubs}
        for k, v in stubs.items():
            setattr(MN, k, v)
        try:
            page = MN.gather(root, live=False)
            tick = MN.gather(root, live=False, tick=True)
        finally:
            for k, v in was.items():
                setattr(MN, k, v)

        def view(g):
            return json.loads(json.dumps({m["name"]: {"runs": m.get("runs"), "boxes": m.get("boxes")}
                                          for m in g["mods"]}, sort_keys=True, default=str))
        check(view(page) == view(tick) and len(view(tick)) == len(SMD.FOUR),
              "the tick's gather makes the page's names, runs and boxes (%d mods)" % len(view(tick)))
        check(not ({"trend", "restricted", "nonmod", "needs", "view"} & set(tick)),
              "the tick's gather has none of the page's sections: %s" % sorted(tick))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_tick_decisions_unchanged():
    """A fixture tick (the dispatcher selftest's fixture mods, a fixture ledger) decides the same with the shared
    reads as without them (RM_TICK_SCOPE=off)."""
    import selftest_maturation_dispatch as SMD
    import selftest_maturation as SM
    import maturation_dispatch as MD
    SM.stub_built()
    root = tempfile.mkdtemp(prefix="tick_reads_")
    keys = ("MATURATION_DETACHED_HELPER", "FAKE_DH_LOG", "MATURATION_BRIEF_DIR", "MATURATION_CLOCK",
            "RM_MATURATION_DISPATCH_DIR", "RM_CONDUCTOR_LOG", "RM_TICK_SCOPE")
    env_was = {k: os.environ.get(k) for k in keys}
    env_was.update(SM.isolate(root))
    ev_was = model.EVENTS
    try:
        lines, _ = fixture_events()
        base = write_ledger(root, {k: [x for x in v if x.startswith("{")] for k, v in lines.items()})
        model.EVENTS = os.path.join(base, "events.jsonl")
        for mod in SMD.FOUR:
            for rel in SMD.COPY:
                data = SMD.fixture(mod, rel)
                if data is not None:
                    dst = os.path.join(root, "design", "concepts", mod, rel)
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    with open(dst, "wb") as f:
                        f.write(data)
        SM.certify_fixture(root, SMD.FOUR)
        fake, log = os.path.join(root, "fake_dh.py"), os.path.join(root, "fake_dh.log")
        with open(fake, "w") as f:
            f.write(SMD.FAKE_DH)
        open(log, "w").close()
        clog = os.path.join(root, "conductor.log")
        os.environ.update(MATURATION_DETACHED_HELPER=fake, FAKE_DH_LOG=log, MATURATION_CLOCK=str(SMD.CLOCK),
                          MATURATION_BRIEF_DIR=os.path.join(root, "briefs"),
                          RM_MATURATION_DISPATCH_DIR=os.path.join(root, "state"), RM_CONDUCTOR_LOG=clog)
        cfg = dict(SMD.load_cfg(), advancing=list(SMD.FOUR), max_live=4)

        def facts():
            return {mod: dict(M.build_facts(root, mod), live_units=[], last_end=None, stage_runs={}, run_tokens={})
                    for mod in cfg["advancing"]}
        fx = {"autonomy": False, "convergence": SMD.no_convergence, "repair_launch": SMD.REPAIRED_IN_PLACE,
              "facts": facts, "account": lambda: (True, "test account KEEP"), "known": lambda: set(),
              "conductor_log": clog, "rescue": {"conductor_log": clog}, "shortfall": {"conductor_log": clog},
              "clone": lambda: (0, 0), "bridge": SMD.FREE_BRIDGE,
              "file": lambda item, title, why: (True, "filed %s" % item),
              "launch": lambda mod, cap, item, **kw: (True, "fixture launch", None)}

        def decided(scope):
            os.environ["RM_TICK_SCOPE"] = scope
            rd = MD.tick(root, cfg, False, fx=fx, now=SMD.CLOCK, page=False)
            return ({m: [r.get("decision"), r.get("refused"), r.get("klass")] for m, r in (rd.get("mods") or {}).items()},
                    rd.get("launched"))
        off, on = decided("off"), decided("on")
        check(off == on and off[0], "the fixture tick decides the same with the shared reads as without (%s)" % (
            off[0] if off == on else "off %s, on %s" % (off, on)))
        MD.tick(root, cfg, True, fx=fx, now=SMD.CLOCK, page=False)
        with open(os.path.join(root, "state", "ticks.jsonl"), encoding="utf-8") as f:
            row = json.loads(f.read().splitlines()[-1])
        steps = ("start_and_repair_landing", "sync_clone", "widen", "gather", "machine_load_and_game_deploy_sync",
                 "judge_calibration_watch", "decide_and_execute")
        check(all(isinstance((row.get("phase_s") or {}).get(k), float) for k in steps),
              "an applying tick writes the seconds of each of its steps in its ticks.jsonl row (%s)" % row.get("phase_s"))
    finally:
        model.EVENTS = ev_was
        for k, v in env_was.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(root, ignore_errors=True)


def real_ledger(src):
    """By hand: the questions on a frozen copy of a real clone's ledger (copied first: the test reads no live file)."""
    with tempfile.TemporaryDirectory() as root:
        dst = os.path.join(root, "infrastructure", "state", "ledger")
        shutil.copytree(os.path.join(src, "infrastructure", "state", "ledger"), dst)
        ids = all_ids(root)
        rnd = random.Random(11)
        sets = [ids] + [rnd.sample(ids, min(len(ids), k)) for k in (1, 5, 40, 400)]
        compare_questions(root, "frozen real ledger (%d ids)" % len(ids), sets,
                          mods=("FlowWorks", "Pyrelands", "GimmeSomeSlack", "Ignition"))


def t_an_observed_fold_is_the_worlds_fold():
    with tempfile.TemporaryDirectory() as root:
        lines, _ = fixture_events()
        lines = {k: [x for x in v if x.startswith("{")] for k, v in lines.items()}
        base = write_ledger(root, lines)
        was = model.EVENTS
        model.EVENTS = os.path.join(base, "events.jsonl")
        folds = [0]
        real_fold = model._replay_fresh

        def fold(*a):
            folds[0] += 1
            return real_fold(*a)
        model._replay_fresh = fold
        try:
            seen = []
            with TS.scope():
                evs = model.read()
                w1 = model.replay(evs, observe=lambda ev, w, ok: seen.append(ev.get("event")))
                w2, w3 = model.replay(model.read()), model.replay_clone()
                check(w1 is w2 is w3 and folds[0] == 1, "an observed fold is the World that later readers are given, "
                      "with no second fold (%d folds)" % folds[0])
                check(len(seen) == len(evs), "the observer saw every event (%d of %d)" % (len(seen), len(evs)))
                again = []
                model.replay(evs, observe=lambda ev, w, ok: again.append(1))
                check(len(again) == len(evs) and folds[0] == 2, "a second observer still gets its own fold")
            folds[0] = 0
            model.replay(model.read(), observe=lambda *a: None)
            model.replay(model.read())
            check(folds[0] == 2, "outside a scope nothing is shared (%d folds)" % folds[0])
        finally:
            model._replay_fresh = real_fold
            model.EVENTS = was


def t_tick_exit_readings_use_the_deploy_stamp():
    import selftest_build_match as SB
    tmp, was = tempfile.mkdtemp(prefix="tick_reads_stamp_"), list(SB.FAILS)
    try:
        SB.FAILS.clear()
        SB.tick_walk_checks(tmp)
        check(not SB.FAILS, "a tick's exit readings read the deploy stamp and walk no deployed file: %r" % SB.FAILS)
    finally:
        SB.FAILS[:] = was
        shutil.rmtree(tmp, ignore_errors=True)


def t_tick_sync_reset_reads_no_other_file():
    sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
    import selftest_seat_sync as SS
    tmp, was = tempfile.mkdtemp(prefix="tick_reads_reset_"), list(SS.FAILS)
    try:
        SS.FAILS.clear()
        SS.protected_reset_rehashes_no_file_scenario(tmp)
        check(not SS.FAILS, "the tick's clone sync hashes no file the move leaves alone: %r" % SS.FAILS)
    finally:
        SS.FAILS[:] = was
        shutil.rmtree(tmp, ignore_errors=True)


def t_a_stopped_count_makes_a_full_pass_at_most_every_ten_minutes():
    """The promise of this page, proved on whole ticks by selftest_idle_upkeep_cadence (its own temp state and store)."""
    r = subprocess.run([sys.executable, "-c", "import selftest_idle_upkeep_cadence as I\n"
                        "I.t_stopped_count_makes_a_full_pass_every_ten_minutes()\n"
                        "raise SystemExit(1 if I.FAILS or not I.SEEN else 0)"],
                       cwd=os.path.dirname(os.path.abspath(__file__)), capture_output=True, text=True)
    check(r.returncode == 0, "a stopped count makes a full pass at most every ten minutes: %s" % (r.stdout + r.stderr)[-600:]
          if r.returncode else "a stopped count makes a full pass at most every ten minutes")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--ledger", help="also compare on a frozen copy of this clone's ledger")
    o = ap.parse_args(argv)
    t_instrument_counts_opens_and_scans()
    t_instrument_counts_selected_clone()
    t_known_items_keeps_line_scan_selection()
    t_kept_ledger_checks_unterminated_line()
    t_kept_save_recovers_malformed_entry()
    t_ledger_questions_from_one_index()
    t_ledger_read_and_replayed_once()
    t_an_observed_fold_is_the_worlds_fold()
    t_kept_value_checked_against_its_source()
    t_kept_files_across_ticks()
    t_owner_lines_decoded_line_by_line()
    t_tick_gathers_what_it_decides_on()
    t_tick_decisions_unchanged()
    t_tick_exit_readings_use_the_deploy_stamp()
    t_tick_sync_reset_reads_no_other_file()
    t_a_stopped_count_makes_a_full_pass_at_most_every_ten_minutes()
    if o.ledger:
        real_ledger(os.path.abspath(o.ledger))
    if FAILS:
        print("FAILED %d" % len(FAILS))
        return 1
    print("selftest_tick_reads: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
