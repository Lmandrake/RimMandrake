#!/usr/bin/env python3
"""mod_roadmap_read.py: the figures of every HanSolo run, read on each machine and joined, for the public mod roadmap.

Boundary page: design/specs/2026-12-18-public-monitors/boundary.md (section "The mod roadmap").

    mod_roadmap_read.py probe     read THIS machine's ~/hansolo clone, print one JSON object
    (import) gather(state_dir)    probe every machine of harness/fleet.py's list, join their answers

One machine runs a run; the 10 minute sync carries its text files to the other machine, but not its session transcripts.
So each fact of a run is taken from the machine that runs (or last ran) it, and each SESSION's tokens from whichever
machine holds that session's transcript. A run that moved between machines numbers its sessions from 1 again, so a
session is known by its tag, never by its number.

It reuses HanSolo's own readers: now.gather_bars, now._weigh and the model catalog, fix_batch.check (what is open),
fix_batch.HEADING and ID (what a finding is). It writes nothing into a run folder; its one cache (finished sessions'
tokens) is in the machine's agent storage.
"""
import glob
import json
import os
import re
import socket
import subprocess
import sys
import time

RUN = re.compile(r"^([A-Za-z0-9_]+?)((?:Review|Blind)[A-Za-z0-9]*)?-(\d{8}T\d{6}Z)$")
STAMP = re.compile(r"^(\d{8}T\d{6}Z)_")
VERDICT = re.compile(r"^(\d{8}T\d{6}Z)_walk\d*_verdict\.md$")
ANSWER = re.compile(r"^(\d{8}T\d{6}Z)_(?:walk\d*_verdict|\w*(?:answer|card|ruling|decision|verdict))")   # his answer to a run
OLD = re.compile(r"previous|earlier|re-?checked|are they fixed|is each fix|still (?:hold|fixed)|\bfixes of\b|"
                 r"first review's|review \d+'s", re.I)
LISTED = re.compile(r"^\s*[-*]\s+\*\*(\S+?)\.\s")      # "- **F6. Breach half of a lure ...": a finding in a list, where
#                                                        "- **WM4-1: closed.**" is a word on an earlier one
NOT_A_FAULT_ID = re.compile(r"^(?:Pass|Part|Step|Bar)-?\d", re.I)
ASIDE = ("set", "aside", "moved", "dropped", "parked", "withdrawn")     # a bar he took out of this mod: neither passing nor failing
CACHE_V = 4


def epoch(stamp):
    import calendar
    return calendar.timegm(time.strptime(stamp, "%Y%m%dT%H%M%SZ"))


def read(path):
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as fh:
            return fh.read()
    except OSError:
        return None


# ------------------------------------------------------------------------------------------------ faults of a review

def finding_ids(text, fix_batch):
    """-> the ids of the faults a review wrote up as its own, in order. A fault is a heading that opens with an id
    ("## F1. ...", "### EKR3-2. ...") or a list item with a bold id ("- **F6. ...**"). The parts of the page that check
    an earlier review's faults again are left out."""
    out, old, stays = [], 0, False    # old: the heading level of the part on earlier faults, 0 outside one
    for ln in text.splitlines():
        h = re.match(r"^(#{1,4})\s+(.*)", ln)
        if h:
            m = fix_batch.HEADING.match(ln)
            ids = [i for i in fix_batch.ID.findall(m.group(1)) if not NOT_A_FAULT_ID.match(i)] if m else []
            level = len(h.group(1))
            if not ids:
                if OLD.search(h.group(2)):
                    old = level
                    stays = "still hold" in h.group(2).lower()   # "Earlier findings that still hold": its faults follow
                elif old and level <= old:                       # at its own level; else the same level ends the part
                    old, stays = 0, False
                continue
            if old and level <= old and not stays:
                old = 0
        else:
            m = LISTED.match(ln)
            ids = [m.group(1)] if m and fix_batch.ID.fullmatch(m.group(1)) else []
        if ids and not old and ids[0] not in out:
            out.append(ids[0])
    return out


def fault_list(run, fix_batch):
    """-> {"open": [the head of each open line], "all": [the head of every line], "handed": [findings files given to the
    builder]} of a builder's run, or {"why": cause}. "Open" is fix_batch.check's answer. The reviews are not looked at
    here: one can lie on the other machine, so open_faults() joins them later."""
    try:
        open_, _closed, _delivered = fix_batch.check(run)
        lines = fix_batch.lines(run)
    except fix_batch.CouldNotLook as e:
        return {"why": "the fault list could not be read (%s)" % str(e).split(":")[0]}

    def head(body):
        m = fix_batch.HEAD.match(body)
        return m.group(1) if m else body
    handed = glob.glob(os.path.join(glob.escape(run), "inbox", "**", "*findings*"), recursive=True)
    return {"open": [head(re.sub(r"^\[[^\]]*\]\s*", "", b)) for b in open_], "all": [head(b) for _, b in lines],
            "handed": [os.path.basename(p) for p in handed]}


