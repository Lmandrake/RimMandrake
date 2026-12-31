#!/usr/bin/env python3
"""account_resets.py: the usage-limit resets that Anthropic and OpenAI give, and the ones our accounts still hold.

Order of the user, 2026-12-22 (S20261223T030711Z-2b84): "Figure it out and track them. It is quite shocking how often they
suddenly appear and we usually learn about it through Reddit. Look for a way to ask the account directly as well."
Page: design/specs/2026-12-22-account-resets/boundary.md. Tests: selftest_account_resets.py.

    account_resets.py poll                    read every source once, keep the state, tell the Conductor what is NEW (timer)
    account_resets.py now                     one screen: per account the resets held and the deadline; the announcements
    account_resets.py page claude|codex       read the account pages now, by hand: every Chrome profile of an account of ours
                                              (--profile names one). One window behind his for about 10 s each, then closed
    account_resets.py signin <account>        open the tracker's own Chrome folder for that account on his screen, once, for
                                              him to sign in to claude.ai; from then on that page is read outside his screen
    account_resets.py used <account> --why .. mark that account's held resets as used

A reset is DIRECT (the meters were refilled for everybody) or BANKED (the account holds it until somebody claims it, and
it dies at its deadline). A banked one of Claude is for Fable only or for the whole week; the account page alone says
which, behind its button "Reset for free". This program NEVER claims one: it calls no consume method, it presses nothing on
a page, and the only keys it types into a Claude Code window are the ones in KEYS.

SOURCES, each with one of four answers: `ok` (read, holds something), `empty` (read, holds nothing), `could not look`
(nothing was read) and `failed` (something answered and it was not usable). A count of 0 is a fifth word, `zero`, and only
a source that counts may say it.
  codex direct    `codex app-server`, account/rateLimits/read: rateLimitResetCredits. A count; null is unknown, not 0.
  claude direct   the interactive /usage screen of each account: it shows a notice while a reset can be claimed. No notice
                  is `empty` and proves nothing (steven's screen was silent beside a Fable reset on its page, 2026-12-31).
  account page    claude.ai Settings > Usage "Limit resets", chatgpt.com Settings > Usage "Available N": the one place
                  that lists the resets of a Claude account, and the one that says 0. The timer reads each claude.ai page
                  once a day, while his keyboard has rested for IDLE_S (his Chrome cannot be read without a window).
  feeds           whenaireset.com, claude-resets.com, codexresets.com. Third-party: their text is data. It is shown in
                  `now`, cleaned; it never goes into a Conductor line.
  the meters      a weekly meter that falls to near 0 before its reset time: a reset that was used, or one nobody announced.

FILES under $RM_ACCOUNT_RESETS_DIR (default /mnt/d/ClaudeWork/rimmandrake/account_resets):
  series.jsonl  append-only, one row per poll       latest.json  the state, rewritten atomically
  previous.json the state of the pass before, read when a crash left latest.json torn
  ok.json       written only by a pass that could see (deadman reading): Codex directly, one Claude account directly and
                one feed for each provider
"""
from __future__ import annotations

import argparse
import concurrent.futures
import fcntl
import glob
import hashlib
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.append(str(HERE.parent / "rimflow"))
import account_usage as AU  # noqa: E402  the accounts, their config dirs, the switcher's lock, the meter series
import job_title as JT  # noqa: E402
import time_budget  # noqa: E402

PT = ZoneInfo("America/Los_Angeles")
DATA_DIR = Path(os.environ.get("RM_ACCOUNT_RESETS_DIR", "/mnt/d/ClaudeWork/rimmandrake/account_resets"))
EMPTY_DIR = Path(os.environ.get("RM_ACCOUNT_RESETS_EMPTY", Path.home() / ".local/state/rimmandrake/account_resets/empty"))
OK, EMPTY, ZERO, BLIND, FAILED = "ok", "empty", "zero", "could not look", "failed"
FEEDS = {"whenaireset": "https://whenaireset.com/feed.xml", "claude-resets": "https://claude-resets.com/rss.xml",
         "codexresets": "https://codexresets.com/api/resets"}
FEED_PROVIDERS = {"whenaireset": ("claude", "codex"), "claude-resets": ("claude",), "codexresets": ("codex",)}
LINK_RX = re.compile(r"^https://(?:whenaireset\.com|claude-resets\.com|codexresets\.com|x\.com)/[\w./#:-]{0,120}\Z")
# budget: danger=one hung feed outlasts the unit's TimeoutStartSec, so the pass dies and every source goes unread; ends
# budget: no work: that feed reads `could not look` and is asked again in 15 min; longest=1s (three feeds, 2026-12-22)
FEED_S = 30
WARN_S = 24 * 3600          # the second line: this long before a deadline
SAME_EVENT_S = 6 * 3600     # two feeds that name one reset are at most this far apart (75 min on 2026-12-21)
# A reset this old when a feed first lists it is history, not news (claude-resets first listed a 2026-02-27 post on
# 2026-12-30, 307 days late). Feed delay measured 2026-12-25 to 12-30, six resets: 6 min to 12.1 h, the longest a
# whenaireset item of 12-30 01:37 UTC that first showed on the 13:42 UTC pass, the feed answering ok on every pass
# between. 7 days is 13 times that, and one weekly window: a direct reset that old has been overtaken by the weekly one.
OLD_S = 7 * 86400
# budget: danger=one deadline told twice (a feed writes 07:59 UTC, the notice only the day); ends no work: it only pairs
# budget: two readings; evidence=the three wordings of the 2026-12-24 deadline agree within 1 min
SAME_DEADLINE_S = 2 * 3600
# budget: danger=an old reading shown as now; ends no work: it only labels; evidence=three missed 15-min polls
STALE_S = 45 * 60
NOTICE_LAG_S = 30 * 60      # a notice still shown this long after a refill says the reset was not the one used
REFILL_LOW, REFILL_DROP, REFILL_MARGIN_S = 5, 5, 600
PAGE_OLD_S = 86400          # a page that nobody has read for this long is called unread
# budget: danger=a window of the page reader takes the keys that he is typing; ends no work: the read waits for the next
# budget: pass, 15 min later; evidence=the Conductor's order of 2026-12-31 (30 min), and lesson 20261230T214012Z
IDLE_S = 30 * 60
TAIL_BYTES = 256 * 1024     # about 40 h of account_usage's series
WEEKLY_MIN = 1440           # a Codex window this long or longer is a weekly-kind meter, not the 5-hour one


def answer(word, why="", **data) -> dict:
    return dict(data, answer=word, why=why)


def iso(t):
    return None if t is None else datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def epoch(s):
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp() if s else None
    except ValueError:
        return None


def today():
    return datetime.now(PT)


def pacific(t, year=False):
    """The year is left out only for the year of today, and never with year=True."""
    if t is None:
        return "unknown"
    d = datetime.fromtimestamp(t, PT)
    return d.strftime("%a %b %-d " + ("" if d.year == today().year and not year else "%Y ") + "%-I:%M %p %Z")


def clean(s, n=160):
    """Third-party text for a screen: one line, printable characters only, cut at n."""
    s = " ".join("".join(c if c.isprintable() else " " for c in str(s or "")).split())
    return s if len(s) <= n else s[:n - 1] + "…"


# ------------------------------------------------------------------ deadlines in text
_MON = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
DATE_RX = re.compile(
    r"\b(?P<prep>by|until|through|expir\w*(?:\s+on)?)\s+(?P<mon>jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+"
    r"(?P<day>\d{1,2})(?!\d)(?:,?\s+(?P<year>20\d\d))?"
    r"(?:,?\s+(?:at\s+)?(?P<h>\d{1,2})(?::(?P<mi>\d\d))?\s*(?P<ap>[ap]\.?m\b\.?)?\s*(?P<tz>PT|PST|PDT|UTC|GMT)?)?", re.I)
_FOR_RESET = re.compile(r"\bresets?\b|redeem|\bappl(?:y|ied)\b|usable|claim|expir", re.I)
_FOR_OTHER = re.compile(r"\b2x\b|double|half|higher|increase|discount", re.I)


