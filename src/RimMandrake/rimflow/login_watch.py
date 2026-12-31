#!/usr/bin/env python3
"""login_watch.py — a lost login is answered inside the Dispatcher tick, in minutes, without any AI (LOGIN_LOSS_FIX_DEAD_SIGNALS).

Why: on 2026-10-30 the live login expired at 05:57Z and nothing answered for 8.1 h. FOUNDRY sat idle, role runs died on
"Failed to authenticate" and spent their daily limits, and the signals that knew went nowhere: account_usage wrote
`auth status failed` 31 times, the Dispatcher journal took 218 `unwakeable` alarms.

Each tick (schedule key `login_watch`; off when absent or enabled false):
  which      the login that the route names (Utils/account_route.stores: ~/.claude, or the route account's vault), and each
             other login that a live Claude process runs on. The first is the one below. Another one that dies alarms by
             name (login:expired:<account>:<epoch>) and holds nothing: only the runs on it are lost, and new runs start on
             the route. A login that nothing uses is not probed: 2026-12-22, ~/.claude was blank on purpose, every run
             was on lukas's vault, and the rings and role runs were held for ~/.claude.
  probe      `claude auth status`: loggedIn false, or a failed run that says the login is gone, is a failure; a crash or
             a timeout is no reading, and blind_alarm_n of those in a row alarm login:blind, so a changed CLI cannot
             hide an outage. confirm_n failures in a row are a dead login, so one bad process never holds the fleet.
             It reads, it never refreshes on purpose, and it runs the same command account_usage has run every 15 min
             since the switch tooling went on HOLD. `auth status` reads a file and says loggedIn true for a login whose
             refresh is refused (2026-12-31, Guardian), so the Dispatcher's reader (login_obs) also asks
             account_route.login_answers of a vault: it tests, by one use, a login whose access token has run out.
  dead       alarm login:expired:<epoch> (ledger note + Conductor log, per outage, again every alarm_every_s) naming the
             healthy logins and the exact way back; rings, recovers and role launches hold through the same gate an
             account switch uses, so dead runs stop eating the daily limits.
  switch     one `account_route.py set <account>`: new processes start there. No login moves (a login moved or copied out
             of a vault that runs use is refreshed twice and dies), no window closes. Only when ALL of: auto_switch true, the
             owner's hold file absent (his word: "Please disable any script that will auto log me out for awhile and
             stay on this account"), the machine armed, no PAUSE, and a healthy login that is not lent and is over the
             account_pick target_min week line exists; hold and PAUSE are read again at release. Not back after
             switch_verify_s, or the route was refused: alarm login:switch_failed, every alarm_every_s until the login is
             back, never a second try.
  back       alarm login:back:<epoch>; the gate opens by itself and held work goes.
  stranded   the login works but a seat window still sits on an API error (its turn ended on it, so its Stop hook never
             ran and no ring can reach it): a seat_restart request for it, at most rescues_per_day, then an alarm. A
             request cancelled or a restart that left the same error standing alarms after rescue_wait_s. A
             Conductor window (kind conductor) is never restarted, the owner talks to it: it is POKED, a message into
             its own session socket (broadcast.py's inbox protocol) that starts a new turn with its context whole,
             at most rescues_per_day, and the phone row goes to ops_core/phone_push (its Todoist route is retired,
             2026-11-19, so nothing reaches his phone today); still standing after poke_wait_s, it alarms. PAUSE stops the pipeline, not the Conductor: the poke runs under PAUSE, a seat
             restart does not. An auth or server error waits stranded_after_s, a rate limit waits for the reset its
             message names, or limit_wait_s when it names none (RATE_LIMIT_FIX_STRANDED_WINDOWS; 200 such records in
             transcripts, 10-2026).
             RIMMANDRAKE_RESCUE_STRANDED_CONDUCTOR_CLOUDFLARE_SAID_LOGIN: on 2026-11-13 the Conductor sat 7.8 h on
             "Please run /login · API Error: 403 Attention Required! | Cloudflare" (a challenge page, the login fine)
             and nothing was raised, because this check was skipped under PAUSE (on since 2026-11-06).
  cloudflare a Cloudflare challenge page is transient, never a dead login: the probe reads it as no reading, a stranded
             window on one is marked cloudflare, and role_launch resumes a run that died on one once, shortly.

Role runs that die on an auth error: role_launch.supervise_roles gives their slot back (role_launch.AUTH_RX), and the
gate above holds it until the login works; each outage that ends starts the per-day count of those again.
"""
import json
import datetime
import inspect
import math
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import zoneinfo

