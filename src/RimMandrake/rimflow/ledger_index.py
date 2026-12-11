#!/usr/bin/env python3
"""ledger_index.py: the ledger's shards read once, for the questions the Dispatch tick asks of them.

Page: design/specs/2026-12-11-dispatch-tick-reads/boundary.md. Item (direct line):
RIMMANDRAKE_DISPATCHER_TICK_READ_THE_HISTORY_ONCE_A_TICK_AND.

maturation.py's ledger questions (ledger_ended, ledger_items_caused_by, ledger_needs, ledger_homes, ledger_caused_by,
ledger_live_endings, ledger_waits, ledger_titles, ledger_implemented, _ledger_visit_causes) each scanned every shard;
one tick made 8 whole scans (Archmagi, 2026-12-11). Inside a tick scope (tick_scope.py) they read `index(root)`
instead: each file of the ledger parsed once, kept as its SLIM events (only the events and the fields those questions
read, in file order), the set of ids it names, and the items it files.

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

FORMAT = 3      # a change to what a record holds raises this: a record of another format is made again
MARKS = ("LEFT OPEN:", "TESTPILOT_SAT")
VERBS = frozenset(("close", "drop", "supersede", "live", "verify", "implemented", "file", "spawn", "needs", "home",
                   "wait", "unwait"))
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
FIELDS = {"live": ("result",), "implemented": ("sha", "needs"), "file": ("caused_by", "needs"),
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
