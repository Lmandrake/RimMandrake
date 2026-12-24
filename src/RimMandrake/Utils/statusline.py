#!/usr/bin/env python3
"""statusline.py — the seat's name, and how much context it has left.

Wire it up in `.claude/settings.json`:

    "statusLine": {"type": "command",
                   "command": "python3 \"${CLAUDE_PROJECT_DIR}/src/RimMandrake/Utils/statusline.py\""}

Self-test against a real transcript, no Claude Code required:

    python3 src/RimMandrake/Utils/statusline.py --selftest <transcript.jsonl>

WHERE THE NUMBERS COME FROM
===========================
Claude Code hands the status line a `context_window` block on stdin
(https://code.claude.com/docs/en/statusline.md, context window fields):

- `total_input_tokens` is the true token count of the last request.
- `used_percentage` is that count as a percentage of the AUTO-COMPACT window, since 2.1.336. Before
  2.1.336, and with auto-compact off, it is a percentage of `context_window_size`. It is a whole number.
- `context_window_size` is the model's own window.

The digits show the count. The bar and "left" run to the auto-compact window, `compact_point()`:
count / percentage. Never multiply `context_window_size` by the percentage on 2.1.336 or later: on
2026-12-23 that read "680k/1.00M 320k left" in a window that held 273k of 400k.

"left" counts to the auto-compact window, and Claude Code starts the compaction a little before it (its
docs: near 367k of a 400k window). The payload does not carry that margin, so the line does not show it.

The transcript count (`context_used`) is for a payload with no usable count: it is null or 0 until the
session's first API response. It is

    input_tokens + cache_creation_input_tokens + cache_read_input_tokens

from the LAST assistant turn. Two traps if you ever touch it: cache_read is ~99%
of the total on a long session, so summing `input_tokens` alone reads as a nearly
empty window; and each turn's figure is already cumulative, so adding turns up
multiplies the answer by the turn count.

⚠️ The status line runs on every turn with a 300 ms debounce. Keep it cheap —
the fallback tails the file rather than reading it, and only runs when the
native count is missing.

The payload is also left for Augur (`augur_tap`), as Lodestar's own status line does.

WHAT IT CANNOT SHOW
===================
Tokens left before the quota refresh. That lives server-side; there is no
`claude usage` subcommand, and nothing under `~/.claude` caches it (checked
2026-08-15, v2.1.233). `/usage` inside a session is the only surface, and it is
interactive. If a machine-readable one ever appears, add it here.
"""
import glob
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

_SETTINGS_MODULE = str(Path(__file__).resolve().parents[1] / "rimflow")
if _SETTINGS_MODULE not in sys.path:
    sys.path.insert(0, _SETTINGS_MODULE)
from settings_source import settings_path  # noqa: E402

# The 1M-context variants advertise it in the model id; everything else is 200k.
BIG, SMALL = 1_000_000, 200_000
# The first version whose used_percentage is of the auto-compact window, and the smallest auto-compact
# window that Claude Code accepts (https://code.claude.com/docs/en/env-vars.md).
PCT_OF_COMPACT_SINCE = (2, 1, 336)
MIN_COMPACT_WINDOW = 100_000
BAR = 14

_ANSI_RE = re.compile(r"\033\[[0-9;]*m")


def _visible_len(s):
    """Length of `s` once ANSI colour codes are stripped -- what the terminal actually spends."""
    return len(_ANSI_RE.sub("", s))


REPO = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
LEDGER_EVENTS = os.path.join(REPO, "infrastructure", "state", "ledger", "events")


def _render_if_stale(view):
    """The queue view is a gitignored CACHE since git plan Phase 4 (2026-10-02): a pull
    that brings in another window's events does not re-render it. So re-render when
    any ledger file is newer than the view (~0.2 s, only when stale). Never raises."""
    try:
        led = os.path.join(REPO, "infrastructure", "state", "ledger")
        newest = max(os.path.getmtime(os.path.join(dp, f))
                     for dp, _, fs in os.walk(led) for f in fs if f.endswith(".jsonl"))
        if os.path.exists(view) and os.path.getmtime(view) >= newest:
            return
        sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake"))
        from rimflow import render as _render
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            _render.render(overwrite_queues=True, quiet=True)
    except Exception:                                   # noqa: BLE001 — cosmetic
        pass


