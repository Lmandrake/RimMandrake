#!/usr/bin/env python3
"""selftest_ledger_state.py: the promises of design/specs/2026-12-12-ledger-current-state/boundary.md.

    python3 src/RimMandrake/rimflow/selftest_ledger_state.py
    python3 src/RimMandrake/rimflow/selftest_ledger_state.py --ledger <clone root>   the equivalence, also on a frozen
                                                                                       copy of a real clone's ledger
    python3 src/RimMandrake/rimflow/selftest_ledger_state.py --plant                 the same, with a wrong fold
                                                                                       planted: every equivalence goes red

Offline: throwaway directories and a throwaway git repository only; no live ledger, unit, game or model is read. Each
equivalence compares the kept answer (ledger_index.current) with today's read and fold (model.read, model.replay,
ops_ledger.read_ledger) on one input: every event, every World field and every slot of every item.
"""
import argparse
import io
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
from contextlib import redirect_stderr

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
sys.path.insert(0, os.path.join(HERE, "..", "Utils", "ops_core"))

import ledger_index as LI  # noqa: E402
import model  # noqa: E402

FAILS = []


def check(cond, what):
    print("%s  %s" % ("PASS" if cond else "FAIL", what))
    if not cond:
        FAILS.append(what)


# ---- the comparator ---------------------------------------------------------------------------------------------

WORLD_FIELDS = ("seats", "bridge_holder", "bridge_since", "bridge_purpose", "bridge_hosts", "last_seen", "game",
                "findings", "errors", "tolerated", "contested_claims")


def _plain(v):
    if isinstance(v, model.Run):
        return ("Run",) + tuple(_plain(getattr(v, s)) for s in model.Run.__slots__)
    if isinstance(v, model.Capability):
        return ("Cap",) + tuple(_plain(getattr(v, s)) for s in model.Capability.__slots__)
    if isinstance(v, (list, tuple)):
        return [_plain(x) for x in v]
    if isinstance(v, dict):
        return {k: _plain(x) for k, x in v.items()}
    return v


def world_diff(a, b):
    """-> [what differs] between two Worlds: every World field, every item id, every slot of every item."""
    out = [f for f in WORLD_FIELDS if _plain(getattr(a, f)) != _plain(getattr(b, f))]
    if set(a.capabilities) != set(b.capabilities) or any(_plain(a.capabilities[k]) != _plain(b.capabilities[k])
                                                          for k in a.capabilities if k in b.capabilities):
        out.append("capabilities")
    if list(a.items) != list(b.items):
        out.append("item ids or their order")
    for i, x in a.items.items():
        y = b.items.get(i)
        if y is None:
            continue
        for s in model.Item.__slots__:
            if _plain(getattr(x, s, None)) != _plain(getattr(y, s, None)):
                out.append("%s.%s" % (i, s))
    return out


# ---- fixtures ---------------------------------------------------------------------------------------------------

def _ts(t):
    import time
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