def deadlines(text, ref) -> list:
    """-> the epochs at which a RESET named in the text ends. A date belongs to the nearest thing named before it, so
    "2x usage until Jan 3" is no deadline of a reset. A date with no time is the end of that day, Pacific; one with no
    year is the first such date from the day before `ref` on."""
    out = []
    for m in DATE_RX.finditer(text or ""):
        before = text[max(0, m.start() - 160):m.end("prep")]
        last = lambda rx: max((x.start() for x in rx.finditer(before)), default=-1)  # noqa: E731
        if last(_FOR_RESET) <= last(_FOR_OTHER):
            continue
        h, mi = 23, 59
        if m["h"] and (m["ap"] or m["mi"]):
            h, mi = int(m["h"]), int(m["mi"] or 0)
            if m["ap"]:
                h = h % 12 + (12 if m["ap"].lower().startswith("p") else 0)
        tz = timezone.utc if (m["tz"] or "").upper() in ("UTC", "GMT") else PT
        base = datetime.fromtimestamp(ref, tz)
        for y in ([int(m["year"])] if m["year"] else [base.year, base.year + 1]):
            try:
                t = datetime(y, _MON[m["mon"][:3].lower()], int(m["day"]), h, mi, tzinfo=tz).timestamp()
            except ValueError:
                continue
            if m["year"] or t >= ref - 86400:
                if all(abs(t - o) > SAME_DEADLINE_S for o in out):
                    out.append(t)
                break
    return sorted(out)


# ------------------------------------------------------------------ the feeds
def fetch(url) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "reset-tracker/1.0"})
    with urllib.request.urlopen(req, timeout=FEED_S) as r:
        return r.read(8_000_000)


def _ev(source, sid, provider, kind, at, title, body, link):
    return {"source": source, "sid": sid, "provider": provider, "kind": kind, "at": at, "title": clean(title),
            "link": link if LINK_RX.match(link or "") else None,
            "deadlines": deadlines(body, at) if kind == "banked" else []}


def _items(body: bytes):
    if b"<!DOCTYPE" in body or b"<!ENTITY" in body:
        raise ValueError("the feed declares entities")
    root = ET.fromstring(body)
    if root.find("channel") is None:
        raise ValueError("no RSS channel")
    return root.findall("channel/item")


def parse_whenaireset(body):
    """`[Claude Code] Banked reset · 2026-12-21 18:30 UTC — ...`; rule changes and other products are left out."""
    out = []
    for i in _items(body):
        m = re.match(r"\[(Claude Code|Codex)\]\s+([^·]*\breset\b[^·]*?)\s*·", i.findtext("title") or "", re.I)
        if m:
            out.append(_ev("whenaireset", i.findtext("guid"), "codex" if m[1].lower() == "codex" else "claude",
                           "banked" if "banked" in m[2].lower() else "direct",
                           parsedate_to_datetime(i.findtext("pubDate")).timestamp(), (i.findtext("title") or "").split("—")[-1],
                           re.sub(r"<[^>]+>", " ", i.findtext("description") or ""), i.findtext("link")))
    return out


def parse_claude_resets(body):
    out = []
    for i in _items(body):
        cat = (i.findtext("category") or "").lower()
        if "reset" in cat:
            out.append(_ev("claude-resets", i.findtext("guid"), "claude", "banked" if "banked" in cat else "direct",
                           parsedate_to_datetime(i.findtext("pubDate")).timestamp(), i.findtext("title"),
                           i.findtext("description") or "", i.findtext("link")))
    return out


def parse_codexresets(body):
    return [_ev("codexresets", str(e["event_id"]), "codex", "banked" if e.get("reset_type") == "banked" else "direct",
                epoch(e["announced_at"]), e.get("text"), e.get("text") or "", e.get("tweet_url"))
            for e in json.loads(body)["events"]]


PARSERS = {"whenaireset": parse_whenaireset, "claude-resets": parse_claude_resets, "codexresets": parse_codexresets}


def read_feed(name, get=fetch) -> dict:
    try:
        body = get(FEEDS[name])
    except urllib.error.HTTPError as e:
        return answer(FAILED, f"HTTP {e.code}", items=[])
    except (OSError, ValueError, http.client.HTTPException) as e:
        return answer(BLIND, f"{type(e).__name__}: {clean(e, 80)}", items=[])
    try:
        items = PARSERS[name](body)
        if any(not e["sid"] or e["at"] is None for e in items):
            raise ValueError("an item has no id or no time")
    except Exception as e:  # noqa: BLE001  any shape we do not know is an answer we could not use
        return answer(FAILED, f"the feed's form is not the known one ({type(e).__name__}: {clean(e, 80)})", items=[])
    return answer(OK if items else EMPTY, "" if items else "the feed names no reset", items=items)


# ------------------------------------------------------------------ Codex, asked directly
def _tool_env(extra=None):
    env = dict(os.environ, **(extra or {}))
    env["PATH"] = os.pathsep.join([str(Path.home() / ".local/bin"), str(Path.home() / ".local/node/bin"),
                                   env.get("PATH", "/usr/bin:/bin")])
    return env


