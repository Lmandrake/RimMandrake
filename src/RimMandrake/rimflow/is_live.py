#!/usr/bin/env python3
"""is_live.py: one test of "is this thing live?" for every reaper and cleaner (RIMMANDRAKE_CLEAN_ONE_LIVE_TEST_FOR_EVERY_REAPER;
page design/specs/2026-12-11-one-live-test/boundary.md).

A reaper decides whether a thing (a clone, a temp folder, a session dir, a run's leftovers) is still somebody's work from
three signals:

    owner item open   item_state(item, last, items_dir)   the item that named the thing: open, or closed/dropped
    process alive     process_state(pid, start)           the process that made or holds the thing
    last real work    upkeep(top)                         the paths that a read or a repack rewrites: not work

Each signal reads one of three answers: LIVE, NOT_LIVE, COULD_NOT_LOOK. COULD_NOT_LOOK is never NOT_LIVE: a reaper holds
what it could not look at. judge(*answers) folds the answers that a reaper has into one.

Callers: scratch_reap.py (ended_items, mention_blocks, Tree, the fixture sweep), selftest_own_dirs.py (alive),
detached_helper.py (_alive). Pure reads: it writes nothing and reads only /proc and the files it is given.
"""
import json
import os
import re
import stat
from pathlib import Path

LIVE = "LIVE"
NOT_LIVE = "NOT_LIVE"
COULD_NOT_LOOK = "COULD_NOT_LOOK"
GONE = "gone"           # proc_start's answer for no such pid (selftest_own_dirs writes it into markers)

# ---------------------------------------------------------------- owner item open

LIFECYCLE = re.compile(r'"event":\s*"(close|drop|supersede|claim|start|file|live|reclaim|reconcile|implemented|block|unblock)"')
ENDS = ("close", "drop", "supersede")


def lifecycle(lines) -> dict:
    """{item: (ts, event)} of each item's last lifecycle event in `lines` (ledger jsonl lines). A later live, claim or file
    reopens an item; a line that does not parse is skipped."""
    last: dict = {}
    for line in lines:
        m = LIFECYCLE.search(line)
        if not m:
            continue
        try:
            ev = json.loads(line)
            item, ts = str(ev["id"]), str(ev["ts"])
        except (ValueError, KeyError, TypeError):
            continue
        if item not in last or ts >= last[item][0]:
            last[item] = (ts, m.group(1))
    return last


def ended(last: dict) -> set:
    """The items of `last` (lifecycle()) whose last lifecycle event is a close, drop or supersede."""
    return {i for i, (_, e) in last.items() if e in ENDS}


def item_state(item: str, last: dict, items_dir=None) -> str:
    """LIVE: the item's prose is in items/ or its last lifecycle event opens it; NOT_LIVE: its prose is in items/closed/
    or its last lifecycle event is an end; COULD_NOT_LOOK: nothing names it, or the name is not an item id."""
    item = str(item or "")
    if not item or "/" in item:
        return COULD_NOT_LOOK
    if items_dir is not None:
        d = Path(items_dir)
        try:
            (d / f"{item}.md").stat()
        except FileNotFoundError:
            pass
        except OSError:
            return COULD_NOT_LOOK
        else:
            return LIVE
        try:
            closed = (d / "closed" / f"{item}.md").stat()
        except FileNotFoundError:
            pass
        except OSError:
            return COULD_NOT_LOOK
        else:
            if stat.S_ISREG(closed.st_mode):
                return NOT_LIVE
    if item in last:
        return NOT_LIVE if last[item][1] in ENDS else LIVE
    return COULD_NOT_LOOK


# ---------------------------------------------------------------- process alive

def _stat_fields(pid: int, proc_root: str):
    """-> the fields of /proc/<pid>/stat after the command name, GONE, or None (could not read)."""
    try:
        with open(os.path.join(proc_root, str(int(pid)), "stat"), "rb") as f:
            return f.read().rsplit(b")", 1)[1].split()
    except (FileNotFoundError, ProcessLookupError):
        return GONE
    except (OSError, IndexError, ValueError, OverflowError):
        return None


def proc_start(pid: int, proc_root: str = "/proc"):
    """Field 22 of /proc/<pid>/stat: the start time that tells a reused pid from the one recorded. GONE = no such process;
    None = it could not be read, which proves nothing."""
    if not os.path.isdir(proc_root):
        try:
            os.kill(int(pid), 0)
        except ProcessLookupError:
            return GONE
        except (OSError, ValueError, OverflowError):
            pass
        return None
    f = _stat_fields(pid, proc_root)
    if f is GONE or f is None:
        return f
    return f[19].decode("ascii", "replace") if len(f) > 19 else None


def proc_state_letter(pid: int, proc_root: str = "/proc") -> str:
    """The pid's /proc state letter, "gone" when /proc has no such pid, "unknown" when its stat cannot be read."""
    f = _stat_fields(pid, proc_root)
    if f is GONE:
        return "gone"
    if not f:
        return "unknown"
    return f[0].decode("ascii", "replace")


def process_state(pid, start=None, proc_root: str = "/proc") -> str:
    """NOT_LIVE when the process is provably gone: no such pid, a zombie (it holds no cwd and no file), or the pid now has
    another start time than `start` (reused). LIVE when it runs (with `start` matching, when given; a `start` of None or
    GONE asks only that the pid runs). COULD_NOT_LOOK when its stat cannot be read or the pid is not a number."""
    try:
        pid = int(pid)
    except (TypeError, ValueError, OverflowError):
        return COULD_NOT_LOOK
    if not os.path.isdir(proc_root):
        return NOT_LIVE if proc_start(pid, proc_root) == GONE else COULD_NOT_LOOK
    f = _stat_fields(pid, proc_root)
    if f is GONE:
        return NOT_LIVE
    if not f:
        return COULD_NOT_LOOK
    if f[0] == b"Z":
        return NOT_LIVE
    if start not in (None, GONE) and len(f) > 19 and f[19].decode("ascii", "replace") != str(start):
        return NOT_LIVE
    return LIVE


# ---------------------------------------------------------------- last real work

def upkeep(top) -> tuple:
    """-> (exact, under) for a clone at `top`: the paths whose stamps are not work in the clone. Reading a clone rewrites
    .git and .git/index (`git status`); upkeep of its object store rewrites .git/objects/** and .git/info/** (`git repack
    -a -d -l` of scratch_clone.py dedupe, hourly on SteveDesktop). A commit, fetch or edit still writes refs, logs or the
    work tree, which count. `exact` is a set of paths, `under` a tuple of prefixes ending in os.sep."""
    d = str(top)
    tops = (f"{d}/.git/objects", f"{d}/.git/info")
    return {f"{d}/.git", f"{d}/.git/index", *tops}, tuple(u + os.sep for u in tops)


# ---------------------------------------------------------------- the fold

def judge(*answers) -> str:
    """LIVE when any signal reads LIVE; else COULD_NOT_LOOK when any could not look (or no signal was read); else
    NOT_LIVE."""
    if LIVE in answers:
        return LIVE
    if not answers or COULD_NOT_LOOK in answers or any(a not in (LIVE, NOT_LIVE, COULD_NOT_LOOK) for a in answers):
        return COULD_NOT_LOOK
    return NOT_LIVE