def open_faults(ledger, last):
    """(the builder's fault_list, the newest finished review or None) -> (open, closed by the builder alone), or
    (None, cause); (None, None) = nobody has listed a fault yet. A review the builder was not handed yet is open whole.
    The newest review's faults that its builder closed have been looked at by no reviewer since."""
    if "why" in ledger:
        return None, ledger["why"]
    if not last:
        return (len(ledger["open"]), 0) if ledger["all"] or ledger["handed"] else (None, None)
    tag = "review_" + re.sub(r"^(?:Review|Blind)", "", last["suffix"]).lower()
    if not any(tag in x.lower() for x in ledger["handed"] + ledger["all"]):
        return len(ledger["open"]) + len(last["faults"]), 0
    mine = " ".join(h for h in ledger["open"] if tag in h.lower())
    left = sum(1 for i in last["faults"] if re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(i), mine))
    return len(ledger["open"]), len(last["faults"]) - left


def bar_titles(text):
    """-> {bar number: title} from a BARS.md. The title is the bold part; one that stops inside its sentence ("Felling
    it is a project of days,") goes on to the end of that sentence."""
    out = {}
    for m in re.finditer(r"(?m)^\s*(\d+)\.\s+\*\*(.+?)\*\*([^\n]*(?:\n(?!\s*\d+\.\s|\s*$|#)[^\n]*)*)", text):
        title = m.group(2).strip()
        if title[-1:] in ",;:":
            rest = re.split(r"[.;](?:\s|$)|\s(?=Fails if)", " ".join(m.group(3).split()), maxsplit=1)[0]
            title = (title + " " + rest.replace("*", "")).rstrip(" ,;:")
        out[int(m.group(1))] = title.rstrip(".")
    return out


# ------------------------------------------------------------------------------------------------------ design passes

PASS = re.compile(r"^(DEEP_PASS|DESIGN_PASS(?:_\d+)?)(_BRIEF|_GUIDE)?\.md$")


def design_state(files):
    """The file names of one concept folder -> "written", "open" (it was ordered, and no plan is there yet), or None (no
    design pass). A later pass counts before an earlier one."""
    got = {}
    for m in filter(None, map(PASS.match, files)):
        n = int((re.findall(r"\d+", m.group(1)) or [1])[0])
        key = (m.group(1) == "DEEP_PASS", n)
        got[key] = got.get(key, False) or not m.group(2)
    return None if not got else "written" if got[max(got)] else "open"


# --------------------------------------------------------------------------------------------- what waits on the owner

def questions_open(text):
    """-> how many numbered questions to the owner carry no answer. A section for another run or for the Conductor, and
    a question marked answered, closed or settled, do not count."""
    n, his = 0, True
    for ln in text.splitlines():
        if ln.startswith("#"):
            his = not re.search(r"answered|wholegame|conductor|not the owner|history|pick sheet|for \w+' run", ln, re.I)
        elif his and re.match(r"^\**\d+\.\s", ln) and not re.search(
                r"answered|closed|settled|not the owner|for (?:the )?(?:wholegame|conductor)", ln[:90], re.I):
            n += 1
    return n


def commit_times(root):
    """-> {path under runs/: time of its last commit}. A checkout's mtime is when the sync wrote the file here, so on the
    machine that did not write it only the commit time is true."""
    p = subprocess.run(["git", "-C", root, "log", "--since=30 days ago", "--format=@%ct", "--name-only", "--",
                        "runs/*/outbox/walk_request*.md", "runs/*/outbox/questions.md", "runs/*/BAR_STATUS.md"],
                       capture_output=True, text=True, timeout=300)   # danger: a dead disk read never ends; longest 0.7 s
    out, t = {}, None
    for ln in p.stdout.splitlines():
        if ln.startswith("@"):
            t = int(ln[1:])
        elif ln and ln not in out:
            out[ln] = t
    return out


# ------------------------------------------------------------------------------------------------- sessions and tokens