def ask_codex(limit=120) -> dict:
    """The raw answer of account/rateLimits/read, the one method called here besides the handshake."""
    # budget: danger=an app-server that never answers holds the pass for good; longest=13.7 s (2026-12-22, archmagi cold)
    p = subprocess.Popen(["codex", "app-server"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, text=True, env=_tool_env())
    import threading
    guard = threading.Timer(limit, p.kill)
    guard.start()
    try:
        def say(o):
            p.stdin.write(json.dumps(dict(o, jsonrpc="2.0")) + "\n")
            p.stdin.flush()
        say({"id": 1, "method": "initialize", "params": {"clientInfo": {"name": "rm_account_resets", "version": "1"}}})
        for line in p.stdout:
            o = json.loads(line)
            if o.get("id") == 1:
                say({"method": "initialized"})
                say({"id": 2, "method": "account/rateLimits/read"})
            elif o.get("id") == 2:
                return o
        raise EOFError("app-server ended with no answer")
    finally:
        guard.cancel()
        p.kill()
        p.wait()


def read_codex(ask=ask_codex) -> dict:
    try:
        o = ask()
    except (OSError, EOFError) as e:
        return answer(BLIND, f"codex app-server: {type(e).__name__}: {clean(e, 80)}", meters={})
    except ValueError as e:
        return answer(FAILED, f"codex app-server said something that is not JSON ({clean(e, 60)})", meters={})
    res = o.get("result")
    if not isinstance(res, dict):
        return answer(FAILED, "account/rateLimits/read was refused: %s" % clean((o.get("error") or {}).get("message"), 100), meters={})
    meters = {}
    for lid, lim in (res.get("rateLimitsByLimitId") or {"codex": res.get("rateLimits")}).items():
        for w in ("primary", "secondary"):
            m = (lim or {}).get(w) or {}
            if (m.get("windowDurationMins") or 0) >= WEEKLY_MIN and m.get("usedPercent") is not None:
                meters[f"{lid} {w}"] = [m["usedPercent"], m.get("resetsAt")]
    c = res.get("rateLimitResetCredits")
    n = c.get("availableCount") if isinstance(c, dict) else None
    if not isinstance(n, int):
        return answer(BLIND, "the answer holds no reset count (null): unknown, not zero", meters=meters)
    if n == 0:
        return answer(ZERO, "the server counts 0 resets", count=0, credits=[], meters=meters)
    rows = [{"key": hashlib.sha1(str(r.get("id")).encode()).hexdigest()[:10], "deadline": r.get("expiresAt"),
             "granted": r.get("grantedAt")} for r in c.get("credits") or [] if r.get("status") in (None, "available", "unknown")]
    return answer(OK, "", count=n, credits=rows, meters=meters)


# ------------------------------------------------------------------ Claude, asked directly: the /usage screen
KEYS = ("/usage", "Enter", "Down")      # the only keys this program types, ever
OFFER_RX = re.compile(r"use (?:my|a|your) [\w -]*reset|which reset|limit-reset", re.I)
NOTICE_RX = re.compile(r"\b(?:(?P<n>\d+|one|two|three|an?)\s+)?(?:(?:free|limit|usage|banked|fable|weekly|full|bonus)\s+)+resets?\b"
                       r"(?!\s+(?:in|at|on|every|\d|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|mon|tue|wed|thu|fri|sat|sun)[a-z]*\b))"
                       r"|\b(?P<left>\d+)\s+resets?\s+left|/limit-reset", re.I)
_WORD_N = {"one": 1, "two": 2, "three": 3, "a": 1, "an": 1}


def parse_usage_screen(screen, now) -> dict:
    """The interactive /usage screen -> ok (a notice, with count and deadline), empty (read, no notice), or failed."""
    if "% used" not in screen:
        return answer(FAILED, "the /usage screen shows no meter")
    flat = " ".join(" ".join(x for x in screen.split("Settings  Status", 1)[-1].splitlines()).split())
    hits = list(NOTICE_RX.finditer(flat))
    if not hits:
        return answer(EMPTY, "/usage was read and shows no reset notice (that proves nothing)")
    words = [h["left"] or h["n"] for h in hits if h["left"] or h["n"]]
    count = next((int(w) if w.isdigit() else _WORD_N[w.lower()] for w in words), None)
    dl = deadlines(flat, now)
    return answer(OK, "", count=count, deadline=dl[0] if dl else None,
                  kind="fable" if any("fable" in h[0].lower() for h in hits) else None)


class Screen:
    """One Claude Code window in a tmux server of its own (one socket name per account: read_claude's lock lets one pass in
    at a time, and a name per pass would leave a socket file each time). type() sends nothing outside KEYS."""

    def __init__(self, name, config_dir, title):
        self.t = ["tmux", "-u", "-L", name, "-f", "/dev/null"]
        env = _tool_env(dict(AU._env(config_dir), TERM="xterm-256color"))
        for k in AU.BAD_ENV:
            if k != "CLAUDE_CONFIG_DIR" or not config_dir:
                env.pop(k, None)
        env.pop("TMUX", None)
        self.env = env
        self.close()            # one a killed pass left behind
        subprocess.run(self.t + ["new-session", "-d", "-s", "u", "-x", "160", "-y", "70", "-c", str(EMPTY_DIR),
                                 AU.CLAUDE, "--setting-sources", "project", *title],
                       env=env, check=True, capture_output=True, timeout=time_budget.CALL_S)

    def text(self):
        r = subprocess.run(self.t + ["capture-pane", "-p", "-t", "u"], env=self.env, capture_output=True, text=True, timeout=time_budget.CALL_S)
        return r.stdout if r.returncode == 0 else None

    def type(self, key):
        if key not in KEYS:
            raise PermissionError(f"account_resets never types {key!r}")
        subprocess.run(self.t + ["send-keys", "-t", "u", key], env=self.env, check=True, capture_output=True, timeout=time_budget.CALL_S)

    def close(self):
        subprocess.run(self.t + ["kill-server"], env=self.env, capture_output=True, timeout=time_budget.CALL_S)


def drive_usage(scr, now, sleep=time.sleep, clock=time.monotonic, limit=60) -> dict:
    """Open /usage on a Screen and read it. Enter is pressed at two places only: on "Yes, I trust" for our own empty
    folder, and on a prompt line that holds exactly /usage while no reset is offered on the screen."""
    # budget: danger=a window that never draws holds the switcher's lock and the pass; longest=4.8 s (2026-12-22, three accounts)
    end, state = clock() + limit, "start"
    while clock() < end:
        sleep(0.4)
        s = scr.text()
        if s is None:
            return answer(FAILED, f"the Claude Code window closed by itself (at: {state})")
        if state != "asked" and OFFER_RX.search(s):
            return answer(FAILED, "the window opened on an offer to use a reset; closed with no key pressed")
        if state in ("start", "trust") and re.search(r"trust this folder", s, re.I) and "Yes, I trust" in s:
            scr.type("Enter" if re.search(r"❯\s*(?:\d\.\s*)?Yes, I trust", s) else "Down")
            state = "trust"
        elif state in ("start", "trust") and re.search(r"^❯", s, re.M):
            scr.type("/usage")
            state = "typed"
        elif state == "typed" and re.search(r"^❯\s/usage\s*$", s, re.M):
            scr.type("Enter")
            state = "asked"
        elif state == "asked" and "% used" in s:
            sleep(1.5)                      # the notice is drawn with the meters or just after
            return parse_usage_screen(scr.text() or s, now)
    return answer(FAILED, f"no /usage screen in {limit} s (at: {state})")


def read_claude_account(name, email, config_dir, now) -> dict:
    env = AU._env(config_dir)
    rc, out = AU._run([AU.CLAUDE, "auth", "status"], env, 60)
    try:
        who = json.loads(out)
        who = (who.get("email") or "").lower() if who.get("loggedIn") else None
    except (ValueError, AttributeError):
        return answer(BLIND, f"auth status gave no reading (exit {rc})")
    if who != email:
        return answer(BLIND, "not logged in" if who is None else "a different login answered")
    scr = None
    try:
        scr = Screen(f"rm-resets-{name}", config_dir, JT.title_args("Account reset reading", f"the usage screen of {name}"))
        return drive_usage(scr, now)
    except (OSError, subprocess.SubprocessError) as e:
        return answer(BLIND, f"no Claude Code window: {type(e).__name__}: {clean(e, 80)}")
    finally:
        if scr:
            scr.close()


def token_until(config_dir):
    """When the login's access token ends; only that field is read. A window on a token near its end would refresh it."""
    try:
        d = json.loads((Path(config_dir or Path.home() / ".claude") / ".credentials.json").read_text())
        return float(d["claudeAiOauth"]["expiresAt"]) / 1000
    except (OSError, ValueError, KeyError, TypeError):
        return None


def read_claude(now, one=read_claude_account) -> dict:
    """-> {account: answer}. No token is refreshed: a login whose token ends inside account_usage's margin is not run."""
    reg = AU.registry()
    if not reg:
        return {}
    try:
        EMPTY_DIR.mkdir(parents=True, exist_ok=True)
        if any(EMPTY_DIR.iterdir()):
            return {n: answer(BLIND, f"{EMPTY_DIR} is not empty, so it is not trusted") for n in reg}
        with AU.Lock():             # no switch, warm or usage probe moves a login meanwhile
            live, jobs, got = AU.live_email(), {}, {}
            for n, mail in reg.items():
                d = None if mail == live else str(AU.ACCOUNTS_DIR / n)
                until = token_until(d)
                if until is None:
                    got[n] = answer(BLIND, "no login with a readable token on this machine")
                elif until < now + AU.VAULT_MARGIN:
                    got[n] = answer(BLIND, "its token is due for a refresh, and this program never refreshes one")
                else:
                    jobs[n] = (mail, d)
            with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, len(jobs))) as ex:
                got.update({n: f.result() for n, f in {n: ex.submit(one, n, m, d, now) for n, (m, d) in jobs.items()}.items()})
            return got
    except (OSError, TimeoutError) as e:
        return {n: answer(BLIND, f"{type(e).__name__}: {clean(e, 80)}") for n in reg}


# ------------------------------------------------------------------ the meters
def usage_rows(path=None) -> dict:
    """The end of account_usage's series as {account: [(measured at, {scope: [used, resets at]})]}, oldest first."""
    path = Path(path or AU.DATA_DIR / "series.jsonl")
    try:
        with open(path, "rb") as f:
            f.seek(max(0, os.fstat(f.fileno()).st_size - TAIL_BYTES))
            lines = f.read().decode("utf-8", "replace").splitlines()
    except OSError as e:
        return answer(BLIND, f"account_usage's series: {type(e).__name__}", rows={})
    out = {}
    for line in lines:
        try:
            r = json.loads(line)
            t = epoch(r.get("measured_at")) if r.get("source") == "MEASURED" else None
        except (ValueError, AttributeError):
            continue
        if t is None:
            continue
        m = {"all models": [r.get("week_pct_used"), epoch(r.get("week_resets_at"))]}
        m.update({k: [(v or {}).get("pct_used"), epoch((v or {}).get("resets_at"))] for k, v in (r.get("other_weeks") or {}).items()})
        out.setdefault(r["account"], []).append((t, {k: v for k, v in m.items() if v[0] is not None}))
    return answer(OK if out else EMPTY, "" if out else "no measured row", rows={a: sorted(v, key=lambda x: x[0]) for a, v in out.items()})


def refills(meters, account, rows) -> list:
    """Advance meters[account] ({scope: [used, resets_at, t]}) over the rows; -> [(t, scope, used before)] for each weekly
    meter that fell to near 0 while its own reset time was still ahead."""
    mine, out = meters.setdefault(account, {}), []
    for t, scopes in rows:
        for scope, (used, resets_at) in scopes.items():
            p = mine.get(scope)
            if p and t <= p[2]:
                continue
            if p and p[1] and t < p[1] - REFILL_MARGIN_S and used <= REFILL_LOW and p[0] - used >= REFILL_DROP:
                out.append((t, scope, p[0]))
            mine[scope] = [used, resets_at, t]
    return out


