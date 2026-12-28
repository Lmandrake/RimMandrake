#!/usr/bin/env python3
"""ledger_index.py: the ledger's shards read once, for the questions the Dispatch tick asks of them.

Page: old-pipeline:design/specs/2026-12-11-dispatch-tick-reads/boundary.md. Item (direct line):
RIMMANDRAKE_DISPATCHER_TICK_READ_THE_HISTORY_ONCE_A_TICK_AND.

maturation.py's ledger questions (ledger_ended, ledger_items_caused_by, ledger_needs, ledger_homes, ledger_caused_by,
ledger_live_endings, ledger_waits, ledger_titles, ledger_implemented, ledger_hand_runs, _ledger_visit_causes) each
scanned every shard; one tick made 8 whole scans (Archmagi, 2026-12-11). Inside a tick scope (tick_scope.py) they read
`index(root)` instead: each file of the ledger parsed once, kept as its SLIM events (only the events and the fields
those questions read, in file order), the set of ids it names, and the items it files.

Kept across ticks (tick_scope.kept_dir(), one file per clone): each file's record carries what it was made from, its
size, modification time, the offset of its last complete line and a hash of all the bytes read. A file with
the same size and time is not read again; a file that grew and whose old bytes hash the same has only its new tail
parsed (the ledger is append-only); any other file is parsed whole. A record that cannot be read is made again.

Outside a scope nothing here runs: the line scans in maturation.py stay the answer, and the equivalence test
(selftest_tick_reads.py) compares the two.
"""
import hashlib
import io
import json
import os
import pickle
import re

import tick_scope as TS

FORMAT = 4      # a change to what a record holds raises this: a record of another format is made again
MARKS = ("LEFT OPEN:", "TESTPILOT_SAT")
VERBS = frozenset(("close", "drop", "supersede", "live", "verify", "implemented", "file", "spawn", "needs", "home",
                   "wait", "unwait", "bridge"))
_ANY_ID_RE = re.compile(r'"id"\s*:\s*"([^"\\]*)"')


def ledger_dir(root):
    return os.path.join(root, "infrastructure", "state", "ledger", "events")


def head_path(root):
    return os.path.join(root, "infrastructure", "state", "ledger", "events.jsonl")


def shard_files(root):
    """-> the shards' paths in the order the scans read them (sorted names, .jsonl only), [] with no folder."""
    d = ledger_dir(root)
    if not os.path.isdir(d):
        return []
    return [os.path.join(d, f) for f in sorted(os.listdir(d)) if f.endswith(".jsonl")]


# the fields each verb's questions read, beyond event, id, ts and tsn (and a truthy title, which ledger_titles reads on
# any event); a field no question reads on that verb is not kept (41,068 kept events, 38 MB with every field, 2026-12-11)
FIELDS = {"live": ("result",), "verify": ("result",), "bridge": ("state", "role_unit"),
          "implemented": ("sha", "needs"), "file": ("caused_by", "needs"),
          "spawn": ("name", "caused_by", "needs"), "needs": ("to",), "home": ("home",), "wait": ("until", "reason"),
          "unwait": ("until", "reason"), "note": ("text", "role_unit")}
BASE = ("event", "id", "ts", "tsn")


def _slim(e):
    """-> the fields of event e the questions read, or None when no question reads e."""
    verb = e.get("event")
    text = e.get("text") if verb == "note" else None
    marked = isinstance(text, str) and text.startswith(MARKS)
    if verb not in VERBS and not marked and not e.get("title"):
        return None
    out = {k: e[k] for k in BASE if k in e}
    if e.get("title"):
        out["title"] = e["title"]
    for k in FIELDS.get(verb, ()) if (verb != "note" or marked) else ():
        if k in e:
            out[k] = e[k]
    return out


def known_item_line(line):
    """Match the file and spawn lines selected by the legacy known-items scan."""
    squeezed = line.replace(" ", "")
    return '"event":"file"' in squeezed or '"event":"spawn"' in squeezed


