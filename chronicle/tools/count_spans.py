#!/usr/bin/env python3
"""The chronicle's counted record: one counts.json per fixed two-week span of the project's history, made by a
script with no model (chronicle step 1; line RIMMANDRAKE_BUILD_CHRONICLE_COUNTED_RECORD_AND_READER_CALIBRATION).

Every value is a number, a list, or a string that starts `UNMEASURED: <cause>` (the script could not look) or
`INFERRED: <rule>` (a rule fills a gap the records leave). A count of 0 means the script looked and found none.

Subcommands
  index-sessions [--projects DIR] [--host NAME]   stdlib only, so it runs on any machine over ssh
        (`ssh <host> python3 - index-sessions --host <host> < count_spans.py > sessions_<host>.jsonl`).
        One JSON line per Claude Code session of this project in ~/.claude/projects: start, end, entrypoint,
        accounts, Remote Control registration, human-turn times, and tokens per model per Pacific day.
        Transcripts are deleted by Claude Code after about 30 days, so this index is the durable copy.
  build --repo R --old-repo O --sessions F... --run-speed F... --out DIR
        Writes DIR/<NN>_<start>_<end>/counts.json and pictures.txt for every span up to now.

Spans: 14 Pacific days each, from 2026-08-05 (the first commit of the old history, "Initial commit: RimMaster
campaign design corpus"). The last span is partial and says so.
"""
import argparse
import collections
import datetime as dt
import glob
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

try:
    from zoneinfo import ZoneInfo
    PACIFIC = ZoneInfo("America/Los_Angeles")
except Exception:  # pragma: no cover - zoneinfo is in every Python this repo runs
    PACIFIC = None

EPOCH_DAY = dt.date(2026, 8, 5)
SPAN_DAYS = 14
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tga", ".dds", ".psd")
# The paths whose line diffs are not summed commit by commit: append-only ledger shards and projections, whose diffs
# cost about 118 s per 2,000 commits against 6.5 s for everything else (measured 2026-12-13 on ~/rm/bench). Their
# lines are measured once per span as the net diff of the span's first and last trees instead.
STATE_PREFIX = "infrastructure/state"


# ---------------------------------------------------------------------------------------------------- time and spans

def pacific(ts):
    """epoch seconds -> aware datetime in Pacific time."""
    return dt.datetime.fromtimestamp(ts, PACIFIC)


def span_of(ts):
    """epoch seconds -> span number (1-based) by the Pacific calendar day, or 0 before the first span."""
    d = pacific(ts).date()
    if d < EPOCH_DAY:
        return 0
    return (d - EPOCH_DAY).days // SPAN_DAYS + 1


def span_bounds(n):
    """span number -> (first Pacific day, last Pacific day)."""
    start = EPOCH_DAY + dt.timedelta(days=(n - 1) * SPAN_DAYS)
    return start, start + dt.timedelta(days=SPAN_DAYS - 1)


def span_end_epoch(n):
    """the first second after span n, as epoch seconds."""
    start, last = span_bounds(n)
    nxt = dt.datetime.combine(last + dt.timedelta(days=1), dt.time(0), PACIFIC)
    return nxt.timestamp()


def span_start_epoch(n):
    start, _ = span_bounds(n)
    return dt.datetime.combine(start, dt.time(0), PACIFIC).timestamp()


def iso_ts(s):
    """ISO-8601 (with Z) -> epoch seconds, or None."""
    if not s:
        return None
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def um(cause):
    return "UNMEASURED: " + cause


def inf(rule):
    return "INFERRED: " + rule


# ------------------------------------------------------------------------------------------------ session indexing

# /mnt/d/ClaudeWork/scratch is this project's storage root on both machines (judges, art prompts, probes); a home
# folder ~/ClaudeWork/scratch holds other projects' consults (measured 2026-12-13: 3 of 3 sessions there were not this
# project's), so only the /mnt/d one counts.
RM_PATH = re.compile(r"rimmandrake|rimworld|rimmaster|/rm/|/rm$|/rmbig/|/\.seat-tmp/|/tmp/rm-|/mnt/d/claudework/scratch|"
                     r"claudework/rimmandrake|jawa|utinni", re.I)
HUMAN_SKIP = re.compile(r"^\s*(<|\[RimFlow|Caveat:|wake\. Fresh|CONTINUED BY ITSELF)|nobody typed this", re.I)
MSG_ID = re.compile(r'"id":\s?"(msg_[^"]+)"')
IS_ASSISTANT = re.compile(r'"type":\s?"assistant"')
IS_USER = re.compile(r'"type":\s?"user"')
TS = re.compile(r'"timestamp":\s?"([^"]+)"')


def is_rm_cwd(cwd):
    """True when a session's working directory belongs to this project (rule in RM_PATH)."""
    return bool(cwd) and bool(RM_PATH.search(cwd.replace("\\", "/")))


def _text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        for b in content:
            if isinstance(b, dict) and b.get("type") == "tool_result":
                return None
        return " ".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    return None


