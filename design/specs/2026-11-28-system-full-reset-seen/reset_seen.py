#!/usr/bin/env python3
"""reset_seen.py: the outcome check of RIMMANDRAKE_TELL_HIM_AT_FIFTEEN_LEFT_HE_HOLDS_RESET.

The need (owner 2026-11-27, told him at 9:46 AM PST): the system account gets his full reset before its stop line, so no
run is told to end for lack of room. The check reads the measured readings of the system account in the account
series (account_usage.py writes it on Archmagi; a host without the file reads it from archmagi-wsl over Tailscale SSH).

Exit 0 (holds), one of:
  - a full reset is seen after SINCE: between two consecutive MEASURED readings, the week's use fell by at least
    DROP_PTS points while the week's scheduled reset had not yet come (the scheduled weekly reset is not his reset);
  - the scheduled weekly reset in force at SINCE passed, and the system account never fell to STOP_LEFT or under
    before it (no run was told to end, so no reset was owed).
Exit 1 (fails): neither yet. Exit 2 (unmeasured): the series could not be read, or holds no system reading after SINCE.
"""
import json
import os
import subprocess
import sys
from datetime import datetime

SINCE = datetime.fromisoformat("2026-11-27T09:46:00-08:00")
SERIES = os.environ.get("RM_RESET_SEEN_SERIES") or "/mnt/d/ClaudeWork/rimmandrake/account_usage/series.jsonl"  # env: a test series
HOST = "mandrake@archmagi-wsl"
# DROP_PTS: one reading to the next rises by about 1 to 2 points at the measured burn (2.3 points an hour, 15 min apart,
# 2026-11-28); a measured fall of 20 points or more is a reset, never noise.
DROP_PTS = 20
# STOP_LEFT: the plan's stop line on system (./acct status 2026-11-28: "line 5%": no new run starts, live runs are told
# to save and end).
STOP_LEFT = 5
# SSH_DEADLINE_S: a hang guard. A whole-file read over Tailscale measured a few seconds on 2026-11-28; 120 s is over
# 10 times that.
SSH_DEADLINE_S = 120


def t(s):
    try:
        d = datetime.fromisoformat(str(s))
    except (TypeError, ValueError):
        return None
    return d if d.tzinfo else None


def read_lines():
    if os.path.exists(SERIES):
        with open(SERIES, encoding="utf-8", errors="replace") as f:
            return f.read().splitlines(), "local " + SERIES
    r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", HOST, "cat", SERIES],
                       capture_output=True, text=True, timeout=SSH_DEADLINE_S)
    if r.returncode != 0:
        raise OSError("ssh %s cat: rc=%d %s" % (HOST, r.returncode, r.stderr.strip()[:200]))
    return r.stdout.splitlines(), "%s:%s" % (HOST, SERIES)


def main():
    try:
        lines, where = read_lines()
    except (OSError, subprocess.TimeoutExpired) as e:
        print("UNMEASURED: the series could not be read: %s" % e)
        return 2
    rows = []
    for ln in lines:
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        if not isinstance(r, dict) or r.get("account") != "system" or r.get("source") != "MEASURED":
            continue
        at, used, rs = t(r.get("measured_at")), r.get("week_pct_used"), t(r.get("week_resets_at"))
        if at is None or rs is None or isinstance(used, bool) or not isinstance(used, (int, float)):
            continue
        rows.append((at, float(used), rs))
    rows.sort(key=lambda x: x[0])
    before = [x for x in rows if x[0] <= SINCE]
    after = [x for x in rows if x[0] > SINCE]
    if not after:
        print("UNMEASURED: no MEASURED system reading after %s in %s" % (SINCE.isoformat(), where))
        return 2
    seq = before[-1:] + after
    for a, b in zip(seq, seq[1:]):
        if a[1] - b[1] >= DROP_PTS and a[2] > b[0]:
            print("HOLDS: full reset seen: system use %g%% at %s, %g%% at %s, with its weekly reset still at %s" % (
                a[1], a[0].isoformat(), b[1], b[0].isoformat(), a[2].isoformat()))
            return 0
    scheduled = (before[-1] if before else after[0])[2]
    in_window = [x for x in after if x[0] < scheduled]
    low = min((100 - x[1] for x in in_window), default=None)
    last = after[-1]
    if last[0] >= scheduled and low is not None and low > STOP_LEFT:
        print("HOLDS: the weekly reset of %s came, and system never fell to %g%% left before it (lowest %g%%)" % (
            scheduled.isoformat(), STOP_LEFT, low))
        return 0
    print("FAILS: no full reset of system seen since %s; last reading %g%% left at %s; lowest %s; weekly reset %s%s" % (
        SINCE.isoformat(), 100 - last[1], last[0].isoformat(), "none" if low is None else "%g%% left" % low,
        scheduled.isoformat(), "; the stop line was reached" if low is not None and low <= STOP_LEFT else ""))
    return 1


if __name__ == "__main__":
    sys.exit(main())