def _parse(data, head, base=0):
    """-> part {"slim": [(n, event)], "first": {id: n}, "known": set, "head_ids": set} of these bytes, read as open()
    reads text (utf-8, universal newlines; a bad byte raises UnicodeDecodeError, as the scans do). n is the line's
    ordinal in its file (from base); "first" is the first line naming each id."""
    slim, first, known, head_ids = [], {}, set(), set()
    n = base - 1
    for n, ln in enumerate(io.TextIOWrapper(io.BytesIO(data), encoding="utf-8"), base):
        if head:
            head_ids.update(_ANY_ID_RE.findall(ln))
        try:
            e = json.loads(ln)
        except ValueError:
            continue
        if not isinstance(e, dict):
            continue
        i = e.get("id")
        if i is not None and i not in first:
            first[i] = n
        if e.get("event") == "file" and e.get("id") and known_item_line(ln):
            known.add(e["id"])
        elif e.get("event") == "spawn" and e.get("name") and known_item_line(ln):
            known.add(e["name"])
        s = _slim(e)
        if s is not None:
            slim.append((n, s))
    return {"slim": slim, "first": first, "known": known, "head_ids": head_ids, "lines": n + 1 - base}


def _join(a, b):
    first = dict(b["first"])
    first.update(a["first"])       # a comes first in the file: its first line of an id stands
    return {"slim": a["slim"] + b["slim"], "first": first, "known": a["known"] | b["known"],
            "head_ids": a["head_ids"] | b["head_ids"], "lines": a["lines"] + b["lines"]}


def _digest(data):
    return hashlib.blake2b(data, digest_size=16).hexdigest()


def _record(path, old, head):
    """-> (record, how): the file's record, made from `old` where its source shows only an append. how: "kept",
    "tail" or "whole". Raises OSError / UnicodeDecodeError as reading the file would."""
    st = os.stat(path)
    if old and old.get("format") == FORMAT and old.get("size") == st.st_size and old.get("mtime_ns") == st.st_mtime_ns:
        return old, "kept"
    with open(path, "rb") as f:
        data = f.read()
    upto = data.rfind(b"\n") + 1
    if old and old.get("format") == FORMAT and len(data) > old["size"] and old["upto"] <= upto and \
            _digest(data[:old["size"]]) == old.get("hash"):
        done = _join(old["done"], _parse(data[old["upto"]:upto], head, old["done"]["lines"]))
        how = "tail"
    else:
        done = _parse(data[:upto], head)
        how = "whole"
    rec = {"format": FORMAT, "size": len(data), "mtime_ns": st.st_mtime_ns, "upto": upto, "hash": _digest(data),
           "done": done, "rest": _parse(data[upto:], head, done["lines"])}
    if len(data) != st.st_size:     # the file moved while it was read: its time is not the one read, never kept
        rec["mtime_ns"] = None
    return rec, how


class Index:
    """The parsed ledger of one clone: `shards` [(path, part)] in scan order, `head` part (or None)."""

    def __init__(self, shards, head, hows):
        self.shards, self.head, self.hows = shards, head, hows

    def events(self):
        """The slim events of every shard, in the order the scans read them."""
        for _, part in self.shards:
            for _, e in part["slim"]:
                yield e

    def placed(self):
        """(shard number, line number, slim event) of every shard, in scan order."""
        for k, (_, part) in enumerate(self.shards):
            for n, e in part["slim"]:
                yield k, n, e

    def first(self, i):
        """-> (shard number, line number) of the first shard line that names id i, or None."""
        for k, (_, part) in enumerate(self.shards):
            if i in part["first"]:
                return k, part["first"][i]
        return None

    def known(self):
        """Every id filed (file) or spawned (spawn, its name) in the head file or a shard."""
        out = set(self.head["known"]) if self.head else set()
        for _, part in self.shards:
            out |= part["known"]
        return out


def _store_path(root):
    d = TS.kept_dir()
    if not d:
        return None
    return os.path.join(d, "ledger_index-%s.pickle" % hashlib.blake2b(os.path.abspath(root).encode(), digest_size=8)
                        .hexdigest())