def is_human_turn(d):
    """A user line typed by a person. Newer Claude Code marks it (origin.kind == "human"); older lines carry no mark,
    and then the rule is: an interactive session (entrypoint cli), not meta, not a tool result, and not a launch,
    wake or hook text (HUMAN_SKIP)."""
    if d.get("type") != "user" or d.get("isMeta") or d.get("isSidechain"):
        return False
    origin = d.get("origin")
    if isinstance(origin, dict):
        return origin.get("kind") == "human"
    if d.get("promptSource") in ("sdk", "system"):
        return False
    if d.get("entrypoint") != "cli":
        return False
    text = _text_of((d.get("message") or {}).get("content"))
    if not text or not text.strip():
        return False
    return not HUMAN_SKIP.search(text)


def _scan_file(path, acc, seen_ids, main):
    """Read one transcript file into acc (the session's running record)."""
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            m = TS.search(line)
            if m:
                t = iso_ts(m.group(1))
                if t:
                    acc["first"] = t if acc["first"] is None else min(acc["first"], t)
                    acc["last"] = t if acc["last"] is None else max(acc["last"], t)
            if '"usage"' in line and IS_ASSISTANT.search(line):
                mid = MSG_ID.search(line)
                key = mid.group(1) if mid else None
                if key and key in seen_ids:
                    continue
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                if d.get("type") != "assistant":
                    continue
                msg = d.get("message") or {}
                key = msg.get("id") or key
                if key:
                    if key in seen_ids:
                        continue
                    seen_ids.add(key)
                u = msg.get("usage") or {}
                model = msg.get("model") or "?"
                if model == "<synthetic>":
                    continue
                t = iso_ts(d.get("timestamp")) or acc["last"]
                day = pacific(t).date().isoformat() if t else "?"
                cc = u.get("cache_creation") or {}
                total_cw = u.get("cache_creation_input_tokens") or 0
                w5, w1 = cc.get("ephemeral_5m_input_tokens"), cc.get("ephemeral_1h_input_tokens")
                if not isinstance(w5, int) or not isinstance(w1, int) or w5 + w1 != total_cw:
                    w5, w1 = 0, total_cw  # weighed at the dearer 1h rate, never a guess in the cheap direction
                row = acc["tok"].setdefault(day, {}).setdefault(model, [0, 0, 0, 0, 0, 0])
                row[0] += u.get("input_tokens") or 0
                row[1] += w5
                row[2] += w1
                row[3] += u.get("cache_read_input_tokens") or 0
                row[4] += u.get("output_tokens") or 0
                row[5] += 1
                continue
            if not main:
                continue
            if '"session-owner"' in line or '"bridge-session"' in line or '"custom-title"' in line:
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                if d.get("type") == "session-owner" and d.get("accountUuid"):
                    acc["accounts"].add(d["accountUuid"])
                elif d.get("type") == "bridge-session":
                    acc["rc"] = True
                    if d.get("ownerAccountUuid"):
                        acc["accounts"].add(d["ownerAccountUuid"])
                elif d.get("type") == "custom-title" and not acc["title"]:
                    acc["title"] = (d.get("customTitle") or "")[:80]
                continue
            if IS_USER.search(line):
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                if d.get("type") != "user":
                    continue
                if acc["cwd"] is None and d.get("cwd"):
                    acc["cwd"] = d["cwd"]
                if acc["entrypoint"] is None and d.get("entrypoint"):
                    acc["entrypoint"] = d["entrypoint"]
                if acc["first_prompt"] is None and not d.get("isMeta"):
                    text = _text_of((d.get("message") or {}).get("content"))
                    if text and text.strip():
                        acc["first_prompt"] = " ".join(text.split())[:120]
                if is_human_turn(d):
                    t = iso_ts(d.get("timestamp"))
                    if t:
                        acc["human"].append(int(t))


def index_one(args):
    """(project_dir, session_file) -> one session record (dict) or None when it is not this project's."""
    pdir, f = args
    sid = os.path.basename(f)[:-len(".jsonl")]
    acc = {"first": None, "last": None, "tok": {}, "accounts": set(), "rc": False, "title": "", "cwd": None,
           "entrypoint": None, "first_prompt": None, "human": []}
    seen = set()
    try:
        _scan_file(f, acc, seen, True)
    except OSError:
        return None
    if not is_rm_cwd(acc["cwd"] or pdir.replace("-", "/")):
        return {"_other": True}
    subs = sorted(glob.glob(os.path.join(os.path.dirname(f), sid, "subagents", "*.jsonl")))
    for s in subs:
        try:
            _scan_file(s, acc, seen, False)
        except OSError:
            pass
    return {"session": sid, "dir": os.path.basename(pdir), "cwd": acc["cwd"], "bytes": os.path.getsize(f),
            "first": acc["first"], "last": acc["last"], "entrypoint": acc["entrypoint"],
            "accounts": sorted(acc["accounts"]), "rc": acc["rc"], "title": acc["title"],
            "first_prompt": acc["first_prompt"], "human": sorted(acc["human"]), "subagents": len(subs),
            "tok": acc["tok"]}


