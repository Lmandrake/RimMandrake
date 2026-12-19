#!/usr/bin/env python3
"""public_monitors.py: the PUBLIC monitor pages (Fleet Now, Solo Now, Code Status Now, Mods Now, Ops Now), made by a
program with no model, each from its source as it is, then pushed to the public web folder.

Boundary page: design/specs/2026-12-18-public-monitors/boundary.md. Order: the user's of 2026-12-18 (item
RIMMANDRAKE_PUBLISH_FLEET_SOLO_CODE_MONITORS_TO_PUBLIC_WEB). The pages are PUBLIC: anyone reads them with no login.

    python3 src/RimMandrake/Utils/public_monitors.py            gather, render, gate, write the local folder, push
    python3 src/RimMandrake/Utils/public_monitors.py --no-push  the same without the push and the read-back

What it reads (each a source; one that cannot be read shows COULD NOT LOOK with its cause, never an old panel):
    fleet  $AUGUR_HOME/dashboard/FLEET_NOW.md, published as it is (the owner's order of 2026-12-18 ~3:00 PM PT:
           "Fleet Now could have just published precisely what FLEET_NOW.md shows")
    solo   $HANSOLO_HOME/harness/now.py --json for the run THIS machine runs (its loop.json names the host), here and on
           each RM_PUBLIC_MONITORS_SOLO_REMOTES host (Name=sshtarget,...)
    code   $RM_DATA_ROOT/conductor/CODEBASE_NOW.json, drawn as CODEBASE_NOW's own page (codebase_now.render)
    mods   maturation_now.py --json (kept for MODS_EVERY_S, because one gather costs about 25 s)
    ops    $RM_DATA_ROOT/ops_watch/digest.json
What it writes: $RM_DATA_ROOT/public_monitors/site/ (index.html, one page per monitor, status.json, robots.txt,
.htaccess), then rsync of that folder ONLY to $RM_PUBLIC_MONITORS_DEST, then a read-back of
$RM_PUBLIC_MONITORS_URL/status.json; only a read-back that shows this pass's stamp writes
$RM_DATA_ROOT/public_monitors/pushed.json (the deadman reading: a stale public page goes red there).

NO FILTER (the owner's order, 2026-12-18 ~4:30 PM PT: "DO NOT FILTER ANYTHING IN THESE WEB PAGES! Nobody is going
to discover them. NO FILTERING/CHANGES."): each page shows its source as it is. The one rule kept is the standing
global rule that an untracked project is never named: such a line reads [withheld], and leaks() reads only that.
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


# ----------------------------------------------------------------------------------------------------------------
# The one rule kept: an untracked project is never named
# ----------------------------------------------------------------------------------------------------------------

def _untracked_mod():
    """Lodestar's untracked filter. A filter that cannot load is a refusal (the page is not written), never a pass."""
    lib = os.path.join(os.path.expanduser(os.environ.get("LODESTAR_HOME", "~/dev/Lodestar")), "bin")
    if lib not in sys.path:
        sys.path.insert(0, lib)
    from lib import untracked  # noqa: E402
    return untracked


def scrub(text):
    """-> the text unchanged, except that a line naming an untracked project is withheld. The owner's order of
    2026-12-18 ~4:30 PM PT: "DO NOT FILTER ANYTHING IN THESE WEB PAGES! Nobody is going to discover them. NO
    FILTERING/CHANGES." The one rule kept is the standing global rule that never names an untracked project."""
    unt = _untracked_mod()
    text = str(text if text is not None else "")
    if not unt.is_untracked_text(text):   # one read of the whole text; line by line only when it names one
        return text
    return "\n".join("[withheld]" if unt.is_untracked_text(line) else line for line in text.split("\n"))


def leaks(page):
    """-> [(line number, "untracked project")] for each line of the page that names an untracked project. Nothing else
    is read (the owner's order of 2026-12-18: no filtering)."""
    unt = _untracked_mod()
    if not unt.is_untracked_text(re.sub(r"<[^>]+>", " ", page)):   # the whole page once (14 MB treemap: per line took minutes)
        return []
    return [(i, "untracked project") for i, line in enumerate(page.split("\n"), 1)
            if unt.is_untracked_text(re.sub(r"<[^>]+>", " ", line))]


