#!/usr/bin/env python3
"""public_monitors.py: the PUBLIC monitor pages (Fleet Now, Solo Now, Code Status Now, Mods Now, Ops Now), made by a
program with no model, every text line passed through one scrub, then pushed to the public web folder.

Boundary page: design/specs/2026-12-18-public-monitors/boundary.md. Order: the user's of 2026-12-18 (item
RIMMANDRAKE_PUBLISH_FLEET_SOLO_CODE_MONITORS_TO_PUBLIC_WEB). The pages are PUBLIC: anyone reads them with no login.

    python3 src/RimMandrake/Utils/public_monitors.py            gather, render, gate, write the local folder, push
    python3 src/RimMandrake/Utils/public_monitors.py --no-push  the same without the push and the read-back

What it reads (each a source; one that cannot be read shows COULD NOT LOOK with its cause, never an old panel):
    fleet  $AUGUR_HOME/live/snapshot.json, $RM_DATA_ROOT/conductor/running_steve.json, game_lock.py query --json
    solo   $HANSOLO_HOME/harness/now.py --json here, and on each RM_PUBLIC_MONITORS_SOLO_REMOTES host (Name=sshtarget,...)
    code   $RM_DATA_ROOT/conductor/CODEBASE_NOW.json
    mods   maturation_now.py --json (kept for MODS_EVERY_S, because one gather costs about 25 s)
    ops    $RM_DATA_ROOT/ops_watch/digest.json
What it writes: $RM_DATA_ROOT/public_monitors/site/ (index.html, one page per monitor, status.json, robots.txt,
.htaccess), then rsync of that folder ONLY to $RM_PUBLIC_MONITORS_DEST, then a read-back of
$RM_PUBLIC_MONITORS_URL/status.json; only a read-back that shows this pass's stamp writes
$RM_DATA_ROOT/public_monitors/pushed.json (the deadman reading: a stale public page goes red there).

THE PUBLIC FILTER. Pages are built from an allowlist of fields; every text that reaches a page goes through scrub();
then leaks() reads every line of every page, and a page with any leak left is not written: it is replaced by a
COULD NOT LOOK page naming the leak's kind (never its text). Left off on purpose: account names and per-account quota,
project names other than RimMandrake and HanSolo, agent-written progress text, the owner's inbox and words, token
and spend figures, plans, pids, session ids, commands, hostnames, ports and paths.
"""
import argparse
import html
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CADENCE_S = 120          # the timer's period; every page states it and reloads at it
MODS_EVERY_S = 600       # maturation_now.py --json costs ~25 s [measured 2026-12-18: 24.1 s]; its own page is 15 min
STALE_CADENCES = 3       # a page older than 3 cadences reads STALE (the order of 2026-12-18)
PAGES = [("fleet", "Fleet Now", "what is running on each machine, the games, the model pools"),
         ("solo", "Solo Now", "each HanSolo run: its state and its last activity"),
         ("code", "Code Status Now", "how much of the RimMandrake code is read clean"),
         ("mods", "Mods Now", "each RimMandrake mod in the Maturation Pipeline: stage, bars met"),
         ("ops", "Ops Now", "open alarms and flags of the pipeline's health watch")]
PUBLIC_PROJECTS = {"RimMandrake", "HanSolo"}


# ----------------------------------------------------------------------------------------------------------------
# The one scrub, and the one gate after it
# ----------------------------------------------------------------------------------------------------------------