def fixture(n_items=40, seed=7, t0=1796000000):
    """-> [(file name, event)]: items filed, claimed, started, noted, blocked, closed and dropped over three days,
    spread over the head and three shards in a mixed order of time; one event names an item never filed (the fold
    refuses it) and one carries a field no verb knows (the fold strips it)."""
    rnd = random.Random(seed)
    out = []
    shards = ["events/BENCH.jsonl", "events/OWNER.jsonl", "events/RUNNER.jsonl"]
    for k in range(n_items):
        iid = "RIMMANDRAKE_FIX_FIXTURE_THING_%s" % chr(65 + k % 26) + ("_%d" % k if k >= 26 else "")
        t = t0 + rnd.randint(0, 3 * 86400)
        home = "events.jsonl" if t < t0 + 3600 * 12 else rnd.choice(shards[:2])
        seat = "OWNER" if home == "events/OWNER.jsonl" else "BENCH"
        out.append((home, {"event": "file", "id": iid, "ts": _ts(t), "tsn": rnd.randint(0, 10 ** 9), "seat": seat,
                           "for": "BENCH", "title": "fixture %d" % k, "kind": "fix"}))
        for verb in rnd.sample(["claim", "note", "block", "unblock", "needs", "close", "drop"], 4):
            t += rnd.randint(1, 7200)
            ev = {"event": verb, "id": iid, "ts": _ts(t), "seat": seat}
            if verb == "note":
                ev["text"] = "note %d" % rnd.randint(0, 99)
            elif verb == "block":
                ev["reason"] = "waits"
            elif verb == "needs":
                ev["to"] = "owner"
            elif verb == "close":
                ev["sha"] = "%040x" % rnd.getrandbits(160)
                ev["reason"] = "done"
            elif verb == "drop":
                ev["reason"] = "not wanted"
            out.append((rnd.choice(shards[:2]) if home != "events.jsonl" else home, ev))
    out.append(("events/BENCH.jsonl", {"event": "file", "id": "RIMMANDRAKE_FIX_CONDUCTOR_CLOSED_THING", "ts": _ts(t0 + 1),
                                       "seat": "BENCH", "for": "BENCH", "title": "closed by the Conductor's act",
                                       "kind": "fix"}))
    out.append(("events/BENCH.jsonl", {"event": "close", "id": "RIMMANDRAKE_FIX_CONDUCTOR_CLOSED_THING", "ts": _ts(t0 + 7000),
                                       "seat": "OWNER", "sha": "0" * 40, "perRuling": model.CONDUCTOR_RULING,
                                       "why": "Conductor: a fixture close"}))
    out.append(("events/BENCH.jsonl", {"event": "claim", "id": "RIMMANDRAKE_FIX_NEVER_FILED_THING_Q",
                                       "ts": _ts(t0 + 5000), "seat": "BENCH"}))
    out.append(("events/BENCH.jsonl", {"event": "note", "id": "RIMMANDRAKE_FIX_FIXTURE_THING_A", "ts": _ts(t0 + 9000),
                                       "seat": "BENCH", "text": "x", "fieldNoVerbKnows": 1}))
    rnd.shuffle(out)
    return out


def write(base, pairs):
    """Write the events as the files' lines, in the order given."""
    os.makedirs(os.path.join(base, "events"), exist_ok=True)
    by = {}
    for name, ev in pairs:
        by.setdefault(name, []).append(json.dumps(ev, separators=(",", ":")) + "\n")
    for name, lines in by.items():
        with open(os.path.join(base, name), "w") as f:
            f.writelines(lines)


def append(base, pairs):
    for name, ev in pairs:
        with open(os.path.join(base, name), "a") as f:
            f.write(json.dumps(ev, separators=(",", ":")) + "\n")


class Ledger(object):
    """A throwaway ledger and state folder; model reads the ledger while it is open."""

    def __enter__(self):
        self.tmp = tempfile.mkdtemp(prefix="ledger_state_")
        self.base = os.path.join(self.tmp, "infrastructure", "state", "ledger")
        os.makedirs(self.base)
        self.head = os.path.join(self.base, "events.jsonl")
        self.state = os.path.join(self.tmp, "kept")
        self.was = (model.EVENTS, os.environ.get("RM_LEDGER_STATE_DIR"))
        model.EVENTS = self.head
        os.environ["RM_LEDGER_STATE_DIR"] = self.state
        return self

    def __exit__(self, *a):
        model.EVENTS = self.was[0]
        if self.was[1] is None:
            os.environ.pop("RM_LEDGER_STATE_DIR", None)
        else:
            os.environ["RM_LEDGER_STATE_DIR"] = self.was[1]
        shutil.rmtree(self.tmp, ignore_errors=True)


def today():
    evs = []
    for f in model.ledger_files(model.EVENTS):
        evs.extend(model._read_one(f))
    evs = model.canonical_order(evs)
    return evs, model._replay_fresh(evs, False, None)


def same(label, want_how=None):
    """Compare the kept answer with today's on the ledger as it stands now."""
    evs, w = today()
    cur = LI.current(LI.TreeSource(model.EVENTS, M=model))
    d = world_diff(cur.world, w)
    ok = list(cur.events) == evs and not d and (want_how is None or cur.how == want_how)
    check(ok, "%s: kept answer (%s) equals today's read and fold (%d events, %d items%s)" % (
        label, cur.how, len(evs), len(w.items), "" if not d else "; differs: %s" % d[:4]))
    return cur


