#!/usr/bin/env python3
"""judge_beside.py: a judge started beside a live builder run, in its own listed room, with program-taken evidence.

Item RIMMANDRAKE_BUILD_JUDGE_BESIDE_LISTED_ROOM_PROGRAM_EVIDENCE (ticket 2 of design/specs/2026-12-01-stages-are-report-cards/
design.md section 14; promises on boundary.md beside it; tests: selftest_report_cards.py).

The owner (about 2:25 PM PST 2026-12-01): "report cards is a dumb description... It really should be stated more like
'A single session, work bundle, or rejuvenating session can pass as many stages as there is evidence without requiring
handoff, ticketing, re-instantiation, and the loss of context that implies.'"

What this module holds (real code; offline tests drive it with a fake judge, fake game lock, fake clock and temp repo):

  room        build_room / build_lane_one_room / expand_after_lane_one: builds a plain folder holding ONLY the allowed
              list for the look kind at the judged commit, with no git history, no polish.md, no earlier blind cycle,
              no fault_*.patch, no ledger or PROGRESS notes. Any symlink or realpath outside the allowed list is refused.
  scope       compute_scope: computes every owed line item of a look kind from round_scope, earlier passes, his walk
              pass, and the change relation. Requests naming a smaller or larger scope, or free text, are refused.
  prepare     prepare_argv / prepare_session / check_prepared_blindness / can_fork_prepared: launches a prepared judge
              session with Read-only tools on its reading list, checks every tool call and work marker, hashes the
              transcript, refuses to fork any mutated session or any session that saw a packet or gave a verdict.
  look        run_look / gather_live_evidence: takes live captures and state reads itself stamped with loaded build and
              game tick, holds the game's driver lock from start to seal, checks loaded vs deployed build, voids and
              retakes once if tick/scene moved or if the transcript read outside its room, checks refusal_contract +
              fault key (re-asking once on malformed), checks calibration gate, seals the verdict under the judge's
              name BEFORE any exchange, and records fork spend from result["usage"] (never modelUsage).
  no-re-read  sealed_verdict_for_fix / has_sealed_look: fresh_reader.py and fast_add.py read sealed look verdicts so
              a fix that a look has read gets no second fresh-reader ticket.

    python3 src/RimMandrake/rimflow/judge_beside.py prepare <Mod> <kind> [--model opus]
    python3 src/RimMandrake/rimflow/judge_beside.py look <Mod> <kind> --sha <commit> [--game <name>]
    python3 src/RimMandrake/rimflow/judge_beside.py show <Mod> [--json]
"""
import argparse
from collections import defaultdict
import contextlib
import datetime as dt
import fcntl
import hashlib
import inspect
import json
import math
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import effort as EF           # noqa: E402
import job_title as JT  # noqa: E402  the one title door (RIMMANDRAKE_NAME_EVERY_MODEL_JOB_BY_INTENTION_NO_GARBAGE_TITLES)
import probe_result as PR     # noqa: E402
import role_launch as RL      # noqa: E402
import time_budget            # noqa: E402
import control_settings as CS  # noqa: E402


TEST_TABLE_ROOM_FIELDS = ("id", "bar", "command", "reads", "file", "kind", "stage")
# Environment variables belonging to a builder run are stripped before launching a judge unit.
BUILDER_ENV_PREFIXES = (
    "RM_DETACHED_", "RM_ROLE_", "RM_WORK_BUNDLE", "RM_MODLEDGER_",
    "RM_HOST_GUARD_", "CLAUDE_CODE_", "RIMFLOW_", "RM_BUILDER_",
)
SAFE_ENV_KEYS = ("PATH", "HOME", "LANG", "LC_ALL", "TERM", "USER", "TZ", "TMPDIR")
SEALED_REL = os.path.join("version", "judge_looks", "verdicts.jsonl")
class Refused(Exception):
    """A look or prepare request was refused with a concrete reason and path to pass."""


class CouldNotLook(Exception):
    """An input, capture, or build reading could not be made: COULD NOT LOOK, never PASS or REFUSE."""


def iso(t=None):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() if t is None else t))


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _is_blind(x):
    return isinstance(x, PR.Answer) and not x.ok


# ------------------------------------------------------------------ git helpers (no history copied into room)
def _git(root, *args):
    try:
        p = subprocess.run(["git", "-C", root] + list(args), capture_output=True, timeout=time_budget.CALL_S)
    except (OSError, subprocess.SubprocessError) as e:
        return PR.could_not_look("git %s failed: %s" % (" ".join(args[:2]), e))
    if p.returncode != 0:
        err = (p.stderr or b"").decode("utf-8", "replace").strip()
        return PR.could_not_look("git %s exited %d: %s" % (" ".join(args[:2]), p.returncode, err))
    return p.stdout