def scrub_markup(fragment):
    """A copied page, unchanged except that a text node or attribute naming an untracked project is withheld."""
    unt = _untracked_mod()
    if not unt.is_untracked_text(html.unescape(re.sub(r"<[^>]+>", " ", fragment)) + " " + html.unescape(fragment)):
        return fragment   # nothing to withhold: one read of the whole card, not one per node
    out = re.sub(r">([^<]+)<", lambda m: ">[withheld]<" if unt.is_untracked_text(html.unescape(m.group(1)))
                 else m.group(0), fragment)
    return re.sub(r'([\w:-]+)="([^"]*)"', lambda m: '%s="[withheld]"' % m.group(1)
                  if unt.is_untracked_text(html.unescape(m.group(2))) else m.group(0), out)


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
# Gatherers
# ----------------------------------------------------------------------------------------------------------------

def gather_fleet(now):
    """Augur's FLEET_NOW page as it is (the owner's orders, 2026-12-18)."""
    p = os.path.join(env_path("AUGUR_HOME"), "dashboard", "FLEET_NOW.md")
    try:
        text = open(p, encoding="utf-8").read()
        written = os.path.getmtime(p)
    except OSError as e:
        return {"could_not": "FLEET_NOW.md: %s" % (e.strerror or type(e).__name__)}
    if "<svg" not in text:
        return {"could_not": "FLEET_NOW.md holds no card"}
    return {"svg": scrub_markup(text), "written": written}


# The run this machine runs: a HanSolo clone holds every machine's runs (the sync merges them), so the newest folder
# can be another machine's run (2026-12-18: SteveDesktop's row showed Archmagi's Pyrelands run, "remote", 0 of 25,
# and hid its own FlowWorks run). Pick the run whose metrics/loop.json names this host, a live loop first. HanSolo's
# own now.py --here does the same; this copy works on a clone that has not pulled it yet.
PICK_RUN = r"""import json,os,socket
h=socket.gethostname();live=[];mine=[]
for n in os.listdir("runs"):
    try:d=json.load(open(os.path.join("runs",n,"metrics","loop.json")))
    except Exception:continue
    if d.get("host")!=h:continue
    at=d.get("at") or d.get("started") or 0
    mine.append((at,n))
    if d.get("state")=="running" and os.path.exists("/proc/%s"%d.get("pid")):live.append((at,n))
pick=sorted(live) if live else sorted(mine)[-1:]
print("\n".join(os.path.join("runs",n) for _,n in pick))"""


# now.py counts a session's tokens only when the session ends ("s1 counts when it ends"), so a live job would show
# nothing. This wrapper runs now.py --json and adds live_tokens: the count of the RUNNING session, read by now.py's own
# functions (the same reading it makes of a finished session). A Claude session: {"weighted": n} (weighted_v2) from
# Claude Code's own session store, which lives under the CLAUDE_CONFIG_DIR of the account the loop runs as, so the
# wrapper takes that directory from the loop's own process environment first. A Gemini (agy) session has no store and
# no price: {"counts": {input, output, cache_read}} from its own stream file (now._agy_usage; a floor while it runs).
# A read that fails says why ({"why": ...}); it never becomes 0.
LIVE_TOKENS = r"""import glob,json,os,subprocess,sys
p=subprocess.run([sys.executable,"harness/now.py","--json",sys.argv[1]],capture_output=True,text=True)
if p.returncode:
    sys.stderr.write(p.stderr);sys.exit(p.returncode)
d=json.loads(p.stdout)
try:
    # the job's label (HanSolo harness/label.py: RUN/LABEL); a now.py older than the label rule has no run.label
    if not d["run"].get("label"):
        d["run"]["label"]=open(os.path.join(d["run"]["dir"],"LABEL"),encoding="utf-8").read().strip()
except Exception:
    pass
try:
    rs=[s for s in d["sessions"]["rows"] if s.get("state")=="running"]
    if rs:
        sys.path.insert(0,"harness");import now
        agy=None
        if not rs[0].get("session_id") and rs[0].get("tag"):
            if not hasattr(now,"_agy_usage"):
                agy=(None,"now.py on this machine has no Gemini stream reader")
            else:
                agy=now._agy_usage(os.path.join(d["run"]["dir"],"metrics",rs[0]["tag"]+".jsonl"))
        if agy and agy[0] is not None:
            u=agy[0]["usage"]
            d["live_tokens"]={"counts":{"input":u["input_tokens"],"output":u["output_tokens"],"cache_read":u["cache_read_input_tokens"]}}
        elif agy and agy[1]!="no agy usage rows":
            d["live_tokens"]={"why":str(agy[1])}
        elif not rs[0].get("session_id"):
            d["live_tokens"]={"why":"the running session has no session id yet"}
        else:
            try:
                env=open("/proc/%s/environ"%d["state"]["pid"],"rb").read().split(b"\0")
                cfg=[e.split(b"=",1)[1].decode() for e in env if e.startswith(b"CLAUDE_CONFIG_DIR=")]
            except Exception:
                cfg=[]
            if cfg:
                os.environ["CLAUDE_CONFIG_DIR"]=cfg[0]
            r,why=now._session_store_usage(d["run"]["dir"],rs[0]["session_id"])
            cat,cwhy=now.models_catalog()
            w,wwhy=(None,why) if r is None else now.weighted_tokens(cat,r,d["state"].get("model"))
            d["live_tokens"]={"weighted":w} if w is not None else {"why":str(wwhy or cwhy or "no reading")}
except Exception as e:
    d["live_tokens"]={"why":"live read failed: "+type(e).__name__}
print(json.dumps(d))"""


