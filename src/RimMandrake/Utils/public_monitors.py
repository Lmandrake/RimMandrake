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
    mods   $RM_DATA_ROOT/conductor/MATURATION_NOW.json, the facts of the page unit's last build, up to MODS_FILE_S old; else
           maturation_now.py --json (kept for MODS_EVERY_S, because one gather costs about 25 s)
    ops    $RM_DATA_ROOT/ops_watch/digest.json
    roadmap  mod_roadmap.py: every HanSolo run of both machines, by mod (a page with its own look and its own check)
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
MODS_FILE_S = 1200       # rm-maturation-page's own reading is taken up to this age: its timer builds it every 15 min
MODS_EVERY_S = 600       # maturation_now.py --json costs ~25 s [measured 2026-12-18: 24.1 s]; its own page is 15 min
STALE_CADENCES = 3       # a page older than 3 cadences reads STALE (the order of 2026-12-18)
PAGES = [("fleet", "Fleet Now", "what is running on each machine, the games, the model pools"),
         ("solo", "Solo Now", "every HanSolo run, running and finished: its state, bars, account and spend"),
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


# The runs this machine runs: a HanSolo clone holds every machine's runs (the sync merges them), so a machine's page
# must read only the runs whose metrics/loop.json names this host (2026-12-18: SteveDesktop's row showed Archmagi's
# Pyrelands run, "remote", 0 of 25, and hid its own FlowWorks run). Every such run is listed, live loops first, then the
# rest newest first: the owner's order of 2026-12-19 ("shows the running status of all Solo runs as well as the
# finished ones"). A folder with no loop.json never started and is not a run of any machine.
# A finished run's files stand still, so its reading is kept (gather_solo): RUN_SIG is one run's signature, the names, sizes
# and times of the files that a reading is made of. The picker prints "=<run>" for a run that is not alive and whose
# signature the caller still holds (argv[1]: {run: signature}); each other run is read, with its new signature.
RUN_SIG = r"""import hashlib,os
def run_sig(rd):
    out=[]
    ps=[os.path.join("harness","now.py")]+[os.path.join(rd,p) for p in ("","metrics","metrics/loop.json","BAR_STATUS.md","DONE","LABEL","run.env","PROGRESS.md","mod")]
    for d in ("outbox","inbox","walks"):
        try:ps+=[os.path.join(rd,d,n) for n in sorted(os.listdir(os.path.join(rd,d)))]
        except OSError:out.append("no "+d)
    for p in ps:
        try:
            s=os.stat(p);out.append("%s %d %d"%(p,s.st_mtime_ns,s.st_size))
        except OSError:out.append(p+" absent")
    return hashlib.sha1("\n".join(out).encode()).hexdigest()
"""
PICK_RUN = RUN_SIG + r"""import json,socket,sys
held=json.loads(sys.argv[1]) if len(sys.argv)>1 else {}
h=socket.gethostname();live=[];rest=[]
for n in os.listdir("runs"):
    try:d=json.load(open(os.path.join("runs",n,"metrics","loop.json")))
    except Exception:continue
    if d.get("host")!=h:continue
    at=d.get("at") or d.get("started") or 0
    alive=False
    if d.get("state")=="running" and str(d.get("pid") or "").isdigit():
        try:os.kill(int(d["pid"]),0);alive=True
        except PermissionError:alive=True
        except OSError:pass
    if alive:live.append((at,n))
    else:rest.append((at,n))
pick=sorted(live)+sorted(rest,reverse=True)
dead={n for _,n in rest}
for _,n in pick:
    r=os.path.join("runs",n)
    print("="+r if n in dead and held.get(r) and held[r]==run_sig(r) else r)"""


# now.py counts a session's tokens only when the session ends ("s1 counts when it ends"), so a live job would show
# nothing. This wrapper runs now.py --json and adds live_tokens: the count of the RUNNING session, read by now.py's own
# functions (the same reading it makes of a finished session). A Claude session: {"weighted": n} (weighted_v2) from
# Claude Code's own session store, which lives under the CLAUDE_CONFIG_DIR of the account the loop runs as, so the
# wrapper takes that directory from the loop's own process environment first. A Gemini (agy) session has no store and
# no price: {"counts": {input, output, cache_read}} from its own stream file (now._agy_usage; a floor while it runs).
# A read that fails says why ({"why": ...}); it never becomes 0.
LIVE_TOKENS = RUN_SIG + r"""import glob,json,subprocess,sys
_sig=run_sig(sys.argv[1])     # before the reading: a file that changes during it is read again at the next pass
# no page shows whether the game runs, and now.py asks Windows for it at about 1.2 s a run: NO_PID leaves that out
p=subprocess.run([sys.executable,"harness/now.py","--json",sys.argv[1]],capture_output=True,text=True,env=dict(os.environ,HANSOLO_NOW_NO_PID="1"))
if p.returncode:
    sys.stderr.write(p.stderr);sys.exit(p.returncode)
d=json.loads(p.stdout)
try:
    # the job's label (HanSolo harness/label.py: RUN/LABEL); a now.py older than the label rule has no run.label
    if not d["run"].get("label"):
        d["run"]["label"]=open(os.path.join(d["run"]["dir"],"LABEL"),encoding="utf-8").read().strip()
except Exception:
    pass
# The account the run draws from (the owner's order of 2026-12-19: "which account they are drawing from"): run.env's
# HANSOLO_CLAUDE_CONFIG_DIR, which the loop rewrites when it moves the run to another account (solo_loop.sh,
# ACCOUNT_LOW), so it is newer than the loop's process environment; else that environment; else, for a live loop with
# neither, the machine's live login (claude-account's live.json); a Gemini run draws on its agy login. A finished run
# with no record says so; nothing is guessed.
acct_dir=None
try:
    st=d.get("state") or {};a=None
    try:
        for line in open(os.path.join(d["run"]["dir"],"run.env"),encoding="utf-8"):
            if line.startswith("HANSOLO_CLAUDE_CONFIG_DIR="):
                acct_dir=os.path.expanduser(line.split("=",1)[1].strip())
                a={"name":os.path.basename(acct_dir.rstrip("/")),"from":"run.env"}
    except OSError:
        pass
    live_loop=st.get("key") in ("running","between")
    if a is None and st.get("pid") and st.get("key") in (None,"running","between"):   # a dead loop's pid may be reused
        try:
            env=open("/proc/%s/environ"%st["pid"],"rb").read().split(b"\0")
            c=[e.split(b"=",1)[1].decode() for e in env if e.startswith(b"CLAUDE_CONFIG_DIR=")]
            if c:
                acct_dir=c[0];a={"name":os.path.basename(c[0].rstrip("/")),"from":"the loop's environment"}
        except Exception:
            pass
    if a is None and "gemini" in str(st.get("model") or "").lower():
        a={"name":"Gemini (agy login)","from":"the run's model"}
    if a is None and live_loop:
        try:
            lv=json.load(open(os.path.expanduser("~/.claude-accounts/live.json"),encoding="utf-8")).get("account")
            a={"name":"live login (%s)"%lv,"from":"the machine's live login"} if lv else None
        except Exception:
            pass
    d["account"]=a or {"name":"live login, not recorded which","from":"no account recorded"}
except Exception as e:
    d["account"]={"name":"unknown","from":"read failed: "+type(e).__name__}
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
            if acct_dir:
                os.environ["CLAUDE_CONFIG_DIR"]=acct_dir
            r,why=now._session_store_usage(d["run"]["dir"],rs[0]["session_id"])
            cat,cwhy=now.models_catalog()
            w,wwhy=(None,why) if r is None else now.weighted_tokens(cat,r,d["state"].get("model"))
            d["live_tokens"]={"weighted":w} if w is not None else {"why":str(wwhy or cwhy or "no reading")}
except Exception as e:
    d["live_tokens"]={"why":"live read failed: "+type(e).__name__}
# What the Solo Now picture draws beside the loop state, each read from the run's own files with no model:
# bar_history: [[time, passing, failing, working, untested], ...] from each committed version of BAR_STATUS.md (git log);
# findings: the fault headings of outbox/findings.md (a review run), each marked mind (a player would mind) or polish;
# milestones: [[time, version], ...] from outbox/DONE_<version>_*.md (a build run's finished fix passes) and DONE;
# done_text: the DONE file's first line. A read that fails names its cause in <field>_why; it never becomes empty data.
import re as _re
_BL=_re.compile(r"^\s*[-*]?\s*(?:bar\s*)?(\d+)(?:\s*[-–]\s*(\d+))?\s*[:.)]\s*\**(passing|failing|working|untested)\b",_re.I)
def _counts(text):
    c={"passing":0,"failing":0,"working":0,"untested":0}
    for ln in text.splitlines():
        m=_BL.match(ln)
        if m:
            a=int(m.group(1));b=int(m.group(2) or a)
            if 0<=b-a<=500:c[m.group(3).lower()]+=b-a+1
    return [c["passing"],c["failing"],c["working"],c["untested"]]
rd=d.get("run",{}).get("dir") or ""
try:
    g=subprocess.run(["git","-C",rd,"log","--format=%H %ct","--","BAR_STATUS.md"],capture_output=True,text=True,timeout=60)
    hist=[]
    for ln in [x for x in g.stdout.splitlines() if x.strip()][:60]:
        h,ct=ln.split()
        s=subprocess.run(["git","-C",rd,"show",h+":./BAR_STATUS.md"],capture_output=True,text=True,timeout=60)
        if s.returncode==0:hist.append([int(ct)]+_counts(s.stdout))
    try:
        hist.append([int(os.path.getmtime(os.path.join(rd,"BAR_STATUS.md")))]+_counts(open(os.path.join(rd,"BAR_STATUS.md"),encoding="utf-8").read()))
    except OSError:
        pass
    d["bar_history"]=sorted(hist)
except Exception as e:
    d["bar_history_why"]=type(e).__name__
try:
    fs=[];skip=False
    for ln in open(os.path.join(rd,"outbox","findings.md"),encoding="utf-8"):
        if ln.startswith("## "):
            low=ln.lower();skip=("previous" in low or "are they fixed" in low or "status in" in low)
        m=_re.match(r"^#{2,3}\s+(?:\*\*)?([A-Z]{1,2}\d{1,2})\b[.:)\s]*(.*)$",ln)
        if m and not skip:
            title=m.group(2).strip();low=title.lower()
            kind="polish" if "polish" in low or "minor" in low or "design note" in low else ("mind" if "would mind" in low else "fault")
            fs.append({"id":m.group(1),"kind":kind,"title":title})
    d["findings"]=fs
except OSError as e:
    d["findings_why"]="no outbox/findings.md" if e.errno==2 else type(e).__name__
try:
    ms=[]
    ob=os.path.join(rd,"outbox")
    for n in os.listdir(ob):
        m=_re.match(r"^DONE_(\d+\.\d+\.\d+)_\d{8}T\d{6}Z\.md$",n)
        if m:ms.append([int(os.path.getmtime(os.path.join(ob,n))),m.group(1)])
    if os.path.exists(os.path.join(rd,"DONE")):
        ms.append([int(os.path.getmtime(os.path.join(rd,"DONE"))),"DONE"])
        d["done_text"]=open(os.path.join(rd,"DONE"),encoding="utf-8").readline().strip()
    d["milestones"]=sorted(ms)
except OSError as e:
    d["milestones_why"]=type(e).__name__
# the version each mod folder of the run declares (About.xml modVersion), and the owner's open questions (numbered
# items of outbox/questions.md not marked ANSWERED)
try:
    vs={}
    for n in sorted(os.listdir(os.path.join(rd,"mod"))):
        try:
            m=_re.search(r"<modVersion>\s*([^<]+?)\s*</modVersion>",open(os.path.join(rd,"mod",n,"About","About.xml"),encoding="utf-8").read())
            if m:vs[n]=m.group(1)
        except OSError:
            pass
    d["versions"]=vs
except OSError:
    d["versions"]={}
try:
    q=[ln for ln in open(os.path.join(rd,"outbox","questions.md"),encoding="utf-8") if _re.match(r"^\s*\d+\.\s",ln)]
    d["questions_open"]=len([ln for ln in q if "ANSWERED" not in ln[:40].upper()])
except OSError:
    d["questions_open"]=0
d["_run"]=sys.argv[1];d["_sig"]=_sig
print(json.dumps(d))"""


# After this many seconds a machine's pass starts no more reads. It stands below gather_solo's 300 s hang guard with room
# for the read under way: SteveDesktop's 134 runs at 4 s each never ended inside 300 s, so nothing was kept and every pass
# read all of them again (2026-12-27).
SOLO_READ_S = 200


def solo_cmd(home, held=None):
    """-> a shell line that prints one JSON list: now.py --json of every run of this machine, live loops first; a run that
    HELD ({run: signature}) still describes comes back as {"_held": run}, unread, and a run the pass has no time for
    (SOLO_READ_S) as {"_later": run}."""
    return ("cd %s && python3 -c %s %s | { t0=$(date +%%s%%3N); printf '['; s=''; while read -r r; do printf '%%s' \"$s\"; "
            "case \"$r\" in =*) printf '{\"_held\":\"%%s\"}' \"${r#=}\";; "
            "*) if [ $(($(date +%%s%%3N)-t0)) -ge %d ]; then printf '{\"_later\":\"%%s\"}' \"$r\"; "
            "else python3 -c %s \"$r\" || printf 'null'; fi;; esac; "
            "s=','; done; printf ']'; }"
            % (home, shlex.quote(PICK_RUN), shlex.quote(json.dumps(held or {})), SOLO_READ_S * 1000, shlex.quote(LIVE_TOKENS)))


def keepable(d):
    """The part of one run's reading that its row is made of, or None when the row turns on more than the run's own files:
    a session of it runs, or it owes a walk (its game's lock is read at each pass)."""
    st, walk = d.get("state") or {}, d.get("walk") or {}
    if not d.get("_sig") or st.get("key") in ("running", "between") or walk.get("needed"):
        return None
    acts = [a for a in ((d.get("activity") or {}).get("actions") or []) if isinstance(a, dict) and a.get("text")]
    return dict({k: v for k, v in d.items() if k not in ("activity", "commands", "owner", "progress", "games", "disk")},
                activity={"actions": acts[-1:]})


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


def gather_solo(now, state_dir=None):
    """STATE_DIR: where the finished runs' readings are kept between passes; None keeps none."""
    rows = []
    home = env_path("HANSOLO_HOME")
    cache = os.path.join(state_dir, "solo_cache.json") if state_dir else None
    kept = (read_json(cache)[0] if cache else None) or {}
    fresh = {}
    held = lambda name: {r: d.get("_sig") for r, d in (kept.get(name) or {}).items()}
    targets = [("Archmagi", ["bash", "-c", solo_cmd(shlex.quote(home), held("Archmagi"))])]
    for pair in [p for p in os.environ.get("RM_PUBLIC_MONITORS_SOLO_REMOTES", "").split(",") if "=" in p]:
        name, target = pair.split("=", 1)
        targets.append((name.strip(), ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", target.strip(),
                                       solo_cmd("~/hansolo", held(name.strip()))]))
    for name, argv in targets:
        got, why = run_json(argv, 300)
        if got is None or not isinstance(got, list) or not got:
            rows.append({"machine": name, "could_not": why or "no run of this machine found"})
            fresh[name] = kept.get(name) or {}
            continue
        later = 0
        for d in got:
            if d is not None and d.get("_later"):
                old = (kept.get(name) or {}).get(d["_later"])
                if not old:
                    later += 1
                    continue
                d = old     # its last reading stands, with its old signature, until a pass has time for it
            if d is not None and d.get("_held"):
                d = kept[name][d["_held"]]
            keep = keepable(d) if d is not None else None
            if keep:
                fresh.setdefault(name, {})[d["_run"]] = keep
            if d is None:
                rows.append({"machine": name, "could_not": "now.py failed on one of its runs"})
                continue
            rows.append(solo_row(name, d, now))
        if later:
            rows.append({"machine": name, "could_not": "%d of its %d runs not read yet; the next pass goes on" % (later, len(got))})
    if cache and fresh != kept:
        write_atomic(cache, json.dumps(fresh))
    # each account's room, so the page can say how much is left on the account each run draws from
    root = os.environ.get("RM_DATA_ROOT", "").strip()
    acc, why = read_json(os.path.join(root, "account_usage", "latest.json")) if root else (None, "RM_DATA_ROOT is not set")
    accounts = {}
    for k, v in ((acc or {}).get("accounts") or {}).items():
        if isinstance(v, dict) and isinstance(v.get("week_pct_used"), (int, float)):
            accounts[k] = {"left": 100 - v["week_pct_used"], "resets": v.get("week_resets_at"), "at": v.get("measured_at")}
    return {"rows": rows, "accounts": accounts, "accounts_why": None if accounts else (why or "no account reading")}