def usage_of(paths, now):
    """-> weighted_v2 tokens of the assistant messages in these files, each message once and at ITS model's price;
    None when they hold no message. A run changes models between sessions, so one price for the run would be wrong."""
    best = {}
    for p in paths:
        with open(p, encoding="utf-8", errors="replace") as fh:
            for ln in fh:
                if '"usage"' not in ln or '"assistant"' not in ln:
                    continue
                try:
                    m = json.loads(ln).get("message")
                except (ValueError, AttributeError):
                    continue
                u = m.get("usage") if isinstance(m, dict) else None
                if not isinstance(u, dict) or not m.get("id") or str(m.get("model")).startswith("<"):
                    continue
                old = best.get(m["id"])
                if old is None or (u.get("output_tokens") or 0) > (old[1].get("output_tokens") or 0):
                    best[m["id"]] = (m.get("model"), u)
    if not best:
        return None
    cat, why = now.models_catalog()
    if cat is None:
        raise LookupError("no price catalog: %s" % why)
    total = 0
    for model, u in best.values():
        w, why = now.weighted_tokens(cat, {"usage": u}, model)
        if w is None:
            raise LookupError(why)
        total += w
    return total


def session_tokens(run, s, now):
    """-> {"tokens": n, "floor": bool} or {"why": cause}. In order: the transcript's result row (Claude Code's own
    count, by model, with every helper), Claude Code's session store (the session and its helpers; a session that was
    ended from outside has no result row), the transcript's own messages (a floor: it leaves the helpers out)."""
    stream = os.path.join(run, "metrics", s["tag"] + ".jsonl")
    row = now._result_row(stream)[0]
    if row is not None:
        n, why = now.weighted_tokens(now.models_catalog()[0], row, None)
        if n is not None:
            return {"tokens": n, "floor": False}
    sid = s.get("sid") or now._stream_session_id(stream)[0]
    if sid:
        key = now._project_key(run)
        for base in sorted(glob.glob(os.path.expanduser("~/.claude/projects")) +
                           glob.glob(os.path.expanduser("~/.claude-accounts/*/projects"))):
            main = os.path.join(base, key, sid + ".jsonl")
            if os.path.isfile(main):
                n = usage_of([main] + sorted(glob.glob(os.path.join(base, key, sid, "subagents", "*.jsonl"))), now)
                if n is not None:
                    return {"tokens": n, "floor": False}
    if not os.path.isfile(stream):
        return {"why": "no transcript"}
    if now._agy_usage(stream)[0] is not None:
        return {"why": "a model with no price"}
    n = usage_of([stream], now)
    return {"tokens": n, "floor": True} if n is not None else {"why": "an empty transcript"}


def sessions(run, live, cache, now):
    """-> [{tag, start, end, live, tokens | why, floor}] by tag. A session that ended without an end row ends at its
    transcript's last write, when this machine holds the transcript."""
    by = {}
    for ln in (read(os.path.join(run, "metrics", "sessions.jsonl")) or "").splitlines():
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        if not isinstance(r, dict) or not r.get("tag"):
            continue
        s = by.setdefault(r["tag"], {"tag": r["tag"], "start": None, "end": None, "sid": None})
        s["start"], s["end"] = r.get("start") or s["start"], r.get("end") or s["end"]
        s["sid"] = r.get("session_id") or s["sid"]
    rows = [by[k] for k in sorted(by)]
    latest = max(rows, key=lambda x: (x["start"] or 0, x["tag"])) if rows else None
    for s in rows:
        s["live"] = bool(live and s is latest and not s["end"])
        stream = os.path.join(run, "metrics", s["tag"] + ".jsonl")
        wrote = os.path.getmtime(stream) if os.path.isfile(stream) else None
        s["wrote"] = wrote
        if not s["end"] and not s["live"]:
            s["end"] = wrote
        key = "%s/%s" % (os.path.basename(run), s["tag"])
        old = cache.get(key)
        if old and old.get("wrote") == wrote and wrote is not None:
            s.update(old["got"])
            continue
        try:
            got = session_tokens(run, s, now)
        except (OSError, LookupError, ValueError, TypeError) as e:
            got = {"why": "tokens unreadable (%s)" % type(e).__name__}
        s.update(got)
        if wrote is not None and "tokens" in got:
            cache[key] = {"wrote": wrote, "got": got}
    return rows


# ------------------------------------------------------------------------------------------------------- one machine