def solo_cmd(home):
    """-> a shell line that prints one JSON list: now.py --json of every run this machine is running (else its newest)."""
    return ("cd %s && python3 -c %s | { printf '['; s=''; while read -r r; do printf '%%s' \"$s\"; "
            "python3 -c %s \"$r\" || printf 'null'; s=','; done; printf ']'; }"
            % (home, shlex.quote(PICK_RUN), shlex.quote(LIVE_TOKENS)))


def tok_text(n):
    return str(int(n)) if n < 1000 else ("%.1fK" % (n / 1e3) if n < 1e6 else "%.2fM" % (n / 1e6))


def _whole(v):
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def solo_spend(d):
    """-> the job's token spend from its own measured readings, never an estimate: the finished sessions' counts
    (now.py tokens.per) plus, for a running session, the live read (live_tokens). A Claude job reads in weighted_v2
    tokens. A Gemini job has no per-token price (a free grant; models.json prices: null), so its counted tokens
    (input + output, cache reads beside them) read marked 'unpriced', never weighed by an invented price. A session
    with no reading makes the figure a floor that names the gap; no reading at all reads 'unmeasured', never 0."""
    t = d.get("tokens")
    per = t.get("per") if isinstance(t, dict) else None
    if not isinstance(per, dict) or not per:
        return "unmeasured"
    total, raw, cache, missing, live = 0, 0, 0, 0, False
    lt = d.get("live_tokens") if isinstance(d.get("live_tokens"), dict) else {}
    for v in per.values():
        v = v if isinstance(v, dict) else {}
        if _whole(v.get("weighted")):
            total += v["weighted"]
        elif v.get("why") == "running":
            live = True
            lc = lt.get("counts") if isinstance(lt.get("counts"), dict) else {}
            if _whole(lt.get("weighted")):
                total += lt["weighted"]
            elif _whole(lc.get("input")) and _whole(lc.get("output")):
                raw += lc["input"] + lc["output"]
                cache += lc["cache_read"] if _whole(lc.get("cache_read")) else 0
            else:
                missing += 1
        elif v.get("basis") == "agy" and _whole(v.get("input")) and _whole(v.get("output")):
            raw += v["input"] + v["output"]
            cache += v["cache_read"] if _whole(v.get("cache_read")) else 0
        else:
            missing += 1
    if missing == len(per):
        return "unmeasured"
    sofar = " so far" if live and not missing else ""
    parts = []
    if total or not raw:
        parts.append(tok_text(total) + ("" if raw else sofar))
    if raw:
        parts.append(tok_text(raw) + " tokens" + sofar + ", unpriced (no per-token price: not weighted_v2), + "
                     + tok_text(cache) + " cache-read")
    text = " and ".join(parts)
    if missing:
        text += " (floor: %d of %d sessions unmeasured)" % (missing, len(per))
    return text


def gather_solo(now):
    rows = []
    home = env_path("HANSOLO_HOME")
    targets = [("Archmagi", ["bash", "-c", solo_cmd(shlex.quote(home))])]
    for pair in [p for p in os.environ.get("RM_PUBLIC_MONITORS_SOLO_REMOTES", "").split(",") if "=" in p]:
        name, target = pair.split("=", 1)
        targets.append((name.strip(), ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", target.strip(),
                                       solo_cmd("~/hansolo")]))
    for name, argv in targets:
        got, why = run_json(argv, 300)
        if got is None or not isinstance(got, list) or not got:
            rows.append({"machine": name, "could_not": why or "no run of this machine found"})
            continue
        for d in got:
            if d is None:
                rows.append({"machine": name, "could_not": "now.py failed on one of its runs"})
                continue
            rows.append(solo_row(name, d, now))
    return {"rows": rows}