def cmd_index(a):
    root = os.path.expanduser(a.projects)
    jobs = []
    for d in sorted(os.listdir(root)):
        p = os.path.join(root, d)
        if os.path.isdir(p):
            for f in sorted(glob.glob(os.path.join(p, "*.jsonl"))):
                jobs.append((p, f))
    other = 0
    n = 0
    with ProcessPoolExecutor(max_workers=max(1, (os.cpu_count() or 2) - 2)) as ex:
        for rec in ex.map(index_one, jobs, chunksize=8):
            if rec is None:
                continue
            if rec.get("_other"):
                other += 1
                continue
            rec["host"] = a.host
            sys.stdout.write(json.dumps(rec, sort_keys=True) + "\n")
            n += 1
    sys.stdout.write(json.dumps({"_summary": True, "host": a.host, "sessions_of_this_project": n,
                                 "sessions_of_other_projects": other, "transcript_files": len(jobs),
                                 "indexed_at": dt.datetime.now(dt.timezone.utc).isoformat()}) + "\n")


# --------------------------------------------------------------------------------------------------------- git

def git(repo, *args):
    return subprocess.run(["git", "-C", repo] + list(args), check=True, capture_output=True,
                          text=True, errors="replace").stdout


def commits_with_numstat(repo, ref, exclude_state):
    """-> list of {sha, t, subject, files:[(added|None, removed|None, path)]}. Lines of paths under STATE_PREFIX are
    not read here when exclude_state (see STATE_PREFIX); their file names come from a name-only pass."""
    fmt = "--format=\x01%H %at %P\x02%s"
    if exclude_state:
        # A path-limited log can skip commits. Use the unfiltered history for commit counts and parents.
        out = git(repo, "log", ref, fmt)
        stats = git(repo, "log", ref, "--full-history", "--no-renames", "--format=\x01%H", "--numstat",
                    "--", ".", ":(exclude)%s" % STATE_PREFIX)
        stats_by_sha = {}
        for chunk in stats.split("\x01")[1:]:
            sha, _, rows = chunk.partition("\n")
            stats_by_sha[sha] = rows.split("\n")
        names = git(repo, "log", ref, "--full-history", "--no-renames", "--format=\x01%H", "--name-only",
                    "--", STATE_PREFIX)
        state_by_sha = {}
        for chunk in names.split("\x01")[1:]:
            sha, _, rows = chunk.partition("\n")
            state_by_sha[sha] = [p for p in rows.split("\n") if p]
    else:
        out = git(repo, "log", ref, "--no-renames", fmt, "--numstat")
    commits = []
    for chunk in out.split("\x01")[1:]:
        head, _, rest = chunk.partition("\x02")
        parts = head.split()
        sha, t = parts[0], int(parts[1])
        subject, _, rows = rest.partition("\n")
        files = []
        for ln in stats_by_sha.get(sha, []) if exclude_state else rows.split("\n"):
            p = ln.split("\t")
            if len(p) == 3:
                files.append((None if p[0] == "-" else int(p[0]), None if p[1] == "-" else int(p[1]), p[2]))
        if exclude_state:
            files.extend((None, None, p) for p in state_by_sha.get(sha, []))
        commits.append({"sha": sha, "t": t, "subject": subject, "parents": parts[2:], "files": files})
    return commits


def last_commit_before(repo, ref, epoch):
    out = git(repo, "rev-list", "-1", "--before=%d" % int(epoch), ref).strip()
    return out or None


def kind_of(path):
    """One kind per file, first match wins."""
    low = path.lower()
    base = os.path.basename(low)
    if low.endswith(IMAGE_EXT):
        return "art"
    if low.startswith(STATE_PREFIX + "/") or low.startswith("conversations/"):
        return "state_and_records"
    if base.startswith("selftest_") or base.startswith("test_") or "/tests/" in low or low.startswith("tests/"):
        return "tests"
    if low.endswith(".cs"):
        return "csharp"
    if low.endswith(".py") and ("/rimflow/" in low or low.startswith("rimflow/")):
        return "pipeline_code"
    if low.endswith(".py"):
        return "python_other"
    if low.endswith(".xml"):
        return "defs_and_patches_xml"
    if low.endswith(".md") or low.endswith(".txt"):
        return "design_and_docs_text"
    return "other"


def repo_at(repo, sha):
    if not sha:
        return um("no commit before the span's end in this repository")
    files = [x for x in git(repo, "ls-tree", "-r", "--name-only", sha).split("\n") if x]
    kinds = collections.Counter(kind_of(f) for f in files)
    mods = sorted({f.split("/About/")[0] for f in files if f.endswith("/About/About.xml")})
    return {"sha": sha, "files": len(files), "by_kind": dict(sorted(kinds.items())), "mods": len(mods),
            "mod_folders": mods,
            "kind_rule": "one kind per file by first match: image extension -> art; infrastructure/state or "
                         "conversations -> state_and_records; selftest_/test_ name or tests folder -> tests; .cs -> "
                         "csharp; .py under rimflow -> pipeline_code; other .py -> python_other; .xml -> "
                         "defs_and_patches_xml; .md/.txt -> design_and_docs_text; else other. A mod is a folder "
                         "holding About/About.xml."}


PIPELINE_RE = re.compile(r"\b((?:[A-Z][A-Za-z]+ ){0,2}Pipeline)\b")
SEAT_FILE = re.compile(r"^[A-Z][A-Z_]+\.md$")