def _load(path):
    """-> {path: record} kept from an earlier tick, {} when there is none or it cannot be read (made again)."""
    if not path:
        return {}
    try:
        with open(path, "rb") as f:
            got = pickle.load(f)
        return got if isinstance(got, dict) and got.get("format") == FORMAT else {}
    except Exception:       # noqa: BLE001  a record that cannot be read is made again, never trusted
        return {}


def _save(path, store):
    if not path:
        return
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = "%s.%d.tmp" % (path, os.getpid())
        with open(tmp, "wb") as f:
            pickle.dump(store, f, protocol=pickle.HIGHEST_PROTOCOL)
        os.replace(tmp, path)
    except OSError:     # not kept: the next tick parses again, nothing is lost
        pass


def build(root):
    """-> Index of root's ledger, made from the kept records where their sources show only appends."""
    path = _store_path(root)
    old = _load(path).get("files") or {}
    files, hows, shards = {}, {}, []
    for p in shard_files(root):
        rec, how = _record(p, old.get(p), False)
        files[p], hows[p] = rec, how
        shards.append((p, _join(rec["done"], rec["rest"])))
    head = None
    hp = head_path(root)
    if os.path.isfile(hp):
        rec, how = _record(hp, old.get(hp), True)
        files[hp], hows[hp] = rec, how
        head = _join(rec["done"], rec["rest"])
    if any(h != "kept" for h in hows.values()) or set(old) != set(files):
        _save(path, {"format": FORMAT, "files": {p: r for p, r in files.items() if r.get("mtime_ns") is not None}})
    return Index(shards, head, hows)


def index(root):
    """-> the Index of root's ledger, made once in a tick scope while no ledger file changes."""
    srcs = shard_files(root) + [head_path(root)]
    return TS.kept(("ledger_index", os.path.abspath(root)), srcs, lambda: build(root))


# ---- The current state of the ledger, kept for every reader on the machine -----------------------------------------
#
# Page: design/specs/2026-12-12-ledger-current-state/boundary.md. Item (direct line):
# RIMMANDRAKE_SHARED_CURRENT_STATE_INDEX_OF_THE_LEDGER_GET_IT.
#
# One whole read of the ledger is 1.4 to 1.7 s and its fold 1.3 to 2.6 s; the timers and hooks of one machine did
# both hundreds of times a day, each for itself. `current(source)` gives the ledger's events (model.read's order) and
# its World (model.replay's fold) from one kept record per source in state_dir(), shared by every process:
#   - the World is kept as the fold of a settled BASE (every event before the last RECENT_S of the ledger's time) and
#     the RECENT events after it; a reader loads the base and folds the recent events onto it. New lines that sort
#     inside the recent window (25 to 50% of the ledger's batches arrive out of order, by up to 4.5 h: 2026-12-11)
#     are merged into it; a line that sorts before the base makes the record again from the whole ledger;
#   - the events are kept whole, in canonical order;
#   - each file of the source is checked by a cheap id (size and modification time, or a git blob id); a file whose
#     id moved is read, and only its new lines are parsed when its old bytes hash the same; any other change, a line
#     that does not parse, or a file that does not end in a newline is read whole by today's reader.
# Readers never lock and never wait: a record is replaced whole (os.replace), and only the process that gets the
# writer's lock without waiting writes one. A record made by other code (CODE) is never used.

STATE_FORMAT = 1
RECENT_S = 24 * 3600    # the recent window, in the ledger's own time. Not a limit: a late line older than the base
#                         costs one whole read and fold. Measured: the latest line seen behind the newest was 4.5 h
#                         (780 ledger commits of origin/main, 2026-12-11); 24 h is over 5 times that.
FOLD_CODE = ("model.py", "conductor_acts.py", "game_names.py", "ledger_landing.py", "ledger_index.py",
             "tick_scope.py", "../Utils/bridge_holder.py", "../Utils/rmpaths.py")     # the modules the fold runs (selftest: fold-code-is-named)
_SHARE = [False]
LAST = {}           # the newest answer's {"how", "note", "source"}: what an instrument or a test reads
_SAID = set()
_HERE = os.path.dirname(os.path.abspath(__file__))


