#!/usr/bin/env python3
"""held_idle.py: which run holds a game of this machine and does no bridge work with it. Reads only; ends no hold.

WHY. Over 2026-12-10 to 2026-12-13 run holds were idle 40.4 h, 21.9 h of it in silent stretches of 10 min or more while a
run kept its game through an offline repair, a tip check or a fresh read (design/specs/2026-12-13-held-game-use/
measurement.md; owner, 2026-12-13: "We should make more efficient use of the game, not just kludge it by giving
everyone their own game."). Page: design/specs/2026-12-13-held-game-use/boundary.md.

For each held game: the silence is the minutes since the newest bridge call to that game (the status poll not counted),
or since the take when no call came after it, read from this machine's bridge call journal
(`<data root>/scratch/bridge_calls.jsonl` and `.1`). Two readings from the page decide it (two_readings.decide): WORKING,
IDLE or UNDECIDED. A lane job or a deploy reads JOB, a live judge look JUDGE LOOK, his OWNER hold HIS: never IDLE.

    python3 src/RimMandrake/rimflow/held_idle.py read [--json]   exit 0 nothing idle, 1 an IDLE hold,
                                                                  2 a held game could not be looked at
"""
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# The two readings (measurement.md, hold_detail.json): the twelve holds whose bridge work was 70% or more of their held
# time had a longest silence of 2 to 27 min, median 9.5; the four repair holds the page names, 36, 40, 61 and 113 min.
WORKS_MIN = 10
IDLE_MIN = 36
STATUS_TOOLS = frozenset({"rimbridge/get_bridge_status"})   # the status poll: the page's work minutes leave it out
CHUNK = 1 << 20        # budget: danger=none, a read size for the two bounded journal files
# How far back in time a row may sit after a newer row in the journal (writers stamp a call, then append it). Measured
# 2026-12-13: worst 0.1 s over 102,762 call rows on SteveDesktop and Archmagi (both files on each). The backward scan
# stops once no older row can change the answer by more than this. Danger: a whole-file read cost 6.2 s per reading
# (0.19 s with the stop). Past it a call written out of order is missed and the hold reads more silent than it is.
DISORDER_S = 60
LOOK = "the hold's run record and its last commits (`python3 src/RimMandrake/rimflow/detached_helper.py status`)"
JOB_PURPOSE = re.compile(r"^\s*(?:testq\b|deploy\b)", re.I)


def default_journals():
    """-> this machine's bridge call journal and its rotated copy (rimbridge_client.EVIDENCE_LOG, seen from WSL)."""
    import rmpaths
    p = rmpaths.rm_str("scratch", "bridge_calls.jsonl")
    return [p, p + ".1"]


def _epoch(row):
    t = row.get("sent_after")
    if isinstance(t, (int, float)) and not isinstance(t, bool):
        return float(t)
    try:
        import calendar
        return float(calendar.timegm(time.strptime(str(row.get("t")), "%Y-%m-%dT%H:%M:%SZ")))
    except (TypeError, ValueError):
        return None


def _letter(endpoint):
    import game_instance
    m = re.search(r":(\d+)$", str(endpoint or ""))
    i = int(m.group(1)) - game_instance.BASE_PORT if m else -1
    return chr(ord("a") + i) if 0 <= i < 26 else None


def _rows_backward(path):
    """Yield the lines of `path` from the last to the first, reading CHUNK at a time."""
    with open(path, "rb") as f:
        f.seek(0, os.SEEK_END)
        end = f.tell()
        rest = b""
        while end > 0:
            n = min(CHUNK, end)
            end -= n
            f.seek(end)
            buf = f.read(n) + rest
            parts = buf.split(b"\n")
            rest = parts[0]
            for ln in reversed(parts[1:]):
                if ln.strip():
                    yield ln
        if rest.strip():
            yield rest


def last_calls(paths, want, since):
    """-> ({letter: epoch of its newest counted call since `since`}, cause or None).
    Writers timestamp each call before appending it, so file order is timestamp order only within DISORDER_S: the scan
    keeps the newest time per game and stops at a row older than `since`, or older than every game's found call, by
    more than DISORDER_S. cause: no journal could be read at all."""
    found, read_any, causes = {}, False, []
    for p in paths:
        try:
            rows = _rows_backward(p)
            for ln in rows:
                read_any = True
                try:
                    row = json.loads(ln)
                except ValueError:
                    continue
                if not isinstance(row, dict) or row.get("ev") != "start":
                    continue
                t = _epoch(row)
                if t is not None and (t < since - DISORDER_S or (set(want) <= set(found) and found
                                                                and t + DISORDER_S < min(found.values()))):
                    return found, None
                if t is None or t < since or row.get("tool") in STATUS_TOOLS:
                    continue
                g = _letter(row.get("endpoint"))
                if g in want and (g not in found or t > found[g]):
                    found[g] = t
            read_any = True
        except FileNotFoundError:
            causes.append("no journal at %s" % p)
        except OSError as e:
            causes.append("%s: %s" % (p, e))
    return found, (None if read_any else "the bridge call journal could not be read (%s)" % "; ".join(causes))