def run_kind(name):
    """-> "review" or "build" from the run folder's name (HanSolo names a review run <Mod>Review<NNN>, Blind or
    ReviewOpus; a builder run is <Mod>-<stamp>). The label's last word is not used: label.py writes "review" for both."""
    head = str(name or "").split("-", 1)[0]
    return "review" if re.search(r"(Review|Blind)", head) else "build"


def run_mod(d):
    """-> the mod or topic of the run: the label's middle ("SOLO: <mod> <kind>"), else the folder name's head."""
    lab = (d.get("run") or {}).get("label") or ""
    m = re.match(r"^SOLO:\s+(\S+)\s+\S+$", lab)
    if m:
        return m.group(1)
    head = str((d.get("run") or {}).get("name") or "").split("-", 1)[0]
    return re.sub(r"(Review\w*|Blind\w*)$", "", head) or "unknown"


def solo_row(name, d, now):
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
    starts = [s.get("start") for s in sess if isinstance(s.get("start"), (int, float))]
    ends = [s.get("end") for s in sess if isinstance(s.get("end"), (int, float))]
    acts = ((d.get("activity") or {}).get("actions") or [])
    last = next((a.get("text") for a in reversed(acts) if a.get("text")), None)
    acct = d.get("account") if isinstance(d.get("account"), dict) else {}
    return {"machine": name, "label": run.get("label") or None, "run": run.get("name") or "none",
            "mod": run_mod(d), "kind": run_kind(run.get("name")), "state": st.get("key") or "unknown",
            "title": st.get("title") or None, "model": model_family(st.get("model")), "sessions": len(sess),
            "last_commit": (now - commit["time"]) if commit.get("time") else None,
            "bars": ("%d of %d passing%s" % (met, len(brows), (" (" + rest + ")") if rest else ""))
            if brows else "not measured",
            "bars_met": met if brows else None, "bars_total": len(brows) if brows else None, "bars_by": by,
            "walk": "needed" if walk.get("needed") else "not needed", "spend": solo_spend(d),
            "account": acct.get("name") or "not read (an older reader)", "account_from": acct.get("from") or "",
            "started": min(starts) if starts else None,
            "ended": max(ends) if ends and st.get("key") not in ("running", "between") else None,
            "last_action": last, "measured": d.get("now"),
            "sessions_t": [[s.get("start"), s.get("end"), s.get("state")] for s in sess
                           if isinstance(s.get("start"), (int, float))],
            "context": st.get("context"),
            "bar_history": d.get("bar_history") or [], "findings": d.get("findings") or [],
            "findings_read": "findings" in d, "milestones": d.get("milestones") or [],
            "done_text": d.get("done_text"), "versions": d.get("versions") or {},
            "questions_open": d.get("questions_open") or 0,
            "walk_d": {k: walk.get(k) for k in ("needed", "needed_why", "free", "avail_why", "game", "save")}}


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
    root = os.environ.get("RM_DATA_ROOT", "").strip()
    made = read_json(os.path.join(root, "conductor", "MATURATION_NOW.json"))[0] if root else None
    if not (isinstance(made, dict) and isinstance(made.get("now"), (int, float)) and 0 <= now - made["now"] <= MODS_FILE_S):
        made = None
    if made or not d or now - (d.get("_at") or 0) > MODS_EVERY_S:
        fresh, why = (made, None) if made else run_json(
            [sys.executable, os.path.join(REPO, "src/RimMandrake/Utils/maturation_now.py"), "--json"], 600, cwd=REPO)
        if fresh is None:
            return {"could_not": "maturation_now.py --json: %s" % why}
        rows = [{"mod": m.get("label") or m.get("name"), "version": m.get("version"), "column": m.get("column"),
                 "stage": m.get("stage_text"), "status": m.get("status"), "bars": bars_word(m.get("bars_met"), m.get("bars_total")),
                 "held": bool(m.get("held")), "last_move": m.get("last_move")}
                for m in fresh.get("mods") or []]
        d = {"_at": made["now"] if made else now, "rows": rows}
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