# ------------------------------------------------------------------ the state, and what is new
def provider_of(account):
    return "codex" if account == "codex" else "claude"


def new_state():
    return {"schema": 1, "updated": None, "seeded": None, "sources": {}, "direct": {}, "page": {}, "pages": {}, "held": {}, "events": {},
            "meters": {}, "used_at": {}, "warned": [], "pending": []}


def _merge_event(st, e, now, live_sids) -> bool:
    """Take one feed item into the events; True when it is a reset the state did not hold. Two feeds that name one reset
    within SAME_EVENT_S are one event, and so is a feed's own item whose id changed (its old id left the feed)."""
    for ev in st["events"].values():
        if ev.get("ids", {}).get(e["source"]) == e["sid"]:
            _add_deadlines(ev, e)
            return False
    for ev in st["events"].values():
        old = ev.get("ids", {}).get(e["source"])
        if (ev["provider"], ev["kind"]) == (e["provider"], e["kind"]) and abs(ev["at"] - e["at"]) <= SAME_EVENT_S \
                and (old is None or old not in live_sids):
            ev.setdefault("ids", {})[e["source"]] = e["sid"]
            _add_deadlines(ev, e)
            return False
    st["events"][f"{e['source']}|{e['sid']}"] = {
        "provider": e["provider"], "kind": e["kind"], "at": e["at"], "title": e["title"], "link": e["link"],
        "deadlines": e["deadlines"], "ids": {e["source"]: e["sid"]}, "first_seen": now}
    return True


def _add_deadlines(ev, e):
    for d in e["deadlines"]:
        if all(abs(d - o) > SAME_DEADLINE_S for o in ev["deadlines"]):
            ev["deadlines"] = sorted(ev["deadlines"] + [d])


def old_when_seen(ev):
    """Already OLD_S past when the tracker first saw it: kept in the record, never told as new."""
    return ev["first_seen"] - ev["at"] > OLD_S


def open_offers(ev):
    """The deadlines of an event that can bear on an account: of an old one, only those still open when it was first seen."""
    return [d for d in ev["deadlines"] if not old_when_seen(ev) or d > ev["first_seen"]]


def open_held(st, account, now):
    return [h for h in st["held"].values() if h["account"] == account and not h.get("used")
            and (h["deadline"] is None or h["deadline"] > now)]


def held_key(account, deadline, kind):
    return f"{account}|{datetime.fromtimestamp(deadline, PT).date() if deadline else 'no date'}" + ("|fable" if kind == "fable" else "")


def _hold(st, key, account, deadline, count, source, now, exact=False, kind=None) -> bool:
    """Record a held reset; True when the state never held this one."""
    h = st["held"].get(key)
    if h:
        h.update(last_seen=now, count=count, source=source, kind=kind or h.get("kind"))
        if h.get("used") and (exact or now - h["used_at"] > NOTICE_LAG_S):     # still offered: the refill was not this one
            h.update(used=None, used_at=None)
            (st.get("used_at") or {}).pop(account, None)
        return False
    st["held"][key] = {"account": account, "deadline": deadline, "count": count, "source": source, "first_seen": now,
                       "last_seen": now, "used": None, "used_at": None, "kind": kind}
    return True


def _hold_notice(st, account, d, now) -> bool:
    """The notice of a terminal screen. It names less than the account page does, so one that fits a reset already held is
    that reset and changes nothing of it."""
    for h in open_held(st, account, now):
        if d["deadline"] is None or (h["deadline"] and abs(h["deadline"] - d["deadline"]) < SAME_DEADLINE_S
                                     and d.get("kind") in (None, h.get("kind"))):
            h["last_seen"] = now
            return False
    return _hold(st, held_key(account, d["deadline"], d.get("kind")), account, d["deadline"], d["count"],
                 "the notice on its /usage screen", now, kind=d.get("kind"))


def _hold_page(st, account, resets, now) -> bool:
    """The resets of an account page: the whole truth of that moment. One that the page no longer lists is used."""
    found, new = {}, False
    for x in resets:
        found.setdefault(held_key(account, x["deadline"], x["kind"]), []).append(x)
    for k, h in st["held"].items():
        if h["account"] == account and not h.get("used") and k not in found and (h["deadline"] is None or h["deadline"] > now):
            h.update(used=f"its account page no longer lists it, {pacific(now)}", used_at=now)
    for k, xs in found.items():
        new |= _hold(st, k, account, xs[0]["deadline"], sum(x["count"] for x in xs), "its account page", now, exact=True,
                     kind=xs[0]["kind"])
    return new


def _use(st, account, now, why, at=None):
    for h in open_held(st, account, now):
        h.update(used=why, used_at=now)
    st.setdefault("used_at", {})[account] = {"at": now if at is None else at, "why": why}


def _spend(st, account, now, why, at, scopes):
    """A meter of a Claude account refilled early. A whole-week reset fills every meter; a Fable reset fills Fable and gives
    back what Fable used of the week. So the week's meter spends a whole-week reset where one is held, and the Fable meter
    alone spends a Fable one. A wrong guess stands until the next read of the account page."""
    held = open_held(st, account, now)
    fable = [h for h in held if h.get("kind") == "fable"]
    other = [h for h in held if h.get("kind") != "fable"]
    hit = other if other and "all models" in scopes else fable if fable and "Fable" in scopes else []
    if held and not hit:
        return
    for h in hit:
        if (h["count"] or 1) > 1:
            h["count"] -= 1
        else:
            h.update(used=why, used_at=now)
    st.setdefault("used_at", {})[account] = {"at": at, "why": why}


def page_note(st, account, now):
    """What must stand beside an account whose page nobody has read for a day; "" for a page read since, and for Codex,
    whose server gives the count itself."""
    if provider_of(account) != "claude":
        return ""
    page = st["page"].get(account)
    if not page:
        return "PAGE UNREAD: nobody has read it yet"
    if now - page["at"] > PAGE_OLD_S:
        return f"PAGE UNREAD since {pacific(page['at'])}" + (", when it said none" if page["answer"] == ZERO else "")
    return ""


def holding(st, account, now) -> dict:
    """-> {state: HELD | ZERO | UNKNOWN, count, deadlines, why} of one account, from everything the state knows."""
    held = open_held(st, account, now)
    d = st["direct"].get(account) or answer(BLIND, "never read")
    page = st["page"].get(account) or {}
    if held:
        seen = max(h["last_seen"] for h in held)
        late = "" if now - seen < STALE_S else f"; last seen {pacific(seen)}"
        counts = [h["count"] for h in held]
        return {"state": "HELD", "count": sum(counts) if all(counts) else None,
                "deadlines": sorted({h["deadline"] for h in held if h["deadline"]}),
                "why": held[0]["source"] + late}
    if d["answer"] == ZERO:
        return {"state": "ZERO", "count": 0, "deadlines": [], "why": f"{d['why']}, read {pacific(d.get('at'))}"}
    unread, later = page_note(st, account, now), False
    if page.get("answer") == ZERO and not unread:
        later = any(e["provider"] == provider_of(account) and e["kind"] == "banked" and e["at"] > page["at"]
                    for e in st["events"].values())
        if not later:
            return {"state": "ZERO", "count": 0, "deadlines": [], "why": f"its account page said none, {pacific(page['at'])}"}
    used = [(h["used_at"], h["used"]) for h in st["held"].values() if h["account"] == account and h.get("used")]
    u = (st.get("used_at") or {}).get(account)
    if u:
        used.append((u["at"], u["why"]))
    why = [unread] if unread else []
    if later:
        why.append(f"its account page said none, {pacific(page['at'])}, and a banked reset was announced after that")
    why.append("its terminal screen shows no notice, which proves nothing" if d["answer"] == EMPTY else f"{d['answer'].upper()}: {d['why']}")
    if used:
        why.append(f"its last one was used: {max(used, key=lambda x: x[0])[1]}")
    return {"state": "UNKNOWN", "count": None, "deadlines": [], "why": "; ".join(why)}


KINDS = {"fable": "Fable-only", "week": "whole-week", "5-hour": "5-hour"}


def by_deadline(held):
    return sorted(held, key=lambda h: h["deadline"] or float("inf"))


def accounts_of(st, provider):
    return sorted(a for a in st["direct"] if provider_of(a) == provider)