def solo_row(name, d, now):
    if True:   # one row per run (kept indented as it was inside the loop)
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
        return {"machine": name, "label": run.get("label") or None, "run": run.get("name") or "none", "state": st.get("key") or "unknown",
                     "model": model_family(st.get("model")), "sessions": len(sess),
                     "last_commit": (now - commit["time"]) if commit.get("time") else None,
                     "bars": ("%d of %d passing%s" % (met, len(brows), (" (" + rest + ")") if rest else ""))
                     if brows else "not measured",
                     "walk": "needed" if walk.get("needed") else "not needed", "spend": solo_spend(d),
                     "measured": d.get("now")}


def gather_code(now, state_dir=None):
    """CODEBASE_NOW's own treemap page (the owner's order, 2026-12-18: the treemap version already existed), drawn by
    codebase_now.render from its facts file, as it is; only files under an untracked project are left out. Rendered
    once per census build (it is rebuilt daily) and kept in state_dir."""
    import codebase_now as CN   # noqa: E402  the page's own renderer, so the public copy is the same picture
    p = os.path.join(env_path("RM_DATA_ROOT"), "conductor", "CODEBASE_NOW.json")
    d, why = read_json(p)
    if d is None:
        return {"could_not": "CODEBASE_NOW.json: %s" % why}
    cache = os.path.join(state_dir, "code_cache.json") if state_dir else None
    if cache:
        c, _ = read_json(cache)
        if c and c.get("built") == d.get("built") and c.get("v") == 4:
            return c
    unt = _untracked_mod()
    files = [f for f in d.get("files") or [] if f.get("path") and not unt.is_untracked_text(f["path"])]
    doc = CN.render(dict(d, files=files), r"D:\ClaudeWork\rimmandrake\conductor")
    doc = doc.replace('content="900"', 'content="%d"' % CADENCE_S)
    out = {"v": 4, "built": d.get("built"), "doc": doc}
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

    def public_key(k):
        return True   # the owner's order of 2026-12-18: no filtering
    alarms = [{"key": k, "state": a.get("state"), "since": a.get("since")}
              for k, a in (d.get("alarms") or {}).items() if public_key(k.split(":")[-1])]
    flags = [{"key": f.get("key"), "rule": f.get("rule"), "detail": f.get("detail"), "since": f.get("since")}
             for f in d.get("flags") or [] if public_key(f.get("key"))]
    rows = [{"key": k, "v": v.get("v"), "unit": v.get("unit"), "m": v.get("m")}
            for k, v in sorted(kpis.items())]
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
    return ('<p class="m">Augur\'s FLEET_NOW page as it is on Archmagi, written %s ago.</p>'
            '<div style="max-width:1040px">%s</div>' % (T(age(now - f["written"])), f["svg"]))


def render_solo(s, now):
    rows, bad = [], []
    for r in s["rows"]:
        if r.get("could_not"):
            bad.append(cnl("the HanSolo run on " + r["machine"], r["could_not"]))
            continue
        # the job column is the job's label ("SOLO: <mod or topic> <review|helper>", HanSolo harness/label.py); the run id
        # (the run folder's name) is data in its own column. A run with no label reads so; no label is made up here.
        rows.append([T(r["machine"]), T(r["label"] or "no label recorded"), T(r["run"]), T(r["state"]), T(r["model"]), T(r["sessions"]),
                     T(age(r["last_commit"]) + " ago"), T(r["bars"]), T(r["walk"]), T(r["spend"])])
    head = ["machine", "job", "run id", "state", "model", "sessions", "last commit", "bars", "owner's walk", "tokens spent"]
    note = ('<p class="m">Tokens spent: weighted tokens (weighted_v2) of the job, read from its own sessions: the finished '
            'ones and, while it runs, the running session so far. A Gemini job has no per-token price, so it shows its '
            'counted input plus output tokens marked unpriced, with its cache reads beside them. A session with no '
            'reading reads a floor; a job with no reading reads unmeasured.</p>')
    return "\n".join(["<h2>SOLO RUNS (every run each machine is running; its newest when none runs)</h2>",
                      (table(head, rows) + note) if rows else '<p class="m">No run read.</p>'] + bad)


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
        '<p class="m">Each page shows its source as it is on Archmagi.</p>')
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
    for key, fn in gatherers.items():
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
        bad = leaks(text)
        if bad:
            kinds = sorted({k for _, k in bad})
            text = page(key, title, q, now, cnl("this monitor", "the page named an untracked project (%s), so it was "
                                                "not published" % ", ".join(kinds)))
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