import account_pick as AP
import game_names
import seat_restart as SR
import session_match as SM

DEFAULTS = {
    "enabled": False, "confirm_n": 2, "blind_alarm_n": 5, "stranded_after_s": 300, "limit_wait_s": 5 * 3600, "rescue_wait_s": 2 * 3600, "poke_wait_s": 600, "rescues_per_day": 2, "probe_timeout_s": 30,
    "auto_switch": False, "switch_verify_s": 900, "usage_stale_s": 3600,
    "hold_file": None, "usage_latest": None, "armed_file": None, "machine_file": None,
    # deadline_warn_s guards a login that dies mid-session at its fixed refreshTokenExpiresAt: on 2026-11-22 the lukas
    # login died 10:42 PST with no warning and the owner had to /login in the Conductor window. 3 days gives him several
    # sittings to renew it at a time he picks (design/specs/2026-11-22-login-deadline-forewarning/boundary.md, LIMITS).
    "deadline_warn_s": 3 * 86400, "vault_root": "~/.claude-accounts"}
SCRUB_ENV = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "CLAUDE_CODE_OAUTH_TOKEN",
             "CLAUDE_CONFIG_DIR", "CLAUDE_SECURESTORAGE_CONFIG_DIR")    # the login the windows use, nothing else
DEADLINE_JITTER_S = 3  # one login read as ...366, ...367 and ...368 on 2026-11-24; a new sign-in moves it by days


RESET_RX = re.compile(r"resets (?:(?P<mon>[A-Z][a-z]{2}) (?P<day>\d{1,2}),? (?:at )?)?(?P<h>\d{1,2})(?::(?P<m>\d{2}))?\s*(?P<ap>am|pm) \((?P<tz>[\w/+-]+)\)", re.I)
GONE_RX = re.compile(r"not logged in|log ?in expired|session expired|please (run|log)", re.I)
# the challenge page's title; the CLI prefixes it "Please run /login · API Error: 403" although the login is fine
CLOUDFLARE_RX = re.compile(r"attention required!?\s*\|\s*cloudflare", re.I)    # = role_launch.CLOUDFLARE_RX
POKE_SENDER = SR.MACHINE_PEER            # seat_restart._is_human_input reads a peer of this name as a program
POKE = ("[RimFlow login rescue] A program, not a person, sent this. Your last turn ended on an API error ({error}) at "
        "{at}{cf}, and the login probe says the login works, so it was transient. Carry on with what you were doing "
        "when it stopped. If that needs the owner, say so in one line in your log.")


def config(sch):
    return dict(DEFAULTS, **(sch.get("login_watch") or {}))


def probe(claude, timeout=30, config_dir=None):
    """-> (True | False | None, why). None: no reading (a timeout, a missing binary), which proves nothing. config_dir:
    the login's own store (an account's vault); None or "" is ~/.claude."""
    cwd = tempfile.mkdtemp(prefix="login-watch-")
    try:
        r = subprocess.run([claude, "auth", "status"], cwd=cwd, capture_output=True, text=True, timeout=timeout,
                           env=dict({k: v for k, v in os.environ.items() if k not in SCRUB_ENV},
                                    **({"CLAUDE_CONFIG_DIR": str(config_dir)} if config_dir else {})))
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, "auth status gave no reading: %s" % type(e).__name__
    finally:
        shutil.rmtree(cwd, ignore_errors=True)
    try:
        said = json.loads(r.stdout)
    except ValueError:
        said = None
    state = said.get("loggedIn") if isinstance(said, dict) else None
    if isinstance(state, bool):                       # an error object has no loggedIn: that is no reading
        return (True, "") if state else (False, "auth status says not logged in")
    said = "%s %s" % (r.stdout, r.stderr)
    if CLOUDFLARE_RX.search(said):                    # a challenge page says nothing about the login
        return None, "auth status met a Cloudflare challenge (exit %d): no reading" % r.returncode
    if r.returncode != 0 and GONE_RX.search(said):
        return False, "auth status exited %d: %s" % (r.returncode, said.strip())
    return None, "auth status unreadable (exit %d): %s" % (r.returncode, said.strip())