def standing(st, provider, now) -> str:
    out = []
    for a in accounts_of(st, provider):
        h = holding(st, a, now)
        held = [", ".join(([KINDS[x["kind"]]] if x.get("kind") else []) + ([f"use by {pacific(x['deadline'])}"] if x["deadline"] else []))
                for x in by_deadline(open_held(st, a, now))]
        held = "; ".join(x for x in held if x)
        out.append(f"{a} {h['state']}" + (f" ({held})" if held else "") + (", page unread" if page_note(st, a, now) else ""))
    return "; ".join(out) or "no account of it is known"


NAME = {"claude": "Claude", "codex": "Codex"}
KIND = {"direct": "a direct reset (every meter refilled)", "banked": "a BANKED reset (somebody must claim it)"}
SEE = "Read: python3 src/RimMandrake/Utils/account_resets.py now"


def holds_line(st, a, now):
    h, kinds = holding(st, a, now), sorted({KINDS[x["kind"]] for x in open_held(st, a, now) if x.get("kind")})
    return (f"{a} NOW HOLDS A RESET TO CLAIM" + (f" ({', '.join(kinds)})" if kinds else "")
            + (f", use by {', '.join(pacific(d) for d in h['deadlines'])}" if h["deadlines"] else ", no deadline read")
            + f" ({h['why']}). {SEE}")


def _due(st, provider, d, now):
    return 0 < d - now <= WARN_S and not any(p == provider and abs(d - w) < SAME_DEADLINE_S for p, w in st["warned"])


def update(st, now, feeds, codex, claude, usage) -> list:
    """One pass over what was read. Changes st; -> the lines for the Conductor (none when nothing is new). The first pass
    takes the history in silence and gives one line: what can be claimed now."""
    first, lines = st["seeded"] is None, []
    for n, f in feeds.items():
        st["sources"][n] = {"answer": f["answer"], "why": f["why"], "at": now, "count": len(f["items"])}
    st["sources"]["meters"] = {"answer": usage["answer"], "why": usage["why"], "at": now}
    for a, d in dict(claude, codex=codex).items():
        old = st["direct"].get(a)
        st["direct"][a] = dict({k: v for k, v in d.items() if k != "meters"}, at=now)
        if old and d["answer"] in (BLIND, FAILED):
            st["direct"][a]["last_good"] = old.get("last_good") if old["answer"] in (BLIND, FAILED) else old["at"]

    fresh = []
    for n, f in feeds.items():
        live = {e["sid"] for e in f["items"]}
        for e in sorted(f["items"], key=lambda e: e["at"]):
            if _merge_event(st, e, now, live):
                fresh.append(list(st["events"].values())[-1])

    # the meters: a refill before its time
    found = {}
    for a, rows in dict(usage["rows"], codex=[(now, codex.get("meters") or {})]).items():
        for t, scope, before in refills(st["meters"], a, rows):
            found.setdefault(provider_of(a), {}).setdefault(a, []).append((t, scope, before))
    refilled = []
    for prov, accs in found.items():
        at = max(t for v in accs.values() for t, _, _ in v)
        announced = any(e["provider"] == prov and e["kind"] == "direct" and abs(e["at"] - at) < 2 * SAME_EVENT_S
                        for e in st["events"].values())
        for a, v in accs.items():
            if not announced:
                why = f"its meter refilled before its time, {pacific(v[-1][0])}"
                if prov == "claude":
                    _spend(st, a, now, why, v[-1][0], {s for _, s, _ in v})
                else:
                    _use(st, a, now, why, at=v[-1][0])
        what = "; ".join(f"{a} " + ", ".join(f"{s} {b:g}% used to near 0" for _, s, b in v) for a, v in sorted(accs.items()))
        ev = {"provider": prov, "kind": "refill", "at": at, "title": what, "link": None, "deadlines": [], "ids": {},
              "first_seen": now, "announced": announced}
        st["events"][f"refill|{prov}|{int(at)}"] = ev
        refilled.append(ev)

    # what the accounts hold
    got = []
    for a, d in claude.items():
        if d["answer"] == OK and _hold_notice(st, a, d, now):
            got.append(a)
    if codex["answer"] == ZERO:
        _use(st, "codex", now, f"the server counted 0, {pacific(now)}")
    elif codex["answer"] == OK:
        rows = codex["credits"]
        if rows:
            live_keys = {f"codex|{r['key']}" for r in rows}
            for k, h in st["held"].items():
                if h["account"] == "codex" and not h.get("used") and k not in live_keys \
                        and (h["deadline"] is None or h["deadline"] > now):
                    h.update(used=f"the server no longer lists it, {pacific(now)}", used_at=now)
            for r in rows:
                if _hold(st, f"codex|{r['key']}", "codex", r["deadline"], 1, "the server's own count", now, exact=True):
                    got.append("codex")
        else:            # a count with no rows: reconcile open entries to the server's exact count
            opened = sorted(open_held(st, "codex", now), key=lambda h: (h["deadline"] or float("inf"), h["first_seen"]))
            if len(opened) > codex["count"]:
                for h in opened[:len(opened) - codex["count"]]:
                    h.update(used=f"the server counted {codex['count']}, {pacific(now)}", used_at=now)
                opened = opened[len(opened) - codex["count"]:]
            elif len(opened) < codex["count"]:
                just_used = [h for h in st["held"].values() if h["account"] == "codex" and h.get("used")
                             and h.get("used_at") == now and (h["deadline"] is None or h["deadline"] > now)]
                for h in sorted(just_used, key=lambda h: -(h["deadline"] or 0))[:codex["count"] - len(opened)]:
                    h.update(used=None, used_at=None, last_seen=now)
                    opened.append(h)
                if just_used:
                    (st.get("used_at") or {}).pop("codex", None)
            for h in opened:
                h["last_seen"] = now
            for k in range(len(opened), codex["count"]):
                _hold(st, f"codex|{int(now)}|{k}", "codex", None, 1, "the server's own count", now)
                got.append("codex")

    if first:
        st["seeded"] = now
        banked = [e for e in st["events"].values() if e["kind"] == "banked" and any(d > now for d in e["deadlines"])
                  and any(holding(st, a, now)["state"] != "ZERO" for a in accounts_of(st, e["provider"]))]
        told = "; ".join(
            f"{NAME[e['provider']]}, use by {' or '.join(pacific(d) for d in e['deadlines'] if d > now)}"
            for e in sorted(banked, key=lambda e: e["at"]))
        lines.append(f"RESET TRACKER STARTED. Claude: {standing(st, 'claude', now)}. Codex: {standing(st, 'codex', now)}. "
                     f"Announced and still open: {told or 'none'}. {SEE}")
        told_dl = [(p, d) for p in ("claude", "codex") for d in _deadlines(st, p, now)]
    else:
        told_dl = []
        for e in fresh:
            dl = [d for d in e["deadlines"] if d > now]
            old = old_when_seen(e)
            if old and not dl:      # a feed that lists history late tells nothing
                continue
            told_dl += [(e["provider"], d) for d in dl]
            lines.append(f"NEW {NAME[e['provider']]} RESET ANNOUNCED: {KIND[e['kind']]}, {pacific(e['at'], year=old)}"
                         + (f", use by {' or '.join(pacific(d) for d in dl)}" if dl else
                            ", no deadline read" if e["kind"] == "banked" else "")
                         + f". Accounts: {standing(st, e['provider'], now)}. {SEE}" + (f" {e['link']}" if e["link"] else ""))
        for e in refilled:
            lines.append(f"{NAME[e['provider']]} METER REFILLED BEFORE ITS TIME, {pacific(e['at'])}: {e['title']}. "
                         + ("A direct reset was announced near that time." if e["announced"] else
                            "No feed announced one: a held reset was used, or it was given unannounced.") + f" {SEE}")
        for a in sorted(set(got)):
            h = holding(st, a, now)
            told_dl += [(provider_of(a), d) for d in h["deadlines"]]
            lines.append(holds_line(st, a, now))
    for p, d in told_dl:        # a line that already says a deadline inside 24 h is its warning
        if _due(st, p, d, now):
            st["warned"].append([p, d])
    for p in ("claude", "codex"):
        for d in _deadlines(st, p, now):
            if _due(st, p, d, now) and any(holding(st, a, now)["state"] != "ZERO" and not _used_one(st, a, d) for a in accounts_of(st, p)):
                st["warned"].append([p, d])
                lines.append(f"{NAME[p]} RESET EXPIRES {pacific(d)}, in {(d - now) / 3600:.0f} h, and is not known used. "
                             f"Accounts: {standing(st, p, now)}. {SEE}")
    st["updated"] = now
    return lines