def _acquired(q):
    try:
        import calendar
        return float(calendar.timegm(time.strptime(str(q.get("since")), "%Y-%m-%dT%H:%M:%SZ")))
    except (TypeError, ValueError):
        return None


def _kind(q, look):
    if q.get("owner_hold") or q.get("seat") == "OWNER":
        return "HIS"
    if q.get("seat") == "RUNNER" or JOB_PURPOSE.match(q.get("purpose") or ""):
        return "JOB"
    if look:
        return "JUDGE LOOK"
    return None


def reading(rows=None, journals=None, now=None, look=None):
    """-> one dict per held game of this machine: game, name, state (WORKING, IDLE, UNDECIDED, JOB, JUDGE LOOK, HIS or
    COULD NOT LOOK), silent_min (None when not measured), line. A free game has none. Reads only."""
    import driver_lock
    import game_lock as GL
    import game_names
    import two_readings as TR
    now = time.time() if now is None else now
    rows = GL.query_all(pipe=False) if rows is None else rows
    look = look or driver_lock.look_reading
    out, timed = [], []
    for q in rows:
        g, name = q.get("game"), game_names.show(q.get("game"))
        if q.get("state") == "UNKNOWN":
            out.append({"game": g, "name": name, "state": "COULD NOT LOOK", "silent_min": None,
                        "line": "%s: COULD NOT LOOK: %s" % (name, q.get("cause"))})
            continue
        if not q.get("seat") or not q.get("alive", q.get("state") == "HELD") and q.get("seat") != "OWNER":
            continue                                   # free, or its holder is gone
        mark = look(q["path"]) if q.get("path") else None
        r = {"game": g, "name": name, "seat": q.get("seat"), "purpose": q.get("purpose"),
             "role_unit": q.get("role_unit"), "since": _acquired(q), "state": _kind(q, mark), "silent_min": None,
             "look": mark}
        out.append(r)
        if r["state"] is None:
            timed.append(r)
    if timed:
        since = min((r["since"] for r in timed if r["since"] is not None), default=now - 86400)
        calls, cause = last_calls(journals or default_journals(), {r["game"] for r in timed}, since)
        for r in timed:
            if cause:
                r["state"] = "COULD NOT LOOK"
                r["cause"] = cause
                continue
            start = max([t for t in (calls.get(r["game"]), r["since"]) if t is not None] or [now])
            r["silent_min"] = round((now - start) / 60.0, 1)
            verdict, _why = TR.decide(r["silent_min"], WORKS_MIN, IDLE_MIN, LOOK, what="silence (min)")
            r["state"] = {TR.PASS: "WORKING", TR.FAIL: "IDLE"}.get(verdict, "UNDECIDED")
    for r in out:
        if "line" not in r:
            r["line"] = _line(r)
    return out


def _who(r):
    return "%s%s, for: %s" % (r.get("seat"), " %s" % r["role_unit"] if r.get("role_unit") else "", r.get("purpose") or "?")


def _line(r):
    name, st = r["name"], r["state"]
    if st == "COULD NOT LOOK":
        return "%s: COULD NOT LOOK at its bridge calls: %s (held by %s)" % (name, r.get("cause"), _who(r))
    if st == "HIS":
        return "%s: his hold (not read)" % name
    if st == "JOB":
        return "%s: a job's own phase, not read as idle (held by %s)" % (name, _who(r))
    if st == "JUDGE LOOK":
        lk = r.get("look") or {}
        return "%s: a judge look runs (%s, scene %s), not idle (held by %s)" % (name, lk.get("mod"), lk.get("scene"),
                                                                            _who(r))
    head = "%s: %s, no bridge call for %s min (works <= %.1f, idle >= %.1f); held by %s" % (
        name, st, ("%.0f" % r["silent_min"]) if r.get("silent_min") is not None else "?",
        WORKS_MIN + (IDLE_MIN - WORKS_MIN) / 3.0, WORKS_MIN + 2 * (IDLE_MIN - WORKS_MIN) / 3.0, _who(r))
    if st == "IDLE":
        import game_lock as GL
        head += "; a run that repairs offline gives it back: `%s`" % (GL.GIVE_BACK % (name, "<its mod>"))
    return head


def lines(rows=None, journals=None, now=None):
    return [r["line"] for r in reading(rows, journals, now)]


def summary(rows=None, journals=None, now=None):
    """-> the one line of the idle-assets record: `held games: <game> <state> ...` or `held games: none held`."""
    rs = reading(rows, journals, now)
    parts = []
    for r in rs:
        if r.get("silent_min") is not None:
            parts.append("%s %s %.0f min (%s)" % (r["name"], r["state"], r["silent_min"], _who(r)))
        else:
            parts.append("%s %s" % (r["name"], r["state"]))
    return "held games: " + ("; ".join(parts) if parts else "none held")


def main(argv=None, journals=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] != "read" or any(a not in ("read", "--json") for a in argv):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    rs = reading(journals=journals)
    if "--json" in argv:
        print(json.dumps(rs, default=str))
    else:
        for r in rs:
            print(r["line"])
    if any(r["state"] == "COULD NOT LOOK" for r in rs):
        return 2
    return 1 if any(r["state"] == "IDLE" for r in rs) else 0


if __name__ == "__main__":
    sys.exit(main())
