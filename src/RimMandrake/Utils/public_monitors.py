#!/usr/bin/env python3
"""public_monitors.py: the PUBLIC monitor pages (Fleet Now, Solo Now, Code Status Now, Mods Now, Ops Now), made by a
program with no model, every text line passed through one scrub, then pushed to the public web folder.

Boundary page: design/specs/2026-12-18-public-monitors/boundary.md. Order: the user's of 2026-12-18 (item
RIMMANDRAKE_PUBLISH_FLEET_SOLO_CODE_MONITORS_TO_PUBLIC_WEB). The pages are PUBLIC: anyone reads them with no login.

    python3 src/RimMandrake/Utils/public_monitors.py            gather, render, gate, write the local folder, push
    python3 src/RimMandrake/Utils/public_monitors.py --no-push  the same without the push and the read-back

What it reads (each a source; one that cannot be read shows COULD NOT LOOK with its cause, never an old panel):
    fleet  $AUGUR_HOME/dashboard/FLEET_NOW.md (Augur's own card, published as it is drawn, every text through the scrub;
           the owner's order of 2026-12-18 ~3:00 PM PT: "Fleet Now could have just published precisely what FLEET_NOW.md
           shows"), with $AUGUR_HOME/live/snapshot.json for the account names the scrub must replace
    solo   $HANSOLO_HOME/harness/now.py --json for the run THIS machine runs (its loop.json names the host), here and on
           each RM_PUBLIC_MONITORS_SOLO_REMOTES host (Name=sshtarget,...)
    code   $RM_DATA_ROOT/conductor/CODEBASE_NOW.json, drawn as CODEBASE_NOW's own treemap (codebase_now.render)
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
import shlex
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


_PROJECT_WORDS = set()
_PLAN_WORDS = set()   # a subscription plan's name (the Codex plan) reads "a plan"


def set_project_words(words):
    """Names of other projects (Lodestar's registry) that a copied card may show: they read "another project"."""
    for w in words:
        w = (w or "").strip()
        if len(w) >= 4 and w not in PUBLIC_PROJECTS:
            _PROJECT_WORDS.add(w)


def registry_projects():
    """-> the project names of Lodestar's registry (first column of its table), or [] when it cannot be read."""
    p = os.path.join(os.path.expanduser(os.environ.get("LODESTAR_HOME", "~/dev/Lodestar")), "sync", "registry.md")
    try:
        text = open(p, encoding="utf-8").read()
    except OSError:
        return []
    return [m.group(1) for m in re.finditer(r"^\|\s*([A-Za-z][\w.-]+)\s*\|\s*~/", text, re.M)]


def scrub_markup(fragment):
    """Scrub a copied card (SVG): every text node and every attribute value goes through scrub(); the markup stays.
    A project word becomes "another project". The gate (leaks) then reads the text of the result."""
    def words(s):
        for w in sorted(_ACCOUNT_WORDS, key=len, reverse=True):   # before PEOPLE: an account is not a person
            s = re.sub(r"(?<![A-Za-z])" + re.escape(w) + r"(?![A-Za-z])", "an account", s, flags=re.I)
        s = re.sub(r"--session-id\s+\S+", "--session-id [id]", s)
        for w in sorted(_PLAN_WORDS, key=len, reverse=True):
            s = re.sub(r"(?<![A-Za-z])" + re.escape(w) + r"(?![A-Za-z])", "a plan", s, flags=re.I)
        s = scrub(s)
        for w in sorted(_PROJECT_WORDS, key=len, reverse=True):
            s = re.sub(r"(?<![A-Za-z])" + re.escape(w) + r"(?![A-Za-z])", "another project", s, flags=re.I)
        return s

    def text_node(m):
        raw = html.unescape(m.group(1))
        return ">" + html.escape(words(raw), quote=False) + "<"

    def attr(m):
        v = html.unescape(m.group(2))
        if re.fullmatch(r"[-\d.,% #a-zA-Z()]*", v) and not any(c.isalpha() for c in v.replace("px", "")):
            return m.group(0)   # numbers, colours, points: nothing to scrub
        return '%s="%s"' % (m.group(1), html.escape(words(v), quote=True))
    out = re.sub(r">([^<]+)<", text_node, fragment)
    return re.sub(r'([\w:-]+)="([^"]*)"', attr, out)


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


PATHLIKE = re.compile(r"[\w.+@-]+(?:/[\w.+@-]+)+")


def leaks(page, allow=None, keep_scripts=False):
    """-> [(line number, kind)] of anything forbidden still on a rendered page (markup included). Names no text.
    allow: strings that are public by construction (the public repo's own tracked file paths, for Code Status Now);
    a path-like run equal to one of them is not read. keep_scripts: read <script> blocks too (a page whose script
    carries data, the treemap's tree)."""
    found = []
    unt = _untracked_mod()
    # The <style> and <script> blocks are this program's constants (no data enters them but the stamp's digits): blank
    # them, keeping their line count so the numbers still point at the page's lines.
    blank = r"<(style)\b[^>]*>.*?</\1>" if keep_scripts else r"<(style|script)\b[^>]*>.*?</\1>"
    page = re.sub(blank, lambda m: "\n" * m.group(0).count("\n"), page, flags=re.S)
    for i, line in enumerate(page.split("\n"), 1):
        body = re.sub(r"<[^>]+>", " ", line)
        if allow:
            body = PATHLIKE.sub(lambda m: " " if m.group(0) in allow else m.group(0), body)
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
    """Augur's FLEET_NOW card as it is drawn (the owner's order, 2026-12-18), every text and attribute scrubbed."""
    snap, _ = read_json(os.path.join(env_path("AUGUR_HOME"), "live", "snapshot.json"))
    fleet = (snap or {}).get("fleet") or {}
    set_account_words([a.get("account") for a in (fleet.get("accounts") or {}).get("rows") or []]
                      + [(fleet.get("live_account") or {}).get("account")])
    set_project_words(registry_projects())
    plan = (fleet.get("codex") or {}).get("plan")
    if plan and len(str(plan)) >= 3:
        _PLAN_WORDS.add(str(plan))
    p = os.path.join(env_path("AUGUR_HOME"), "dashboard", "FLEET_NOW.md")
    try:
        text = open(p, encoding="utf-8").read()
        written = os.path.getmtime(p)
    except OSError as e:
        return {"could_not": "FLEET_NOW.md: %s" % (e.strerror or type(e).__name__)}
    m = re.search(r"<svg\b.*?</svg>", text, re.S)
    if not m:
        return {"could_not": "FLEET_NOW.md holds no card"}
    return {"svg": scrub_markup(m.group(0)), "written": written}


# The run this machine runs: a HanSolo clone holds every machine's runs (the sync merges them), so the newest folder
# can be another machine's run (2026-12-18: SteveDesktop's row showed Archmagi's Pyrelands run, "remote", 0 of 25,
# and hid its own FlowWorks run). Pick the run whose metrics/loop.json names this host, a live loop first. HanSolo's
# own now.py --here does the same; this copy works on a clone that has not pulled it yet.
PICK_RUN = r"""import json,os,socket
h=socket.gethostname();best=None
for n in os.listdir("runs"):
    try:d=json.load(open(os.path.join("runs",n,"metrics","loop.json")))
    except Exception:continue
    if d.get("host")!=h:continue
    live=d.get("state")=="running" and os.path.exists("/proc/%s"%d.get("pid"))
    k=(live,d.get("at") or d.get("started") or 0)
    if best is None or k>best[0]:best=(k,n)
print(os.path.join("runs",best[1]) if best else "")"""


def solo_cmd(home):
    return ("cd %s && r=$(python3 -c %s) && [ -n \"$r\" ] && python3 harness/now.py --json \"$r\""
            % (home, shlex.quote(PICK_RUN)))


def gather_solo(now):
    rows = []
    home = env_path("HANSOLO_HOME")
    targets = [("Archmagi", ["bash", "-c", solo_cmd(shlex.quote(home))])]
    for pair in [p for p in os.environ.get("RM_PUBLIC_MONITORS_SOLO_REMOTES", "").split(",") if "=" in p]:
        name, target = pair.split("=", 1)
        targets.append((name.strip(), ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", target.strip(),
                                       solo_cmd("~/hansolo")]))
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
        by = {}
        for b in brows:
            by[str(b.get("state") or "unknown").lower()] = by.get(str(b.get("state") or "unknown").lower(), 0) + 1
        rest = ", ".join("%d %s" % (by[k], k) for k in ("failing", "working", "untested", "unknown") if by.get(k))
        walk = d.get("walk") or {}
        rows.append({"machine": name, "run": run.get("name") or "none", "state": st.get("key") or "unknown",
                     "model": model_family(st.get("model")), "sessions": len(sess),
                     "last_commit": (now - commit["time"]) if commit.get("time") else None,
                     "bars": ("%d of %d passing%s" % (met, len(brows), (" (" + rest + ")") if rest else ""))
                     if brows else "not measured",
                     "walk": "needed" if walk.get("needed") else "not needed",
                     "measured": d.get("now")})
    return {"rows": rows}