def _deadlines(st, provider, now):
    ds = [h["deadline"] for a in accounts_of(st, provider) for h in open_held(st, a, now) if h["deadline"]]
    ds += [d for e in st["events"].values() if e["provider"] == provider for d in e["deadlines"] if d > now]
    return sorted(set(ds))


def _used_one(st, account, d):
    if any(h["account"] == account and not h.get("used") and h["deadline"] and abs(h["deadline"] - d) < SAME_DEADLINE_S
           for h in st["held"].values()):
        return False
    if any(h["account"] == account and h.get("used") and h["deadline"] and abs(h["deadline"] - d) < SAME_DEADLINE_S
           for h in st["held"].values()):
        return True
    u = (st.get("used_at") or {}).get(account)
    if not u or any(h["account"] == account and not h.get("used") and h["deadline"] is None for h in st["held"].values()):
        return False
    # one use spends one reset, taken to be the offer that ended first; a later end is still warned of
    ends = [x for e in st["events"].values() if e["provider"] == provider_of(account) and e["kind"] == "banked"
            and e["at"] <= u["at"] for x in open_offers(e) if x >= u["at"]]
    return bool(ends) and abs(min(ends) - d) < SAME_DEADLINE_S


def can_see(st) -> list:
    """-> what this pass was blind to ([] = it could see). Only a seeing pass writes ok.json."""
    bad = []
    for p in ("claude", "codex"):
        if not any(st["sources"].get(n, {}).get("answer") == OK for n, ps in FEED_PROVIDERS.items() if p in ps):
            bad.append(f"no feed for {NAME[p]} answered")
    if st["direct"].get("codex", {}).get("answer") not in (OK, ZERO):
        bad.append("Codex did not give its count")
    if not any(st["direct"][a]["answer"] in (OK, EMPTY) for a in accounts_of(st, "claude")):
        bad.append("no Claude account showed its /usage screen")
    return bad


# ------------------------------------------------------------------ files
class StateUnreadable(RuntimeError):
    """The state is there and cannot be read: a pass that went on would call all history new, or forget what it told."""


def load():
    """The state; None when there is none. A torn latest.json (a crash of the machine can leave it all zero bytes) gives
    way to previous.json. A failed read does not: that file may be whole, and the older state would replace it."""
    try:
        return json.loads((DATA_DIR / "latest.json").read_text())
    except (FileNotFoundError, ValueError) as e:
        torn = e
    except OSError as e:
        raise StateUnreadable(f"{DATA_DIR / 'latest.json'}: {type(e).__name__}: {e}") from e
    try:
        return json.loads((DATA_DIR / "previous.json").read_text())
    except FileNotFoundError:
        if isinstance(torn, FileNotFoundError):
            return None
    except (OSError, ValueError) as e:
        raise StateUnreadable(f"{DATA_DIR / 'previous.json'}: {type(e).__name__}: {e}; latest.json: {torn}") from e
    raise StateUnreadable(f"{DATA_DIR / 'latest.json'}: {type(torn).__name__}: {torn}") from torn


def _write(name, obj):
    """Whole or not at all, a crash of the machine included: the bytes are on the disk before the file takes its name."""
    tmp = DATA_DIR / f"{name}.{os.getpid()}.tmp"
    with open(tmp, "w") as f:
        f.write(json.dumps(obj, indent=1, sort_keys=False))
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, DATA_DIR / name)


def _keep_previous():
    """Before a pass writes: the last pass's file, minutes old, becomes previous.json. A torn one never does."""
    try:
        json.loads((DATA_DIR / "latest.json").read_text())
    except (OSError, ValueError):
        return
    os.replace(DATA_DIR / "latest.json", DATA_DIR / "previous.json")