def git_ls_tree(root, commit, prefix=None):
    """-> [(mode, path)] for every entry under prefix at commit, or probe_result.could_not_look."""
    args = ["ls-tree", "-r", "-z", commit]
    if prefix:
        args += ["--", prefix]
    raw = _git(root, *args)
    if _is_blind(raw):
        return raw
    out = []
    for ent in raw.decode("utf-8", "replace").split("\0"):
        if not ent:
            continue
        meta, tab, path = ent.partition("\t")
        parts = meta.split()
        if tab and len(parts) >= 3:
            out.append((parts[0], path))
    return out


def git_show_bytes(root, commit, rel):
    """-> bytes of `rel` at `commit`, or probe_result.could_not_look."""
    return _git(root, "show", "%s:%s" % (commit, rel))


def _check_safe_rel(rel):
    norm = os.path.normpath(str(rel).replace("\\", "/"))
    if norm.startswith("..") or os.path.isabs(norm) or norm == ".git" or norm.startswith(".git/"):
        raise Refused("path outside allowed room root refused: %s" % rel)
    return norm.replace("\\", "/")


# ------------------------------------------------------------------ room builders (allowed lists)
def _cut_test_table(tt, scope):
    tests = (tt or {}).get("tests") or {}
    if isinstance(tests, list):
        tests = {t.get("id"): t for t in tests if isinstance(t, dict) and t.get("id")}
    scope_set = set(scope or ())
    # Real mod test_table.json maps bars -> test ids via top-level tt["bars"] (decides/supports) and spec.get("for_bar")
    bar_tests = set()
    raw_bars = (tt or {}).get("bars") or ()
    bar_iter = raw_bars.values() if isinstance(raw_bars, dict) else raw_bars
    if isinstance(raw_bars, dict):
        bar_iter = [dict(v, id=v.get("id") or k) for k, v in raw_bars.items() if isinstance(v, dict)]
    for b in bar_iter:
        if not isinstance(b, dict):
            continue
        bid = b.get("id") or b.get("bar")
        if scope_set and bid in scope_set:
            for k in ("decides", "supports"):
                for tid in b.get(k) or ():
                    if isinstance(tid, str) and tid:
                        bar_tests.add(tid)
    kept = {}
    for tid, spec in tests.items():
        if not isinstance(spec, dict):
            continue
        if (scope_set and tid not in scope_set and tid not in bar_tests
                and spec.get("bar") not in scope_set and spec.get("for_bar") not in scope_set):
            continue
        kept[tid] = {k: spec[k] for k in TEST_TABLE_ROOM_FIELDS if k in spec}
    return {"version": (tt or {}).get("version"), "tests": kept}


"""The kinds of file under src/ that a check runs, imports, builds against or reads as code and defs: Python, C#
and its build files, defs, data, and the committed mod assemblies with their source hashes (a C# selftest loads the
mod's DLL). Art and sound stay out (2.3 GB of pictures at 2026-12-11), and so do notes (.md, .txt, .jsonl)."""
def picture_look_valid(verdict, current_build, mod_list_hash=None, *, scene_input=None):
    """A passed picture look stands until evidence says it does not apply.

    Build/list stamps are provenance only. Scene-input changes name a different
    measured subject. Recorded set-asides and later refusals remove prior passes.
    """
    if not isinstance(verdict, dict) or verdict.get("verdict") != "PASS" or verdict.get("void") or verdict.get("phase_only") or verdict.get("kind") == "phase_observation":
        return False
    if scene_input is not None and verdict.get("scene_input") != scene_input:
        return False
    return True


# ------------------------------------------------------------------ clean environment, prepared sessions, blindness
def clean_env(base_env=None, room=None, kind=None):
    """-> environment dict for a judge unit: holds NO builder-run env vars and NO session-search config."""
    src = os.environ if base_env is None else base_env
    out = {}
    for k in SAFE_ENV_KEYS:
        if k in src:
            out[k] = src[k]
    for k in list(out):
        if any(k.startswith(p) for p in BUILDER_ENV_PREFIXES):
            out.pop(k, None)
    if room:
        out["RM_JUDGE_ROOM"] = room
    if kind:
        out["RM_JUDGE_KIND"] = kind
    return out


def _local_machine():
    """-> this machine's name ('Archmagi' or 'SteveDesktop')."""
    import machine_route
    return machine_route.this_machine()


