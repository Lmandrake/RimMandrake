#!/usr/bin/env python3
"""gemini_worker.py - Work Desktop perpetual Gemini worker for Conductor-marked tickets.

Page: design/specs/2026-12-01-work-desktop-gemini-worker/boundary.md
Plan: design/specs/2026-12-01-work-desktop-gemini-worker/plan.md
Selftest: src/RimMandrake/rimflow/selftest_gemini_worker.py

Takes only open tickets whose provider is `gemini` (plus the four outside-reviewer job kinds when invoked by the role
file), hands back unworkable tickets in code, lands claims before work starts, runs one fresh `agy` session per ticket
with state under the machine's agent storage root, runs one fresh blind read beside each code fix before landing, and
maintains `infrastructure/agents/gemini_worker/STATUS.md` (landed only with results, never on no-op passes).
Writes nothing under `infrastructure/state/ledger/` and closes no tickets.

    python3 src/RimMandrake/rimflow/gemini_worker.py select       # list eligible & hand-back marked tickets
    python3 src/RimMandrake/rimflow/gemini_worker.py once         # run one pass
    python3 src/RimMandrake/rimflow/gemini_worker.py run          # perpetual loop (for launchd)
    python3 src/RimMandrake/rimflow/gemini_worker.py status       # render STATUS.md to stdout
"""
import argparse
import datetime as dt
import fnmatch
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import boundary_check as BC  # noqa: E402
import code_review_status as CRS  # noqa: E402
import gemini_lane as GL  # noqa: E402
import list_effect as LE  # noqa: E402
import model as rim_model  # noqa: E402
import start_check as SC  # noqa: E402
import time_budget  # noqa: E402

PAC_TZ = ZoneInfo("America/Los_Angeles")

CLAIMS_REL = "infrastructure/state/gemini_worker/claims.jsonl"
HANDS_OFF_REL = "infrastructure/agents/gemini_worker/hands_off.txt"
STOP_REL = "infrastructure/agents/gemini_worker/STOP"
STATUS_REL = "infrastructure/agents/gemini_worker/STATUS.md"
LOG_REL = "infrastructure/agents/outside_reviewer_log.md"
HELD_MODS_REL = "src/RimMandrake/rimflow/mod_owner_hold.json"
ITEMS_REL = "infrastructure/state/items"
REVIEW_STATUS_REL = "src/RimMandrake/Utils/code_review_status.py"
REVIEW_RECORDS_REL = "infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl"
REVIEW_FLAGS_REL = "infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl"
CODE_REVIEW_ROLE_REL = "src/RimMandrake/rimflow/roles/code_review.md"
LEDGER_PREFIX = "infrastructure/state/ledger/"

IDLE_POLL_S = 300  # 5 minutes between idle passes (not a failure limit; see boundary.md §LIMITS)
STALL_STREAK_COUNT = 2

# Hang guard for one worker agy session (matches job_clone_return.WHOLE_JOB_HANG_S).
# budget: danger=a wedged agy session holds the worker with no end; evidence=bridge review ran 2 h 8 min (2026-12-01); longest=7680s (2026-12-01)
WHOLE_SESSION_HANG_S = 24 * 60 * 60

CODE_SUFFIXES = (".py", ".cs", ".xml", ".sh", ".js", ".ts", ".ps1")

# Part 3 refusal patterns over ticket title + item prose + outcome check.
SCOPE_REFUSALS = (
    ("asks for a live game",
     re.compile(r"\b(?:live\s+game|in[- ]game\s+(?:visit|run|test|proof)|RimWorldWin64|RimBridge|ArchBig|ArchSmall|Steve1|Steve2|bridge\s+live)\b", re.I)),
    ("asks for a deploy",
     re.compile(r"\b(?:deploy_custom_mods|deploy\s+(?:to|the|mod|companion)|deployed\s+mod|sync_test_mods)\b", re.I)),
    ("asks for a Windows build",
     re.compile(r"\b(?:Windows\s+build|dotnet\.exe|python\.exe|winbuild|msbuild\.exe)\b|(?<![A-Za-z])C:\\", re.I)),
    ("asks for a systemd unit",
     re.compile(r"\b(?:systemd|systemctl|journalctl|timer\s+unit|unit\s+that\s+a\s+timer)\b|\.(?:service|timer)\b", re.I)),
    ("asks for the control store",
     re.compile(r"\b(?:control\s+store|control\.db)\b|\./pipe\s+(?:off|on)\b", re.I)),
    ("asks for the account plan",
     re.compile(r"\b(?:account\s+plan|account_plan|genai-switch)\b", re.I)),
    ("asks for an art install",
     re.compile(r"\b(?:art\s+install|install\s+art|sync_art|art_install)\b", re.I)),
)

FACTION_RX = re.compile(r"\b(?:faction\s+work|RimUtinni|UtinniPatches|tribes\s+sleep|faction\s+def|factions?\s+mod)\b", re.I)

RULES_OF_WORK = """\
Rules of the work:
- Read `CLAUDE.md` whole at the start of the session, then `src/RimMandrake/rimflow/roles/outside_reviewer.md`, then `skills/clone-landing-commits/SKILL.md`.
- Test 1: before touching code, a def, a test, a hook, or a brief, confirm someone would care (a failure happened, the finding is significant and ordinary operation reaches it, or a red test shows a wrong result).
- Test 2: fix any fault you find and can fix in this session, test first. Write what you could not fix in `infrastructure/agents/outside_reviewer_log.md` with what you tried.
- Do NOT commit, push, or run `./publish` inside this session: leave clean, tested edits in the working tree so the outer worker runs the pre-landing `hands_off.txt` check, the blind fresh read, and `PUBLISH_INLINE=1 ./publish`. Never skip a check, loosen a bar, force push, stash, merge, or rebase a shared checkout.
- Never write anything under `infrastructure/state/ledger/` and never run `rimflow` / `cli.py` ledger-mutating commands; close no tickets (the outcome check timer on Archmagi closes them).
- Never touch any file matching `infrastructure/agents/gemini_worker/hands_off.txt`.
- Launch no Claude run and no Codex run. Stop no run. Start no game. Deploy nothing.
- The owner's five acts, his holds, and `infrastructure/agents/gemini_worker/STOP` bind you.
- Nobody answers a question while you work. Take the obvious answer and write why in your log.
"""


# --------------------------------------------------------------------------- time helpers