def healthy_logins(cfg, live, lent, now, rule=None):
    """-> account names with a fresh MEASURED reading through their own login, over account_pick's target_min week
    line, the owner's priority first, then emptiest week. AP.pick cannot answer this: it needs a MEASURED reading of
    the current account, and a dead login has none. The live account is left out, and so is a lent one: a machine does
    not move onto a lent account by itself. Live or lent unknown: nothing can be picked."""
    if live is None or lent is None:
        return []
    try:
        with open(cfg["usage_latest"], encoding="utf-8") as f:
            recs = json.load(f).get("accounts") or {}
    except (OSError, ValueError, TypeError, AttributeError):
        return []
    if not isinstance(recs, dict):
        return []
    rule = rule or {}
    floor = (rule.get("target_min") or {}).get("week_left_pct_ge", 0)
    prio = (AP.load_priority(rule) if rule else None) or []
    out = []
    for name, r in recs.items():
        if name == live or name in lent or not isinstance(r, dict) or r.get("source") != "MEASURED":
            continue
        at = SR._ts(r.get("measured_at"))
        if at is None or now - at > cfg["usage_stale_s"]:
            continue
        used = r.get("week_pct_used")
        if not isinstance(used, (int, float)) or 100.0 - used < floor:
            continue
        out.append((prio.index(name) if name in prio else len(prio), used, name))
    return [n for _, _, n in sorted(out)]


def switch_block(cfg, paused):
    """-> why no automatic switch may run, or None."""
    if not cfg.get("auto_switch"):
        return "auto_switch is off"
    if not cfg.get("hold_file") or os.path.exists(cfg["hold_file"]):
        return "the owner's switching HOLD stands (%s)" % cfg.get("hold_file")
    if paused:
        return "PAUSE is on"
    if not cfg.get("armed_file") or not os.path.exists(cfg["armed_file"]):
        return "this machine is not armed for switching"
    return None


def machine(cfg):
    try:
        with open(cfg["machine_file"], encoding="utf-8") as f:
            return json.load(f).get("machine")
    except (OSError, ValueError, TypeError, AttributeError):
        return None


def limit_reset(text, at):
    """`You've hit your session limit · resets 1:10pm (America/Los_Angeles)`, or the weekly `resets Oct 31, 5pm (...)`
    -> the first such moment after at, or None. Both passes of an hour the autumn clock change repeats are tried."""
    m = RESET_RX.search(text or "")
    if not m:
        return None
    try:
        tz = zoneinfo.ZoneInfo(m["tz"])
        hour = int(m["h"]) % 12 + (12 if m["ap"].lower() == "pm" else 0)
        base = datetime.datetime.fromtimestamp(at, tz).replace(hour=hour, minute=int(m["m"] or 0), second=0, microsecond=0)
        if m["mon"]:
            month, day = datetime.datetime.strptime(m["mon"], "%b").month, int(m["day"])
            days = []
            for year in range(base.year, base.year + 5):        # a Feb 29 exists only in some of these years
                try:
                    days.append(base.replace(year=year, month=month, day=day))
                except ValueError:
                    pass
        else:
            days = [base, base + datetime.timedelta(days=1)]
    except (ValueError, OSError, zoneinfo.ZoneInfoNotFoundError):
        return None
    return min((t for t in (d.replace(fold=f).timestamp() for d in days for f in (0, 1)) if t > at), default=None)


def _record_text(rec):
    c = (rec.get("message") or {}).get("content")
    return " ".join(b.get("text") or "" for b in c if isinstance(b, dict)) if isinstance(c, list) else str(c or "")


def stranded(sch, cfg, sessions, now):
    """-> [{seat, sess, start, path, size, at, error, conductor}]: seat windows idle on a turn an API error ended, due."""
    out = []
    for seat, c in (SR.config(sch) or {}).items():
        named = SR._find(sessions, SM.names_of(c))
        if len(named) != 1 or named[0].get("status") != "idle":
            continue
        start = SR.reg_start(SR.session_file(named[0].get("pid")))   # `claude agents` does not carry procStart
        path = SR.transcript_for(named[0], c)
        try:
            recs = SR._tail_records(path, 1 << 17)
            size = os.path.getsize(path)
        except (OSError, SR.Malformed, TypeError):
            continue
        last = None
        for r in recs:
            if r.get("type") in ("user", "assistant") and not r.get("isSidechain"):
                last = r
        at = SR._ts((last or {}).get("timestamp"))
        err = SR.api_ended(last)
        if not err or at is None:
            continue
        due = at + cfg["stranded_after_s"]
        if err == "rate_limit":
            due = max(due, limit_reset(_record_text(last), at) or at + cfg["limit_wait_s"])
        if now >= due:
            out.append({"seat": seat, "sess": named[0], "start": start, "path": path, "size": size, "at": at, "error": err,
                        "conductor": c.get("kind") == "conductor", "cloudflare": bool(CLOUDFLARE_RX.search(_record_text(last)))})
    return out