def share(on=True):
    """From now on in this process, model.read() / model.read_clone() of a clone's ledger and model.replay() of those
    events are answered from the kept current state (a program opts in at its start)."""
    _SHARE[0] = bool(on)


def sharing():
    return _SHARE[0] and os.environ.get("RM_LEDGER_STATE", "").strip().lower() not in ("off", "0", "no")


def state_dir():
    return os.environ.get("RM_LEDGER_STATE_DIR") or os.path.join(os.path.expanduser("~"), ".local", "state",
                                                                 "rimmandrake", "ledger_state")


def _model(M=None):
    """-> the model module the caller uses (`model` or `rimflow.model`: one process may know it by either name)."""
    if M is not None:
        return M
    import sys
    return sys.modules.get("model") or sys.modules.get("rimflow.model") or __import__("model")


def _code():
    h = hashlib.blake2b(digest_size=16)
    h.update(b"%d" % STATE_FORMAT)
    for name in FOLD_CODE:
        try:
            with open(os.path.join(_HERE, name), "rb") as f:
                h.update(f.read())
        except OSError:
            h.update(b"absent:" + name.encode())
    return h.hexdigest()


class Fallback(Exception):
    """The kept state cannot answer this read: today's reader answers it."""


class TreeSource(object):
    """The ledger files of a working tree, as model.ledger_files(head) lists them. mode "strict" parses as
    model._read_one (a bad line is today's reader's error); "lenient" as ops_ledger.read_jsonl_tail (bad lines are
    skipped)."""

    def __init__(self, head=None, mode="strict", M=None):
        self.M = model = _model(M)
        self.head = os.path.abspath(head or model.EVENTS)
        self.mode = mode
        self.base = os.path.dirname(self.head)

    def key(self):
        return "tree|%s|%s" % (self.mode, self.head)

    def alive(self):
        return os.path.isdir(self.base)

    def listing(self):
        """-> {name: cheap id}; raises OSError when a file cannot be stat'ed."""
        model = self.M
        out = {}
        for p in model.ledger_files(self.head):
            st = os.stat(p)
            out[os.path.relpath(p, self.base)] = ("st", st.st_size, st.st_mtime_ns)
        return out

    def data(self, name):
        with open(os.path.join(self.base, name), "rb") as f:
            return f.read()

    def fill(self, names, cache):
        for n in names:
            if n not in cache:
                cache[n] = self.data(n)

    def today(self):
        """-> today's answer, read by today's reader."""
        model = self.M
        if self.mode == "strict":
            events = []
            for f in model.ledger_files(self.head):
                events.extend(model._read_one(f))
            return model.canonical_order(events)
        import ops_ledger
        from pathlib import Path
        files = [Path(f) for f in model.ledger_files(self.head)]
        return model.canonical_order(model.from_disk(e) for f in files
                                     for e in ops_ledger.read_jsonl_tail(f, 1 << 40, strict=True, allow_missing=False))