def _subpaths(path):
    """Every run of consecutive segments of a repo path joined by '/': the treemap draws collapsed folder names."""
    seg = path.split("/")
    return {"/".join(seg[i:j]) for i in range(len(seg)) for j in range(i + 1, len(seg) + 1)}


def gather_code(now, state_dir=None):
    """CODEBASE_NOW's own treemap page (the owner's order, 2026-12-18: the treemap version already existed), from its
    facts file. The file paths are the PUBLIC repo's own tracked paths and stay; every reason text (review notes,
    flag notes, page details) goes through the scrub; the clone path and the local links are taken out. Rendered
    once per census build (it is rebuilt daily) and kept in state_dir."""
    import codebase_now as CN   # noqa: E402  the page's own renderer, so the public copy is the same picture
    p = os.path.join(env_path("RM_DATA_ROOT"), "conductor", "CODEBASE_NOW.json")
    d, why = read_json(p)
    if d is None:
        return {"could_not": "CODEBASE_NOW.json: %s" % why}
    cache = os.path.join(state_dir, "code_cache.json") if state_dir else None
    if cache:
        c, _ = read_json(cache)
        if c and c.get("built") == d.get("built") and c.get("v") == 3:
            return c
    unt = _untracked_mod()
    files, allow = [], set()
    for f in d.get("files") or []:
        path = f.get("path") or ""
        if not path or unt.is_untracked_text(path):
            continue
        g = dict(f)
        for k in ("why", "flag_why", "page_detail"):
            if g.get(k):
                g[k] = scrub(re.sub(r"\s+", " ", str(g[k])))
        files.append(g)
        allow |= _subpaths(path)
    facts = dict(d, files=files, root="the dispatch clone", blind_pages=[scrub(x) for x in d.get("blind_pages") or []],
                 causes=[scrub(x) for x in d.get("causes") or []])
    doc = CN.render(facts, "the conductor folder")
    doc = doc.replace(CN.PX.crossref_html("codebase"), "")
    doc = re.sub(r'<p class="sub">Page: <code>.*?</p>', "", doc, flags=re.S)
    doc = doc.replace('content="900"', 'content="%d"' % CADENCE_S)
    # The gate reads the census page once per census build (it reads ~56k lines; 189 s on Archmagi, measured
    # 2026-12-18), and each pass then gates only what it adds (the nav, the stamp, the STALE clock).
    gate = sorted({k for _, k in leaks(code_gate_text(doc, allow), allow=allow, keep_scripts=True)})
    out = {"v": 3, "built": d.get("built"), "doc": doc, "allow": sorted(allow), "gate_kinds": gate}
    if cache:
        write_atomic(cache, json.dumps(out))
    return out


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
    if f.get("could_not"):
        return cnl("Augur's fleet card", f["could_not"])
    return ('<p class="m">Augur\'s FLEET_NOW card as it is drawn on Archmagi, written %s ago. Account names read "an '
            'account", other projects "another project", and addresses, pids and session ids are taken out.</p>'
            '<div style="max-width:1040px">%s</div>' % (T(age(now - f["written"])), f["svg"]))