def rescue_request(w, now):
    """The request file `seat_restart.py request` would write, had the window been able to run it."""
    s = w["sess"]
    return {"seat": w["seat"], "pid": s.get("pid"), "start": w["start"], "session_id": s.get("sessionId"),
            "ticket": None, "reason": "window stranded on %s, the way is clear again" % w.get("error", "an API error"), "ts": now,
            "ctx_tokens": None, "input_ts": None, "tx_offset": w["size"], "tx_path": w["path"]}


def poke_text(w, iso):
    return POKE.format(error=w.get("error", "an API error"), at=iso(w["at"]),
                       cf=" (a Cloudflare challenge page, not a lost login)" if w.get("cloudflare") else "")


def _phone(seat, w, iso, what):
    return {"key": "login-stranded:%s:%d" % (seat, int(w["at"])), "title": "RimMandrake: %s window %s" % (seat, what),
            "detail": "It stopped on an API error (%s%s) at %s; the login works." % (
                w.get("error", "?"), ", Cloudflare" if w.get("cloudflare") else "", iso(w["at"]))}


def _stranded_step(cfg, sch, L, windows, now, act, iso, paused=None):
    day = int(now // 86400)
    res = L.setdefault("rescues", {})
    for w in windows:
        seat = w["seat"]
        if paused and not w["conductor"]:             # PAUSE stops the pipeline: no seat restart, as before
            continue
        r = res.get(seat) or {}
        if r.get("day") != day:                       # a new day resets the count, never the answered error
            r = dict(r, day=day, n=0)
        answered = r.get("for") == w["at"]
        if answered and now - r.get("at", now) < cfg["poke_wait_s" if w["conductor"] else "rescue_wait_s"]:
            continue                                  # the poke or the restart has its time to end this
        if answered or (w["start"] is None and not w["conductor"]) or r["n"] >= cfg["rescues_per_day"]:
            what = "poke" if w["conductor"] else "restart"
            act(do="alarm", kind="login:stranded:" + seat, seat=seat, note=True, conductor_log=True,
                phone=_phone(seat, w, iso, "is still stranded") if w["conductor"] else None,
                why="%s's window has sat on %s since %s although the way is clear%s" % (
                    seat, w.get("error", "an API error"), iso(w["at"]),
                    "; the %s sent for this error did not clear it" % what if answered else
                    "; its session file gives no birth record to restart it by" if w["start"] is None else
                    "; %d automatic %ss today did not clear it" % (r["n"], what)),
                raise_first="%s window needs a look: type anything in it or restart it." % seat)
            continue
        if w["conductor"]:
            r["n"] += 1
            r["for"], r["at"] = w["at"], now
            res[seat] = r
            act(do="login_poke", kind="login:poke:" + seat, seat=seat, note=True, conductor_log=True,
                pid=w["sess"].get("pid"), session_id=w["sess"].get("sessionId"), text=poke_text(w, iso),
                phone=_phone(seat, w, iso, "was stranded and has been poked"),
                why="%s's window has sat on %s%s since %s and the way is clear: poked into a new turn" % (
                    seat, w.get("error", "an API error"), " (Cloudflare)" if w.get("cloudflare") else "", iso(w["at"])))
            continue
        r["n"] += 1
        r["for"], r["at"] = w["at"], now
        res[seat] = r
        act(do="login_rescue", seat=seat, note=True, request=rescue_request(w, now),
            why="%s's window has sat on %s since %s and the way is clear: fresh window requested" % (
                seat, w.get("error", "an API error"), iso(w["at"])))


ROUTE_TOOL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Utils", "account_route.py")


def way_back(good, dead):
    """Never /login in a window: every machine-wide Remote Control drop on record was one (~/.claude/CLAUDE.md). Never
    `claude-account use`: it moves a login out of the vault that live runs use (2026-12-22, two stores, one token)."""
    renew = "sign %s in again: `claude-account enroll %s` from a plain terminal, not /login in a window" % (
        dead or "the account", dead or "<account>")
    if good:
        return "`python3 src/RimMandrake/Utils/account_route.py set %s --why \"the login of %s is dead\"` (new runs start on %s; no login moves); then %s" % (
            good[0], dead or "the route", good[0], renew)
    return renew


def _others_step(cfg, L, others, now, act, iso):
    """Each login that live runs use beside the route's: a dead one alarms by name and holds nothing."""
    seen = L.setdefault("others", {})
    rows = list(others())
    for a in [a for a in seen if a not in {r["account"] for r in rows}]:
        del seen[a]                                   # nothing runs on it any more
    for r in rows:
        a, (ok, why) = r["account"], r["reading"]
        if ok is None:                                # no reading: what was known stands
            continue
        s = seen.get(a)
        if ok:
            if s and s.get("dead_since"):
                act(do="alarm", kind="login:back:%s:%d" % (a, s["dead_since"]), note=True, conductor_log=True,
                    why="the login of %s works again after %.1f h dead" % (a, (now - s["dead_since"]) / 3600.0),
                    raise_first="Nothing to do: runs on %s can start again." % a)
            seen.pop(a, None)
            continue
        s = seen.setdefault(a, {"fails": 0, "first_fail": now})
        s["fails"] += 1
        if s["fails"] < cfg["confirm_n"]:
            continue
        s.setdefault("dead_since", s["first_fail"])
        act(do="alarm", kind="login:expired:%s:%d" % (a, s["dead_since"]), note=True, conductor_log=True,
            why="the login of %s (%s) is dead since %s (%s). %d Claude process(es) run on it (pid %s) and lose their next "
                "call. New runs start on another account; nothing else is held." % (
                    a, r.get("dir") or "~/.claude", iso(s["dead_since"]), why, len(r.get("pids") or ()),
                    ", ".join(map(str, (r.get("pids") or ())[:8]))),
            raise_first="LOGIN of %s DEAD, only its own runs stop. Way back: %s." % (a, way_back([], a)))


def give_back(st, a, spent=False):
    """A login_switch or login_rescue decided but never done: its state goes back, so the next tick decides again.
    spent: the rescue was tried and failed, so it keeps its place in the day's limit."""
    L = st.get("login") or {}
    if a["do"] == "login_switch":
        L.pop("switch_at", None)
        L.pop("switched_to", None)
        return
    r = (L.get("rescues") or {}).get(a["seat"])
    if r:
        r.pop("for", None)
        if not spent:
            r["n"] = max(0, r["n"] - 1)


def switch_failed(st):
    """The route was refused: the switch will not come back, so the failed alarm need not wait out switch_verify_s."""
    st.setdefault("login", {})["switch_at"] = 0


def _local(ts):
    return datetime.datetime.fromtimestamp(ts, zoneinfo.ZoneInfo("America/Los_Angeles")).strftime("%Y-%m-%d %H:%M %Z")


def login_deadlines(root):
    """-> {account: {"deadline": epoch s | None, "why": str}} for each vault login under root (claude-account's
    ~/.claude-accounts/<account>/.credentials.json, or .backup/<account>.json, its copy of a login that stands in
    ~/.claude and in no vault), plus "_live": the account live.json names (or None); None when the
    vault cannot be listed at all (no reading, never an empty set). Only refreshTokenExpiresAt is kept: no token leaves
    this function. That field is the login's fixed deadline: the CLI merges a refresh as min(old, new), so no refresh
    moves it; only a new sign-in does."""
    root = os.path.expanduser(root)
    try:
        paths = {n: os.path.join(root, n, ".credentials.json") for n in os.listdir(root)}
    except OSError:
        return None
    paths = {n: p for n, p in paths.items() if os.path.isfile(p)}
    back = os.path.join(root, ".backup")
    for f in (os.listdir(back) if os.path.isdir(back) else ()):
        if f.endswith(".json"):
            paths.setdefault(f[:-5], os.path.join(back, f))
    out = {}
    for n in sorted(paths):
        try:
            with open(paths[n], encoding="utf-8") as f:
                o = (json.load(f) or {}).get("claudeAiOauth") or {}
            v = o.get("refreshTokenExpiresAt")
            out[n] = ({"deadline": v / 1000.0, "why": ""} if isinstance(v, (int, float)) and not isinstance(v, bool)
                      else {"deadline": None, "why": "no refreshTokenExpiresAt in the credential"})
        except (OSError, ValueError, AttributeError) as e:
            out[n] = {"deadline": None, "why": "credential unreadable: %s" % type(e).__name__}
    try:
        with open(os.path.join(root, "live.json"), encoding="utf-8") as f:
            live = (json.load(f) or {}).get("account")
    except (OSError, ValueError, AttributeError):
        live = None
    out["_live"] = live if isinstance(live, str) else None
    return out


def remote_reader():
    """login_deadlines itself, to run on the other host: one rule, and only names and epochs come back, never a token."""
    return ("import json, os, sys\n\n" + inspect.getsource(login_deadlines) +
            "\nr = login_deadlines(sys.argv[1])\n"
            "print(json.dumps({'_unmeasured': 'could not look: the vault cannot be listed'} if r is None else r))\n")


def host_login_deadlines(host, run=None, *, on_unmeasured=None):
    """The remote vault's deadlines, or None with a cause sent to on_unmeasured."""
    if game_names.machine_key(host) == "stevedesktop":
        target = os.environ.get("STEVE_WSL", "mandrake@stevedesktop-wsl")
        argv = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", target,
                shlex.join(["python3", "-c", remote_reader(), "~/.claude-accounts"])]
        try:
            raw = run(argv, 10) if run else subprocess.check_output(argv, text=True, timeout=10, stderr=subprocess.DEVNULL)
            r = json.loads(raw)
            if isinstance(r, dict) and "_unmeasured" in r:
                why = r["_unmeasured"]
            elif isinstance(r, dict) and all(
                    (v is None or isinstance(v, str)) if a == "_live" else
                    isinstance(v, dict) and isinstance(v.get("why"), str) and "deadline" in v
                    and (v["deadline"] is None or type(v["deadline"]) in (int, float) and math.isfinite(v["deadline"]))
                    for a, v in r.items()):
                return r
            else:
                why = "failed: invalid deadline reply"
        except subprocess.TimeoutExpired:
            why = "could not look: SSH read timed out"
        except subprocess.CalledProcessError as e:
            why = ("could not look: ssh exited 255" if e.returncode == 255
                   else "failed: remote deadline reader exited %d" % e.returncode)
        except OSError as e:
            why = "could not look: %s" % e
        except (TypeError, ValueError, OverflowError):
            why = "failed: invalid deadline reply"
    else:
        why = "could not look: no vault address for this host"
    if on_unmeasured:
        on_unmeasured(why)
    return None