def agent_structure(repo, sha):
    if not sha:
        return um("no commit before the span's end in this repository")
    files = [x for x in git(repo, "ls-tree", "-r", "--name-only", sha).split("\n") if x]
    seats = sorted({os.path.basename(f)[:-3] for f in files
                    if f.startswith("infrastructure/agents/") and f.count("/") == 2
                    and SEAT_FILE.match(os.path.basename(f)) and "PROPOSAL" not in f and "CHARTER" not in f})
    roles = sorted({os.path.basename(f)[:-3] for f in files
                    if re.match(r"^src/RimMandrake/rimflow/roles/[^/]+\.md$", f)})
    skills = sorted({f.split("/")[1] for f in files if f.startswith("skills/") and f.count("/") >= 2})
    hooks = sorted({os.path.basename(f) for f in files if f.startswith(".claude/hooks/") and f.count("/") == 2
                    and not os.path.basename(f).startswith("selftest") and not f.endswith(".pyc")})
    rule_text = ""
    claude_lines = 0
    for p in ["CLAUDE.md"] + [f for f in files if f.startswith("infrastructure/agents/") and f.endswith(".md")
                              and f.count("/") == 2]:
        try:
            t = git(repo, "show", "%s:%s" % (sha, p))
        except subprocess.CalledProcessError:
            continue
        if p == "CLAUDE.md":
            claude_lines = t.count("\n")
        rule_text += t + "\n"
    pipes = collections.Counter(m.group(1).strip() for m in PIPELINE_RE.finditer(rule_text))
    pipes = sorted({re.sub(r"^(The|A|An|This|That|Each|Every|Our) ", "", k) for k in pipes} - {"Pipeline"})
    return {"sha": sha, "claude_md_lines": claude_lines if claude_lines else um("no CLAUDE.md at this commit"),
            "seats": seats, "roles": roles, "skills_count": len(skills), "skills": skills, "hooks": hooks,
            "pipelines_named": pipes,
            "rule": "seats: upper-case .md files directly in infrastructure/agents (CHARTER and *PROPOSAL* left "
                    "out); roles: src/RimMandrake/rimflow/roles/*.md; skills: folders under skills/; hooks: files "
                    "directly in .claude/hooks (selftests left out); pipelines: '<Name> Pipeline' phrases in "
                    "CLAUDE.md and infrastructure/agents/*.md at that commit"}


# ----------------------------------------------------------------------------------------- conversation records

CONV_HEAD = re.compile(r"- Session: `([0-9a-f-]+)`\n- Began: (\S+)\n(?:- Branch: .*\n)?- (\d+) turn\(s\) from "
                       r"(\w+), (\d+) reply block\(s\), (\d+) action\(s\)")
PHONE_RE = re.compile(r"\b(my phone|from the phone|on the phone|on my phone|remote control|from my iphone|"
                      r"via phone|by phone)\b", re.I)


def window_kind(first_text, entrypoint=None):
    """The kind of window, from its first prompt (and the transcript's entrypoint when there is one)."""
    t = (first_text or "").lstrip()
    if t.startswith("[RimFlow Dispatcher"):
        return "dispatcher_run"
    if t.startswith(("[RimFlow seat restart]", "wake. Fresh", "CONTINUED BY ITSELF")):
        return "seat_wake"
    if t.startswith("_(ran /clear)_"):
        return "interactive"
    if entrypoint == "sdk-cli" or t.startswith(("You are", "#", "Shape list item", "Work list item", "Fix ledger item",
                                                "VERIFY THE FIX", "From the Conductor", "Use only the", "Rate ",
                                                "Read ")):
        return "launched_brief"
    return "interactive"


def parse_conversation(path):
    """A Lodestar conversation record -> dict, or None when its head is not in the known form."""
    text = open(path, encoding="utf-8", errors="replace").read()
    m = CONV_HEAD.search(text[:2000])
    if not m:
        return None
    blocks = re.split(r"\n## ", text)
    user_turns = [b.split("\n", 1)[1] if "\n" in b else "" for b in blocks if b.startswith("Lukas")]
    first = user_turns[0].strip() if user_turns else ""
    phone = sum(1 for u in user_turns if PHONE_RE.search(u))
    return {"path": path, "session": m.group(1), "began": iso_ts(m.group(2)), "turns": int(m.group(3)),
            "replies": int(m.group(5)), "actions": int(m.group(6)), "bytes": len(text.encode("utf-8")),
            "kind": window_kind(first), "first": " ".join(first.split())[:120], "phone_mentions": phone}


def load_conversations(repo):
    out = []
    for p in sorted(glob.glob(os.path.join(repo, "conversations", "*.md"))):
        r = parse_conversation(p)
        if r:
            r["path"] = os.path.relpath(p, repo)
            out.append(r)
    return out


# ----------------------------------------------------------------------------------------------------- tokens

TOOL_REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def load_prices():
    """-> role_launch module (MODEL_PRICES, run_tokens, resolve_model) or the cause it could not load. Read from the
    repo this tool lives in, which is the one decider of weighted_v2."""
    sys.path.insert(0, os.path.join(TOOL_REPO, "src", "RimMandrake", "rimflow"))
    try:
        import role_launch  # noqa: E402
        return role_launch, None
    except Exception as e:  # the catalog file missing is a reason to mark tokens UNMEASURED, not to stop
        return None, "the price catalog did not load (%s)" % e