def render_solo(s, now):
    rows, bad = [], []
    for r in s["rows"]:
        if r.get("could_not"):
            bad.append(cnl("the HanSolo run on " + r["machine"], r["could_not"]))
            continue
        rows.append([T(r["machine"]), T(r["run"]), T(r["state"]), T(r["model"]), T(r["sessions"]),
                     T(age(r["last_commit"]) + " ago"), T(r["bars"]), T(r["walk"])])
    head = ["machine", "run", "state", "model", "sessions", "last commit", "bars", "owner's walk"]
    return "\n".join(["<h2>SOLO RUNS (the run each machine is running)</h2>",
                      table(head, rows) if rows else '<p class="m">No run read.</p>'] + bad)


def render_code(c, now):
    """-> the whole CODEBASE_NOW document with this site's nav, stamp and STALE clock put in after <body ...>."""
    if c.get("could_not"):
        return cnl("the code status", c["could_not"])
    head = ('<div style="max-width:1600px;margin:8px auto;font:14px Inter,Segoe UI,Helvetica,Arial,sans-serif">'
            '<nav><a href="index.html">All monitors</a> %s</nav><p class="sub">Code Status Now: how much of the RimMandrake '
            'code a cold read found clean. Made by a program (no model) at <b>%s</b>, copied from the census built %s; the '
            'census is rebuilt daily, this copy every %d min.</p><div id="pubstale" style="display:none;color:#fff;'
            'background:#b3261e;padding:8px 12px;border-radius:6px;font-weight:700"></div></div>' % (
                " ".join('<a href="%s.html">%s</a>' % (k, html.escape(tt)) for k, tt, _ in PAGES),
                html.escape(pac(now)), html.escape(pac(c["built"])), CADENCE_S // 60))
    doc = re.sub(r"(<body\b[^>]*>)", lambda m: m.group(1) + head, c["doc"], count=1)
    doc = doc.replace("<head>", '<head><meta name="robots" content="noindex,nofollow">', 1)
    js = (STALE_JS % (int(now), CADENCE_S, STALE_CADENCES)).replace("'stale'", "'pubstale'")
    return CODE_DOC + doc.replace("</body>", js + "</body>", 1)


CODE_DOC = ""   # marks a body that is a whole document (build() publishes it as it is)


def code_gate_text(doc, allow):
    """-> the Code Status document as the gate reads it: the two script constants of codebase_now (no data) are
    dropped, and the treemap's tree (JSON) is parsed and replaced by its strings one a line, each public path or
    name dropped. Parsing, not a regex, so an escaped quote cannot shift what is read."""
    import codebase_now as CN   # noqa: E402
    doc = doc.replace(CN.STALE_JS, "").replace(CN.CLICK_JS, "")
    m = re.search(r'<script type="application/json" id="tree">(.*?)</script>', doc, re.S)
    if not m:
        return doc
    out = []

    def walk(n):
        if isinstance(n, dict):
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
        elif isinstance(n, str) and n not in allow:
            out.append(n.replace("\n", " "))
    try:
        walk(json.loads(m.group(1)))
    except ValueError:
        out.append("[the tree could not be parsed: unreadable]")
        return doc[:m.start()] + "\n".join(out) + doc[m.end():]
    return doc[:m.start()] + "\n".join(out) + doc[m.end():]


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
    gatherers = {"fleet": gather_fleet, "solo": gather_solo, "code": lambda t: gather_code(t, state_dir),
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
        whole = key == "code" and isinstance(data.get("code"), dict) and not data["code"].get("could_not") \
            and gathered[key].lstrip().startswith("<!DOCTYPE")
        text = gathered[key] if whole else page(key, title, q, now, gathered[key])
        if whole:
            c = data["code"]
            added = render_code(dict(c, doc="<html><head></head><body></body></html>"), now)
            bad = [(0, k) for k in c["gate_kinds"]] + leaks(added)
        else:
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