def _deadline_step(cfg, st, lo, now, act):
    if not lo.get("deadlines"):
        return
    local = "SteveDesktop" if (machine(cfg) or "").lower() == "stevedesktop" else "Archmagi"
    _deadline_alarms(cfg, st, lo["deadlines"](), now, act, local)
    if local == "Archmagi" and lo.get("host_deadlines"):
        def unmeasured(why):
            act(do="alarm", kind="login:deadline:blind:SteveDesktop", note=True, conductor_log=False,
                why="Guardian login deadlines are UNMEASURED (%s)" % why,
                raise_first="Guardian login deadline check is blind.")
        r = lo["host_deadlines"]("SteveDesktop", on_unmeasured=unmeasured)
        if r is not None:
            _deadline_alarms(cfg, st, r, now, act, "SteveDesktop", remote=True)


def _deadline_anchor(st, host, account, deadline):
    prefix = "login:deadline:%s:%s:" % (host, account)
    warned = st["login"].setdefault("warned_deadlines", {})
    epoch = int(deadline)
    anchor = warned.get(prefix)
    if anchor is None:
        # Keep a kind already told before warned_deadlines was recorded in Dispatcher state.
        alarms = st.get("alarms") or {}
        nearby = (n for n in range(epoch - DEADLINE_JITTER_S, epoch + DEADLINE_JITTER_S + 1)
                  if prefix + str(n) in alarms)
        anchor = max(nearby, key=lambda n: alarms[prefix + str(n)], default=epoch)
    elif abs(epoch - anchor) > DEADLINE_JITTER_S:
        anchor = epoch
    warned[prefix] = anchor
    return anchor