def current_item(seat, max_title=44):
    """The item this seat is working RIGHT NOW, from the rendered queue view.

    Derived, never announced: `rimflow start` re-renders the queue on write, so
    the first `## <ID> <title>` heading under `# IN PROGRESS` is the live answer.
    Returns (id, short_title) or None. Owner's ask, 2026-08-28: the scrolling
    transcript never names the item; the status line should.
    """
    if not seat:
        return None
    path = os.path.join(REPO, "infrastructure", "state", "queue", "%s.md" % seat)
    _render_if_stale(path)
    try:
        with open(path, encoding="utf-8", errors="ignore") as fh:
            text = fh.read(200_000)
    except OSError:
        return None
    in_section = False
    for line in text.splitlines():
        if line.startswith("# "):
            in_section = line.strip() == "# IN PROGRESS"
            continue
        if in_section and line.startswith("## "):
            body = line[3:].strip()
            item_id, _, title = body.partition(" ")
            title = title.strip()
            if title == item_id or not title:
                title = ""
            if len(title) > max_title:
                title = title[:max_title - 1].rstrip() + "…"
            return item_id, title
    return None


def window_for(model_id, display=""):
    s = ("%s %s" % (model_id or "", display or "")).lower()
    return BIG if ("1m" in s or "[1m]" in s) else SMALL


def context_used(path):
    """Tokens currently in the window, from the last assistant turn. None if unknown."""
    if not path or not os.path.exists(path):
        return None
    last = None
    try:
        # Transcripts reach tens of MB; read the tail rather than the whole file.
        with open(path, "rb") as fh:
            fh.seek(0, os.SEEK_END)
            size = fh.tell()
            fh.seek(max(0, size - 400_000))
            chunk = fh.read().decode("utf-8", "ignore")
    except OSError:
        return None
    for line in chunk.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("subtype") == "compact_boundary":
            post = (d.get("compactMetadata") or {}).get("postTokens")
            last = {"input_tokens": post} if isinstance(post, int) else None
            continue
        msg = d.get("message") if isinstance(d.get("message"), dict) else {}
        if d.get("isSidechain") or msg.get("model") == "<synthetic>":
            continue                       # a subagent's turn, or a turn that no model answered
        u = msg.get("usage")
        if isinstance(u, dict) and ("input_tokens" in u or "cache_read_input_tokens" in u):
            last = u
    if not last:
        return None
    return (last.get("input_tokens", 0)
            + last.get("cache_creation_input_tokens", 0)
            + last.get("cache_read_input_tokens", 0))


