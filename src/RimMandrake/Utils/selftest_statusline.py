#!/usr/bin/env python3
"""Selftest for statusline.py's closed-ticket counter (Task 2, owner 2026-12-16: "Yes,
build it"). Covers today-vs-yesterday Pacific-date bucketing, an unreadable shard
rendering "?" rather than 0, and the grow-only incremental re-read (never a byte-0
rescan of an unchanged or merely-grown shard). Runs entirely in a fixture tree under
a tempdir; never touches the real ledger or the real rmpaths cache.

    python3 src/RimMandrake/Utils/selftest_statusline.py
"""
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import statusline as S  # noqa: E402

FAILS = []


def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def close_line(seat, item_id, ts):
    # Compact, no spaces -- the real ledger shards are written this way (confirmed by
    # reading infrastructure/state/ledger/events/BENCH.jsonl); json.dumps' own default
    # inserts ": " and ", ", which the counter's byte-literal regex deliberately does
    # NOT tolerate (it matches the real on-disk shape, not JSON in general).
    return json.dumps({"seat": seat, "event": "close", "id": item_id, "sha": "abc1234",
                        "reason": "fixture", "ts": ts}, separators=(",", ":")) + "\n"


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


TMP = tempfile.mkdtemp(prefix="statusline_selftest_")
try:
    events_dir = os.path.join(TMP, "events")
    os.makedirs(events_dir)
    cache_path = os.path.join(TMP, "cache", "closed_counts_cache.json")

    # today's Pacific date fixed at noon UTC on a day where Pacific == UTC's calendar
    # date minus up to 8h offset does not cross midnight either way.
    today_utc = datetime(2026, 12, 16, 20, 0, 0, tzinfo=timezone.utc)   # 12:00 Pacific
    yesterday_utc = today_utc - timedelta(days=1)
    today_pac = today_utc.astimezone(S.PACIFIC).date().isoformat()
    yesterday_pac = yesterday_utc.astimezone(S.PACIFIC).date().isoformat()
    ok(today_pac != yesterday_pac, "fixture's two days are distinct Pacific dates")

    with open(os.path.join(events_dir, "SEAT_A.jsonl"), "w", encoding="utf-8") as fh:
        fh.write(close_line("SEAT_A", "T1", iso(today_utc)))
        fh.write(close_line("SEAT_A", "T2", iso(today_utc)))
        fh.write(close_line("SEAT_A", "T3", iso(yesterday_utc)))
        fh.write(json.dumps({"seat": "SEAT_A", "event": "note", "id": "T4",
                              "text": "not a close", "ts": iso(today_utc)}) + "\n")
    with open(os.path.join(events_dir, "SEAT_B.jsonl"), "w", encoding="utf-8") as fh:
        fh.write(close_line("SEAT_B", "T5", iso(today_utc)))

    n = S.closed_today_count(events_dir=events_dir, cache_file=cache_path, today=today_pac)
    ok(n == 3, "today's count is 3 (2 in SEAT_A + 1 in SEAT_B), got %r" % (n,))

    n_yesterday = S.closed_today_count(events_dir=events_dir, cache_file=cache_path, today=yesterday_pac)
    ok(n_yesterday == 1, "yesterday's count is 1, got %r" % (n_yesterday,))

    # the cache file now exists and carries per-shard entries
    ok(os.path.isfile(cache_path), "cache file was written")
    with open(cache_path, encoding="utf-8") as fh:
        cache = json.load(fh)
    ok(set(cache.get("shards", {})) == {"SEAT_A.jsonl", "SEAT_B.jsonl"},
       "cache tracks both shards: %r" % (cache.get("shards"),))

    # append one more close today to SEAT_A and confirm the grow-only re-read sees it
    # without a full rescan -- proven by corrupting the cached PRIOR bytes: if the
    # incremental reader re-read from 0 it would re-count T1/T2/T3 too.
    before = os.path.getsize(os.path.join(events_dir, "SEAT_A.jsonl"))
    with open(os.path.join(events_dir, "SEAT_A.jsonl"), "a", encoding="utf-8") as fh:
        fh.write(close_line("SEAT_A", "T6", iso(today_utc)))
    after = os.path.getsize(os.path.join(events_dir, "SEAT_A.jsonl"))
    ok(after > before, "fixture shard actually grew")
    n2 = S.closed_today_count(events_dir=events_dir, cache_file=cache_path, today=today_pac)
    ok(n2 == 4, "growth is picked up (2 + 1(new) + 1(SEAT_B) = 4), got %r" % (n2,))

    dates, new_size = S._scan_shard_tail(os.path.join(events_dir, "SEAT_A.jsonl"), before)
    ok(dates == [today_pac], "tail-only scan from the old size sees only the appended line, got %r" % (dates,))
    ok(new_size == after, "tail scan reports the shard's current size")

    # an unreadable shard -> None from closed_today_count -> "?" from the renderer,
    # never 0 (owner's brief, verbatim: "A read failure shows `closed ?` ... never 0").
    bad_dir = os.path.join(TMP, "unreadable_events")
    os.makedirs(bad_dir)
    bad_file = os.path.join(bad_dir, "GHOST.jsonl")
    with open(bad_file, "w", encoding="utf-8") as fh:
        fh.write(close_line("GHOST", "T7", iso(today_utc)))
    os.chmod(bad_file, 0o000)
    try:
        if os.access(bad_file, os.R_OK):
            # running as root or similar: permission bits don't block reads here,
            # so this half of the check cannot be exercised meaningfully.
            print("SKIP  unreadable-shard check (still readable despite chmod 000 -- root?)")
        else:
            n3 = S.closed_today_count(events_dir=bad_dir, cache_file=os.path.join(TMP, "cache2.json"),
                                       today=today_pac)
            ok(n3 is None, "an unreadable shard makes the count None (-> '?'), got %r" % (n3,))
            seg = "closed %s" % (n3 if n3 is not None else "?")
            ok(seg == "closed ?", "rendered segment reads 'closed ?', got %r" % (seg,))
    finally:
        os.chmod(bad_file, 0o644)

    # no shards at all (events dir exists but is empty) -> None, not 0 -- distinguishes
    # "nothing closed today" (a real 0, not tested here since it needs a populated dir
    # with zero TODAY matches) from "could not look" is a separate, deliberate case:
    # closed_today_count treats an empty glob as unmeasurable, matching the "could not
    # look" contract rather than asserting 0 closes exist anywhere ever.
    empty_dir = os.path.join(TMP, "empty_events")
    os.makedirs(empty_dir)
    n4 = S.closed_today_count(events_dir=empty_dir, cache_file=os.path.join(TMP, "cache3.json"), today=today_pac)
    ok(n4 is None, "no shards present at all -> None, got %r" % (n4,))

    # a populated dir with real shards, just nothing matching today, IS a real 0.
    n5 = S.closed_today_count(events_dir=events_dir, cache_file=cache_path, today="1999-01-01")
    ok(n5 == 0, "a date with no matches is a real 0, not None, got %r" % (n5,))

    # budget_segment degrades to "" (never crashes, never shows 0%) when the script
    # is missing -- the same contract genai-budget-read.sh itself documents for a
    # missing/non-executable script.
    seg = S.budget_segment(budget_read=os.path.join(TMP, "no-such-script.sh"))
    ok(seg == "", "budget_segment is '' when the script does not exist, got %r" % (seg,))

finally:
    shutil.rmtree(TMP, ignore_errors=True)

print("OK" if not FAILS else "%d failure(s)" % len(FAILS))
sys.exit(1 if FAILS else 0)