# The STALE clock, and the reload when the tab is shown again (the owner's order of 2026-12-19: the pages "refresh when
# shown in a browser as well"): a browser holds back the meta refresh of a tab in the background, so a tab brought to
# the front, or a page restored from the back/forward cache, reloads at once when its copy is older than one remake.
STALE_JS = """<script>(function(){var G=%d,C=%d,K=%d;function t(){var a=Date.now()/1000-G;var e=document.getElementById(
'stale');if(a>K*C){e.style.display='block';e.textContent='STALE: this page was made '+Math.round(a/60)+' min ago; it \
should be remade every '+Math.round(C/60)+' min, so its numbers are old.';}}t();setInterval(t,10000);
function f(){if(document.visibilityState==='visible'&&Date.now()/1000-G>C)location.reload();}
document.addEventListener('visibilitychange',f);window.addEventListener('pageshow',function(ev){if(ev.persisted)f();});
window.addEventListener('focus',f);})();</script>"""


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


# Solo Now in the look of the MATURATION_NOW page (the owner's order of 2026-12-19: "emulate the MATURATION_NOW page's
# style but with content from the SOLO runs only"): its palette, its count boxes, one chain row per mod with a chip per
# run, then every run on one line. Colours are maturation_now.py's own (BG, CARD, EDGE, TEXT, DIM, STATUS), copied
# here so this public page never imports the pipeline's page code.
SN_GOLD, SN_CARD, SN_EDGE, SN_DIM, SN_FAINT, SN_INK = "#e6be7e", "#211b16", "#4a3d2e", "#b5a993", "#8f8470", "#14100c"
SN_STATE = {   # loop state (HanSolo now.py state.key): (chip fill, chip ink, word)
    "running": ("#8aa24a", SN_INK, "running"), "between": ("#c98536", SN_INK, "between sessions"),
    "done": ("#3f5a2c", "#cfe09a", "done"), "stopped": ("#7d6f58", "#efe7d9", "stopped"),
    "dead": ("#e55743", "#fff", "loop dead"), "remote": ("#c98536", SN_INK, "on another machine"),
    "not_started": ("#6d6252", "#efe7d9", "not started"), "unmeasured": ("#6d6252", "#efe7d9", "state unread"),
    "unknown": ("#6d6252", "#efe7d9", "state unread")}