def weigh(rl, model, row):
    """row [input, cache_write_5m, cache_write_1h, cache_read, output, messages] -> weighted_v2 tokens or None."""
    u = {"input_tokens": row[0], "cache_creation_input_tokens": row[1] + row[2], "cache_read_input_tokens": row[3],
         "output_tokens": row[4], "cache_creation": {"ephemeral_5m_input_tokens": row[1],
                                                     "ephemeral_1h_input_tokens": row[2]}}
    try:
        return rl.run_tokens({"usage": u}, model)
    except Exception:
        return None


def vendor_of(model):
    m = model.lower()
    if m.startswith("claude") or any(k in m for k in ("opus", "sonnet", "haiku", "fable")):
        return "Anthropic"
    if m.startswith(("gpt", "o1", "o3", "o4", "codex")):
        return "OpenAI"
    if "gemini" in m:
        return "Google"
    return "other"


# ---------------------------------------------------------------------------------------- turn-on rules (INFERRED)

# The owner's rule (2026-12-13): "once an account is acquired, it is kept, so finding the turn on date is enough to
# infer it remains". A turn-on date here is the first commit subject (old history included) that matches the pattern.
TURN_ON = {
    "accounts": {
        "Claude (owner's own account)": r"^",
        "Claude 'steven' account": r"steven(?:'s)? account|account.{0,12}\bsteven\b",
        "Claude 'system' account": r"system account|\bsystem\b.{0,12}account",
        "OpenAI Codex account": r"\bcodex\b",
        "Google Gemini (API or Antigravity)": r"gemini|antigravity|\bagy\b",
        "JPL GenAI account": r"\bgenai\b",
    },
    "vendors": {
        "Anthropic": r"^",
        "OpenAI": r"\bcodex\b|\bgpt\b|gpt-|openai",
        "Google": r"gemini|antigravity|\bagy\b|nano banana",
        "local model (Ollama)": r"ollama|local model",
    },
    "machines": {
        "Archmagi": r"^",
        "SteveDesktop": r"stevedesktop|steve desktop|steve1|steve2",
        "Work Laptop": r"work laptop|laptop",
    },
}


def turn_on_dates(subjects):
    """subjects: [(t, subject)] sorted by time -> {group: {name: {"t":, "subject":} }}."""
    res = {}
    for group, pats in TURN_ON.items():
        res[group] = {}
        for name, pat in pats.items():
            rx = re.compile(pat, re.I)
            for t, s in subjects:
                if rx.search(s):
                    res[group][name] = {"t": t, "date": pacific(t).date().isoformat(), "subject": s[:160]}
                    break
    return res


# ------------------------------------------------------------------------------------------------------- build

def hist(values, keys):
    c = collections.Counter(values)
    return {str(k): c.get(k, 0) for k in keys}