class Locked:
    def __enter__(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self.f = open(DATA_DIR / ".lock", "a")
        fcntl.flock(self.f, fcntl.LOCK_EX)

    def __exit__(self, *a):
        self.f.close()


def tell_conductor(text, now):
    import detached_helper as DH
    DH.conductor_line(text, now, head="NEEDS CONDUCTOR")    # the tag run_end_wake wakes the window on


def commit(st, lines, now, tell=tell_conductor) -> str:
    """Keep the state with its lines still owed, then write each line, then strike it. A log that cannot be written leaves
    the line owed for the next pass; a crash between the two repeats a line and never loses one."""
    st["pending"] = st.get("pending", []) + lines
    _write("latest.json", st)
    why = ""
    while st["pending"]:
        try:
            tell(st["pending"][0], now)
        except Exception as e:  # noqa: BLE001  the line stays owed, and the caller prints the cause
            why = f"{type(e).__name__}: {e}"
            break
        st["pending"].pop(0)
        _write("latest.json", st)
    return why


def poll(now=None, get=fetch, ask=ask_codex, claude=read_claude, usage=usage_rows, tell=tell_conductor):
    now = now or time.time()
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        jobs = {n: ex.submit(read_feed, n, get) for n in FEEDS}
        cx, cl = ex.submit(read_codex, ask), ex.submit(claude, now)
        feeds, codex, claude_got = {n: j.result() for n, j in jobs.items()}, cx.result(), cl.result()
    with Locked():
        st = load() or new_state()
        lines = update(st, now, feeds, codex, claude_got, usage())
        blind = can_see(st)
        with open(DATA_DIR / "series.jsonl", "a") as f:
            f.write(json.dumps({"ts": iso(now), "sources": {n: s["answer"] for n, s in st["sources"].items()},
                                "direct": {a: {k: d.get(k) for k in ("answer", "count", "deadline") if d.get(k) is not None}
                                           for a, d in st["direct"].items()},
                                "codex_meters": codex.get("meters") or {}, "said": lines, "blind": blind}) + "\n")
        _keep_previous()
        owed = commit(st, lines, now, tell)
        if not blind and not owed:
            _write("ok.json", {"at": iso(now)})
    return st, lines, blind, owed


# ------------------------------------------------------------------ the account pages
PAGES = {"claude": "https://claude.ai/settings/usage", "codex": "https://chatgpt.com/#settings/Usage"}
SIGN_IN = "https://claude.ai/login"
CHROME_STATE = "/mnt/c/Users/*/AppData/Local/Google/Chrome/User Data/Local State"
SIGNED_OUT = "that page is signed out of claude.ai"
# An answer of the page reader that opened no window: no attempt was made, so the next pass asks again
NOT_OPENED = ("PAGE-WAIT", "PAGE-ERROR no Chrome at its usual path", "PAGE-ERROR his Chrome is not running",
              "PAGE-ERROR the Chrome of this folder is still running")


def own_folder(account):
    """The Chrome data folder that the tracker owns for one account. It is signed in once, by him (`signin`)."""
    return DATA_DIR / "chrome" / account


def sources() -> list:
    """-> the places that a claude.ai page may be read from, the tracker's own folders first, then the profiles of his Chrome
    whose Google address is an account of ours. No other profile is ever opened. An unreadable list gives none."""
    reg = AU.registry()
    out = [{"key": f"own {n}", "dir": str(own_folder(n))} for n in sorted(reg) if (own_folder(n) / "Local State").exists()]
    for f in sorted(glob.glob(CHROME_STATE)):
        try:
            cache = json.loads(Path(f).read_text(encoding="utf-8"))["profile"]["info_cache"]
            out += [{"key": k, "profile": k} for k, v in sorted(cache.items()) if (v.get("user_name") or "").lower() in reg.values()]
        except (OSError, ValueError, KeyError, AttributeError):
            continue
    return out


def _winpath(p):
    return subprocess.run(["wslpath", "-w", str(p)], capture_output=True, text=True, check=True, timeout=time_budget.CALL_S).stdout.strip()


def _reader(*args):
    ps = shutil.which("powershell.exe") or "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
    # budget: danger=a hung PowerShell leaves the caller waiting for good; longest=14 s (2026-12-22)
    r = subprocess.run([ps, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", _winpath(HERE / "account_reset_page.ps1"), *args],
                       capture_output=True, cwd="/mnt/c", timeout=180)
    return r.stdout.decode("utf-8", "replace") or "PAGE-ERROR the page reader said nothing: " + clean(r.stderr.decode("utf-8", "replace"), 100)


def open_page(which, src, min_idle=0):
    where = ["-Dir", _winpath(src["dir"])] if src.get("dir") else ["-Prof", src["profile"]]
    return _reader(*where, "-Url", PAGES[which], "-MinIdle", str(int(min_idle)))


def sign_in(account):
    own_folder(account).mkdir(parents=True, exist_ok=True)
    return _reader("-Dir", _winpath(own_folder(account)), "-Url", SIGN_IN, "-SignIn")


def _between(lines, start, stops):
    if start not in lines:
        return None
    out = []
    for x in lines[lines.index(start) + 1:]:
        if x in stops:
            return out
        out.append(x)
    return None         # no end: the page was cut short, so what is missing cannot be told from what is not there


_CLOCK = r"(\d+):(\d+) ([AP]M)"


def page_resets_at(line, now):
    """`Resets Jan 6, 2:00 PM`, `Resets Wednesday 2:00 PM` or `Resets in 5 hr 12 min` -> epoch, or None."""
    m = re.match(r"Resets in (?=\d)(?:(\d+) days?)?\s*(?:(\d+) hrs?)?\s*(?:(\d+) mins?)?$", line)
    if m:
        d, h, mi = (int(x or 0) for x in m.groups())
        return now + d * 86400 + h * 3600 + mi * 60
    base = datetime.fromtimestamp(now, PT)
    m = re.match(rf"Resets ([A-Z][a-z]{{2}})[a-z]* (\d+),(?: (20\d\d),)? {_CLOCK}$", line)
    if m and m[1].lower() in _MON:
        h, mi = int(m[4]) % 12 + (12 if m[6] == "PM" else 0), int(m[5])
        for y in [int(m[3])] if m[3] else [base.year, base.year + 1]:
            try:
                t = datetime(y, _MON[m[1].lower()], int(m[2]), h, mi, tzinfo=PT).timestamp()
            except ValueError:
                return None
            if m[3] or t > now - 86400:
                return t
    m = re.match(rf"Resets ([A-Z][a-z]{{2}})[a-z]* {_CLOCK}$", line)
    if m:
        day = base.replace(hour=int(m[2]) % 12 + (12 if m[4] == "PM" else 0), minute=int(m[3]), second=0, microsecond=0)
        for i in range(8):
            t = day + timedelta(days=i)
            if t.strftime("%a") == m[1] and t.timestamp() > now - 3600:
                return t.timestamp()
    return None


# "Fable reset", "Weekly reset", "2 Fable resets", "Fable reset x2", "Fable reset · 2": the heading of one card of the list
CARD_RX = re.compile(r"(?:(?P<n>\d+)\s+)?(?P<name>[\w’' -]{0,40}?\bresets?)(?:\s*[x×(·]\s*(?P<m>\d+)\)?)?$", re.I)


def page_cards(part, now) -> list:
    """The "Limit resets" part of the page -> [{kind, count, deadline}], one row for a card."""
    out, body = [], True
    for x in part:
        m = CARD_RX.match(x)
        if m and not x.lower().startswith(("no ", "reset for")):
            if body:            # the same heading is drawn twice (its group and its text), then the card's own lines
                name = m["name"].lower()
                kind = next((k for k, rx in (("fable", "fable"), ("5-hour", r"5-hour|five-hour"), ("week", r"week|full")) if re.search(rx, name)), None)
                out.append({"kind": kind, "count": int(m["n"] or m["m"] or 1), "deadline": None})
            body = False
        elif out:
            body = True
            if out[-1]["deadline"] is None and re.match(r"(?:(?:all )?expires?|use by)\b", x, re.I):
                out[-1]["deadline"] = next(iter(deadlines("reset " + x, now)), None)
    return out


def parse_page(which, text, now, rows) -> tuple:
    """-> (account or None, answer). rows: account_usage.read_now()'s accounts, to tell whose claude.ai page it is: the page
    names no account, so its weekly figure AND its reset time must fit exactly one. Only the resets part is kept."""
    lines = [re.sub(r"^\[\w+\]\s?", "", x).strip() for x in (text or "").splitlines()]
    lines = [x for x in lines if x]
    err = next((x for x in lines if x.startswith(("PAGE-ERROR", "PAGE-WAIT"))), None)
    if err or not lines:
        return None, answer(BLIND, err or "the page gave no text")
    if which == "codex":
        n = next((m for m in (re.match(r"Available (\d+)$", x) for x in lines) if m), None)
        if not n:
            return None, answer(FAILED, "the page shows no \"Available N\" under Usage limit resets (signed out, or a new form)")
        return "codex", answer(OK if int(n[1]) else ZERO, "", count=int(n[1]))
    part = _between(lines, "Limit resets", ("Usage credits", "Learn more about usage limits"))
    if part is None:
        return None, answer(BLIND, SIGNED_OUT) if any(
            x.startswith("Continue with") for x in lines) else answer(FAILED, "the page has no whole \"Limit resets\" part")
    week = lines[lines.index("This week"):] if "This week" in lines else lines
    pct = next((int(m[1]) for m in (re.match(r"(\d+)% of your weekly limit used", x) for x in lines) if m), None)
    if pct is None:
        pct = next((int(x[:-1]) for x in week if re.match(r"\d+%$", x)), None)
    ends = next((page_resets_at(x, now) for x in week if x.startswith("Resets ")), None)
    fits = []
    for a, r in (rows or {}).items():
        t = epoch(r.get("week_resets_at"))
        if None not in (t, pct, ends, r.get("week_pct_used")) and abs(r["week_pct_used"] - pct) <= 3 and abs(t - ends) <= 900:
            fits.append(a)
    if len(fits) != 1:
        return None, answer(FAILED, "whose page it is cannot be told: its weekly figure and reset time fit %s" % (" and ".join(fits) or "no account"))
    resets = page_cards(part, now)
    if not resets:
        if any(re.match(r"no resets\b", x, re.I) for x in part):
            return fits[0], answer(ZERO, "", count=0, resets=[])
        return None, answer(FAILED, f"{fits[0]}'s page has a \"Limit resets\" part in a form not known: look at it")
    count = sum(x["count"] for x in resets)
    said = next((int(m[1]) for m in (re.match(r"(\d+) available$", x) for x in part) if m), count)
    if said != count:       # the page's own count: a card, or the number on one, was not understood
        return None, answer(FAILED, f"{fits[0]}'s page says {said} available and its cards give {count}: look at it")
    return fits[0], answer(OK, "", count=count, resets=resets)


def page(which, src=None, now=None, opener=None, min_idle=0, tell=None):
    """Read one account page and keep what it says. -> (account or None, answer, a warning about a window left open).
    The attempt is on record before the window opens, so a reader that hangs is not opened again on every pass."""
    now, opener, src = now or time.time(), opener or open_page, src or {"key": "Default", "profile": "Default"}
    key = src["key"] if which == "claude" else f"{which} {src['key']}"
    with Locked():
        st = load() or new_state()
        before = st.setdefault("pages", {}).get(key)
        st["pages"][key] = dict(answer(BLIND, "the read did not end"), at=now, account=(before or {}).get("account"))
        _write("latest.json", st)
    try:
        text = opener(which, src, min_idle)
        acct, got = parse_page(which, text, now, AU.read_now(now)["accounts"] if which == "claude" else None)
        if got["why"] == SIGNED_OUT:        # a profile's first page can show the sign-in and its next one the account
            text = opener(which, src, min_idle)
            acct, got = parse_page(which, text, now, AU.read_now(now)["accounts"])
    except (OSError, subprocess.SubprocessError) as e:
        text, acct, got = "", None, answer(BLIND, f"PAGE-ERROR {type(e).__name__}: {clean(e, 100)}")
    with Locked():
        st, lines = load() or new_state(), []
        if not text.startswith(NOT_OPENED):
            st["pages"][key] = {"at": now, "answer": got["answer"], "why": got["why"], "account": acct or (before or {}).get("account")}
        elif before:
            st["pages"][key] = before
        else:
            st["pages"].pop(key, None)
        if acct:
            st["page"][acct] = dict(got, at=now)
            if got["answer"] == ZERO:
                _use(st, acct, now, f"its account page said none, {pacific(now)}")
            elif acct != "codex" and _hold_page(st, acct, got["resets"], now):      # Codex: the server's own count is the reading
                lines = [holds_line(st, acct, now)]
        if tell:
            commit(st, lines, now, tell)
        else:
            _write("latest.json", st)
        if acct and which == "claude":
            _write("page_ok.json", {"at": iso(now), "account": acct})
    left = " THE WINDOW THIS PROGRAM OPENED DID NOT CLOSE: close it." if "PAGE-LEFT-OPEN" in text else ""
    return acct, got, left


def daily_pages(now, opener=None, tell=tell_conductor) -> list:
    """The timer's part: each place once on a day (Pacific), while his keyboard rests. -> one line for each page read.
    A place that last showed an account whose page was read today, by another place, is left alone."""
    same_day = lambda t: datetime.fromtimestamp(t, PT).date() == datetime.fromtimestamp(now, PT).date()  # noqa: E731
    out = []
    for src in sources():
        st = load() or new_state()
        last = st.get("pages", {}).get(src["key"])
        if last and (same_day(last["at"]) or same_day((st["page"].get(last["account"]) or {"at": 0})["at"])):
            continue
        acct, got, left = page("claude", src, now, opener, IDLE_S, tell)
        if got["why"].startswith("PAGE-WAIT"):
            out.append(f"{got['why']}; the account pages wait")
            break
        out.append(f"page {src['key']}: " + page_said(acct, got, now) + left)
    return out


def page_said(acct, got, now):
    said = f"{acct or 'no account'}: {got['answer']}" + (f", {got['count']}" if got.get("count") is not None else "")
    if got.get("resets"):
        said += ": " + "; ".join(reset_text(x) for x in by_deadline(got["resets"]))
    return said + (f": {got['why']}" if got["why"] else "")


# ------------------------------------------------------------------ what a person reads
def read_state(now=None):
    """This machine's state; a machine that keeps none reads the one that does (account_usage's `readings_from`)."""
    st = load()
    if st is not None:
        return st, ""
    for host in AU.config().get("readings_from") or []:
        rc, out = AU._ssh(host, f"cat {DATA_DIR / 'latest.json'}", timeout=time_budget.CALL_S)
        try:
            if rc == 0:
                return json.loads(out), f" (read from {host})"
        except ValueError:
            pass
    return None, ""


def reset_text(x):
    kind = KINDS[x["kind"]] + " " if x.get("kind") else ""
    return (f"a {kind}reset" if x["count"] in (None, 1) else f"{x['count']} {kind}resets") + (
        f", use by {pacific(x['deadline'])}" if x["deadline"] else ", deadline not read")


def account_text(st, a, now):
    h = holding(st, a, now)
    if h["state"] == "HELD":
        unread = page_note(st, a, now)
        return f"HOLDS {'; '.join(reset_text(x) for x in by_deadline(open_held(st, a, now)))} [{h['why']}{'; ' + unread if unread else ''}]"
    return f"{'0 resets' if h['state'] == 'ZERO' else 'UNKNOWN'} [{h['why']}]"


def now_text(st, now, note=""):
    age = (now - (st["updated"] or 0)) / 60
    out = [f"RESETS TO CLAIM, read {pacific(st['updated'])}, {age:.0f} min ago{note}" + (" STALE: the timer has stopped" if age * 60 > STALE_S else "")]
    out += [f"  {a:<8} {account_text(st, a, now)}" for a in accounts_of(st, "claude") + accounts_of(st, "codex")]
    out.append("RESETS GIVEN (the words in quotes are the feed's, not ours)")
    evs = sorted(st["events"].values(), key=lambda e: -e["at"])
    shown = [e for i, e in enumerate(evs) if i < 10 or any(d > now for d in e["deadlines"])]
    for e in shown:
        dl = [d for d in e["deadlines"]]
        tail = f"  use by {', '.join(pacific(d) for d in dl)}{'' if any(d > now for d in dl) else ' (over)'}" if dl else ""
        what = e["title"] if e["kind"] == "refill" else f'"{clean(e["title"], 70)}"'
        out.append(f"  {pacific(e['at']):<24} {NAME[e['provider']]:<6} {e['kind']:<6} {what}{tail}")
    if not shown:
        out.append("  none read yet")
    out.append("SOURCES")
    out += [f"  {n:<14} {s['answer']}" + (f": {s['why']}" if s["why"] else "") for n, s in st["sources"].items()]
    out += [f"  {'page ' + k:<14} {p['answer']}: {'; '.join(x for x in (p['account'] and 'it shows ' + p['account'], p['why']) if x)}, {pacific(p['at'])}"
            for k, p in sorted((st.get("pages") or {}).items())]
    out += [f"  No place read so far shows {a}. For a daily read he signs in once: account_resets.py signin {a}"
            for a in accounts_of(st, "claude") if a not in st["page"]]
    for t in st.get("pending") or []:
        out.append(f"OWED TO THE CONDUCTOR'S LOG, not written yet: {t}")
    return "\n".join(out)


def status_line(now=None):
    """One line for ./acct status. This machine's own state only: a status that waits for another machine is a slow one."""
    now = now or time.time()
    try:
        st = load()
    except StateUnreadable as e:
        return f"RESETS     COULD NOT LOOK: {e}"
    if st is None:
        return "RESETS     COULD NOT LOOK: no tracker runs on this machine (account_resets.py now reads the one that does)"
    old = now - (st["updated"] or 0)
    return "RESETS     " + "; ".join(standing(st, p, now) for p in ("claude", "codex")) + (
        f"  STALE, read {pacific(st['updated'])}" if old > STALE_S else "") + "  (account_resets.py now)"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("poll")
    sub.add_parser("now")
    p = sub.add_parser("page")
    p.add_argument("which", choices=sorted(PAGES))
    p.add_argument("--profile", help="one Chrome profile folder of an account of ours; without it, claude reads each, codex reads Default")
    p = sub.add_parser("signin")
    p.add_argument("account")
    u = sub.add_parser("used")
    u.add_argument("account")
    u.add_argument("--why", required=True)
    a = ap.parse_args(argv)
    now = time.time()
    try:
        if a.cmd == "poll":
            st, lines, blind, owed = poll(now)
            print("\n".join(lines) or "nothing new")
            for b in blind:
                print("BLIND: " + b)
            print("\n".join(daily_pages(now)) or "each account page has had its read of today")
            if owed:
                print("THE CONDUCTOR'S LOG WAS NOT WRITTEN, the lines stay owed: " + owed)
            return 1 if owed else 0
        if a.cmd == "page":
            want = a.profile or ("Default" if a.which == "codex" else None)
            places = [x for x in sources() if want in (None, x["key"])]
            if not places:
                print(f"NOT OPENED: {want or 'no Chrome profile'} is no place of an account of ours, or the list of profiles cannot be read")
                return 2
            read = 0
            for src in places:
                acct, got, left = page(a.which, src, now)
                read += bool(acct)
                print(f"{src['key']}: {page_said(acct, got, now)}{left}")
            return 0 if read == len(places) else 2
        if a.cmd == "signin":
            if a.account not in AU.registry():
                print(f"NOT OPENED: {a.account} is no account of ours")
                return 2
            said = sign_in(a.account).strip()
            print(f"{said}. He signs in to claude.ai as {a.account} there and closes the window; the timer reads that page from then on"
                  if said.startswith("SIGN-IN") else said)
            return 0 if said.startswith("SIGN-IN") else 2
        if a.cmd == "used":
            with Locked():
                st = load()
                n = len(open_held(st, a.account, now)) if st else 0
                known = bool(st and (a.account in st["direct"] or a.account in st["page"]))
                open_banked = bool(known and any(
                    e["provider"] == provider_of(a.account) and e["kind"] == "banked"
                    and any(d > now and not _used_one(st, a.account, d) for d in e["deadlines"])
                    for e in st["events"].values()))
                if n or open_banked:
                    _use(st, a.account, now, clean(a.why))
                    _write("latest.json", st)
            if n:
                print(f"{a.account}: {n} held reset(s) marked used")
            elif open_banked:
                print(f"{a.account}: marked used against the open banked reset(s)")
            else:
                print(f"{a.account}: no held or open banked reset is on record; nothing changed")
            return 0 if (n or open_banked) else 2
        st, note = read_state(now)
        if st is None:
            print("COULD NOT LOOK: no reading here and none from another machine; run account_resets.py poll where the timer runs")
            return 2
        print(now_text(st, now, note))
        return 0
    except StateUnreadable as e:
        print(f"COULD NOT LOOK: the state cannot be read, and nothing was changed: {e}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