SN_BAR = (("passing", "#8aa24a"), ("failing", "#ff8a7a"), ("working", "#c98536"), ("untested", "#6d6252"),
          ("not reported", "#4a3d2e"), ("unreadable", "#4a3d2e"), ("unknown", "#4a3d2e"))
SN_CSS = ("<style>.sn h1{color:%s}.sn h2{font-size:17px;letter-spacing:0;color:%s;margin:24px 0 8px}"
          ".sn .boxes{display:flex;gap:8px;flex-wrap:wrap;margin:10px 0}.sn .box{flex:1 1 120px;background:%s;"
          "border-radius:8px;padding:8px 10px;text-align:center;border-bottom:3px solid var(--c)}.sn .box b{display:block;"
          "font-size:26px;line-height:1.1}.sn .box span{font-size:12px;color:%s}.sn .acc{font-size:12px;margin:1px 0}.sn .acc .an{font-weight:700;color:#efe7d9}.sn .box.accs span{font-size:12px}.sn .acc .strip{height:6px;margin:2px 0 4px}.sn .card{background:%s;border-radius:8px;"
          "padding:10px 12px;margin:8px 0;border-left:4px solid var(--c)}.sn .chip{display:inline-block;padding:1px 8px;"
          "border-radius:4px;font-weight:600;font-size:12px;white-space:nowrap}.sn .acct{font-size:11px;color:%s}"
          ".sn .strip{display:flex;height:10px;border-radius:3px;overflow:hidden;background:%s;margin:6px 0 2px}"
          ".sn .strip i{display:block;height:100%%}.sn .chain{display:flex;gap:4px;flex-wrap:wrap;align-items:stretch}"
          ".sn .link{background:#2c241c;border-radius:6px;padding:4px 7px;font-size:12px;min-width:92px;border-top:3px "
          "solid var(--c)}.sn .link .k{color:%s;font-size:11px}.sn .arrow{color:%s;align-self:center}"
          ".sn table{background:%s;border-radius:8px;font-size:13px}.sn table.walks td{vertical-align:middle}.sn th{font-size:11px;text-transform:uppercase;"
          "letter-spacing:.06em}.sn td.small{font-size:12px;color:%s}.sn .live{animation:snp 2s infinite}"
          "@keyframes snp{50%%{opacity:.55}}</style>"
          % (SN_GOLD, SN_GOLD, SN_CARD, SN_DIM, SN_CARD, SN_FAINT, SN_EDGE, SN_DIM, SN_FAINT, SN_CARD, SN_DIM))


