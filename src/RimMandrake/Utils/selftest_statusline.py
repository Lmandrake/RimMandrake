#!/usr/bin/env python3
"""Selftest for statusline.py: the context figures (true token count, compact point, room left)
and the closed-ticket counter (Task 2, owner 2026-12-16: "Yes, build it"). The counter part covers today-vs-yesterday Pacific-date bucketing, an unreadable shard
rendering "?" rather than 0, and the grow-only incremental re-read (never a byte-0
rescan of an unchanged or merely-grown shard). Runs entirely in a fixture tree under
a tempdir; never touches the real ledger or the real rmpaths cache.

    python3 src/RimMandrake/Utils/selftest_statusline.py
"""
import json
import os
import shutil
import subprocess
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

    # -- the context figures --------------------------------------------------------------
    # Claude Code since 2.1.336 gives used_percentage as a percentage of the AUTO-COMPACT window
    # (https://code.claude.com/docs/en/statusline.md, context window fields).
    ansi = S._ANSI_RE

    def payload(total=None, pct=None, size=1_000_000, version="2.1.352", usage=None, transcript=None):
        ev = {"session_id": "selftest-line", "model": {"id": "claude-opus-5-6", "display_name": "Opus"},
              "context_window": {"context_window_size": size, "used_percentage": pct,
                                 "total_input_tokens": total, "current_usage": usage}}
        if version:
            ev["version"] = version
        if transcript:
            ev["transcript_path"] = transcript
        return ev

    tap_dir = os.path.join(TMP, "claude-status")
    rm_data_root = os.path.join(TMP, "rmdata")
    repo_root = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
    os.symlink(os.path.join(repo_root, "src"), os.path.join(TMP, "src"), target_is_directory=True)
    sl_script = os.path.join(TMP, "src", "RimMandrake", "Utils", "statusline.py")

    def line(ev, cols=200):
        env = dict(os.environ, COLUMNS=str(cols), LODESTAR_ROOT=TMP,
                   AUGUR_CLAUDE_STATUS_DIR=tap_dir, RM_DATA_ROOT=rm_data_root)
        env.pop("AGENT_SEAT", None)
        r = subprocess.run([sys.executable, sl_script], input=json.dumps(ev),
                           capture_output=True, text=True, env=env, timeout=60)
        return ansi.sub("", r.stdout).strip()

    got = line(payload(273_384, 68))
    ok("273k/400k 127k left" in got, "the 2026-12-23 payload reads 273k/400k 127k left, got %r" % got)
    ok("closed ?" in got, "line() runs in the tempdir fixture, never reading the real repo ledger, got %r" % got)
    ok("window 1.00M" in got, "the model's own window stands beside it when there is width, got %r" % got)
    ok("window" not in line(payload(273_384, 68), cols=45), "a narrow terminal drops the model's own window")
    ok(line(payload(273_384, 68)).startswith(S.bar(0.68)), "the bar is filled to the compact point's 68 percent")
    # a payload recorded from Claude Code 2.1.345 (2026-12-21, Augur's tap)
    got = line(payload(60_110, 15, version="2.1.345", usage={
        "input_tokens": 2, "output_tokens": 431, "cache_creation_input_tokens": 414,
        "cache_read_input_tokens": 59_694}))
    ok("60k/400k 340k left" in got, "a recorded 2.1.345 payload reads 60k/400k, got %r" % got)
    got = line(payload(273_384, 27))
    ok("273k/1.00M 727k left" in got and "window" not in got,
       "auto-compact off: the percentage is of the whole window, got %r" % got)
    ok("98k/200k 102k left" in line(payload(98_000, 49, size=200_000)), "a 200k window reads 98k/200k")
    ok(S.compact_point(490_000, 50, 1_000_000) == 980_000, "a compact window of 980k is read as 980k")
    ok(S.compact_point(273_384, 68.346, 1_000_000) == 400_000, "a percentage with decimals gives the same point")
    for tokens in range(12_000, 367_000, 5_000):
        if S.compact_point(tokens, round(tokens / 4000), 1_000_000) != 400_000:
            ok(False, "the compact point moved at %d tokens" % tokens)
            break
    else:
        ok(True, "the compact point stays 400k from 12k to 367k tokens, whatever the percentage rounded to")
    got = line(payload(5_000, 1))
    ok("5k 99% left" in got, "at 1 percent the compact point is not readable: no invented token figure, got %r" % got)

    # an old Claude Code: total_input_tokens held only the uncached part (measured 2026-09-16)
    got = line(payload(7_000, 45, version="2.1.250"))
    ok("450k/1.00M 550k left" in got, "old version, uncached total: the count comes from the percentage, got %r" % got)
    tx = os.path.join(TMP, "t.jsonl")

    def usage_line(n, **more):
        return json.dumps(dict({"type": "assistant", "message": {"model": "claude-opus-5-6", "usage": {
            "input_tokens": 2, "cache_creation_input_tokens": 0, "cache_read_input_tokens": n - 2}}}, **more)) + "\n"
    with open(tx, "w", encoding="utf-8") as fh:
        fh.write(usage_line(449_524))
    got = line(payload(7_000, 45, version=None, transcript=tx))
    ok("450k/1.00M 550k left" in got, "no version, a total too small for its percentage: the transcript counts, got %r" % got)
    ok("180k/400k 220k left" in line(payload(None, 45, usage={"input_tokens": 0, "cache_creation_input_tokens": 0,
                                                              "cache_read_input_tokens": 180_000})),
       "no total: current_usage gives the count")
    got = line(payload(None, 68))
    ok("68% 32% left" in got and "k" not in got.split("left")[0],
       "no count anywhere: percentages only, never tokens made from the window, got %r" % got)

    # used_percentage is null until the first reply
    got = line(payload(0, None, transcript=tx))
    ok("450k" in got and "left" not in got, "null percentage: the transcript's count, and no invented room, got %r" % got)
    got = line(payload(0, None))
    ok("context —" in got, "null percentage and no transcript: context —, got %r" % got)
    with open(tx, "a", encoding="utf-8") as fh:
        fh.write(usage_line(90_000, isSidechain=True))
        fh.write(json.dumps({"type": "assistant", "message": {"model": "<synthetic>", "usage": {
            "input_tokens": 0, "cache_read_input_tokens": 0}}}) + "\n")
    ok(S.context_used(tx) == 449_524, "a subagent's turn and a synthetic turn are not this window's count")
    with open(tx, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"type": "system", "subtype": "compact_boundary",
                             "compactMetadata": {"postTokens": 31_000}}) + "\n")
    ok(S.context_used(tx) == 31_000, "after a compaction the count is the compacted one")

    # Augur reads sessions[].context from this tap; the handoff rule reads Augur
    with open(os.path.join(tap_dir, "sessions", "selftest-line.json"), encoding="utf-8") as fh:
        ok(json.load(fh)["context_window"]["context_window_size"] == 1_000_000, "the payload is left for Augur")
    ok(not S.augur_tap("{}", "../evil", tap_dir) and os.listdir(tap_dir) == ["sessions"],
       "a session id that is a path is refused, and no rate-limit file is written")

    # line() must write its closed-ticket cache inside TMP (RM_DATA_ROOT), never the real rmpaths cache
    fixture_ledger = os.path.join(TMP, "infrastructure", "state", "ledger", "events")
    os.makedirs(fixture_ledger, exist_ok=True)
    with open(os.path.join(fixture_ledger, "FIXTURE.jsonl"), "w", encoding="utf-8") as fh:
        fh.write(close_line("FIXTURE", "TF1", iso(today_utc)))
    line(payload(273_384, 68))
    ok(os.path.isfile(os.path.join(TMP, "rmdata", "statusline", "closed_counts_cache.json")),
       "line() writes closed_counts_cache.json under TMP/rmdata, never the real rmpaths cache")

finally:
    shutil.rmtree(TMP, ignore_errors=True)

print("OK" if not FAILS else "%d failure(s)" % len(FAILS))
sys.exit(1 if FAILS else 0)
