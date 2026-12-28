#!/usr/bin/env python3
"""tick_scope.py: the Dispatch tick's shared reads.

Page: old-pipeline:design/specs/2026-12-11-dispatch-tick-reads/boundary.md. Item (direct line):
RIMMANDRAKE_DISPATCHER_TICK_READ_THE_HISTORY_ONCE_A_TICK_AND.

One Dispatch tick asked the ledger the same questions again and again: 8 whole scans of every shard, 5 parses and 5
folds of the whole ledger (Archmagi, 2026-12-11). Inside `with scope():` a reader asks `kept(key, sources, make)`:
the first call makes the value, and a later call in the same scope gets the same value while every source file still
has the size and modification time it had when the value was made. Outside a scope `kept` makes the value every time
and keeps nothing, so a long-lived reader (a page, a command line) behaves as before.

A value a reader is given is shared: the reader must not change it. The ledger's events and World are read-only to
the tick's readers.

`RM_TICK_SCOPE=off` turns the sharing off (each call makes its value): the A/B of the equivalence check.
"""
import contextlib
import os

_DEPTH = [0]
_KEPT = {}
_DIR = [None]


def enabled():
    return os.environ.get("RM_TICK_SCOPE", "").strip().lower() not in ("off", "0", "no")


@contextlib.contextmanager
def scope(kept_dir=None):
    """Share reads until the outermost scope ends; then let every kept value go. kept_dir: where values kept across
    ticks are stored (ledger_index.py), None to keep none across ticks."""
    _DEPTH[0] += 1
    prior = _DIR[0]
    if kept_dir:
        _DIR[0] = kept_dir
    try:
        yield
    finally:
        _DEPTH[0] -= 1
        _DIR[0] = prior
        if _DEPTH[0] == 0:
            _KEPT.clear()


def kept_dir():
    """-> the directory of values kept across ticks, or None (outside a scope, or a scope that keeps none)."""
    return _DIR[0] if active() else None


def active():
    return _DEPTH[0] > 0 and enabled()


def stamp(paths):
    """-> ((path, size, mtime_ns), ...) for these paths ('absent' for a missing one), or None when one cannot be
    stat'ed for another cause (a value made from it cannot be checked, so it is never kept)."""
    out = []
    for p in paths:
        try:
            s = os.stat(p)
        except FileNotFoundError:
            out.append((p, "absent"))
            continue
        except OSError:
            return None
        out.append((p, s.st_size, s.st_mtime_ns))
    return tuple(out)


def kept(key, sources, make):
    """-> make(), kept for the rest of the scope while `sources` (paths) keep their stamp. Outside a scope: make()."""
    if not active():
        return make()
    st = stamp(sources)
    got = _KEPT.get(key)
    if got is not None and st is not None and got[0] == st:
        return got[1]
    v = make()
    if st is not None:
        _KEPT[key] = (st, v)
    return v


def get(key):
    """-> (stamp, value) kept under key in this scope, or None."""
    return _KEPT.get(key) if active() else None


def across(name, path, make):
    """-> make(), kept across ticks in kept_dir()/<name>.pickle under `path` while the file keeps the size and
    modification time it had when the value was made (a savegame read again only when it changed). Outside a scope
    that keeps values, or when the file cannot be stat'ed, make() every time. A value make() raises for is not kept."""
    d = kept_dir()
    if not d:
        return make()
    try:
        s = os.stat(path)
    except OSError:
        return make()
    st = (s.st_size, s.st_mtime_ns)
    store = os.path.join(d, "%s.pickle" % name)
    import pickle
    try:
        with open(store, "rb") as f:
            got = pickle.load(f)
        got = got if isinstance(got, dict) else {}
    except Exception:       # noqa: BLE001  a kept record that cannot be read is made again, never trusted
        got = {}
    hit = got.get(path)
    if isinstance(hit, tuple) and len(hit) == 2 and hit[0] == st:
        return hit[1]
    v = make()
    got[path] = (st, v)
    try:
        os.makedirs(d, exist_ok=True)
        tmp = "%s.%d.tmp" % (store, os.getpid())
        with open(tmp, "wb") as f:
            pickle.dump(got, f, protocol=pickle.HIGHEST_PROTOCOL)
        os.replace(tmp, store)
    except OSError:     # not kept: made again next tick
        pass
    return v


def forget(kind):
    """Let go every value kept under a key whose first part is `kind` (the ledger's events once only its World is
    read)."""
    for k in [k for k in _KEPT if k[0] == kind]:
        del _KEPT[k]


def put(key, st, value):
    if active() and st is not None:
        _KEPT[key] = (st, value)