def sn_chip(state):
    fill, ink, word = SN_STATE.get(state, SN_STATE["unknown"])
    return '<span class="chip%s" style="background:%s;color:%s">%s</span>' % (
        " live" if state == "running" else "", fill, ink, html.escape(word))


def sn_acct(r, why=True):
    return '<div class="acct">account: %s%s</div>' % (T(r.get("account") or "unknown"), (" (from %s)" % T(
        r["account_from"])) if why and r.get("account_from") else "")


# ---- the picture -------------------------------------------------------------------------------------------------
# What the operator decides from this page, and so all it draws (design pass of 2026-12-19, owner: "what does the
# human operator NEED to know ... what metrics are increasing/decreasing over a run and between runs"):
#   1. which mod he can walk now, on which game and save, and what stops the rest (the walk board, first);
#   2. whether each mod is converging: the bars a run's own sheet calls passing over time (a line on the build lane)
#      against what each fresh review checked (a dot at the review's end), and the faults each review found
#      (red: a player would mind; amber: a fault; grey: polish), round after round;
#   3. what is running now and whether it is moving (live cards: context, last commit, last action);
#   4. how much room each account has, beside the runs that draw on it.
SN_MODEL = {"Fable": "#b277d6", "Opus": "#4f97d6", "Sonnet": "#2aa98a", "Gemini": "#e0a100"}
SN_FIND = (("mind", "#ff6b5a", "a player would mind"), ("fault", "#e0a100", "fault"), ("polish", "#8f8470", "polish"))
SN_WALK = {"free": ("#8aa24a", SN_INK, "READY · GAME FREE"), "busy": ("#b9c97a", SN_INK, "READY · GAME BUSY"),
           "unread": ("#b9c97a", SN_INK, "READY · GAME UNREAD"), "faults": ("#e0a100", SN_INK, "READY · FAULTS OPEN"),
           "review": ("#6d6252", "#efe7d9", "NOT YET · REVIEW RUNNING")}
SN_READY = ("free", "busy", "unread", "faults")


def sn_counts(r):
    c = {k: 0 for k, _, _ in SN_FIND}
    for f in r.get("findings") or []:
        c[f.get("kind") if f.get("kind") in c else "fault"] += 1
    return c


def sn_held_by(why):
    m = re.search(r"for:\s*(?:SOLO:\s*)?(.*?)(?:\s+-\s+.*)?\s*\[", why or "")
    s = re.search(r"since\s+([0-9:]+\s*[AP]?M?\s*P[SD]T)", why or "")
    if m:
        return "held by %s%s" % (m.group(1).strip(), (" since " + s.group(1)) if s else "")
    return (why or "lock unread").replace("lock: ", "")


def sn_walks(rows, now):
    """-> one walk line per build run whose own walk request is open: its state, game, save and what it waits on."""
    out = []
    for b in [r for r in rows if r["kind"] == "build" and (r.get("walk_d") or {}).get("needed")]:
        w = b["walk_d"]
        revs = [r for r in rows if r["mod"] == b["mod"] and r["kind"] == "review"]
        live = [r for r in revs if r["state"] in ("running", "between")]
        built = max([m[0] for m in b.get("milestones") or []] or [0])
        after = [r for r in revs if r["state"] == "done" and (r.get("started") or 0) > built - 600]
        last = max(after, key=lambda r: r.get("started") or 0) if after else None
        c = sn_counts(last) if last else None
        game = ("free" if w.get("free") is True else ("busy: " + sn_held_by(w.get("avail_why"))) if w.get("free") is False
                else "state unread (%s)" % (w.get("avail_why") or "no lock reading").replace("lock: ", ""))
        if live:
            st, why = "review", "a fresh review of this build is running (%s); a fault it finds sends the build back for " \
                                "a fix pass" % live[0]["run"].split("-")[0]
        elif last and c["mind"] + c["fault"]:
            st, why = "faults", "the newest review (%s) found %d a player would mind and %d other faults: walk with them " \
                                "open, or order a fix pass first; game %s" % (last["run"].split("-")[0], c["mind"],
                                                                             c["fault"], game)
        elif w.get("free") is True:
            st, why = "free", "the game is free: load the save and walk"
        elif w.get("free") is False:
            st, why = "busy", "game " + game
        else:
            st, why = "unread", "game " + game
        m = re.search(r",\s*([0-9.]+ ?[hmd]\w*) old", w.get("needed_why") or "")
        out.append({"mod": b["mod"], "state": st, "why": why, "game": w.get("game"), "save": w.get("save"),
                    "age": m.group(1) if m else None,
                    "versions": b.get("versions") or ({"version": [x[1] for x in b.get("milestones") or [] if x[1] != "DONE"][-1]}
                                                      if [x for x in b.get("milestones") or [] if x[1] != "DONE"] else {}),
                    "questions": b.get("questions_open") or 0, "machine": b["machine"],
                    "review": last, "review_counts": c})
    order = {"free": 0, "busy": 1, "unread": 2, "faults": 3, "review": 4}
    return sorted(out, key=lambda x: (order[x["state"]], x["mod"]))


def sn_walk_html(walks):
    if not walks:
        return '<p class="m">No build has an open walk request: nothing waits for your walk.</p>'
    trs = []
    for w in walks:
        fill, ink, word = SN_WALK[w["state"]]
        vers = ", ".join("%s %s" % kv for kv in sorted(w["versions"].items())) or "version unread"
        rc = w["review_counts"]
        rev = ("%s: %s" % (w["review"]["run"].split("-")[0], ", ".join("%d %s" % (rc[k], lab) for k, _, lab in SN_FIND
                                                                   if rc[k]) or "no faults")) if w["review"] else "no review since this build"
        trs.append('<tr><td><span class="chip" style="background:%s;color:%s">%s</span></td><td><b>%s</b><div class="acct">'
                   '%s</div></td><td>%s<div class="acct">save %s</div></td><td>%s</td><td>%s<div class="acct">%s</div></td>'
                   '<td style="text-align:center">%s</td></tr>' % (
                       fill, ink, word, T(w["mod"]), T(vers), T(w["game"] or "no game named"),
                       T(w["save"] or "not named"), T(w["why"]), T(rev),
                       T(("request open " + w["age"]) if w["age"] else ""), T(w["questions"] or "")))
    return ('<table class="walks"><tr><th>now</th><th>mod</th><th>game</th><th>why this state</th><th>newest review '
            'of this build</th><th>open questions</th></tr>%s</table>' % "".join(trs))