def read_run(root, name, ctimes, cache, mods):
    now, fix_batch = mods
    run = os.path.join(root, "runs", name)
    m = RUN.match(name)
    try:
        loop = json.loads(read(os.path.join(run, "metrics", "loop.json")) or "{}")
    except ValueError:
        loop = {}
    here = str(loop.get("host") or "").split(".")[0].lower() == socket.gethostname().split(".")[0].lower()
    live = bool(here and loop.get("state") == "running" and now.pid_alive(loop.get("pid")))
    out = {"run": name, "mod": m.group(1), "suffix": m.group(2) or "", "stamp": m.group(3), "here": here, "live": live,
           "at": loop.get("at") or loop.get("started") or 0, "loop": loop.get("state"),
           "done": os.path.exists(os.path.join(run, "DONE"))}

    def when(rel):
        p = os.path.join(run, rel)
        if not os.path.isfile(p):
            return None
        return min(os.path.getmtime(p), ctimes.get("runs/%s/%s" % (name, rel)) or float("inf"))

    bars, titles = now.gather_bars(run, []), bar_titles(read(os.path.join(run, "concept", "BARS.md")) or "")
    out["bars_why"] = None if bars["rows"] else "no list of bars"
    out["bars"] = []
    for b in bars["rows"]:
        word = (re.findall(r"BAR_STATUS word '(\w+)", b["note"]) or [""])[0].lower()
        state = "aside" if word in ASIDE else b["state"]
        if b["n"] < 1 or (b.get("added") and state == "unreadable"):   # "0.1.0: ..." is a version's line, not bar 0
            continue
        out["bars"].append([b["n"], None if b.get("added") else titles.get(b["n"], b["title"]), state])
    out["bars_at"] = when("BAR_STATUS.md")

    text = "\n".join(read(p) or "" for p in sorted(glob.glob(os.path.join(run, "outbox", "findings*.md"))))
    out["faults"] = finding_ids(text, fix_batch) if text.strip() else None

    names = [os.path.basename(p) for p in glob.glob(os.path.join(glob.escape(run), "inbox", "**", "*"), recursive=True)]
    out["verdicts"] = sorted({v.group(1) for v in map(VERDICT.match, names) if v})
    out["answered_at"] = max([epoch(v.group(1)) for v in map(ANSWER.match, names) if v], default=None)
    out["requests"] = [t for t in (when(os.path.relpath(p, run)) for p in
                                   glob.glob(os.path.join(run, "outbox", "walk_request*.md"))) if t]
    q = read(os.path.join(run, "outbox", "questions.md"))
    out["questions"], out["questions_at"] = questions_open(q or ""), when("outbox/questions.md")

    out["versions"] = {}
    for p in glob.glob(os.path.join(run, "mod", "*", "About", "About.xml")):
        v = re.search(r"<modVersion>\s*([^<\s]+)", read(p) or "")
        v = v.group(1) if v else None
        if not v:   # the build file's version, but not 1.0.0: that is the template's, no word of the builder
            got = [m.group(1) for q in glob.glob(os.path.join(os.path.dirname(os.path.dirname(p)), "**", "*.csproj"), recursive=True)
                   for m in [re.search(r"<Version>\s*([^<\s]+)", read(q) or "")] if m and m.group(1) != "1.0.0"]
            v = got[0] if got else None
        out["versions"][p.split(os.sep)[-3]] = v
    if not out["suffix"]:
        out["ledger"] = fault_list(run, fix_batch)
    out["sessions"] = sessions(run, live, cache, now)
    return out


def probe(root=None):
    root = os.path.expanduser(root or os.environ.get("HANSOLO_HOME") or "~/hansolo")
    sys.path.insert(0, os.path.join(root, "harness"))
    import fix_batch
    import fleet
    import now
    os.environ.pop("CLAUDE_CONFIG_DIR", None)
    cache_path = os.path.join(fleet.storage_root(), "rimmandrake", "public_monitors", "roadmap_sessions.json")
    try:
        cache = json.loads(read(cache_path) or "{}")
        cache = cache["rows"] if cache.get("v") == CACHE_V else {}
    except (ValueError, KeyError, AttributeError):
        cache = {}
    ctimes = commit_times(root)
    names = sorted(n for n in os.listdir(os.path.join(root, "runs")) if RUN.match(n))
    runs = [read_run(root, n, ctimes, cache, (now, fix_batch)) for n in names]
    os.makedirs(os.path.dirname(cache_path), exist_ok=True)
    with open(cache_path + ".tmp", "w", encoding="utf-8") as fh:
        json.dump({"v": CACHE_V, "rows": cache}, fh)
    os.replace(cache_path + ".tmp", cache_path)
    concepts, passes = {}, {}
    for p in glob.glob(os.path.join(root, "concepts", "*", "BARS.md")):
        concepts[p.split(os.sep)[-2]] = [[n, t, "untested"] for n, t in bar_titles(read(p) or "").items()]
    for p in glob.glob(os.path.join(root, "concepts", "*", "*_PASS*.md")):
        if PASS.match(os.path.basename(p)):
            passes.setdefault(p.split(os.sep)[-2], []).append(os.path.basename(p))
    return {"at": time.time(), "runs": runs, "concepts": concepts, "passes": passes}