def off_list_calls(transcript_path, reading_list, repo_root=REPO):
    """-> list of tool calls in `transcript_path` that are NOT a Read of a file on `reading_list`."""
    allowed = {os.path.realpath(p if os.path.isabs(p) else os.path.join(repo_root, p)) for p in reading_list or ()}
    bad, seen = [], set()
    with open(transcript_path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except ValueError:
                continue
            m = o.get("message") if isinstance(o, dict) else None
            if o.get("type") != "assistant" or not isinstance(m, dict):
                continue
            for b in m.get("content") or ():
                if not isinstance(b, dict) or b.get("type") != "tool_use":
                    continue
                tid = b.get("id")
                if tid and tid in seen:
                    continue
                if tid:
                    seen.add(tid)
                inp = b.get("input") or {}
                fp = str(inp.get("file_path") or "")
                resolved = (os.path.realpath(fp if os.path.isabs(fp) else os.path.join(repo_root, fp))
                            if fp else "")
                if b.get("name") == "Read" and resolved and resolved in allowed:
                    continue
                bad.append("%s %s" % (b.get("name"), str(inp.get("command") or fp or inp)))
    return bad


def transcript_markers(transcript_path, markers):
    """-> [(line_no, marker)] for any line in `transcript_path` holding a work marker (case-insensitive)."""
    hits = []
    ms = [m for m in (markers or ()) if isinstance(m, str) and m]
    if not ms:
        return hits
    with open(transcript_path, encoding="utf-8", errors="replace") as fh:
        for n, line in enumerate(fh, 1):
            low = line.lower()
            for m in ms:
                if m.lower() in low:
                    hits.append((n, m))
    return hits


def check_prepared_blindness(transcript_path, reading_list, work_markers, repo_root=REPO):
    """-> {"ok": bool, "off_list": [...], "marker_hits": [...]}. Red on ANY tool call off the reading list OR ANY
    marker of the work (mod path, commit, item id)."""
    off = off_list_calls(transcript_path, reading_list, repo_root)
    hits = transcript_markers(transcript_path, work_markers)
    return {"ok": (not off and not hits), "off_list": off, "marker_hits": hits}


def verify_fork_target(prep_rec, requested_session_id=None, work_markers=(), repo_root=REPO):
    """Check whether `prep_rec` may be forked -> (True, "") or (False, why).
    Refuses if: no record, wrong session_id, session saw a packet or returned a verdict, transcript missing,
    sha256 changed, or blindness check is red."""
    if not isinstance(prep_rec, dict) or not prep_rec.get("session_id"):
        return False, "no prepared session recorded"
    if requested_session_id is not None and requested_session_id != prep_rec["session_id"]:
        return False, "session %s is not the recorded prepared session %s" % (
            requested_session_id, prep_rec["session_id"])
    if prep_rec.get("given_packet") or prep_rec.get("verdict_returned"):
        return False, "session %s already saw a packet or returned a verdict and is never forked" % prep_rec["session_id"]
    tp = prep_rec.get("transcript")
    if not tp or not os.path.isfile(tp):
        return False, "prepared session transcript is missing: %s" % tp
    cur_sha = sha256_file(tp)
    if cur_sha != prep_rec.get("transcript_sha256"):
        return False, "prepared session transcript sha256 changed (%s != %s)" % (
            cur_sha[:12], str(prep_rec.get("transcript_sha256"))[:12])
    chk = check_prepared_blindness(tp, prep_rec.get("reading_list") or (), work_markers,
                                   repo_root=prep_rec.get("room") or repo_root)
    if not chk["ok"]:
        return False, "prepared session failed blindness check (off_list=%d, markers=%d)" % (
            len(chk["off_list"]), len(chk["marker_hits"]))
    return True, ""


def _seal_digest(record):
    body = {key: value for key, value in record.items() if key != "seal_sha256"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def valid_seal(record):
    try:
        digest = _seal_digest(record)
    except UnicodeError:
        digest = None
    return digest is not None and record.get("sealed") is True and record.get("seal_sha256") == digest


def read_sealed_verdicts(root, mod=None):
    """-> list of sealed verdict records under `design/concepts/<Mod>/version/judge_looks/verdicts.jsonl`."""
    concepts = os.path.join(root, "design", "concepts")
    if not os.path.isdir(concepts):
        return []
    mods = [mod] if mod else sorted(os.listdir(concepts))
    out = []
    for m in mods:
        p = os.path.join(concepts, m, SEALED_REL)
        if not os.path.isfile(p):
            continue
        with open(p, encoding="utf-8", errors="replace") as fh:
            for ln in fh:
                ln = ln.strip()
                if not ln:
                    continue
                try:
                    rec = json.loads(ln)
                except ValueError:
                    continue
                if isinstance(rec, dict) and rec.get("sealed"):
                    out.append(rec)
    return out

