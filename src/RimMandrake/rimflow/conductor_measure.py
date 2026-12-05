#!/usr/bin/env python3
"""conductor_measure.py - the Conductor review's measures over any date range (step 7 of the rebuild plan).

The gather scripts of the 2026-12-04 review (design/specs/2026-12-04-conductor-review/packet/gather_scripts.md) were
fixed to the review week. This program takes their measures again for any range. Page:
design/specs/2026-12-04-pipeline-stops/boundary.md. Item RIMMANDRAKE_BUILD_CONDUCTOR_REBUILD_STEPS_FOUR_A_SIX_AND_SEVEN.

    conductor_measure.py kinds   [--since D] [--until D] [--log P]   Conductor log entries by kind
    conductor_measure.py needs   [--since D] [--until D] [--log P]   NEEDS CONDUCTOR lines by cause: lines, unique items
    conductor_measure.py windows [--since D] [--until D] [--dir P]   the Conductor windows: count, life, inputs, launches

D is a Pacific day YYYY-MM-DD (--until takes the whole day) or an ISO time. Exit 0 read; 2 could not look (the cause
named). A range with no entry prints 0 entries: a measured zero, never a could-not-look.
"""
import argparse
import collections
import datetime as dt
import glob
import json
import os
import re
import statistics
import sys
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
LOG = os.environ.get("RM_CONDUCTOR_LOG", "/mnt/d/ClaudeWork/rimmandrake/conductor/log.md")
WINDOWS = os.environ.get("RM_CONDUCTOR_TRANSCRIPTS", os.path.expanduser("~/.claude/projects/-home-mandrake-rm-bench"))
HARD_LINE = 400000      # the owner's restart line (tokens); a window that reached it is counted, not judged
UTC = dt.timezone.utc
PST = dt.timezone(dt.timedelta(hours=-8))


# ---- the Conductor log (the review's logparse2.py, with a range) --------------------------------------------------

FORMS = [
    ("prog", re.compile(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ) — (.*)")),
    ("dashutc", re.compile(r"^- (\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d)?Z) (.*)")),
    ("hdr", re.compile(r"^## (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ) (.*)")),
    ("hdrpst", re.compile(r"^## (\d{4}-\d\d-\d\d \d{1,2}:\d\d(?: (?:AM|PM))? PST) (.*)")),
    ("pst", re.compile(r"^-? ?(\d{4}-\d\d-\d\d \d{1,2}:\d\d (?:AM|PM) PST) — (.*)")),
    ("pst2", re.compile(r"^(\d{1,2}:\d\d (?:AM|PM) PST \d{4}-\d\d-\d\d) (.*)")),
]


def parse_ts(s):
    for f in ("%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%MZ"):
        try:
            return dt.datetime.strptime(s, f).replace(tzinfo=UTC)
        except ValueError:
            pass
    for f in ("%Y-%m-%d %I:%M %p PST", "%I:%M %p PST %Y-%m-%d", "%Y-%m-%d %H:%M PST"):
        try:
            return dt.datetime.strptime(s, f).replace(tzinfo=PST).astimezone(UTC)
        except ValueError:
            pass
    return None


def day_bound(s, end=False):
    """'2026-11-27' (a Pacific day; --until takes the whole day) or an ISO time -> aware UTC datetime."""
    if s is None:
        return None
    if re.fullmatch(r"\d{4}-\d\d-\d\d", s):
        d = dt.datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=ZoneInfo("America/Los_Angeles"))
        return (d + dt.timedelta(days=1) if end else d).astimezone(UTC)
    t = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    return (t if t.tzinfo else t.replace(tzinfo=UTC)).astimezone(UTC)