class GitSource(object):
    """The ledger files of one ref of a clone's git (ops_ledger.read_ledger(origin=root) reads refs/remotes/origin/main
    of it), parsed as that reader parses them (lenient)."""
    LEDGER = "infrastructure/state/ledger"
    GIT_S = 60      # danger: a git that hangs on a lock holds the reader's whole pass; the slowest ls-tree / cat-file
    #                 of the ledger measured 0.6 s (SteveDesktop, 2026-12-11), so 60 s is over 10 times that

    def __init__(self, root, ref="refs/remotes/origin/main", M=None):
        self.M = _model(M)
        self.root, self.ref, self.mode = os.path.abspath(str(root)), ref, "lenient"
        self._blobs = None

    def key(self):
        return "git|%s|%s" % (self.root, self.ref)

    def alive(self):
        return os.path.isdir(os.path.join(self.root, ".git"))

    def _git(self, args, data=None):
        import subprocess
        r = subprocess.run(["git", "--git-dir", os.path.join(self.root, ".git")] + args, input=data,
                           capture_output=True, timeout=self.GIT_S, env=dict(os.environ, GIT_NO_LAZY_FETCH="1"))
        if r.returncode:
            raise OSError("git %s: %s" % (args[0], r.stderr.decode(errors="replace").strip()))
        return r.stdout

    def listing(self):
        out = {}
        for ln in self._git(["ls-tree", "-r", self.ref, self.LEDGER + "/"]).decode().splitlines():
            meta, _, path = ln.partition("\t")
            parts = meta.split()
            rel = path[len(self.LEDGER) + 1:]
            if rel == "events.jsonl" or (rel.startswith("events/") and rel.count("/") == 1 and rel.endswith(".jsonl")):
                if parts[1] != "blob":
                    raise OSError("%s is not a regular file" % path)
                out[rel] = ("git", parts[2])
        if not out:
            raise OSError("%s %s: no ledger history or shards" % (self.root, self.ref))
        self._blobs = out
        return out

    def data(self, name):
        cache = {}
        self.fill([name], cache)
        return cache[name]

    def fill(self, names, cache):
        """Read every named blob not in cache with one `git cat-file --batch`."""
        names = [n for n in names if n not in cache]
        if not names:
            return
        blobs = self._blobs or self.listing()
        raw = self._git(["cat-file", "--batch"], "".join(blobs[n][1] + "\n" for n in names).encode())
        at = 0
        for n in names:
            nl = raw.index(b"\n", at)
            head = raw[at:nl].split()
            if len(head) != 3:
                raise OSError("git cat-file: %s" % raw[at:nl].decode(errors="replace"))
            size = int(head[2])
            cache[n] = raw[nl + 1:nl + 1 + size]
            at = nl + 1 + size + 1

    def today(self):
        import ops_ledger
        from pathlib import Path
        return ops_ledger.read_ledger_whole(origin=Path(self.root))


def _events_of(data, mode, model):
    """-> the events of these whole lines, as the source's reader parses them; raises Fallback where that reader would
    do anything but parse every line (a bad line, bytes that do not decode, a last line with no newline)."""
    if data and not data.endswith(b"\n"):
        raise Fallback("a line with no newline")
    out = []
    if mode == "strict":
        try:
            lines = io.TextIOWrapper(io.BytesIO(data), encoding="utf-8").readlines()
        except UnicodeDecodeError:
            raise Fallback("bytes that are not utf-8")
        for line in lines:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(model.from_disk(model._interned(json.loads(line))))
            except ValueError:
                raise Fallback("a line that is not JSON")
        return out
    for line in data.decode("utf-8", "replace").splitlines():      # ops_ledger._parse_jsonl
        try:
            e = json.loads(line)
        except ValueError:
            if line.strip():
                raise Fallback("a line that is not JSON")
            continue
        out.append(model.from_disk(e))
    return out


MODEL_NAMES = ("model", "rimflow.model", "rimflow_model_ro")     # the names a process loads model.py under


def _key(ev, model):
    return model._order_key(ev, model.event_key(ev))


def _loads(data, model):
    """-> a kept World, its classes taken from the caller's model module whichever name made it (model, rimflow.model,
    role_launch's rimflow_model_ro)."""
    class _U(pickle.Unpickler):
        def find_class(self, mod, name):
            if mod in MODEL_NAMES or mod == model.__name__:
                return getattr(model, name)
            return pickle.Unpickler.find_class(self, mod, name)
    return _U(io.BytesIO(data)).load()


def _slot(source):
    return hashlib.blake2b(source.key().encode(), digest_size=10).hexdigest()


def _load_rec(path):
    try:
        with open(path, "rb") as f:
            rec = pickle.load(f)
    except FileNotFoundError:
        return None
    except Exception:       # noqa: BLE001  a record that cannot be read is made again, never trusted
        return None
    return rec if isinstance(rec, dict) and rec.get("format") == STATE_FORMAT else None


class Current(object):
    """One answer: `events` (canonical order) and `world`, each None when not asked; `how` (kept | tail | whole |
    today), `note` (why today's reader answered, or None), `listing` (the source's files it describes)."""

    def __init__(self, events, world, how, note, listing):
        self.events, self.world, self.how, self.note, self.listing = events, world, how, note, listing