def _deadline_alarms(cfg, st, r, now, act, host, remote=False):
    """One alarm kind per host, account and deadline. A new sign-in ends the old warning."""
    if r is None:
        act(do="alarm", kind="login:deadline:blind", note=True, conductor_log=False,
            why="the login vault %s cannot be listed: a login near its deadline would go unwarned" % cfg["vault_root"],
            raise_first="Login deadline check is blind.")
        return
    live, shown = r.get("_live"), game_names.show_machine(host)     # `host` stays in each alarm kind: a key
    for a in sorted(k for k in r if not k.startswith("_")):
        dl, why = r[a]["deadline"], r[a]["why"]
        if dl is None:
            key = "%s:%s" % (host, a) if remote else a
            who = "%s on %s" % (a, shown) if remote else a
            act(do="alarm", kind="login:deadline:unmeasured:%s" % key, note=True, conductor_log=False,
                why="%s's login deadline is UNMEASURED: %s" % (who, why),
                raise_first="Login deadline of %s unknown." % who)
            continue
        left = dl - now
        if left > cfg["deadline_warn_s"]:
            continue
        is_live = a == live
        how = ("`claude-account enroll %s` on %s (http://stevedesktop-wsl:8765/)" % (a, shown) if remote
               else "`claude auth login` from a plain terminal, not /login in a window" if is_live
               else "`claude-account enroll %s` from a plain terminal (the account's owner signs in)" % a)
        when = ("EXPIRED %s" % _local(dl)) if left <= 0 else ("dies %s, in %.1f h" % (_local(dl), left / 3600.0))
        act(do="alarm", kind="login:deadline:%s:%s:%d" % (host, a, _deadline_anchor(st, host, a, dl)), note=True, conductor_log=True,
            why="%s login %s on %s %s. A refresh cannot move this deadline (the CLI keeps the earlier one); only a new"
                " sign-in does.%s" % ("the live" if is_live else "vault", a, shown, when,
                              " Every window and run on it stops then." if is_live and left > 0 else
                              " A switch to it is refused." if not is_live else ""),
            raise_first="LOGIN %s on %s %s. Renew: %s." % (a, shown, when, how))