def sn_lanes(rows, now, hours=48):
    """-> one SVG: a lane per mod over the last `hours`. Top track: the build run's sessions (a block per session,
    coloured by model; a tick and label per finished fix pass) with its own sheet's passing share as a dashed line.
    Bottom track: each review run as a block, a dot at its end for the share it checked passing, and a column of
    finding squares (red mind, amber fault, grey polish). The right edge is now."""
    W, LX, RX = 1040, 150, 1028
    t0 = now - hours * 3600
    def X(t):
        return LX + (RX - LX) * (max(t0, min(now, t)) - t0) / (now - t0)
    mods = {}
    for r in rows:
        mods.setdefault(r["mod"], []).append(r)
    def key(m):
        rs = mods[m]
        return (not any(r["state"] in ("running", "between") for r in rs), -max(
            [s[1] or now for r in rs for s in r.get("sessions_t") or []] or [0]))
    names = [m for m in sorted(mods, key=key)
             if any((s[1] or now) > t0 for r in mods[m] for s in r.get("sessions_t") or [])]
    LH, top = 82, 34
    H = top + LH * len(names) + 30
    p = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="100%%" role="img" aria-label="Each mod\'s '
         'runs over the last %d hours: build sessions, review rounds, bars passing and findings" style="max-width:%dpx;'
         'font-family:Segoe UI,Helvetica,Arial,sans-serif">' % (W, H, hours, W)]
    p.append('<rect width="%d" height="%d" rx="10" fill="#171310"/>' % (W, H))
    # hour grid with Pacific labels
    first = int(t0 // 21600 + 1) * 21600
    for g in range(first, int(now), 21600):
        x = X(g)
        p.append('<line x1="%.1f" y1="22" x2="%.1f" y2="%d" stroke="#2c241c"/>' % (x, x, H - 22))
        lab = datetime.fromtimestamp(g, PT).strftime("%a %-I %p")
        p.append('<text x="%.1f" y="16" font-size="10.5" fill="#8f8470" text-anchor="middle">%s</text>' % (x, lab))
    p.append('<line x1="%d" y1="22" x2="%d" y2="%d" stroke="#e6be7e" stroke-dasharray="3 3"/>' % (RX, RX, H - 22))
    p.append('<text x="%d" y="16" font-size="10.5" fill="#e6be7e" text-anchor="end">now</text>' % RX)
    for i, m in enumerate(names):
        y = top + i * LH
        rs = mods[m]
        live = any(r["state"] in ("running", "between") for r in rs)
        p.append('<rect x="8" y="%d" width="%d" height="%d" rx="6" fill="%s"/>' % (y, W - 16, LH - 6,
                                                                                 "#211b16" if live else "#1c1713"))
        vers = sorted({v for r in rs if r["kind"] == "build" for v in (r.get("versions") or {}).values()})
        p.append('<text x="16" y="%d" font-size="13" font-weight="700" fill="#efe7d9">%s</text>' % (y + 18, T(m)))
        p.append('<text x="%d" y="%d" font-size="10.5" fill="#b5a993">%s</text>' % (
            20 + int(7.6 * len(m)), y + 18, T(("v" + vers[-1]) if vers else "")))
        rounds = [sn_counts(r) for r in sorted(rs, key=lambda r: r.get("started") or 0)
                  if r["kind"] == "review" and r["state"] == "done" and r.get("findings_read")]
        if rounds:
            p.append('<text x="16" y="%d" font-size="10" fill="#8f8470"><title>faults (a player would mind + other '
                     'faults) each finished review found, oldest first</title>faults/round %s</text>' % (
                         y + 32 + (0 if not vers else 0), T(" ".join(str(c["mind"] + c["fault"]) for c in rounds[-6:]))))
        p.append('<text x="16" y="%d" font-size="10.5" fill="#8f8470">build ▸</text>' % (y + 46))
        p.append('<text x="16" y="%d" font-size="10.5" fill="#8f8470">reviews ▸</text>' % (y + 62))
        by, ry = y + 37, y + 53     # build track, review track (block tops)
        for r in sorted(rs, key=lambda r: r.get("started") or 0):
            col = SN_MODEL.get(r["model"], "#6d6252")
            ty = by if r["kind"] == "build" else ry
            for s0, s1, sst in r.get("sessions_t") or []:
                e = s1 or now
                if e < t0:
                    continue
                x0, x1 = X(s0), X(e)
                p.append('<rect x="%.1f" y="%d" width="%.1f" height="11" rx="2" fill="%s" opacity="%s"%s><title>%s'
                         '</title></rect>' % (x0, ty, max(2.0, x1 - x0), col, "1" if not s1 else ".8",
                                              ' stroke="#fff" stroke-width="1.2"' if not s1 else "",
                                              T("%s · %s · %s session, %s to %s" % (r["run"], r["model"], sst or "",
                                                pac(s0, False), "now" if not s1 else pac(s1, False)))))
            # the build's own sheet: passing share over time, dashed, over the build track
            hist = [h for h in r.get("bar_history") or [] if sum(h[1:]) > 0]
            if r["kind"] == "build" and hist:
                pts, prev = [], None
                for h in hist:
                    share = h[1] / float(sum(h[1:]))
                    yy = by - 2 - 22 * share
                    if prev is not None:
                        pts.append("%.1f,%.1f" % (X(h[0]), prev))
                    pts.append("%.1f,%.1f" % (X(h[0]), yy))
                    prev = yy
                pts.append("%.1f,%.1f" % (X(now if r["state"] in ("running", "between") else hist[-1][0]), prev))
                p.append('<polyline points="%s" fill="none" stroke="#8aa24a" stroke-width="1.4" stroke-dasharray="4 2"'
                         ' opacity=".9"/>' % " ".join(pts))
            lastlab = -99
            for ms in r.get("milestones") or []:
                if r["kind"] == "build" and ms[1] != "DONE" and ms[0] > t0:
                    x = X(ms[0])
                    if x - lastlab < 30:
                        p.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="#efe7d9" stroke-width="1"/>' % (
                            x, by - 3, x, by + 13))
                        continue
                    lastlab = x
                    p.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="#efe7d9" stroke-width="1"/>' % (
                        x, by - 3, x, by + 13))
                    p.append('<text x="%.1f" y="%d" font-size="9.5" fill="#b5a993" text-anchor="middle">%s</text>' % (
                        x, y + 12, T(ms[1])))
            # a review: the share it checked passing (a dot above its block), and its findings (a column of squares)
            if r["kind"] == "review" and r.get("sessions_t"):
                e = max((s[1] or now) for s in r["sessions_t"])
                if e < t0:
                    continue
                x = X(e)
                if hist and r["state"] == "done":
                    share = hist[-1][1] / float(sum(hist[-1][1:]))
                    yy = by - 2 - 22 * share
                    p.append('<circle cx="%.1f" cy="%.1f" r="3.4" fill="%s" stroke="#171310"><title>%s</title></circle>'
                             % (x, yy, "#8aa24a" if share >= 1 else "#ff6b5a",
                                T("%s checked %d of %d bars passing" % (r["run"], hist[-1][1], sum(hist[-1][1:])))))
                c = sn_counts(r)
                k = 0
                x0 = X(min(s[0] for s in r["sessions_t"]))
                for kind, colr, lab in SN_FIND:
                    for _ in range(c[kind]):
                        p.append('<rect x="%.1f" y="%d" width="4" height="5" fill="%s"><title>%s</title></rect>' % (
                            x0 + k * 5, ry + 14, colr, T("%s: %d a player would mind, %d faults, %d polish" % (
                                r["run"].split("-")[0], c["mind"], c["fault"], c["polish"]))))
                        k += 1
    # legend
    ly = H - 10
    items = [("Fable", SN_MODEL["Fable"]), ("Opus", SN_MODEL["Opus"]), ("Sonnet", SN_MODEL["Sonnet"]),
             ("Gemini", SN_MODEL["Gemini"])]
    x = 16
    for lab, colr in items:
        p.append('<rect x="%d" y="%d" width="10" height="8" fill="%s"/><text x="%d" y="%d" font-size="10" fill="#b5a993">'
                 '%s</text>' % (x, ly - 8, colr, x + 14, ly, lab))
        x += 26 + 6 * len(lab)
    p.append('<rect x="%d" y="%d" width="10" height="8" fill="none" stroke="#fff"/><text x="%d" y="%d" font-size="10" '
             'fill="#b5a993">running now</text>' % (x, ly - 8, x + 14, ly))
    x += 90
    p.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="#8aa24a" stroke-dasharray="4 2"/><text x="%d" y="%d" '
             'font-size="10" fill="#b5a993">bars the build calls passing (top of lane = all)</text>' % (
                 x, ly - 4, x + 18, ly - 4, x + 22, ly))
    x += 262
    p.append('<circle cx="%d" cy="%d" r="3.4" fill="#ff6b5a"/><text x="%d" y="%d" font-size="10" fill="#b5a993">bars a '
             'review checked passing</text>' % (x + 4, ly - 4, x + 12, ly))
    x += 168
    for kind, colr, lab in SN_FIND:
        p.append('<rect x="%d" y="%d" width="6" height="6" fill="%s"/><text x="%d" y="%d" font-size="10" fill="#b5a993">'
                 '%s</text>' % (x, ly - 7, colr, x + 9, ly, lab))
        x += 18 + 5.6 * len(lab)
    p.append("</svg>")
    return "".join(p), len(names), len(mods) - len(names)