class KeptEvents(list):
    """The events of a kept answer, tagged with the source and files they describe, so model.replay of them is
    answered from the same kept state."""
    __slots__ = ("source", "listing", "original_count")


def _delta(rec, listing, source, cache):
    """-> the new events since `rec` (canonical order), or raises Fallback when the files changed other than by appends.
    `cache` {name: bytes} holds what this answer already read."""
    files = rec["files"]
    new = []
    if set(files) - set(listing):
        raise Fallback("a ledger file went away")
    source.fill([n for n, cid in listing.items() if n not in files or files[n]["id"] != cid], cache)
    for name, cid in listing.items():
        old = files.get(name)
        if old is not None and old["id"] == cid:
            continue
        data = cache[name]
        if old is None:
            new.extend(_events_of(data, source.mode, source.M))
            continue
        if len(data) < old["size"] or _digest(data[:old["size"]]) != old["hash"]:
            raise Fallback("%s changed other than by an append" % name)
        new.extend(_events_of(data[old["size"]:], source.mode, source.M))
    return source.M.canonical_order(new)


def _files_of(listing, source, cache, old=None):
    """-> {name: {id, size, hash}} of the source's files; a file whose id is the one `old` holds keeps its record."""
    old = old or {}
    keep = {n: old[n] for n, cid in listing.items() if n in old and old[n]["id"] == cid}
    source.fill([n for n in listing if n not in keep], cache)
    out = {}
    for name, cid in listing.items():
        out[name] = keep.get(name) or {"id": cid, "size": len(cache[name]), "hash": _digest(cache[name])}
    return out


def _whole(listing, source, cache):
    events = []
    source.fill(list(listing), cache)
    for name in listing:
        events.extend(_events_of(cache[name], source.mode, source.M))
    return source.M.canonical_order(events)


def _base_at(events, model):
    """-> the count of events before the recent window: those older than RECENT_S before the newest event's time."""
    newest = None
    for ev in reversed(events):
        newest = model.epoch(ev.get("ts"))
        if newest is not None:
            break
    if newest is None:
        return 0
    cut = newest - RECENT_S
    lo, hi = 0, len(events)
    while lo < hi:      # canonical order sorts on ts first: the first event at or after the cut
        mid = (lo + hi) // 2
        t = model.epoch(events[mid].get("ts"))
        if t is not None and t < cut:
            lo = mid + 1
        else:
            hi = mid
    return lo


def _write(path, rec):
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with open(tmp, "wb") as f:
        pickle.dump(rec, f, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(tmp, path)


class _Writer(object):
    """The writer's lock of one slot, taken without waiting: None when another process holds it (that one writes)."""

    def __init__(self, d, slot):
        self.path = os.path.join(d, slot + ".lock")
        self.fd = None

    def __enter__(self):
        import fcntl
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            self.fd = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o644)
            fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return self
        except OSError as e:
            if self.fd is not None:
                os.close(self.fd)
                self.fd = None
            if not isinstance(e, BlockingIOError):      # busy is another writer at work; anything else is said
                _say("the state folder cannot be written: %s: %s" % (type(e).__name__, e))
            return None

    def __exit__(self, *a):
        if self.fd is not None:
            os.close(self.fd)       # closing lets the lock go


def _rebuilt(source, why):
    """A reader whose kept record could not answer says so once per process and reason (stderr, the unit's journal)."""
    what = "rebuilt|%s|%s" % (source.key(), why)
    if what not in _SAID:
        _SAID.add(what)
        import sys
        sys.stderr.write("ledger_index: the kept ledger state of %s was made again from the whole ledger (%s)\n"
                         % (source.key(), why))


def _say(what):
    """A reader that cannot use the kept state says so once per process (stderr, the unit's journal)."""
    if what not in _SAID:
        _SAID.add(what)
        import sys
        sys.stderr.write("ledger_index: the kept ledger state is not used (%s); the ledger was read whole\n" % what)