def step(sch, st, obs, now, act, iso):
    """-> the hold reason while the login is dead, else None. Never raises past the caller's guard for a bad reading:
    a probe with no reading leaves the state as it stands."""
    cfg = config(sch)
    lo = obs.get("login")
    if not cfg["enabled"] or not lo:
        return None
    L = st.setdefault("login", {})
    try:
        _deadline_step(cfg, st, lo, now, act)
    except Exception as e:  # noqa: BLE001 - the deadline check never stops the probe below
        act(do="alarm", kind="login:deadline:watch", note=True, conductor_log=True,
            why="the login deadline check raised %s: %s" % (type(e).__name__, e),
            raise_first="The login deadline check is broken; a login near its deadline would go unwarned.")
    if lo.get("others"):
        try:
            _others_step(cfg, L, lo["others"], now, act, iso)
        except Exception as e:  # noqa: BLE001 - the other logins never stop the probe of the route's
            act(do="alarm", kind="login:others:watch", note=True, conductor_log=True,
                why="the check of the logins that live runs use raised %s: %s" % (type(e).__name__, e),
                raise_first="A dead login of live runs would go unseen until this is fixed.")
    ok, why = lo["probe"]()
    if ok is None:                                    # blind: an outage stays one, a healthy login stays healthy
        L["blind"] = L.get("blind", 0) + 1
        if L["blind"] >= cfg["blind_alarm_n"]:        # the Dispatcher rate-limits by kind
            act(do="alarm", kind="login:blind", note=True, conductor_log=True,
                why="the login cannot be read, %d ticks running: %s" % (L["blind"], why),
                raise_first="Login watch is blind: a dead login would go unseen until this is fixed.")
        return L.get("hold")
    L.pop("blind", None)
    if ok:
        if L.get("dead_since"):
            act(do="alarm", kind="login:back:%d" % L["dead_since"], note=True, conductor_log=True,
                why="the login works again after %.1f h dead (since %s)%s: held rings and role runs go now" % (
                    (now - L["dead_since"]) / 3600.0, iso(L["dead_since"]),
                    "; automatic switch to %s" % L["switched_to"] if L.get("switched_to") else ""),
                raise_first="Nothing to do unless a seat stays idle: stranded windows are restarted next.")
            # role_launch.AUTH_BACKS_PER_DAY bounds one login that fails only for role runs; it must not make the day's
            # second outage lose its run, and the deaths before the hold can spend it all
            for rs in (st.get("roles") or {}).values():
                if isinstance(rs, dict):
                    rs.pop("auth_backs", None)
        for k in ("dead_since", "fails", "hold", "switch_at", "switched_to", "first_fail"):
            L.pop(k, None)
        agents = obs.get("agents") or {}
        # under PAUSE too: a Conductor stranded overnight under PAUSE went unraised for 7.8 h (2026-11-13)
        if agents.get("state") == "MEASURED" and lo.get("stranded"):
            _stranded_step(cfg, sch, L, lo["stranded"](agents.get("sessions")), now, act, iso, obs.get("paused"))
        return None
    L["fails"] = L.get("fails", 0) + 1
    L.setdefault("first_fail", now)
    if L["fails"] < cfg["confirm_n"]:
        return None
    L.setdefault("dead_since", L["first_fail"])
    L["hold"] = "login dead since %s (%s)" % (iso(L["dead_since"]), why)
    live, lent = lo["account"]() if lo.get("account") else (None, None)
    good = healthy_logins(cfg, live, lent, now, sch.get("account_pick"))
    block = switch_block(cfg, obs.get("paused"))
    box = machine(cfg)
    if not block and not (good and box):
        block = "no healthy login to move to" if not good else "machine name unreadable"
    if not block and "switch_at" not in L:            # by key: a refused switch is 0, tried and owed its alarm
        L["switch_at"], L["switched_to"] = now, good[0]
        act(do="login_switch", account=good[0], machine=box, dead=live, note=True,
            conductor_log=True, kind="login:switch", why="%s: new processes start on %s from now" % (L["hold"], good[0]),
            raise_first="Automatic account route change; no window closes.")
    if "switch_at" in L:
        if now - L["switch_at"] > cfg["switch_verify_s"]:     # the Dispatcher repeats it every alarm_every_s
            act(do="alarm", kind="login:switch_failed:%d" % L["dead_since"], note=True, conductor_log=True,
                why="%s: the automatic switch to %s did not bring it back" % (L["hold"], L.get("switched_to")),
                raise_first="LOGIN DEAD, automatic switch failed. Way back: %s." % way_back(good, live))
        return L["hold"]
    act(do="alarm", kind="login:expired:%d" % L["dead_since"], note=True, conductor_log=True,   # rate-limited by kind
        why="%s; live account %s. No automatic way back: %s. Healthy logins: %s. Rings and role runs are held." % (
            L["hold"], live or "UNMEASURED", block, ", ".join(good) or "none measured"),
        raise_first="LOGIN DEAD, fleet held. Way back: %s." % way_back(good, live))
    return L["hold"]