def cmd_build(a):
    now = dt.datetime.now(dt.timezone.utc).timestamp() if not a.now else iso_ts(a.now)
    last_span = span_of(now)
    rl, price_err = load_prices()

    # commits: old history (before the re-init) and the repo of now
    old = commits_with_numstat(a.old_repo, a.old_ref, False) if a.old_repo else []
    for c in old:
        c["old"] = True
    new = commits_with_numstat(a.repo, a.ref, True)
    new_root = [c["sha"] for c in new if not c["parents"]]
    subjects = sorted([(c["t"], c["subject"]) for c in old + new])
    turn_on = turn_on_dates(subjects)

    sessions = []
    sess_summaries = []
    for f in a.sessions or []:
        for ln in open(f, encoding="utf-8"):
            r = json.loads(ln)
            (sess_summaries if r.get("_summary") else sessions).append(r)
    run_speed = []
    for f in a.run_speed or []:
        for ln in open(f, encoding="utf-8"):
            try:
                run_speed.append(json.loads(ln))
            except ValueError:
                pass
    convs = load_conversations(a.repo)
    laptop = []
    for p in sorted(glob.glob(os.path.join(a.repo, "chronicle/record/sources/work_laptop/ledgers/conversations/*.md"))):
        r = parse_conversation(p)
        if r:
            r["path"] = os.path.relpath(p, a.repo)
            laptop.append(r)

    transcripts_begin = min((s["first"] for s in sessions if s.get("first")), default=None)
    indexed_hosts = sorted({s["host"] for s in sess_summaries})
    os.makedirs(a.out, exist_ok=True)
    written = []
    for n in range(1, last_span + 1):
        s0, s1 = span_start_epoch(n), span_end_epoch(n)
        d0, d1 = span_bounds(n)
        partial = now < s1
        rec = {"span": n, "first_day": d0.isoformat(), "last_day": d1.isoformat(), "partial": partial,
               "measured_until": dt.datetime.fromtimestamp(min(now, s1), dt.timezone.utc).isoformat(),
               "time_zone": "America/Los_Angeles (Pacific; PDT to 2026-11-01, PST after)"}

        # ---- commits
        in_span = [c for c in old + new if s0 <= c["t"] < s1]
        hours = [pacific(c["t"]).hour for c in in_span]
        wdays = [WEEKDAYS[pacific(c["t"]).weekday()] for c in in_span]
        rec["commits"] = {"count": len(in_span), "from_old_history": sum(1 for c in in_span if c.get("old")),
                          "by_hour_pacific": hist(hours, range(24)), "by_weekday": hist(wdays, WEEKDAYS),
                          "rule": "author time of every commit on main of the old history bundle (to 2026-08-13) "
                                  "and of the repo of now; the two histories do not overlap"}
        top = collections.Counter()
        distinct = set()
        added = removed = 0
        binary = 0
        by_kind = collections.defaultdict(lambda: [0, 0])
        for c in in_span:
            if c["sha"] in new_root:
                continue
            for ad, rm_, p in c["files"]:
                top[p.split("/")[0] if "/" in p else "(root)"] += 1
                distinct.add(p)
                if ad is None and rm_ is None and not p.startswith(STATE_PREFIX):
                    binary += 1
                if ad is not None:
                    added += ad
                    by_kind[kind_of(p)][0] += ad
                if rm_ is not None:
                    removed += rm_
                    by_kind[kind_of(p)][1] += rm_
        rec["files_changed"] = {"file_changes_by_top_folder": dict(top.most_common()),
                                "file_changes": sum(top.values()), "distinct_files": len(distinct),
                                "rule": "one per file per commit; the re-init commit %s (2026-08-13, the import "
                                        "of the old tree) is left out" % (new_root[0][:10] if new_root else "-")}
        rec["lines"] = {"added": added, "removed": removed, "binary_file_changes": binary,
                        "added_removed_by_kind": {k: v for k, v in sorted(by_kind.items())},
                        "rule": "sum over the span's commits of git numstat, every path but %s; binary files "
                                "count no lines; the re-init commit is left out" % STATE_PREFIX}
        if n == 1 and old:
            rec["lines"]["note"] = ("the old history's diffs are whole (its bundle keeps every blob), so span 1 "
                                    "lines include its state-like files too")
        # net diff of the state folder over the span (repo of now only)
        a_sha = last_commit_before(a.repo, a.ref, s0)
        b_sha = last_commit_before(a.repo, a.ref, min(now, s1))
        if b_sha:
            base = a_sha or (new_root[0] if new_root else None)
            out = git(a.repo, "diff", "--numstat", base, b_sha, "--", STATE_PREFIX) if base else ""
            sa = sr = 0
            for ln in out.split("\n"):
                p = ln.split("\t")
                if len(p) == 3 and p[0] != "-":
                    sa += int(p[0])
                    sr += int(p[1])
            rec["lines"]["state_net"] = {"added": sa, "removed": sr, "from": base, "to": b_sha,
                                         "rule": "git diff --numstat of %s between the last commit before the "
                                                 "span and its last commit (net, not per commit)" % STATE_PREFIX}
        else:
            rec["lines"]["state_net"] = um("the repo of now has no commit before this span's end")

        # ---- repo and agent structure at the span's end
        if b_sha:
            rec["repo_at_end"] = repo_at(a.repo, b_sha)
            rec["agent_structure_at_end"] = agent_structure(a.repo, b_sha)
        elif a.old_repo:
            o_sha = last_commit_before(a.old_repo, a.old_ref, min(now, s1))
            rec["repo_at_end"] = repo_at(a.old_repo, o_sha)
            rec["agent_structure_at_end"] = agent_structure(a.old_repo, o_sha)
        else:
            rec["repo_at_end"] = rec["agent_structure_at_end"] = um("no repository given for this span")
        rec["commits"]["total_to_span_end"] = sum(1 for c in old + new if c["t"] < s1)

        # ---- sessions: conversation records (Archmagi, from 2026-10-02) and transcripts (both machines, ~30 days)
        cs = [c for c in convs if c["began"] and s0 <= c["began"] < s1]
        ls = [c for c in laptop if c["began"] and s0 <= c["began"] < s1]
        sess = {}
        if cs:
            sess["conversation_records"] = {
                "count": len(cs), "by_window_kind": dict(collections.Counter(c["kind"] for c in cs).most_common()),
                "began_by_hour_pacific": hist([pacific(c["began"]).hour for c in cs], range(24)),
                "turns_from_user": {"total": sum(c["turns"] for c in cs),
                                    "median": sorted(c["turns"] for c in cs)[len(cs) // 2]},
                "bytes": {"total": sum(c["bytes"] for c in cs),
                          "median": sorted(c["bytes"] for c in cs)[len(cs) // 2]},
                "rule": "conversations/*.md, one per saved session of Archmagi, assigned by its Began time; window "
                        "kind from the first prompt (count_spans.window_kind)"}
        else:
            sess["conversation_records"] = um("conversation records begin 2026-10-02; none fall in this span")
        if ls:
            sess["work_laptop_records"] = {"count": len(ls), "paths": [c["path"] for c in ls],
                                           "rule": "Lodestar conversation records from the Work Laptop that name "
                                                   "this project (keyword match; they are mostly about Lodestar)"}
        tr = [s for s in sessions if s.get("first") and s0 <= s["first"] < s1]
        span_covered = transcripts_begin is not None and transcripts_begin < s1
        if tr:
            durs = sorted((s["last"] - s["first"]) / 60.0 for s in tr if s.get("last"))
            human = [h for s in sessions for h in s.get("human", []) if s0 <= h < s1]
            sess["transcripts"] = {
                "count": len(tr), "by_host": dict(collections.Counter(s["host"] for s in tr)),
                "by_window_kind": dict(collections.Counter(window_kind(s.get("first_prompt"), s.get("entrypoint"))
                                                          for s in tr).most_common()),
                "interactive_sessions": sum(1 for s in tr if s.get("entrypoint") == "cli"),
                "launched_sessions": sum(1 for s in tr if s.get("entrypoint") == "sdk-cli"),
                "length_minutes": {"median": round(durs[len(durs) // 2], 1), "p90": round(durs[int(len(durs) * .9)], 1),
                                   "total_hours": round(sum(durs) / 60, 1)} if durs else um("no end times"),
                "human_turns": len(human), "human_turns_by_hour_pacific": hist([pacific(h).hour for h in human],
                                                                                range(24)),
                "hours_with_a_human_turn": len({int(h // 3600) for h in human}),
                "rule": "transcripts under ~/.claude/projects of %s whose cwd is this project's (count_spans.RM_PATH), "
                        "assigned by first timestamp; length is last minus first timestamp; a human turn is a user "
                        "line count_spans.is_human_turn accepts" % ", ".join(indexed_hosts)}
            if transcripts_begin and transcripts_begin > s0:
                sess["transcripts"]["coverage"] = ("partial: the oldest transcript kept begins %s; Claude Code "
                                                   "deletes transcripts after about 30 days" %
                                                   pacific(transcripts_begin).isoformat())
        else:
            sess["transcripts"] = um("Claude Code keeps transcripts about 30 days; the oldest indexed begins %s"
                                     % (pacific(transcripts_begin).date().isoformat() if transcripts_begin
                                        else "nowhere (no index given)"))
        if not cs and not tr:
            sess["count"] = um("no conversation record or transcript survives from this span on the indexed "
                               "machines; commits are the only trace of when work happened")
        else:
            sess["count"] = max(len(cs), len(tr)) if not (cs and tr) else {
                "conversation_records": len(cs), "transcripts": len(tr),
                "note": "two sources with different scope: records are Archmagi's rendered sessions; transcripts "
                        "include every launched run on both machines"}
        # phone
        rc = [s for s in tr if s.get("rc")]
        phone = {}
        phone["sessions_with_remote_control_registered"] = (len(rc) if tr else um("no transcript from this span"))
        phone["sessions_driven_from_the_phone"] = um(
            "a transcript records that Remote Control was registered (a bridge-session line) but no line says "
            "which device typed a turn (checked 2026-12-13 over 1,500 Archmagi transcripts: no device field)")
        if cs:
            phone["records_whose_user_turns_mention_the_phone"] = inf(
                "%d of %d conversation records have a user turn naming the phone or Remote Control (PHONE_RE); "
                "a mention is weak evidence that the user was on the phone" %
                (sum(1 for c in cs if c["phone_mentions"]), len(cs)))
        sess["phone"] = phone
        rec["sessions"] = sess

        # ---- machines
        mach = {}
        for s in tr:
            mach.setdefault(s["host"], []).append("transcripts")
        for r in run_speed:
            t = r.get("started")
            if isinstance(t, (int, float)) and s0 <= t < s1 and r.get("host"):
                mach.setdefault(r["host"], []).append("run_speed")
        if ls:
            mach.setdefault("worklaptop", []).append("work_laptop_records")
        if cs:
            mach.setdefault("archmagi", []).append("conversation_records")
        measured = {k: sorted(set(v)) for k, v in mach.items()}
        inferred = {}
        for name, ev in turn_on["machines"].items():
            if ev["t"] < s1:
                inferred[name] = "first named %s: %s" % (ev["date"], ev["subject"])
        rec["machines"] = {"measured": measured, "count_measured": len(measured),
                           "inferred_by_turn_on": inf("kept once turned on; turn-on = the first commit subject "
                                                      "naming the machine (Archmagi: the first commit)"),
                           "inferred": inferred, "count_inferred": len(inferred)}

        # ---- models, vendors, accounts, tokens
        models = collections.Counter()
        tok_by_model = collections.defaultdict(lambda: [0, 0, 0, 0, 0, 0])
        for s in sessions:
            for day, per in (s.get("tok") or {}).items():
                try:
                    dd = dt.date.fromisoformat(day)
                except ValueError:
                    continue
                if d0 <= dd <= d1:
                    for m, row in per.items():
                        for i in range(6):
                            tok_by_model[m][i] += row[i]
        acct = sorted({u for s in tr for u in s.get("accounts", [])})
        mrec = {}
        if tok_by_model:
            per = {}
            total = 0
            unpriced = []
            for m, row in sorted(tok_by_model.items()):
                w = weigh(rl, m, row) if rl else None
                per[m] = {"vendor": vendor_of(m), "messages": row[5], "input": row[0], "cache_write": row[1] + row[2],
                          "cache_read": row[3], "output": row[4],
                          "weighted_v2": w if w is not None else um(price_err or "model %s has no list price in "
                                                                    "MODEL_PRICES" % m)}
                if w is None:
                    unpriced.append(m)
                else:
                    total += w
            mrec["claude_models_from_transcripts"] = per
            mrec["weighted_v2_tokens_claude_transcripts"] = (
                total if len(unpriced) < len(per) else um(price_err or "no model of the span has a list price"))
            if unpriced:
                mrec["weighted_v2_unpriced_models"] = unpriced
            if transcripts_begin and transcripts_begin > s0:
                mrec["coverage"] = "partial span: transcripts begin %s" % pacific(transcripts_begin).date().isoformat()
        else:
            mrec["claude_models_from_transcripts"] = um("no transcript with usage from this span")
            mrec["weighted_v2_tokens_claude_transcripts"] = um("no transcript with usage from this span")
        mrec["claude_accounts_seen_in_transcripts"] = len(acct) if tr else um("no transcript from this span")
        named = collections.Counter()
        for c in in_span:
            low = c["subject"].lower()
            for k in ("opus", "sonnet", "haiku", "fable", "codex", "gpt", "gemini", "ollama"):
                if re.search(r"\b%s" % k, low):
                    named[k] += 1
        mrec["model_words_in_commit_subjects"] = dict(named.most_common())
        mrec["accounts_inferred"] = {k: "since %s (%s)" % (v["date"], v["subject"])
                                     for k, v in turn_on["accounts"].items() if v["t"] < s1}
        mrec["vendors_inferred"] = {k: "since %s (%s)" % (v["date"], v["subject"])
                                    for k, v in turn_on["vendors"].items() if v["t"] < s1}
        mrec["inferred_rule"] = inf("the owner's rule: once an account is acquired it is kept; turn-on = the first "
                                    "commit subject matching count_spans.TURN_ON (a mention, so a turn-on may be "
                                    "earlier than the account's real start, never later than its first commit)")
        if s0 < dt.datetime(2026, 11, 12, tzinfo=dt.timezone.utc).timestamp():
            mrec["codex_and_gemini_tokens"] = um("Augur's account history begins 2026-11-12 and keeps only percent "
                                                  "left, not tokens; Codex and Gemini runs keep no token usage in "
                                                  "the run records read here")
        else:
            mrec["codex_and_gemini_tokens"] = um("Augur's account history keeps only percent left, not tokens")
        rec["models_vendors_accounts"] = mrec

        # ---- pictures added in the span (paths only)
        pics = []
        for c in in_span:
            if c["sha"] in new_root:
                continue
            for ad, rm_, p in c["files"]:
                if p.lower().endswith(IMAGE_EXT):
                    pics.append((c["t"], c["sha"][:10], p))
        name = "%02d_%s_%s" % (n, d0.isoformat(), d1.isoformat())
        sdir = os.path.join(a.out, name)
        os.makedirs(sdir, exist_ok=True)
        # an image path in a numstat line is added or modified; keep each path once, first time seen
        seenp = set()
        rows = []
        for t, sha, p in sorted(pics):
            if p not in seenp:
                seenp.add(p)
                rows.append("%s\t%s\t%s" % (pacific(t).strftime("%Y-%m-%d %H:%M"), sha, p))
        with open(os.path.join(sdir, "pictures.txt"), "w", encoding="utf-8") as fh:
            fh.write("# pictures added or changed in git in span %d: Pacific time, commit, path (not copied)\n" % n)
            fh.write("\n".join(rows) + ("\n" if rows else ""))
        rec["pictures"] = {"in_git": len(rows),
                           "by_top_folder": dict(collections.Counter(r.split("\t")[2].split("/")[0]
                                                                     for r in rows).most_common(12)),
                           "list": os.path.relpath(os.path.join(sdir, "pictures.txt"), a.repo),
                           "outside_git": um("screenshots and sheets outside git (Transient, D:\\ClaudeWork) are "
                                             "not indexed by this script")}
        rec["sources"] = {"repo_ref": a.ref, "old_history": "Rimworld_history.bundle main" if a.old_repo else None,
                          "session_indexes": [os.path.basename(f) for f in a.sessions or []],
                          "run_speed": [os.path.basename(f) for f in a.run_speed or []],
                          "made_by": "chronicle/tools/count_spans.py build"}
        with open(os.path.join(sdir, "counts.json"), "w", encoding="utf-8") as fh:
            json.dump(rec, fh, indent=1, sort_keys=False)
            fh.write("\n")
        written.append(sdir)
    with open(os.path.join(a.out, "turn_on.json"), "w", encoding="utf-8") as fh:
        json.dump(turn_on, fh, indent=1)
        fh.write("\n")
    for w in written:
        print(w)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("index-sessions")
    i.add_argument("--projects", default="~/.claude/projects")
    i.add_argument("--host", required=True)
    b = sub.add_parser("build")
    b.add_argument("--repo", default=".")
    b.add_argument("--ref", default="HEAD")
    b.add_argument("--old-repo")
    b.add_argument("--old-ref", default="main")
    b.add_argument("--sessions", nargs="*")
    b.add_argument("--run-speed", nargs="*")
    b.add_argument("--out", required=True)
    b.add_argument("--now", help="ISO time to treat as now (tests)")
    a = ap.parse_args(argv)
    if a.cmd == "index-sessions":
        cmd_index(a)
    else:
        cmd_build(a)


if __name__ == "__main__":
    main()