def sn_spark(r, w=220, h=26):
    """-> a small SVG of one run's own bar sheet over the run: passing (green), failing (red), working (amber),
    untested (grey), stacked to the run's bar count, one column per committed version of the sheet."""
    hist = [x for x in r.get("bar_history") or [] if sum(x[1:]) > 0]
    if not hist:
        return '<span class="acct" style="display:inline-block;width:%dpx">no bar sheet written yet</span>' % w
    s0 = min([s[0] for s in r.get("sessions_t") or []] + [hist[0][0]])
    e = r.get("measured") or hist[-1][0]
    span = max(60.0, e - s0)
    cols = []
    for i, x in enumerate(hist):
        a = (x[0] - s0) / span * w
        b = ((hist[i + 1][0] - s0) / span * w) if i + 1 < len(hist) else w
        tot, yy = float(sum(x[1:])), h
        for v, colr in zip(x[1:], ("#8aa24a", "#ff6b5a", "#c98536", "#6d6252")):
            hh = h * v / tot
            yy -= hh
            if hh > 0:
                cols.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s"/>' % (a, yy, max(1, b - a),
                                                                                            hh, colr))
    return ('<svg viewBox="0 0 %d %d" width="%d" height="%d" style="vertical-align:middle;background:#2c241c;'
            'border-radius:3px">%s</svg>' % (w, h, w, h, "".join(cols)))