def run_switch(a, fx=None):
    """Point new processes at a["account"]: one small file, so it is done inside the tick. -> the journal's result text."""
    argv = [sys.executable, ROUTE_TOOL, "set", a["account"], "--why",
            "login_watch: the login of %s is dead" % (a.get("dead") or "the route")]
    if fx:
        return fx(argv)
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as e:
        return "FAILED: %s" % type(e).__name__
    return ("started: " if r.returncode == 0 else "FAILED: ") + (r.stderr or r.stdout).strip()


def _broadcast():
    utils = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Utils")
    if utils not in sys.path:
        sys.path.insert(0, utils)
    import broadcast
    return broadcast


def poke(a, bc=None):
    """Deliver a login_poke: the window's own session socket, found by pid and refused unless that pid still runs the
    stranded session (a pid is reused). -> the journal's result text."""
    bc = bc or _broadcast()
    recs = [r for r in bc.sessions() if r.get("pid") == a.get("pid")]
    if not recs:
        return "FAILED: no live session socket for pid %s" % a.get("pid")
    if a.get("session_id") and recs[0].get("sessionId") != a["session_id"]:
        return "FAILED: pid %s now runs session %s, not %s" % (a.get("pid"), recs[0].get("sessionId"), a["session_id"])
    err = bc.send(recs[0], a["text"], sender=POKE_SENDER)
    return "FAILED: %s" % err if err else "poked"


def phone(row):
    """ops_core/phone_push, once per key; RM_LOGIN_PHONE=0 turns it off. Its Todoist route is retired (owner,
    2026-11-19) and off unless RM_TODOIST_ALARM_POSTS=1, so today this returns False and nothing reaches the phone."""
    if os.environ.get("RM_LOGIN_PHONE") == "0":
        return False
    oc = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Utils", "ops_core")
    if oc not in sys.path:
        sys.path.insert(0, oc)
    import phone_push
    return phone_push.send(dict(row, kind="red"))


def write_rescue(a):
    SR._write_json(SR.request_path(a["seat"]), a["request"])
    return "restart requested"