# ---- promises ---------------------------------------------------------------------------------------------------

def t_kept_answer_equals_todays_read_and_fold():
    pairs = fixture()
    old = LI.RECENT_S
    LI.RECENT_S = 10 * 86400            # the fixture's three days are all inside the window
    with Ledger() as L:
        cut = len(pairs) * 2 // 3
        write(L.base, pairs[:cut])
        same("first answer, no record", "whole")
        same("unchanged files", "kept")
        newest = max(LI._key(e, model) for e in model.read())
        late = sum(1 for _, e in pairs[cut:] if LI._key(model.from_disk(dict(e)), model) < newest)
        append(L.base, pairs[cut:])         # the lines of a mixed order: many sort before the newest kept one
        same("lines appended out of order (%d sort before the newest kept line), inside the recent window" % late,
             "tail")
        LI.RECENT_S = old
        same("unchanged again", "kept")
        t = 1796000000 + 4 * 86400
        append(L.base, [("events/RUNNER.jsonl", {"event": "note", "id": "RIMMANDRAKE_FIX_FIXTURE_THING_B",
                                                 "ts": _ts(t), "seat": "BENCH", "text": "late shard"})])
        same("a new shard file", "tail")
        LI.RECENT_S = 3600
        try:
            append(L.base, [("events/BENCH.jsonl", {"event": "note", "id": "RIMMANDRAKE_FIX_FIXTURE_THING_C",
                                                    "ts": _ts(t + 86400 * 2), "seat": "BENCH", "text": "moves base"})])
            same("the base moves forward", "tail")
            append(L.base, [("events/BENCH.jsonl", {"event": "note", "id": "RIMMANDRAKE_FIX_FIXTURE_THING_D",
                                                    "ts": _ts(t + 86400 * 2 + 5), "seat": "BENCH", "text": "after"})])
            same("a line after the moved base", "tail")
            append(L.base, [("events/OWNER.jsonl", {"event": "note", "id": "RIMMANDRAKE_FIX_FIXTURE_THING_E",
                                                    "ts": _ts(1796000000 + 10), "seat": "OWNER", "text": "very late"})])
            same("a line that sorts before the base: made again whole", "whole")
            dup = json.loads(open(os.path.join(L.base, "events/OWNER.jsonl")).readlines()[-1])
            append(L.base, [("events/BENCH.jsonl", dup)])
            same("an event appended twice, in two files (one event)")
        finally:
            LI.RECENT_S = old