def render_solo(s, now):
    rows = [r for r in s["rows"] if not r.get("could_not")]
    bad = [cnl("the HanSolo runs on " + r["machine"], r["could_not"]) for r in s["rows"] if r.get("could_not")]
    live = [r for r in rows if r["state"] in ("running", "between")]
    stop = [r for r in rows if r["state"] in ("stopped", "dead")]
    walks = sn_walks(rows, now)
    ready = [w for w in walks if w["state"] in SN_READY]
    nowalk = [w for w in walks if w["state"] == "free"]
    machines = sorted({r["machine"] for r in s["rows"]})
    accts = s.get("accounts") or {}
    out = [SN_CSS, '<div class="sn">']
    boxes = [("ready for your walk", len(ready), "#8aa24a"), ("waiting on a review", len(walks) - len(ready), "#6d6252"),
             ("running now", len(live), "#4f97d6"), ("stopped without DONE", len(stop), "#ff6b5a" if stop else SN_EDGE)]
    bx = ['<div class="box" style="--c:%s"><b>%d</b><span>%s</span></div>' % (c, n, html.escape(w)) for w, n, c in boxes]
    # each account's week left as a bar, with the runs drawing on it now
    ab = []
    for k, v in sorted(accts.items()):
        on = [r["mod"] for r in live if r.get("account") == k]
        colr = "#8aa24a" if v["left"] > 30 else "#c98536" if v["left"] > 10 else "#ff6b5a"
        ab.append('<div class="acc"><div><span class="an">%s</span> <span class="m">%d%% of the week left%s</span></div><div class="strip">'
                  '<i style="width:%d%%;background:%s"></i></div></div>' % (
                      T(k), v["left"], T(" · now: " + ", ".join(on)) if on else "", max(0, min(100, v["left"])), colr))
    out.append('<div class="boxes">%s<div class="box accs" style="--c:%s;flex:2 1 260px;text-align:left">%s</div></div>'
               % ("".join(bx), SN_EDGE, "".join(ab) or '<span class="m">account room: %s</span>' % T(
                   s.get("accounts_why") or "unread")))
    out += bad
    out.append("<h2>Your walks: %d ready now%s</h2>" % (len(ready), (" (%s)" % ", ".join(w["mod"] for w in ready))
                                                           if ready else ""))
    out.append('<p class="m">A build is READY when its own walk request is open, you gave no verdict after it, and no '
               'review of it is still running. READY · GAME BUSY means the save waits on a game another run holds; '
               'FAULTS OPEN means its newest review found faults and the choice to walk now or fix first is yours.</p>')
    out.append(sn_walk_html(walks))
    out.append("<h2>Running now (%d)</h2>" % len(live))
    if not live:
        out.append('<p class="m">No HanSolo loop is live on a machine read.</p>')
    for r in sorted(live, key=lambda r: (r["machine"], r["mod"])):
        a = accts.get(r.get("account") or "")
        out.append('<div class="card" style="--c:%s"><div><b>%s</b> %s %s &nbsp;<span class="m">%s · %s · %s</span></div>'
                   '<div style="display:flex;gap:14px;align-items:center;margin-top:4px">%s<div class="m" '
                   'style="font-size:12.5px">%s<br>%s · last commit %s · %s spent</div></div>%s%s</div>' % (
                       SN_MODEL.get(r["model"], SN_EDGE), T(r["mod"]), T(r["kind"]), sn_chip(r["state"]),
                       T(r["machine"]), T(r["model"]), T(r["run"]), sn_spark(r), T(r["bars"]),
                       T(r.get("title") or r["state"]),
                       T((age(r["last_commit"]) + " ago") if r["last_commit"] is not None else "none yet"), T(r["spend"]),
                       '<div class="acct">account: %s%s</div>' % (T(r.get("account") or "unknown"),
                                                                   (" · %d%% of its week left" % a["left"]) if a else ""),
                       ('<div class="m" style="font-size:12.5px">last: %s</div>' % T(r["last_action"]))
                       if r.get("last_action") else ""))
    svg, shown, older = sn_lanes(rows, now)
    out.append("<h2>Each mod over the last 48 hours</h2>")
    out.append('<p class="m">One lane per mod. Top track: the build run, one block per session (a fix pass is a new '
               'session), a tick at each finished version, and a dashed line for the share of bars its own sheet calls '
               'passing. Bottom track: each fresh review, with a dot for the share it checked passing and a square per '
               'finding. Converging reads as dots that rise to the top and fewer red and amber squares each round.%s</p>'
               % ((" %d mods with no run in the window are in the table below." % older) if older else ""))
    out.append('<div style="overflow-x:auto">%s</div>' % svg)
    out.append("<h2>Every run, one line (%d)</h2>" % len(rows))
    head = ["machine", "job", "run id", "kind", "state", "model / account", "started", "bars", "findings", "tokens spent"]
    trs = []
    for r in sorted(rows, key=lambda r: (r["state"] not in ("running", "between"), -(r.get("started") or 0))):
        c = sn_counts(r)
        fnd = ", ".join("%d %s" % (c[k], lab) for k, _, lab in SN_FIND if c[k]) if r.get("findings") else (
            "none" if r.get("findings_read") else "")
        # the job column is the job's label ("SOLO: <mod or topic> <review|helper>", HanSolo harness/label.py); the run id
        # is data in its own column. A run with no label reads so; no label is made up here.
        trs.append([T(r["machine"]), T(r["label"] or "no label recorded"), T(r["run"]), T(r["kind"]), sn_chip(r["state"]),
                    T(r["model"]) + sn_acct(r, why=False),
                    T(pac(r["started"])) if r.get("started") else "unknown", T(r["bars"]), T(fnd), T(r["spend"])])
    out.append('<div style="overflow-x:auto">%s</div>' % table(head, trs) if trs else '<p class="m">No run read.</p>')
    out.append('<p class="m">Read by HanSolo\'s own <code>now.py --json</code> of each run folder whose loop record names '
               'the machine (machines read: %s). Findings: the fault headings of a review\'s outbox/findings.md, its own '
               'marks deciding red (a player would mind) and grey (polish). Tokens spent: weighted tokens (weighted_v2) '
               'of the job\'s sessions, the running one so far; a Gemini job shows counted tokens marked unpriced; a '
               'session with no reading makes a floor. Account: the account folder the run draws on (run.env, else the '
               'loop\'s environment); its week left is the account watch\'s last reading.</p>' % T(", ".join(
                   m + ("" if any(r["machine"] == m for r in rows) else " (COULD NOT LOOK)") for m in machines)))
    out.append("</div>")
    return "\n".join(out)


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
    if "roadmap" in results:
        rows.append(['<a href="roadmap.html">Mod roadmap</a>', "every mod of the plan: stage, bars, faults, walks, cost",
                     T(results["roadmap"])])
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


def refresh_roadmap(now, state_dir, site):
    """The mod roadmap (mod_roadmap.py) is a page of its own: it writes itself into the site folder, or it fails and the
    old page stays there, whose "Updated" time shows its age. -> the word for the index and status.json."""
    try:
        import mod_roadmap
        os.makedirs(site, exist_ok=True)
        _, say = mod_roadmap.refresh(os.path.join(site, "roadmap.html"), state_dir, now)
        for line in say:
            print("mod roadmap: " + line)
        return "made"
    except (Exception, SystemExit) as e:   # SystemExit: HanSolo's storage_root() and the untracked filter end this way
        print("mod roadmap: NOT BUILT, the old page stays: %s: %s" % (type(e).__name__, e), file=sys.stderr)
        return "not built this pass; the old page stays"


def build(now, state_dir, site, extra=None):
    data, gathered, results, pages_out = {}, {}, dict(extra or {}), {}
    gatherers = {"fleet": gather_fleet, "solo": lambda t: gather_solo(t, state_dir), "code": lambda t: gather_code(t, state_dir),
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
    results = build(now, state_dir, site, {"roadmap": refresh_roadmap(now, state_dir, site)})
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