def entries(lines, since=None, until=None):
    """-> the log's entries in [since, until): an entry starts at a line in one of the FORMS; every other line continues
    the entry above it."""
    out, cur = [], None
    for line in lines:
        line = line.rstrip("\n")
        hit = None
        for form, rx in FORMS:
            m = rx.match(line)
            if m:
                ts = parse_ts(m.group(1))
                if ts:
                    hit = (form, ts, m.group(2))
                    break
        if hit:
            cur = {"form": hit[0], "ts": hit[1], "body": hit[2], "text": line}
            out.append(cur)
        elif cur is not None:
            cur["text"] += "\n" + line
    return [e for e in out if (since is None or e["ts"] >= since) and (until is None or e["ts"] < until)]


def kind(e):
    b = e["body"]
    if e["form"] == "prog":
        m = re.match(r"([A-Z][A-Z0-9 ,/\-]+?)(?:\s*\(|:|\s—|\.)", b)
        return m.group(1).strip() if m else "OTHER"
    if e["form"] in ("hdr", "hdrpst"):
        m = re.match(r"([A-Z][A-Z0-9 \-]+)", b)
        return "## " + (m.group(1).strip() if m else b[:40])
    if e["form"] == "pst2":
        return "STATE FOR THE NEXT WINDOW" if "STATE FOR THE NEXT WINDOW" in b else "CONDUCTOR NOTE"
    if e["form"] == "pst":
        m = re.match(r"([A-Z][A-Z0-9 \-]+?)(?:\s*\(|:|\.|\s\d)", b)
        return "PST: " + (m.group(1).strip() if m else b.split(" ")[0])
    return "NOTE"


NEED = re.compile(r"^NEEDS CONDUCTOR \(([^)]*)\)\s*(.*)", re.S)
CAUSES = [      # (cause, pattern on the line's body): the first that matches names the cause
    ("check holds, close refused", re.compile(r"outcome check (?:\S+ )?holds|holds, but `rimflow close` refused")),
    ("check still fails", re.compile(r"still fails")),
    ("no check and no route", re.compile(r"neither an outcome check nor a route")),
    ("outside-review branch not landed", re.compile(r"outside-review branch .* is not landed")),
    ("a Codex or Gemini job ended", re.compile(r"rm-(?:codex|gemini)-job")),
]
ITEM = re.compile(r"\b((?:[A-Z][A-Z0-9]*_){2,}[A-Z0-9]+)\b")


def need_cause(source, body):
    for name, rx in CAUSES:
        if rx.search(body):
            return name
    return "other: %s" % source


def needs(es):
    """-> [(cause, lines, unique items, sources)] most lines first, over the NEEDS CONDUCTOR entries of `es`."""
    lines, items, srcs = collections.Counter(), collections.defaultdict(set), collections.defaultdict(collections.Counter)
    for e in es:
        m = NEED.match(e["body"])
        if not m:
            continue
        c = need_cause(m.group(1), m.group(2))
        lines[c] += 1
        srcs[c][m.group(1)] += 1
        im = ITEM.search(m.group(2))
        items[c].add(im.group(1) if im else m.group(2)[:60])
    return [(c, n, len(items[c]), dict(srcs[c])) for c, n in lines.most_common()]