def iso_utc(epoch):
    return dt.datetime.fromtimestamp(float(epoch), tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


ISO_TS_RX = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?$")


def parse_iso(text):
    if not text:
        return None
    s = str(text).strip()
    if not ISO_TS_RX.match(s):
        return None
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def fmt_pacific(epoch):
    return dt.datetime.fromtimestamp(float(epoch), tz=PAC_TZ).strftime("%Y-%m-%d %H:%M %Z")


def pacific_date(epoch):
    return dt.datetime.fromtimestamp(float(epoch), tz=PAC_TZ).strftime("%Y-%m-%d")


# --------------------------------------------------------------------------- Part 1: ledger replay, selector, brief

def replay_events(events):
    """Pure wrapper around `model.replay` over raw ledger event dicts."""
    return rim_model.replay(events)


def _strip_dot_slash(path):
    norm = path.replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    return norm


def latest_ticket_event_ts(events, ticket_id):
    """-> latest epoch timestamp among ledger events updating `ticket_id`, or None."""
    latest = None
    for ev in events:
        if ev.get("id") != ticket_id:
            continue
        if ev.get("event") not in ("file", "spawn", "provider", "effect", "needs", "unblock", "unwait", "retarget", "reclaim", "live"):
            continue
        ts = parse_iso(ev.get("ts"))
        if ts is not None and (latest is None or ts > latest):
            latest = ts
    return latest


def read_item_prose(repo, ticket_id):
    path = os.path.join(repo, ITEMS_REL, ticket_id + ".md")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


_OWN_BLOCK_RX = re.compile(r"gemini\s+worker\s+on\s+the\s+work\s+desktop", re.I)
_TICKET_ID_RX = re.compile(r"\bRIMMANDRAKE_[A-Z0-9_]+\b")


def _block_exempt_for_worker(header_lines, ticket_id=None):
    """Per hands_off.txt header: a block binds every job EXCEPT the job/ticket that the block names."""
    if not header_lines:
        return False
    header = "\n".join(header_lines)
    if not _OWN_BLOCK_RX.search(header):
        return False
    named_ids = _TICKET_ID_RX.findall(header)
    if named_ids:
        return bool(ticket_id and ticket_id in named_ids)
    return True


def _parse_hands_off_lines(lines, ticket_id=None):
    globs = []
    header = []
    in_paths = False
    for raw in lines:
        s = raw.strip()
        if not s:
            header = []
            in_paths = False
            continue
        if s.startswith("#"):
            if in_paths:
                header = [s]
                in_paths = False
            else:
                header.append(s)
            continue
        in_paths = True
        if _block_exempt_for_worker(header, ticket_id=ticket_id):
            continue
        globs.append(s)
    return globs


def read_hands_off(path, ticket_id=None):
    """Parse path globs from `hands_off.txt` (skipping blocks owned by this worker/ticket)."""
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return _parse_hands_off_lines(f.read().splitlines(), ticket_id=ticket_id)


def read_preland_hands_off(repo, ticket_id=None):
    """Re-read hands_off.txt before landing, fetching origin/main in git repos (fails closed on fetch error)."""
    globs = list(read_hands_off(os.path.join(repo, HANDS_OFF_REL), ticket_id=ticket_id))
    if os.path.exists(os.path.join(repo, ".git")):
        r_fetch = subprocess.run(["git", "fetch", "--quiet", "origin", "main"], cwd=repo,
                                 capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=time_budget.CALL_S)
        if r_fetch.returncode != 0:
            raise RuntimeError("could not refresh origin/main hands_off.txt: %s" % (r_fetch.stderr or r_fetch.stdout).strip())
        r_show = subprocess.run(["git", "show", "origin/main:" + HANDS_OFF_REL], cwd=repo,
                                capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=time_budget.CALL_S)
        if r_show.returncode == 0:
            globs.extend(_parse_hands_off_lines(r_show.stdout.splitlines(), ticket_id=ticket_id))
    return sorted(set(globs))


def matching_hands_off(paths, globs):
    """-> sorted list of repo-relative paths that match any glob in `globs`."""
    hits = []
    for rel in paths:
        norm = _strip_dot_slash(rel)
        for g in globs:
            pat = _strip_dot_slash(g)
            if fnmatch.fnmatch(norm, pat) or (pat.endswith("/*") and norm.startswith(pat[:-1])):
                hits.append(norm)
                break
    return sorted(set(hits))


def read_held_mods(path=None):
    """Read held mod names from the control store's `owner` layer (or an explicit fixture file that carries `holds`)."""
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and isinstance(data.get("holds"), list):
            return [str(row["mod"]).strip() for row in data["holds"] if isinstance(row, dict) and row.get("mod")]
    import mod_owner_hold as MOH
    return sorted(m for m, h in MOH.load().items() if not h.get("control"))


# --------------------------------------------------------------------------- Part 2: claims replay & storage

def read_claims(path):
    """Read JSONL claim records from `path`. Missing file -> empty list."""
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()
    out = []
    for idx, raw in enumerate(lines, 1):
        s = raw.strip()
        if not s:
            continue
        try:
            rec = json.loads(s)
        except ValueError as exc:
            raise ValueError("%s:%d invalid JSON: %s" % (path, idx, exc)) from exc
        if isinstance(rec, dict):
            out.append(rec)
    return out


def replay_claims(records):
    """Pure fold of `claims.jsonl` records.

    Returns:
      active: {ticket: first active take record}
      ended_by_ticket: {ticket: [end records in order]}
      last_hand_back_ts: {ticket: epoch of latest handed_back end}
      stalled_streak: {ticket: trailing count of consecutive `left` ends with sha=None and log_lines_delta==0}
      landed: [end records with outcome == "landed"]
      handed_back: [end records with outcome == "handed_back"]
      publish_failed: {ticket: latest unresolved publish failure}
    """
    open_takes = {}  # ticket -> list of active take records in file order
    ended_by_ticket = {}
    last_hb = {}
    last_landed = {}
    stalled = {}
    landed = []
    handed_back = []
    publish_failed = {}

    for rec in records:
        ev = rec.get("event")
        tid = rec.get("ticket")
        if not tid:
            continue
        if ev == "take":
            open_takes.setdefault(tid, []).append(rec)
        elif ev == "end":
            cid = rec.get("claim_id")
            takes = open_takes.get(tid, [])
            if cid:
                open_takes[tid] = [t for t in takes if t.get("claim_id") != cid]
            elif takes and rec.get("outcome") != "handed_back":
                open_takes[tid] = takes[1:]
            if not open_takes.get(tid):
                open_takes.pop(tid, None)
            ended_by_ticket.setdefault(tid, []).append(rec)
            outcome = rec.get("outcome")
            if outcome == "landed":
                publish_failed.pop(tid, None)
                stalled[tid] = 0
                landed.append(rec)
                ts = parse_iso(rec.get("time"))
                if ts is not None:
                    last_landed[tid] = ts
            elif outcome == "handed_back":
                stalled[tid] = 0
                handed_back.append(rec)
                ts = parse_iso(rec.get("time"))
                if ts is not None:
                    last_hb[tid] = ts
            elif outcome == "publish_failed":
                stalled[tid] = 0
                publish_failed[tid] = rec
            elif outcome == "left":
                no_commit = not rec.get("sha")
                no_log = int(rec.get("log_lines_delta") or 0) <= 0
                if no_commit and no_log:
                    stalled[tid] = stalled.get(tid, 0) + 1
                else:
                    stalled[tid] = 0

    active = {tid: takes[0] for tid, takes in open_takes.items() if takes}
    return {
        "active": active,
        "open_takes": open_takes,
        "ended_by_ticket": ended_by_ticket,
        "last_hand_back_ts": last_hb,
        "last_landed_ts": last_landed,
        "stalled_streak": stalled,
        "landed": landed,
        "handed_back": handed_back,
        "publish_failed": publish_failed,
    }


def claim_is_winner(records, ticket, claim_id):
    """True iff `claim_id` is the FIRST active `take` for `ticket` in `records`."""
    state = replay_claims(records)
    first = state["active"].get(ticket)
    return bool(first and first.get("claim_id") == claim_id)


def _append_jsonl(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(obj, sort_keys=True) + "\n")


def append_claim_take(path, ticket, machine, now, claim_id=None, session=None):
    cid = claim_id or ("gw-" + uuid.uuid4().hex[:12])
    rec = {
        "event": "take",
        "ticket": ticket,
        "machine": machine,
        "time": iso_utc(now),
        "claim_id": cid,
    }
    if session:
        rec["session"] = session
    _append_jsonl(path, rec)
    return rec


def claim_end(ticket, machine, claim_id, now, outcome, reason, sha=None, log_lines_delta=None):
    rec = {
        "event": "end",
        "ticket": ticket,
        "machine": machine,
        "time": iso_utc(now),
        "claim_id": claim_id,
        "outcome": outcome,
        "reason": reason,
        "sha": sha,
    }
    if log_lines_delta is not None:
        rec["log_lines_delta"] = int(log_lines_delta)
    return rec


def append_claim_end(path, *args, **kwargs):
    rec = claim_end(*args, **kwargs)
    _append_jsonl(path, rec)
    return rec


# --------------------------------------------------------------------------- Part 3: refusals in code

def _text_paths(text):
    """Extract repo-relative path-like tokens mentioned in ticket prose/title/effect."""
    if not text:
        return []
    raw = re.findall(r"(?:src|design|infrastructure|skills|\.claude)/[A-Za-z0-9_./*-]+", text)
    return [p.rstrip(".,;:)") for p in raw if p.rstrip(".,;:)")]


def refusal_reason(item, prose="", held_mods=(), hands_off_globs=(), changed_files=()):
    """Pure refusal check for a marked ticket. Returns one-line reason string or None."""
    effect = (getattr(item, "effect", None) or "").strip()
    if not effect:
        return "no outcome check on marked ticket"
    needs = (getattr(item, "needs", None) or "offline").strip().lower()
    if needs != "offline":
        return "needs is %r, not offline" % needs

    combined = "\n".join(filter(None, [
        getattr(item, "id", ""),
        getattr(item, "title", ""),
        getattr(item, "target", ""),
        prose or "",
        effect,
    ]))

    for label, rx in SCOPE_REFUSALS:
        if rx.search(combined):
            return label

    for mod in held_mods:
        if not mod:
            continue
        if re.search(r"\b" + re.escape(mod) + r"\b", combined, re.I):
            return "work of held mod %s (mod_owner_hold.json)" % mod

    if FACTION_RX.search(combined):
        return "faction work is refused on Work Desktop"

    if hands_off_globs and changed_files:
        # Enforce hands_off.txt on actual changed files (never false-positive on read-only CLI references in ticket prose).
        hits = matching_hands_off(list(changed_files), hands_off_globs)
        if hits:
            return "touches hands_off.txt path(s): %s" % ", ".join(hits[:5])

    return None


def select_marked_tickets(events, claims_records, hands_off_globs=(), held_mods=(), now=None, prose_reader=None):
    """Pure selector over ledger events and claims records.

    Returns dict:
      eligible: [Item] ready to claim and work (in ledger creation order)
      hand_backs: [(Item, why)] marked open gemini tickets that must be handed back now
      skipped: [(Item, why)] already claimed, parked, or previously handed back with no newer update
    """
    now = time.time() if now is None else float(now)
    world = replay_events(events)
    cstate = replay_claims(claims_records)
    eligible = []
    hand_backs = []
    skipped = []

    items = sorted(world.items.values(), key=lambda it: (getattr(it, "created_index", 0), it.id))
    for it in items:
        if it.state not in rim_model.OPEN_STATES:
            continue
        if (getattr(it, "provider", None) or "").strip().lower() != "gemini":
            continue
        if it.id in cstate["publish_failed"]:
            skipped.append((it, "finished fix is waiting for the Conductor after a publish failure"))
            continue
        park = SC.check(world.items, it, now, starter="gemini")
        if park is not None:
            skipped.append((it, "parked (%s): %s" % (park.kind, park.why)))
            continue
        if it.id in cstate["active"]:
            holder = cstate["active"][it.id]
            skipped.append((it, "claimed by %s at %s" % (holder.get("machine"), holder.get("time"))))
            continue
        hb_ts = cstate["last_hand_back_ts"].get(it.id)
        if hb_ts is not None:
            ev_ts = latest_ticket_event_ts(events, it.id)
            if ev_ts is None or ev_ts <= hb_ts:
                skipped.append((it, "already handed back at %s" % iso_utc(hb_ts)))
                continue
        landed_ts = cstate["last_landed_ts"].get(it.id)
        if landed_ts is not None:
            ev_ts = latest_ticket_event_ts(events, it.id)
            if ev_ts is None or ev_ts <= landed_ts:
                skipped.append((it, "already landed at %s (waiting for Archmagi timer to close)" % iso_utc(landed_ts)))
                continue

        if cstate["stalled_streak"].get(it.id, 0) >= STALL_STREAK_COUNT:
            hand_backs.append((it, "two sessions in a row left with no landed commit and no new log entry"))
            continue

        prose = prose_reader(it.id) if prose_reader else ""
        why = refusal_reason(it, prose=prose or "", held_mods=held_mods, hands_off_globs=hands_off_globs)
        if why is not None:
            hand_backs.append((it, why))
            continue

        eligible.append(it)

    return {"eligible": eligible, "hand_backs": hand_backs, "skipped": skipped}


def build_brief(item, prose=None, rules_text=RULES_OF_WORK, hands_off_globs=()):
    """Build the session prompt brief for one marked ticket."""
    parts = [
        "# Marked Ticket: %s" % item.id,
        "",
        "## Title",
        item.title or "(no title)",
        "",
    ]
    if prose and prose.strip():
        parts.extend(["## Item Prose", prose.strip(), ""])
    parts.extend([
        "## Outcome Check",
        "`%s`" % (getattr(item, "effect", None) or "(none)"),
        "",
    ])
    if hands_off_globs:
        parts.append("## Held Paths (do NOT modify; reading or running read-only commands is fine)")
        for g in hands_off_globs:
            parts.append("- `%s`" % g)
        parts.append("")
    parts.extend([
        "## Rules of the Work",
        rules_text.strip(),
        "",
        "## Completion",
        "- Make the change test-first, run the outcome check in this checkout until it passes.",
        "- Do NOT commit, push, or run `./publish`; leave your clean, tested edits in the working tree so the outer worker runs the pre-landing `hands_off.txt` check, blind fresh read, and `./publish`.",
        "- Write a concise summary of what changed and what checks ran.",
        "- Never write anything under `infrastructure/state/ledger/`.",
    ])
    return "\n".join(parts) + "\n"


# --------------------------------------------------------------------------- log & STATUS.md (Part 6)

def append_log_entry(repo, heading, lines):
    log_path = os.path.join(repo, LOG_REL)
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    block = "\n\n## %s\n" % heading + "\n".join("- %s" % ln for ln in lines)
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(block)
    return log_path


def count_log_lines(repo):
    log_path = os.path.join(repo, LOG_REL)
    if not os.path.exists(log_path):
        return 0
    with open(log_path, encoding="utf-8", errors="replace") as f:
        return sum(1 for ln in f if ln.strip())


def record_hand_back(repo, ticket_id, machine, now, reason, claim_id=None):
    """Write hand-back line to claims.jsonl and entry to outside_reviewer_log.md."""
    claims_path = os.path.join(repo, CLAIMS_REL)
    append_claim_end(claims_path, ticket=ticket_id, machine=machine, claim_id=claim_id, now=now,
                     outcome="handed_back", reason=reason, sha=None)
    stamp = fmt_pacific(now)
    append_log_entry(repo, "%s   %s" % (ticket_id, stamp), [
        "result: HANDED BACK",
        "why: %s" % reason,
        "machine: %s" % machine,
    ])
    return [CLAIMS_REL, LOG_REL]


def render_status(last_pass_epoch, ticket_in_hand, claims_records, waiting_for_conductor=()):
    """Program-generated Markdown for `infrastructure/agents/gemini_worker/STATUS.md`."""
    today = pacific_date(last_pass_epoch)
    cstate = replay_claims(claims_records)

    landed_today = []
    for rec in cstate["landed"]:
        ts = parse_iso(rec.get("time"))
        if ts is not None and pacific_date(ts) == today:
            landed_today.append(rec)

    handed_today = []
    for rec in cstate["handed_back"]:
        ts = parse_iso(rec.get("time"))
        if ts is not None and pacific_date(ts) == today:
            handed_today.append(rec)

    lines = [
        "# Work Desktop Gemini Worker Status",
        "",
        "Generated by `src/RimMandrake/rimflow/gemini_worker.py` (do not hand-edit).",
        "",
        "- **Last pass:** %s" % fmt_pacific(last_pass_epoch),
        "- **Ticket in hand:** %s" % (ticket_in_hand or "none"),
        "",
        "## Landed today (%s)" % today,
    ]
    if landed_today:
        for rec in landed_today:
            lines.append("- `%s` — `%s` (%s)" % (rec["ticket"], rec.get("sha") or "unrecorded", rec.get("reason") or "landed"))
    else:
        lines.append("- none")

    lines.extend(["", "## Handed back today (%s)" % today])
    if handed_today:
        for rec in handed_today:
            lines.append("- `%s` — %s" % (rec["ticket"], rec.get("reason") or "handed back"))
    else:
        lines.append("- none")

    lines.extend(["", "## Waiting for Conductor"])
    waiting = list(waiting_for_conductor)
    for ticket, failure in cstate["publish_failed"].items():
        waiting.append("`%s` — %s (patch: `%s`, log: `%s`, branch: `%s`%s)" % (
            ticket, failure["reason"], failure["patch_path"], failure["log_path"], failure["branch"],
            ", push failed: " + failure["branch_error"] if failure.get("branch_error") else "",
        ))
    if waiting:
        for item_line in waiting:
            lines.append("- %s" % item_line)
    else:
        lines.append("- none")

    return "\n".join(lines) + "\n"


def write_status(repo, last_pass_epoch, ticket_in_hand, claims_records, waiting_for_conductor=()):
    path = os.path.join(repo, STATUS_REL)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    text = render_status(last_pass_epoch, ticket_in_hand, claims_records, waiting_for_conductor)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return STATUS_REL


# --------------------------------------------------------------------------- Part 4: agy, storage, git, publish

def find_agy_bin():
    found = shutil.which("agy")
    if found:
        return found
    local = os.path.expanduser("~/.local/bin/agy")
    return local if os.path.exists(local) else "agy"


def resolve_model(env=None):
    e = os.environ if env is None else env
    chosen = (e.get("GEMINI_WORKER_MODEL") or GL.DEFAULT_MODEL).strip()
    if not GL.usable_model(chosen):
        raise ValueError("unusable Gemini model %r; expected gemini-* (default %s)" % (chosen, GL.DEFAULT_MODEL))
    return chosen


def validate_state_dir(state_dir, repo=REPO):
    real_state = os.path.realpath(state_dir)
    real_repo = os.path.realpath(repo)
    real_home = os.path.realpath(os.path.expanduser("~"))
    if real_state == real_repo or real_state.startswith(real_repo + os.sep):
        raise ValueError("state_dir %s must not be inside repo %s" % (real_state, real_repo))
    if real_state == real_home:
        raise ValueError("state_dir %s must not be the home folder top level" % real_state)
    return real_state


def agent_storage_root(repo=REPO):
    override = os.environ.get("GEMINI_WORKER_STATE_DIR")
    if override:
        return validate_state_dir(override, repo=repo)
    helper = os.path.expanduser("~/dev/Lodestar/bin/lib/agent_storage.py")
    r = subprocess.run([sys.executable, helper], capture_output=True, text=True,
                       stdin=subprocess.DEVNULL, timeout=time_budget.CALL_S)
    if r.returncode != 0 or not r.stdout.strip():
        raise RuntimeError("agent_storage.py failed (rc %d): %s" % (r.returncode, (r.stderr or r.stdout).strip()))
    root = os.path.join(r.stdout.strip(), "gemini_worker")
    return validate_state_dir(root, repo=repo)


def check_agy_signin(agy_bin=None):
    """Check `agy models` exits 0. Returns (ok, message)."""
    exe = agy_bin or find_agy_bin()
    try:
        r = subprocess.run([exe, "models"], capture_output=True, text=True,
                           stdin=subprocess.DEVNULL, timeout=time_budget.CALL_S)
    except (OSError, subprocess.SubprocessError) as exc:
        return False, "STOPPED: agy is signed out or unreachable (%s)" % exc
    if r.returncode != 0:
        combined = (r.stderr or "") + "\n" + (r.stdout or "")
        parts = [p.strip() for p in re.split(r"[\r\n]+", combined) if p.strip()]
        first = parts[-1] if parts else ("exit %d" % r.returncode)
        return False, "STOPPED: agy is signed out (%s)" % first
    return True, "signed in"


def invoke_agy_session(prompt, model, cwd, session_dir, agy_bin=None, timeout=WHOLE_SESSION_HANG_S):
    """Run one fresh `agy --print` session (never `--continue`)."""
    exe = agy_bin or find_agy_bin()
    os.makedirs(session_dir, exist_ok=True)
    with open(os.path.join(session_dir, "prompt.md"), "w", encoding="utf-8") as f:
        f.write(prompt)
    argv = [exe, "--print", prompt, "--model", model, "--dangerously-skip-permissions"]
    t0 = time.monotonic()
    with open(os.path.join(session_dir, "answer.md"), "w", encoding="utf-8") as out, \
            open(os.path.join(session_dir, "err.log"), "w", encoding="utf-8") as err:
        try:
            proc = subprocess.run(argv, cwd=cwd, stdin=subprocess.DEVNULL, stdout=out, stderr=err, timeout=timeout)
            rc = proc.returncode
        except subprocess.TimeoutExpired:
            rc = 124
    elapsed = round(time.monotonic() - t0, 1)
    with open(os.path.join(session_dir, "answer.md"), encoding="utf-8", errors="replace") as f:
        answer = f.read()
    meta = {"rc": rc, "model": model, "elapsed_s": elapsed, "ended": iso_utc(time.time())}
    with open(os.path.join(session_dir, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    return {"rc": rc, "answer": answer, "elapsed_s": elapsed, "session_dir": session_dir}


def run_effect_check(effect_text, repo):
    """Evaluate a ticket's outcome check locally (macOS-safe without `/proc/self/cgroup`)."""
    parsed = LE.parse(effect_text)
    if parsed["kind"] == "unreadable":
        return "unmeasured", parsed["why"]
    if parsed["kind"] in ("path-has", "path-lacks"):
        return LE.run(effect_text, repo)
    if os.path.exists("/proc/self/cgroup"):
        return LE.run(effect_text, repo)
    with tempfile.TemporaryDirectory(prefix="gw_eff_") as td:
        env = dict(os.environ, RM_UNDER_SELFTEST="1", TMPDIR=td, TEMP=td, TMP=td)
        try:
            r = subprocess.run(["bash", "-c", parsed["cmd"]], cwd=repo, capture_output=True, text=True,
                               errors="replace", stdin=subprocess.DEVNULL, timeout=time_budget.CALL_S, env=env)
        except subprocess.TimeoutExpired:
            return "unmeasured", "command timed out"
        except OSError as exc:
            return "unmeasured", "command could not start: %s" % exc
    out = ((r.stdout or "") + (r.stderr or "")).strip()
    if r.returncode == 0:
        return "holds", out
    if r.returncode == 1:
        return "fails", out
    first_out = out.splitlines()[0] if out else ""
    return "unmeasured", "exit %d: %s" % (r.returncode, first_out)


def default_sync(repo):
    r = subprocess.run(["./sync"], cwd=repo, capture_output=True, text=True,
                       stdin=subprocess.DEVNULL, timeout=time_budget.CALL_S)
    out = ((r.stdout or "") + (r.stderr or "")).strip()
    return r.returncode == 0, out


def default_publish(repo, message, paths):
    for p in paths:
        norm = _strip_dot_slash(p)
        if norm.startswith(LEDGER_PREFIX):
            raise ValueError("gemini_worker never publishes ledger paths: %s" % norm)
    env = dict(os.environ, PUBLISH_INLINE="1", RIMFLOW_SEAT="OUTSIDE_REVIEWER", RM_UNDER_SELFTEST="1")
    argv = ["./publish", "-m", message] + list(paths)
    try:
        r = subprocess.run(argv, cwd=repo, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           stdin=subprocess.DEVNULL, timeout=time_budget.PUBLISH_S, env=env)
    except subprocess.TimeoutExpired as exc:
        out = (exc.output or b"").decode("utf-8", errors="replace")
        return False, out + "\npublish timed out: %s\n" % exc, None
    except OSError as exc:
        return False, "could not start publish: %s\n" % exc, None
    out = r.stdout.decode("utf-8", errors="replace")
    sha = None
    m = re.search(r"PUBLISHED\s+([0-9a-f]{7,40})", out)
    if m:
        sha = m.group(1)
    return r.returncode == 0, out, sha


def default_changed_files(repo):
    status = worker_git(repo, "status", "--porcelain", "-z", "--no-renames", "--untracked-files=all")
    return [entry[3:] for entry in os.fsdecode(status).split("\0")
            if entry and not entry[3:].startswith("infrastructure/dashboards/")]


def default_revert_files(repo, paths):
    if not paths:
        return
    env = dict(os.environ, GIT_LITERAL_PATHSPECS="1")
    entries = worker_git(repo, "ls-files", "-z", "--with-tree=HEAD", "--", *paths, env=env)
    tracked = set(os.fsdecode(entries).split("\0"))
    restore = [p for p in paths if p in tracked]
    if restore:
        worker_git(repo, "restore", "--source=HEAD", "--staged", "--worktree", "--", *restore, env=env)
    for path in paths:
        file = Path(repo, path)
        if path not in tracked and (file.is_symlink() or file.is_file()):
            file.unlink()


def default_reset_unpushed_claim(repo):
    """If a local claim commit conflicted with origin/main during publish, reset cleanly to origin/main."""
    default_revert_files(repo, [CLAIMS_REL, STATUS_REL])
    subprocess.run(["git", "fetch", "--quiet", "origin", "main"], cwd=repo,
                   capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=time_budget.CALL_S)
    subprocess.run(["git", "reset", "--keep", "origin/main"], cwd=repo,
                   capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=time_budget.CALL_S)


# --------------------------------------------------------------------------- Part 2: claim protocol

def claim_next_ticket(repo, events_reader, machine, now_fn=time.time, publisher=None, syncer=None,
                      hands_off_globs=(), held_mods=(), resetter=None, prose_reader=None):
    """Claim the first eligible marked ticket by landing `claims.jsonl` BEFORE work starts.

    On push race (publish failure or lost order after sync), syncs, rereads claims, and tries the next ticket.
    """
    claims_path = os.path.join(repo, CLAIMS_REL)
    pub = publisher or (lambda m, p: default_publish(repo, m, p))
    syn = syncer or (lambda: default_sync(repo))
    rst = resetter or (lambda: default_reset_unpushed_claim(repo))
    pr = prose_reader or (lambda tid: read_item_prose(repo, tid))

    tried = set()
    while True:
        events = events_reader()
        claims = read_claims(claims_path)
        sel = select_marked_tickets(events, claims, hands_off_globs=hands_off_globs,
                                    held_mods=held_mods, now=now_fn(), prose_reader=pr)
        candidates = [it for it in sel["eligible"] if it.id not in tried]
        if not candidates:
            return {"status": "none", "hand_backs": sel["hand_backs"]}
        it = candidates[0]
        tried.add(it.id)
        now = now_fn()
        take = append_claim_take(claims_path, ticket=it.id, machine=machine, now=now)
        all_claims = read_claims(claims_path)
        write_status(repo, now, ticket_in_hand=it.id, claims_records=all_claims)
        ok, out, sha = pub("gemini-worker: claim %s" % it.id, [CLAIMS_REL, STATUS_REL])
        if not ok:
            rst()
            syn()
            continue
        # Verify our take is the winning (earliest active) claim after landing/rebase
        landed_claims = read_claims(claims_path)
        if not claim_is_winner(landed_claims, it.id, take["claim_id"]):
            winner = replay_claims(landed_claims)["active"].get(it.id, {})
            append_claim_end(claims_path, ticket=it.id, machine=machine, claim_id=take["claim_id"],
                             now=now_fn(), outcome="yielded",
                             reason="lost claim race to %s" % winner.get("machine", "other"))
            write_status(repo, now_fn(), ticket_in_hand=None, claims_records=read_claims(claims_path))
            pub("gemini-worker: yield lost claim race for %s" % it.id, [CLAIMS_REL, STATUS_REL])
            continue
        return {"status": "claimed", "item": it, "claim_id": take["claim_id"], "claim_sha": sha}


# --------------------------------------------------------------------------- Part 5: fresh read beside the work

def _is_code_file(rel):
    norm = _strip_dot_slash(rel)
    if norm.startswith("infrastructure/"):
        return False
    return norm in ("publish", "sync") or norm.endswith(CODE_SUFFIXES)


def _is_selftest_file(rel):
    base = os.path.basename(rel)
    return base.startswith("selftest_") and base.endswith(".py")


def find_related_boundary_and_tests(repo, changed_files):
    """Locate boundary pages and test files relevant to `changed_files` (including unmodified boundary.md)."""
    norm_changed = {_strip_dot_slash(rel) for rel in changed_files}
    tests = []
    boundaries = []
    for rel in norm_changed:
        base = os.path.basename(rel)
        if _is_selftest_file(rel):
            tests.append(rel)
        elif base.endswith(".py"):
            cand = os.path.join(os.path.dirname(rel), "selftest_" + base).replace("\\", "/")
            if os.path.isfile(os.path.join(repo, cand)):
                tests.append(cand)
        if rel.endswith("boundary.md"):
            boundaries.append(rel)

    pages_dir = os.path.join(repo, "src", "RimMandrake", "Utils", "boundary_pages.d")
    if os.path.isdir(pages_dir):
        pages = BC.load_pages(repo)
        for page_rel, test_rel in pages.items():
            page_abs = os.path.join(repo, page_rel)
            if not os.path.isfile(page_abs):
                continue
            with open(page_abs, encoding="utf-8", errors="replace") as pf:
                head_text = pf.read(4096)
            declared = ({_strip_dot_slash(c) for c in CRS.code_files(page_abs)}
                        if re.search(r"(?m)^(?:Code|Source)\s*:", head_text) else set())
            test_norm = _strip_dot_slash(test_rel) if test_rel else ""
            if (declared & norm_changed) or (test_norm and test_norm in norm_changed):
                boundaries.append(_strip_dot_slash(page_rel))
                if test_norm and os.path.isfile(os.path.join(repo, test_norm)):
                    tests.append(test_norm)
    return sorted(set(boundaries)), sorted(set(tests))


def build_fresh_read_prompt(changed_files, boundary_pages, test_files):
    """Build the blind fresh-read prompt: fixed file(s), boundary page(s), tests, and code_review.md ONLY."""
    lines = [
        "# Fresh Blind Code Review",
        "",
        "Follow `%s` strictly." % CODE_REVIEW_ROLE_REL,
        "Read each listed file whole from disk, run its tests, and judge it cleanly with no prior context.",
        "If you find a significant fault, fix it test-first and end your reply with `VERDICT: FAULT`.",
        "If the code is clean, end your reply with `VERDICT: CLEAN`.",
        "Never write anything under `infrastructure/state/ledger/` and never file a READ_FIX ticket.",
        "",
        "## Files to read",
    ]
    for f in changed_files:
        lines.append("- `%s`" % f)
    if boundary_pages:
        lines.extend(["", "## Boundary page(s)"])
        for b in boundary_pages:
            lines.append("- `%s`" % b)
    if test_files:
        lines.extend(["", "## Test file(s)"])
        for t in test_files:
            lines.append("- `%s`" % t)
    return "\n".join(lines) + "\n"


def default_review_status_runner(repo, action, rel_path, why=None):
    env = dict(os.environ, RIMFLOW_SEAT="OUTSIDE_REVIEWER", RM_UNDER_SELFTEST="1")
    if action == "mark-clean":
        argv = [
            sys.executable, os.path.join(repo, REVIEW_STATUS_REL), "mark-clean", rel_path,
            "--reviewer-agent", "outside-reviewer", "--reviewer-seat", "OUTSIDE_REVIEWER",
        ]
    elif action == "flag":
        reason = (why or "fresh-read session found and fixed a significant fault").strip()
        argv = [sys.executable, os.path.join(repo, REVIEW_STATUS_REL), "flag", rel_path, "--why", reason]
    else:
        argv = [sys.executable, os.path.join(repo, REVIEW_STATUS_REL), action, rel_path]
    r = subprocess.run(argv, cwd=repo, capture_output=True, text=True,
                       stdin=subprocess.DEVNULL, timeout=time_budget.CALL_S, env=env)
    return r.returncode == 0, ((r.stdout or "") + (r.stderr or "")).strip()


def _parse_fresh_verdict(rc, answer):
    """Require explicit VERDICT: CLEAN or VERDICT: FAULT (last match wins); never treat missing verdict as CLEAN."""
    if rc != 0:
        return "UNMEASURED", None
    matches = list(re.finditer(r"VERDICT\s*:\s*(CLEAN|FAULT)\b", answer or "", re.I))
    if not matches:
        return "UNMEASURED", None
    last = matches[-1]
    verdict = last.group(1).upper()
    if verdict == "FAULT":
        tail = (answer or "")[last.end():].strip().splitlines()
        why = tail[0].strip() if tail else "fresh-read session found and fixed a significant fault"
        return "FAULT", why
    return "CLEAN", None


def record_fresh_read_status(repo, verdict, code_files, why=None, review_status_runner=None):
    """Record committed review verdict via code_review_status.py (checking exit codes)."""
    status_fn = review_status_runner or (lambda act, rel: default_review_status_runner(repo, act, rel, why=why))
    records = []
    errors = []
    if verdict == "CLEAN":
        for rel in code_files:
            ok, out = status_fn("mark-clean", rel)
            if not ok:
                errors.append("%s: %s" % (rel, out))
        if not errors:
            records.append(REVIEW_RECORDS_REL)
    elif verdict == "FAULT":
        # Per roles/code_review.md, do not flag selftest files that only gained the test of another file's fix.
        non_test = [f for f in code_files if not _is_selftest_file(f)]
        targets = non_test or list(code_files)
        for rel in targets:
            ok, out = status_fn("flag", rel)
            if not ok:
                errors.append("%s: %s" % (rel, out))
        if targets and not errors:
            records.append(REVIEW_FLAGS_REL)
    return records, errors


def review_input_bytes(repo, path):
    file = Path(repo, path)
    if file.is_symlink():
        return os.fsencode(os.readlink(file))
    return file.read_bytes() if file.is_file() else None


def run_fresh_read(repo, changed_files, boundary_pages, test_files, model, state_dir,
                   agy_runner=None, review_status_runner=None, agy_bin=None, record_status=True):
    """Run ONE fresh `agy` review session beside a code fix (never a third read, never a READ_FIX ticket)."""
    code_files = [f for f in changed_files if _is_code_file(f)]
    if not code_files:
        return {"verdict": "SKIPPED", "reads": 0, "records": [], "code_files": [], "why": None, "errors": []}
    prompt = build_fresh_read_prompt(code_files, boundary_pages, test_files)
    before = {path: review_input_bytes(repo, path) for path in code_files}
    session_dir = os.path.join(state_dir, "fresh_reads", str(int(time.time())))
    runner = agy_runner or (lambda p, m, c, s: invoke_agy_session(p, m, c, s, agy_bin=agy_bin, timeout=time_budget.JUDGE_S))
    res = runner(prompt, model, repo, session_dir)
    answer = res.get("answer") or ""
    verdict, fault_why = _parse_fresh_verdict(res.get("rc"), answer)
    fixed_code = []
    if verdict == "FAULT":
        candidates = default_changed_files(repo) if Path(repo, ".git").exists() else code_files
        fixed_code = [path for path in candidates if _is_code_file(path)
                      and review_input_bytes(repo, path) != before.get(path)]

    records = []
    errors = []
    if record_status and verdict in ("CLEAN", "FAULT"):
        records, errors = record_fresh_read_status(
            repo, verdict, fixed_code if verdict == "FAULT" else code_files,
            why=fault_why, review_status_runner=review_status_runner
        )
    return {
        "verdict": verdict,
        "reads": 1,
        "records": records,
        "code_files": code_files,
        "fixed_code_files": fixed_code,
        "why": fault_why,
        "errors": errors,
        "answer": answer,
    }


# --------------------------------------------------------------------------- Part 4: single pass & perpetual loop

def _write_where(state_dir, payload):
    os.makedirs(state_dir, exist_ok=True)
    with open(os.path.join(state_dir, "where.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, sort_keys=True)


def _flush_print(line):
    print(line, flush=True)


def _default_events_reader(repo):
    ledger = os.path.join(repo, "infrastructure", "state", "ledger", "events.jsonl")
    if os.path.exists(ledger) or os.path.isdir(os.path.join(repo, "infrastructure", "state", "ledger", "events")):
        return rim_model.read_clone(ledger)
    return rim_model.read()


def worker_git(repo, *args, env=None):
    try:
        result = subprocess.run(["git", *args], cwd=repo, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL, timeout=time_budget.CALL_S, env=env)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError("git %s: %s" % (args[0], exc)) from exc
    if result.returncode:
        raise RuntimeError("git %s: %s" % (args[0], result.stdout.decode("utf-8", errors="replace").strip()))
    return result.stdout


def save_fix_patch(repo, folder, paths):
    """Snapshot only the checked fix, including untracked files, without changing the real index."""
    folder.mkdir(parents=True, exist_ok=True)
    base = worker_git(repo, "rev-parse", "HEAD").decode().strip()
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        env = dict(os.environ, GIT_INDEX_FILE=os.path.join(temp, "index"), GIT_LITERAL_PATHSPECS="1")
        worker_git(repo, "read-tree", base, env=env)
        worker_git(repo, "add", "--all", "--", *paths, env=env)
        tree = worker_git(repo, "write-tree", env=env).decode().strip()
        patch = worker_git(repo, "diff", "--cached", "--binary", "--no-renames", "--no-ext-diff",
                           "--no-textconv", "--no-color", base, "--", env=env)
    if not patch:
        raise RuntimeError("finished fix has no diff against %s" % base)
    (folder / "fix.patch").write_bytes(patch)
    return base, tree


def save_pending(folder, pending):
    temp = folder / "pending.tmp"
    temp.write_text(json.dumps(pending, sort_keys=True) + "\n", encoding="utf-8")
    temp.replace(folder / "pending.json")


def clean_publish_attempt(repo, folder, pending):
    """Drop checkout copies of a saved attempt. A refused cleanup leaves the journal in place."""
    cleanup = pending.get("cleanup")
    if cleanup is None:
        return
    base, paths = cleanup
    default_revert_files(repo, paths)
    worker_git(repo, "reset", "--keep", base)
    pending.pop("cleanup")
    save_pending(folder, pending)


def publish_tail(output):
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    return " | ".join(lines[-5:]) or "(publisher gave no output)"


def keep_failed_fix(repo, folder, snapshot, paths, record, output, fresh_read):
    base, tree = snapshot
    patch_path = folder / "fix.patch"
    log_path = folder / "publish.log"
    log_path.write_text(output, encoding="utf-8")
    branch = "gemini-worker/" + record["ticket"]
    record.update(patch_path=str(patch_path), log_path=str(log_path), branch=branch)
    pending = {"paths": paths, "tree": tree, "record": record, "cleanup": [base, paths], "fresh_read": fresh_read}
    save_pending(folder, pending)
    try:
        sha = worker_git(repo, "commit-tree", tree, "-p", base, "-m",
                         "%s: kept Gemini worker fix" % record["ticket"]).decode().strip()
        pending["branch_sha"] = sha
        push_kept_branch(repo, pending)
    except RuntimeError as exc:
        record["branch_error"] = publish_tail(str(exc))
    save_pending(folder, pending)
    return pending


def push_kept_branch(repo, pending):
    record = pending["record"]
    worker_git(repo, "push", "origin", pending["branch_sha"] + ":refs/heads/" + record["branch"])


def review_landed_fix(repo, changed, fresh_read, review_status_runner):
    if fresh_read is None or fresh_read["verdict"] not in ("CLEAN", "FAULT"):
        return [], []
    if fresh_read.get("records"):
        return [p for p in fresh_read["records"] if os.path.exists(os.path.join(repo, p))], []
    targets = [p for p in changed if _is_code_file(p)] or fresh_read.get("code_files", [])
    if fresh_read["verdict"] == "FAULT":
        targets = fresh_read.get("fixed_code_files", targets)
    paths, errors = record_fresh_read_status(repo, fresh_read["verdict"], targets, why=fresh_read.get("why"),
                                            review_status_runner=review_status_runner)
    return [p for p in paths if os.path.exists(os.path.join(repo, p))], errors


def show_kept_record(repo, record, saved_status=None):
    claims_path = os.path.join(repo, CLAIMS_REL)
    claims = read_claims(claims_path)
    if record not in claims:
        claims.append(record)
        if saved_status is None:
            _append_jsonl(claims_path, record)
    now = parse_iso(record["time"])
    if saved_status is None:
        write_status(repo, now, ticket_in_hand=None, claims_records=claims)
    else:
        saved_status.write_text(render_status(now, None, claims), encoding="utf-8")


def reviewed_bytes_changed(repo, pending, *revision):
    code = [path for path in pending["paths"] if _is_code_file(path)]
    return bool(code and worker_git(repo, "diff", "--name-only", pending["tree"], *revision, "--", *code,
                                    env=dict(os.environ, GIT_LITERAL_PATHSPECS="1")))


def publish_kept_record(repo, folder, pending, publisher, review_status_runner, printer):
    record = pending["record"]
    base = worker_git(repo, "rev-parse", "HEAD").decode().strip()
    committed = worker_git(repo, "show", base + ":" + CLAIMS_REL).decode("utf-8")
    if any(json.loads(line) == record for line in committed.splitlines() if line.strip()):
        return True
    show_kept_record(repo, record)
    paths = [CLAIMS_REL, STATUS_REL]
    if record["outcome"] == "landed":
        if reviewed_bytes_changed(repo, pending, "HEAD"):
            review, errors = [], ["synced main changed the bytes the fresh reader saw"]
        else:
            review, errors = review_landed_fix(repo, pending["paths"], pending["fresh_read"], review_status_runner)
        lines = ["result: LANDED (kept patch)", "sha: %s" % (record["sha"] or "already holds on main"),
                 "machine: %s" % record["machine"]]
        if errors:
            lines.append("review record note: %s" % "; ".join(errors))
        append_log_entry(repo, "%s   %s" % (record["ticket"], fmt_pacific(parse_iso(record["time"]))), lines)
        paths.extend([LOG_REL, *review])
    pending["cleanup"] = [base, paths]
    save_pending(folder, pending)
    ok, output, _ = publisher("gemini-worker: record %s for %s" % (record["outcome"], record["ticket"]),
                              sorted(set(paths)))
    if ok:
        pending.pop("cleanup")
        save_pending(folder, pending)
    else:
        printer("gemini-worker: could not publish the kept fix record: %s" % publish_tail(output))
        clean_publish_attempt(repo, folder, pending)
    return ok


def retry_kept_fix(repo, folder, pending, item, now, publisher, effect_runner,
                   hands_off_reader, review_status_runner, printer):
    record = pending["record"]
    ticket = record["ticket"]
    if not publish_kept_record(repo, folder, pending, publisher, review_status_runner, printer):
        return {"action": "publish_failed", "ticket": ticket}
    if record["outcome"] == "landed":
        (folder / "pending.json").unlink()
        return {"action": "landed", "ticket": ticket, "sha": record["sha"]}
    if item is None or item.state not in rim_model.OPEN_STATES or item.provider != "gemini":
        return None

    if record.get("branch_error") and pending.get("branch_sha"):
        try:
            push_kept_branch(repo, pending)
        except RuntimeError:
            pass  # The first failure and the branch name are already on record.
        else:
            record.pop("branch_error")
            record["time"] = iso_utc(now)
            save_pending(folder, pending)
            if not publish_kept_record(repo, folder, pending, publisher, review_status_runner, printer):
                return {"action": "publish_failed", "ticket": ticket}

    def waiting(reason):
        if record["reason"] != reason:
            record.update(reason=reason, time=iso_utc(now))
            pending["record"] = record
            save_pending(folder, pending)
            publish_kept_record(repo, folder, pending, publisher, review_status_runner, printer)

    def landed(sha, reason):
        pending["record"] = claim_end(ticket, record["machine"], record["claim_id"], now,
                                      "landed", reason, sha=sha)
        pending.pop("cleanup", None)
        save_pending(folder, pending)
        if publish_kept_record(repo, folder, pending, publisher, review_status_runner, printer):
            (folder / "pending.json").unlink()
        return {"action": "landed", "ticket": ticket, "sha": sha}

    def held_reason():
        try:
            held = matching_hands_off(pending["paths"], hands_off_reader())
        except RuntimeError as exc:
            return "could not refresh hands_off.txt for kept patch: " + publish_tail(str(exc))
        if held:
            return "kept patch touches hands_off.txt path(s): " + ", ".join(held)
        return None

    if effect_runner(item.effect, repo)[0] == "holds":
        return landed(None, "outcome check already holds on synced main")
    reason = held_reason()
    if reason:
        waiting(reason)
        return None
    base = worker_git(repo, "rev-parse", "HEAD").decode().strip()
    pending["cleanup"] = [base, pending["paths"]]
    save_pending(folder, pending)
    try:
        worker_git(repo, "apply", "--index", "--whitespace=nowarn", "--", record["patch_path"])
    except RuntimeError as exc:
        # git apply is atomic without --reject or --3way.
        pending.pop("cleanup")
        save_pending(folder, pending)
        reason = "kept patch no longer applies: " + publish_tail(str(exc))
    else:
        verdict, output = effect_runner(item.effect, repo)
        if verdict != "holds":
            reason = "kept patch outcome check %s: %s" % (verdict, publish_tail(output))
        elif reviewed_bytes_changed(repo, pending):
            reason = "kept patch applies, but the reviewed code differs on synced main"
        else:
            reason = held_reason()
    if reason:
        clean_publish_attempt(repo, folder, pending)
        waiting(reason)
        return None
    ok, output, sha = publisher("%s: retry kept Gemini worker fix" % ticket, pending["paths"])
    if ok:
        return landed(sha, "outcome check holds after retrying the kept patch")

    log_path = folder / ("retry-%s.log" % uuid.uuid4().hex)
    log_path.write_text(output, encoding="utf-8")
    record = dict(record, log_path=str(log_path), reason="publish failed on retry: " + publish_tail(output),
                  time=iso_utc(now))
    pending["record"] = record
    save_pending(folder, pending)
    show_kept_record(repo, record, saved_status=folder / "STATUS.md")
    clean_publish_attempt(repo, folder, pending)
    if not publish_kept_record(repo, folder, pending, publisher, review_status_runner, printer):
        return {"action": "publish_failed", "ticket": ticket, "reason": record["reason"]}
    return None


def run_one_pass(repo=REPO, state_dir=None, machine=None, now_fn=time.time, signin_check=None,
                 syncer=None, events_reader=None, publisher=None, session_runner=None,
                 fresh_reader=None, review_status_runner=None, effect_runner=None, reverter=None,
                 changed_files_reader=None, preland_hands_off_reader=None,
                 resetter=None, printer=_flush_print, agy_bin=None, model_name=None):
    """Execute one pass of the Work Desktop Gemini worker loop."""
    machine = machine or socket.gethostname()
    model_name = model_name or resolve_model()
    state_dir = validate_state_dir(state_dir or agent_storage_root(repo=repo), repo=repo)

    # 1. Check sign-in first
    check_fn = signin_check or (lambda: check_agy_signin(agy_bin=agy_bin))
    signed_in, sign_msg = check_fn()
    if not signed_in:
        printer(sign_msg)
        return {"action": "signed_out", "message": sign_msg}

    kept = []
    for journal in sorted(Path(state_dir, "kept").glob("*/pending.json")):
        pending = json.loads(journal.read_text(encoding="utf-8"))
        clean_publish_attempt(repo, journal.parent, pending)
        kept.append((journal.parent, pending))

    # 2. Sync checkout
    syn = syncer or (lambda: default_sync(repo))
    ok_sync, sync_out = syn()
    if not ok_sync:
        printer("gemini-worker: sync failed: %s" % (sync_out.splitlines()[0] if sync_out else ""))
        return {"action": "sync_failed", "message": sync_out}

    now = now_fn()
    # 3. Read hands_off.txt after sync
    hands_off_globs = read_hands_off(os.path.join(repo, HANDS_OFF_REL))
    held_mods = read_held_mods(os.path.join(repo, HELD_MODS_REL))

    # 4. Check STOP file
    stop_path = os.path.join(repo, STOP_REL)
    if os.path.exists(stop_path):
        where = {"state": "stopped", "time": fmt_pacific(now), "stop_file": STOP_REL, "ticket_in_hand": None}
        _write_where(state_dir, where)
        printer("gemini-worker: STOP file present at %s; waiting until removed" % fmt_pacific(now))
        return {"action": "stopped", "where": where}

    pub = publisher or (lambda m, p: default_publish(repo, m, p))
    rst = resetter or (lambda: default_reset_unpushed_claim(repo))
    ev_reader = events_reader or (lambda: _default_events_reader(repo))
    prose_fn = lambda tid: read_item_prose(repo, tid)
    claims_path = os.path.join(repo, CLAIMS_REL)
    eff_fn = effect_runner or run_effect_check

    # 5. Select marked tickets
    events = ev_reader()
    if kept:
        world = replay_events(events)
        for folder, pending in kept:
            ticket = pending["record"]["ticket"]
            item = world.items.get(ticket)
            if item is not None and (SC.check(world.items, item, now, starter="gemini") is not None
                                     or refusal_reason(item, prose_fn(ticket), held_mods)):
                item = None
            read_holds = preland_hands_off_reader or (lambda: read_preland_hands_off(repo, ticket_id=ticket))
            result = retry_kept_fix(repo, folder, pending, item, now, pub, eff_fn, read_holds,
                                    review_status_runner, printer)
            if result is not None:
                return result
    claims = read_claims(claims_path)
    sel = select_marked_tickets(events, claims, hands_off_globs=hands_off_globs,
                                held_mods=held_mods, now=now, prose_reader=prose_fn)

    # 5a. Hand back any unworkable marked ticket in code
    if sel["hand_backs"]:
        it, why = sel["hand_backs"][0]
        paths = record_hand_back(repo, it.id, machine, now, why)
        updated_claims = read_claims(claims_path)
        waiting = ["`%s`: %s" % (x.id, r) for x, r in sel["hand_backs"]]
        write_status(repo, now, ticket_in_hand=None, claims_records=updated_claims, waiting_for_conductor=waiting)
        ok_hb, hb_out, _ = pub("gemini-worker: hand back %s (%s)" % (it.id, why), paths + [STATUS_REL])
        if not ok_hb:
            printer("gemini-worker: hand-back publish failed for %s: %s" % (it.id, hb_out.splitlines()[0] if hb_out else ""))
            return {"action": "sync_failed", "message": hb_out}
        return {"action": "handed_back", "ticket": it.id, "reason": why}

    # 5b. No eligible work -> idle no-op pass (do NOT land STATUS.md)
    if not sel["eligible"]:
        _write_where(state_dir, {"state": "idle", "time": fmt_pacific(now), "ticket_in_hand": None})
        return {"action": "idle"}

    # 5c. Claim next eligible ticket BEFORE starting work
    claimed = claim_next_ticket(
        repo=repo, events_reader=ev_reader, machine=machine, now_fn=now_fn,
        publisher=pub, syncer=syn, hands_off_globs=hands_off_globs,
        held_mods=held_mods, resetter=rst, prose_reader=prose_fn,
    )
    if claimed["status"] != "claimed":
        return {"action": "idle"}

    it = claimed["item"]
    claim_id = claimed["claim_id"]

    # 5c-pre. If the outcome check already holds before any session runs, do not burn a session.
    pre_verdict, _pre_out = eff_fn(it.effect, repo)
    if pre_verdict == "holds":
        end_now = now_fn()
        append_claim_end(claims_path, ticket=it.id, machine=machine, claim_id=claim_id,
                         now=end_now, outcome="landed", reason="outcome check already holds",
                         sha=None, log_lines_delta=1)
        append_log_entry(repo, "%s   %s" % (it.id, fmt_pacific(end_now)), [
            "result: ALREADY HOLDS",
            "sha: none (already satisfied on main; waiting for Archmagi timer to close)",
            "machine: %s" % machine,
        ])
        write_status(repo, end_now, ticket_in_hand=None, claims_records=read_claims(claims_path))
        pub("gemini-worker: %s outcome check already holds" % it.id, [CLAIMS_REL, LOG_REL, STATUS_REL])
        return {"action": "landed", "ticket": it.id, "sha": None, "already_held": True}

    prose = prose_fn(it.id)
    ticket_hands_off = read_hands_off(os.path.join(repo, HANDS_OFF_REL), ticket_id=it.id)
    brief = build_brief(it, prose=prose, hands_off_globs=ticket_hands_off)
    session_dir = os.path.join(state_dir, "sessions", it.id, str(int(now_fn())))
    log_before = count_log_lines(repo)

    # 5d. Run one fresh agy session
    run_sess = session_runner or (lambda p, m, c, s: invoke_agy_session(p, m, c, s, agy_bin=agy_bin))
    sess_res = run_sess(brief, model_name, repo, session_dir)

    # 5e. Re-read hands_off.txt BEFORE landing (including origin/main in git repos)
    ho_preland_fn = preland_hands_off_reader or (lambda: read_preland_hands_off(repo, ticket_id=it.id))
    chg_reader = changed_files_reader or (lambda: default_changed_files(repo))
    changed = [p for p in chg_reader() if p not in (CLAIMS_REL, STATUS_REL, LOG_REL)]
    revert_fn = reverter or (lambda ps: default_revert_files(repo, ps))

    try:
        fresh_hands_off = ho_preland_fn()
    except RuntimeError as exc:
        if changed:
            revert_fn(changed)
        log_delta = max(0, count_log_lines(repo) - log_before)
        why_ho_err = "could not refresh hands_off.txt before landing: %s" % exc
        append_claim_end(claims_path, ticket=it.id, machine=machine, claim_id=claim_id,
                         now=now_fn(), outcome="left", reason=why_ho_err, sha=None, log_lines_delta=log_delta)
        write_status(repo, now_fn(), ticket_in_hand=None, claims_records=read_claims(claims_path))
        book = [CLAIMS_REL, STATUS_REL] + ([LOG_REL] if log_delta > 0 else [])
        pub("gemini-worker: left %s (hands_off refresh failed)" % it.id, book)
        return {"action": "left", "ticket": it.id, "reason": why_ho_err}

    # Refuse ledger edits or hands_off hits
    ledger_hits = [p for p in changed if _strip_dot_slash(p).startswith(LEDGER_PREFIX)]
    ho_hits = matching_hands_off(changed, fresh_hands_off)
    if ledger_hits or ho_hits:
        revert_fn(changed)
        why = ("attempted to edit ledger path(s): %s" % ", ".join(ledger_hits) if ledger_hits
               else "would change hands_off.txt path(s): %s" % ", ".join(ho_hits))
        record_hand_back(repo, it.id, machine, now_fn(), why, claim_id=claim_id)
        write_status(repo, now_fn(), ticket_in_hand=None, claims_records=read_claims(claims_path),
                     waiting_for_conductor=["`%s`: %s" % (it.id, why)])
        pub("gemini-worker: hand back %s" % it.id, [CLAIMS_REL, LOG_REL, STATUS_REL])
        return {"action": "handed_back", "ticket": it.id, "reason": why}

    # 5f. Fresh blind read beside any code fix BEFORE landing (status recorded AFTER fix commit lands)
    fr_out = None
    if any(_is_code_file(p) for p in changed):
        b_pages, t_files = find_related_boundary_and_tests(repo, changed)
        fr_fn = fresh_reader or (
            lambda r, ch, bp, tf, mn, sd: run_fresh_read(
                r, ch, bp, tf, mn, sd, agy_bin=agy_bin, record_status=False
            )
        )
        fr_out = fr_fn(repo, changed, b_pages, t_files, model_name, state_dir)
        # Re-read changed files in case fresh read fixed a fault test-first
        changed = [p for p in chg_reader() if p not in (CLAIMS_REL, STATUS_REL, LOG_REL)]
        if fr_out.get("verdict") not in ("CLEAN", "FAULT"):
            if changed:
                revert_fn(changed)
            log_delta = max(0, count_log_lines(repo) - log_before)
            why_fr = "fresh read verdict was %s; refused to land unreviewed code" % fr_out.get("verdict")
            append_claim_end(claims_path, ticket=it.id, machine=machine, claim_id=claim_id,
                             now=now_fn(), outcome="left", reason=why_fr, sha=None, log_lines_delta=log_delta)
            write_status(repo, now_fn(), ticket_in_hand=None, claims_records=read_claims(claims_path))
            book = [CLAIMS_REL, STATUS_REL] + ([LOG_REL] if log_delta > 0 else [])
            pub("gemini-worker: left %s (fresh read unmeasured)" % it.id, book)
            return {"action": "left", "ticket": it.id, "reason": why_fr}
        try:
            fresh_hands_off_after = ho_preland_fn()
        except RuntimeError as exc:
            if changed:
                revert_fn(changed)
            log_delta = max(0, count_log_lines(repo) - log_before)
            why_ho_err = "could not refresh hands_off.txt after fresh read: %s" % exc
            append_claim_end(claims_path, ticket=it.id, machine=machine, claim_id=claim_id,
                             now=now_fn(), outcome="left", reason=why_ho_err, sha=None, log_lines_delta=log_delta)
            write_status(repo, now_fn(), ticket_in_hand=None, claims_records=read_claims(claims_path))
            book = [CLAIMS_REL, STATUS_REL] + ([LOG_REL] if log_delta > 0 else [])
            pub("gemini-worker: left %s (hands_off refresh failed)" % it.id, book)
            return {"action": "left", "ticket": it.id, "reason": why_ho_err}
        ledger_after = [p for p in changed if _strip_dot_slash(p).startswith(LEDGER_PREFIX)]
        ho_after = matching_hands_off(changed, fresh_hands_off_after)
        if ledger_after or ho_after:
            revert_fn(changed)
            why = ("fresh-read fix touched ledger path(s): %s" % ", ".join(ledger_after) if ledger_after
                   else "fresh-read fix touched hands_off.txt path(s): %s" % ", ".join(ho_after))
            record_hand_back(repo, it.id, machine, now_fn(), why, claim_id=claim_id)
            write_status(repo, now_fn(), ticket_in_hand=None, claims_records=read_claims(claims_path),
                         waiting_for_conductor=["`%s`: %s" % (it.id, why)])
            pub("gemini-worker: hand back %s" % it.id, [CLAIMS_REL, LOG_REL, STATUS_REL])
            return {"action": "handed_back", "ticket": it.id, "reason": why}

    # 5g. Verify outcome check locally
    verdict, eff_out = eff_fn(it.effect, repo)
    log_after = count_log_lines(repo)
    log_delta = max(0, log_after - log_before)

    if verdict == "holds":
        fix_sha = None
        if changed:
            changed = sorted(set(changed))
            folder = Path(state_dir, "kept", claim_id)
            # The injected publisher can also be used by non-Git offline fixtures.
            snapshot = save_fix_patch(repo, folder, changed) if Path(repo, ".git").exists() else None
            ok_fix, fix_out, fix_sha = pub("%s: work desktop gemini worker fix" % it.id, changed)
            if not ok_fix:
                if snapshot is None:
                    raise RuntimeError("cannot keep a failed Git publish without a Git checkout")
                record = claim_end(it.id, machine, claim_id, now_fn(), "publish_failed",
                                   "publish failed: " + publish_tail(fix_out), log_lines_delta=log_delta)
                pending = keep_failed_fix(repo, folder, snapshot, changed, record, fix_out, fr_out)
                show_kept_record(repo, record, saved_status=folder / "STATUS.md")
                clean_publish_attempt(repo, folder, pending)
                publish_kept_record(repo, folder, pending, pub, review_status_runner, printer)
                return {"action": "publish_failed", "ticket": it.id, "reason": record["reason"]}
            if snapshot is not None:
                (folder / "fix.patch").unlink()
                folder.rmdir()
        # Record fresh-read status AFTER the fix commit landed (code_review_status.py requires clean committed bytes)
        review_paths, review_errors = review_landed_fix(repo, changed, fr_out, review_status_runner)
        end_now = now_fn()
        append_claim_end(claims_path, ticket=it.id, machine=machine, claim_id=claim_id,
                         now=end_now, outcome="landed", reason="outcome check holds",
                         sha=fix_sha, log_lines_delta=log_delta + 1)
        log_lines = [
            "result: LANDED",
            "sha: %s" % (fix_sha or "no-file-change"),
            "outcome check: holds",
            "machine: %s" % machine,
        ]
        if review_errors:
            log_lines.append("review record note: %s" % "; ".join(review_errors))
        append_log_entry(repo, "%s   %s" % (it.id, fmt_pacific(end_now)), log_lines)
        write_status(repo, end_now, ticket_in_hand=None, claims_records=read_claims(claims_path))
        pub("gemini-worker: landed %s" % it.id, sorted(set([CLAIMS_REL, LOG_REL, STATUS_REL] + review_paths)))
        return {"action": "landed", "ticket": it.id, "sha": fix_sha, "review_records": review_paths}

    # Outcome check did not hold -> leave cleanly with what is missing (preserve outside_reviewer_log.md!)
    if changed:
        revert_fn(changed)
    eff_first = (eff_out or "").splitlines()[0] if (eff_out or "").strip() else ""
    why_left = "outcome check %s (session rc %s): %s" % (verdict, sess_res.get("rc"), eff_first)
    append_claim_end(claims_path, ticket=it.id, machine=machine, claim_id=claim_id,
                     now=now_fn(), outcome="left", reason=why_left, sha=None, log_lines_delta=log_delta)
    write_status(repo, now_fn(), ticket_in_hand=None, claims_records=read_claims(claims_path))
    book = [CLAIMS_REL, STATUS_REL] + ([LOG_REL] if log_delta > 0 else [])
    pub("gemini-worker: left %s" % it.id, book)
    return {"action": "left", "ticket": it.id, "reason": why_left}


def run_loop(repo=REPO, poll_minutes=5.0, max_passes=None, sleeper=time.sleep, **pass_kwargs):
    """Perpetual loop for launchd: stops immediately on signed-out agy; sleeps on idle or STOP."""
    passes = 0
    sleep_s = max(1.0, float(poll_minutes) * 60.0)
    while max_passes is None or passes < max_passes:
        passes += 1
        out = run_one_pass(repo=repo, **pass_kwargs)
        action = out.get("action")
        if action == "signed_out":
            return 0
        if max_passes is not None and passes >= max_passes:
            return 0
        if action in ("idle", "stopped", "sync_failed", "publish_failed"):
            sleeper(sleep_s)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Work Desktop Gemini worker for marked tickets.")
    ap.add_argument("--repo", default=None)
    ap.add_argument("--poll-minutes", type=float, default=None)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("select", "once", "run", "status"):
        sp = sub.add_parser(name)
        sp.add_argument("--repo", dest="sub_repo", default=None)
        sp.add_argument("--poll-minutes", dest="sub_poll_minutes", type=float, default=None)
    a = ap.parse_args(argv)

    repo = os.path.abspath(a.sub_repo or a.repo or REPO)
    poll_minutes = (a.sub_poll_minutes if a.sub_poll_minutes is not None
                    else (a.poll_minutes if a.poll_minutes is not None else IDLE_POLL_S / 60.0))
    if a.cmd == "select":
        events = _default_events_reader(repo)
        claims = read_claims(os.path.join(repo, CLAIMS_REL))
        ho = read_hands_off(os.path.join(repo, HANDS_OFF_REL))
        hm = read_held_mods(os.path.join(repo, HELD_MODS_REL))
        sel = select_marked_tickets(events, claims, hands_off_globs=ho, held_mods=hm,
                                    prose_reader=lambda tid: read_item_prose(repo, tid))
        print("Eligible (%d):" % len(sel["eligible"]))
        for it in sel["eligible"]:
            print("  %s | %s" % (it.id, it.title[:80]))
        print("Hand-backs (%d):" % len(sel["hand_backs"]))
        for it, why in sel["hand_backs"]:
            print("  %s | %s" % (it.id, why))
        return 0
    if a.cmd == "status":
        claims = read_claims(os.path.join(repo, CLAIMS_REL))
        print(render_status(time.time(), None, claims), end="")
        return 0
    if a.cmd == "once":
        out = run_one_pass(repo=repo)
        if out["action"] != "signed_out":
            print("PASS RESULT:", json.dumps(out, default=str), flush=True)
        return 0
    return run_loop(repo=repo, poll_minutes=poll_minutes)


if __name__ == "__main__":
    sys.exit(main())