def t_a_planted_wrong_fold_is_seen():
    pairs = fixture()
    with Ledger() as L:
        write(L.base, pairs[:len(pairs) // 2])
        LI.current(LI.TreeSource(model.EVENTS, M=model))
        append(L.base, pairs[len(pairs) // 2:])
        real = LI._fold_onto
        LI._fold_onto = lambda world, events, start, M, link=True: real(world, events, 0, M, link)
        try:
            cur = LI.current(LI.TreeSource(model.EVENTS, M=model))
        finally:
            LI._fold_onto = real
        d = world_diff(cur.world, today()[1])
        check(bool(d), "a fold given the wrong places is seen by the comparator (%d differences)" % len(d))
        cur = LI.current(LI.TreeSource(model.EVENTS, M=model))
        w = cur.world
        some = next(iter(w.items.values()))
        some.state = "planted" if some.state != "planted" else "done"
        check(bool(world_diff(w, today()[1])), "one item's planted state is seen by the comparator")


def t_only_appends_are_tailed():
    pairs = fixture()
    with Ledger() as L:
        write(L.base, pairs)
        LI.current(LI.TreeSource(model.EVENTS, M=model))
        p = os.path.join(L.base, "events/BENCH.jsonl")
        lines = open(p).readlines()
        with open(p, "w") as f:      # edited in place: one line's text changed, same length class
            ev = json.loads(lines[3])
            ev["seat"] = "OWNER" if ev["seat"] != "OWNER" else "BENCH"
            f.writelines(lines[:3] + [json.dumps(ev, separators=(",", ":")) + "\n"] + lines[4:])
        same("a file edited in place is read whole", "whole")
        with open(p, "w") as f:
            f.writelines(lines[:-5])
        same("a shortened file is read whole", "whole")
        os.remove(os.path.join(L.base, "events/OWNER.jsonl"))
        same("a removed file: read whole", "whole")
        with open(p, "a") as f:
            f.write('{"event":"note","id":"RIMMANDRAKE_FIX_FIXTURE_THING_A","ts":"2026-12-01T00:00:00Z",'
                    '"seat":"BENCH","text":"no newline"}')
        cur = same("a last line with no newline: today's reader answers", "today")
        check(cur.note == "a line with no newline", "and says why (%s)" % cur.note)
        with open(p, "a") as f:
            f.write("\nthis is not json\n")
        try:
            model.read()
            want = None
        except model.LedgerError as e:
            want = str(e)
        try:
            LI.current(LI.TreeSource(model.EVENTS, M=model))
            got = None
        except model.LedgerError as e:
            got = str(e)
        check(want is not None and got == want, "a line that is not JSON raises today's error, word for word")


def t_kept_record_of_other_code_is_not_used():
    pairs = fixture()
    with Ledger() as L:
        write(L.base, pairs)
        LI.current(LI.TreeSource(model.EVENTS, M=model))
        real = LI._code
        LI._code = lambda: "other code"
        try:
            same("a record made by other code is made again", "whole")
        finally:
            LI._code = real
        head = L.head
        out = subprocess.run([sys.executable, "-c", (
            "import sys, os; before = set(sys.modules); sys.path.insert(0, %r); import model, ledger_index as LI\n"
            "model.EVENTS = %r\n"
            "w = model._replay_fresh(model.read(), False, None)\n"
            "rim = [m.__file__ for k, m in list(sys.modules.items()) if k not in before and getattr(m, '__file__', None) "
            "and "
            "os.path.abspath(m.__file__).startswith(%r)]\n"
            "print('\\n'.join(sorted(os.path.relpath(f, %r) for f in rim)))") % (
                HERE, head, os.path.dirname(HERE), HERE)], capture_output=True, text=True)
        used = set(out.stdout.split())
        extra = sorted(u for u in used if u not in set(LI.FOLD_CODE))
        check(out.returncode == 0 and "conductor_acts.py" in used and not extra,
              "fold-code-is-named: the fold runs no repo module outside FOLD_CODE (extra: %s; %s)"
              % (extra, out.stderr.strip()[-200:]))


def t_a_base_made_under_another_module_name_is_read():
    pairs = fixture()
    with Ledger() as L:
        write(L.base, pairs)
        import importlib.util
        spec = importlib.util.spec_from_file_location("rimflow_model_ro", os.path.join(HERE, "model.py"))
        ro = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ro)
        sys.modules["rimflow_model_ro"] = ro        # as role_launch.read_ledger registers it
        try:
            ro.EVENTS = L.head
            LI.current(LI.TreeSource(L.head, M=ro))
        finally:
            del sys.modules["rimflow_model_ro"]
        same("a base made by model.py loaded as rimflow_model_ro (role_launch), read by `model`", "kept")


def t_readers_never_wait():
    pairs = fixture()
    with Ledger() as L:
        write(L.base, pairs)
        os.makedirs(L.state, exist_ok=True)
        slot = LI._slot(LI.TreeSource(model.EVENTS, M=model))
        holder = subprocess.Popen([sys.executable, "-c", (
            "import fcntl, os, sys, time; fd = os.open(%r, os.O_RDWR | os.O_CREAT); fcntl.flock(fd, fcntl.LOCK_EX); "
            "print('held', flush=True); time.sleep(60)") % os.path.join(L.state, slot + ".lock")],
            stdout=subprocess.PIPE, text=True)
        try:
            holder.stdout.readline()
            import time
            t = time.time()
            same("a reader while another process holds the writer's lock", "whole")
            check(time.time() - t < 30 and not os.path.exists(os.path.join(L.state, slot + ".recent.pickle")),
                  "it did not wait for the lock and wrote nothing")
        finally:
            holder.kill()
            holder.wait()
        same("the next reader writes the record", "whole")
        same("and the one after reads it", "kept")


def t_a_record_that_cannot_be_read_is_made_again():
    pairs = fixture()
    with Ledger() as L:
        write(L.base, pairs)
        LI.current(LI.TreeSource(model.EVENTS, M=model))
        for n in os.listdir(L.state):
            if n.endswith(".pickle"):
                with open(os.path.join(L.state, n), "wb") as f:
                    f.write(b"\x80\x05garbage")
        same("records that do not unpickle are made again", "whole")


def t_cannot_look_is_never_empty():
    pairs = fixture()
    with Ledger() as L:
        write(L.base, pairs)
        with open(L.state, "w") as f:       # the state folder's place holds a file: nothing can be kept there
            f.write("x")
        err = io.StringIO()
        LI._SAID.clear()
        with redirect_stderr(err):
            same("a state folder that cannot be made: the ledger is read whole, equal", "whole")
            same("and again: never an empty answer", "whole")
        check("cannot be written" in err.getvalue(), "and the reader says so (%s)" % err.getvalue().strip()[:100])


def t_share_is_opt_in():
    pairs = fixture()
    with Ledger() as L:
        write(L.base, pairs)
        LI.share(False)
        evs, w = model.read(), None
        w = model.replay(evs)
        check(not os.path.exists(L.state) and type(evs) is list, "without share(), model.read and model.replay keep "
              "nothing and read as before")
        LI.share()
        try:
            evs = model.read()
            w = model.replay(evs)
            check(isinstance(evs, LI.KeptEvents) and LI.LAST.get("how") in ("whole", "kept"),
                  "with share(), model.read is the kept answer")
            t_evs, t_w = today()
            check(list(evs) == t_evs and not world_diff(w, t_w), "and model.replay of it is the kept World, equal")
            evs2 = model.read()
            check(LI.LAST.get("how") == "kept" and list(evs2) == t_evs, "a second read is kept")
            os.environ["RM_LEDGER_STATE"] = "off"
            check(type(model.read()) is list, "RM_LEDGER_STATE=off reads as before")
            os.environ.pop("RM_LEDGER_STATE")
            evs3 = list(model.read())
            w3 = model.replay(evs3)
            check(not world_diff(w3, t_w), "a plain list given to replay is folded as before")
            evs4 = model.read()
            iid = "RIMMANDRAKE_FIX_GROWN_LEDGER_ITEM"
            evs4.append({"event": "file", "id": iid, "ts": "2030-01-01T00:00:00Z", "seat": "BENCH",
                         "for": "BENCH", "title": "added by the reader", "kind": "fix"})
            want = model._replay_fresh(list(evs4), False, None)
            w4 = model.replay(evs4)
            check(iid in w4.items and not world_diff(w4, want),
                  "replay of a kept list a caller grew folds that list itself")
        finally:
            LI.share(False)


def t_observer_without_fold():
    pairs = fixture()
    with Ledger() as L:
        write(L.base, pairs)
        evs, w = today()
        a, b = [], []
        model.replay(evs, observe=lambda ev, world, ok: a.append((dict(ev), ok)))
        model.replay_observer(evs, w, lambda ev, world, ok: b.append((dict(ev), ok)))
        check(a == b and any(not ok for _, ok in a) and w.tolerated,
              "replay_observer calls an observer as replay(observe=) does, refusals and stripped fields included "
              "(%d calls, %d refused, %d stripped)" % (len(a), sum(1 for _, ok in a if not ok), len(w.tolerated)))
        import list_dispatch as LD
        o1, o2 = LD.Openings(), LD.Openings()
        model.replay(evs, observe=o1.observe)
        model.replay_observer(evs, w, o2.observe)
        check(vars(o1) == vars(o2), "list_dispatch.Openings is the same without a fold")
        import list_effect as LE
        o3 = LD.Openings()
        LI.share()
        try:
            w3 = LE._world(observe=o3.observe)
        finally:
            LI.share(False)
        check(vars(o1) == vars(o3) and not world_diff(w3, w), "with share(), list_effect._world(observe=Openings) gives the kept World and the "
              "same Openings (list_dispatch.gather)")


def t_git_source_equals_read_ledger_origin():
    import ops_ledger
    from pathlib import Path
    pairs = fixture()
    with Ledger() as L:
        root = L.tmp
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
                   GIT_COMMITTER_EMAIL="t@t")

        def git(*a):
            subprocess.run(["git", "-C", root] + list(a), check=True, capture_output=True, env=env)
        git("init", "-q")
        write(L.base, pairs[:len(pairs) // 2])
        git("add", "-A")
        git("commit", "-qm", "one")
        git("update-ref", "refs/remotes/origin/main", "HEAD")

        def cmp(label, want):
            evs = ops_ledger.read_ledger(origin=Path(root))
            cur = LI.current(LI.GitSource(root, M=model))
            d = world_diff(cur.world, model._replay_fresh(evs, False, None))
            check(list(cur.events) == evs and not d and cur.how == want,
                  "git source, %s: equals read_ledger(origin=) (%s, %d events)" % (label, cur.how, len(evs)))
        old = LI.RECENT_S
        LI.RECENT_S = 10 * 86400
        cmp("first answer", "whole")
        cmp("same ref", "kept")
        append(L.base, pairs[len(pairs) // 2:])
        git("add", "-A")
        git("commit", "-qm", "two")
        cmp("ref not moved: the working tree's new lines are not read", "kept")
        git("update-ref", "refs/remotes/origin/main", "HEAD")
        try:
            cmp("ref moved by appends", "tail")
        finally:
            LI.RECENT_S = old
        LI.share()
        try:
            evs = ops_ledger.read_ledger(origin=Path(root))
            check(isinstance(evs, LI.KeptEvents) and LI.LAST.get("how") == "kept",
                  "with share(), ops_ledger.read_ledger(origin=) is the kept answer")
        finally:
            LI.share(False)
        git("update-ref", "-d", "refs/remotes/origin/main")
        LI.share()
        try:
            try:
                ops_ledger.read_ledger_whole(origin=Path(root))
                want = None
            except Exception as e:      # noqa: BLE001
                want = (type(e), str(e))
            err = io.StringIO()
            with redirect_stderr(err):
                try:
                    ops_ledger.read_ledger(origin=Path(root))
                    got = None
                except Exception as e:      # noqa: BLE001
                    got = (type(e), str(e))
            check(want is not None and got == want and "not used" in err.getvalue(),
                  "a ref that is gone: read_ledger raises today's error and says the kept state was not used (%s)"
                  % (got,))
        finally:
            LI.share(False)


def t_a_union_of_clones_equals_read_ledger():
    import ops_ledger
    from pathlib import Path
    pairs = fixture()
    with Ledger() as L:
        a, b = Path(L.tmp) / "a", Path(L.tmp) / "b"
        for c, part in ((a, pairs), (b, pairs[: len(pairs) * 3 // 4] + [("events/OWNER.jsonl", {
                "event": "note", "id": "RIMMANDRAKE_FIX_FIXTURE_THING_A", "ts": _ts(1796000000 + 99), "seat": "OWNER",
                "text": "only in b"})])):
            base = c / "infrastructure" / "state" / "ledger"
            os.makedirs(base)
            write(str(base), part)
        want = ops_ledger.read_ledger_whole([a, b])
        LI.share()
        try:
            got = [ops_ledger.read_ledger([a, b]) for _ in range(2)]
        finally:
            LI.share(False)
        check(all(list(g) == want for g in got) and LI.LAST.get("how") == "kept",
              "read_ledger of two clones, from their kept records, equals one whole read of both (%d events)" % len(want))


def t_the_state_folder_is_reaped():
    with Ledger() as L:
        write(L.base, fixture())
        LI.current(LI.TreeSource(model.EVENTS, M=model))
        live = LI._slot(LI.TreeSource(model.EVENTS, M=model))
        gone = LI.TreeSource(os.path.join(L.tmp, "gone", "events.jsonl"), M=model)
        slot = LI._slot(gone)
        for suf in (".recent.pickle", ".base.0123456789abcdef.events.pickle", ".lock"):
            open(os.path.join(L.state, slot + suf), "w").close()
        with open(os.path.join(L.state, slot + ".src"), "w") as f:
            f.write(gone.key())
        stale, fresh = (os.path.join(L.state, live + ".base.%s.world.pickle" % g) for g in ("aaaaaaaaaaaaaaaa",
                                                                                            "bbbbbbbbbbbbbbbb"))
        leftover = os.path.join(L.state, live + ".recent.pickle.123.tmp")
        for p in (stale, fresh, leftover):
            open(p, "w").close()
        for p in (stale, leftover):
            os.utime(p, (1, 1))
        before = set(os.listdir(L.state))
        n = LI.reap(L.state)
        left = set(os.listdir(L.state))
        check(n == 6 and not any(x.startswith(slot) for x in left) and os.path.basename(fresh) in left
              and left == before - {os.path.basename(stale), os.path.basename(leftover)} - {x for x in before
                                                                                         if x.startswith(slot)},
              "a gone source's record, a base no record names and an old leftover are deleted; the live record and a "
              "base younger than an hour stay (%d deleted)" % n)
        LI.current(LI.TreeSource(model.EVENTS, M=model))
        check(LI.LAST.get("how") == "kept", "the live record still answers after the reap")


def t_a_tail_update_writes_only_the_recent_record():
    pairs = fixture()
    old = LI.RECENT_S
    LI.RECENT_S = 10 * 86400
    try:
        with Ledger() as L:
            write(L.base, pairs[:len(pairs) // 2])
            LI.current(LI.TreeSource(model.EVENTS, M=model))
            bases = {n: os.stat(os.path.join(L.state, n)).st_mtime_ns for n in os.listdir(L.state) if ".base." in n}
            append(L.base, pairs[len(pairs) // 2:])
            same("appended lines", "tail")
            after = {n: os.stat(os.path.join(L.state, n)).st_mtime_ns for n in os.listdir(L.state) if ".base." in n}
            check(len(bases) == 2 and after == bases, "a tail update leaves the base files as they were (%d)" % len(bases))
            LI.RECENT_S = 3600
            append(L.base, [("events/BENCH.jsonl", {"event": "note", "id": "RIMMANDRAKE_FIX_FIXTURE_THING_C",
                                                    "ts": _ts(1796000000 + 30 * 86400), "seat": "BENCH",
                                                    "text": "a month later"})])
            same("a line that moves the base", "tail")
            moved = {n for n in os.listdir(L.state) if ".base." in n}
            check(len(moved) == 4 and set(bases) < moved, "the moved base is written under a new name; the old base "
                  "stays for a reader of the old record (%d base files)" % len(moved))
            same("the moved base answers", "kept")
    finally:
        LI.RECENT_S = old


def t_a_reader_that_does_not_use_the_kept_state_says_why():
    """A rebuild from the whole ledger and a fall back to today's reader each print one line on stderr (the unit's
    journal) with the reason, once per process and reason: a live run's cost is read from its journal."""
    pairs = fixture()
    with Ledger() as L:
        write(L.base, pairs)
        LI.current(LI.TreeSource(model.EVENTS, M=model))
        p = os.path.join(L.base, "events/BENCH.jsonl")
        lines = open(p).readlines()
        err = io.StringIO()
        LI._SAID.clear()
        with redirect_stderr(err):
            with open(p, "w") as f:
                f.writelines(lines[:-5])
            same("a shortened file", "whole")
            same("then kept, which says nothing", "kept")
        said = err.getvalue()
        check("made again from the whole ledger" in said and "changed other than by an append" in said
              and said.count("\n") == 1, "a rebuild says so, with the file that changed (%s)" % said.strip()[:160])
        err = io.StringIO()
        with redirect_stderr(err):
            with open(p, "a") as f:
                f.write('{"event":"note","id":"RIMMANDRAKE_FIX_FIXTURE_THING_A","ts":"2026-12-01T00:00:00Z",'
                        '"seat":"BENCH","text":"no newline"}')
            same("a last line with no newline", "today")
        said = err.getvalue()
        check("not used" in said and "a line with no newline" in said,
              "a fall back to today's reader says so, with the reason (%s)" % said.strip()[:160])


def real_ledger(src, plant=False):
    """By hand: the equivalence on a frozen copy of a real clone's ledger, grown back in three steps from a cut of each
    file's last 0 to 6 hours (each file cut by itself, so the grown lines come back out of order, as they arrive: up to
    4.5 h late, 2026-12-11)."""
    srcd = os.path.join(src, "infrastructure", "state", "ledger")
    with Ledger() as L:
        shutil.rmtree(L.base)
        shutil.copytree(srcd, L.base)
        full = {}
        for f in model.ledger_files(L.head):
            with open(f, "rb") as fh:
                full[f] = fh.read()
        rnd = random.Random(3)
        newest = max(model.epoch(e.get("ts")) or 0 for e in model.read())
        for f, data in full.items():       # each file loses its tail of lines written in a random last 0 to 6 h
            lines = data.splitlines(keepends=True)
            cut = newest - rnd.uniform(0, 6 * 3600)
            k = len(lines)
            while k and (model.epoch(json.loads(lines[k - 1]).get("ts")) or 0) >= cut:
                k -= 1
            with open(f, "wb") as fh:
                fh.writelines(lines[:k])
        same("real ledger cut back", "whole")
        same("real ledger, unchanged", "kept")
        real = LI._fold_onto
        plant_exercised = False

        def wrong_fold(world, events, start, M, link=True):
            nonlocal plant_exercised
            if start and events:
                plant_exercised = True
            return real(world, events, 0, M, link)

        for step in range(3):
            grew = False
            for f, data in full.items():
                with open(f, "rb") as fh:
                    size = os.fstat(fh.fileno()).st_size
                rest = data[size:].splitlines(keepends=True)
                take = rest[:rnd.randint(0, len(rest))] if step < 2 else rest
                if take:
                    with open(f, "ab") as fh:
                        fh.writelines(take)
                    grew = True
            if plant and grew:
                LI._fold_onto = wrong_fold
            try:
                same("real ledger grown back, step %d" % (step + 1), "tail" if grew else "kept")
            finally:
                LI._fold_onto = real
        if plant:
            check(plant_exercised, "real ledger growth exercised the planted fold with a nonempty base and tail")


def t_real_ledger_growth_with_unchanged_steps():
    # One line can grow only one of the three steps. The other two must answer from the kept record.
    with Ledger() as L:
        write(L.base, [("events.jsonl", {
            "event": "file", "id": "RIMMANDRAKE_FIX_FIXTURE_THING_A", "ts": _ts(1796000000),
            "seat": "BENCH", "for": "BENCH", "title": "one filing", "kind": "fix",
        })])
        real_ledger(L.tmp)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--ledger", help="also compare on a frozen copy of this clone's ledger")
    ap.add_argument("--plant", action="store_true", help="plant a wrong fold in the real-ledger comparison: it must "
                    "go red")
    a = ap.parse_args(argv)
    for fn in (t_kept_answer_equals_todays_read_and_fold,
               t_a_planted_wrong_fold_is_seen,
               t_only_appends_are_tailed,
               t_kept_record_of_other_code_is_not_used,
               t_a_base_made_under_another_module_name_is_read,
               t_readers_never_wait,
               t_a_record_that_cannot_be_read_is_made_again,
               t_cannot_look_is_never_empty,
               t_share_is_opt_in,
               t_observer_without_fold,
               t_git_source_equals_read_ledger_origin,
               t_a_union_of_clones_equals_read_ledger,
               t_the_state_folder_is_reaped,
               t_a_tail_update_writes_only_the_recent_record,
               t_a_reader_that_does_not_use_the_kept_state_says_why,
               t_real_ledger_growth_with_unchanged_steps):
        print("--", fn.__name__[2:].replace("_", "-"))
        fn()
    if a.ledger:
        print("-- real ledger")
        real_ledger(a.ledger, a.plant)
    print("\n%s: %d failed" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