def _read_log(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.readlines()


# ---- the Conductor windows (the review's extract.py and win_summary.py, with a range) ---------------------------------

LAUNCH = re.compile(r"(detached_helper\.py launch|fast_add\.py open)([^\n;|&]*)")
WAKE = "wake. Fresh CONDUCTOR"    # the fresh-launch prompt: nobody typed it (the review's owner_msgs.py rule)


def launch_count(cmd):
    """-> the launch commands written in one Bash command (the review's rule: one per occurrence, not --dry-run or
    --help; the command cut at 3,000 characters as the review's extract.py cut it)."""
    head = cmd[:3000]   # cut-ok: the review's own rule (extract.py kept 3,000 characters), so the counts compare
    return sum(1 for m in LAUNCH.finditer(head) if "--dry-run" not in m.group(2) and "--help" not in m.group(2))


def window(path, peers, since=None, until=None):
    """-> one window's figures over its records in [since, until), or None when it is a `claude -p` run (sdk) or has no
    record in the range."""
    import seat_restart as SR
    sdk, ts, ctx, his, other, launches = False, [], [], 0, 0, 0
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("promptSource") == "sdk" or r.get("entrypoint") == "sdk-cli":
                sdk = True
            if r.get("isSidechain") or not r.get("timestamp"):
                continue
            try:
                t = dt.datetime.fromisoformat(r["timestamp"].replace("Z", "+00:00"))
            except ValueError:
                continue
            if (since and t < since) or (until and t >= until):
                continue
            ts.append(t)
            q = SR._queued_as_user(r)
            rec = q if q is not None else r if r.get("type") == "user" and SR._is_input(r) else None
            if rec is not None:
                if SR._is_human_input(rec, peers) and not SR._text(rec).lstrip().startswith(WAKE):
                    his += 1
                else:
                    other += 1
            m = r.get("message") or {}
            if r.get("type") == "assistant":
                u = m.get("usage") or {}
                ctx.append(u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0)
                           + u.get("cache_creation_input_tokens", 0))
                for b in m.get("content") or []:
                    if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") == "Bash":
                        launches += launch_count(str((b.get("input") or {}).get("command") or ""))
    if sdk or not ts:
        return None
    return {"sid": os.path.basename(path)[:-6], "start": min(ts), "end": max(ts), "his": his, "other": other,
            "launches": launches, "ctx_max": max(ctx) if ctx else None}


def windows(d, since=None, until=None, peers=None):
    """-> [window figures] of every transcript in `d` with a record in the range. Raises OSError when `d` is absent."""
    if not os.path.isdir(d):
        raise OSError("no transcript folder %s" % d)
    if peers is None:
        import seat_restart as SR
        peers = SR.peer_names()
    out = []
    for p in sorted(glob.glob(os.path.join(d, "*.jsonl"))):
        if since and os.path.getmtime(p) < since.timestamp():
            continue
        w = window(p, peers, since, until)
        if w:
            out.append(w)
    return out


def window_lines(ws):
    life = [(w["end"] - w["start"]).total_seconds() / 3600 for w in ws]
    return ["%d Conductor windows with a record in the range" % len(ws),
            "%d reached the %d-token line" % (sum(1 for w in ws if (w["ctx_max"] or 0) >= HARD_LINE), HARD_LINE),
            "median life %s hours" % ("%.1f" % statistics.median(life) if life else "UNMEASURED (no window)"),
            "%d inputs that he did not send, against %d messages of his" % (sum(w["other"] for w in ws),
                                                                         sum(w["his"] for w in ws)),
            "%d launch commands typed in the windows (detached_helper.py launch, fast_add.py open)"
            % sum(w["launches"] for w in ws)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("kinds", "needs", "windows"):
        s = sub.add_parser(name)
        s.add_argument("--since", help="a Pacific day YYYY-MM-DD or an ISO time")
        s.add_argument("--until", help="a Pacific day (taken whole) or an ISO time")
        s.add_argument("--log", default=LOG)
        s.add_argument("--dir", default=WINDOWS, help="the Conductor window transcripts")
    a = ap.parse_args(argv)
    try:
        since, until = day_bound(a.since), day_bound(a.until, end=True)
        if a.cmd == "windows":
            ws = windows(a.dir, since, until)
            print("windows of %s in [%s, %s)" % (a.dir, a.since or "the start", a.until or "now"))
            for line in window_lines(ws):
                print("  " + line)
            return 0
        es = entries(_read_log(a.log), since, until)
    except (OSError, ValueError) as e:
        print("COULD NOT LOOK: %s: %s" % (type(e).__name__, e))
        return 2
    print("%d entries of %s in [%s, %s)" % (len(es), a.log, a.since or "the start", a.until or "now"))
    if a.cmd == "needs":
        for cause, n, u, src in needs(es):
            print("%4d lines %3d items | %s | %s" % (n, u, cause, ", ".join("%s %d" % kv for kv in sorted(src.items()))))
    else:
        for k, n in collections.Counter(kind(e) for e in es).most_common():
            print("%5d | %s" % (n, k))
    return 0


if __name__ == "__main__":
    sys.exit(main())