# Each kind: (name, pattern, replacement). Order matters: emails before hosts, URLs before hosts, paths before words.
_TLDS = r"(?:com|net|org|io|gov|edu|dev|app|ai|us|local|lan|internal|cloud|co|uk|info|biz|me)"
KINDS = [
    ("email", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[email]"),
    ("url", re.compile(r"\b(?:https?|ftp|sftp|ssh|file)://\S+", re.I), "[link]"),
    ("ipv4", re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"), "[ip]"),
    ("ipv6", re.compile(
        r"(?:(?<![\w:])(?:[0-9a-f]{1,4}:){4,7}[0-9a-f]{1,4}(?![\w:])"
        r"|(?<![\w:])(?=[0-9a-f:]*\d)(?:(?:[0-9a-f]{1,4}:){1,6}:(?:[0-9a-f]{1,4}(?::[0-9a-f]{1,4}){0,5})?"
        r"|::(?:[0-9a-f]{1,4}:){0,5}[0-9a-f]{1,4})(?![\w:]))", re.I), "[ip]"),
    ("host", re.compile(r"\b[\w-]+(?:\.[\w-]+)*\." + _TLDS + r"\b", re.I), "[host]"),
    ("port", re.compile(r"(?:\bport\s+\d{2,5}\b|(?<=[A-Za-z\]]):\d{2,5}\b(?![:\d]))", re.I), "[port]"),
    ("secret", re.compile(r"\b(?:sk-[\w-]{10,}|ghp_\w{10,}|gho_\w{10,}|github_pat_\w{10,}|xox[abprs]-[\w-]{10,}|"
                          r"AKIA[0-9A-Z]{12,}|AIza[\w-]{20,}|eyJ[\w-]{10,}\.[\w-]{10,})"), "[secret]"),
    ("uuid", re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I), "[id]"),
    ("longtoken", re.compile(r"\b(?=[A-Za-z0-9+/=]*\d)(?=[A-Za-z0-9+/=]*[A-Za-z])[A-Za-z0-9+/=]{32,}"), "[secret]"),
    ("path", re.compile(r"(?:(?<![\w.])/(?:home|mnt|Users|root|tmp|var|etc|opt|srv)/[^\s'\"<>|,;]*"
                        r"|\b[A-Za-z]:\\[^\s'\"<>|,;]*)"), "[path]"),
    ("money", re.compile(r"(?:[$€£]\s?\d[\d,]*(?:\.\d+)?|\b\d[\d,]*(?:\.\d+)?\s?(?:USD|dollars?)\b)", re.I), "[amount]"),
    ("phone", re.compile(r"(?<!\d)(?:\+?1[-. ]?)?\(?\d{3}\)?[-. ]\d{3}[-. ]\d{4}(?!\d)"), "[phone]"),
    ("pid", re.compile(r"\bpid\s*[:=]?\s*\d+\b", re.I), "pid"),
    ("budget", re.compile(r"\b(?:budget|salary|salaries|cost rate|invoice|price)\b[^.;|]*", re.I), "[withheld]"),
]
# A line with one of these words is withheld whole: JPL infrastructure, funding, the owner's words.
WITHHOLD = re.compile(r"(?:\b(?:jpl|nasa|genai|cui|itar|ear99|funding|proposal|his words|owner said)\b|\bsaid:)", re.I)
# Other people's names become the machine nickname; Steve1..3 and SteveDesktop are names of machines and games.
PEOPLE = [(re.compile(r"\bSteven?\b", re.I), "SteveDesktop"), (re.compile(r"\b(?:sjlewis|Lewis)\b", re.I), "SteveDesktop")]
# Account names known from config (env RM_PUBLIC_MONITORS_ACCOUNT_WORDS, comma list) and from the live readings.
_ACCOUNT_WORDS = set(w.strip() for w in os.environ.get("RM_PUBLIC_MONITORS_ACCOUNT_WORDS", "").split(",") if w.strip())


def set_account_words(words):
    """Add account names read this pass (the accounts rows, the ops kpi keys) to the scrub's word list."""
    for w in words:
        w = (w or "").strip()
        if len(w) >= 3:
            _ACCOUNT_WORDS.add(w)


def _untracked_mod():
    """Lodestar's untracked filter. A filter that cannot load is a refusal (the page is not written), never a pass."""
    lib = os.path.join(os.path.expanduser(os.environ.get("LODESTAR_HOME", "~/dev/Lodestar")), "bin")
    if lib not in sys.path:
        sys.path.insert(0, lib)
    from lib import untracked  # noqa: E402
    return untracked


def scrub(text):
    """-> the text with every forbidden kind replaced or the line withheld. Pure apart from the untracked lookup.
    Works line by line: a line naming an untracked project, JPL, funding or the owner's words becomes '[withheld]'."""
    out = []
    unt = _untracked_mod()
    for line in str(text if text is not None else "").split("\n"):
        if WITHHOLD.search(line) or unt.is_untracked_text(line):
            out.append("[withheld]")
            continue
        for _name, rx, rep in KINDS:
            line = rx.sub(rep, line)
        for rx, rep in PEOPLE:
            line = rx.sub(rep, line)
        for w in sorted(_ACCOUNT_WORDS, key=len, reverse=True):
            line = re.sub(r"(?<![A-Za-z])" + re.escape(w) + r"(?![A-Za-z])", "an account", line, flags=re.I)
        out.append(line)
    return "\n".join(out)


def leaks(page):
    """-> [(line number, kind)] of anything forbidden still on a rendered page (markup included). Names no text."""
    found = []
    unt = _untracked_mod()
    # The <style> and <script> blocks are this program's constants (no data enters them but the stamp's digits): blank
    # them, keeping their line count so the numbers still point at the page's lines.
    page = re.sub(r"<(style|script)\b[^>]*>.*?</\1>", lambda m: "\n" * m.group(0).count("\n"), page, flags=re.S)
    for i, line in enumerate(page.split("\n"), 1):
        body = re.sub(r"<[^>]+>", " ", line)
        for name, rx, _rep in KINDS:      # no replacement text matches its own kind, so a hit is a real leak
            if rx.search(body):
                found.append((i, name))
        if WITHHOLD.search(body):
            found.append((i, "withheld word"))
        if unt.is_untracked_text(body):
            found.append((i, "untracked project"))
        if any(rx.search(body) for rx, _ in PEOPLE):
            found.append((i, "person's name"))
        for w in _ACCOUNT_WORDS:
            if re.search(r"(?<![A-Za-z])" + re.escape(w) + r"(?![A-Za-z])", body, re.I):
                found.append((i, "account name"))
    return found


def T(s):
    """Scrub, then escape: the only way text reaches a page."""
    return html.escape(scrub(s), quote=True)


# ----------------------------------------------------------------------------------------------------------------
# Small readers: every read returns (value, None) or (None, cause)
# ----------------------------------------------------------------------------------------------------------------

def env_path(name):
    v = os.environ.get(name, "").strip()
    if not v:
        raise SystemExit("public_monitors: environment variable %s is not set (the unit sets it)" % name)
    return v


def read_json(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh), None
    except FileNotFoundError:
        return None, "file missing"
    except (OSError, ValueError) as e:
        return None, "unreadable: %s" % type(e).__name__


def run_json(argv, timeout, cwd=None):
    # A hang guard, not a speed bar: a dead ssh or drvfs read must not hold the timer forever.
    # budget: danger=a hung read stops every page from refreshing; longest=24.1s (maturation_now.py --json, 2026-12-18)
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, cwd=cwd, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return None, "no answer in %d s" % timeout
    except OSError as e:
        return None, "could not start: %s" % type(e).__name__
    if r.returncode != 0:
        return None, "exit %d" % r.returncode
    try:
        return json.loads(r.stdout), None
    except ValueError:
        return None, "the answer was not JSON"


def pac(t, day=True):
    if not t:
        return "unknown"
    d = datetime.fromtimestamp(float(t), PT)
    return d.strftime("%a %b %-d, %-I:%M %p PT") if day else d.strftime("%-I:%M %p PT")


def age(seconds):
    if seconds is None:
        return "unknown"
    s = max(0, int(seconds))
    if s < 90:
        return "%d s" % s
    if s < 5400:
        return "%d min" % (s // 60)
    if s < 172800:
        return "%.1f h" % (s / 3600)
    return "%d days" % (s // 86400)


def model_family(m):
    m = (m or "").lower()
    for fam in ("fable", "opus", "sonnet", "haiku", "gpt", "gemini", "codex"):
        if fam in m:
            return fam.capitalize() if fam != "gpt" else "GPT"
    return "unknown" if not m else "other"


# ----------------------------------------------------------------------------------------------------------------
# Gatherers: each -> a dict of allowlisted fields only
# ----------------------------------------------------------------------------------------------------------------

def gather_fleet(now):
    out = {"machines": [], "sessions": [], "games": [], "pools": [], "jobs": None, "could_not": []}
    augur = os.path.join(env_path("AUGUR_HOME"), "live", "snapshot.json")
    snap, why = read_json(augur)
    if snap is None:
        out["could_not"].append(("Archmagi machine and sessions", "Augur snapshot: %s" % why))
    else:
        written = snap.get("written_at")
        m = snap.get("machine") or {}
        cpu, mem = m.get("cpu") or {}, m.get("memory") or {}
        out["machines"].append({"name": "Archmagi", "read_age": now - written if written else None,
                                "cpu": cpu.get("busy_pct"), "load": cpu.get("loadavg_1m_per_core"),
                                "mem_free": mem.get("available_pct"), "gpu": None, "disk_free": None})
        fleet = snap.get("fleet") or {}
        accts = (fleet.get("accounts") or {}).get("rows") or []
        set_account_words([a.get("account") for a in accts] + [(fleet.get("live_account") or {}).get("account")])
        for s in snap.get("sessions") or []:
            proj = s.get("project") if s.get("project") in PUBLIC_PROJECTS else "another project"
            last = (s.get("output") or {}).get("last_write_at")
            idle = (now - last) if last else None
            out["sessions"].append({"machine": "Archmagi", "what": proj, "engine": s.get("engine") or "unknown",
                                    "model": model_family(s.get("model")),
                                    "state": "working" if idle is not None and idle < 120 else "idle",
                                    "last": idle})
        left = sorted((a.get("left_pct") for a in accts if isinstance(a.get("left_pct"), (int, float))), reverse=True)
        if left:
            out["pools"].append({"pool": "Claude (%d accounts, no names)" % len(left),
                                 "left": ", ".join("%d%%" % round(x) for x in left), "what": "weekly quota left"})
        cx = fleet.get("codex") or {}
        if isinstance(cx.get("left_pct"), (int, float)):
            out["pools"].append({"pool": "Codex", "left": "%d%%" % round(cx["left_pct"]), "what": "weekly quota left"})
        for r in (fleet.get("antigravity") or {}).get("rows") or []:
            if (r.get("window") or "").lower() == "weekly" and isinstance(r.get("left_pct"), (int, float)):
                out["pools"].append({"pool": "Antigravity %s" % (r.get("pool") or ""),
                                     "left": "%d%%" % round(r["left_pct"]), "what": "weekly quota left"})
        jobs = fleet.get("codex_jobs") or {}
        out["jobs"] = {"codex_running": jobs.get("count"), "agy_running": (fleet.get("agy_jobs") or {}).get("count")}
    games, why = run_json([sys.executable, os.path.join(REPO, "src/RimMandrake/rimflow/game_lock.py"), "query",
                           "--json"], 60, cwd=REPO)
    if games is None:
        out["could_not"].append(("Archmagi games", "game_lock.py query: %s" % why))
    else:
        for g in games.get("games") or []:
            name = (g.get("line") or "").split(":")[0].strip() or g.get("game")
            out["games"].append({"machine": "Archmagi", "name": name, "state": g.get("state") or "unknown",
                                 "driver": None, "up": None})
    steve, why = read_json(os.path.join(env_path("RM_DATA_ROOT"), "conductor", "running_steve.json"))
    v = (steve or {}).get("view") or {}
    if steve is None or not v:
        out["could_not"].append(("SteveDesktop", "its reading: %s" % (why or "no view")))
    else:
        mm = v.get("machine") or {}
        load = mm.get("load1") / mm["ncpu"] if mm.get("load1") is not None and mm.get("ncpu") else None
        out["machines"].append({"name": "SteveDesktop", "read_age": now - v["written_at"] if v.get("written_at")
                                else None, "cpu": mm.get("cpu_pct"), "load": load, "mem_free": mm.get("mem_free_pct"),
                                "gpu": mm.get("gpu_pct"), "disk_free": mm.get("disk_free_pct")})
        for g in (v.get("games") or {}).get("rows") or []:
            out["games"].append({"machine": "SteveDesktop", "name": g.get("name"), "up": g.get("up"),
                                 "state": g.get("driver_state") or "unknown", "driver": g.get("driver")})
        for r in (v.get("claude_runs") or {}).get("rows") or []:
            act = r.get("active_at")
            out["sessions"].append({"machine": "SteveDesktop", "what": r.get("item") or "a detached run",
                                    "engine": "claude", "model": model_family(r.get("model")),
                                    "state": r.get("status") or "unknown", "last": (now - act) if act else None})
    for name in ("Desktop", "Laptop"):
        out["could_not"].append((name, "no route from the page's machine to the work Macs"))
    return out


def gather_solo(now):
    rows = []
    home = env_path("HANSOLO_HOME")
    targets = [("Archmagi", [sys.executable, os.path.join(home, "harness", "now.py"), "--json"])]
    for pair in [p for p in os.environ.get("RM_PUBLIC_MONITORS_SOLO_REMOTES", "").split(",") if "=" in p]:
        name, target = pair.split("=", 1)
        targets.append((name.strip(), ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", target.strip(),
                                       "cd ~/hansolo && python3 harness/now.py --json"]))
    for name, argv in targets:
        d, why = run_json(argv, 120)
        if d is None:
            rows.append({"machine": name, "could_not": why})
            continue
        st, run, commit = d.get("state") or {}, d.get("run") or {}, d.get("commit") or {}
        sess = (d.get("sessions") or {}).get("rows") or []
        bars = d.get("bars") or {}
        brows = bars.get("rows") or []
        met = sum(1 for b in brows if str(b.get("state", "")).lower() == "passing")
        walk = d.get("walk") or {}
        rows.append({"machine": name, "run": run.get("name") or "none", "state": st.get("key") or "unknown",
                     "model": model_family(st.get("model")), "sessions": len(sess),
                     "last_commit": (now - commit["time"]) if commit.get("time") else None,
                     "bars": ("%d of %d passing" % (met, len(brows))) if brows else "not measured",
                     "walk": "needed" if walk.get("needed") else "not needed",
                     "measured": d.get("now")})
    return {"rows": rows}


def gather_code(now):
    d, why = read_json(os.path.join(env_path("RM_DATA_ROOT"), "conductor", "CODEBASE_NOW.json"))
    if d is None:
        return {"could_not": "CODEBASE_NOW.json: %s" % why}
    totals = {k: v for k, v in (d.get("totals") or {}).items() if isinstance(v, dict)}
    trees = {}
    for f in d.get("files") or []:
        p = f.get("path") or ""
        top = "/".join(p.split("/")[:3]) if p.startswith("src/RimMandrake/") else p.split("/")[0]
        t = trees.setdefault(top, {"read-clean": 0, "dirty": 0, "never-read": 0, "unmeasured": 0, "lines": 0})
        t[f.get("state") if f.get("state") in t else "unmeasured"] += 1
        t["lines"] += int(f.get("loc") or 0)
    return {"built": d.get("built"), "totals": totals, "pages": d.get("pages") or {}, "flagged": d.get("flagged"),
            "trees": sorted(trees.items(), key=lambda kv: -kv[1]["lines"])[:40]}


def bars_word(met, total):
    if not isinstance(total, int):
        return "no bars yet"
    return ("%d of %d" % (met, total)) if isinstance(met, int) else "%d bars, met count not measured" % total


def gather_mods(now, state_dir):
    cache = os.path.join(state_dir, "mods_cache.json")
    d, _ = read_json(cache)
    if not d or now - (d.get("_at") or 0) > MODS_EVERY_S:
        fresh, why = run_json([sys.executable, os.path.join(REPO, "src/RimMandrake/Utils/maturation_now.py"), "--json"],
                              600, cwd=REPO)
        if fresh is None:
            return {"could_not": "maturation_now.py --json: %s" % why}
        rows = [{"mod": m.get("label") or m.get("name"), "version": m.get("version"), "column": m.get("column"),
                 "stage": m.get("stage_text"), "status": m.get("status"), "bars": bars_word(m.get("bars_met"), m.get("bars_total")),
                 "held": bool(m.get("held")), "last_move": m.get("last_move")}
                for m in fresh.get("mods") or []]
        d = {"_at": now, "rows": rows}
        tmp = cache + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(d, fh)
        os.replace(tmp, cache)
    return d


def gather_ops(now):
    d, why = read_json(os.path.join(env_path("RM_DATA_ROOT"), "ops_watch", "digest.json"))
    if d is None:
        return {"could_not": "digest.json: %s" % why}
    kpis = d.get("kpis") or {}
    per_account = set()
    for k in kpis:
        parts = k.split(".")
        if parts[0] == "accounts" and len(parts) > 2:
            per_account.add(parts[1])
    set_account_words(per_account)

    def public_key(k):
        parts = (k or "").split(".")
        return not (parts and parts[0] == "accounts" and len(parts) > 2)
    alarms = [{"key": k, "state": a.get("state"), "since": a.get("since")}
              for k, a in (d.get("alarms") or {}).items() if public_key(k.split(":")[-1])]
    flags = [{"key": f.get("key"), "rule": f.get("rule"), "detail": f.get("detail"), "since": f.get("since")}
             for f in d.get("flags") or [] if public_key(f.get("key"))]
    rows = [{"key": k, "v": v.get("v"), "unit": v.get("unit"), "m": v.get("m")}
            for k, v in sorted(kpis.items()) if public_key(k) and not k.startswith(("spend", "cost"))]
    return {"t": d.get("t"), "alarms": alarms, "flags": flags, "kpis": rows,
            "withheld_alarms": len(d.get("alarms") or {}) - len(alarms)}


# ----------------------------------------------------------------------------------------------------------------
# Rendering
# ----------------------------------------------------------------------------------------------------------------

CSS = """body{background:#171310;color:#efe7d9;font:15px/1.45 Inter,Segoe UI,Helvetica,Arial,sans-serif;margin:0}
main{max-width:1040px;margin:0 auto;padding:18px}h1{font-size:24px;margin:4px 0}h2{font-size:13px;letter-spacing:1.5px;
color:#8f8470;margin:22px 0 6px}table{border-collapse:collapse;width:100%}td,th{padding:4px 8px;border-bottom:1px solid
#3a3127;text-align:left;vertical-align:top}th{color:#8f8470;font-weight:600;font-size:13px}.m{color:#b5a993;font-size:13px}
.cnl{color:#ffb4a6;background:#3a1712;border:1px solid #e55743;border-radius:6px;padding:6px 10px;margin:6px 0}
#stale{display:none;color:#fff;background:#b3261e;padding:8px 12px;border-radius:6px;font-weight:700;margin:8px 0}
a{color:#e0a100}.ok{color:#7bc96f}.bad{color:#ff8a7a}.warn{color:#ffd772}nav a{margin-right:14px}"""

STALE_JS = """<script>(function(){var G=%d,C=%d,K=%d;function t(){var a=Date.now()/1000-G;var e=document.getElementById(
'stale');if(a>K*C){e.style.display='block';e.textContent='STALE: this page was made '+Math.round(a/60)+' min ago; it \
should be remade every '+Math.round(C/60)+' min, so its numbers are old.';}}t();setInterval(t,10000);})();</script>"""


def page(key, title, question, gen, body):
    nav = " ".join('<a href="%s.html">%s</a>' % (k, html.escape(t)) for k, t, _ in PAGES)
    return "\n".join([
        "<!doctype html>", '<html lang="en"><head><meta charset="utf-8">',
        '<meta name="robots" content="noindex,nofollow">',
        '<meta name="viewport" content="width=device-width,initial-scale=1">',
        '<meta http-equiv="refresh" content="%d">' % CADENCE_S,
        "<title>%s · RimMandrake monitors</title>" % html.escape(title), "<style>%s</style>" % CSS, "</head><body><main>",
        '<nav><a href="index.html">All monitors</a> %s</nav>' % nav,
        "<h1>%s</h1>" % html.escape(title),
        '<p class="m">%s. Made by a program (no model) at <b>%s</b>. It is remade every %d min and this page reloads '
        'itself at that pace; it reads STALE when it is older than %d remakes.</p>' % (
            html.escape(question[0].upper() + question[1:]), html.escape(pac(gen)), CADENCE_S // 60, STALE_CADENCES),
        '<div id="stale"></div>', body, STALE_JS % (int(gen), CADENCE_S, STALE_CADENCES),
        "</main></body></html>", ""])


def cnl(what, why):
    return '<div class="cnl"><b>COULD NOT LOOK</b>: %s. Cause: %s.</div>' % (T(what), T(why))


def table(heads, rows):
    h = "".join("<th>%s</th>" % html.escape(x) for x in heads)
    b = "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % c for c in r) for r in rows)
    return "<table><tr>%s</tr>%s</table>" % (h, b)


def num(v, fmt="%.0f", unit=""):
    return (fmt % v) + unit if isinstance(v, (int, float)) else "unknown"


def render_fleet(f, now):
    parts = ["<h2>MACHINES</h2>", table(["machine", "read", "CPU", "load per core", "memory free", "GPU", "disk free"], [
        [T(m["name"]), T(age(m["read_age"]) + " ago"), num(m["cpu"], unit="%"), num(m["load"], "%.2f"),
         num(m["mem_free"], unit="%"), num(m["gpu"], unit="%"), num(m["disk_free"], unit="%")] for m in f["machines"]])]
    parts.append("<h2>SESSIONS</h2>")
    parts.append(table(["machine", "work", "engine", "model", "state", "last output"], [
        [T(s["machine"]), T(s["what"]), T(s["engine"]), T(s["model"]), T(s["state"]), T(age(s["last"]) + " ago")]
        for s in f["sessions"]]) if f["sessions"] else '<p class="m">No sessions read.</p>')
    parts.append("<h2>GAMES</h2>")
    parts.append(table(["machine", "game", "up", "lock", "driven by"], [
        [T(g["machine"]), T(g["name"]), "unknown" if g["up"] is None else ("up" if g["up"] else "down"), T(g["state"]),
         T(g["driver"] or "")] for g in f["games"]]))
    parts.append("<h2>MODEL POOLS</h2>")
    parts.append(table(["pool", "left", "what"], [[T(p["pool"]), T(p["left"]), T(p["what"])] for p in f["pools"]])
                 if f["pools"] else '<p class="m">No pool reading.</p>')
    if f["jobs"]:
        parts.append('<p class="m">Codex jobs running: %s · Antigravity jobs running: %s</p>' % (
            T(f["jobs"]["codex_running"]), T(f["jobs"]["agy_running"])))
    for what, why in f["could_not"]:
        parts.append(cnl(what, why))
    return "\n".join(parts)


def render_solo(s, now):
    rows, bad = [], []
    for r in s["rows"]:
        if r.get("could_not"):
            bad.append(cnl("the HanSolo run on " + r["machine"], r["could_not"]))
            continue
        rows.append([T(r["machine"]), T(r["run"]), T(r["state"]), T(r["model"]), T(r["sessions"]),
                     T(age(r["last_commit"]) + " ago"), T(r["bars"]), T(r["walk"])])
    head = ["machine", "run", "state", "model", "sessions", "last commit", "bars", "owner's walk"]
    return "\n".join(["<h2>SOLO RUNS (the newest run on each machine)</h2>",
                      table(head, rows) if rows else '<p class="m">No run read.</p>'] + bad)


def render_code(c, now):
    if c.get("could_not"):
        return cnl("the code status", c["could_not"])
    src_age = now - c["built"] if c.get("built") else None
    stale_src = src_age is not None and src_age > 3 * 86400
    t = c["totals"]
    parts = ['<p class="m">Source: the CODEBASE_NOW census, built %s (%s ago; it is rebuilt daily)%s.</p>' % (
        T(pac(c["built"])), T(age(src_age)), " <b class='bad'>STALE SOURCE</b>" if stale_src else "")]
    parts.append("<h2>FILES BY REVIEW STATE</h2>")
    parts.append(table(["state", "files", "lines"], [[T(k), num(v.get("files")), num(v.get("lines"))]
                                                     for k, v in t.items()]))
    if c.get("pages"):
        parts.append("<h2>BOUNDARY PAGES (code named by a page)</h2>")
        parts.append(table(["page state", "files", "lines"], [[T(k), num(v.get("files")), num(v.get("lines"))]
                                                              for k, v in c["pages"].items() if isinstance(v, dict)]))
    parts.append("<h2>BY TREE (largest 40)</h2>")
    parts.append(table(["tree", "read clean", "dirty", "never read", "lines"], [
        [T(k), num(v["read-clean"]), num(v["dirty"]), num(v["never-read"]), num(v["lines"])] for k, v in c["trees"]]))
    return "\n".join(parts)


def render_mods(m, now):
    if m.get("could_not"):
        return cnl("the mods' pipeline state", m["could_not"])
    parts = ['<p class="m">Source: the Maturation Pipeline page\'s facts, gathered %s (%s ago; gathered every %d min).'
             '</p>' % (T(pac(m.get("_at"))), T(age(now - (m.get("_at") or now))), MODS_EVERY_S // 60)]
    parts.append(table(["mod", "version", "stage", "status", "bars met", "held", "last move"], [
        [T(r["mod"]), T(r["version"]), T(r["column"]), T(r["status"]), T(r["bars"]), "held" if r["held"] else "",
         T(r["last_move"])] for r in m.get("rows") or []]))
    return "\n".join(parts)


def render_ops(o, now):
    if o.get("could_not"):
        return cnl("the ops watch", o["could_not"])
    parts = ['<p class="m">Source: the ops watch digest, read %s ago.</p>' % T(age(now - (o.get("t") or now)))]
    parts.append("<h2>ALARMS</h2>")
    parts.append(table(["alarm", "state", "since (UTC)"], [[T(a["key"]), T(a["state"]), T(a["since"])]
                                                            for a in o["alarms"]]) if o["alarms"]
                 else '<p class="m">No public alarm open.</p>')
    if o.get("withheld_alarms"):
        parts.append('<p class="m">%d alarm(s) about a single account are left off this page.</p>'
                     % o["withheld_alarms"])
    parts.append("<h2>OPEN FLAGS</h2>")
    parts.append(table(["reading", "rule", "detail", "since (UTC)"], [[T(f["key"]), T(f["rule"]), T(f["detail"]),
                                                                       T(f["since"])] for f in o["flags"]]))
    parts.append("<h2>READINGS</h2>")
    parts.append(table(["reading", "now", "unit", "mark"], [[T(r["key"]), T(r["v"]), T(r["unit"]), T(r["m"])]
                                                            for r in o["kpis"]]))
    return "\n".join(parts)


def render_index(gen, results):
    rows = []
    for key, title, q in PAGES:
        rows.append(['<a href="%s.html">%s</a>' % (key, html.escape(title)), html.escape(q), T(results.get(key, ""))])
    body = "<h2>MONITORS</h2>" + table(["page", "what it answers", "this pass"], rows) + (
        '<p class="m">These pages are public. They leave off account names, per-account quota, project names other '
        'than RimMandrake and HanSolo, agent-written text, spend and every address.</p>')
    return page("index", "RimMandrake monitors", "the public status pages of the RimMandrake agent factory", gen, body)


# ----------------------------------------------------------------------------------------------------------------
# Writing, pushing, reading back
# ----------------------------------------------------------------------------------------------------------------

def write_atomic(path, text):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(tmp, path)


def build(now, state_dir, site):
    data, gathered, results, pages_out = {}, {}, {}, {}
    gatherers = {"fleet": gather_fleet, "solo": gather_solo, "code": gather_code,
                 "mods": lambda t: gather_mods(t, state_dir), "ops": gather_ops}
    renderers = {"fleet": render_fleet, "solo": render_solo, "code": render_code, "mods": render_mods, "ops": render_ops}
    for key, fn in gatherers.items():     # every source first: each adds the account names it saw to the scrub
        try:
            data[key] = fn(now)
        except SystemExit:
            raise
        except Exception as e:     # one broken source must not take the other pages down; it reads COULD NOT LOOK
            data[key] = e
    for key in gatherers:
        try:
            if isinstance(data[key], Exception):
                raise data[key]
            gathered[key] = renderers[key](data[key], now)
        except SystemExit:
            raise
        except Exception as e:
            gathered[key] = cnl("this monitor", "the program failed while reading it (%s)" % type(e).__name__)
    for key, title, q in PAGES:
        text = page(key, title, q, now, gathered[key])
        bad = leaks(text)
        if bad:
            kinds = sorted({k for _, k in bad})
            text = page(key, title, q, now, cnl("this monitor", "the public filter found %s on the page, so it was not "
                                                "published" % ", ".join(kinds)))
            results[key] = "withheld: " + ", ".join(kinds)
        else:
            results[key] = "made"
        pages_out[key + ".html"] = text
    idx = render_index(now, results)
    if leaks(idx):
        raise SystemExit("public_monitors: the index page failed the public filter; nothing new is published")
    os.makedirs(site, exist_ok=True)
    for fname, text in pages_out.items():
        write_atomic(os.path.join(site, fname), text)
    write_atomic(os.path.join(site, "index.html"), idx)
    write_atomic(os.path.join(site, "status.json"), json.dumps({"gen": int(now), "cadence_s": CADENCE_S,
                                                                "pages": results}) + "\n")
    write_atomic(os.path.join(site, "robots.txt"), "User-agent: *\nDisallow: /\n")
    write_atomic(os.path.join(site, ".htaccess"), 'Header set X-Robots-Tag "noindex, nofollow"\n'
                 'Header set Cache-Control "no-cache, max-age=0"\nOptions -Indexes\n')
    return results


def push(site, now, state_dir):
    """rsync the monitors folder only, then read status.json back over the public URL. -> (ok, line)."""
    dest = os.environ.get("RM_PUBLIC_MONITORS_DEST", "").strip()
    url = os.environ.get("RM_PUBLIC_MONITORS_URL", "").strip().rstrip("/")
    if not dest or not url:
        return False, "COULD NOT PUSH: RM_PUBLIC_MONITORS_DEST or RM_PUBLIC_MONITORS_URL is not set"
    # budget: danger=a hung upload holds the timer and every page goes stale; longest=unmeasured (no upload yet)
    try:
        r = subprocess.run(["rsync", "-rlt", "--chmod=Du=rwx,Dgo=rx,Fu=rw,Fgo=r", "-e",
                            "ssh -o BatchMode=yes -o ConnectTimeout=20", site.rstrip("/") + "/", dest],
                           capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return False, "COULD NOT PUSH: rsync gave no answer in 300 s"
    if r.returncode != 0:
        # ssh's own line names the cause (a refused key, an unknown host); rsync's trailer only says "code 255".
        lines = [x.strip() for x in r.stderr.replace("\r", "").splitlines() if x.strip()]
        cause = next((x for x in lines if not x.lower().startswith("rsync")), lines[-1] if lines else "no message")
        cause = re.sub(r"^\S+@\S+:\s*", "", cause)        # the login name is not for a status line
        return False, "COULD NOT PUSH: rsync exit %d (%s)" % (r.returncode, cause[:200])  # cut-ok: one stderr line in a status line; the whole run is in the journal
    try:
        req = urllib.request.Request(url + "/status.json?t=%d" % now, headers={"Cache-Control": "no-cache"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            got = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        return False, "PUSHED, READ-BACK FAILED: %s" % type(e).__name__
    if int(got.get("gen", -1)) != int(now):
        return False, "PUSHED, READ-BACK SHOWS AN OLDER PAGE (gen %s, want %d)" % (got.get("gen"), int(now))
    write_atomic(os.path.join(state_dir, "pushed.json"), json.dumps({"gen": int(now), "url": url}) + "\n")
    return True, "PUBLISHED and read back"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--no-push", action="store_true", help="write the local folder only")
    a = ap.parse_args(argv)
    now = time.time()
    state_dir = os.path.join(env_path("RM_DATA_ROOT"), "public_monitors")
    site = os.path.join(state_dir, "site")
    os.makedirs(state_dir, exist_ok=True)
    results = build(now, state_dir, site)
    line = "pages: " + ", ".join("%s %s" % kv for kv in results.items())
    if a.no_push:
        print(line + " | push skipped (--no-push)")
        return 0
    ok, pline = push(site, now, state_dir)
    write_atomic(os.path.join(state_dir, "last_push.json"), json.dumps({"t": int(now), "ok": ok, "line": pline}) + "\n")
    print(line + " | " + pline)
    return 0 if ok else 3


if __name__ == "__main__":
    sys.exit(main())