def reap(d=None, keep_s=7 * 86400):
    """Delete the records of sources that are gone (a run clone removed) or that nobody asked for in keep_s (each answer
    touches its source's .src file), every base that no recent record names any more, and writers' leftovers; a file
    younger than an hour is left (a reader may be loading it). Danger it guards: a record is about 80 MB, and run clones
    come and go (36 on Archmagi, 2026-12-11): with no reap the folder grows with every clone ever read, and with every
    base the record moves past."""
    import time
    d = d or state_dir()
    try:
        names = os.listdir(d)
    except OSError:
        return 0
    now, gone = time.time(), 0
    slots = {}
    for n in names:
        slots.setdefault(n.split(".", 1)[0], []).append(n)

    def old(n, age):
        try:
            return now - os.stat(os.path.join(d, n)).st_mtime > age
        except OSError:
            return False

    def rm(n):
        try:
            os.remove(os.path.join(d, n))
            return 1
        except OSError:
            return 0
    for slot, files in slots.items():
        src = slot + ".src"
        alive = False
        if src in files:
            try:
                with open(os.path.join(d, src)) as f:
                    kind, _, where = f.read().strip().partition("|")
                where = where.split("|")[-1] if kind == "tree" else where.split("|")[0]
                alive = os.path.isdir(os.path.dirname(where)) if kind == "tree" else os.path.isdir(where)
            except OSError:
                alive = False
            alive = alive and not old(src, keep_s)
        elif not all(old(n, 3600) for n in files):
            alive = True        # a writer is making it now
        if not alive:
            gone += sum(rm(n) for n in files)
            continue
        rec = _load_rec(os.path.join(d, slot + ".recent.pickle"))
        named = rec.get("gen") if rec else None
        for n in files:
            stale_base = ".base." in n and n.split(".")[2] != named
            if (stale_base or n.endswith(".tmp")) and old(n, 3600):
                gone += rm(n)
    return gone


def current(source, events=True, world=True):
    """-> Current: the source's events and World as today's read and fold give them, from the kept state where it
    holds, else read whole (and kept for the next reader). Raises what today's reader raises."""
    try:
        return _current(source, events, world)
    except Fallback as e:
        note = str(e)
        _say(note)
    except (OSError, EOFError, ValueError, ImportError, pickle.PickleError, AttributeError, KeyError, TypeError,
            IndexError,
            __import__("subprocess").SubprocessError) as e:
        note = "%s: %s" % (type(e).__name__, e)
        _say(note)
    evs = source.today()
    w = source.M._replay_fresh(evs, False, None) if world else None
    LAST.clear()
    LAST.update(how="today", note=note, source=source.key())
    return Current(evs if events else None, w, "today", note, None)


def _base_path(d, slot, gen, part):
    return os.path.join(d, "%s.base.%s.%s.pickle" % (slot, gen, part))


def _load_base(d, slot, rec, part):
    """-> the kept base's events (a list) or World bytes that the recent record `rec` names; raises Fallback when the
    file is gone or is not that base."""
    got = _load_rec(_base_path(d, slot, rec["gen"], part))
    if not got or got.get("gen") != rec["gen"]:
        raise Fallback("the kept base is gone")
    return got["value"]