def _number(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def compact_point(used, pct, win):
    """The auto-compact window in tokens, from the count and its percentage. None when it is not readable.

    A whole percentage only bounds the window, so the raw quotient moves by some thousand tokens from turn
    to turn. The answer is the roundest size inside the bounds; `win` itself when the bounds hold it. Below
    2 percent the bounds are too wide to tell 400k from 1M."""
    if not used or not pct or pct < 2:
        return None
    half = 0.5 if pct == int(pct) else 0.005
    raw, low, high = (used * 100.0 / p for p in (pct, pct + half, pct - half))
    if high >= win:
        return win
    for step in (100_000, 50_000, 10_000, 1_000):
        near = int(round(raw / step)) * step
        if low <= near <= high:
            return near
    return int(round(raw))


def context_figures(ev, win):
    """(used, room, pct): the true token count, the size it counts towards, the percentage of that size.
    None for each one that the payload and the transcript do not give; never a figure made from another window."""
    cw = ev.get("context_window") or {}
    pct = _number(cw.get("used_percentage"))
    version = tuple(int(n) for n in re.findall(r"\d+", str(ev.get("version") or ""))[:3])
    before = bool(version) and version < PCT_OF_COMPACT_SINCE
    if before and pct is not None:
        # An old total_input_tokens held only the uncached part of the last request (measured 2026-09-16:
        # 7k beside a true 449,524), and an old percentage is of the whole window: the percentage decides.
        return int(round(win * pct / 100.0)), win, pct
    usage = cw.get("current_usage") if isinstance(cw.get("current_usage"), dict) else {}
    used = max(_number(cw.get("total_input_tokens")) or 0,
               sum(_number(usage.get(k)) or 0 for k in (
                   "input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")))
    if used and pct and pct > 0.5 and used * 100.0 / (pct - 0.5) < min(MIN_COMPACT_WINDOW, win):
        used = 0                           # too few tokens for that percentage: the uncached part only
    used = used or context_used(ev.get("transcript_path"))
    if pct is None:
        return used, win if before and used else None, 100.0 * used / win if before and used else None
    return used, compact_point(used, pct, win), pct


def augur_tap(raw, session_id, directory=None):
    """Leave the payload where Augur reads it: sessions[].context, which the handoff rule reads, needs the
    percentage to know the auto-compact window. The same file as the tap in Lodestar's claude/statusline/base.sh;
    this status line replaces that one in a seat window. No rate-limit file: ./acct has its own sources."""
    if not isinstance(session_id, str) or not re.fullmatch(r"[0-9A-Za-z_-]{1,128}", session_id):
        return False
    directory = directory or os.environ.get("AUGUR_CLAUDE_STATUS_DIR") or os.path.expanduser("~/.cache/augur/claude-status")
    tmp = os.path.join(directory, "sessions", ".tmp.%d" % os.getpid())
    try:
        os.makedirs(os.path.dirname(tmp), mode=0o700, exist_ok=True)
        with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as fh:
            fh.write(raw)
        os.replace(tmp, os.path.join(directory, "sessions", session_id + ".json"))
    except OSError:
        return False                       # Augur then reads the transcript
    return True


def bar(frac, width=BAR):
    filled = max(0, min(width, int(round(frac * width))))
    return "█" * filled + "░" * (width - filled)


# 90% is the point worth reacting to; amber from two thirds.
def colour(frac):
    return "\033[31m" if frac >= 0.9 else "\033[33m" if frac >= 0.66 else "\033[32m"


def human(n):
    return "%.0fk" % (n / 1000.0) if n < 1_000_000 else "%.2fM" % (n / 1_000_000.0)


def reset_badge(seat, session_id, used, env=os.environ):
    """The Conductor's reset switch, always on show in its own window (CONDUCTOR_RESET_FIX_KILLED_MID_READ). Only that
    window has one; "" for every other. The ceiling shown is the size one, the only one a status line can read cheaply."""
    if seat != "BENCH":
        return ""
    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
    import doorbell
    import reset_mode as RM
    mode = RM.read(seat, session_id, doorbell.state_dir())["mode"]
    past = False
    if mode == RM.HOLD and used is not None:
        import control_settings as CS
        past = used >= CS.setting("role_schedule.seat_restart.bench.hold_ceiling_tokens")
    return RM.badge(mode, past)


# ── account/budget segment (Task 1, owner 2026-12-16: "please add the standard
#    account tracking to this project's status line ... Most projects have it") ──
#
# Reuses bin/genai-budget-read.sh, the standalone script Lodestar's own 20-work.sh
# block now also delegates to (sha 226201ae) -- one place parses the Augur snapshot
# shape, so this file never re-derives that jq. Shows percent LEFT only, never
# percent used or a dollar figure (list-every-account.md); reads the gateway env
# (ANTHROPIC_BASE_URL etc.) only inside that script, never names an account here
# (genai-account.md). LODESTAR_ROOT overrides the script's location the same way
# Lodestar's own test sandboxes it, for a selftest that must not touch the real
# script/Augur state.
BUDGET_READ = os.path.join(os.environ.get("LODESTAR_ROOT") or os.path.expanduser("~/dev/Lodestar"),
                            "bin", "genai-budget-read.sh")


def budget_segment(run=subprocess.run, budget_read=None):
    """"ENV" dim + a LEFT-percent bar, or "" if the script/snapshot can't answer.

    Never raises, never shows a used/spent figure, never shows 0 for "couldn't read" --
    an unreadable source is silence (same degrade 20-work.sh already uses for a missing
    script or an unreadable Augur snapshot), not a false "0% left".
    """
    path = budget_read or BUDGET_READ
    if not os.path.isfile(path) or not os.access(path, os.X_OK):
        return ""
    try:
        res = run([path], capture_output=True, text=True, timeout=2)
    except (OSError, subprocess.SubprocessError):
        return ""
    if res.returncode != 0:
        return ""
    fields = (res.stdout or "").split("|")
    if len(fields) != 3:
        return ""
    env_name, left_s, _sub_id = fields
    parts = []
    if env_name:
        parts.append("\033[2m%s\033[0m" % env_name)
    if left_s:
        try:
            left = max(0.0, min(100.0, float(left_s)))
        except ValueError:
            left = None
        if left is not None:
            frac_used = (100.0 - left) / 100.0
            parts.append("%s%s\033[0m %d%% left" % (colour(frac_used), bar(1.0 - frac_used), round(left)))
    return " ".join(parts)


# ── closed-ticket counter (Task 2, owner 2026-12-16: "Yes, build it") ──
#
# Counts ledger `close` events (infrastructure/state/ledger/events/*.jsonl) whose `ts`
# falls on today's Pacific date. Cached under rmpaths' agent-storage root (never /tmp --
# owner, 2026-10-19) keyed by each shard's (size, mtime); a shard that only grew is
# re-scanned from its old size on, never from byte 0 -- the ledger's biggest shard is
# 40+MB and a per-turn full rescan would blow the status line's own cheapness rule.
#
# "this session" is left OUT on purpose: the brief allows shipping "closed today" alone
# "if not cheaply reliable", and there is no cheap, reliable session-start wall-clock
# anchor on the stdin JSON -- total_duration_ms is elapsed *busy* time, not a start
# timestamp, and the alternative (reading the transcript's first line) is not cheap.
PACIFIC = ZoneInfo("America/Los_Angeles")


def _pacific_date(ts):
    """`ts` like "2026-12-16T07:48:30Z" -> "2026-12-16" in Pacific, or None if unparseable."""
    try:
        dt = datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except (ValueError, TypeError):
        return None
    return dt.astimezone(PACIFIC).date().isoformat()


_CLOSE_RE = re.compile(rb'"event":"close"')
_TS_RE = re.compile(rb'"ts":"([^"]+)"')


def _scan_shard_tail(path, start_byte):
    """Close-event Pacific dates from `path`, read from `start_byte` to EOF only.

    Returns (dates, new_size) or (None, None) on any read failure -- the caller must
    treat None as "could not look", never as zero closes.
    """
    try:
        with open(path, "rb") as fh:
            fh.seek(start_byte)
            data = fh.read()
            new_size = fh.tell()
    except OSError:
        return None, None
    dates = []
    for line in data.split(b"\n"):
        if not line or _CLOSE_RE.search(line) is None:
            continue
        m = _TS_RE.search(line)
        if m:
            d = _pacific_date(m.group(1).decode("ascii", "replace"))
            if d:
                dates.append(d)
    return dates, new_size


def _cache_path():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import rmpaths
    return rmpaths.rm_path("statusline", "closed_counts_cache.json")


def closed_today_count(events_dir=None, cache_file=None, today=None, load_cache_path=_cache_path):
    """Close events on today's Pacific date, across every ledger shard. None on any
    read failure anywhere in the chain -- the caller renders "closed ?", never "closed 0"."""
    events_dir = events_dir or LEDGER_EVENTS
    try:
        shard_paths = sorted(glob.glob(os.path.join(events_dir, "*.jsonl")))
    except OSError:
        return None
    if not shard_paths:
        return None

    cache_path = cache_file
    if cache_path is None:
        try:
            cache_path = str(load_cache_path())
        except Exception:                                   # noqa: BLE001 — cache is optional
            cache_path = None

    cache = {}
    if cache_path:
        try:
            with open(cache_path, encoding="utf-8") as fh:
                cache = json.load(fh)
        except (OSError, ValueError):
            cache = {}
    shards = cache.get("shards") if isinstance(cache, dict) else None
    if not isinstance(shards, dict):
        shards = {}

    today_str = today or datetime.now(PACIFIC).date().isoformat()
    total = 0
    changed = False
    seen = set()
    for path in shard_paths:
        name = os.path.basename(path)
        seen.add(name)
        try:
            st = os.stat(path)
        except OSError:
            return None
        size, mtime = st.st_size, st.st_mtime
        entry = shards.get(name)
        if isinstance(entry, dict) and entry.get("size") == size and entry.get("mtime") == mtime:
            total += (entry.get("counts") or {}).get(today_str, 0)
            continue
        # New, grown, or shrunk since the cache was written. A shrink (truncation/replace,
        # never expected of an append-only ledger shard but cheap to guard) forces a full
        # rescan from 0 rather than trusting stale per-date counts.
        start = entry.get("size", 0) if isinstance(entry, dict) and entry.get("size", 0) <= size else 0
        prior_counts = dict((entry or {}).get("counts") or {}) if start else {}
        dates, new_size = _scan_shard_tail(path, start)
        if dates is None:
            return None
        counts = prior_counts
        for d in dates:
            counts[d] = counts.get(d, 0) + 1
        # Keep the cache from growing without bound on a long-lived shard: a status
        # line only ever asks about recent dates, so drop all but the most recent few.
        if len(counts) > 5:
            keep = sorted(counts)[-5:]
            counts = {d: counts[d] for d in keep}
        shards[name] = {"size": new_size, "mtime": mtime, "counts": counts}
        total += counts.get(today_str, 0)
        changed = True

    stale = set(shards) - seen
    if stale:
        for name in stale:
            shards.pop(name, None)
        changed = True

    if changed and cache_path:
        try:
            os.makedirs(os.path.dirname(cache_path), exist_ok=True)
            tmp = cache_path + ".tmp.%d" % os.getpid()
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump({"shards": shards}, fh)
            os.replace(tmp, cache_path)
        except OSError:
            pass                                             # cache is an optimisation, never load-bearing
    return total


def closed_segment():
    n = closed_today_count()
    return "\033[2mclosed %s\033[0m" % (n if n is not None else "?")


def main():
    if "--selftest" in sys.argv:
        p = sys.argv[sys.argv.index("--selftest") + 1]
        used = context_used(p)
        print("transcript: %s" % p)
        print("context used: %s" % (used if used is None else "%d (%s)" % (used, human(used))))
        for w in (SMALL, BIG):
            if used:
                print("  against %s window: %s %d%%" % (
                    human(w), bar(used / w), round(100 * used / w)))
        return 0

    raw = sys.stdin.read()
    try:
        ev = json.loads(raw)
    except ValueError:
        ev = {}
    if not isinstance(ev, dict):
        ev = {}
    augur_tap(raw, ev.get("session_id"))
    model = ev.get("model") or {}
    model_id = model.get("id") or ""
    name = model.get("display_name") or model_id or "claude"
    seat = os.environ.get("AGENT_SEAT") or ""

    cw = ev.get("context_window") or {}
    win = cw.get("context_window_size") or window_for(model_id, name)
    used, room, pct = context_figures(ev, win)

    # Context sits immediately after the seat name — owner's ask, 2026-08-29:
    # the queue-item title was pushing it off to the right.
    parts = []
    if seat:
        parts.append("\033[1m%s\033[0m" % seat)
    if used is None and pct is None:
        parts.append("%s  \033[2mcontext —\033[0m" % name)
    elif pct is None:                      # before the first reply: a count, and no room to count towards
        parts.append("%s \033[2min context\033[0m" % human(used))
    else:
        frac = min(1.0, pct / 100.0)
        digits = "%d%%" % round(pct) if used is None else human(used) if room is None else \
                 "%s/%s" % (human(used), human(room))
        left = "%d%% left" % max(0, round(100 - pct)) if room is None else \
               "%s left" % human(max(0, room - used))
        parts.append("%s%s\033[0m %s \033[2m%s\033[0m" % (colour(frac), bar(frac), digits, left))
    context_at = len(parts) - 1
    if seat:
        item = current_item(seat)
        if item:
            parts.append("\033[36m▶ %s\033[0m\033[2m%s\033[0m" % (
                item[0], " · " + item[1] if item[1] else ""))
    badge = reset_badge(seat, ev.get("session_id"), used)
    if badge:
        parts.append(badge)
    cost = (ev.get("cost") or {}).get("total_cost_usd")
    if isinstance(cost, (int, float)) and cost > 0:
        parts.append("\033[2m$%.2f\033[0m" % cost)

    # Low-priority tail: dropped first if $COLUMNS is too narrow. `core` holds the
    # seat name + context bar built above -- never dropped, same as the Lodestar base
    # never drops folder/branch until every block's shrink_offer is spent first.
    core = parts
    tail = []
    seg = budget_segment()
    if seg:
        tail.append(seg)
    tail.append(closed_segment())

    # $COLUMNS is set by Claude Code itself in the status-line child's own environment
    # (never inherited from a shell -- base.sh's own comment on this, confirmed live);
    # 80 is the same fallback Lodestar's base.sh uses (WIDTH=${COLUMNS:-80}).
    try:
        width = int(os.environ.get("COLUMNS") or 80)
    except ValueError:
        width = 80
    shown = list(core)
    for extra in tail:
        candidate = shown + [extra]
        if _visible_len("  ".join(candidate)) <= width or not shown:
            shown = candidate
    if room and room < win:                # last claim on the width: the model's own window, beside the context
        candidate = list(shown)
        candidate[context_at] += " \033[2m(window %s)\033[0m" % human(win)
        if _visible_len("  ".join(candidate)) <= width:
            shown = candidate
    print("  ".join(shown))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        # A status line must never wedge the prompt.
        print("")
        sys.exit(0)