# ------------------------------------------------------------------------------------------------------ both machines

def join(answers):
    """[probe answer, ...] -> {run name: record}. The record is the one of the machine whose loop is alive, else of the
    newest loop entry; its sessions are the union by tag, each with the reading of the machine that has its transcript.
    An answer kept from an earlier pass ("old": True) can no longer say that something runs now: live reads None."""
    out = {}
    for a in answers:
        for r in a["runs"]:
            if a.get("old"):
                r = dict(r, live=None if r["live"] else r["live"],
                         sessions=[dict(s, live=False) for s in r["sessions"]])
            have = out.get(r["run"])
            if have is None:
                out[r["run"]] = r
                continue
            key = lambda x: (x["live"] is True, x["at"], x["live"] is None, x["here"])  # noqa: E731
            best, other = (r, have) if key(r) > key(have) else (have, r)
            by = {s["tag"]: s for s in other["sessions"]}
            for s in best["sessions"]:
                o = by.get(s["tag"])
                if o and "tokens" in o and ("tokens" not in s or (s.get("floor") and not o.get("floor"))):
                    s = dict({k: v for k, v in s.items() if k != "why"}, tokens=o["tokens"], floor=o["floor"],
                             end=s["end"] or (None if s["live"] else o["end"]), wrote=o["wrote"])
                elif o:
                    s = dict(s, end=s["end"] or (None if s["live"] else o["end"]), wrote=s["wrote"] or o["wrote"])
                by[s["tag"]] = s
            out[r["run"]] = dict(best, sessions=[by[k] for k in sorted(by)])
    return out


def join_designs(answers):
    """-> ({concept: its bars}, {concept: "written" | "open"}). A concept folder reaches the other machine later, so the
    answer is what any machine holds."""
    concepts, files = {}, {}
    for a in reversed(answers):
        concepts.update(a["concepts"])
        for k, names in a.get("passes", {}).items():
            files.setdefault(k, []).extend(names)
    return concepts, {k: design_state(v) for k, v in files.items()}


def gather(state_dir, root=None):
    """-> {"runs": {name: record}, "concepts": {...}, "designs": {...}, "unread": [age in seconds of each machine's kept answer, or None
    for a machine that never answered]}. A machine that does not answer keeps its last answer, marked old."""
    root = os.path.expanduser(root or os.environ.get("HANSOLO_HOME") or "~/hansolo")
    sys.path.insert(0, os.path.join(root, "harness"))
    import fleet
    answers, unread = [], []
    with open(os.path.abspath(__file__), encoding="utf-8") as fh:
        source = fh.read()
    for m in fleet.load_machines():
        kept = os.path.join(state_dir, "roadmap_facts_%s.json" % m["name"])
        try:
            # danger: a dead ssh or drive read holds the public timer; longest measured is in the boundary page
            rc, so, se, _ = fleet.call(m, "python3 - probe", source, timeout=1200)
            if rc:
                raise ValueError((se.strip().splitlines() or ["exit %d" % rc])[-1])
            got = json.loads(so)
            with open(kept + ".tmp", "w", encoding="utf-8") as fh:
                fh.write(so)
            os.replace(kept + ".tmp", kept)
        except (OSError, ValueError, subprocess.TimeoutExpired) as e:
            print("mod roadmap: %s did not answer: %s" % (m["name"], e), file=sys.stderr)
            text = read(kept)
            if text is None:
                unread.append(None)
                continue
            got = dict(json.loads(text), old=True)
            unread.append(time.time() - got["at"])
        answers.append(got)
    if not answers:
        raise RuntimeError("no machine answered and none answered before")
    concepts, designs = join_designs(sorted(answers, key=lambda a: bool(a.get("old"))))
    return {"runs": join(answers), "concepts": concepts, "designs": designs, "unread": unread}


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Print this machine's run facts as JSON; mod_roadmap.py joins the machines.")
    ap.add_argument("what", choices=["probe"])
    ap.parse_args()
    print(json.dumps(probe()))