def _current(source, want_events, want_world):
    """The record of a source is a BASE (the events before the recent window, and their fold, as two files named by
    their generation, rewritten when the base moves, about once a day) and a RECENT record (the files' ids and hashes,
    the base's generation, and the events after the base), rewritten on each change. A reader reads the base parts it
    wants and the recent record; a tail update writes only the recent record."""
    model = source.M
    d = state_dir()
    slot = _slot(source)
    code = _code()
    listing = source.listing()
    cache = {}
    rec = _load_rec(os.path.join(d, slot + ".recent.pickle"))
    why = None
    if rec and rec.get("code") != code:
        rec, why = None, "the fold code changed"
    how, write_recent, write_base = "whole", False, None
    events = world = None
    if rec:
        try:
            if {n: f["id"] for n, f in rec["files"].items()} == listing:
                recent, how = rec["recent"], "kept"
            else:
                new = _delta(rec, listing, source, cache)
                if new and rec["s"] and _key(new[0], model) <= rec["base_key"]:
                    raise Fallback("a new line sorts before the kept base")
                if not new:
                    recent = rec["recent"]
                elif not rec["recent"] or _key(new[0], model) > _key(rec["recent"][-1], model):
                    recent = rec["recent"] + new
                else:
                    recent = model.canonical_order(rec["recent"] + new)
                how, write_recent = "tail", True
            s = rec["s"]
            base_events = _load_base(d, slot, rec, "events") if want_events else None
            base_world = _load_base(d, slot, rec, "world") if want_world else None
            if write_recent:
                cut = _base_at(recent, model)
                if cut > len(recent) // 2:      # most of the recent part is older than the window: the base moves
                    if base_events is None:
                        base_events = _load_base(d, slot, rec, "events")
                    if base_world is None:
                        base_world = _load_base(d, slot, rec, "world")
                    w = _loads(base_world, model)
                    _fold_onto(w, recent[:cut], s, model, link=False)
                    base_events = base_events + recent[:cut]
                    base_world = pickle.dumps(w, protocol=pickle.HIGHEST_PROTOCOL)
                    s, recent = s + cut, recent[cut:]
                    write_base = (base_events, base_world)
            if want_events:
                events = base_events + recent
            if want_world:
                world = _loads(base_world, model)
                _fold_onto(world, recent, s, model)
        except Fallback as e:
            how, events, world, why = "whole", None, None, str(e)
    if how == "whole":
        if why:     # a kept record was there and could not answer: the cost of this run is a whole read
            _rebuilt(source, why)
        evs = _whole(listing, source, cache)
        s = _base_at(evs, model)
        w = model.World()
        _fold_onto(w, evs[:s], 0, model, link=False)
        base_world = pickle.dumps(w, protocol=pickle.HIGHEST_PROTOCOL)
        if want_world:
            _fold_onto(w, evs[s:], s, model)
            world = w
        events = evs if want_events else None
        base_events, recent = evs[:s], evs[s:]
        write_base, write_recent = (base_events, base_world), True
    if write_recent:
        if write_base:      # a new base gets a name of its own: a reader of the old recent record still finds the old base
            base_key, gen = (_key(base_events[-1], model) if s else None), os.urandom(8).hex()
        else:
            base_key, gen = rec["base_key"], rec["gen"]
        new_rec = {"format": STATE_FORMAT, "code": code, "gen": gen, "s": s, "base_key": base_key, "recent": recent,
                   "files": _files_of(listing, source, cache, rec["files"] if rec and how == "tail" else None)}
        with _Writer(d, slot) as wr:
            if wr is not None:
                with open(os.path.join(d, slot + ".src"), "w") as f:
                    f.write(source.key())
                if write_base:
                    _write(_base_path(d, slot, gen, "events"), {"format": STATE_FORMAT, "gen": gen,
                                                                "value": write_base[0]})
                    _write(_base_path(d, slot, gen, "world"), {"format": STATE_FORMAT, "gen": gen,
                                                               "value": write_base[1]})
                _write(os.path.join(d, slot + ".recent.pickle"), new_rec)
                reap(d)
    else:
        try:
            os.utime(os.path.join(d, slot + ".src"))      # asked for: not reaped as unused
        except OSError:
            pass
    if events is not None:
        events = KeptEvents(events)
        events.source, events.listing = source, listing
        events.original_count = len(events)
    LAST.clear()
    LAST.update(how=how, note=None, source=source.key())
    return Current(events, world, how, None, listing)


def _fold_onto(world, events, start, model, link=True):
    """Fold events onto world as model.replay folds them at their place `start` in the whole list."""
    before = len(model.OVERRIDE_NOTICES)
    try:
        model._fold(events, world, False, None, before, start)
    finally:
        del model.OVERRIDE_NOTICES[before:]
    if link:
        model.link_parent_homes(world)


def world_of(events):
    """-> the kept World of events a kept answer gave (KeptEvents), when the kept state still describes exactly those
    files; None otherwise (the caller folds them itself)."""
    src = getattr(events, "source", None)
    if src is None or len(events) != events.original_count:
        return None
    cur = current(src, events=False, world=True)
    if cur.listing != events.listing:
        return None
    return cur.world
