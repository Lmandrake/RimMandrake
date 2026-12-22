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
import failure_class as FC    # noqa: E402
import probe_result as PR     # noqa: E402
import role_launch as RL      # noqa: E402
import time_budget            # noqa: E402
import control_settings as CS  # noqa: E402
import refusal_grounds as RG  # noqa: E402  a NO stands on the bar's words or a player's harm

LOOK_KINDS = ("blind_round", "code_fix", "live_game", "repaired_check", "art", "walk_brief")
PICTURE_KINDS = ("live_game", "art")
VERDICT_CLASSES = ("TO HIS EYE", "PASS", "REFUSE", "COULD NOT LOOK", "LATER STAGE", "BAR FLAWED", "POLISH")
NON_REFUSAL_BUCKETS = ("could_not_look", "later_stage", "bar_flawed")
_VERDICT_ALIASES = {
    "TO_HIS_EYE": "TO HIS EYE",
    "COULD_NOT_LOOK": "COULD NOT LOOK",
    "LATER_STAGE": "LATER STAGE",
    "BAR_FLAWED": "BAR FLAWED",
}
FAULT_CLASSES = (
    "crash",
    "wrong value",
    "wrong place",
    "overlap",
    "cannot be read",
    "missing",
    "extra",
    "wrong after save and load",
    "other",
)
# The side of a live refusal's fault (design/specs/2026-12-15-scene-telemetry/boundary.md; the user's question of
# 2026-12-15 7:29 AM PST: "the judge can properly assign a testing fault vs mod fault"). A TEST FAULT spends no trial of
# the mod and goes to the instrument's repair (CLAUDE.md §Broken tests are expected).
FAULT_SOURCES = ("MOD FAULT", "TEST FAULT", "CANNOT TELL")
TEST_FAULT_KINDS = ("staging", "instrument", "harness", "timing")
TEST_TABLE_ROOM_FIELDS = ("id", "bar", "command", "reads", "file", "kind", "stage")
REQUEST_ALLOWED_FIELDS = frozenset({
    "mod", "kind", "sha", "game", "scene", "card", "paths", "repaired_check", "readings",
})
# Environment variables belonging to a builder run are stripped before launching a judge unit.
BUILDER_ENV_PREFIXES = (
    "RM_DETACHED_", "RM_ROLE_", "RM_WORK_BUNDLE", "RM_MODLEDGER_",
    "RM_HOST_GUARD_", "CLAUDE_CODE_", "RIMFLOW_", "RM_BUILDER_",
)
SAFE_ENV_KEYS = ("PATH", "HOME", "LANG", "LC_ALL", "TERM", "USER", "TZ", "TMPDIR")
FORBIDDEN_JUDGE_TOOLS = ("session_search", "search_sessions", "mcp__session_search", "mcp__claude_sessions__search")
# Files/folders under design/concepts/<Mod>/ that MUST NEVER enter a judge room.
FORBIDDEN_MOD_PATHS = (
    "version/polish.md",
    "version/blind_challenge/",
    "version/passes/",
    "version/scene_runs.jsonl",
    "version/gaps_sorted.md",
    "version/evidence/fault_",
    "ledger/",
    "journal.md",
)
# Limits on look packet size and refusing-judge context (RIMMANDRAKE_BOUND_JUDGE_LOOK_PACKET_AND_ESCAPE_AT_500K).
# Danger & evidence: WreckedMachines blind look 2026-12-07T00:53Z listed 4,943 room files twice (834 KB, ~210k tokens
# on turn 1, 6.4M weighted tokens), and resuming the same judge session once per refusal swelled context further.
FOLD_FILES_LIMIT = 80
PACKET_MAX_CHARS = 120_000
BUILD_FAULTS = ("WRONG_BUILD", "NOT_LOADED", "FOREIGN_COPY")     # loaded_build verdicts that a deploy and a reload cure
SEALED_REL = os.path.join("version", "judge_looks", "verdicts.jsonl")
GENERIC_TARGETS = frozenset({"", "none", "n/a", "na", "any", "general", "all", "unknown", "unspecified"})
NON_JUDGE_ACTORS = frozenset({"program", "fixer", "builder"})


class Refused(Exception):
    """A look or prepare request was refused with a concrete reason and path to pass."""


class RouteWait(Refused):
    """The work router gave the judge no route for a cause that ends by itself (no host with room on its account, a
    hold, a ./pipe stop, a held game): the caller waits and owes no repair (WreckedMachines' blind look, 2026-12-09)."""


class MalformedStop(RouteWait):
    """A look refused because its judge answered malformed twice and the Conductor has not lifted the stop
    (judge_malformed_stop.py). A wait: it spends no trial of the mod, and its text carries the one REPAIR line."""


class WrongBuild(Refused):
    """The game does not play the build under judgement: its deployed files differ from the judged commit's, a file
    changed at or after the game start, or a DLL it loaded is not in the committed file. A deploy and one reload of the
    game cure it, so a live look reads it apart from a Refused that no reload cures (a wrong game, a wrong mod list).
    Danger: seven judge loops (12.3 million weighted tokens, a week to 2026-12-14) ended as real_stop on "the loaded code
    is not in the committed file" after their fixers published a repair and did not load it
    (design/RimMandrake/waste_scan_2026-12-14.md §4)."""


class HarnessFault(Refused):
    """A fault of the harness, never of the mod: the judge's verdict stayed malformed after its one re-ask. The judge
    loop ends with cause `wait` and a `harness_fault` line, which spends no trial of the mod (look_retriable)."""


# a router answer that never ends by itself: a fault of form in the request, never a wait (work_router._route_offer)
ROUTER_FAULT = re.compile(r"^(?:refused:|unknown model |blind boundary|pinned game \S+ runs on )|order is unreadable")


class SiteBreach(Refused):
    """A live look refused as SITE before any judge is started: the quiet reading found an interferer that the scene's
    contract does not declare (site_watch.py; RIMMANDRAKE_FIND_HOW_A_DORMANT_MECHANOID_CLUSTER_PASSED). No trial is spent:
    the site, not the mod, is at fault."""


class CouldNotLook(Exception):
    """An input, capture, or build reading could not be made: COULD NOT LOOK, never PASS or REFUSE."""


class LoopStop(Refused):
    def __init__(self, cause, reason):
        super().__init__(reason)
        self.cause = cause


class OpenBlindExit(Refused):
    """A blind cycle look reached its seal with the blind stage exit still open.
    Subclasses Refused so standalone callers (calibration, direct verify_cycle_evidence) still see Refused
    starting with 'blind stage exit is open:', while run_cycle / run_look can hand the unmet items back to the
    same judge loop instead of stopping as real_stop."""

    def __init__(self, message, *, exit_read=None, unmet_lane1=(), unmet_reruns=(),
                 open_problems=(), lane_one=(), receipt=None):
        super().__init__(message)
        self.exit_read = exit_read or {}
        self.why = list((exit_read or {}).get("why") or ())
        self.unmet_lane1 = list(unmet_lane1)
        self.unmet_reruns = list(unmet_reruns)
        self.open_problems = list(open_problems)
        self.lane_one = list(lane_one)
        self.receipt = receipt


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


def _check_not_link_in_tree(entries, rel):
    for mode, p in entries:
        if p == rel and mode == "120000":
            raise Refused("link refused in judged commit: %s (a room takes copies only, never links)" % rel)


def _check_safe_rel(rel):
    norm = os.path.normpath(str(rel).replace("\\", "/"))
    if norm.startswith("..") or os.path.isabs(norm) or norm == ".git" or norm.startswith(".git/"):
        raise Refused("path outside allowed room root refused: %s" % rel)
    return norm.replace("\\", "/")


def _write_room_file(room, rel, data):
    rel = _check_safe_rel(rel)
    dst = os.path.join(room, rel)
    real_room = os.path.realpath(room)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    # Refuse if any parent component inside room is a symlink escaping room.
    real_parent = os.path.realpath(os.path.dirname(dst))
    if not (real_parent == real_room or real_parent.startswith(real_room + os.sep)):
        raise Refused("symlink escape inside room refused: %s" % rel)
    with open(dst, "wb") as fh:
        fh.write(data if isinstance(data, bytes) else str(data).encode("utf-8"))
    return dst


def copy_evidence_no_links(src_files, allowed_roots, room, subdir="evidence"):
    """Copy local evidence files into room/<subdir>/, refusing any symlink or any path whose realpath lies outside
    `allowed_roots`. -> [room-relative paths copied]."""
    roots = [os.path.realpath(r) for r in (allowed_roots or ())]
    copied = []
    for src in src_files or ():
        s = str(src)
        if os.path.islink(s):
            raise Refused("symlink refused in evidence: %s (a room takes copies only, never links)" % s)
        # Also refuse if any intermediate component below an allowed root is a symlink.
        real = os.path.realpath(s)
        if roots and not any(real == r or real.startswith(r + os.sep) for r in roots):
            raise Refused("path resolves outside allowed list: %s -> %s" % (s, real))
        if not os.path.isfile(s):
            raise CouldNotLook("evidence file missing or unreadable: %s" % s)
        # Check parent components from allowed root down to file for symlinks
        for r in roots:
            if os.path.abspath(s).startswith(r + os.sep):
                cur = os.path.abspath(s)
                while cur != r and len(cur) > len(r):
                    if os.path.islink(cur):
                        raise Refused("symlink in path component refused: %s" % cur)
                    cur = os.path.dirname(cur)
        rel = os.path.join(subdir, os.path.basename(s)).replace("\\", "/")
        with open(s, "rb") as fh:
            _write_room_file(room, rel, fh.read())
        copied.append(rel)
    return copied


def empty_room(room):
    """Empty a judge's room between two looks without removing the room folder itself."""
    os.makedirs(room, exist_ok=True)
    for name in os.listdir(room):
        if name == ".claude":
            continue
        p = os.path.join(room, name)
        if os.path.islink(p) or os.path.isfile(p):
            os.unlink(p)
        elif os.path.isdir(p):
            shutil.rmtree(p)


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


def _scope_read_paths(tt, scope):
    """-> sorted list of repo-relative paths declared by checks in `scope` (`reads` and `file`)."""
    cut = _cut_test_table(tt, scope)["tests"]
    out = set()
    for spec in cut.values():
        for p in spec.get("reads") or ():
            if isinstance(p, str) and p:
                out.add(p.split("::", 1)[0].strip().lstrip("./"))
        if isinstance(spec.get("file"), str) and spec["file"]:
            out.add(spec["file"].strip().lstrip("./"))
    return sorted(out)


SOURCE_TEXT_SUFFIXES = (".py", ".cs", ".xml", ".csproj", ".props", ".targets", ".json", ".dll", ".srchash")
"""The kinds of file under src/ that a check runs, imports, builds against or reads as code and defs: Python, C#
and its build files, defs, data, and the committed mod assemblies with their source hashes (a C# selftest loads the
mod's DLL). Art and sound stay out (2.3 GB of pictures at 2026-12-11), and so do notes (.md, .txt, .jsonl)."""
SOURCE_TREE_FORBIDDEN_PARTS = ("polish.md", "blind_challenge", "fault_", "/passes/", "scene_runs", "gaps_sorted",
                               "ledger/", "journal.md")
SUPPORT_NOTE = ("Support files (code, defs, data and assemblies under src/ that files does not list) are in the room "
                "so that the checks run: judge only the listed files against the bars.")


def copy_source_text(root, commit, room):
    """Copy the code and defs under src/ at `commit` into `room`: the SUPPORT tree (SOURCE_TEXT_SUFFIXES; regular
    files only, never a link; no path with a part of SOURCE_TREE_FORBIDDEN_PARTS). A file already in the room is left
    as it is. -> the sorted paths added.
    Danger guarded: a check reads more of src/ than its table row declares (the modules it imports, a module it
    loads by path, the defs of other mods), so in a room with only the declared reads it stops before it decides,
    and the look ends COULD NOT LOOK after the judge's whole run. Evidence: DirectSun 2026-12-11, look
    rm-card-look-directsun-1-4516a78b51a4, 22 bars after 1 h 46 min ('No module named rmpaths', 'no BiomeDef found
    under src/', a missing src/RimMandrake/contracts/jsonl.py, defs of other mods 'not under src/')."""
    import io
    import tarfile
    listed = git_ls_tree(root, commit, "src")
    if _is_blind(listed):
        raise CouldNotLook(listed.cause)
    # git archive refuses a pattern that matches no file, so only the kinds that the tree holds are asked for
    kinds = [suffix for suffix in SOURCE_TEXT_SUFFIXES if any(path.endswith(suffix) for _, path in listed)]
    if not kinds:
        return []
    raw = _git(root, "archive", "--format=tar", commit, "--", *[":(glob)src/**/*" + suffix for suffix in kinds])
    if _is_blind(raw):
        raise CouldNotLook(raw.cause)
    added = []
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as tar:
        for member in tar:
            rel = member.name
            if (not member.isfile() or not rel.endswith(SOURCE_TEXT_SUFFIXES)
                    or any(part in rel for part in SOURCE_TREE_FORBIDDEN_PARTS)
                    or os.path.lexists(os.path.join(room, rel))):
                continue
            _write_room_file(room, rel, tar.extractfile(member).read())
            added.append(rel)
    return sorted(added)


def _is_forbidden_mod_path(mod, rel):
    prefix = "design/concepts/%s/" % mod
    if not rel.startswith(prefix):
        return False
    sub = rel[len(prefix):]
    return any(sub == f or sub.startswith(f) for f in FORBIDDEN_MOD_PATHS)


def _copy_from_commit(root, commit, rel, room, tree_entries=None):
    rel = _check_safe_rel(rel)
    if tree_entries is not None:
        _check_not_link_in_tree(tree_entries, rel)
    else:
        ent = git_ls_tree(root, commit, rel)
        if _is_blind(ent):
            raise CouldNotLook(ent.cause)
        _check_not_link_in_tree(ent, rel)
    data = git_show_bytes(root, commit, rel)
    if _is_blind(data):
        raise CouldNotLook(data.cause)
    return _write_room_file(room, rel, data)


def build_room(root, commit, mod, kind, room, scope, test_table=None, bars=None, evidence_files=(),
               evidence_roots=(), extra_allowed=(), lane=None, kernels=(), settings=(), support_tree=True):
    """Build a judge's room at `room` holding ONLY the allowed list at `commit`, with no git history, no polish.md,
    no earlier blind cycle, no fault_*.patch, no ledger or PROGRESS notes.
    "files" is the JUDGED list. With a test table the room also holds the SUPPORT tree (copy_source_text), so that a
    check of the scope can run in the room; it is listed under "support" and never under "files".
    For blind_round lane='lane1': holds ONLY locked bars, logic kernels, and shipped settings, and no support tree.
    -> {"room", "commit", "kind", "lane", "files": [room-rel paths], "support": [room-rel paths]}."""
    if kind not in LOOK_KINDS:
        raise Refused("unknown look kind %r (%s)" % (kind, ", ".join(LOOK_KINDS)))
    empty_room(room)
    files = []

    # 1. Locked bars of the scope (always in room)
    if bars is not None:
        _write_room_file(room, "scope_bars.json", json.dumps(bars, indent=1, sort_keys=True) + "\n")
        files.append("scope_bars.json")
    else:
        bars_rel = "design/concepts/%s/version/bars.md" % mod
        ent = git_ls_tree(root, commit, bars_rel)
        if not _is_blind(ent) and ent:
            _copy_from_commit(root, commit, bars_rel, room, ent)
            files.append(bars_rel)

    # Lane 1 of blind_round: strictly locked bars, logic kernels, and shipped settings — nothing else of judged tree.
    if kind == "blind_round" and lane == "lane1":
        for rel in sorted(set(list(kernels or ()) + list(settings or ()))):
            if _is_forbidden_mod_path(mod, rel):
                raise Refused("forbidden file requested for lane 1 room: %s" % rel)
            _copy_from_commit(root, commit, rel, room)
            files.append(rel)
        return {"room": room, "commit": commit, "kind": kind, "lane": "lane1", "files": sorted(set(files)),
                "support": []}

    # 2. Mod source folder at commit (copies only, links refused); a mod built inside other mods' folders: its own
    # code there (code_home.json; item RIMMANDRAKE_READ_MOD_CODE_HOME_DIRECTSUN_HAS_NO_FOLDER)
    mod_entries = _mod_source_entries(root, commit, mod)
    for mode, rel in mod_entries:
        if mode == "120000":
            raise Refused("link refused in mod source at %s: %s" % (commit[:12], rel))
        _copy_from_commit(root, commit, rel, room, mod_entries)
        files.append(rel)

    # 3. Cut test table (only scope items and allowed fields)
    if test_table is not None:
        cut = _cut_test_table(test_table, scope)
        rel_tt = "design/concepts/%s/version/test_table.json" % mod
        _write_room_file(room, rel_tt, json.dumps(cut, indent=1, sort_keys=True) + "\n")
        files.append(rel_tt)
        # 4. Shared files read by any check of the scope, at the judged commit
        for rel in _scope_read_paths(test_table, scope):
            if _is_forbidden_mod_path(mod, rel) or rel in files:
                continue
            ent = git_ls_tree(root, commit, rel)
            if _is_blind(ent):
                raise CouldNotLook(ent.cause)
            if ent:
                for mode, p in ent:
                    if mode == "120000":
                        raise Refused("link refused in shared read path: %s" % p)
                    _copy_from_commit(root, commit, p, room, ent)
                    files.append(p)

    # 5. Any explicit allowed files (e.g. code_fix paths, boundary pages), refusing forbidden mod paths
    for rel in extra_allowed or ():
        rel = _check_safe_rel(rel)
        if _is_forbidden_mod_path(mod, rel):
            raise Refused("forbidden work-reasoning path refused for room: %s" % rel)
        if rel not in files:
            _copy_from_commit(root, commit, rel, room)
            files.append(rel)

    # His earlier answer and pictures are references for the next version's visual judge.
    if kind in ("live_game", "art", "walk_brief"):
        import to_his_eye as E
        reference = "design/concepts/%s/%s" % (mod, E.REFERENCE_FILE)
        entries = git_ls_tree(root, commit, reference)
        if not _is_blind(entries) and entries:
            _copy_from_commit(root, commit, reference, room, entries)
            files.append(reference)
            pairs = []
            data = git_show_bytes(root, commit, reference)
            if not _is_blind(data):
                pairs = [json.loads(line) for line in data.decode().splitlines() if line.strip()]
            for pair in pairs:
                for picture in pair.get("pictures") or []:
                    if os.path.isabs(picture) or ".." in picture.split("/") or picture in files:
                        continue
                    pic_entries = git_ls_tree(root, commit, picture)
                    if not _is_blind(pic_entries) and any(p == picture for _, p in pic_entries):
                        _copy_from_commit(root, commit, picture, room, pic_entries)
                        files.append(picture)

    # 6. Evidence files copied (links and realpaths outside allowed_roots refused)
    if evidence_files:
        copied = copy_evidence_no_links(evidence_files, evidence_roots, room, subdir="evidence")
        files.extend(copied)

    # 7. The support tree, last: every judged file is in the room by now, so none of them is counted as support
    support = copy_source_text(root, commit, room) if support_tree and test_table is not None else []

    return {"room": room, "commit": commit, "kind": kind, "lane": lane, "files": sorted(set(files)),
            "support": support}


def _mod_source_entries(root, commit, mod):
    """-> [(mode, rel)] of the mod's own source at the commit: src/RimMandrake/<Mod>, or the paths its code_home.json
    names (rerun_relation.mod_scopes). Raises CouldNotLook when git cannot list one."""
    import rerun_relation as RR
    out = []
    for prefix in RR.mod_scopes(mod, root):
        ent = git_ls_tree(root, commit, prefix)
        if _is_blind(ent):
            raise CouldNotLook(ent.cause)
        out.extend(e for e in ent if e not in out)
    return out


def expand_after_lane_one(root, commit, mod, room, scope, test_table=None, lane1_committed=False, extra_allowed=()):
    """Copy the rest of the allowed list, and with a test table the support tree, into a blind_round lane-1 room ONLY
    after lane 1's own tests are committed. -> the sorted JUDGED paths added (a support file is never among them)."""
    if not lane1_committed:
        raise Refused("cannot copy full allowed list into lane 1 room before lane 1's tests are committed")
    added = []
    mod_entries = _mod_source_entries(root, commit, mod)
    for mode, rel in mod_entries:
        if mode == "120000":
            raise Refused("link refused in mod source at %s: %s" % (commit[:12], rel))
        if not os.path.exists(os.path.join(room, rel)):
            _copy_from_commit(root, commit, rel, room, mod_entries)
            added.append(rel)
    if test_table is not None:
        cut = _cut_test_table(test_table, scope)
        rel_tt = "design/concepts/%s/version/test_table.json" % mod
        _write_room_file(room, rel_tt, json.dumps(cut, indent=1, sort_keys=True) + "\n")
        added.append(rel_tt)
        for rel in _scope_read_paths(test_table, scope):
            if _is_forbidden_mod_path(mod, rel) or os.path.exists(os.path.join(room, rel)):
                continue
            ent = git_ls_tree(root, commit, rel)
            if _is_blind(ent):
                raise CouldNotLook(ent.cause)
            for mode, p in ent:
                if mode == "120000":
                    raise Refused("link refused in shared read path: %s" % p)
                _copy_from_commit(root, commit, p, room, ent)
                added.append(p)
    for rel in extra_allowed or ():
        rel = _check_safe_rel(rel)
        if _is_forbidden_mod_path(mod, rel):
            raise Refused("forbidden path refused: %s" % rel)
        if not os.path.exists(os.path.join(room, rel)):
            _copy_from_commit(root, commit, rel, room)
            added.append(rel)
    if test_table is not None:
        copy_source_text(root, commit, room)
    return sorted(set(added))


# ------------------------------------------------------------------ scope & delta & packet (pure)
def compute_scope(line_items, round_scope=None, last_passes=None, walk_passes=None, touched=None,
                  kind="blind_round", current_build=None, mod_list_hash=None, scene_input=None):
    """-> {"owed": [ids], "skipped": [ids], "why": {id: why}}.
    A line item is owed a look iff:
    - it is new or changed in the version (`round_scope` contains it, or `round_scope` is None for a first version), OR
    - it has no earlier pass (neither in `last_passes` nor in `walk_passes`), OR
    - `touched(item, earlier_pass)` is not False (True or unreadable).
    For picture/live looks, build and mod-list stamps are provenance only. Changed scene inputs or a recorded
    contrary reading / named change with its reason set a pass aside.
    A bar that his walk of the last version passed and that is NOT in round_scope and NOT touched is in NO scope.
    A blind_round look owes only the bars of round_scope: the version's one round challenges the checks of the bars that
    are new or changed, and a change in code alone leaves a bar out (ExplosiveKnockback 0.3.0, 2026-12-06: 63 bars
    outside its round read touched and the look judged all 72)."""
    last_passes = last_passes or {}
    walk_passes = walk_passes or {}
    out = {"owed": [], "skipped": [], "why": {}}
    for item in line_items or ():
        in_round = (round_scope is None) or (item in round_scope)
        if kind == "blind_round" and not in_round:
            out["skipped"].append(item)
            out["why"][item] = "not new or changed in this version: the version's one blind round leaves it out"
            continue
        wpass = walk_passes.get(item)
        lpass = last_passes.get(item)
        walk_why = None
        if not in_round and isinstance(wpass, dict) and wpass.get("verdict") == "PASS":
            t = touched(item, wpass) if touched else False
            if t is False:
                out["skipped"].append(item)
                out["why"][item] = "his walk of the last version passed it and nothing touched it"
                continue
            walk_why = "touched since his walk pass" if t is True else "relation since walk pass unreadable"
            # Fall through to check last_passes: a bar touched since the prior version may already have
            # passed a look in this version and remain untouched since that look.
        if isinstance(lpass, dict) and lpass.get("verdict") == "PASS":
            if kind in PICTURE_KINDS:
                if picture_look_valid(lpass, current_build, mod_list_hash, scene_input=scene_input):
                    out["skipped"].append(item)
                    out["why"][item] = "earlier picture look passed; no evidence sets it aside"
                else:
                    out["owed"].append(item)
                    out["why"][item] = "the picture look does not cover this scene contract, staging or bar words"
                continue
            t = touched(item, lpass) if touched else None
            if t is False:
                out["skipped"].append(item)
                out["why"][item] = "earlier look passed and nothing it reads changed"
                continue
            out["owed"].append(item)
            out["why"][item] = "touched since earlier look" if t is True else "relation unreadable"
            continue
        out["owed"].append(item)
        out["why"][item] = walk_why or "new or changed in this version with no passing look"
    return out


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


def card_looks_complete(owed_items, sealed_verdicts, commit, touched=None, current_build=None,
                        kind="blind_round", mod_list_hash=None):
    """-> (True, []) when EVERY owed line item has a valid sealed PASS/POLISH look of `kind` on `commit` (or untouched
    since it; picture passes stand until contrary evidence sets them aside; for non-live cards, a bar handed off in `later_stage` as owed
    work for that later stage never holds this card back), else (False, missing_list)."""
    missing = []
    by_item = {}
    for v in sealed_verdicts or ():
        if not isinstance(v, dict) or v.get("void") or not v.get("sealed") or v.get("phase_only") or v.get("kind") == "phase_observation":
            continue
        if kind and v.get("kind") and v.get("kind") != kind:
            continue
        for refusal in v.get("refusals") or ():
            item = refusal.get("clause") if isinstance(refusal, dict) else str(refusal)
            if item:
                by_item[item] = []
        vword = normalize_verdict_word(v.get("verdict"))
        settled = set()
        if vword in ("PASS", "POLISH"):
            passed_rows = v.get("passed") or ()
            # A look settles only the bars it names in passed: a bare PASS settles none (census gap 1).
            for p in passed_rows:
                cid = p.get("clause") if isinstance(p, dict) else str(p)
                if cid:
                    settled.add(cid)
        if kind not in PICTURE_KINDS:
            later_rows = v.get("later_stage") or ()
            if later_rows:
                for row in later_rows:
                    cid = row.get("clause") if isinstance(row, dict) else str(row)
                    if cid:
                        settled.add(cid)
            elif vword == "LATER STAGE":
                settled.update(v.get("scope") or ())
        for item in settled:
            by_item.setdefault(item, []).append(v)
    for item in owed_items or ():
        ok = False
        for v in by_item.get(item, ()):
            if kind in PICTURE_KINDS:
                if picture_look_valid(v, current_build, mod_list_hash):
                    ok = True
                    break
            else:
                if v.get("commit") == commit:
                    ok = True
                    break
                if touched and touched(item, v) is False:
                    ok = True
                    break
        if not ok:
            missing.append(item)
    return (not missing), missing


def validate_request(req, computed_scope):
    """Refuse any request with free text / disallowed fields (naming the field), or a scope smaller/larger than the
    computed owed scope (printing the owed scope)."""
    if not isinstance(req, dict):
        raise Refused("look request must be a mapping")
    extra = sorted(k for k in req if k not in REQUEST_ALLOWED_FIELDS and k not in ("scope", "line_items"))
    if extra:
        raise Refused("disallowed free-text/extra field(s) in look request: %s (the program builds the packet from "
                      "allowed fields only)" % ", ".join(extra))
    for k in ("scope", "line_items"):
        if k in req and req[k] is not None:
            asked = sorted(req[k])
            owed = sorted(computed_scope)
            if asked != owed:
                raise Refused("request scope %s does not match computed owed scope %s (owed: %s)" % (
                    asked, owed, ", ".join(owed) or "none"))
    if req.get("kind") not in LOOK_KINDS:
        raise Refused("unknown look kind %r (%s)" % (req.get("kind"), ", ".join(LOOK_KINDS)))
    if not (isinstance(req.get("sha"), str) and re.match(r"^[0-9a-f]{7,40}$", req["sha"])):
        raise Refused("look request requires a git commit sha")
    return True


def fold_room_files(files, max_entries=None, *, mod=None, existing_counts=None):
    """Fold a large room file list into <= `max_entries` files and trailing-slash directories.
    Keeps `scope_bars.json`, `evidence/*`, `*/version/test_table.json` and `*/version/bars.md` individual so live
    captures and bar/table paths always stay explicit. Folds foreign folders before the judged mod's own folders
    (and ancestors of the mod's folder last), deepest and largest first.
    -> (entries, folded_counts) where folded_counts maps each folded 'dir/' to its total file count."""
    limit = FOLD_FILES_LIMIT if max_entries is None else int(max_entries)
    prev_counts = dict(existing_counts or {})
    uniq = sorted(set(files or ()))
    if len(uniq) <= limit and not prev_counts:
        return uniq, {}
    entries = {p: int(prev_counts.get(p, 1)) for p in uniq}
    own_prefix = ("src/RimMandrake/%s/" % mod) if mod else None

    def is_pinned(p):
        return (p == "scope_bars.json" or p.startswith("evidence/")
                or p.endswith("/version/test_table.json") or p.endswith("/version/bars.md"))

    def parent_dir(p):
        s = p.rstrip("/")
        return (s.rsplit("/", 1)[0] + "/") if "/" in s else ""

    def depth(d):
        return d.rstrip("/").count("/") + 1

    pinned_anc = set()
    for p in entries:
        if is_pinned(p):
            cur = parent_dir(p)
            while cur:
                pinned_anc.add(cur)
                cur = parent_dir(cur)

    def tier(d):
        if not own_prefix:
            return 0
        if own_prefix.startswith(d) and d != own_prefix:
            return 2
        if d.startswith(own_prefix):
            return 1
        return 0

    while len(entries) > limit:
        anc = defaultdict(list)
        for p in entries:
            if is_pinned(p):
                continue
            cur = parent_dir(p)
            while cur:
                if cur not in pinned_anc:
                    anc[cur].append(p)
                cur = parent_dir(cur)
        cands = [(d, ps) for d, ps in anc.items() if len(ps) >= 2]
        if not cands:
            break
        cands.sort(key=lambda item: (tier(item[0]), -depth(item[0]), -len(item[1]), item[0]))
        best_dir, best_ps = cands[0]
        total = sum(entries.pop(p) for p in best_ps)
        entries[best_dir] = total

    folded_counts = {p: c for p, c in sorted(entries.items()) if p.endswith("/")}
    return sorted(entries), folded_counts


CUT_MIN_CHARS = 400     # a field shorter than its reference stub is never cut
CUT_NOTE = ("Each field named in cut_by_reference was too long for this packet. Its whole text is in the room file "
            "named there, and the packet holds a short reference in its place. Read that file before you judge.")


def _cut_fields(packet):
    """-> [(tier, chars, label, get, put)] for each field that the cut rule may move to a room file. Tier 1 is the
    evidence of the look: each state read's data, and the repaired check's readings. Tier 2 is the context of the checks:
    eye_checks and round_checks. Nothing else is listed: the bars, the scope, the criterion hashes, the look id, the
    commit and the role file are the judge's claim and its instructions, and are never cut."""
    out = []

    def add(tier, label, holder, key):
        value = holder.get(key) if isinstance(holder, dict) else None
        if value is None or (isinstance(value, dict) and set(value) == {"by_reference", "chars"}):
            return
        chars = len(json.dumps(value, ensure_ascii=False))
        if chars >= CUT_MIN_CHARS:
            out.append((tier, chars, label, holder, key))

    evidence = packet.get("evidence")
    if isinstance(evidence, dict):
        for i, row in enumerate(evidence.get("state_reads") or ()):
            add(1, "evidence.state_reads[%d].%s" % (i, row.get("name") if isinstance(row, dict) else i), row, "data")
        for i, row in enumerate(evidence.get("investigation") or ()):
            add(1, "evidence.investigation[%d]" % i, row, "data")
        add(1, "evidence.repair_readings", evidence, "repair_readings")
        add(1, "evidence.blind_repairs", evidence, "blind_repairs")
    add(2, "eye_checks", packet, "eye_checks")
    add(2, "round_checks", packet, "round_checks")
    return out


def cut_by_reference(packet, room, excess):
    """The cut rule of a look packet that is over the size guard (after its files are folded): move whole fields to files
    of the judge's room, and leave a short reference in the packet, until `excess` characters are saved or no field is
    left to move. Order: the evidence of the look first (tier 1), then the context of the checks (tier 2); the largest
    field first within a tier. The bars, the scope, the criterion hashes and the commit are never cut. -> the list of
    {"field", "file", "chars"} moved. Danger: a look whose evidence (a state read of every thing in a capture rect) or
    check context is long ended the whole judge loop on "look prompt is N characters, over the size guard", four loops
    and 3.6 million weighted tokens in the week to 2026-12-14."""
    if not room or not os.path.isdir(room):
        return []
    evidence = packet.get("evidence")
    if isinstance(evidence, dict):       # the caller's evidence is read again later: the cut changes the packet's copy only
        evidence = dict(evidence)
        if isinstance(evidence.get("state_reads"), list):
            evidence["state_reads"] = [dict(r) if isinstance(r, dict) else r for r in evidence["state_reads"]]
        if isinstance(evidence.get("investigation"), list):
            evidence["investigation"] = [dict(r) for r in evidence["investigation"]]
        packet["evidence"] = evidence
    moved = list(packet.get("cut_by_reference") or ())
    saved = 0
    for tier, chars, label, holder, key in sorted(_cut_fields(packet), key=lambda f: (f[0], -f[1], f[2])):
        if saved >= excess:
            break
        rel = "cut/%s.json" % re.sub(r"[^A-Za-z0-9_.-]+", "_", label).strip("_")
        data = json.dumps(holder[key], ensure_ascii=False, indent=1)
        _write_room_file(room, rel, data)
        stub = {"by_reference": rel, "chars": chars}
        holder[key] = stub
        saved += chars - len(json.dumps(stub))
        moved.append({"field": label, "file": rel, "chars": chars})
    if moved:
        packet["cut_by_reference"] = moved
        packet["cut_note"] = CUT_NOTE
    return moved


def bound_packet(packet, *, max_chars=None, max_files=None, mod=None, room=None):
    """Fold `packet['files']` when large, move long fields by reference when a `room` is given (cut_by_reference), and
    enforce the look packet size guard.
    Raises CouldNotLook if the serialized packet still exceeds `max_chars`."""
    cap = PACKET_MAX_CHARS if max_chars is None else int(max_chars)
    file_limit = FOLD_FILES_LIMIT if max_files is None else int(max_files)
    mod_name = mod or packet.get("mod")
    raw_files = list(packet.get("files") or ())
    folded_counts = dict(packet.get("files_folded") or {})
    if len(raw_files) > file_limit:
        entries, folded_counts = fold_room_files(raw_files, max_entries=file_limit, mod=mod_name,
                                                 existing_counts=folded_counts)
        packet["files"] = entries
        if folded_counts:
            packet["files_folded"] = folded_counts
    size = len(json.dumps(packet, ensure_ascii=False))
    if size > cap and len(packet.get("files") or ()) > 1:
        entries, folded_counts = fold_room_files(packet["files"], max_entries=1, mod=mod_name,
                                                 existing_counts=packet.get("files_folded"))
        packet["files"] = entries
        if folded_counts:
            packet["files_folded"] = folded_counts
        size = len(json.dumps(packet, ensure_ascii=False))
    if size > cap and room:
        cut_by_reference(packet, room, size - cap)
        size = len(json.dumps(packet, ensure_ascii=False))
    if size > cap:
        largest = max(packet, key=lambda k: len(json.dumps(packet[k], ensure_ascii=False)))
        raise CouldNotLook("look packet is %d characters, over the size guard of %d (largest field: %s)"
                           % (size, cap, largest))
    return packet


def fit_prompt(packet, render, room, *, mod=None, cap=None):
    """-> the prompt text of a look, measured before any judge starts and cut to the size guard by a named rule: fold the
    room's file list to one entry, then move whole long fields to room files by reference (cut_by_reference: evidence
    first, then the checks' context; never the bars, the scope or the criterion hashes). `render()` gives the prompt of the
    packet as it stands. Raises CouldNotLook only when the prompt is over the guard with nothing left to cut."""
    cap = PACKET_MAX_CHARS if cap is None else int(cap)
    prompt = render()
    if len(prompt) > cap and len(packet.get("files") or ()) > 1:
        entries, folded_counts = fold_room_files(packet["files"], max_entries=1, mod=mod,
                                                 existing_counts=packet.get("files_folded"))
        packet["files"] = entries
        if folded_counts:
            packet["files_folded"] = folded_counts
        prompt = render()
    if len(prompt) > cap and cut_by_reference(packet, room, len(prompt) - cap):
        prompt = render()
    if len(prompt) > cap:
        raise CouldNotLook("look prompt is %d characters, over the size guard of %d" % (len(prompt), cap))
    return prompt


def build_packet(req, computed_scope, role_file, bars, evidence, room_manifest, look_id, room=None):
    """Build the judge's packet strictly from fixed allowed inputs — ZERO words from the builder."""
    validate_request(req, computed_scope)
    pkt = {
        "look_id": look_id,
        "mod": req["mod"],
        "kind": req["kind"],
        **{k: req[k] for k in ("game", "scene") if req.get(k)},
        "commit": req["sha"],
        "role_file": role_file,
        "scope": list(computed_scope),
        "bars": bars,
        "evidence": evidence,
        "room": room_manifest["room"],
        "files": list(room_manifest["files"]),
        **({"support_note": SUPPORT_NOTE} if room_manifest.get("support") else {}),
    }
    return bound_packet(pkt, mod=req["mod"], room=room)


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


def prepare_argv(session_id, reading_list, model=None, about="the brief and the bars"):
    """-> argv for launching a prepared judge session: Read tool ONLY, no session-search tools. `about`: its title's
    detail (the mod and kind)."""
    import role_models as RM
    model = model or RM.model("judge")     # the role's model, read from the store at launch
    native = _provider_launch(os.getcwd(), "prepare", model)
    if native:
        return native["argv"]
    return JT.title_args("Judge preparation", about) + [
        "claude", "-p",
        "--model", RL.launch_model(model),
        "--session-id", session_id,
        "--allowedTools", "Read",
        "--disallowedTools", ",".join(FORBIDDEN_JUDGE_TOOLS),
        "--dangerously-skip-permissions",
        "--output-format", "json",
    ] + EF.effort_args(model, _role_effort(model))


def _judge_role_model():
    """-> the judge role's model, read from the control store now (role_models.py)."""
    import role_models as RM
    return RM.model("judge")


def refuse_if_malformed_stopped(mod, kind, *, scene=None, checks=None):
    """A look of a judge kind that the Conductor has not yet lifted a malformed-answer stop for is refused before it spends
    anything: MalformedStop (a wait: no trial of the mod is spent) with the one REPAIR line (judge_malformed_stop.py)."""
    import judge_malformed_stop as JMS
    try:
        found = JMS.open_stops(mod, kind, scene=scene, checks=checks, store=look_store())
    except ValueError as exc:       # a store that cannot be read is never "no stop"
        raise CouldNotLook("the malformed-judge stop file cannot be read: %s" % exc) from exc
    if found:
        raise MalformedStop(JMS.refusal(found[0]))


def _answer_text(res):
    """-> the text of a judge's answer as the judge gave it (the reply's text; else its parsed object, dumped)."""
    text = res.get("result") if isinstance(res, dict) else None
    if isinstance(text, str) and text.strip():
        return text
    return json.dumps((res or {}).get("verdict_obj"), default=str, sort_keys=True) if isinstance(res, dict) else str(res)


def _role_effort(model):
    """-> the judge role's stored effort when the judge runs on the role's own model, else None (the table's level)."""
    import role_models as RM
    return RM.effort_for("judge", model)


def _collect_maker_sessions(maker_session=None, base_env=None):
    """-> deduplicated list of maker session ids from explicit arg and current builder env."""
    env = os.environ if base_env is None else base_env
    out = []
    raw = [maker_session] if isinstance(maker_session, str) else list(maker_session or ())
    for key in ("CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID", "CODEX_SESSION_ID", "CODEX_THREAD_ID",
                "ANTIGRAVITY_CONVERSATION_ID", "RM_BUILDER_SESSION"):
        if env.get(key):
            raw.append(env[key])
    for item in raw:
        s = str(item or "").strip()
        if s and s not in out:
            out.append(s)
    return out


def _local_machine():
    """-> work_router machine name for this host ('Archmagi' or 'SteveDesktop')."""
    import socket
    import work_router as WR

    host = socket.gethostname().strip().lower()
    return WR.STEVE if "steve" in host else WR.ARCH


def look_order(mod, env=None):
    """-> the ordered fix of the run this look runs in when that order covers `mod` (control.gate_order: the run's own
    admitted spec), else None. A control store that cannot be read gives None: the router's own hold and stop reads then
    decide, and refuse on an unreadable store."""
    import control as C
    try:
        c = C.read()
    except Exception:  # noqa: BLE001 - an unreadable store gives no order; the router refuses on its own read
        return None
    try:
        return C.gate_order(c, [mod], env=env)
    except Exception:  # noqa: BLE001 - as above
        return None
    finally:
        c.close()


def route_judge_look(mod, kind, *, model=None, provider=None, effort=None, game=None, machine=None, maker_session=None,
                     work=None, binds=None, snapshot=None, holds=None, stops=None, game_lock=None, router_fn=None,
                     ordered_fix=None, despite=None):
    """Ask the work router for a blind judge route when `router.binds` is on (Step 3).

    With `router.binds` off, returns the unbound default (`model or 'opus'`) without calling the router.
    With `router.binds` on, enforces the blind boundary (never giving the maker's own session), pins, holds and stops.
    The request carries `ordered_fix`, by default the run's own order that covers `mod` (look_order): the router passes
    the mod's control off for it (work_router._passed_by_order). A look inside a run ordered for GimmeSomeSlack read "no
    judge route: GimmeSomeSlack is held: OFF by pipe" while its order stood (2026-12-15,
    RIMMANDRAKE_GIMME_SOME_SLACK_LIVE_CAPTURE_AND_FRESH_JUDGE_OF).
    """
    import work_router as WR

    if not provider and model and not EF.is_known_model(model, "claude"):
        provider = next((p for p in ("codex", "gemini") if EF.is_known_model(model, p)), None)
    if provider:
        import judge_provider as JP
        try:
            provider, chosen_model, chosen_effort = JP.provider_model(model, provider, effort)
        except JP.EvidenceFault as exc:
            raise Refused(str(exc)) from exc
    is_pipeline = (work == "pipeline")
    makers = _collect_maker_sessions(maker_session)
    if binds is None:
        on, why = WR.router_binds_on()
    else:
        on, why = bool(binds), ("on" if binds else "router.binds is off")
    if not on:
        chosen = chosen_model if provider else (model or "opus")
        return {
            "bound": False, "provider": provider or "Claude", "model": chosen,
            "effort": (chosen_effort if provider else (effort or EF.level(chosen))), "machine": machine, "account": None,
            "game": None if is_pipeline else (WR.canonical_game(game) if game else None), "session": None,
            "blind": True, "excluded_sessions": makers, "why": why,
        }
    pins = {}
    if game and not is_pipeline:
        pins["game"] = game
    if machine:
        pins["machine"] = machine
    elif is_pipeline:
        # Pipeline calibrations launch `_judge_process` locally on this host, so route against this host's own
        # pause and account state rather than borrowing room from a peer host.
        pins["machine"] = _local_machine()
    req = {
        "item": f"judge:{mod}:{kind}",
        "kind": "judge",
        "mod": None if is_pipeline else mod,
        "stage": None if is_pipeline else ("blind_challenge" if kind == "blind_round" else ("in_game" if kind in ("live_game", "walk_brief") else None)),
        "needs": "offline" if is_pipeline else ("bridge" if (kind in ("live_game", "walk_brief") or game) else "offline"),
        "blind_judge": True,
        "maker_session": makers,
        "pins": pins,
    }
    if despite:
        req["despite_hold"] = despite
    if not machine and not is_pipeline:
        # The look's evidence (captures, the room, the deployed payload, the game lock, the seal) stays on this host or the
        # game's; the judge process alone may start on the other host when this one is over its load line.
        gh = WR.game_host(WR.canonical_game(game)) if game else None
        req["judge_prefer"] = gh or _local_machine()
    if work:
        req["work"] = work
    order = ordered_fix if ordered_fix is not None else (None if is_pipeline else look_order(mod))
    if order:
        req["ordered_fix"] = order
    if provider:
        req["provider_order"] = [provider]
    if model:
        req["model"] = model
    if effort:
        req["effort"] = effort
    if router_fn is not None:
        route = router_fn(req)
    else:
        route = WR.route_start(req, snapshot=snapshot, binds=True, holds=holds, stops=stops, game_lock=game_lock)
    if not isinstance(route, dict) or not route.get("provider"):
        reason = (route or {}).get("why") if isinstance(route, dict) else "router returned no judge route"
        reason = str(reason or "no open route for judge")
        if isinstance(route, dict) and route.get("why") and not ROUTER_FAULT.search(reason):
            raise RouteWait(reason)
        raise Refused(reason)
    if provider and str(route["provider"]).lower() != provider:
        raise Refused("router changed the explicit judge provider")
    if route.get("session") and route["session"] in makers:
        raise Refused("blind boundary: router returned maker session %s for judge" % route["session"])
    route.setdefault("excluded_sessions", list(makers))
    route["blind"] = True
    return route


def _provider_launch(room, kind, model, *, effort=None, clone=None):
    """A cold provider launch; no unverified cross-harness fork or role-pin reset."""
    import judge_provider as JP
    try:
        provider, actual, level = JP.provider_model(model, effort=effort)
    except JP.EvidenceFault as exc:
        raise Refused(str(exc)) from exc
    if provider == "claude":
        return None
    env = clean_env(room=room, kind=kind)
    env["RM_JUDGE_PROVIDER"] = provider
    argv = [provider, "--model", actual, "--effort", level]
    if clone:
        argv += ["--add-dir", clone]
    return {"argv": argv, "env": env, "cwd": room, "mode": "cold", "provider": provider, "model": actual}


def judge_launch_spec(room, kind, model=None, fork_session_id=None, base_env=None, *, effort=None, maker_sessions=()):
    """-> {"argv", "env", "cwd", "mode"} for launching a judge (fork or cold) with clean env and no session-search."""
    import role_models as RM
    model = model or RM.model("judge")     # the role's model, read from the store at launch
    makers = set(_collect_maker_sessions(maker_sessions, base_env=None)) if maker_sessions else set()
    if fork_session_id and fork_session_id in makers:
        raise Refused("blind boundary: judge cannot fork the maker's own session %s" % fork_session_id)
    native = _provider_launch(room, kind, model, effort=effort)
    if native:
        return native
    argv = [
        "claude", "-p",
        "--model", RL.launch_model(model, base_env),
        "--disallowedTools", ",".join(FORBIDDEN_JUDGE_TOOLS),
        "--dangerously-skip-permissions",
        "--output-format", "json",
    ] + EF.effort_args(model, effort or _role_effort(model)) + JT.title_args("Judge beside the game", "%s, %s" % (os.path.basename(os.path.normpath(room)), kind))
    if fork_session_id:
        argv += ["--resume", fork_session_id, "--fork-session"]
        mode = "fork"
    else:
        mode = "cold"
    return {"argv": argv, "env": clean_env(base_env, room, kind), "cwd": room, "mode": mode}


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


def check_look_transcript_in_room(transcript_path, room, reading_list=(), repo_root=REPO, skip_message_ids=()):
    """Second detector: scan a look's transcript for any Read/tool path outside `room` (ignoring the prepared session's
    own message ids and reading_list). A Write shows the judge nothing, and a file that its Write made is the judge's
    own: a later tool call on that file is no read outside the room (Ignition's lane 1 of 2026-12-02 wrote its probes
    under /tmp). Two more things are the judge's own (Ignition's look of 2026-12-03 15:12Z): the harness's saves of its
    own large tool outputs, under <transcript without .jsonl>/tool-results/, and a regular file that its Bash wrote,
    known by its write time (mtime and ctime) at or after the session's first own message. An older file, another
    session's folder and any directory (a busy folder's time says nothing) stay refused; with no timestamp in the
    transcript, the time rule is off. -> list of offending paths (empty = clean)."""
    real_room = os.path.realpath(room)
    allowed_prep = {os.path.realpath(p if os.path.isabs(p) else os.path.join(repo_root, p))
                    for p in (reading_list or ())}
    skip = set(skip_message_ids or ())
    saved = os.path.realpath(os.path.splitext(transcript_path)[0]) + os.sep + "tool-results" + os.sep
    bad, own, writes, cands, start = [], set(), {}, [], None
    with open(transcript_path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except ValueError:
                continue
            m = o.get("message") if isinstance(o, dict) else None
            if not isinstance(m, dict) or not isinstance(m.get("content"), list):
                continue
            if o.get("type") == "user":
                for b in m["content"]:
                    if isinstance(b, dict) and b.get("type") == "tool_result" and not b.get("is_error"):
                        own.update(writes.pop(b.get("tool_use_id"), ()))
                continue
            if o.get("type") != "assistant" or m.get("id") in skip:
                continue
            if start is None:
                try:
                    start = dt.datetime.fromisoformat(str(o.get("timestamp")).replace("Z", "+00:00")).timestamp()
                except ValueError:
                    pass
            for b in m["content"]:
                if not isinstance(b, dict) or b.get("type") != "tool_use":
                    continue
                inp = b.get("input") if isinstance(b.get("input"), dict) else {}
                for key in ("file_path", "path"):
                    raw = inp.get(key)
                    if not isinstance(raw, str) or not raw.strip():
                        continue
                    cand = raw if os.path.isabs(raw) else os.path.join(real_room, raw)
                    real = os.path.realpath(cand)
                    if b.get("name") == "Write":
                        writes.setdefault(b.get("id"), []).append(real)
                        continue
                    in_room = (real == real_room or real.startswith(real_room + os.sep))
                    if not in_room and real not in allowed_prep and real not in own and not real.startswith(saved):
                        cands.append((raw, real))
    for raw, real in cands:
        try:
            st = os.stat(real)
        except OSError:
            st = None
        made_here = (start is not None and st is not None and stat.S_ISREG(st.st_mode)
                     and st.st_mtime >= start and st.st_ctime >= start)
        if not made_here:
            bad.append(raw)
    return bad


def prepare_session(mod, kind, room, reading_list, runner, model=None, now=None, work_markers=(), repo_root=REPO):
    """Run a prepared judge session with Read-only tools on `reading_list`, verify blindness, and return its record."""
    import role_models as RM
    model = model or RM.model("judge")     # the role's model, read from the store at launch
    sid = str(uuid.uuid4())
    argv = prepare_argv(sid, reading_list, model=model, about="%s %s" % (mod, kind))
    env = clean_env(room=room, kind=kind)
    res = runner(argv=argv, cwd=room, env=env, reading_list=list(reading_list), session_id=sid)
    tp = res.get("transcript")
    if not tp or not os.path.isfile(tp):
        raise CouldNotLook("prepared session %s wrote no transcript" % sid)
    chk = check_prepared_blindness(tp, reading_list, work_markers, repo_root=room)
    if not chk["ok"]:
        raise Refused("prepared session failed blindness check: off_list=%s markers=%s"
                      % (chk["off_list"][:3], chk["marker_hits"][:3]))
    return {
        "session_id": res.get("session_id") or sid,
        "transcript": tp,
        "transcript_sha256": sha256_file(tp),
        "reading_list": list(reading_list),
        "model": model,
        "room": room,
        "mod": mod,
        "kind": kind,
        "last_used_at": time.time() if now is None else now,
        "given_packet": False,
        "verdict_returned": False,
    }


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


def fork_spend(result_dict, model=None):
    """Read a fork's own weighted_v2 spend strictly from result["usage"], NEVER from result["modelUsage"]
    (which adds the prepared session's usage). Uses modelUsage keys only to identify the concrete model name when
    `model` is not a concrete key in MODEL_PRICES. -> int weighted tokens or probe_result.could_not_look."""
    import role_launch as RL
    if not isinstance(result_dict, dict) or not isinstance(result_dict.get("usage"), dict):
        return PR.could_not_look("fork result has no `usage` dict")
    models = sorted((result_dict.get("modelUsage") or {}).keys())
    use_model = model if (model and model in getattr(RL, "MODEL_PRICES", {})) else (models[0] if models else model)
    try:
        tok = RL.run_tokens({"usage": result_dict["usage"]}, model=use_model)
    except Exception as e:      # noqa: BLE001
        return PR.could_not_look("fork spend unpriceable: %s" % e)
    if tok is None:
        return PR.could_not_look("fork spend returned None")
    return int(round(tok))


# ------------------------------------------------------------------ refusal contract & fault keys
def check_fault_key(refusal):
    """-> list of errors on a refusal's fault key: {line_item, target_id, fault_class}."""
    errs = []
    key = refusal.get("key") if isinstance(refusal, dict) else None
    if not isinstance(key, dict):
        return ["missing fault key {line_item, target_id, fault_class}"]
    if not str(key.get("line_item") or "").strip():
        errs.append("key.line_item is missing or empty")
    if not str(key.get("target_id") or "").strip():
        errs.append("key.target_id is missing or empty")
    if key.get("fault_class") not in FAULT_CLASSES:
        errs.append("key.fault_class %r is not one of %s" % (key.get("fault_class"), ", ".join(FAULT_CLASSES)))
    return errs


def look_given(commit, computed_scope, bars, manifest, room, is_live):
    """-> what a verdict is checked against (refusal_contract): the criteria, the room's inputs and the optional ones.
    The program's copy of the criteria (scope_bars.json) is always optional. A look at a live game judges its evidence
    (the captures and state reads under evidence/): every evidence file is owed, and the mod tree and shared pages in its
    room are context a verdict may cite and need not. Coverage over the whole tree stopped two of four live looks of
    Ignition on 2026-12-05 after the judge's whole work (RIMMANDRAKE_FIX_IGNITION_SMOKE_SIX_FAULTS_BEFORE_HIS_SECOND_LOOK)."""
    files = list(manifest["files"])
    support = list(manifest.get("support") or ())   # a verdict may cite a support file; none is ever owed
    optional = ["scope_bars.json"]
    if is_live:
        optional += [f for f in files if not f.startswith("evidence/") and f != "scope_bars.json"]
    return {
        "sha": commit,
        "criteria": {str(i): str(bars.get(i, i) if isinstance(bars, dict) else i) for i in computed_scope},
        "inputs": {f: None for f in files + support},
        "optional": optional + support,
        "support": support,
        "root": room,
    }


_REPO_PATH_RE = re.compile(r"(?<![A-Za-z0-9_./-])((?:src|design|infrastructure|skills)/[A-Za-z0-9_./-]+)")
_MISSING_INPUT_MARKERS = (
    "filenotfounderror",
    "modulenotfounderror",
    "no such file or directory",
    "link_stat",
    "directory.build.props",
    "directory.build.targets",
    "canon_references could not be read",
    "not in the room",
    "missing from the room",
    "absent from the room",
    "cannot run in the room",
)
_LATER_STAGE_MARKERS = (
    "no recorded live run",
    "live scene",
    "live_minimal",
    "owner walk",
    "only kernel and static checks",
    "scene(s) on the proof build",
    "play the raid walk",
    "rerun both live scenes",
    "rerun the two live scenes",
    "run sc_",
)


def normalize_verdict_word(raw):
    s = " ".join(str(raw or "").upper().split())
    return _VERDICT_ALIASES.get(s, s)


def normalize_polish_items(raw_polish):
    """Normalize polish entries into [{"clause"?: str, "file"?: str, "what": str}, ...]."""
    out = []
    if not isinstance(raw_polish, list):
        return out
    for item in raw_polish:
        if isinstance(item, str) and item.strip():
            out.append({"what": " ".join(item.split())})
        elif isinstance(item, dict):
            what = " ".join(str(item.get("what") or item.get("note") or item.get("text") or "").split())
            if not what:
                continue
            rec = {"what": what}
            clause = str(item.get("clause") or item.get("bar") or item.get("line_item") or "").strip()
            if clause:
                rec["clause"] = clause
            fpath = str(item.get("file") or item.get("path") or "").strip()
            if fpath:
                rec["file"] = fpath
            out.append(rec)
    return out


def _extract_missing_paths(rec):
    """-> ordered list of unique repo-relative paths named as missing in a could_not_look or refusal record."""
    found = []
    seen = set()

    def _add(p):
        norm = str(p or "").strip().strip("`'\".,;:()[]").replace("\\", "/").lstrip("./")
        if norm and norm not in seen:
            seen.add(norm)
            found.append(norm)

    if isinstance(rec, dict):
        for p in rec.get("missing") or ():
            if isinstance(p, str) and p.strip():
                _add(p)
        fix = rec.get("smallest_fix") if isinstance(rec.get("smallest_fix"), dict) else {}
        for text in (rec.get("why"), rec.get("observed"), fix.get("what")):
            if isinstance(text, str):
                for m in _REPO_PATH_RE.findall(text):
                    _add(m)
    return found


def _classify_misfiled_refusal(ref, *, bars=None, kind=None, round_checks_map=None):
    """Detect a refusal entry that actually belongs in `could_not_look`, `later_stage`, `bar_flawed`, or `polish`.
    -> (bucket_name, converted_entry) or (None, None) when the entry is a real mod/check refusal."""
    if not isinstance(ref, dict):
        return None, None
    clause = str(ref.get("clause") or (ref.get("key") or {}).get("line_item") or "").strip()
    obs = " ".join(str(ref.get("observed") or "").split())
    fix = ref.get("smallest_fix") if isinstance(ref.get("smallest_fix"), dict) else {}
    fix_what = " ".join(str(fix.get("what") or "").split())
    cost = str(fix.get("cost") or "").strip().lower()
    cver = str(ref.get("criterion_verdict") or "").strip().lower()
    ev = ref.get("evidence") if isinstance(ref.get("evidence"), list) else []
    explicit = normalize_verdict_word(ref.get("class") or ref.get("verdict_class"))

    if explicit == "POLISH":
        item = {"what": obs or fix_what or "polish note"}
        if clause:
            item["clause"] = clause
        return "polish", item
    if explicit == "COULD NOT LOOK":
        return "could_not_look", {"clause": clause, "missing": _extract_missing_paths(ref),
                                  "why": obs or fix_what or "room lacks required input", "evidence": ev}
    if explicit == "LATER STAGE":
        return "later_stage", {"clause": clause, "stage": str(ref.get("stage") or "in_game"),
                               "why": obs or fix_what or "decided by a later stage", "evidence": ev}
    if explicit == "BAR FLAWED":
        return "bar_flawed", {"clause": clause, "criterion_verdict": cver or "flawed",
                              "why": obs or fix_what or "bar criterion is flawed", "evidence": ev}

    low = (obs + " " + fix_what).lower()
    # 1. BAR FLAWED: criterion_verdict is flawed/unattainable and bar text is only its id or fix requires owner rewrite
    bar_text = str((bars or {}).get(clause, "")).strip() if clause else ""
    if cver in ("flawed", "unattainable") and ((clause and bar_text == clause) or cost == "owner"):
        return "bar_flawed", {"clause": clause, "criterion_verdict": cver,
                              "why": obs or fix_what or "bar criterion is flawed", "evidence": ev}

    # 2. COULD NOT LOOK (explicit check-crash / missing-file errors take precedence over later-stage)
    crash_missing = any(m in low for m in (
        "filenotfounderror", "modulenotfounderror", "no such file or directory",
        "link_stat", "directory.build.props", "directory.build.targets",
        "canon_references could not be read", "cannot run in the room",
    ))
    if crash_missing:
        return "could_not_look", {"clause": clause, "missing": _extract_missing_paths(ref),
                                  "why": obs or fix_what, "evidence": ev}

    # 3. LATER STAGE: offline/blind_round look refusing a bar whose checks belong to a later stage (live game / walk)
    if kind in ("blind_round", "code_fix"):
        rc_entry = (round_checks_map or {}).get(clause) if isinstance(round_checks_map, dict) else None
        live_only_by_table = (isinstance(rc_entry, dict)
                              and not (rc_entry.get("judged_in_this_look") or ())
                              and bool(rc_entry.get("a_later_card")))
        if live_only_by_table and (cost == "rerun" or any(m in low for m in _LATER_STAGE_MARKERS)):
            stage = "his_walk" if "walk" in low and "live" not in low else "in_game"
            return "later_stage", {"clause": clause, "stage": stage,
                                   "why": obs or fix_what or "no offline check; decided by a later stage",
                                   "evidence": ev}
        if cost == "rerun" and any(m in low for m in _LATER_STAGE_MARKERS):
            stage = "his_walk" if "owner walk" in low or "raid walk" in low else "in_game"
            return "later_stage", {"clause": clause, "stage": stage, "why": obs or fix_what, "evidence": ev}

    # 4. COULD NOT LOOK (missing room inputs phrased without a Python traceback)
    has_missing_marker = any(m in low for m in _MISSING_INPUT_MARKERS)
    room_add_rerun = (cost == "rerun" and ("to the room" in low or "in the room" in low)
                      and any(w in low for w in ("add ", "put ", "missing", "absent", "could not be read")))
    if has_missing_marker or room_add_rerun:
        return "could_not_look", {"clause": clause, "missing": _extract_missing_paths(ref),
                                  "why": obs or fix_what, "evidence": ev}

    return None, None


def normalize_and_classify_verdict(verdict_obj, *, scope=None, bars=None, kind=None, round_checks_map=None):
    """Normalize verdict class names and move any mis-filed non-refusal entries out of `refusals` into
    `could_not_look`, `later_stage`, `bar_flawed`, or `polish`.
    -> (normalized_verdict, reclassified_notes)."""
    if not isinstance(verdict_obj, dict):
        return verdict_obj, []
    out = dict(verdict_obj)
    word = normalize_verdict_word(out.get("verdict"))
    if word:
        out["verdict"] = word
    for b in NON_REFUSAL_BUCKETS:
        if b in out and isinstance(out[b], list):
            out[b] = [dict(x) if isinstance(x, dict) else x for x in out[b]]
    if "passed" in out and isinstance(out["passed"], list):
        out["passed"] = [dict(x) if isinstance(x, dict) else x for x in out["passed"]]
    if "polish" in out and isinstance(out["polish"], list):
        out["polish"] = normalize_polish_items(out["polish"])

    # If a judge returns top-level COULD NOT LOOK / LATER STAGE / BAR FLAWED with top-level `why` and omits the
    # per-clause bucket, expand it across any unplaced scope clauses (fault of form repaired where found).
    bucket_for_word = {
        "COULD NOT LOOK": "could_not_look",
        "LATER STAGE": "later_stage",
        "BAR FLAWED": "bar_flawed",
    }
    if word in bucket_for_word and not out.get(bucket_for_word[word]) and out.get("why") and scope:
        placed = set()
        for p in out.get("passed") or ():
            placed.add(p.get("clause") if isinstance(p, dict) else str(p))
        for b in NON_REFUSAL_BUCKETS:
            for e in out.get(b) or ():
                if isinstance(e, dict) and e.get("clause"):
                    placed.add(str(e["clause"]))
        for r in out.get("refusals") or ():
            if isinstance(r, dict) and r.get("clause"):
                placed.add(str(r["clause"]))
        entries = []
        for c in scope:
            if c in placed:
                continue
            ent = {"clause": c, "why": str(out["why"])}
            if word == "COULD NOT LOOK" and out.get("missing"):
                ent["missing"] = list(out["missing"])
            elif word == "LATER STAGE":
                ent["stage"] = str(out.get("stage") or "in_game")
            elif word == "BAR FLAWED":
                ent["criterion_verdict"] = str(out.get("criterion_verdict") or "flawed")
            entries.append(ent)
        if entries:
            out[bucket_for_word[word]] = entries

    reclassified = []
    refs = out.get("refusals")
    if isinstance(refs, list) and refs:
        kept_refs = []
        for ref in refs:
            bucket, entry = _classify_misfiled_refusal(ref, bars=bars, kind=kind, round_checks_map=round_checks_map)
            if bucket is None:
                kept_refs.append(ref)
                continue
            out.setdefault(bucket, []).append(entry)
            clause = entry.get("clause") or (ref.get("clause") if isinstance(ref, dict) else "")
            if bucket == "polish" and clause:
                passed_list = out.setdefault("passed", [])
                if not any((p.get("clause") if isinstance(p, dict) else str(p)) == clause for p in passed_list):
                    passed_list.append({"clause": clause, "evidence": list(ref.get("evidence") or ())})
            reclassified.append({"clause": clause, "to": bucket, "why": entry.get("why") or entry.get("what")})
        # A NO stands only on the bar's own words or a fault a player would mind (refusal_grounds.py); any other
        # refusal is a note: kept in the record, deciding nothing. A record with no clause or no observation is a
        # fault of form, left for validate_verdict to re-ask, never a note.
        grounded = []
        for ref in kept_refs:
            if not (isinstance(ref, dict) and str(ref.get("clause") or "").strip()
                    and str(ref.get("observed") or "").strip()):
                grounded.append(ref)
                continue
            g, why = RG.ground(ref, (bars or {}).get(str(ref.get("clause") or "")))
            if g in RG.GROUNDS:
                grounded.append(ref)
                continue
            note = RG.note_of(ref, why)
            out.setdefault("notes", []).append(note)
            reclassified.append({"clause": note["clause"], "to": "note", "why": why})
        if len(grounded) != len(kept_refs):
            kept_refs = grounded
            refused = {str(r.get("clause") or "") for r in kept_refs if isinstance(r, dict)}
            placed = set(refused)
            for b in NON_REFUSAL_BUCKETS:
                placed |= {str(e.get("clause") or "") for e in out.get(b) or () if isinstance(e, dict)}
            passed_list = out.setdefault("passed", [])
            placed |= {(p.get("clause") if isinstance(p, dict) else str(p)) for p in passed_list}
            for note in out.get("notes") or ():
                if note["clause"] and note["clause"] not in placed:
                    passed_list.append({"clause": note["clause"], "evidence": list(note["evidence"])})
                    placed.add(note["clause"])
        if reclassified:
            out["refusals"] = kept_refs
            if word == "REFUSE" and not kept_refs:
                if out.get("could_not_look"):
                    out["verdict"] = "COULD NOT LOOK"
                elif out.get("bar_flawed"):
                    out["verdict"] = "BAR FLAWED"
                elif out.get("later_stage"):
                    out["verdict"] = "LATER STAGE"
                elif out.get("polish"):
                    out["verdict"] = "POLISH"
                else:
                    out["verdict"] = "PASS"
    return out, reclassified


def _validate_non_refusal_verdict(verdict, given, decision):
    """Validate PASS, POLISH, COULD NOT LOOK, LATER STAGE, and BAR FLAWED verdicts."""
    import refusal_contract as RC_MOD
    errs = []
    if verdict.get("refusals"):
        return ["%s verdict must not carry refusals (use REFUSE when refusals is non-empty)" % decision]
    if decision in ("PASS", "POLISH"):
        if verdict.get("could_not_look") or verdict.get("bar_flawed"):
            return ["%s verdict must not carry could_not_look or bar_flawed entries" % decision]
        if decision == "POLISH" and not normalize_polish_items(verdict.get("polish") or []):
            return ["POLISH verdict must carry at least one polish entry"]
        passed = verdict.get("passed", [])
        if not isinstance(passed, list) or any(not isinstance(row, (str, dict)) for row in passed):
            return ["passed must be a list of clause names or objects with clause and evidence"]
        RC_MOD._check_polish(verdict, errs)
        # A PASS or POLISH names each bar it passes (census gap 1, design/RimMandrake/pipeline_joint_checks_census_2026-12-15.md):
        # a bare PASS would settle every bar of the scope with no evidence named.
        crit = {str(k): v for k, v in (given or {}).get("criteria", {}).items()}
        inputs = RC_MOD._inputs(given) if isinstance(given, dict) else {}
        seen_ev, settled = set(), set()
        for p in RC_MOD._passed(verdict):
            if crit and p["clause"] not in crit:
                errs.append("passed: %r is not in the criterion set" % p["clause"])
            settled.add(p["clause"])
            if p["evidence"] and inputs:
                RC_MOD._ev_texts("passed %s" % p["clause"], p["evidence"], inputs, given, errs, seen_ev)
        if verdict.get("later_stage") is not None:
            for entry in RC_MOD._bucket_entries(verdict, "later_stage", errs):
                if entry["clause"] in settled:
                    errs.append("clause %r appears in both passed and later_stage" % entry["clause"])
                settled.add(entry["clause"])
        if not settled:
            errs.append("%s verdict names no bar: put each bar it passes in passed, with its evidence paths" % decision)
        if crit:
            unjudged = sorted(set(crit) - settled)
            if unjudged:
                errs.append("coverage: clauses neither passed nor classed: %s" % ", ".join(unjudged))
        return errs

    # COULD NOT LOOK, LATER STAGE, BAR FLAWED:
    req_bucket = {
        "COULD NOT LOOK": "could_not_look",
        "LATER STAGE": "later_stage",
        "BAR FLAWED": "bar_flawed",
    }[decision]
    passed = verdict.get("passed", [])
    if not isinstance(passed, list) or any(not isinstance(row, (str, dict)) for row in passed):
        return ["passed must be a list of clause names or objects with clause and evidence"]
    crit = {str(k): v for k, v in (given or {}).get("criteria", {}).items()}
    inputs = RC_MOD._inputs(given) if isinstance(given, dict) else {}
    seen_ev = set()
    passed_set = set()
    for p in RC_MOD._passed(verdict):
        if crit and p["clause"] not in crit:
            errs.append("passed: %r is not in the criterion set" % p["clause"])
        passed_set.add(p["clause"])
        if p["evidence"] and inputs:
            RC_MOD._ev_texts("passed %s" % p["clause"], p["evidence"], inputs, given, errs, seen_ev)
    bucket_clauses = {}
    counts = {}
    for bucket in NON_REFUSAL_BUCKETS:
        entries = RC_MOD._bucket_entries(verdict, bucket, errs)
        counts[bucket] = len(entries)
        for entry in entries:
            c = entry["clause"]
            if c:
                if crit and c not in crit:
                    errs.append("%s: %r is not in the criterion set" % (bucket, c))
                if c in bucket_clauses:
                    errs.append("clause %r appears in both %s and %s" % (c, bucket_clauses[c], bucket))
                elif c in passed_set:
                    errs.append("clause %r appears in both passed and %s" % (c, bucket))
                else:
                    bucket_clauses[c] = bucket
            if entry["evidence"] and inputs:
                RC_MOD._ev_texts("%s %s" % (bucket, c or "no clause"), entry["evidence"], inputs, given, errs, seen_ev)
    RC_MOD._check_polish(verdict, errs)
    if counts.get(req_bucket, 0) == 0:
        errs.append("%s verdict must carry at least one %s entry" % (decision, req_bucket))
    if crit:
        unjudged = sorted(set(crit) - passed_set - set(bucket_clauses))
        if unjudged:
            errs.append("coverage: clauses neither passed nor classed: %s" % ", ".join(unjudged))
    return errs


def merge_repeated_clauses(verdict_obj):
    """Two refusal records of one clause with one criterion_verdict become one (refusal_contract.merge_repeated_clauses).
    -> (verdict, notes)."""
    import refusal_contract as RC_MOD
    return RC_MOD.merge_repeated_clauses(verdict_obj)


def validate_eye_verdict(verdict, given):
    """The program supplies measurements and identity; the independent judge supplies the human question."""
    import to_his_eye as E
    errors, grants, covered = [], [], set()
    if verdict.get("refusals") or any(verdict.get(k) for k in NON_REFUSAL_BUCKETS):
        errors.append("TO HIS EYE cannot carry refusals or unresolved verdict buckets")
    entries = verdict.get("to_his_eye")
    if not isinstance(entries, list) or not entries:
        return errors + ["TO HIS EYE needs a nonempty to_his_eye list"]
    context = (given or {}).get("eye_checks") or {}
    for entry in entries:
        if not isinstance(entry, dict):
            errors.append("TO HIS EYE entry is not an object")
            continue
        check, clause = entry.get("check"), entry.get("clause")
        if check not in context:
            errors.append("TO HIS EYE check %s has no program readings or maker identity" % check)
            continue
        if clause not in (given or {}).get("criteria", {}):
            errors.append("TO HIS EYE clause %s is outside the judged scope" % clause)
            continue
        source = context[check]
        if source.get("bars") and clause not in source["bars"]:
            errors.append("TO HIS EYE check %s does not decide clause %s" % (check, clause))
            continue
        try:
            g = E.make_grant(check, source, entry, "judge", (given or {}).get("judge_run"),
                             (given or {}).get("maker_runs") or ())
            grants.append(dict(g, clause=clause))
            covered.add(clause)
        except ValueError as e:
            errors.append("TO HIS EYE %s: %s" % (check, e))
    passed = verdict.get("passed") or []
    for entry in passed:
        clause = entry if isinstance(entry, str) else entry.get("clause") if isinstance(entry, dict) else None
        if clause not in (given or {}).get("criteria", {}):
            errors.append("passed clause %s is outside the judged scope" % clause)
        if clause in covered:
            errors.append("clause %s is both passed and TO HIS EYE" % clause)
        covered.add(clause)
    missing = set((given or {}).get("criteria", {})) - covered
    if missing:
        errors.append("TO HIS EYE leaves clauses unjudged: " + ", ".join(sorted(missing)))
    if not errors:
        verdict["to_his_eye"] = grants
    return errors


def eye_context(root, mod, table, scope):
    """Only recorded program facts enter this part of a judge's packet; no builder's conclusions."""
    import build_match as BM
    import live_kinds as LK
    try:
        rows = BM.carried_rows(root, mod)
        import maturation as M
        runs = BM.check_runs(root, mod, max(M.visit_numbers(root, mod) + [0]))
    except (OSError, ValueError):
        return {}
    tests = (table or {}).get("tests") or {}
    bars = (table or {}).get("bars") or []
    out = {}
    for check, row in rows.items():
        decides = [b["id"] for b in bars if check in b.get("decides", []) and b.get("id") in scope]
        reading = LK.reading(tests.get(check), runs.get(check))
        if reading and (reading.get("count") in LK.HOLDS or reading.get("mod")
                        or (LK.kind(tests.get(check)) == "B" and not reading.get("passes"))):
            continue
        if decides and row.get("program_readings"):
            out[check] = {k: row.get(k) for k in ("mod_sha", "built_by", "program_readings", "open_errors", "cause_known",
                                               "forbidden", "outcome", "verdict")}
            out[check]["bars"] = decides
    return out


def validate_verdict(verdict, given):
    """Validate a judge's verdict across all verdict classes (PASS, REFUSE, COULD NOT LOOK, LATER STAGE,
    BAR FLAWED, POLISH) against refusal_contract.check + fault keys on every real refusal.
    -> list of errors (empty = valid)."""
    import refusal_contract as RC_MOD
    if not isinstance(verdict, dict):
        return ["verdict is not a JSON object"]
    decision = normalize_verdict_word(verdict.get("verdict"))
    if decision not in VERDICT_CLASSES:
        return ["verdict must be one of %s, got %r" % (", ".join(VERDICT_CLASSES), verdict.get("verdict"))]
    if decision == "TO HIS EYE":
        return validate_eye_verdict(verdict, given) + passed_evidence_errors(verdict, given)
    if verdict.get("to_his_eye"):
        return ["to_his_eye entries require verdict TO HIS EYE"]
    if decision != "REFUSE":
        errs = _validate_non_refusal_verdict(verdict, given, decision)
        return errs + [e for e in passed_evidence_errors(verdict, given) if e not in errs]
    passed = verdict.get("passed", [])
    if not isinstance(passed, list) or any(not isinstance(row, (str, dict)) for row in passed):
        return ["passed must be a list of clause names or objects with clause and evidence"]
    # REFUSE: must satisfy refusal_contract.check AND every refusal must carry its fault key
    errs = list(RC_MOD.check(verdict, given=given))
    refs = verdict.get("refusals")
    if not isinstance(refs, list) or not refs:
        errs.append("REFUSE verdict must carry at least one refusal record")
    else:
        for i, rec in enumerate(refs):
            for e in check_fault_key(rec):
                errs.append("refusal %d: %s" % (i, e))
            if isinstance(given, dict) and given.get("live"):
                for e in check_fault_source(rec, given.get("telemetry_reading")):
                    errs.append("refusal %d: %s" % (i, e))
            if isinstance(rec, dict) and isinstance(rec.get("key"), dict):
                if rec["key"].get("line_item") != rec.get("clause"):
                    errs.append("refusal %d: fault key must name its clause" % i)
    return errs + passed_evidence_errors(verdict, given)


def passed_evidence_errors(verdict, given):
    """-> one form error per passed entry that names no evidence path, when the judge was given inputs to cite (census gap
    2, design/RimMandrake/pipeline_joint_checks_census_2026-12-15.md). JUDGE_INSTRUCTIONS asks for clause and evidence
    paths; a pass sealed on no named evidence is the danger. With no inputs given there is nothing to cite."""
    if not (isinstance(given, dict) and given.get("inputs")):
        return []
    rows = verdict.get("passed") if isinstance(verdict, dict) else None
    if not isinstance(rows, list):
        return []
    errs = []
    for row in rows:
        if isinstance(row, str):
            clause, ev = row, None
        elif isinstance(row, dict):
            clause, ev = row.get("clause"), row.get("evidence")
        else:
            continue
        if isinstance(ev, str):
            ev = [ev]
        if not (isinstance(ev, list) and any(str(e or "").strip() for e in ev)):
            errs.append("passed %s: names no evidence path (give the input paths that show the bar passes)" % clause)
    return errs


def _fault_source_word(raw):
    word = re.sub(r"[\s_-]+", " ", str(raw or "")).strip().upper()
    return word if word in FAULT_SOURCES else None


def check_fault_source(rec, reading=None):
    """One live refusal's fault_source. -> list of errors (empty = well formed). reading: the program's fault reading
    of the scene's telemetry record (scene_telemetry.reading), or None. The word is put in its canonical form."""
    if not isinstance(rec, dict):
        return []
    word = _fault_source_word(rec.get("fault_source"))
    if word is None:
        return ["a live refusal names fault_source: MOD FAULT, TEST FAULT (with test_fault_kind) or CANNOT TELL (with "
                "missing_fact), got %r" % (rec.get("fault_source"),)]
    rec["fault_source"] = word
    errs = []
    if word == "TEST FAULT" and str(rec.get("test_fault_kind") or "").strip().lower() not in TEST_FAULT_KINDS:
        errs.append("a TEST FAULT names test_fault_kind: %s" % ", ".join(TEST_FAULT_KINDS))
    if word == "CANNOT TELL" and not str(rec.get("missing_fact") or "").strip():
        errs.append("a CANNOT TELL names missing_fact: the fact that would decide it")
    if word == "MOD FAULT" and isinstance(reading, dict) and reading.get("state") == "TEST FAULT":
        keys = [f.get("key") for f in reading.get("facts") or [] if f.get("key")]
        why = str(rec.get("fault_source_why") or "")
        if keys and not any(k in why for k in keys):
            errs.append("the telemetry reads TEST FAULT (%s): a MOD FAULT names in fault_source_why the fact it "
                        "overrules and why (%s)" % (reading.get("kind"), ", ".join(keys[:6])))
    return errs


def fault_source_effect(refusals, is_live):
    """-> what the refusals' fault sources do to a live look's record: {} for a look that is not live; else
    fault_source (MOD FAULT when any refusal is the mod's, else CANNOT TELL when any cannot tell, else TEST FAULT),
    all_test_fault (every refusal is a TEST FAULT: no mod fix starts and no trial of the mod is spent) and
    instrument_repair (the clauses whose check or staging is repaired)."""
    if not is_live:
        return {}
    words = [_fault_source_word((r or {}).get("fault_source")) for r in refusals or []]
    test = [str((r or {}).get("clause")) for r, w in zip(refusals or [], words) if w == "TEST FAULT"]
    summary = ("MOD FAULT" if "MOD FAULT" in words else "CANNOT TELL" if "CANNOT TELL" in words or None in words
               else "TEST FAULT" if words else None)
    return {"fault_source": summary, "all_test_fault": bool(words) and all(w == "TEST FAULT" for w in words),
            "instrument_repair": test}


def live_given(given, is_live, live_ev):
    """A live look's verdict is checked with its fault sources and the telemetry's reading (check_fault_source)."""
    if not is_live:
        return given
    return dict(given, live=True, telemetry_reading=(((live_ev or {}).get("telemetry") or {}).get("record") or {}).get("reading"))


# ------------------------------------------------------------------ live game evidence & lock
def check_loaded_build(loaded_build, deployed_build, load_time=None, deploy_time=None):
    """Verify the game has `deployed_build` loaded.
    - If loaded_build and deployed_build are known and differ -> Refused with path to pass (load the game on B).
    - If loaded_build is absent, fall back to load_time vs deploy_time; if neither readable -> CouldNotLook."""
    if loaded_build and deployed_build:
        if loaded_build != deployed_build:
            raise Refused("game has build %s loaded, not deployed build %s. Path to pass: load the game on build %s."
                          % (loaded_build, deployed_build, deployed_build))
        return loaded_build
    if load_time is not None and deploy_time is not None:
        if deploy_time > load_time:
            raise Refused("build deployed at %s after game loaded at %s. Path to pass: load the game on the deployed "
                          "build." % (deploy_time, load_time))
        return deployed_build or ("loaded@%s" % load_time)
    raise CouldNotLook("cannot determine which build the game has loaded (neither loaded_build nor load/deploy times)")


def gather_live_evidence(scene_contract, bridge, loaded_build, builder_captures=()):
    """Program takes every capture and state read named in `scene_contract`, stamped with `loaded_build` and game tick.
    - Refuses any builder-supplied capture whose build or tick differs from (loaded_build, tick_start).
    - Stops as CouldNotLook if any named capture or state read cannot be taken."""
    bridge.pause()
    tick_start = bridge.read_tick()
    if tick_start is None:
        raise CouldNotLook("could not read game tick at start of look")
    fp_start = bridge.scene_fingerprint()
    if fp_start is None:
        raise CouldNotLook("could not read scene fingerprint at start of look")
    site = site_reading(bridge, scene_contract)
    telemetry = scene_telemetry_evidence(bridge)
    # Validate any builder-supplied captures offered alongside
    for bc in builder_captures or ():
        if not isinstance(bc, dict):
            raise Refused("malformed builder capture offered")
        if bc.get("build") != loaded_build or bc.get("tick") != tick_start:
            raise Refused("builder capture %r stamped (build=%s, tick=%s) does not match live game (build=%s, tick=%s)"
                          % (bc.get("name"), bc.get("build"), bc.get("tick"), loaded_build, tick_start))
    captures, state_reads = [], []
    for name in (scene_contract or {}).get("captures") or ():
        cap = bridge.take_capture(name)
        if not cap or cap.get("error"):
            raise CouldNotLook("named capture %r could not be taken: %s" % (name, (cap or {}).get("error", "absent")))
        captures.append(dict(cap, name=name, build=loaded_build, tick=tick_start))
    for name in (scene_contract or {}).get("state_reads") or ():
        sr = bridge.read_state(name)
        if sr is None or (isinstance(sr, dict) and sr.get("error")):
            raise CouldNotLook("named state read %r could not be taken" % name)
        state_reads.append({"name": name, "data": sr, "build": loaded_build, "tick": tick_start})
    # an earlier state of the scene (contract `states`): its evidence was taken by the program before the look
    # (judge_beside.py capture) on the same build in the same run of the game, and is attached with its own tick
    for state in (scene_contract or {}).get("states") or ():
        earlier = getattr(bridge, "earlier_state", None)
        got = earlier(state) if callable(earlier) else None
        if not got:
            raise CouldNotLook("the scene's earlier state %r has no capture in this run of the game: stage it, then run "
                               "judge_beside.py capture <Mod> --sha <commit> --scene <scene> --state %s" % (state, state))
        if got.get("build") != loaded_build:
            raise Refused("the earlier state %r was captured on build %s, not the loaded build %s. Path to pass: stage it "
                          "and capture it again on the loaded build." % (state, got.get("build"), loaded_build))
        if type(got.get("tick")) is not int or got["tick"] > tick_start:
            raise CouldNotLook("the earlier state %r is stamped after the look's start (tick %s > %s)"
                               % (state, got.get("tick"), tick_start))
        for cap in got.get("captures") or ():
            captures.append(dict(cap, name="%s.%s" % (state, cap["name"]), state=state, build=got["build"], tick=got["tick"]))
        for sr in got.get("state_reads") or ():
            state_reads.append({"name": "%s.%s" % (state, sr["name"]), "state": state, "data": sr["data"],
                                "build": got["build"], "tick": got["tick"]})
    return {
        "loaded_build": loaded_build,
        "tick_start": tick_start,
        "scene_fp_start": fp_start,
        "site": site,
        "telemetry": telemetry,
        "captures": captures,
        "state_reads": state_reads,
    }


TELEMETRY_KEEP = ("scene", "game", "started", "ended", "wall_s", "commit", "mods", "steps", "ticks", "speeds",
                  "paused_polling_s", "running_s", "unknown_pause_s", "reads_by_pause", "calls", "calls_failed",
                  "calls_failed_total", "staged", "site", "hunger", "log_errors", "faults", "first_fault", "outcome",
                  "reading")


def scene_telemetry_evidence(bridge):
    """The telemetry record of the scene run that left the scene standing (scene_telemetry.for_look), for the judge to
    tell a test fault from a mod fault. Never raises: a record that cannot be found is {"match": "none", "why"}."""
    take = getattr(bridge, "scene_telemetry", None)
    if not callable(take):
        return {"match": "none", "why": "this look's bridge reads no scene telemetry"}
    try:
        got = take() or {"match": "none", "why": "no record"}
    except Exception as exc:  # noqa: BLE001 - a missing record is said, and the judge may answer CANNOT TELL
        return {"match": "none", "why": "%s: %s" % (type(exc).__name__, exc)}
    got = {k: got[k] for k in ("match", "path", "why", "record") if k in got}
    rec = got.get("record")
    if isinstance(rec, dict):
        rec = {k: rec[k] for k in TELEMETRY_KEEP if k in rec}
        rec["calls_failed"] = (rec.get("calls_failed") or [])[:20]
        got = dict(got, record=rec)
    return got


def site_reading(bridge, scene_contract):
    """The quiet reading of every map of the game, taken before any judge starts and put in the packet as `site`
    (site_watch.judge against the contract's `declared` list). A breach the contract does not declare raises SiteBreach (the
    look is SITE: no judge, no trial); a reading that could not see every map raises CouldNotLook. A bridge with no
    `site_census` is could-not-look: no route opts out of the reading."""
    import site_watch as SW
    take = getattr(bridge, "site_census", None)
    if not callable(take):
        raise CouldNotLook("the look's bridge takes no quiet reading (no site_census): a site nobody read is not judged")
    reading = take()
    j = SW.judge([reading], (scene_contract or {}).get("declared") or [])
    out = {"state": j["state"], "tick": reading.get("tick"), "source": reading.get("source"),
           "maps": len(reading.get("maps") or []), "storyteller_on": bool(reading.get("storyteller")),
           "queued": reading.get("queued"), "breaches": SW.lines(j["breaches"]), "excused": SW.lines(j["excused"]),
           "unread": j["unread"][:10], "journal": "python3 src/RimMandrake/Utils/site_watch.py show <Game>"}
    if j["state"] == SW.BREACH:
        raise SiteBreach("SITE: the site was not quiet, so no judge is started: %s. Path to pass: clear the interferer "
                         "(or stage the scene on a quiet map), or declare it in the scene contract's `declared` list with "
                         "its why when the scene needs it." % "; ".join(out["breaches"][:8]))
    if j["state"] == SW.UNREAD:
        raise CouldNotLook("the quiet reading is not complete: %s" % "; ".join(out["unread"][:4]))
    return out


# The judge can choose observations, but cannot drive or restage the game. Explicit tools AND argument names
# prevent mixed read/write tools, an output path, a script or a builder-file read from crossing this boundary.
INVESTIGATION_READS = {
    "rimworld/get_game_info": (),
    "jawa/map_info": (),
    "jawa/list_things": ("rect", "defName", "includePawns", "limit"),
    "jawa/thing_read": ("rect", "defName", "members", "limit"),
    "jawa/map_comp_read": ("comp", "members", "depth", "limit"),
}


def investigation_read(request, bridge, scene_contract):
    """Execute only a judge's read-only observation. No builder paths, arbitrary commands or changing tools."""
    if not isinstance(request, dict):
        raise Refused("an investigation request is an object")
    op = request.get("op")
    fields = {"state": {"name"}, "read": {"tool", "args"}, "capture": {"name", "rect"}, "telemetry": set()}
    if op not in fields or set(request) - (fields[op] | {"op", "hypothesis"}):
        raise Refused("unknown investigation operation or argument")
    if op == "telemetry":
        return scene_telemetry_evidence(bridge)
    if op == "state":
        names = {"map"} | set((scene_contract or {}).get("captures") or ())
        names |= set((scene_contract or {}).get("thing_reads") or ()) | set((scene_contract or {}).get("comp_reads") or ())
        if request.get("name") not in names:
            raise Refused("state read names map or a committed scene read")
        return bridge.read_state(request["name"])
    if op == "read":
        tool, args = request.get("tool"), request.get("args", {})
        if tool not in INVESTIGATION_READS or not isinstance(args, dict) or set(args) - set(INVESTIGATION_READS[tool]):
            raise Refused("only the listed read-only tools and their arguments are available")
        return bridge.call(tool, **args)
    if "name" in request and "rect" not in request:
        if request["name"] not in ((scene_contract or {}).get("captures") or {}):
            raise Refused("capture name is not in this scene")
        return bridge.take_capture(request["name"])
    rect = request.get("rect")
    if ("name" in request or not isinstance(rect, list) or len(rect) != 4
            or not all(type(n) is int for n in rect) or min(rect[:2]) < 0 or min(rect[2:]) < 1):
        raise Refused("a capture chooses one named capture or an integer rectangle [x,z,width,height]")
    return bridge.take_capture("judge-" + uuid.uuid4().hex[:12], rect=rect)


def investigate_before_verdict(ask, *, packet, launch, attempt, retry_errors, bridge, contract, manifest,
                               evidence_roots, rows, prep_rec, root):
    """Provider-neutral request/reply exchange. Each answer is checked before its observations are dispatched;
    the judge can use the readings to choose its next hypothesis. Existing external launch stops bound the work."""
    usages = []
    while True:
        result = ask(packet=packet, launch=launch, attempt=attempt, retry_errors=retry_errors)
        usages.append(result.get("usage"))
        answer = result.get("verdict_obj")
        requests = answer.get("investigate") if isinstance(answer, dict) else None
        if not requests or not isinstance(requests, list) or answer.get("verdict"):
            break
        tp = result.get("transcript")
        outside = check_look_transcript_in_room(tp, launch["cwd"],
            reading_list=(prep_rec or {}).get("reading_list") or (), repo_root=root,
            skip_message_ids=result.get("prep_message_ids") or ()) if tp and os.path.isfile(tp) else []
        if result.get("blindness_refused") or outside:
            result = dict(result, blindness_refused=result.get("blindness_refused") or "read outside room: " + ", ".join(outside))
            break
        evidence = packet["evidence"]
        if bridge.read_tick() != evidence["tick_start"] or bridge.scene_fingerprint() != evidence["scene_fp_start"]:
            break       # run_look's unchanged-scene check voids the attempt, before executing any request
        for request in requests:
            row = {"request": request, "judge_session": result.get("session_id"), "build": evidence["loaded_build"],
                   "game": packet.get("game") or "ArchBig", "scene": packet.get("scene"),
                   "tick": evidence["tick_start"], "at": iso()}
            try:
                data = investigation_read(request, bridge, contract)
                if data is None or (isinstance(data, dict) and (data.get("error") or data.get("success") is False)):
                    raise CouldNotLook(str((data or {}).get("error") or "the requested observation returned no reading"))
                if request.get("op") == "capture":
                    if not data.get("path") or not evidence_roots:
                        raise CouldNotLook("the capture has no readable evidence path")
                    copied, = copy_evidence_no_links([data["path"]], evidence_roots, launch["cwd"])
                    data = dict(data, path=copied)
                    manifest["files"].append(copied)
                row["data"] = data
            except (Refused, CouldNotLook, OSError, ValueError, TypeError) as exc:
                row["error"] = str(exc)
            rows.append(row)
            rel = "evidence/investigation_%d.json" % len(rows)
            _write_room_file(launch["cwd"], rel, json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n")
            manifest["files"].append(rel)
            if bridge.read_tick() != evidence["tick_start"] or bridge.scene_fingerprint() != evidence["scene_fp_start"]:
                break
        else:
            packet["evidence"]["investigation"] = list(rows)
            packet["files"] = list(manifest["files"])
            retry_errors = None
            continue
        break           # the scene moved while a requested observation was being read
    # All the investigation processes belong to this look, including an intermediate answer that breached blindness.
    result = dict(result)
    if all(isinstance(u, dict) for u in usages):
        result["usage"] = {key: sum(u.get(key, 0) for u in usages) for key in
            ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")}
    else:
        result.pop("usage", None)
    return result


def retain_investigation(root, mod, look_id, room, rows):
    """Retain exact observation files outside the disposable room before sealing their hashes with the verdict."""
    files = []
    for n, row in enumerate(rows, 1):
        sources = ["evidence/investigation_%d.json" % n]
        if isinstance(row.get("request"), dict) and row["request"].get("op") == "capture" and row.get("data", {}).get("path"):
            sources.append(row["data"]["path"])
        for source in sources:
            rel = "design/concepts/%s/version/judge_looks/evidence/%s/%s" % (mod, look_id, os.path.basename(source))
            src = os.path.join(room, _check_safe_rel(source))
            if os.path.islink(src) or not os.path.isfile(src) or not os.path.realpath(src).startswith(os.path.realpath(room) + os.sep):
                raise CouldNotLook("the judge's own evidence is missing or outside its room: " + source)
            with open(src, "rb") as fh:
                _write_room_file(root, rel, fh.read())
            files.append({"source": source, "path": rel, "sha256": sha256_file(os.path.join(root, rel))})
    return files


# ------------------------------------------------------------------ sealing & persistence
def seal_verdict(root, mod, record, mod_ledger_seal=None):
    """Seal a verdict under the judge's own name (`JUDGE.<look_id>`) BEFORE any exchange with the builder.
    Writes an append-only sealed JSONL record under `design/concepts/<Mod>/version/judge_looks/verdicts.jsonl`
    with its sha256 seal, and calls `mod_ledger_seal(record)` when supplied."""
    rec = dict(record)
    if "unit" not in rec:
        role_unit = os.environ.get("RM_ROLE_UNIT")
        if role_unit and role_unit.startswith("rm-card-look-"):
            rec["unit"] = role_unit
    rec["writer"] = "JUDGE.%s" % rec["look_id"]
    rec["sealed"] = True
    rec["sealed_at"] = rec.get("sealed_at") or iso()
    rec["seal_sha256"] = _seal_digest(rec)
    p = os.path.join(root, "design", "concepts", mod, SEALED_REL)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, sort_keys=True, ensure_ascii=False) + "\n")
    if mod_ledger_seal:
        mod_ledger_seal(rec)
    return rec


def set_aside_look(root, mod, look_id, bars, change, why):
    """Append evidence that named bars of a passed look no longer apply; preserve the original seal."""
    if not str(change or "").strip() or not str(why or "").strip():
        raise Refused("a named change and why it alters the reading are required")
    # Include archived passes, just as reuse does.
    import overmeasure as OM
    vd = os.path.join(root, "design", "concepts", mod, "version")
    records = []
    for version in OM._previous_versions(vd, None):
        records.extend(OM._jsonl(os.path.join(vd, "previous", version, OM.SEALED_LOOKS_REL)))
    records.extend(read_sealed_verdicts(root, mod))
    original = next((r for r in reversed(records) if isinstance(r, dict) and r.get("look_id") == look_id
                     and r.get("kind") in PICTURE_KINDS and r.get("verdict") == "PASS"
                     and not r.get("void") and valid_seal(r)), None)
    if original is None:
        raise Refused("no valid sealed picture PASS named %s" % look_id)
    passed = {p.get("clause") if isinstance(p, dict) else str(p) for p in original.get("passed") or ()}
    if not bars or not set(bars) <= passed:
        raise Refused("set-aside bars must name passed bars of %s" % look_id)
    record = {k: original[k] for k in ("mod", "kind", "version", "commit", "scene", "scene_input",
                                      "loaded_build", "mod_list_hash") if k in original}
    record.update(look_id="SET-ASIDE-" + uuid.uuid4().hex, verdict="SET ASIDE", scope=list(bars), passed=[],
                  refusals=[{"clause": b, "change": change, "why": why} for b in bars],
                  set_aside={"look_id": look_id, "change": change, "why": why}, source="applicability")
    return seal_verdict(root, mod, record)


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


def has_sealed_look(sha, paths=None, root=REPO, mod=None):
    """-> the matching sealed verdict dict if `sha` has a sealed PASS look covering `paths` (or any sealed PASS look on
    that commit when paths is None), else None. Used by fresh_reader.py and fast_add.py so a fix read by a look gets no
    second fresh-reader ticket."""
    if not sha:
        return None
    want = str(sha).lower()
    want_paths = set(paths or ())
    for rec in reversed(read_sealed_verdicts(root, mod=mod)):
        if rec.get("void") or rec.get("verdict") != "PASS":
            continue
        c = str(rec.get("commit") or "").lower()
        if not c or not (c == want or c.startswith(want) or want.startswith(c)):
            continue
        covered = set()
        for field in ("files", "paths"):
            entries = rec.get(field, [])
            if not isinstance(entries, list) or any(not isinstance(path, str) for path in entries):
                break
            covered.update(entries)
        else:
            if not want_paths <= covered:
                continue
            if valid_seal(rec):
                return rec
    return None


# ------------------------------------------------------------------ the main look orchestrator
_REFUSAL_AT = re.compile(r"^refusal (\d+)\b")
_INPUT_COVERAGE = "coverage: given inputs in no passed or refused evidence:"


def expand_folder_evidence(verdict_obj, given):
    """The tool repairs a fault of form itself (standing_rulings.md §A fault of form is repaired where it is found): a
    refusal, pass, or classed entry that cites a folder holding given inputs cites those inputs. Measured 2026-12-06:
    the third WreckedMachines blind look cited a folder in 18 of 29 refusals, each 'not one of the inputs', and stopped.
    A cited folder means its judged files; its support files only when it holds no judged one.
    -> the citations repaired, as 'folder -> n inputs' lines (the verdict is changed in place)."""
    import refusal_contract as RCON
    inputs = sorted(RCON._inputs(given))
    support = set((given or {}).get("support") or ())
    notes = []
    if not isinstance(verdict_obj, dict):
        return notes
    recs = []
    for k in ("refusals", "passed") + NON_REFUSAL_BUCKETS:
        recs.extend(r for r in (verdict_obj.get(k) or []) if isinstance(r, dict))
    for rec in recs:
        ev = rec.get("evidence")
        if not isinstance(ev, list):
            continue
        out = []
        for e in ev:
            ref, a, _b = RCON._split(str(e))
            under = [i for i in inputs if i.startswith(str(e).rstrip("/") + "/")] if a is None and str(e) not in inputs else []
            under = [i for i in under if i not in support] or under
            if under:
                notes.append("%s -> %d inputs" % (e, len(under)))
                out.extend(i for i in under if i not in out)
            elif e not in out:
                out.append(e)
        rec["evidence"] = out
    return notes


def repair_fault_classes(verdict_obj):
    """The tool repairs a fault of form itself (standing_rulings.md §A fault of form is repaired where it is found): a
    refusal whose key.fault_class is a word outside FAULT_CLASSES gets "other" (the list's class for a fault of no listed
    class) and keeps the judge's word in key.fault_class_said. Measured 2026-12-07 PST: ExplosiveKnockback's blind look
    (rm-card-look-explosiveknockback-1-bb3c79a4cdb5) returned three refusals keyed 'check_blind_spot' and stopped as a
    real stop; the room-repair answer is not asked again for form. A missing or empty class stays a form error.
    -> notes "fault_class 'x' -> other" (the verdict is changed in place)."""
    notes = []
    refs = verdict_obj.get("refusals") if isinstance(verdict_obj, dict) else None
    for ref in refs if isinstance(refs, list) else ():
        key = ref.get("key") if isinstance(ref, dict) else None
        said = key.get("fault_class") if isinstance(key, dict) else None
        if isinstance(said, str) and said.strip() and said not in FAULT_CLASSES:
            key["fault_class_said"] = said
            key["fault_class"] = "other"
            notes.append("fault_class %r -> other" % said)
    return notes


def repair_room(root, commit, mod, room, missing_paths, manifest):
    """Copy missing repo-relative paths from `commit` into `room` when a judge returns COULD NOT LOOK for absent
    inputs. Strictly refuses symlinks, paths outside the repo, `.git`, and forbidden mod paths (`FORBIDDEN_MOD_PATHS`).
    A path that the room already holds, as a judged or a support file, needs no repair.
    Updates `manifest['files']` in place. -> {'added': [...], 'skipped': [...]}."""
    added, skipped = [], []
    existing = set(manifest.get("files") or ())
    support = set(manifest.get("support") or ())
    for raw in missing_paths or ():
        if not isinstance(raw, str) or not raw.strip():
            continue
        try:
            rel = _check_safe_rel(raw.strip())
        except Refused:
            skipped.append(str(raw))
            continue
        if _is_forbidden_mod_path(mod, rel) or rel in existing or rel in support:
            skipped.append(rel)
            continue
        ent = git_ls_tree(root, commit, rel)
        if _is_blind(ent) or not ent:
            skipped.append(rel)
            continue
        if any(mode == "120000" for mode, _p in ent):
            skipped.append(rel)
            continue
        for _mode, p in ent:
            if _is_forbidden_mod_path(mod, p) or p in existing or p in support:
                continue
            _copy_from_commit(root, commit, p, room, ent)
            existing.add(p)
            added.append(p)
    manifest["files"] = sorted(existing)
    return {"added": sorted(set(added)), "skipped": sorted(set(skipped))}


def record_polish_lines(root, mod, look_id, commit, polish_items):
    """Append one bullet line per polish item to `design/concepts/<Mod>/version/polish.md`.
    Never duplicates an exact existing line. -> list of lines written."""
    items = normalize_polish_items(polish_items)
    if not items:
        return []
    path = os.path.join(root, "design", "concepts", mod, "version", "polish.md")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    existing = open(path, encoding="utf-8", errors="replace").read() if os.path.isfile(path) else ""
    existing_lines = set(existing.splitlines())
    written = []
    short = str(commit or "")[:12]
    for it in items:
        prefix = ""
        if it.get("file") and it.get("clause"):
            prefix = "`%s` (bar `%s`, look %s @ %s): " % (it["file"], it["clause"], look_id, short)
        elif it.get("file"):
            prefix = "`%s` (look %s @ %s): " % (it["file"], look_id, short)
        elif it.get("clause"):
            prefix = "bar `%s` (look %s @ %s): " % (it["clause"], look_id, short)
        else:
            prefix = "(look %s @ %s): " % (look_id, short)
        line = "- " + prefix + it["what"]
        if line not in existing_lines:
            existing_lines.add(line)
            written.append(line)
    if written:
        with open(path, "a", encoding="utf-8") as fh:
            if not existing:
                fh.write("# %s polish list\n\n" % mod)
            elif not existing.endswith("\n"):
                fh.write("\n")
            for line in written:
                fh.write(line + "\n")
    return written


def set_aside_malformed(verdict_obj, errs, given, validate=None):
    """A fault of form never stops the work (standing_rulings.md §A fault of form is repaired where it is found). After
    the one re-ask, a refusal that is still malformed is set aside with its form errors: it binds nothing and stays on
    the record (refusals_set_aside). An input-coverage-only error on otherwise well-formed refusals becomes a form note
    (form_notes) instead of stopping the look (ExplosiveKnockback blind look 2026-12-06 21:13Z).
    -> (verdict, set_aside, errs left). Nothing is set aside, and every error stays, when an error names no refusal
    (other than input coverage) or when no well-formed refusal would be left."""
    validate = validate or validate_verdict
    refs = (verdict_obj or {}).get("refusals") if isinstance(verdict_obj, dict) else None
    if not isinstance(refs, list):
        return verdict_obj, [], errs
    by = {}
    cov_notes = []
    for e in errs:
        if str(e).startswith(_INPUT_COVERAGE):     # names no refusal; a note once the look goes on (below)
            cov_notes.append(str(e))
            continue
        m = _REFUSAL_AT.match(str(e))
        if not m or int(m.group(1)) >= len(refs):
            return verdict_obj, [], errs
        by.setdefault(int(m.group(1)), []).append(str(e))
    if not by:
        if cov_notes and refs:
            return verdict_obj, [{"refusal": None, "form_errors": cov_notes}], []
        return verdict_obj, [], errs
    keep = [r for i, r in enumerate(refs) if i not in by]
    if not keep:
        return verdict_obj, [], errs
    out = dict(verdict_obj, refusals=keep)
    aside_clauses = {str(refs[i].get("clause") or "") for i in by if isinstance(refs[i], dict)}
    left, notes = [], []
    for e in validate(out, given):      # a set-aside clause is undecided this round: its coverage error is expected
        m = re.match(r"^coverage: clauses neither passed nor refused: (.*)$", str(e))
        if m and {c.strip() for c in m.group(1).split(",")} <= aside_clauses:
            continue
        if str(e).startswith(_INPUT_COVERAGE):
            notes.append(str(e))
            continue
        left.append(e)
    if left:
        return verdict_obj, [], errs
    aside = [{"refusal": refs[i], "form_errors": by[i]} for i in sorted(by)]
    return out, aside + [{"refusal": None, "form_errors": [n]} for n in notes], []


def run_look(
    root,
    req,
    room,
    computed_scope,
    role_file,
    bars,
    judge_runner,
    test_table=None,
    prep_rec=None,
    work_markers=(),
    given_builder=None,
    calibration_status="CALIBRATED",
    bridge=None,
    game_lock=None,
    scene_contract=None,
    deployed_build=None,
    builder_captures=(),
    mod_list_hash=None,
    extra_allowed=(),
    evidence_files=(),
    evidence_roots=(),
    on_sealed=None,
    on_exchange=None,
    pass_evidence=None,
    later_stage_evidence=None,
    open_exit_refuses=False,
    now=None,
    card=None,
    spend_ledger=None,
    launch_model=None,
    launch_effort=None,
    scene_input=None,
):
    """Execute one look end-to-end:
    1. Validate request (no builder words, exact computed scope).
    2. For live_game: verify loaded build == deployed build; acquire game lock for the look; take program evidence.
    3. Build allowed-list room (no history, no links, no forbidden files).
    4. Decide fork (verified prepared session) vs cold start; build clean env + launch spec.
    5. Run judge_runner; check blindness, transcript inside room, and (for live_game) tick & scene fp unchanged.
       If void for our fault: book spend on its card and read `judge.fault_retakes` from the control store;
       stop with a NEEDS CONDUCTOR line when the allowed retakes are spent.
    6. Validate verdict against refusal_contract + fault keys; if malformed, re-ask judge ONCE.
    7. Compute spend from result["usage"] (never modelUsage) and book it on the card named at launch.
    8. Seal verdict under JUDGE.<look_id> BEFORE calling on_exchange or releasing the game lock back to the builder.
    9. Apply calibration gate: an UNTESTED/FAILED brief's REFUSE is stored and shown, starts_fix=False, holds_card=False.
    -> sealed verdict dict (or void/could-not-look dict)."""
    import report_cards as RC
    import refusal_contract as RCON
    validate_request(req, computed_scope)
    mod, kind, commit = req["mod"], req["kind"], req["sha"]
    refuse_if_malformed_stopped(mod, kind, scene=req.get("scene"), checks=computed_scope)    # before any spend
    kind_cards = {"code_fix": "offline_build", "repaired_check": "offline_build",
                  "blind_round": "blind_challenge", "live_game": "in_game", "art": "in_game",
                  "walk_brief": "pre_human"}
    card_name = card or kind_cards.get(kind, "offline_build")
    is_live = (kind == "live_game")
    if is_live and (bridge is None or game_lock is None):
        raise CouldNotLook("live_game look requires bridge and game_lock")

    phase_observation = None
    if is_live and isinstance(scene_contract, dict) and scene_contract.get("phase_observation") is not None:
        import phase_observation as PO
        phase_observation = PO.contract(root, mod, commit, req.get("scene"), scene_contract)
        if set(computed_scope) != set(phase_observation["bars"]) or bars != PO.criteria(phase_observation):
            raise Refused("a phase observation must use its committed nonaccepting phase criteria")

    # Verify loaded build BEFORE acquiring lock or taking evidence
    loaded_build = None
    if is_live:
        loaded_build = check_loaded_build(
            bridge.loaded_build(), deployed_build,
            load_time=getattr(bridge, "load_time", lambda: None)(),
            deploy_time=getattr(bridge, "deploy_time", lambda: None)(),
        )

    attempt = 0
    void_reasons = []
    fault_readings = []
    last_spend = 0

    def _book(tok, lid, is_void):
        if spend_ledger is not None:
            RC.book_launch_spend(spend_ledger, "look", card_name, tok, run_id=lid, at=now, void=is_void)

    def _our_fault_stop(lid, why_fault, tok):
        _book(tok, lid, True)
        void_reasons.append(why_fault)
        fault_readings.append(FC.read(FC.LK.APPARATUS, why_fault))
        _counted, skipped = FC.count(fault_readings)
        if skipped.get(FC.LK.APPARATUS, 0) <= CS.setting("judge.fault_retakes"):
            return None
        nc = ("NEEDS CONDUCTOR %s: %d looks in a row on %s (%s) voided for our fault (%s); "
              "spend counted on %s and no further retake is allowed"
              % (mod, attempt, kind, ",".join(computed_scope), "; ".join(void_reasons), card_name))
        return {
            "look_id": lid, "mod": mod, "kind": kind, "card": card_name, "commit": commit,
            "verdict": "VOID", "void": True, "void_reasons": list(void_reasons),
            "attempts": attempt, "spend_tokens": last_spend, "sealed": False,
            "needs_conductor": nc,
        }

    def _harness_fault(what, errs, given_answers, last_res):
        """A verdict still malformed after its one re-ask: one NEEDS CONDUCTOR line at once, the stop that refuses every
        further look of this judge kind on these checks until the Conductor lifts it, then the HarnessFault (judge_malformed_stop)."""
        import judge_malformed_stop as JMS
        who = (last_res or {}).get("model") or launch_model or (prep_rec or {}).get("model")
        if not who:
            try:
                who = _judge_role_model()
            except Exception:  # noqa: BLE001 - the judge's model is a word of the alert; a store that cannot say it says "unknown"
                who = "unknown"
        try:
            JMS.record(kind, mod, computed_scope, who, [_answer_text(r) for r in given_answers], "; ".join(errs[:4]),
                       scene=req.get("scene"), store=look_store())
        except (OSError, ValueError) as exc:    # the fault is still the loop's end; the stop that was not written is said
            print("judge_beside: the malformed-judge stop could not be written: %s" % exc, file=sys.stderr)
        raise HarnessFault("%s: %s" % (what, "; ".join(errs[:4])))

    while True:
        attempt += 1
        look_id = "LOOK-%s-%s-%d-%s" % (mod, kind, attempt, uuid.uuid4().hex[:6])
        lock_held = False
        prev_holder = None
        live_ev = None
        investigation = []
        try:
            if is_live:
                prev_holder = game_lock.holder(req.get("game") or "ArchBig")
                game_lock.acquire_for_look(req.get("game") or "ArchBig", look_id)
                lock_held = True
                live_ev = gather_live_evidence(scene_contract, bridge, loaded_build, builder_captures=builder_captures)

            manifest = build_room(
                root, commit, mod, kind, room, computed_scope,
                test_table=test_table, bars=bars,
                evidence_files=evidence_files, evidence_roots=evidence_roots,
                extra_allowed=extra_allowed,
            )
            if is_live and evidence_roots:
                for capture in live_ev["captures"]:
                    if capture.get("path"):
                        copied, = copy_evidence_no_links([capture["path"]], evidence_roots, room)
                        capture["path"] = copied
                        manifest["files"].append(copied)
            evidence_payload = live_ev if is_live else {"commit": commit}
            packet = build_packet(req, computed_scope, role_file, bars, evidence_payload, manifest, look_id, room=room)
            if phase_observation is not None:
                packet.update(phase_only=True, bar_acceptance=False, phase_observation=phase_observation)
            if kind in ("live_game", "art", "walk_brief"):
                packet["eye_checks"] = eye_context(root, mod, test_table, computed_scope)
                packet = bound_packet(packet, mod=mod, room=room)

            # Decide fork vs cold start
            can_fork, fork_why = verify_fork_target(prep_rec, work_markers=work_markers, repo_root=root) if prep_rec else (False, "no prepared session")
            fork_sid = prep_rec["session_id"] if can_fork else None
            launch = judge_launch_spec(room, kind, model=(launch_model or (prep_rec or {}).get("model") or _judge_role_model()),
                                       fork_session_id=fork_sid, effort=launch_effort)

            def ask_judge(**kwargs):
                if not is_live:
                    return judge_runner(**kwargs)
                return investigate_before_verdict(judge_runner, **kwargs, bridge=bridge, contract=scene_contract,
                    manifest=manifest, evidence_roots=evidence_roots, rows=investigation, prep_rec=prep_rec, root=root)

            res = ask_judge(packet=packet, launch=launch, attempt=attempt, retry_errors=None)
            sp = fork_spend(res, model=(launch_model or (prep_rec or {}).get("model") or _judge_role_model()))
            spend_tokens = 0 if _is_blind(sp) else sp
            last_spend += spend_tokens

            # Check 0: refused blindness check on the look -> our fault, counts spend on card, retake once then stop
            if res.get("blindness_refused"):
                why_bl = "refused blindness check: %s" % str(res.get("blindness_refused"))
                stopped_rec = _our_fault_stop(look_id, why_bl, spend_tokens)
                if stopped_rec is None:
                    continue
                return stopped_rec

            # Check 1: transcript did not read outside the room (second detector)
            tp = res.get("transcript")
            if tp and os.path.isfile(tp):
                outside = check_look_transcript_in_room(
                    tp, room, reading_list=(prep_rec or {}).get("reading_list") or (), repo_root=root,
                    skip_message_ids=res.get("prep_message_ids") or (),
                )
                if outside:
                    why_out = "read outside room: %s" % ", ".join(outside[:4])
                    stopped_rec = _our_fault_stop(look_id, why_out, spend_tokens)
                    if stopped_rec is None:
                        continue
                    return stopped_rec

            # Check 2: for live_game, tick and scene fingerprint did not move during look
            tick_end = None
            if is_live:
                tick_end = bridge.read_tick()
                fp_end = bridge.scene_fingerprint()
                if tick_end != live_ev["tick_start"] or fp_end != live_ev["scene_fp_start"]:
                    why_mv = "live state moved during look (tick %s->%s, fp %s->%s)" % (
                        live_ev["tick_start"], tick_end, live_ev["scene_fp_start"], fp_end)
                    stopped_rec = _our_fault_stop(look_id, why_mv, spend_tokens)
                    if stopped_rec is None:
                        continue
                    return stopped_rec

            # Check 3: normalize/classify verdict classes, validate contract + fault keys; ask judge ONCE more if malformed.
            rc_map = round_checks(test_table, computed_scope) if (kind == "blind_round" and isinstance(test_table, dict)) else None
            repaired_room_files = []
            room_repairs = 0
            total_reask_spend = 0

            def _prepare_and_check(raw_v, cur_given, reply=None):
                cur_given = dict(cur_given, eye_checks=eye_context(root, mod, test_table, computed_scope)
                                 if kind in ("live_game", "art", "walk_brief") else {},
                                 judge_run=(reply or res).get("session_id") or ("sess-" + look_id),
                                 maker_runs=_collect_maker_sessions())
                norm_v, reclassed = normalize_and_classify_verdict(
                    raw_v, scope=computed_scope, bars=bars, kind=kind, round_checks_map=rc_map,
                )
                norm_v, merged = merge_repeated_clauses(norm_v)
                ev_rep = expand_folder_evidence(norm_v, cur_given) + repair_fault_classes(norm_v) + merged
                v_errs = validate_verdict(norm_v, cur_given)
                return norm_v, reclassed, ev_rep, v_errs

            def _check_second_run(res_next, extra_tok):
                tp2 = res_next.get("transcript")
                out2 = check_look_transcript_in_room(
                    tp2, room, reading_list=(prep_rec or {}).get("reading_list") or (), repo_root=root,
                    skip_message_ids=res_next.get("prep_message_ids") or (),
                ) if tp2 and os.path.isfile(tp2) else []
                why2 = res_next.get("blindness_refused") or (("read outside room: " + ", ".join(out2)) if out2 else "")
                if is_live and (bridge.read_tick() != tick_end or bridge.scene_fingerprint() != live_ev["scene_fp_start"]):
                    why2 = "live state moved during the form repair"
                if why2:
                    return True, _our_fault_stop(look_id, why2, spend_tokens + extra_tok)
                return False, None

            given = live_given(given_builder(packet) if given_builder else look_given(commit, computed_scope, bars, manifest, room, is_live), is_live, live_ev)
            verdict_obj, reclassified, evidence_repaired, errs = _prepare_and_check(res.get("verdict_obj"), given)
            reasked = False
            set_aside = []
            if errs:
                reasked = True
                res2 = ask_judge(packet=packet, launch=launch, attempt=attempt, retry_errors=errs)
                sp2 = fork_spend(res2, model=(launch_model or (prep_rec or {}).get("model") or _judge_role_model()))
                if not _is_blind(sp2):
                    total_reask_spend += sp2
                    last_spend += sp2
                fault_hit, stopped_rec = _check_second_run(res2, total_reask_spend)
                if fault_hit:
                    if stopped_rec is None:
                        continue
                    return stopped_rec
                verdict_obj, reclassified, evidence_repaired, errs = _prepare_and_check(res2.get("verdict_obj"), given, res2)
                if errs:
                    verdict_obj, set_aside, errs = set_aside_malformed(verdict_obj, errs, given)
                if errs:
                    _book(spend_tokens + total_reask_spend, look_id, True)
                    _harness_fault("malformed judge verdict after re-ask", errs, [res, res2], res2)
                res = res2

            # Check 4: on COULD NOT LOOK naming missing commit files, repair the room once and ask again (no fixer).
            retake_outer = False
            while isinstance(verdict_obj, dict) and verdict_obj.get("could_not_look") and room_repairs < CS.setting("judge.room_repairs"):
                missing_paths = []
                for ent in verdict_obj.get("could_not_look") or ():
                    for mp in _extract_missing_paths(ent):
                        if mp not in missing_paths:
                            missing_paths.append(mp)
                rep = repair_room(root, commit, mod, room, missing_paths, manifest)
                if not rep["added"]:
                    break
                room_repairs += 1
                repaired_room_files.extend(rep["added"])
                packet = build_packet(req, computed_scope, role_file, bars, evidence_payload, manifest, look_id, room=room)
                if phase_observation is not None:
                    packet.update(phase_only=True, bar_acceptance=False, phase_observation=phase_observation)
                given = live_given(given_builder(packet) if given_builder else look_given(commit, computed_scope, bars, manifest, room, is_live), is_live, live_ev)
                res_rep = ask_judge(packet=packet, launch=launch, attempt=attempt, retry_errors=None)
                sp_rep = fork_spend(res_rep, model=(launch_model or (prep_rec or {}).get("model") or _judge_role_model()))
                if not _is_blind(sp_rep):
                    total_reask_spend += sp_rep
                    last_spend += sp_rep
                fault_hit, stopped_rec = _check_second_run(res_rep, total_reask_spend)
                if fault_hit:
                    if stopped_rec is None:
                        retake_outer = True
                        break
                    return stopped_rec
                verdict_obj, reclassified, evidence_repaired, errs = _prepare_and_check(res_rep.get("verdict_obj"), given, res_rep)
                set_aside = []
                if errs:
                    verdict_obj, set_aside, errs = set_aside_malformed(verdict_obj, errs, given)
                if errs:
                    _book(spend_tokens + total_reask_spend, look_id, True)
                    _harness_fault("malformed judge verdict after room repair", errs, [res_rep], res_rep)
                res = res_rep
            if retake_outer:
                continue

            judge_ctx = session_context_tokens(res, transcript=res.get("transcript"))
            judge_session = {
                "session_id": ((verdict_obj.get("to_his_eye") or [{}])[0].get("granted_by")
                               if normalize_verdict_word(verdict_obj.get("verdict")) == "TO HIS EYE"
                               else res.get("session_id") or ("sess-" + look_id)),
                "given_packet": True,
                "verdict_returned": True,
                "forked_from": fork_sid,
                **{key: res[key] for key in ("provider", "model", "transcript", "native_transcript", "native_sha256") if key in res},
            }
            if judge_ctx is not None:
                judge_session["context_tokens"] = judge_ctx

            _book(spend_tokens + total_reask_spend, look_id, False)
            verdict_word = normalize_verdict_word(verdict_obj["verdict"])
            calibrated = (calibration_status == "CALIBRATED")
            has_refusals = bool(verdict_obj.get("refusals"))
            starts_fix = (verdict_word == "REFUSE" and has_refusals and calibrated)
            holds_card = (verdict_word == "REFUSE" and has_refusals and calibrated)
            source = fault_source_effect(verdict_obj.get("refusals") or [], is_live) if verdict_word == "REFUSE" else {}
            if source.get("all_test_fault"):
                starts_fix = False          # a TEST FAULT spends no trial of the mod: the instrument is repaired instead
            polish_items = normalize_polish_items(verdict_obj.get("polish") or [])
            polish_lines_written = record_polish_lines(root, mod, look_id, commit, polish_items) if polish_items else []

            record = {
                "look_id": look_id,
                "mod": mod,
                "kind": kind,
                "card": card_name,
                "commit": commit,
                "version": (test_table or {}).get("version"),
                "scope": list(computed_scope),
                "criterion_hashes": {item: RCON.criterion_hash(bars[item]) for item in computed_scope},
                "files": list(manifest["files"]),
                "paths": list(req.get("paths") or ()),
                "mode": launch["mode"],
                "forked_from": fork_sid,
                "fork_fallback_why": None if can_fork else fork_why,
                "judge_session": judge_session,
                "verdict": verdict_word,
                "refusals": verdict_obj.get("refusals") or [],
                "passed": verdict_obj.get("passed") or [],
                "to_his_eye": verdict_obj.get("to_his_eye") or [],
                "could_not_look": verdict_obj.get("could_not_look") or [],
                "later_stage": verdict_obj.get("later_stage") or [],
                "bar_flawed": verdict_obj.get("bar_flawed") or [],
                "polish": polish_items,
                "notes": verdict_obj.get("notes") or [],
                "polish_lines_written": polish_lines_written,
                "repaired_room_files": repaired_room_files,
                "reclassified_refusals": reclassified,
                "reasked_for_contract": reasked,
                "refusals_set_aside": [x for x in set_aside if x.get("refusal") is not None],
                "form_notes": [n for x in set_aside if x.get("refusal") is None for n in x["form_errors"]],
                "evidence_repaired": evidence_repaired,
                "calibration_status": calibration_status,
                "starts_fix": starts_fix,
                "holds_card": holds_card,
                **source,
                "spend_tokens": last_spend,
                "attempts": attempt,
                "void": False,
                "void_reasons": list(void_reasons),
                "at": iso(now),
            }
            if is_live:
                record.update({
                    "game": req.get("game") or "ArchBig",
                    "scene": req.get("scene"),
                    "loaded_build": loaded_build,
                    "mod_list_hash": mod_list_hash,
                    "tick_start": live_ev["tick_start"],
                    "tick_end": tick_end,
                    "scene_fp": live_ev["scene_fp_start"],
                    "investigation": investigation,
                    "investigation_files": retain_investigation(root, mod, look_id, room, investigation),
                    "telemetry_match": {k: (live_ev.get("telemetry") or {}).get(k) for k in ("match", "path", "why")},
                    **({"scene_input":scene_input} if scene_input is not None else {}),
                })
                if phase_observation is not None:
                    record.update(kind="phase_observation", phase_only=True, bar_acceptance=False, phase_observation=phase_observation)
            elif deployed_build:
                record["loaded_build"] = deployed_build
                record["mod_list_hash"] = mod_list_hash
            if (verdict_word == "LATER STAGE" and later_stage_evidence and not record["refusals"]
                    and not record["could_not_look"] and not record["bar_flawed"] and not record["to_his_eye"]):
                # every clause left was classed LATER STAGE (nothing refused, unseen or flawed): the cycle closes when its
                # exit reads met, and the later-stage clauses stay owed at their stage (DirectSun 0.1.0, 2026-12-11)
                try:
                    record.update(later_stage_evidence(verdict_obj))
                except (OpenBlindExit, CouldNotLook) as exc:
                    record["cycle_close_open"] = str(exc)
            if verdict_word in ("PASS", "POLISH") and pass_evidence:
                try:
                    record.update(pass_evidence(verdict_obj))
                except OpenBlindExit as exc:
                    if not open_exit_refuses:
                        raise
                    refusals, unmet_items = open_exit_refusals(
                        mod, record["scope"], bars, test_table, exc,
                    )
                    unmet_set = set(unmet_items)
                    record["verdict"] = "REFUSE"
                    record["refusals"] = refusals
                    record["passed"] = [
                        p for p in (record.get("passed") or ())
                        if (p.get("clause") if isinstance(p, dict) else str(p)) not in unmet_set
                    ]
                    record["later_stage"] = [
                        e for e in (record.get("later_stage") or ())
                        if (e.get("clause") if isinstance(e, dict) else str(e)) not in unmet_set
                    ]
                    record["starts_fix"] = calibrated
                    record["holds_card"] = calibrated
                    record["open_exit"] = True
                    record["open_exit_why"] = list(exc.why)
                    record["open_exit_items"] = list(unmet_items)
                    record["unmet_lane1"] = list(exc.unmet_lane1)
                    starts_fix = calibrated

            if phase_observation is not None:
                record.update(kind="phase_observation", phase_only=True, bar_acceptance=False, phase_observation=phase_observation, starts_fix=False, holds_card=False)
                starts_fix = False

            # SEAL BEFORE ANY EXCHANGE AND BEFORE RELEASING LOCK BACK TO BUILDER
            sealed = seal_verdict(root, mod, record, mod_ledger_seal=on_sealed)
            if on_exchange and starts_fix:
                on_exchange(sealed)
            return sealed
        finally:
            if lock_held:
                game_lock.restore_builder(req.get("game") or "ArchBig", prev_holder, look_id)


# ------------------------------------------------------------------ the judge loop (ticket 3)
def has_concrete_case(refusal):
    """-> (True, "") when a refusal names a concrete input/scene target AND a concrete wrong observed result;
    else (False, why). A finding with no concrete case is polish, not a loop refusal."""
    if not isinstance(refusal, dict):
        return False, "refusal is not an object"
    key = refusal.get("key") if isinstance(refusal.get("key"), dict) else {}
    target = str(key.get("target_id") or "").strip()
    if target.lower() in GENERIC_TARGETS:
        return False, "no concrete input or scene id named (target_id=%r)" % target
    obs = str(refusal.get("observed") or "").strip()
    words = [w for w in re.findall(r"[A-Za-z0-9_]+", obs) if len(w) >= 3]
    if len(words) < 3:
        return False, "no concrete wrong result observed (%r)" % obs
    return True, ""


def fault_key_tuple(refusal):
    """-> (line_item, target_id, fault_class) tuple for exact key comparison (never prose)."""
    key = (refusal or {}).get("key") or {}
    return (
        str(key.get("line_item") or "").strip(),
        str(key.get("target_id") or "").strip(),
        str(key.get("fault_class") or "").strip(),
    )


def challenged_check(target_id, check_ids):
    """-> the id of the check of the test table that a refusal's target_id names, or "". A judge names one check in
    several ways: its id, its id with a suffix after a separator ("T_X:case", "T_X/case"), or its file (when
    `check_ids` is a mapping id -> file). The longest id wins, so "T_X_OFFLINE:case" never reads as "T_X"."""
    target = str(target_id or "").strip()
    best = ""
    for cid in check_ids or ():
        cid = str(cid)
        if cid and len(cid) > len(best) and target.startswith(cid) and (
                len(target) == len(cid) or not (target[len(cid)].isalnum() or target[len(cid)] == "_")):
            best = cid
    if best or not isinstance(check_ids, dict):
        return best
    by_file = sorted(str(cid) for cid, path in check_ids.items() if path and str(path) == target)
    return by_file[0] if by_file else ""


def blind_repair_record(refusals, fix):
    """Only the original cases and regression readings go to the validator, never the fixer's proposed solution."""
    return {"clauses": [r["clause"] for r in refusals],
            "refusals": [{k: r[k] for k in ("clause", "key", "observed", "would_pass", "evidence") if k in r}
                         for r in refusals],
            **{k: fix[k] for k in ("commit", "test_id", "test_ids", "test_command", "red_rc", "green_rc") if k in fix}}


def earlier_reading(readings, test_id):
    """The repair's reading of one earlier test, as {"class": ...}, or None when it gave none. A bare class word
    ("green") is the same reading: a fault of form is repaired here, it does not stop the look (WreckedMachines blind
    round, 2026-12-07T01:09Z: the fixer wrote {"<test>": "green"} and the look ended STOPPED)."""
    reading = readings.get(test_id) if isinstance(readings, dict) else None
    if isinstance(reading, str):
        reading = {"class": reading.strip()}
    return reading if isinstance(reading, dict) else None


def session_context_tokens(session_or_res=None, *, transcript=None, session_id=None):
    """-> context tokens read by the session's last main-thread turn (detached_helper.context_tokens), or None.
    Prefers a readable transcript file, else an explicit integer `context_tokens` stamped on `session_or_res`."""
    import detached_helper as DH

    src = session_or_res if isinstance(session_or_res, dict) else {}
    if src.get("provider") in ("codex", "gemini"):
        # The normalized usage message meters cumulative spend. Context comes
        # only from the provider's measured last native turn, never that total.
        raw = src.get("context_tokens")
        return raw if isinstance(raw,int) and not isinstance(raw,bool) and raw >= 0 else None
    tp = transcript or src.get("transcript")
    if isinstance(tp, str) and tp and os.path.isfile(tp):
        ctx = DH.context_tokens(tp)
        if isinstance(ctx, int) and not isinstance(ctx, bool):
            return ctx
    raw = src.get("context_tokens")
    if isinstance(raw, int) and not isinstance(raw, bool):
        return raw
    if src.get("provider") in ("codex", "gemini"):
        return None
    sid = session_id or src.get("session_id")
    if isinstance(sid, str) and sid:
        found = DH.find_transcript(sid)
        if found and os.path.isfile(found):
            ctx = DH.context_tokens(found)
            if isinstance(ctx, int) and not isinstance(ctx, bool):
                return ctx
    return None


def needs_fresh_fixer(context_tokens, *, limit=None):
    """True when context reaches the current store limit, or the caller's explicit limit."""
    cap = CS.setting("judge.fixer_context_tokens") if limit is None else int(limit)
    return isinstance(context_tokens, int) and not isinstance(context_tokens, bool) and context_tokens >= cap


def fixer_launch_spec(judge_session_id, room, fixer_clone, model=None, base_env=None, *,
                      context_tokens=None, fresh=False):
    """Build the launch spec for the fixer step, with a pool clone added as a second working folder (`--add-dir`).
    Normally resumes the refusing judge's session ONCE; switches to a fresh fixer session (no `--resume`) when
    `fresh` is True or context reaches `judge.fixer_context_tokens` in the control store.
    Refuses if `fixer_clone` is absent or is inside `room`."""
    import role_models as RM
    model = model or RM.model("judge")     # the role's model, read from the store at launch
    native = _provider_launch(room, "fixer", model, clone=fixer_clone)
    use_fresh = bool(native) or bool(fresh) or needs_fresh_fixer(context_tokens)
    if not use_fresh and not judge_session_id:
        raise Refused("fixer step requires the refusing judge's session id")
    if not fixer_clone:
        raise Refused("fixer step requires a pool clone path (a room has no remote and cannot publish)")
    real_room = os.path.realpath(room)
    real_clone = os.path.realpath(fixer_clone)
    if real_clone == real_room or real_clone.startswith(real_room + os.sep):
        raise Refused("fixer clone %s cannot be inside the judge room %s" % (fixer_clone, room))
    if use_fresh:
        fixer_sid = str(uuid.uuid4())
        session_args = ["--session-id", fixer_sid]
        title = JT.title_args("Fresh judge fixer", os.path.basename(os.path.normpath(room)))
    else:
        fixer_sid = judge_session_id
        session_args = ["--resume", judge_session_id]
        title = JT.title_args("Judge's fix", os.path.basename(os.path.normpath(room)))
    argv = native["argv"] if native else [
        "claude", "-p",
        "--model", RL.launch_model(model, base_env),
        *session_args,
        "--add-dir", fixer_clone,
        "--disallowedTools", ",".join(FORBIDDEN_JUDGE_TOOLS),
        "--dangerously-skip-permissions",
        "--output-format", "json",
    ] + EF.effort_args(model) + title
    spec = {
        "argv": argv,
        "env": native["env"] if native else clean_env(base_env, room, "fixer"),
        "cwd": room,
        "clone": fixer_clone,
        "mode": "fresh_fixer" if use_fresh else "fixer",
        "fresh": use_fresh,
        "session_id": fixer_sid,
    }
    if use_fresh:
        spec["escaped_from"] = judge_session_id
        if context_tokens is not None:
            spec["escaped_context_tokens"] = context_tokens
    return spec


def refuse_room_publish(publish_cwd, room):
    """Refuse any `./publish` attempted from a judge room (a fixer publishes only from its pool clone)."""
    real_room = os.path.realpath(room)
    real_cwd = os.path.realpath(publish_cwd)
    if real_cwd == real_room or real_cwd.startswith(real_room + os.sep):
        raise Refused("publish from judge room %s is refused. Path to pass: publish from the fixer's pool clone." % room)
    return True


class FileHold(object):
    """One writer of a file at a time: while a fixer holds a line item, the builder run cannot publish files read by
    that line item; other files publish freely."""

    def __init__(self, store=None):
        self._held = {}     # line_item -> {"fixer": id, "files": set(norm_paths)}
        self.store = store
        self._locks = {}

    @contextlib.contextmanager
    def publication(self, paths, fixer=None):
        """Fence a commit or push against a fixer taking its files in the same interval."""
        if not self.store or not os.path.isdir(self.store):
            self.check_builder_publish(paths, fixer=fixer)
            yield
            return
        with open(os.path.join(self.store, ".lock"), "a", encoding="utf-8") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.check_builder_publish(paths, fixer=fixer)
            yield

    def hold(self, line_item, fixer_id, files):
        norm = {str(p).replace("\\", "/").lstrip("./") for p in (files or ()) if p}
        if self.store:
            os.makedirs(self.store, exist_ok=True)
            # fixer=fixer_id: a file this fixer holds for another line item of its batch is its own file, not a
            # refusal (two clauses on one scene folder ended Ignition's blind look as real_stop, 2026-12-11)
            with self.publication(norm, fixer=fixer_id):
                path = os.path.join(self.store, uuid.uuid4().hex + ".held")
                fh = open(path, "x+", encoding="utf-8")
                try:
                    fcntl.flock(fh, fcntl.LOCK_EX)
                    json.dump({"item": line_item, "fixer": fixer_id, "files": sorted(norm)}, fh)
                    fh.flush()
                except BaseException:
                    fh.close()
                    os.unlink(path)
                    raise
                self._locks[line_item] = (path, fh)
        self._held[line_item] = {"fixer": fixer_id, "files": norm}

    def release(self, line_item):
        self._held.pop(line_item, None)
        if line_item in self._locks:
            path, fh = self._locks.pop(line_item)
            fh.close()
            os.unlink(path)

    def active(self):
        for item, rec in self._held.items():
            yield item, rec
        if not self.store or not os.path.isdir(self.store):
            return
        own = {path for path, _ in self._locks.values()}
        for entry in os.scandir(self.store):
            if not entry.name.endswith(".held") or entry.path in own:
                continue
            try:
                with open(entry.path, encoding="utf-8") as fh:
                    try:
                        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    except BlockingIOError:
                        rec = json.load(fh)
                        yield rec["item"], rec
            except FileNotFoundError:
                continue

    def held_by(self, path):
        norm = str(path).replace("\\", "/").lstrip("./")
        for li, rec in self.active():
            if any(norm in ("", ".", file) or file.startswith(norm.rstrip("/") + "/")
                   or norm.startswith(file.rstrip("/") + "/") for file in rec["files"]):
                return li, rec["fixer"]
        return None, None

    def check_builder_publish(self, paths, fixer=None):
        """-> True when builder may publish `paths`, else raises Refused with path to pass naming held files."""
        blocked = []
        for p in paths or ():
            li, fx = self.held_by(p)
            if li and fx != fixer:
                blocked.append((p, li, fx))
        if blocked:
            detail = ", ".join("%s (held by fixer %s on %s)" % (p, fx, li) for p, li, fx in blocked)
            raise Refused("builder publish held back: %s. Path to pass: publish unheld files now and wait for the "
                          "fixer to release those line items." % detail)
        return True


def _shown_both_ways_by_rc(fix_result):
    """True when the fixer reported its test by exit codes, red_rc non-zero on the judged commit and green_rc 0 on the
    fix, and neither boolean says no. A fixer once named shas in red_on_judged/green_on_fix (LOOK-UtilityCreatures-
    live_game-1-70c4e4, 2026-12-10); its exit codes still show the test both ways."""
    red, green = fix_result.get("red_rc"), fix_result.get("green_rc")
    if fix_result.get("red_on_judged") is False or fix_result.get("green_on_fix") is False:
        return False
    if type(red) is not int or type(green) is not int:
        return False
    return red != 0 and green == 0


def verify_mod_fix(fix_result, room):
    """Verify a fixer's mod fix: must publish from a clone (not room), name a published commit, and have a test that
    was red on the judged commit and is green on the fix."""
    if not isinstance(fix_result, dict):
        raise Refused("fixer returned no fix result")
    pub_from = fix_result.get("published_from")
    if not pub_from:
        raise Refused("fixer must publish from a pool clone (published_from missing)")
    refuse_room_publish(pub_from, room)
    commit = fix_result.get("commit")
    if not (isinstance(commit, str) and re.match(r"^[0-9a-f]{7,40}$", commit)):
        raise Refused("fixer fix must name the published commit sha")
    if not (fix_result.get("red_on_judged") is True and fix_result.get("green_on_fix") is True
            or _shown_both_ways_by_rc(fix_result)):
        raise Refused("mod fix counts only with a test seen red on the judged commit and green on the fix "
                      "(red_on_judged=%r, green_on_fix=%r)" % (fix_result.get("red_on_judged"),
                                                               fix_result.get("green_on_fix")))
    return True


def verify_check_repair(repair_result):
    """Verify a judge's repair of a wrong check or scene: fair check ignoring presented evidence's outcome, showing
    both PASS and FAIL at relevant thresholds."""
    if not isinstance(repair_result, dict):
        raise Refused("check repair returned no result")
    if repair_result.get("evidence_in_hand_determined") is True:
        raise Refused("check repair must ignore whether the presented evidence will pass or fail")
    if not (repair_result.get("pass_at_threshold") is True and repair_result.get("fail_at_threshold") is True):
        raise Refused("repaired check must show both PASS and FAIL at relevant thresholds (pass=%r, fail=%r)"
                      % (repair_result.get("pass_at_threshold"), repair_result.get("fail_at_threshold")))
    return True


def repaired_check_row_counts(row, sealed_verdicts):
    """-> (True, "") when a check/scene row counts for its card's exit; if the builder repaired the check or scene,
    it does NOT count until a sealed PASS look of kind `repaired_check` on that check with both readings passed."""
    if not isinstance(row, dict):
        return False, "row is not a dict"
    if not (row.get("repaired_by") == "builder" or row.get("builder_repaired")):
        return True, ""
    cid = row.get("check") or row.get("test") or row.get("id")
    for v in sealed_verdicts or ():
        if not isinstance(v, dict) or v.get("void") or not v.get("sealed") or v.get("phase_only") or v.get("kind") == "phase_observation":
            continue
        if v.get("kind") != "repaired_check" or v.get("verdict") != "PASS":
            continue
        if cid in (v.get("scope") or ()) or v.get("repaired_check") == cid:
            if v.get("both_readings_shown") is True:
                return True, ""
    return False, "builder-repaired check %s owes a passed repaired_check look with both readings" % cid


def assert_only_judge_writes_pass(actor, verdict_word, writer=None):
    """Only a judge writes PASS or TO HIS EYE; the program, fixer and builder cannot grant either."""
    word = normalize_verdict_word(verdict_word)
    if word not in ("PASS", "TO HIS EYE"):
        return True
    if str(actor or "").lower() in NON_JUDGE_ACTORS or str(actor or "").lower() != "judge":
        raise Refused("only a judge may write a %s verdict; %r cannot write %s" % (word, actor, word))
    if writer is not None and not str(writer).startswith("JUDGE."):
        raise Refused("%s verdict must be written under a JUDGE.<id> writer, not %r" % (word, writer))
    return True


def detect_alternating_turns(history):
    """Detect stop 3: counted work refusals of a version alternate A -> B -> A between two distinct line items and
    the fixes between them changed at least one file in common.
    history: [{"line_item": str, "fix_files": set/list of paths, "outcome"?: word, "round"?: int}, ...] in round order.
    Consecutive entries with the same explicit `round` belong to one batch fix step and never count as alternating
    turns within that round. -> (A, B, sorted_common_files) or None."""
    counted = [r for r in (history or ())
               if FC.read(r.get("outcome", FC.LK.MOD_FAILURE)).counts]
    turns = []
    for r in counted:
        rnd = r.get("round")
        li = r.get("line_item")
        files = set(r.get("fix_files") or ())
        if rnd is not None and turns and turns[-1]["round"] == rnd:
            if li:
                turns[-1]["items"].add(li)
            turns[-1]["files"] |= files
        else:
            turns.append({"round": rnd, "items": {li} if li else set(), "files": files})
    for t0, t1, t2 in zip(turns, turns[1:], turns[2:]):
        common = sorted(t0["files"] & t1["files"])
        if not common:
            continue
        for a in sorted(t0["items"] & t2["items"]):
            for b in sorted(t1["items"]):
                if b != a:
                    return a, b, common
    return None


def _accepts_kwarg(fn, name):
    try:
        params = inspect.signature(fn).parameters.values()
    except (TypeError, ValueError):
        params = ()
    return any(p.kind == inspect.Parameter.VAR_KEYWORD or p.name == name for p in params)


def _next_look_packet(mod, kind, published_sha, touched_items, role_file, bars, room_manifest, look_id):
    """Build the neutral packet for look n+1 on `published_sha`: scope is every line item touched since the last
    judged commit (builder changes included), and NEVER names any Problem of the look before."""
    return {
        "look_id": look_id,
        "mod": mod,
        "kind": kind,
        "commit": published_sha,
        "role_file": role_file,
        "scope": list(touched_items),
        "bars": {k: bars[k] for k in touched_items if isinstance(bars, dict) and k in bars},
        "room": room_manifest["room"] if isinstance(room_manifest, dict) else None,
        "files": list(room_manifest.get("files") or ()) if isinstance(room_manifest, dict) else [],
    }


def run_judge_loop(
    root,
    mod,
    kind,
    initial_commit,
    initial_scope,
    room,
    role_file,
    bars,
    look_fn,
    mod_fixer_fn=None,
    check_repair_fn=None,
    earlier_tests_fn=None,
    class_red_test_fn=None,
    neutral_fixer_fn=None,
    alarm_fn=None,
    touched_since_fn=None,
    file_holds=None,
    line_item_files=None,
    prep_rec=None,
    fixer_clone=None,
    work_markers=(),
    prior_bar_refusals=None,
    max_dead_forks=None,
    model="opus",
    check_ids=(),
):
    """Run the judge loop for a version's scope (no count of rounds ends it!).
    Stops on a line item ONLY at:
    - first PASS (done!),
    - stop 1: a fix turns red an earlier fix's test and the fixer classes it a real return (stops BOTH line items),
    - stop 2: the same fault key (line_item, target_id, fault_class) comes back after a fix claimed to repair it.
      In a blind_round look, a key whose target_id is a check id of the test table (`check_ids`) names the check under
      challenge, not an input. Each check gets one planted-fault pass, then validation of the original repair case.
      A refusal of that repaired check stops its bar instead of starting another hunt. `challenged_check` reads
      the id, the id with a suffix, or its file. Earlier regression tests still decide a real return (stop 1).
    - stop 3: refusals alternate A -> B -> A and the fixes between them changed a file in common (stops BOTH),
    - a finding with no concrete case after one re-ask (recorded as polish; no fix, no new look).
    At `judge.bar_refusals` refusals of one bar in one version (counted across PASS), the bar's
    criterion goes to `neutral_fixer_fn` and raises REFUSAL_NOTHING_COULD_EVER_PASS; if read sound, the loop goes on.
    A dead fork (process killed/died) is classed through failure_class (KILLED), spends no trial/round, and forks again.
    Only a judge's PASS completes a look."""
    max_dead_forks = CS.setting("judge.dead_forks") if max_dead_forks is None else int(max_dead_forks)
    active = list(initial_scope)
    commit = initial_commit
    holds = file_holds if file_holds is not None else FileHold()
    item_files = line_item_files or {}
    bar_refusals = dict(prior_bar_refusals or {})
    repaired_keys = {}          # line_item -> set of fault_key_tuple already claimed repaired
    check_repairs = set()       # check ids already repaired in this blind round, including shared checks
    blind_repairs = []          # original refusal cases and regression commands for the fresh validator
    open_exit_reran = set()     # {(line_item, commit)} already settled by a no-edit rerun on that commit
    earlier_fix_tests = []      # [{"line_item", "test_id", "commit"}]
    refusal_history = []        # [{"line_item", "fix_files"}]
    stopped = {}                # line_item -> why
    passed = set()
    polish = []
    could_not_look_items = []
    later_stage_items = []
    later_stage_ids = set()
    bar_flawed_items = []
    needs_conductor = []
    alarms = []
    neutral_reads = []
    neutral_unread = set()      # bars whose neutral read came back UNREAD: asked again at their next refusal
    looks = []
    rounds = 0
    dead_readings = []
    resumed_sessions = set()

    def _consume_non_refusal_buckets(src, scope_items):
        for p_note in normalize_polish_items(src.get("polish") or ()):
            polish.append(p_note)
        for p_item in src.get("passed") or ():
            c_id = p_item.get("clause") if isinstance(p_item, dict) else str(p_item)
            if c_id in scope_items:
                passed.add(c_id)
        for ent in src.get("later_stage") or ():
            if not isinstance(ent, dict):
                ent = {"clause": str(ent), "stage": "in_game", "why": "decided by a later stage"}
            cid = str(ent.get("clause") or "")
            if cid and cid in scope_items:
                later_stage_ids.add(cid)
            later_stage_items.append(ent)
        for ent in src.get("could_not_look") or ():
            if not isinstance(ent, dict):
                ent = {"clause": str(ent), "why": "room lacks required input"}
            cid = str(ent.get("clause") or "")
            could_not_look_items.append(ent)
            if cid and cid in scope_items:
                stopped[cid] = "COULD NOT LOOK: %s" % (ent.get("why") or "room lacks required input")
        for ent in src.get("bar_flawed") or ():
            if not isinstance(ent, dict):
                ent = {"clause": str(ent), "criterion_verdict": "flawed", "why": "bar criterion is flawed"}
            cid = str(ent.get("clause") or "")
            bar_flawed_items.append(ent)
            if cid and cid in scope_items:
                if neutral_fixer_fn:
                    nf_res = neutral_fixer_fn(cid, ent, list(looks))
                    neutral_reads.append({"bar": cid, "result": nf_res})
                msg = "%s: bar %s classed BAR FLAWED (criteria repair route): %s" % (
                    mod, cid, ent.get("why") or "flawed criterion")
                passed.discard(cid)
                stopped[cid] = msg
                needs_conductor.append(msg)

    while active:
        scope_now = [li for li in active if li not in stopped and li not in passed and li not in later_stage_ids]
        if not scope_now:
            break
        # Verify fork vs cold start (never reuse a session that saw a packet or acted as fixer)
        can_fork, _why = verify_fork_target(prep_rec, work_markers=work_markers, repo_root=root) if prep_rec else (False, "")
        mode = "fork" if can_fork else "cold"
        look_id = "LOOP-%s-%d-%s" % (mod, rounds + 1, uuid.uuid4().hex[:6])
        pkt = _next_look_packet(mod, kind, commit, scope_now, role_file, bars, {"room": room, "files": []}, look_id)
        if kind == "blind_round" and blind_repairs:
            pkt["blind_repairs"] = list(blind_repairs)

        res = look_fn(packet=pkt, mode=mode, commit=commit, round_no=rounds + 1, retry_concrete=False)
        # Dead fork: process died -> void, spends NO trial/round, fork again
        if isinstance(res, dict) and (res.get("dead") or res.get("status") == "killed"):
            dead_readings.append(FC.read(FC.KILLED, str(res.get("why") or "fork process died")))
            _counted, skipped = FC.count(dead_readings)
            if skipped.get(FC.KILLED, 0) > max_dead_forks:
                needs_conductor.append("dead forks exceeded safety guard (%d) on %s" % (max_dead_forks, mod))
                break
            continue

        rounds += 1
        actor = res.get("actor", "judge")
        writer = res.get("writer") or ("JUDGE.%s" % look_id)
        verdict = normalize_verdict_word(res.get("verdict"))
        assert_only_judge_writes_pass(actor, verdict, writer=writer)

        looks.append({"round": rounds, "look_id": look_id, "commit": commit, "scope": list(scope_now),
                      "mode": mode, "verdict": verdict, "packet": pkt})

        if verdict in ("PASS", "POLISH"):
            _consume_non_refusal_buckets(res, scope_now)
            for li in scope_now:
                if li not in later_stage_ids and li not in stopped:
                    passed.add(li)
            active = [li for li in active if li not in passed and li not in stopped and li not in later_stage_ids]
            continue

        if verdict == "TO HIS EYE":
            # The look completed, but only his walk can pass these bars.
            for entry in res.get("to_his_eye") or []:
                li = entry.get("clause")
                if li in scope_now:
                    later_stage_ids.add(li)
                    later_stage_items.append({"clause": li, "stage": "his_walk", "why": entry.get("question"),
                                              "to_his_eye": entry})
            for entry in res.get("passed") or []:
                li = entry.get("clause") if isinstance(entry, dict) else entry
                if li in scope_now and li not in later_stage_ids:
                    passed.add(li)
            if any(li not in passed and li not in later_stage_ids for li in scope_now):
                raise Refused("TO HIS EYE leaves judged scope unaccounted for")
            active = [li for li in active if li not in passed and li not in stopped and li not in later_stage_ids]
            continue

        if verdict == "LATER STAGE":
            _consume_non_refusal_buckets(res, scope_now)
            for li in scope_now:
                if li not in passed and li not in later_stage_ids and li not in stopped:
                    later_stage_ids.add(li)
                    later_stage_items.append({"clause": li, "stage": "in_game", "why": "decided by a later stage"})
            active = [li for li in active if li not in passed and li not in stopped and li not in later_stage_ids]
            continue

        if verdict == "COULD NOT LOOK":
            _consume_non_refusal_buckets(res, scope_now)
            for li in scope_now:
                if li not in passed and li not in later_stage_ids and li not in stopped:
                    stopped[li] = "COULD NOT LOOK: room lacks required input"
            active = [li for li in active if li not in passed and li not in stopped and li not in later_stage_ids]
            continue

        if verdict == "BAR FLAWED":
            _consume_non_refusal_buckets(res, scope_now)
            for li in scope_now:
                if li not in passed and li not in later_stage_ids and li not in stopped:
                    ent = {"clause": li, "criterion_verdict": "flawed", "why": "bar criterion is flawed"}
                    bar_flawed_items.append(ent)
                    if neutral_fixer_fn:
                        nf_res = neutral_fixer_fn(li, ent, list(looks))
                        neutral_reads.append({"bar": li, "result": nf_res})
                    msg = "%s: bar %s classed BAR FLAWED (criteria repair route)" % (mod, li)
                    stopped[li] = msg
                    needs_conductor.append(msg)
            active = [li for li in active if li not in passed and li not in stopped and li not in later_stage_ids]
            continue

        if verdict != "REFUSE":
            raise Refused("unexpected verdict word in judge loop: %r" % verdict)
        if res.get("starts_fix") is False:
            for li in scope_now:
                stopped[li] = ("the judge classed every refusal TEST FAULT: the instrument is repaired, no trial of the mod"
                               if res.get("all_test_fault") else "the judge brief is not calibrated")
            break

        refusals = list(res.get("refusals") or ())
        # Check concrete case on each refusal; re-ask judge ONCE if any lacks a concrete case
        lacking = [r for r in refusals if not has_concrete_case(r)[0]]
        if lacking:
            res_retry = look_fn(packet=pkt, mode=mode, commit=commit, round_no=rounds, retry_concrete=True)
            retry_v = normalize_verdict_word((res_retry or {}).get("verdict")) if isinstance(res_retry, dict) else ""
            if retry_v in ("PASS", "POLISH"):
                assert_only_judge_writes_pass(
                    res_retry.get("actor", "judge"), "PASS",
                    writer=res_retry.get("writer") or ("JUDGE.%s" % look_id),
                )
                _consume_non_refusal_buckets(res_retry, scope_now)
                for li in scope_now:
                    if li not in later_stage_ids and li not in stopped:
                        passed.add(li)
                active = [li for li in active if li not in passed and li not in stopped and li not in later_stage_ids]
                continue
            if retry_v == "REFUSE":
                refusals = list(res_retry.get("refusals") or ())
                res = res_retry
            concrete = []
            vague_lis = set()
            for r in refusals:
                li_r = (r.get("key") or {}).get("line_item") or r.get("clause")
                ok_c, why_c = has_concrete_case(r)
                if ok_c:
                    concrete.append(r)
                else:
                    polish.append({"line_item": li_r, "observed": r.get("observed"), "why": why_c})
                    if li_r:
                        vague_lis.add(li_r)
            concrete_lis = {(r.get("key") or {}).get("line_item") or r.get("clause") for r in concrete}
            for li_v in vague_lis - concrete_lis:
                stopped[li_v] = "recorded as polish (no concrete case)"
            refusals = concrete
            if not refusals:
                # Everything was polish with no concrete case -> no fix, no new look
                for li in scope_now:
                    stopped.setdefault(li, "recorded as polish (no concrete case)")
                break

        # Consume passed, polish, later_stage, could_not_look and bar_flawed items in a mixed verdict
        passed_src = res_retry if (lacking and retry_v == "REFUSE") else res
        _consume_non_refusal_buckets(passed_src, scope_now)

        # Pre-check each concrete refusal (standing count, Stop 2, Stop 3), then batch surviving refusals into ONE
        # fix step for the refusing judge (never repeatedly resuming the same judge session once per refusal).
        new_commit = commit
        mod_batch = []          # [(li, fkey, ref)]
        check_batch = []        # [(li, fkey, ref)]
        for ref in refusals:
            li = (ref.get("key") or {}).get("line_item") or ref.get("clause")
            if li in stopped:
                continue
            fkey = fault_key_tuple(ref)
            # The store decides when a bar's refusal count calls the neutral fixer and alarm.
            bar_refusals[li] = int(bar_refusals.get(li, 0)) + 1
            at_limit = bar_refusals[li] == CS.setting("judge.bar_refusals")
            if at_limit or li in neutral_unread:
                if at_limit:
                    alarm_why = "refusal %d of bar %s in version on %s" % (bar_refusals[li], li, mod)
                    alarms.append({"id": "REFUSAL_NOTHING_COULD_EVER_PASS", "bar": li, "why": alarm_why})
                    if alarm_fn:
                        alarm_fn(li, alarm_why)
                nf_verdict = "sound"
                if neutral_fixer_fn:
                    nf_res = neutral_fixer_fn(li, ref, list(looks))
                    neutral_reads.append({"bar": li, "result": nf_res})
                    nf_verdict = (nf_res or {}).get("criterion_verdict", "sound") if isinstance(nf_res, dict) else str(nf_res)
                    if isinstance(nf_res, dict) and nf_res.get("unread"):
                        # an UNREAD read is neither sound nor flawed: nothing stops, and the next refusal of the bar asks again
                        neutral_unread.add(li)
                        nf_verdict = "sound"
                    else:
                        neutral_unread.discard(li)
                if nf_verdict != "sound":
                    msg = "%s: neutral fixer read criterion %s at refusal %d (%s)" % (mod, nf_verdict, bar_refusals[li], li)
                    passed.discard(li)
                    stopped[li] = msg
                    needs_conductor.append(msg)
                    continue

            # Stop 2: the exact same fault key came back after an earlier fix claimed to repair it
            # (or an open-exit refusal came back on the same bar and commit after a no-edit rerun)
            is_open_exit = bool(ref.get("open_exit")) or fkey[2].startswith("open_blind_exit")
            check_named = challenged_check(fkey[1], check_ids) if kind == "blind_round" and not is_open_exit else ""
            names_a_check = bool(check_named)
            if names_a_check and check_named in check_repairs:
                msg = ("%s: repaired check %s of bar %s was refused during validation (%s); "
                       "the blind round does not hunt this check again" % (mod, check_named, li, fkey[1]))
                passed.discard(li)
                stopped[li] = msg
                needs_conductor.append(msg)
                continue
            if (not names_a_check and fkey in repaired_keys.get(li, set())) or (
                    is_open_exit and (li, commit) in open_exit_reran):
                msg = (("%s: open blind exit returned on %s at %s after rerun settlement" % (mod, li, commit[:12]))
                       if (is_open_exit and (li, commit) in open_exit_reran)
                       else ("%s: fault key %s returned on %s after an earlier fix claimed to repair it"
                             % (mod, fkey, li)))
                passed.discard(li)
                stopped[li] = msg
                needs_conductor.append(msg)
                continue

            # Stop 3: two line items take turns (A -> B -> A) and the fixes between them changed a file in common
            alt = detect_alternating_turns(refusal_history + [{"line_item": li, "fix_files": set(), "round": rounds}])
            if alt:
                a_li, b_li, common = alt
                msg = ("%s: line items %s and %s took turns (A->B->A) on shared file(s) %s"
                       % (mod, a_li, b_li, ", ".join(common)))
                passed.discard(a_li)
                passed.discard(b_li)
                stopped[a_li] = msg
                stopped[b_li] = msg
                needs_conductor.append(msg)
                continue

            cver = str(ref.get("criterion_verdict") or "sound").lower()
            if cver in ("flawed", "unattainable"):
                check_batch.append((li, fkey, ref))
            else:
                mod_batch.append((li, fkey, ref))

        mod_batch = [row for row in mod_batch if row[0] not in stopped]
        check_batch = [row for row in check_batch if row[0] not in stopped]

        js = res.get("judge_session") if isinstance(res.get("judge_session"), dict) else {}
        jsid = js.get("session_id") or res.get("session_id") or ("sess-" + look_id)
        jctx = session_context_tokens(js, transcript=res.get("transcript"), session_id=jsid)

        def _take_fixer_launch(clone_path):
            already = jsid in resumed_sessions
            spec = fixer_launch_spec(jsid, room, clone_path, model=model, context_tokens=jctx, fresh=already)
            if not spec["fresh"]:
                resumed_sessions.add(jsid)
            return spec

        # Sound refusals -> ONE fix step; the store decides whether the fixer needs fresh context.
        if mod_batch:
            if mod_fixer_fn is None:
                raise Refused("mod_fixer_fn required for sound refusal")
            clone = fixer_clone() if callable(fixer_clone) else fixer_clone
            fspec = _take_fixer_launch(clone or os.path.join(root, "_fixer_clone"))
            fixer_id = fspec["session_id"]
            held_items = []
            try:
                for li, _fkey, _ref in mod_batch:
                    if li not in held_items:
                        paths = item_files(li, new_commit) if callable(item_files) else item_files.get(li, ())
                        holds.hold(li, fixer_id, paths)
                        held_items.append(li)
                kwargs = {
                    "refusal": mod_batch[0][2],
                    "launch": fspec,
                    "judge_session_id": fixer_id,
                    "commit": new_commit,
                }
                if _accepts_kwarg(mod_fixer_fn, "refusals"):
                    kwargs["refusals"] = [r for _, _, r in mod_batch]
                fix = mod_fixer_fn(**kwargs)
                all_open_exit = all(bool(r.get("open_exit")) for _, _, r in mod_batch)
                is_rerun = all_open_exit and isinstance(fix, dict) and fix.get("rerun") is True
                if not is_rerun:
                    verify_mod_fix(fix, room)
            finally:
                for li in held_items:
                    holds.release(li)

            new_commit = fix.get("commit") or new_commit
            changed = [] if is_rerun else list(fix.get("changed_files") or ())
            batch_lis = []
            for li, fkey, _ref in mod_batch:
                repaired_keys.setdefault(li, set()).add(fkey)
                chk = challenged_check(fkey[1], check_ids) if kind == "blind_round" and not _ref.get("open_exit") else ""
                if chk and not is_rerun:
                    check_repairs.add(chk)
                if is_rerun:
                    open_exit_reran.add((li, new_commit))
                if li not in batch_lis:
                    batch_lis.append(li)
                    if not is_rerun:
                        refusal_history.append({"line_item": li, "fix_files": set(changed), "round": rounds})

            # Stop 1: check earlier fix tests on new_commit
            broke = False
            if not is_rerun and earlier_fix_tests and earlier_tests_fn:
                red_raw = earlier_tests_fn(new_commit, list(earlier_fix_tests))
                red_earlier = red_raw if isinstance(red_raw, list) else []
                for et in red_earlier:
                    cls = class_red_test_fn(et, fix) if class_red_test_fn else {"class": "real_return"}
                    if (cls or {}).get("class") == "wrong_test":
                        # Earlier test is wrong for the new behaviour: repair check & show both outcomes; stop nothing!
                        verify_check_repair(cls)
                    else:
                        other_lis = [et["line_item"]] + [x for x in (et.get("line_items") or ()) if x != et["line_item"]]
                        msg = ("%s: fix for %s on %s broke earlier fix's test %s for %s (real return)"
                               % (mod, ",".join(batch_lis), new_commit[:12], et.get("test_id"), ",".join(other_lis)))
                        for s_li in batch_lis + other_lis:
                            passed.discard(s_li)
                            stopped[s_li] = msg
                        needs_conductor.append(msg)
                        broke = True

            if not is_rerun and not broke:
                if kind == "blind_round":
                    check_refs = [r for _, fkey, r in mod_batch
                                  if not r.get("open_exit") and challenged_check(fkey[1], check_ids)]
                    if check_refs:
                        blind_repairs.append(blind_repair_record(check_refs, fix))
                tids = [t for t in (fix.get("test_ids") or ()) if isinstance(t, str) and t]
                if isinstance(fix.get("test_id"), str) and fix["test_id"] and fix["test_id"] not in tids:
                    tids.insert(0, fix["test_id"])
                for tid in tids:
                    earlier_fix_tests.append({
                        "line_item": batch_lis[0], "line_items": list(batch_lis),
                        "test_id": tid, "commit": new_commit,
                    })

        # Flawed/unattainable refusals -> ONE check-repair step; fresh after mod_batch or the store context line.
        if check_batch:
            if check_repair_fn is None:
                raise Refused("check_repair_fn required for criterion_verdict=%s"
                              % str(check_batch[0][2].get("criterion_verdict") or "flawed").lower())
            ckw = {"refusal": check_batch[0][2], "judge_session": res.get("judge_session")}
            if _accepts_kwarg(check_repair_fn, "refusals"):
                ckw["refusals"] = [r for _, _, r in check_batch]
            if _accepts_kwarg(check_repair_fn, "launch"):
                clone = fixer_clone() if callable(fixer_clone) else fixer_clone
                ckw["launch"] = _take_fixer_launch(clone or os.path.join(root, "_fixer_clone"))
            rep = check_repair_fn(**ckw)
            verify_check_repair(rep)
            if rep.get("commit"):
                new_commit = rep["commit"]
            if kind == "blind_round":
                check_refs = [r for _, fkey, r in check_batch if challenged_check(fkey[1], check_ids)]
                check_repairs.update(challenged_check(fault_key_tuple(r)[1], check_ids) for r in check_refs)
                if check_refs:
                    blind_repairs.append(blind_repair_record(check_refs, rep))

        # Prepare scope for look n+1 on the published commit (including any builder changes landed beside the fix)
        prev_commit = commit
        commit = new_commit
        remaining = [li for li in active if li not in passed and li not in stopped and li not in later_stage_ids]
        if touched_since_fn and commit != prev_commit:
            extra_raw = touched_since_fn(prev_commit, commit)
            extra_touched = extra_raw if isinstance(extra_raw, (list, tuple, set)) else ()
            for li in extra_touched:
                if li not in stopped and li not in later_stage_ids:
                    passed.discard(li)
                    if li not in remaining:
                        remaining.append(li)
        active = remaining

    return {
        "mod": mod,
        "commit": commit,
        "rounds": rounds,
        "dead_forks": len(dead_readings),
        "passed": sorted(passed),
        "stopped": stopped,
        "polish": polish,
        "could_not_look": could_not_look_items,
        "later_stage": later_stage_items,
        "bar_flawed": bar_flawed_items,
        "needs_conductor": needs_conductor,
        "alarms": alarms,
        "neutral_reads": neutral_reads,
        "bar_refusals": bar_refusals,
        "looks": looks,
    }


JUDGE_INSTRUCTIONS = """You are the independent judge. Read only the listed room and use only the scope in the program's packet.
Judge the work against the bar and its evidence. A Problem requires a concrete input and wrong observable result.
In a live_game look you can investigate the standing game before deciding. Return only
{"investigate":[{"op":"read","tool":"jawa/thing_read","args":{"rect":"1,2,3,4","members":"Position"},
"hypothesis":"the object is at the wrong cell"}]} with no verdict. The program returns another packet with your
requests and observations in evidence.investigation; ask again to test another hypothesis, or give your verdict.
Other operations: {"op":"state","name":"map"} (or a committed capture/thing-read/comp-read name),
{"op":"capture","name":"a committed capture"} or {"op":"capture","rect":[x,z,width,height]}, and
{"op":"telemetry"}. Each request can carry your hypothesis. Capture paths and JSON readings appear in files;
read them in the room and cite them in your verdict. An error is unavailable evidence, never proof of a mod fault.
Read tools and allowed args: rimworld/get_game_info and jawa/map_info (no args); jawa/list_things
(rect,defName,includePawns,limit); jawa/thing_read (rect,defName,members,limit); jawa/map_comp_read
(comp,members,depth,limit). Arguments use the bridge's documented types; inspect the copied tool source when needed.
Access is read-only: no driving, changing, loading, tick stepping, file paths or builder notes. The builder's reasoning
is absent. Stop requesting evidence once the scope is decided. The program enforces access and seals your own evidence
with your verdict (investigation_read, investigate_before_verdict, retain_investigation).
Return only a JSON object with verdict PASS, REFUSE, COULD NOT LOOK, LATER STAGE, BAR FLAWED, POLISH or TO HIS EYE, and the arrays
refusals, passed, could_not_look, later_stage, bar_flawed, polish and to_his_eye (omit or leave empty any unused array).
Every bar of the scope is in exactly one of passed, refusals, could_not_look, later_stage, bar_flawed or to_his_eye:
- passed: a bar that passes. A passed entry has clause (a bar id) and evidence paths. A PASS or POLISH names every bar
  of the scope it passes in passed, each with its evidence paths.
- refusals: ONLY a real fault of the mod or its check. Use verdict REFUSE only when refusals is non-empty. Each listed
  file is an evidence path of a refusal or a passed entry; a file is never a clause. For each refusal give clause (the
  bar id from the packet, exactly), criterion_hash (from the packet), evidence paths, observed (quote the words of that
  evidence), would_pass (the result that would pass), criterion_verdict, criterion_why (one sentence), smallest_fix
  (what, attainable (yes or no), cost), and key (line_item (the clause again), target_id, fault_class).
  criterion_verdict judges the bar, not the work: sound (the bar is right and the work misses it), flawed or
  unattainable. cost is one of edit, rerun, new instrument or owner.
  Each refusal also gives grounds ("bar" or "player"), and with bar the bar_quote (the bar's words that are not met,
  quoted exactly from the packet's bar), with player the player_sees (one sentence: what a player would notice and
  mind in play). The program records a refusal with neither as a note that decides nothing.
- could_not_look (COULD NOT LOOK): the room lacks a check's input or the check cannot build or run here (an apparatus
  fault, never a mod fault). Give clause (bar id), missing (list of missing repo-relative paths, if known), why (one
  sentence quoting the error) and optional evidence. The program repairs the room and asks again; never put this in refusals.
- later_stage (LATER STAGE): the bar requires evidence that only a later stage gives (such as a live game scene or the
  owner's walk in an offline look). Give clause (bar id), stage (e.g. in_game or his_walk), why (one sentence) and
  optional evidence. The stage hands this to that later stage as owed work; never put this in refusals.
- bar_flawed (BAR FLAWED): the bar's own text is flawed (only its id, or contradicts another bar). Give clause (bar id),
  criterion_verdict (flawed or unattainable), why (one sentence) and optional evidence. This goes to criteria repair,
  never to the mod fixer.
- polish (POLISH): non-blocking tweaks, naming nits or minor suggestions that must never hold up a bar. Class polish
  separately and keep it out of the refusals. Give clause (optional bar id), file (optional repo-relative path) and
  what (one plain sentence; written as one line on version/polish.md). A bar with only polish still goes in passed.
- to_his_eye (TO HIS EYE): only when the packet's eye_checks names the check, every program reading passes,
  no error or unresolved cause remains, and only taste, tuning, art or behaviour needs a brief human look.
  Never use this outcome to stop debugging. Give check, clause, category, one yes-or-no question, measured,
  leaning (your own), reason (why a brief look decides), runs, hours, look_seconds (less than 60), and pictures.
  The program checks the recorded readings and refuses a grant by a maker of the check or scene. Use the
  TO HIS EYE verdict with the other decided bars in passed. His walk still decides the bar and version.
Give no verdict when the evidence cannot be read.
A program checks the form of your answer against these rules (judge_beside.validate_verdict). When the form is wrong,
the program asks you once more and names each fault. A second malformed answer stops every look of this judge kind on
these checks until the Conductor lifts the stop, and the look decides nothing.
The quiet reading of the game's site is the packet's evidence.site (state, breaches, excused, unread): the program
refuses a look whose site was not quiet before you are started, so an interferer you see that it does not list is a
finding of the reading; name it in could_not_look.
In a live_game look every refusal also gives fault_source, one of MOD FAULT, TEST FAULT or CANNOT TELL, and
fault_source_why (one sentence). TEST FAULT means the staging, the instrument, the harness or the timing made the
result, not the mod: give test_fault_kind (staging, instrument, harness or timing). CANNOT TELL gives missing_fact
(the fact that would decide it). The packet's evidence.telemetry is the program's record of the scene run that staged
what you see: each step's wall time and ticks, the time the game stood paused, each failed bridge call, the staged
things found or missing at their cells, the site's breaches, new Player.log errors and the first fault, and its
reading (TEST FAULT with its facts, NO TEST FAULT SEEN, or CANNOT TELL with what was unread). A MOD FAULT against a
TEST FAULT reading names in fault_source_why the fact's key that it overrules and why. A TEST FAULT spends no trial of
the mod: the check or its staging is repaired.
""" + RG.RULE_TEXT + """
A blind_round look comes before the live pass. It judges the checks of each bar, not the finished game. The packet's
round_checks names, for each bar, the checks judged in this look (they run offline) and the checks of a later card
(the live scenes). Judge whether the checks of this look would go red on code that breaks the part of the bar that
they decide. A live run is not owed in a blind_round look: its absence is never a refusal. A bar with no check judged
in this look has nothing to challenge here: put it in later_stage (LATER STAGE), with the test table as its evidence.
A bar decided by a live scene stays LATER STAGE even when it has an offline guard. Do not hunt that guard here.
For pure logic, run the full round with one planted-fault pass per check. The packet's evidence.blind_repairs lists
checks already repaired in this round, their original refusal cases and regression commands. Validate those cases
on the published fix and preserve correct results; do not hunt new holes in a repaired check. Checks not yet
challenged still get their one pass. A failed repair validation is a refusal, never a new hunt.
The room also holds support files (code, defs, data and assemblies under src/ that files does not list): they are there
so that the checks run, and you judge only the listed files against the bars.
A path ending in "/" in files is a folded folder (files_folded gives its file count): use Glob/Read inside it, and cite
that folder once instead of listing every file inside it.
"""


def look_store():
    import detached_helper as DH
    return os.environ.get("RM_CARDS_LOOK_STORE") or os.path.join(DH.state_dir(), "judge_looks")


def look_rooms():
    """The folder that judges' rooms are made in: the look store, or the Linux disk when the store is on a Windows
    drive. The records stay in the store. Measured 2026-12-11: DirectSun's room with its support tree (14,555 files,
    307 MB) built in 619 s under /mnt/d and in 12.2 s on the Linux disk. Both machines hold the same home folder, so
    a remote judge's room is carried to the same path (judge_remote.py)."""
    store = look_store()
    if store.startswith(os.sep + "mnt" + os.sep):
        return os.path.expanduser("~/rm/runs/judge_rooms")
    return store


def _room_parent(mod, kind):
    parent = os.path.join(look_rooms(), mod, kind)
    os.makedirs(parent, mode=0o700, exist_ok=True)
    return parent


def state_dir(mod, game, scene, state):
    """-> where the kept evidence of an earlier state of a live scene lives (LiveEvidence.save_state), under the look
    store: one folder per mod, game, scene and state, replaced by each new capture."""
    return os.path.join(look_store(), mod, "states", str(game), scene, state)


def published_commit(root, sha):
    if not re.fullmatch(r"[0-9a-f]{7,40}", sha or ""):
        raise Refused("a look requires a git commit sha")
    commit = _git(root, "rev-parse", "--verify", sha + "^{commit}")
    if _is_blind(commit) or _is_blind(_git(root, "merge-base", "--is-ancestor", sha, "origin/main")):
        raise Refused("look commit %s must be on origin/main in this clone" % sha)
    return commit.decode().strip()


def _commit_json(root, commit, path):
    data = git_show_bytes(root, commit, path)
    if _is_blind(data):
        raise CouldNotLook(data.cause)
    try:
        return json.loads(data)
    except ValueError as exc:
        raise CouldNotLook("%s at %s: %s" % (path, commit[:12], exc)) from exc


def round_checks(table, scope):
    """-> {bar: {"judged_in_this_look": [check ids], "a_later_card": [check ids]}} for each bar of `scope`: the checks
    that a blind_round look judges (offline deciders of bars that prove offline) and the rest of its deciders,
    which a later card runs. A live-decided bar's offline guard is not hunted. Read from the test table only, never from words of
    the builder."""
    import maturation as M
    tests = (table or {}).get("tests") or {}
    out = {}
    for bar in (table or {}).get("bars") or ():
        if not isinstance(bar, dict) or bar.get("id") not in scope:
            continue
        dec = [str(t) for t in bar.get("decides") or ()]
        off = bar.get("offline_decides")
        if isinstance(off, list):
            off = [str(t) for t in off]
        else:
            off = [t for t in dec if str((tests.get(t) or {}).get("stage", bar.get("proves_at"))) in M.OFFLINE_PROVES]
        if str(bar.get("proves_at")) not in M.OFFLINE_PROVES:
            off = []
        out[bar["id"]] = {"judged_in_this_look": off, "a_later_card": [t for t in dec if t not in off]}
    return out


def _prior_look_passes(root, mod, kind, version=None, *, exclude_cycle_pass_at=None, scene_input=None):
    """-> {line_item: {verdict, commit, loaded_build?, mod_list_hash?}} from earlier valid sealed non-void
    looks of `kind` in `version/previous/<v>/judge_looks/verdicts.jsonl` and `version/judge_looks/verdicts.jsonl`.
    For `blind_round`, only looks of the same version count (a previous version's blind round does not skip a bar
    that is new or changed in this version's round; untouched bars from the previous version are already excluded
    by round_scope)."""
    import overmeasure as OM

    vd = os.path.join(root, "design", "concepts", mod, "version")
    cur_k = OM._vkey(version) if version else None
    rows = []
    if kind != "blind_round":
        prev = os.path.join(vd, "previous")
        for v in OM._previous_versions(vd, version):
            p = os.path.join(prev, v, OM.SEALED_LOOKS_REL)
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
                        rows.append(rec)
    rows.extend(read_sealed_verdicts(root, mod))
    prior = {}
    for rec in rows:
        if rec.get("void") or rec.get("kind") != kind or not valid_seal(rec):
            continue
        rec = with_scene_input_now(root, mod, rec)
        if scene_input is not None and rec.get("scene_input") != scene_input:
            continue
        if (exclude_cycle_pass_at and rec.get("cycle") is not None
                and rec.get("commit") == exclude_cycle_pass_at
                and str(rec.get("verdict") or "").upper() == "PASS"):
            continue
        rv = rec.get("version")
        if rv and version:
            if kind == "blind_round":
                if rv != version:
                    continue
            else:
                rvk = OM._vkey(rv)
                if rvk and cur_k and rvk > cur_k:
                    continue
        OM._apply_verdict_to_prior(prior, rec)
    return prior


_SCENE_INPUT_AT = {}


def record_scene_input(root, mod, rec):
    """-> the identity (look_input_identity.py) of what the sealed look `rec` was of. A stamp made before 2026-12-15 also
    held the game's readings (pixels, ticks, state-read values), and no new stamp equals it. For an ordinary live look its
    identity is recomputed from the record's own commit and scene (the committed contract and the bars' words there, which
    are what that look was given), so the change of formula sets no valid pass aside. A record this cannot say (a
    saved-family look, an unreadable commit) keeps its stamp, which matches no new look: it is unmeasured, not refused."""
    import look_input_identity as LI
    stamp = rec.get("scene_input") if isinstance(rec, dict) else None
    if stamp is None or LI.is_current(stamp) or rec.get("kind") != "live_game" or not rec.get("scene") \
            or not rec.get("commit"):
        return stamp
    key = (os.path.abspath(root), mod, rec["commit"], rec["scene"])
    if key not in _SCENE_INPUT_AT:
        try:
            contract = scene_contract_at(root, mod, rec["commit"], rec["scene"])
            if "saved_family" in contract:
                raise ValueError("a saved-family look's contract is built from its staging")
            table = _commit_json(root, rec["commit"], "design/concepts/%s/version/test_table.json" % mod)
            _SCENE_INPUT_AT[key] = LI.identity(rec["scene"], contract, LI.LIVE_EVIDENCE,
                                               criteria=_bar_words(root, mod, rec["commit"], table, contract["bars"]))
        except (CouldNotLook, Refused, OSError, ValueError, TypeError):
            _SCENE_INPUT_AT[key] = None
    return _SCENE_INPUT_AT[key] or stamp


def with_scene_input_now(root, mod, rec):
    """-> `rec`, or a copy of it holding `record_scene_input` when that differs (the sealed record itself is unchanged)."""
    now = record_scene_input(root, mod, rec)
    return rec if now == (rec.get("scene_input") if isinstance(rec, dict) else None) else dict(rec, scene_input=now)


def reusable_live_look(root, mod, commit, *, scene, bridge, scene_contract,
                       current_build, mod_list_hash, scope=None):
    """Return an original sealed PASS for these actual inputs, without a new look.

    The program reads the producer context and committed criteria itself. A later
    refusal of a requested bar prevents reusing an older pass; unrelated scenes
    cannot evict it. No seal, commit or worker identity is rewritten.
    """
    import look_input_identity as LI
    if not current_build or not mod_list_hash:
        raise CouldNotLook("the current loaded build and complete mod list are required for reuse")
    contract = scene_contract
    if not isinstance(contract, dict) or not contract.get("bars"):
        raise CouldNotLook("the committed scene contract is absent")
    wanted = list(contract["bars"] if scope is None else scope)
    if not wanted or not set(wanted) <= set(contract["bars"]):
        raise Refused("the reused look scope must name bars of its actual scene")
    table = _commit_json(root, commit, "design/concepts/%s/version/test_table.json" % mod)
    try:
        if contract.get("phase_observation") is not None:
            import phase_observation as PO
            phase = PO.contract(root, mod, commit, scene, contract)
            stamp = LI.identity(scene, contract, bridge.look_input_context(), criteria=PO.criteria(phase))
            return PO.reuse(root, mod, phase, scene, stamp, current_build, mod_list_hash)
        stamp = LI.identity(scene, contract, bridge.look_input_context(),
                            criteria=_bar_words(root, mod, commit, table, contract["bars"]))
    except (AttributeError, OSError, ValueError, TypeError) as exc:
        raise CouldNotLook("the live scene inputs could not be identified: %s" % exc) from exc
    prior = _prior_look_passes(root, mod, "live_game", table.get("version"), scene_input=stamp)
    if any(not picture_look_valid(prior.get(bar), current_build, mod_list_hash, scene_input=stamp)
           for bar in wanted):
        return None
    ids = {prior[bar].get("look_id") for bar in wanted}
    if len(ids) != 1:
        return None       # do not invent a combined seal from separate looks
    look_id, = ids
    import overmeasure as OM
    version_dir = os.path.join(root, "design", "concepts", mod, "version")
    records = []
    for version in OM._previous_versions(version_dir, table.get("version")):
        records.extend(OM._jsonl(os.path.join(version_dir, "previous", version, OM.SEALED_LOOKS_REL)))
    records.extend(read_sealed_verdicts(root, mod))
    for record in reversed(records):
        if (isinstance(record, dict) and record.get("look_id") == look_id and valid_seal(record) and not record.get("void")
                and record.get("kind") == "live_game"
                and picture_look_valid(with_scene_input_now(root, mod, record), current_build, mod_list_hash,
                                       scene_input=stamp)):
            return record
    return None


def _bar_source_paths(bar):
    """File sources for the look: repair the two known bare names; provenance labels are not paths."""
    import maturation as M

    paths = []
    for source in M._sources(bar):
        if source in ("record", "tree"):
            print("NOTE (form, repaired): bar source %s -> %s.json" % (source, source))
            source += ".json"
        if not source.startswith("OWNER:") and source.endswith(".json"):
            paths.append(source)
    return paths


def _bar_node(doc, bid):
    """-> the node whose id is `bid` in a bar source (tree.json leaves, record.json inventory), or None: the node
    `maturation._node_words` takes a bar's words from."""
    todo = [doc]
    while todo:
        o = todo.pop()
        if isinstance(o, dict):
            if o.get("id") == bid:
                return o
            todo.extend(o.values())
        elif isinstance(o, list):
            todo.extend(o)
    return None


def _json_at(root, commit, rel):
    """-> (True, parsed json) of `rel` at `commit`, or (False, None) when git or the json could not say."""
    data = git_show_bytes(root, commit, rel)
    if _is_blind(data):
        return False, None
    try:
        return True, json.loads(data)
    except ValueError:
        return False, None


def _bar_own_text_touched(root, mod, tt_bar, item, p_sha, commit):
    """-> False (the bar's own node is the same in each source file, and its own test-table entry is the same), True,
    or a could-not-look value. A bar's source (record.json, tree.json) holds every bar of the mod, so another bar's
    repaired text never touches this bar (DirectSun 0.1.0 look LOOK-DirectSun-blind_round-1-387495, 2026-12-11: the
    text of 2 bars changed in record.json and the whole-file reading took 12 untouched passed bars again). A source
    that holds no node of the bar on either side, or that git or json cannot read, is read as a whole file."""
    import report_cards as RC

    prefix = "design/concepts/%s/" % mod
    unread = None
    for source in _bar_source_paths(tt_bar):
        rel = prefix + source
        ok_a, doc_a = _json_at(root, p_sha, rel)
        ok_b, doc_b = _json_at(root, commit, rel)
        node_a = _bar_node(doc_a, item) if ok_a else None
        node_b = _bar_node(doc_b, item) if ok_b else None
        if ok_a and ok_b and (node_a is not None or node_b is not None):
            if json.dumps(node_a, sort_keys=True) != json.dumps(node_b, sort_keys=True):
                return True
            continue
        t = RC.git_touched(root, [rel])(p_sha, commit)
        if t is True:
            return True
        if t is not False:
            unread = t
    ok_a, tt_a = _json_at(root, p_sha, prefix + "version/test_table.json")
    ok_b, tt_b = _json_at(root, commit, prefix + "version/test_table.json")
    if not (ok_a and ok_b):
        t = RC.git_touched(root, [prefix + "version/test_table.json"])(p_sha, commit)
        return t if t is not False else (False if unread is None else unread)
    own = [json.dumps(next((b for b in (t or {}).get("bars") or () if isinstance(b, dict) and b.get("id") == item),
                           None), sort_keys=True) for t in (tt_a, tt_b)]
    if own[0] != own[1]:
        return True
    return False if unread is None else unread


def _item_touched_since(root, mod, tt, table_bars, item, p_sha, commit, extra_paths=()):
    """-> False (nothing the line item's checks read changed between `p_sha` and `commit`), True, or None (unreadable).
    The one relation of a look's scope and of overmeasure's look detector (overmeasure._look_relate calls it), so the
    two never disagree (selftest_look_scope_matches_overmeasure.py). The checks are read by `rerun_relation`, which
    reads a shared entry file by the entry's own code (Ignition 0.2.0 look LOOK-Ignition-blind_round-1-7542cf,
    2026-12-07: 5 bars listed because validation.py, the `file` of each live scene, changed in an unrelated function).
    The bar's words are read by its own node in each source file and its own test-table entry
    (_bar_own_text_touched). `extra_paths` stay whole-file reads. A bar with no check, no declared read and no source:
    None. A check that declares nothing it reads is `rerun_relation`'s to call unreadable."""
    import report_cards as RC
    import overmeasure as OM
    import rerun_relation as RR

    if not p_sha or not commit:
        return None
    ts = OM._look_item_tests(tt, item)      # a check id (a repaired_check look's item) reads as its own check
    paths = _scope_read_paths(tt, [item]) + list(extra_paths)
    bar = table_bars.get(item)
    sources = _bar_source_paths(bar) if bar else []
    if not ts and not paths and not sources:
        return None
    if bar:
        own = _bar_own_text_touched(root, mod, bar, item, p_sha, commit)
        if own is not False:
            return own
    if extra_paths:
        t = RC.git_touched(root, list(extra_paths))(p_sha, commit)
        if t is not False:
            return t
    # the whole declared files: never under-reads; with none declared, only the bar's own words were there to read
    coarse = RC.git_touched(root, paths)(p_sha, commit) if paths else (False if not ts else None)
    if not ts:
        return coarse
    try:
        res = RR.relate(root, mod, ts, {t: {"mod_sha": p_sha} for t in ts}, new=commit, compare_mod_lists=True)
    except Exception:       # noqa: BLE001  the finer reading failed: the whole-file reading stands, never "untouched"
        return coarse
    states = {(res["rows"].get(t) or {}).get("state") for t in ts}
    if "touched" in states:
        return True
    return False if states == {"untouched"} else None


def prior_blind_passed_bars(root, mod, commit, table=None):
    """-> set of bar ids that have a valid sealed non-void `blind_round` PASS of the current version in `root`
    (excluding a cycle-closing PASS at `commit` itself) and whose declared read paths and bar sources are untouched
    between that pass's commit and `commit`."""
    import maturation as M
    import report_cards as RC

    if not commit:
        return set()
    prefix = "design/concepts/%s/" % mod
    if table is None:
        table = _commit_json(root, commit, prefix + "version/test_table.json")
    table_bars = {bar["id"]: bar for bar in (table or {}).get("bars", []) if isinstance(bar, dict) and bar.get("id")}
    last_passes = _prior_look_passes(root, mod, "blind_round", (table or {}).get("version"),
                                     exclude_cycle_pass_at=commit)
    passed = set()
    for item, prev in last_passes.items():
        if item not in table_bars or not isinstance(prev, dict) or prev.get("verdict") != "PASS":
            continue
        p_sha = prev.get("commit")
        if not p_sha:
            continue
        if not _scope_read_paths(table, [item]) and not _bar_source_paths(table_bars[item]):
            continue
        if _item_touched_since(root, mod, table, table_bars, item, p_sha, commit) is False:
            passed.add(item)
    return passed


def _prior_later_stage_bars(root, mod, commit, table=None):
    """-> set of bar ids handed to `later_stage` by an earlier valid sealed non-void `blind_round` look of the
    current version whose read paths, bar sources, and test_table entry are untouched between that look and `commit`."""
    import maturation as M
    import report_cards as RC

    if not commit:
        return set()
    prefix = "design/concepts/%s/" % mod
    if table is None:
        table = _commit_json(root, commit, prefix + "version/test_table.json")
    version = (table or {}).get("version")
    table_bars = {bar["id"]: bar for bar in (table or {}).get("bars", []) if isinstance(bar, dict) and bar.get("id")}
    later = {}
    for rec in read_sealed_verdicts(root, mod):
        if rec.get("void") or rec.get("kind") != "blind_round" or not valid_seal(rec):
            continue
        if version and rec.get("version") and rec.get("version") != version:
            continue
        sha = rec.get("commit")
        vword = normalize_verdict_word(rec.get("verdict"))
        lrows = rec.get("later_stage") or ()
        if lrows:
            for ent in lrows:
                cid = ent.get("clause") if isinstance(ent, dict) else str(ent)
                if cid:
                    later[cid] = sha
        elif vword == "LATER STAGE":
            for cid in (rec.get("scope") or ()):
                if cid:
                    later[str(cid)] = sha
        for ent in (rec.get("passed") or ()):
            cid = ent.get("clause") if isinstance(ent, dict) else str(ent)
            if cid:
                later.pop(cid, None)
        for ref in (rec.get("refusals") or ()):
            if isinstance(ref, dict):
                key = ref.get("key") if isinstance(ref.get("key"), dict) else {}
                cid = key.get("line_item") or ref.get("line_item") or ref.get("clause")
                if cid:
                    later.pop(str(cid), None)
        for bucket in ("could_not_look", "bar_flawed"):
            for ent in (rec.get(bucket) or ()):
                cid = ent.get("clause") if isinstance(ent, dict) else str(ent)
                if cid:
                    later.pop(cid, None)
        for cid in (rec.get("open_exit_items") or ()):
            if cid:
                later.pop(str(cid), None)
    settled = set()
    for item, p_sha in later.items():
        if item not in table_bars or not p_sha:
            continue
        if not _scope_read_paths(table, [item]) and not _bar_source_paths(table_bars[item]):
            if RC.git_touched(root, [prefix + "version/test_table.json"])(p_sha, commit) is False:
                settled.add(item)
            continue
        if _item_touched_since(root, mod, table, table_bars, item, p_sha, commit) is False:
            settled.add(item)
    return settled


def _bar_words(root, mod, commit, tt, items):
    import maturation as M

    prefix = "design/concepts/%s/" % mod
    table_bars = {bar["id"]: bar for bar in (tt or {}).get("bars", []) if isinstance(bar, dict) and bar.get("id")}
    bars = {}
    for item in items:
        bar = table_bars.get(item) or {}
        words = bar.get("text")
        for source in _bar_source_paths(bar):
            doc = _commit_json(root, commit, prefix + _check_safe_rel(source))
            words = M._node_words(doc, item) or words
        bars[item] = words or item
    return bars


def look_inputs(root, mod, kind, commit, *, current_build=None, mod_list_hash=None, scene_input=None):
    tt, owed = _look_owed(root, mod, kind, commit, current_build=current_build, mod_list_hash=mod_list_hash, scene_input=scene_input)
    bars = _bar_words(root, mod, commit, tt, owed)
    return tt, owed, bars


def _look_owed(root, mod, kind, commit, *, current_build=None, mod_list_hash=None, scene_input=None):
    """-> (test table at the commit, the bars this look owes)."""
    import maturation as M
    import report_cards as RC
    import overmeasure as OM

    prefix = "design/concepts/%s/" % mod
    base = prefix + "version/"
    tt = _commit_json(root, commit, base + "test_table.json")
    table_bars = {bar["id"]: bar for bar in tt.get("bars", [])}
    items = list(table_bars)
    if kind == "live_game":
        items = [b for b in items if str(table_bars[b].get("proves_at")) not in M.OFFLINE_PROVES]
    scope = M.round_scope(root, mod, tt)
    vd = os.path.join(root, base)
    previous = os.path.join(vd, "previous")
    earlier = OM._walk_passes_from_prev(vd, os.listdir(previous) if os.path.isdir(previous) else [], tt.get("version"))
    last_passes = _prior_look_passes(root, mod, kind, tt.get("version"), scene_input=scene_input)
    def reads(item, prev):
        return _item_touched_since(root, mod, tt, table_bars, item, prev.get("commit"), commit)
    owed = compute_scope(items, round_scope=scope["in"], last_passes=last_passes, walk_passes=earlier,
                         touched=reads, kind=kind, current_build=current_build,
                         mod_list_hash=mod_list_hash, scene_input=scene_input)["owed"]
    return tt, owed


def _repair_readings(row):
    """-> (red, green) of a builder-repaired row, or None. Two forms: a builder's `repair` {red: {cmd, rc != 0},
    green: {cmd, rc 0}}, or the visit brief's {planted: {command, verdict FAIL}} with the row's own PASS as the green
    (selftest_repaired_look_reads_visit_rows.py)."""
    import maturation as M

    repair = row.get("repair")
    if not isinstance(repair, dict):
        return None
    red, green = M._rcs(repair.get("red")), M._rcs(repair.get("green"))
    if (any(type(rc) is int and rc != 0 for rc in red) and green and all(type(rc) is int and rc == 0 for rc in green)
            and M._side_cmds(repair, "red") and M._side_cmds(repair, "green")):
        return repair["red"], repair["green"]
    planted = repair.get("planted")
    if (isinstance(planted, dict) and str(planted.get("verdict") or "").upper() == "FAIL"
            and str(planted.get("command") or "").strip() and str(row.get("verdict") or "").upper() == "PASS"
            and str(row.get("command") or "").strip()):
        return (dict(planted), {"command": row["command"], "verdict": "PASS", "evidence": row.get("evidence")})
    return None


def stage_repair_evidence(readings, stage, root="."):
    """Copy each repair reading's evidence files that are on disk into `stage` under unique names, and name the room
    copies on the reading (`evidence_in_room`: evidence/<name>; `evidence_not_found`: named but not on disk). A judge may
    not read outside its room, so a reading whose log lies in a scratch folder voided the look (GSS 0.4.0 visit 1,
    2026-12-10: 55676d8252 VOID, be46e21b96 COULD NOT LOOK). -> [staged paths] (selftest_repaired_look_reads_visit_rows.py)."""
    import maturation as M

    staged = []
    for check, sides in sorted(readings.items()):
        for side in ("red", "green"):
            rd = sides.get(side)
            if not isinstance(rd, dict):
                continue
            ev = rd.get("evidence")
            named = [x.strip() for e in (ev if isinstance(ev, list) else [ev]) if isinstance(e, str)
                     for x in e.split(";") if x.strip()]
            inroom, missing = [], []
            for n, e in enumerate(named):
                p = M.native_to_here(e)
                p = p if os.path.isabs(p) else os.path.join(root, p)
                if not os.path.isfile(p) or os.path.islink(p):
                    missing.append(e)
                    continue
                name = re.sub(r"[^A-Za-z0-9_.-]", "_", "%s__%s__%d__%s" % (check, side, n, os.path.basename(p)))
                dst = os.path.join(stage, name)
                shutil.copyfile(p, dst)
                staged.append(dst)
                inroom.append("evidence/" + name)
            if inroom:          # the judge reads the room copies; the outside paths stay as a note it must not open
                rd["evidence_in_room"] = inroom
                rd["evidence_source_outside_room"] = rd.get("evidence")
                rd["evidence"] = inroom
            if missing:
                rd["evidence_not_found"] = missing
    return staged


def repaired_look_rows(root, mod, commit):
    """Read the two recorded readings for a repaired builder check from the published early rows and the published
    rows of each in-game visit (version/in_game/visit_<N>/rows.jsonl): the exit reader owes the look for both."""
    import maturation as M

    base = "design/concepts/%s/" % mod
    paths = [base + M.EARLY_FILE]
    tree = git_ls_tree(root, "origin/main", base + M.INGAME_DIR)
    if _is_blind(tree):
        raise CouldNotLook(tree.cause)
    visits = sorted((p for _m, p in tree if re.fullmatch(re.escape(base + M.INGAME_DIR) + r"/visit_(\d+)/rows\.jsonl", p)),
                    key=lambda p: int(re.search(r"visit_(\d+)/", p).group(1)))
    present = {p for _m, p in tree}
    last = {}
    for path in paths + visits:
        if path not in present:
            continue
        raw = git_show_bytes(root, "origin/main", path)
        if _is_blind(raw):
            raise CouldNotLook(raw.cause)
        for line in raw.splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if isinstance(row, dict) and isinstance(row.get("test"), str):
                last[row["test"]] = row
    selected = {}
    for check, row in last.items():
        if not (row.get("builder_repaired") or row.get("repaired_by") == "builder"):
            continue
        build = row.get("repair_commit") or row.get("mod_sha")
        if not isinstance(build, str) or not re.fullmatch(r"[0-9a-f]{7,40}", build) or not commit.startswith(build):
            continue
        readings = _repair_readings(row)
        if readings is None:
            raise CouldNotLook("%s has no runnable red and green repair readings" % check)
        selected[check] = {"red": readings[0], "green": readings[1]}
    if not selected:
        raise Refused("no builder-repaired check has readings on the named commit")
    return selected


def repaired_checks_with_sealed_pass(root, mod, commit, checks):
    """-> {check: look id} for each of `checks` that already holds a sealed, unvoided PASS look of kind `repaired_check`
    with both readings shown, on this commit: the exit reader (maturation.py) counts such a check, so a second look on it
    judges the same thing again (Ignition 0.2.0 visit 1: one look sealed PASS on three checks, and two more looks, one
    per `--scene`, judged the same three). Reads the same rule as `repaired_check_row_counts`."""
    sealed = [v for v in read_sealed_verdicts(root, mod)
              if v.get("kind") == "repaired_check" and valid_seal(v) and isinstance(v.get("commit"), str)
              and v["commit"] and (commit.startswith(v["commit"]) or v["commit"].startswith(commit))]
    done = {}
    for check in checks:
        if repaired_check_row_counts({"check": check, "builder_repaired": True}, sealed)[0]:
            done[check] = next(v.get("look_id") for v in sealed if v.get("verdict") == "PASS" and not v.get("void")
                               and v.get("both_readings_shown") is True
                               and (check in (v.get("scope") or ()) or v.get("repaired_check") == check))
    return done


REASK_PROMPT = ("Your last answer broke the answer form. Correct these contract errors and return only the corrected "
                "JSON object, in the form you were given. The packet and the room are unchanged: ")


def reask_argv(argv, session_id):
    """The argv of the one re-ask of a malformed verdict: the judge's own session resumed (not forked), so the judge
    corrects its answer from the context that holds the packet and its reading, and the packet is not sent a second
    time. -> the argv, or None when no session id is known."""
    if not session_id:
        return None
    out, skip = [], False
    for word in argv:
        if skip:
            skip = False
        elif word in ("--resume", "--session-id"):
            skip = True
        elif word != "--fork-session":
            out.append(word)
    return out + ["--resume", session_id]


def reask_or_same(argv, prompt, retry_errors, session_id, *, provider=None, remote=None):
    """-> (argv, prompt) of a judge call. A call that asks again for a malformed verdict (`retry_errors`) resumes the
    judge's own Claude session with the form's faults named (reask_argv, REASK_PROMPT); a first call, a routed provider
    (its session cannot be resumed) and a judge on another machine (its session is not here) go on as given."""
    again = reask_argv(argv, session_id) if retry_errors and not provider and not remote else None
    return (again, REASK_PROMPT + json.dumps(retry_errors)) if again else (argv, prompt)


def _judge_process(argv, cwd, env, prompt, runner, *, limit=None, remote=None):
    """Run one judge process. `remote` (a router machine name) starts it on that machine through judge_remote.py: the room
    goes there, the transcript comes back, and everything else the look reads stays here."""
    import detached_helper as DH

    provider = (env or {}).get("RM_JUDGE_PROVIDER") or (argv[0] if argv[0] in ("codex", "gemini") else None)
    if provider in ("codex", "gemini"):
        if "--resume" in argv or "--fork-session" in argv:
            raise CouldNotLook("an unverified provider session cannot be resumed or forked")
        def option(name, default=None):
            return argv[argv.index(name)+1] if name in argv else default
        try:
            RL.resolve_model(option("--model"))
        except RL.UnknownModel as exc:
            raise CouldNotLook("the routed judge has no weighted_v2 price; no model was started: %s" % exc) from exc
        transport_sid = str(uuid.uuid4())
        import spend_watchdog as SW
        call = [sys.executable, os.path.join(HERE, "judge_provider.py"), "--provider", provider,
                "--model", option("--model"), "--effort", option("--effort"),
                "--session-id", transport_sid, "--room", cwd,
                "--transcript", os.path.join(DH.project_dir(cwd), transport_sid + ".jsonl"),
                "--poll-s", str(SW.POLL_S),
                "--tools", option("--tools", ""), "--timeout", str(limit or time_budget.CALL_S)]
        if option("--add-dir"):
            call += ["--add-dir", option("--add-dir")]
        if remote:
            call = [sys.executable, os.path.join(HERE, "judge_remote.py"), "--machine", remote,
                    "--room", cwd, "--store", look_rooms(), "--kind", (env or {}).get("RM_JUDGE_KIND", ""), "--", *call]
        reply = runner(call, cwd=cwd, env=env, input=prompt, capture_output=True, text=True,
                       timeout=limit or time_budget.CALL_S)
        try:
            result = json.loads(reply.stdout)
        except (ValueError, TypeError) as exc:
            raise CouldNotLook("routed %s judge gave no readable result: %s" % (provider, reply.stderr or "")) from exc
        if reply.returncode or result.get("provider") != provider or not result.get("native_sha256"):
            raise CouldNotLook("routed %s judge gave no native source evidence" % provider)
        if not all(os.path.isfile(result.get(k) or "") for k in ("transcript", "native_transcript")):
            raise CouldNotLook("routed %s judge gave no transcript" % provider)
        if sha256_file(result["native_transcript"]) != result["native_sha256"]:
            raise CouldNotLook("routed %s native transcript hash differs" % provider)
        if result.get("session_id") in _collect_maker_sessions():
            raise CouldNotLook("blind boundary: provider reused the maker session")
        if _is_blind(fork_spend(result, model=option("--model"))):
            raise CouldNotLook("routed %s judge usage is unmeasured" % provider)
        return result
    if remote and "--resume" in argv:
        raise CouldNotLook("a prepared judge session is on this machine and cannot start on %s" % remote)
    # The judged room stays outside the repo. Project settings, MCPs and memory may name earlier work.
    argv = [*argv, "--setting-sources", "", "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}']
    if "--session-id" not in argv and ("--resume" not in argv or "--fork-session" in argv):
        argv += ["--session-id", str(uuid.uuid4())]
    if "--resume" in argv and not DH.carry_session(argv[argv.index("--resume") + 1], cwd):
        raise CouldNotLook("the session transcript could not be copied into the judge room")
    if remote:
        argv[0] = "claude"      # the other machine's own claude, on its login PATH
        argv = [sys.executable, os.path.join(HERE, "judge_remote.py"), "--machine", remote, "--room", cwd,
                "--store", look_rooms(), "--kind", (env or {}).get("RM_JUDGE_KIND", ""), "--", *argv]
    else:
        argv[0] = DH.claude_routed()     # the plan's account route: this env carries no CLAUDE_CONFIG_DIR
    env = dict(env, CLAUDE_CODE_DISABLE_AUTO_MEMORY="1", CLAUDE_CODE_DISABLE_GIT_INSTRUCTIONS="1")
    reply = runner(argv, cwd=cwd, env=env, input=prompt, capture_output=True, text=True,
                   timeout=limit or time_budget.CALL_S)  # budget: class=call
    if reply.returncode:
        raise CouldNotLook("judge process exited %d" % reply.returncode)
    try:
        res = json.loads(reply.stdout)
        res["transcript"] = DH.find_transcript(res["session_id"])
    except (ValueError, KeyError, TypeError) as exc:
        raise CouldNotLook("judge process gave no readable result") from exc
    if not res["transcript"] or not os.path.isfile(res["transcript"]):
        raise CouldNotLook("judge process gave no transcript")
    return res


_FENCE = re.compile(r"```[A-Za-z]*[ \t]*\n(.*?)\n[ \t]*```", re.S)


def _json_answer(result):
    """The reply's JSON: the whole text, else its last fenced block that holds a JSON object (a judge may write a
    sentence before its fenced answer; the paid calibration of 2026-12-02 saw it in lane 1)."""
    text = str(result.get("result") or "").strip()
    if text.startswith("```") and text.endswith("```"):
        text = text.partition("\n")[2][:-3].strip()
    try:
        return json.loads(text)
    except ValueError as exc:
        for block in reversed(_FENCE.findall(text)):
            try:
                answer = json.loads(block)
            except ValueError:
                continue
            if isinstance(answer, dict):
                return answer
        return {"malformed": str(exc)}


# The lane-2 words of a cycle look (the text after the packet). The calibration rows hash these two constants with
# JUDGE_INSTRUCTIONS and judge_launch_spec, not the code around them (design/specs/2026-12-07-keep-judge-authority/boundary.md).
LANE2_PREFIX = "\nLane 1 is sealed. Use these independent rows in lane 2: "
LANE2_SUFFIX = ("\nRerun only round_checks.judged_in_this_look. Give each check one planted-fault pass. "
                "For evidence.blind_repairs, validate the original cases and regression commands only; do not hunt "
                "new holes in a repaired check. A live-decided bar and its offline guard read LATER STAGE. Restore "
                "every planted change after reading it. A PASS also returns blind_receipt with "
                "reruns (list of test, command, rc, result (the word PASS or FAIL only)), faults (list of objects with id, class (Problem or "
                "Polish) and what; a PASS lists only Polish; [] when none), tests_edited (list), and "
                "planted_results (list of id, command, observed, caught, tree_clean_after). Report a refusal "
                "instead of editing the judged code. Work inside this room.")


def _remote_machine(routed):
    """-> the router machine the judge process starts on when that is not this host, else None."""
    machine = routed.get("machine") if routed.get("bound") else None
    return machine if machine and machine != _local_machine() else None


def judge_route_constraint(root, mod):
    """An explicit mod instruction, separate from the global judge model pin."""
    path = os.path.join(root, "design", "concepts", mod, "version", "judge_route.json")
    try:
        with open(path, encoding="utf-8") as f:
            record = json.load(f)
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as exc:
        raise Refused("the mod's judge provider instruction is unreadable: %s" % path) from exc
    if (not isinstance(record,dict) or set(record) != {"provider","why"}
            or record.get("provider") not in ("codex","gemini")
            or not isinstance(record.get("why"),str) or not record["why"].strip()):
        raise Refused("the mod's judge_route.json requires provider codex|gemini and its nonempty why")
    return record["provider"]


def look_route(mod, kind, model, *, provider=None, game=None, maker_session=None, work=None, rfx=None, despite=None):
    """-> the router's route for a judge look: the ONE room question of a look. `look()` asks it before it judges, and the
    tick (maturation_dispatch.launch_card_look) asks it before it starts the unit that runs `look()`, so a tick that sees
    room never starts a loop that sees none. Raises RouteWait (no room, a hold, a stop: ends by itself) or Refused.
    A blind cycle look is not pinned to this machine: its room is built from the commit alone (mod source, cut test table,
    shared read files), so the judge and its test reruns run in a copy of it on the other machine as on this one; it
    prefers this machine and moves only for the load line (route_judge_look), like every other look kind
    (RIMMANDRAKE_FIX_JUDGE_LOOP_LAUNCHES_THAT_CANNOT_LOOK_PIN_CLOSED, Ignition 2026-12-10: five loops pinned to a closed
    Archmagi while SteveDesktop had room)."""
    rfx = dict(rfx or {})
    constraint = judge_route_constraint(rfx.get("root",REPO),mod)
    if constraint:
        if provider and provider != constraint:
            raise Refused("the explicit judge provider conflicts with the mod's judge_route.json")
        provider = constraint
        # The role's default is not an explicit choice of this provider's model.
        if EF.is_known_model(model,"claude"):
            model = None
    binds = rfx.get("router_binds", rfx.get("binds"))
    return route_judge_look(
        mod, kind, model=model, provider=provider, game=game, machine=rfx.get("machine"), maker_session=maker_session,
        work=work if work is not None else rfx.get("work"),
        binds=binds() if callable(binds) else binds,
        snapshot=rfx.get("router_snapshot"), holds=rfx.get("holds"), stops=rfx.get("stops"),
        game_lock=rfx.get("game_lock"), router_fn=rfx.get("router_route"),
        despite=despite,
    )


def prepare(root, mod, kind, commit, model, runner, *, provider=None, game=None, work=None, router_fx=None, despite=None):
    rfx = dict(router_fx or {})
    routed = look_route(mod, kind, model, provider=provider, game=game, work=work, rfx=rfx, despite=despite)
    model = routed.get("model") or model
    if str(routed.get("provider")).lower() in ("codex", "gemini") or _remote_machine(routed):
        return None     # the routed provider has no verified prepared fork here: start independently, cold
    store = os.path.join(look_store(), mod, kind)
    os.makedirs(store, mode=0o700, exist_ok=True)
    path = os.path.join(store, "prepared.json")
    try:
        with open(path, encoding="utf-8") as fh:
            prior = json.load(fh)
    except (OSError, ValueError):
        prior = {}
    markers = ["design/concepts/" + mod, commit]
    brief_hash = hashlib.sha256(JUDGE_INSTRUCTIONS.encode()).hexdigest()
    if (prior.get("model") == model and prior.get("brief_sha256") == brief_hash
            and verify_fork_target(prior, work_markers=markers, repo_root=root)[0]):
        return prior
    room = tempfile.mkdtemp(prefix="prepare-", dir=store)
    role = _write_room_file(room, "judge.md", JUDGE_INSTRUCTIONS)

    def read_role(argv, cwd, env, **_):
        return _judge_process([*argv, "--tools", "Read"], cwd, env,
                              "Read judge.md in this folder. Reply READY, then wait for the work packet.", runner)

    prep = prepare_session(mod, kind, room, [role], read_role, model=model, work_markers=markers, repo_root=root)
    prep["brief_sha256"] = brief_hash
    with tempfile.NamedTemporaryFile(mode="w", dir=store, encoding="utf-8", delete=False) as fh:
        json.dump(prep, fh)
        tmp = fh.name
    os.replace(tmp, path)
    return prep


def look(root, mod, kind, commit, model, runner, *, prep=None, game=None, scene=None, cycle=None,
         look_options=None, room=None, maker_session=None, router_fx=None, work=None, provider=None, despite=None):
    import refusal_contract as RCON

    rfx = dict(router_fx or {})
    routed = look_route(mod, kind, model, provider=provider, game=game, maker_session=maker_session, work=work, rfx=rfx,
                        despite=despite)
    model = routed.get("model") or model
    if routed.get("bound") or provider:
        if prep and prep.get("session_id") in (routed.get("excluded_sessions") or ()):
            prep = None
    remote = _remote_machine(routed)
    if remote or str(routed.get("provider")).lower() in ("codex", "gemini"):
        prep = None     # a prepared fork lives in this machine's transcripts: the judge there starts cold
    options = dict(look_options or {})
    if "scene_input" in options:
        raise Refused("the program computes scene_input from native evidence; a caller cannot supply it")
    scene_input = None
    phase_descriptor = None
    context_read = getattr(options.get("bridge"),"look_input_context",None)
    if kind == "live_game" and callable(context_read):
        import look_input_identity as LI
        try:
            contract = options.get("scene_contract")
            if not isinstance(contract,dict) or not contract.get("bars"):
                raise ValueError("the committed scene contract is absent")
            table_at = _commit_json(root,commit,"design/concepts/%s/version/test_table.json" % mod)
            if contract.get("phase_observation") is not None:
                import phase_observation as PO
                phase_descriptor = PO.contract(root, mod, commit, scene, contract)
            criteria = PO.criteria(phase_descriptor) if phase_descriptor is not None else _bar_words(root,mod,commit,table_at,contract["bars"])
            scene_input = LI.identity(scene,contract,context_read(),criteria=criteria)
        except (OSError,ValueError,TypeError) as exc:
            raise CouldNotLook("the live scene inputs could not be identified: %s" % exc) from exc
    if phase_descriptor is not None:
        table, scope, bars = table_at, list(phase_descriptor["bars"]), criteria
    else:
        table, scope, bars = look_inputs(root, mod, kind, commit,
                                         current_build=options.get("deployed_build"),
                                         mod_list_hash=options.get("mod_list_hash"),scene_input=scene_input)
    options["scene_input"] = scene_input
    blind_repairs = options.pop("blind_repairs", None) or []
    request = {"mod": mod, "kind": kind, "sha": commit}
    if game:
        request["game"] = game
    if scene:
        request["scene"] = scene
    repaired = None
    if kind == "repaired_check":
        repaired = repaired_look_rows(root, mod, commit)
        done = repaired_checks_with_sealed_pass(root, mod, commit, repaired)
        repaired = {check: rows for check, rows in repaired.items() if check not in done}
        if not repaired:
            raise Refused("no repaired check owes this look: %s already hold a sealed PASS repaired_check look on %s"
                          % ("; ".join("%s (%s)" % (c, lid) for c, lid in sorted(done.items())), commit[:12]))
        scope = sorted(repaired)
        ev_stage = os.path.join(look_store(), mod, "repair_evidence", commit[:12])     # emptied each look
        shutil.rmtree(ev_stage, ignore_errors=True)
        os.makedirs(ev_stage, mode=0o700, exist_ok=True)
        ev_files = stage_repair_evidence(repaired, ev_stage, root=root)
        if ev_files:
            options["evidence_files"] = list(options.get("evidence_files") or ()) + ev_files
            options["evidence_roots"] = list(options.get("evidence_roots") or ()) + [ev_stage]
        bars = {check: "The repaired check detects the planted fault and preserves the real result" for check in scope}
        options["pass_evidence"] = lambda _result: {"both_readings_shown": True}
    full_scope = list(scope)
    applicable = options.pop("applicable", None)
    if applicable is not None:
        scope = [item for item in scope if item in applicable]
        bars = {item: bars[item] for item in scope}
    if not scope:
        raise Refused("no line item owes this look on the selected evidence")
    store = os.path.join(look_store(), mod, kind)
    os.makedirs(store, mode=0o700, exist_ok=True)
    lane_one = []
    if cycle:
        lane_one = read_lane_one(root, mod, commit, table, scope, bars, model, runner, store, remote=remote,
                                 effort=routed.get("effort"), blind_repairs=blind_repairs)
        omitted = set(full_scope) - set(scope)
        if not omitted or omitted <= _prior_later_stage_bars(root, mod, commit, table):
            options["pass_evidence"] = lambda result: verify_cycle_evidence(root, mod, cycle, commit, table, lane_one,
                                                                           result.get("blind_receipt"))
            options["later_stage_evidence"] = lambda result: verify_cycle_evidence(
                root, mod, cycle, commit, table, lane_one, _later_stage_receipt(result.get("blind_receipt")))

    answered = {}       # the Claude session that gave the last answer: the one re-ask of a malformed verdict resumes it

    def judge(packet, launch, retry_errors, **_):
        packet["criterion_hashes"] = {item: RCON.criterion_hash(words) for item, words in packet["bars"].items()}
        if kind == "blind_round":
            packet["round_checks"] = round_checks(table, packet["scope"])
            if blind_repairs:
                packet["evidence"]["blind_repairs"] = blind_repairs
        if repaired:
            packet["evidence"]["repair_readings"] = repaired
        bound_packet(packet, mod=mod, room=launch["cwd"])

        def _render_prompt():
            text = "Judge packet\n" + json.dumps(packet, ensure_ascii=False)
            if launch["mode"] == "cold":
                text = JUDGE_INSTRUCTIONS + "\n" + text
            if retry_errors:
                text += "\nCorrect these contract errors in your answer: " + json.dumps(retry_errors)
            if cycle:
                text += lane_two_text(lane_one, launch.get("cwd"), PACKET_MAX_CHARS - len(text))
            return text

        prompt = fit_prompt(packet, _render_prompt, launch["cwd"], mod=mod)
        argv = [*launch["argv"], "--tools", "Read,Glob,Grep,Bash,Write,Edit" if cycle else "Read,Glob,Grep"]
        if "--resume" not in argv and not launch.get("provider"):
            argv[argv.index("--model") + 1] = RL.launch_model(model)
        argv, prompt = reask_or_same(argv, prompt, retry_errors, answered.get("session_id"),
                                     provider=launch.get("provider"), remote=remote)
        result = _judge_process(argv, launch["cwd"], launch["env"], prompt, runner,
                                limit=time_budget.LAUNCH_S if cycle else None, remote=remote)
        if not launch.get("provider"):
            answered["session_id"] = result.get("session_id")
        if result.get("session_id") in (routed.get("excluded_sessions") or ()):
            raise CouldNotLook("blind boundary: provider reused an excluded maker session")
        answer = _json_answer(result)
        if isinstance(answer, dict):
            answer.setdefault("item", packet["look_id"])
            answer.setdefault("family", kind)
            answer.setdefault("sha", commit)
        result["verdict_obj"] = answer
        return result

    workspace = (contextlib.nullcontext(room) if room
                 else tempfile.TemporaryDirectory(prefix="look-", dir=_room_parent(mod, kind)))
    with workspace as judge_room:
        return run_look(root, request, judge_room, scope, "judge.md", bars, judge, test_table=table, prep_rec=prep, launch_model=model, launch_effort=routed.get("effort"),
                        calibration_status=RCON.status(kind), work_markers=["design/concepts/" + mod, commit],
                        **options)


LANE1_ROOM_FILE = "lane1_rows.json"
LANE1_SHORT_KEYS = ("id", "bars", "kind", "verdict")


def lane_two_text(lane_one, room, room_left):
    """The lane-2 part of a look prompt. Rows that fit in `room_left` characters go into the prompt whole. Rows that
    do not fit are written whole to LANE1_ROOM_FILE in the judge's room; the prompt then keeps the id, bars, kind and
    verdict of each row and names the file. Danger: a look whose lane-1 rows are long ends "look prompt is N
    characters, over the size guard" after lane 1 is paid for, and the mod gets no verdict (WreckedMachines,
    2026-12-11: 382,099 characters against 120,000, after 1,043,653 weighted tokens of lane 1)."""
    whole = json.dumps(lane_one)
    fixed = len(LANE2_PREFIX) + len(LANE2_SUFFIX)
    if len(whole) + fixed <= room_left or not room or not os.path.isdir(room):
        return LANE2_PREFIX + whole + LANE2_SUFFIX
    with open(os.path.join(room, LANE1_ROOM_FILE), "w", encoding="utf-8") as fh:
        json.dump(lane_one, fh, ensure_ascii=False, indent=1)
    short = [{k: row.get(k) for k in LANE1_SHORT_KEYS} for row in lane_one if isinstance(row, dict)]
    return (LANE2_PREFIX + json.dumps(short) + "\nThe rows above are shortened. The whole rows, with their cases and "
            "detail, are in the file %s in your room. Read that file before you judge." % LANE1_ROOM_FILE + LANE2_SUFFIX)


def read_lane_one(root, mod, commit, table, scope, bars, model, runner, store, *, remote=None, effort=None,
                  blind_repairs=()):
    import maturation as M

    import rerun_relation as RR
    checks = round_checks(table, scope)
    deferred = [{"id": "later_" + b, "bars": [b], "kind": "not_kernel", "verdict": "UNSETTLED",
                 "cases": [], "detail": "LATER STAGE: a live scene decides this bar; its offline guard is not hunted"}
                for b in scope if b in checks and not checks[b]["judged_in_this_look"]]
    scope = [b for b in scope if b not in checks or checks[b]["judged_in_this_look"]]
    if not scope:
        return deferred
    bars = {b: bars[b] for b in scope}
    entries = _mod_source_entries(root, commit, mod)
    kernels = {p for _, p in entries if p.endswith(("Math.cs", "Kernel.cs")) and "/SelfTest" not in p}
    for _, tests in M.scoped_offline_bars(table, {"in": scope}):
        kernels.update(M._kernel_files(table, tests, RR.mod_scopes(mod, root)))
    settings = [p for _, p in entries if p.endswith("Settings.cs")]
    with tempfile.TemporaryDirectory(prefix="lane-one-", dir=store) as room:
        manifest = build_room(root, commit, mod, "blind_round", room, scope, bars=bars, lane="lane1",
                              kernels=kernels, settings=settings)
        lane_files, _ = fold_room_files(manifest["files"], mod=mod)
        prompt = ("Run the independent lane-1 tests against the locked bars using only the listed room. Write and "
                  "run small black-box probes of the kernels. Return a JSON object with lane1_rows, each with "
                  "id, bars, kind, verdict, cases, and detail (include the probe and its observed output). "
                  "Report uncovered game-only bars as kind not_kernel, verdict UNSETTLED.\n" +
                  json.dumps(lane_files))
        if blind_repairs:
            prompt += ("\nFor the repaired checks below, rerun only their original cases and regression commands. "
                       "Do not write new probes or hunt new holes in those checks. Other logic checks keep their "
                       "full round.\n" + json.dumps(blind_repairs))
        if len(prompt) > PACKET_MAX_CHARS:
            raise CouldNotLook("lane-1 prompt is %d characters, over the size guard of %d"
                               % (len(prompt), PACKET_MAX_CHARS))
        launch = judge_launch_spec(room, "blind_round", model=model, effort=effort)
        argv = [*launch["argv"], "--tools", "Read,Glob,Grep,Write,Edit,Bash"]
        reply = _judge_process(argv, room, launch["env"], prompt, runner, limit=time_budget.LAUNCH_S, remote=remote)
        outside = check_look_transcript_in_room(reply["transcript"], room)
        if outside:
            raise Refused("lane 1 read outside the allowed room: %s%s (transcript %s)" % (
                ", ".join(outside[:8]), " and %d more" % (len(outside) - 8) if len(outside) > 8 else "",
                reply["transcript"]))
        answer = _json_answer(reply)
        rows = answer.get("lane1_rows") if isinstance(answer, dict) else None
        if not isinstance(rows, list) or not rows or any(not isinstance(row, dict) for row in rows):
            raise CouldNotLook("lane 1 returned no readable rows")
        return rows + deferred


def _open_exit_breakdown(table, scope, lane_one, receipt, exit_read):
    """Extract structured unmet lane-1 rows, unmet decider reruns, and open faults from an open blind exit."""
    import maturation as M

    faults = (receipt or {}).get("faults") or ()
    fail_rows = [
        r for r in (lane_one or ())
        if isinstance(r, dict)
        and (str(r.get("verdict", "")).upper() not in M.LANE1_OK or "_bad" in r)
        and not M._lane1_deferred(r, table)
    ]
    fail_ids = [r.get("id", "?") for r in fail_rows]
    polish_owned = M._polish_rows(faults, sorted(set(fail_ids)))
    unmet_lane1 = [r for r in fail_rows if r.get("id", "?") not in polish_owned]

    reruns = {}
    for r in (receipt or {}).get("reruns") or ():
        if not isinstance(r, dict):
            continue
        t = r.get("test") or r.get("id")
        if t:
            v = str(r.get("result", "")).upper()
            if v == "PASS" and not str(r.get("command") or r.get("cmd") or "").strip():
                v = "PASS with no command"
            elif v == "PASS" and not (r.get("rc") == 0 and not isinstance(r.get("rc"), bool)):
                v = "PASS with rc %s" % r.get("rc", "unrecorded")
            reruns[t] = v
    prior_used = set(((exit_read or {}).get("checks") or {}).get("prior_look_passed_bars") or ())
    unmet_reruns = []
    for b, deciders in M.scoped_offline_bars(table, scope):
        if b in prior_used:
            continue
        for t in deciders:
            if reruns.get(t) != "PASS":
                unmet_reruns.append({"bar": b, "test": t, "got": reruns.get(t) or "no row"})

    open_problems = []
    for x in faults:
        if not isinstance(x, dict):
            open_problems.append({"id": "unclassed_fault", "fault": x, "why": "unclassed fault"})
        elif not re.match(r"(Problem|Polish)", M.fault_class(x)):
            open_problems.append({"id": str(x.get("id") or "unclassed_fault"), "fault": x, "why": "unclassed fault"})
        elif M.fault_class(x).startswith("Problem"):
            open_problems.append({"id": str(x.get("id") or "open_problem"), "fault": x, "why": "Problem in PASS receipt"})

    return unmet_lane1, unmet_reruns, open_problems


def open_exit_refusals(mod, scope, bars, table, exc):
    """Turn an OpenBlindExit into concrete loop refusals and ordered unique unmet bar ids so the judge loop
    settles them (rerun or test-first repair, then fresh validation) instead of stopping as real_stop."""
    import maturation as M
    import refusal_contract as RCON

    scope_list = list(scope or ())
    scope_set = set(scope_list)
    table_rel = "design/concepts/%s/version/test_table.json" % mod
    offline_in_scope = [
        b for b, _ in M.scoped_offline_bars(table, {"in": scope_list}) if b in scope_set
    ] if isinstance(table, dict) else []
    fallback_bar = offline_in_scope[0] if offline_in_scope else (scope_list[0] if scope_list else "blind_exit")

    def _ev_paths(bar_id):
        paths = [table_rel]
        if isinstance(table, dict):
            for p in _scope_read_paths(table, [bar_id]):
                if p not in paths:
                    paths.append(p)
        return paths

    def _safe_target(raw, prefix):
        t = str(raw or "").strip()
        if not t or t.lower() in GENERIC_TARGETS:
            t = "%s_%s" % (prefix, t or "item")
        return t

    refusals = []
    seen = set()

    def _add(bar_id, target_id, fault_class, observed, would_pass, fix_what, kind_tag, extra=None):
        fk = (bar_id, target_id, fault_class)
        if fk in seen:
            return
        seen.add(fk)
        bar_text = (bars or {}).get(bar_id) or bar_id
        entry = {
            "clause": bar_id,
            "criterion_hash": RCON.criterion_hash(bar_text),
            "evidence": _ev_paths(bar_id),
            "observed": observed,
            "would_pass": would_pass,
            "criterion_verdict": "sound",
            "criterion_why": "The bar is locked and the blind stage exit must read met before the cycle can seal.",
            "smallest_fix": {"what": fix_what, "attainable": "yes", "cost": "edit"},
            "key": {"line_item": bar_id, "target_id": target_id, "fault_class": fault_class},
            "open_exit": True,
            "open_exit_kind": kind_tag,
        }
        if extra:
            entry.update(extra)
        refusals.append(entry)

    for row in getattr(exc, "unmet_lane1", ()) or ():
        row_id = _safe_target(row.get("id"), "lane1")
        row_kind = str(row.get("kind") or "unknown")
        row_verdict = str(row.get("verdict") or "UNSETTLED")
        row_detail = str(row.get("detail") or "").strip()
        row_bars = M._split_bars(row.get("bars"))
        targets = [b for b in row_bars if b in scope_set] or [fallback_bar]
        for b in targets:
            obs = "Blind stage exit is open on lane-1 row %s (kind=%s, verdict=%s, bars=%s): %s" % (
                row_id, row_kind, row_verdict, ",".join(row_bars) or b, row_detail or "unmet lane-1 row")
            _add(
                b, row_id, "open_blind_exit", obs,
                "Lane-1 row %s settles PASS on a fresh blind look so the blind stage exit reads met." % row_id,
                "Settle unmet lane-1 row %s (%s): repair the mod or check test-first, or rerun if no edit is needed."
                % (row_id, row_verdict),
                "lane1_row", {"lane1_row": row},
            )

    for item in getattr(exc, "unmet_reruns", ()) or ():
        b = item.get("bar") if item.get("bar") in scope_set else fallback_bar
        tid = _safe_target(item.get("test"), "rerun")
        got = str(item.get("got") or "no row")
        obs = "Blind stage exit is open: decider %s of offline bar %s reads %s on this cycle's rerun." % (tid, b, got)
        _add(
            b, tid, "open_blind_exit_rerun", obs,
            "Decider %s reruns with command and rc 0 PASS in the blind receipt." % tid,
            "Repair decider %s test-first if failing, or rerun a fresh blind look so the receipt records its PASS." % tid,
            "rerun",
        )

    for item in getattr(exc, "open_problems", ()) or ():
        f = item.get("fault") if isinstance(item.get("fault"), dict) else {}
        fid = _safe_target(item.get("id"), "fault")
        fbars = [b for b in M._split_bars(f.get("bars") or f.get("bar")) if b in scope_set] or [fallback_bar]
        fwhat = str(f.get("what") or item.get("why") or "open fault in blind receipt")
        for b in fbars:
            obs = "Blind stage exit is open on receipt fault %s (%s): %s" % (fid, item.get("why"), fwhat)
            _add(
                b, fid, "open_blind_exit_fault", obs,
                "Fault %s is resolved and no open Problem remains in the blind receipt." % fid,
                "Resolve fault %s test-first, or rerun with a clean blind receipt." % fid,
                "fault",
            )

    if not refusals:
        why_list = list(getattr(exc, "why", ()) or ())
        why_text = "; ".join(why_list) or str(exc)
        tid = "planted_results" if any("planted_results" in w for w in why_list) else "blind_cycle_exit"
        _add(
            fallback_bar, tid, "open_blind_exit",
            "Blind stage exit is open at cycle seal: %s" % why_text,
            "The blind stage exit reads met on a fresh blind look with clean caught planted results.",
            "Repair the missing or weak check test-first, or rerun a fresh blind look to produce a met cycle receipt.",
            "exit",
        )

    unmet_items = []
    for ref in refusals:
        if ref["clause"] not in unmet_items:
            unmet_items.append(ref["clause"])
    return refusals, unmet_items


def _later_stage_receipt(raw):
    """-> the judge's blind_receipt when it has the four lists, else an empty one. A LATER STAGE verdict need not carry a
    receipt (LANE2_SUFFIX asks for it on a PASS), and an empty one is no claim: the exit reading counts a bar as green
    only by this cycle's rerun rows or by a sealed blind PASS of the bar that nothing it reads has changed since
    (maturation._read_exit, prior_blind_passed_bars)."""
    keys = ("reruns", "faults", "tests_edited", "planted_results")
    if isinstance(raw, dict) and all(isinstance(raw.get(k), list) for k in keys):
        return raw
    return {k: [] for k in keys}


def verify_cycle_evidence(root, mod, cycle, commit, table, lane_one, receipt):
    """Read the established blind-stage exit against the judge's evidence before a cycle PASS can seal."""
    import maturation as M

    if not isinstance(receipt, dict) or any(not isinstance(receipt.get(key), list) for key in
                                            ("reruns", "faults", "tests_edited", "planted_results")):
        raise CouldNotLook("a blind stage PASS needs its recorded reruns, faults, edits and planted results")
    if any(not isinstance(row, dict) for key in ("reruns", "faults", "planted_results") for row in receipt[key]):
        raise CouldNotLook("the blind stage receipt has malformed rows")
    scope = M.round_scope(root, mod, table)
    rel = "design/concepts/%s/%s/cycle_%d" % (mod, M.BLIND_DIR, cycle)
    dest = os.path.join(root, rel)
    if os.path.exists(dest):
        raise Refused("cycle %d already has a record" % cycle)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    def jsonl(rows):
        return "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    green = ", ".join("%s: green" % bar for bar, _ in M.scoped_offline_bars(table, scope))
    summary = ("Judged commit: %s\n\n## Exit\n\n- offline_bars: %s\n- problems_open: 0\n- exit_met: true\n" %
               (commit, "{" + green + "}"))
    files = {"SUMMARY.md": summary, "lane1/lane1_rows.jsonl": jsonl(lane_one),
             "lane2/reruns.jsonl": jsonl(receipt["reruns"]), "lane2/faults.json": json.dumps(receipt["faults"]),
             "lane2/planted_results.jsonl": jsonl(receipt["planted_results"]),
             "tests_edited.json": json.dumps(receipt["tests_edited"])}
    with tempfile.TemporaryDirectory(prefix="card-cycle-", dir=os.path.dirname(dest)) as tmp:
        for path, value in files.items():
            _write_room_file(tmp, rel + "/" + path, value)
        exit_read = M.read_exit(tmp, mod, cycle, tt=table, scope=scope, verdict_root=root)
        if exit_read["state"] != "met":
            unmet_lane1, unmet_reruns, open_problems = _open_exit_breakdown(table, scope, lane_one, receipt, exit_read)
            raise OpenBlindExit(
                "blind stage exit is open: %s" % "; ".join(exit_read["why"]),
                exit_read=exit_read,
                unmet_lane1=unmet_lane1,
                unmet_reruns=unmet_reruns,
                open_problems=open_problems,
                lane_one=lane_one,
                receipt=receipt,
            )
        os.rename(os.path.join(tmp, rel), dest)
    return {"cycle": cycle, "version": table.get("version"), "cycle_evidence": rel, "judged_commit": commit}


def cycle_inputs_current(root, mod, cycle, head):
    """A program cycle still speaks for the tree when the sealed look's inputs are unchanged."""
    import maturation as M
    import report_cards as RC

    base = "%s/cycle_%d/SUMMARY.md" % (M.BLIND_DIR, cycle)
    summary = M.read_text(root, mod, base)
    if not isinstance(summary, str):
        return False
    first = summary.splitlines()[:1]
    marker = re.fullmatch(r"Judged commit: ([0-9a-f]{40})", first[0]) if first else None
    if marker is None:
        return True  # the existing stage client reads its own format
    commit = marker.group(1)
    for rec in reversed(read_sealed_verdicts(root, mod)):
        if rec.get("commit") == commit and rec.get("cycle") == cycle and rec.get("kind") == "blind_round" \
                and rec.get("verdict") == "PASS" and not rec.get("void") and valid_seal(rec):
            paths = [path for path in rec.get("files", []) if path != "scope_bars.json"]
            paths += M._src_dirs(root, mod)
            return RC.git_touched(root, paths)(commit, head) is False
    return False


def unit_spend_path(unit, store=None):
    """-> path of a card-look unit's per-unit weighted_v2 spend record beside its log in look_store()."""
    if not isinstance(unit, str) or not unit or os.sep in unit or "/" in unit or ".." in unit:
        return None
    return os.path.join(store or look_store(), "%s.spend.json" % unit)


def _write_unit_spend(unit, *, mod, kind, tokens, processes, unmeasured, complete, store=None):
    """Atomically persist one card-look unit's cumulative weighted_v2 spend so maturation_dispatch.gather reads it."""
    if not (isinstance(unit, str) and unit.startswith("rm-card-look-")):
        return None
    path = unit_spend_path(unit, store=store)
    if not path:
        return None
    parent = os.path.dirname(path)
    os.makedirs(parent, exist_ok=True)
    rec = {
        "unit": unit,
        "mod": mod,
        "kind": kind,
        "token_unit": RL.TOKEN_UNIT,
        "tokens": int(tokens),
        "processes": int(processes),
        "unmeasured": bool(unmeasured),
        "complete": bool(complete),
        "updated_at": iso(),
    }
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=parent, prefix=".spend-", suffix=".tmp",
                                         encoding="utf-8", delete=False) as fh:
            json.dump(rec, fh, sort_keys=True)
            tmp = fh.name
        os.replace(tmp, path)
    except OSError as exc:
        if tmp and os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:
                pass
        return PR.could_not_look("unit spend write failed: %s" % exc)
    return path


def _process_spend(result_dict, model=None, *, is_fork_or_resume=False):
    """Read one model process's weighted_v2 spend: watchdog `weighted_tokens` on a cap stop; `modelUsage` (including
    subagents) on a fresh non-fork/non-resume process when valid, else `fork_spend` (strictly `usage`, never adding
    a prepared or prior session's history)."""
    import detached_helper as DH

    if not isinstance(result_dict, dict):
        return PR.could_not_look("process gave no JSON result dict")
    if DH.cap_stopped(result_dict):
        wt = result_dict.get("weighted_tokens")
        if isinstance(wt, int) and not isinstance(wt, bool) and wt >= 0:
            return wt
        return PR.could_not_look(str(result_dict.get("unknown_model") or "cap-stopped process had no weighted_tokens"))
    if not is_fork_or_resume:
        mu = result_dict.get("modelUsage")
        if isinstance(mu, dict) and mu and any(
                isinstance(v, dict) and any(k in v for k in RL.MU_KEYS) for v in mu.values()):
            try:
                tok = RL.run_tokens({"modelUsage": mu})
            except Exception as exc:  # noqa: BLE001
                return PR.could_not_look("process spend unpriceable: %s" % exc)
            if isinstance(tok, int) and not isinstance(tok, bool) and tok >= 0:
                return tok
    return fork_spend(result_dict, model=model)


def card_launch_runner(mod, kind, model, cap, runner, *, game=None, despite=None):
    """Check admission and the shared spend line before each model process in the loop, and accumulate per-unit
    weighted_v2 spend across every model process (prepare, lane 1, looks, fixers, neutral readers)."""
    import control as C
    import detached_helper as DH
    import maturation_dispatch as MD
    import pipeline_control as PC
    import refusal_contract as RCON
    import report_cards as RC
    import spend_watchdog as SW

    stage = "blind_challenge" if kind == "blind_round" else "in_game"
    unit = os.environ.get("RM_ROLE_UNIT") or os.environ.get("RM_DETACHED_UNIT")
    check_order = RC.unit_stop_check(unit)
    left = cap
    advisory = kind == "live_game" and RCON.advisory(kind)
    spend_state = {"tokens": 0, "processes": 0, "unmeasured": False}

    def record_unit_spend(*, complete=False):
        return _write_unit_spend(
            unit, mod=mod, kind=kind, tokens=spend_state["tokens"],
            processes=spend_state["processes"], unmeasured=spend_state["unmeasured"],
            complete=complete,
        )

    def _note_tokens(tok):
        nonlocal left
        if isinstance(tok, int) and not isinstance(tok, bool) and tok >= 0:
            spend_state["tokens"] += tok
            left -= tok
            return True
        spend_state["unmeasured"] = True
        return False

    def spend_left():
        holder = DH.read_record(unit, create=False) if game and unit else None
        readings = RC.run_usage(unit, record=lambda _: holder) if holder else None
        if _is_blind(readings):
            raise CouldNotLook(readings.cause)
        holder_spend = sum(tokens for _, tokens in readings or ())
        try:
            used, ceiling = MD.stage_spend(MD.load_cfg(), mod, stage, 0)
        except PC.Unreadable as exc:
            raise CouldNotLook("the %s card's spend line could not be read: %s" % (stage, exc)) from exc
        if not all(isinstance(value, (int, float)) and math.isfinite(value) for value in (used, ceiling)):
            raise CouldNotLook("the %s card's spend line could not be read" % stage)
        remaining = ceiling - used
        if holder and holder.get("budget_usd"):
            remaining = min(remaining, RL.list_usd_to_weighted(holder["budget_usd"]) - holder_spend)
        return remaining

    if cap is None:
        left = spend_left()
    initial = left

    def bounded(argv, **kwargs):
        # the run's own ordered fix passes its mod's control off here too: the saved-family look of an ordered run
        # (LeaningScrub, 2026-12-15) starts its judge through this runner, not through `look`'s CLI admission
        why = check_order() or C.blocked_with_order({"family": "card_look", "mod": mod, "stage": stage, "game": game,
                                                    "despite_hold": despite},
                                                    "card_look")
        if why:
            raise LoopStop("real_stop", why.cause if _is_blind(why) else str(why))
        account_ok, reason = MD.account_gate()
        if not account_ok:
            raise LoopStop("real_stop", reason)
        available = min(left, spend_left() - (initial - left))
        if available <= 0:
            raise LoopStop("spend_line", "the %s card reached its spend line" % stage)
        is_fork = "--fork-session" in argv
        is_resume = "--resume" in argv or "-r" in argv
        sid = SW._opt(argv, "--session-id") or SW._opt(argv, "--resume") or SW._opt(argv, "-r")
        call_at = time.time()
        spend_state["processes"] += 1
        try:
            result = runner(SW.wrap(argv, available * SW.rate(model) / 1e6, python=sys.executable), **kwargs)
        except BaseException:
            tok_e = None
            if sid:
                try:
                    tok_e, _ = SW.measure(sid, since=call_at if (is_fork or is_resume) else None)
                except RL.UnknownModel:
                    tok_e = None
            _note_tokens(tok_e)
            record_unit_spend(complete=False)
            raise
        answer = None
        if result.stdout:
            try:
                answer = json.loads(result.stdout)
            except ValueError:
                answer = None
        if DH.cap_stopped(answer):
            tok = _process_spend(answer, model=model, is_fork_or_resume=is_fork or is_resume)
            _note_tokens(None if _is_blind(tok) else tok)
            record_unit_spend(complete=False)
            cause = answer.get("unknown_model")
            raise LoopStop("real_stop" if cause else "spend_line",
                           cause or "the %s card reached its spend line" % stage)
        if not result.returncode and isinstance(answer, dict):
            tokens = _process_spend(answer, model=model, is_fork_or_resume=is_fork or is_resume)
            if _is_blind(tokens):
                spend_state["unmeasured"] = True
                record_unit_spend(complete=False)
                if not advisory:
                    raise CouldNotLook(tokens.cause)
            else:
                _note_tokens(tokens)
                record_unit_spend(complete=False)
        else:
            tok = _process_spend(answer, model=model, is_fork_or_resume=is_fork or is_resume) if isinstance(answer, dict) else PR.could_not_look("no JSON")
            if _is_blind(tok) and sid:
                try:
                    tok_m, _ = SW.measure(sid, since=call_at if (is_fork or is_resume) else None)
                except RL.UnknownModel:
                    tok_m = None
                if isinstance(tok_m, int) and not isinstance(tok_m, bool) and tok_m >= 0:
                    tok = tok_m
            _note_tokens(None if _is_blind(tok) else tok)
            record_unit_spend(complete=False)
        return result

    bounded.spend_snapshot = lambda: {
        "tokens": spend_state["tokens"],
        "processes": spend_state["processes"],
        "unmeasured": spend_state["unmeasured"],
        "token_unit": RL.TOKEN_UNIT,
    }
    bounded.finalize_spend = lambda: record_unit_spend(complete=True)
    return bounded


NEUTRAL_VERDICTS = ("sound", "flawed", "unattainable")


def _neutral_verdict(result):
    """The criterion verdict that a neutral reader's reply holds, in any of these forms: the whole reply or a fenced block
    as JSON, or a JSON object inside prose; the key `criterion_verdict` or `verdict`. -> the answer dict with
    `criterion_verdict` set, or None when the reply holds none (no word of prose is read as a verdict)."""
    def of(obj):
        if isinstance(obj, dict):
            word = obj.get("criterion_verdict") or obj.get("verdict")
            if word in NEUTRAL_VERDICTS:
                return dict(obj, criterion_verdict=word)
        return None
    found = of(_json_answer(result))
    if found:
        return found
    text, decoder = str(result.get("result") or ""), json.JSONDecoder()
    for at in (m.start() for m in re.finditer(r"\{", text)):
        try:
            found = of(decoder.raw_decode(text[at:])[0])
        except ValueError:
            continue
        if found:
            return found
    return None


def neutral_read(item, bars, kind, model, store, runner):
    """The neutral reader's read of a bar's locked words (no tool, no file). -> the answer dict (criterion_verdict sound,
    flawed or unattainable, and a reason). A reply with no verdict is a fault of form: the reader is asked once more,
    with a REPAIR line, and a reply with none again gives {"criterion_verdict": None, "unread": <why>}: never a made-up
    verdict, and never a stop (Ignition look rm-card-look-ignition-1-6f7ab0f585eb, 2026-12-10: the reader answered with
    tool calls for a room it did not have, and 1,354,741 weighted tokens ended with no verdict)."""
    ask = ("Review whether the locked criterion is clear and attainable. No tool, file or room exists for this read: the "
           "words below are all you have, and you judge only whether those words are clear and attainable. Reply with "
           "only a JSON object with criterion_verdict (sound, flawed, or unattainable) and a reason.\n%s"
           % json.dumps(bars[item]))
    repair = ("\nREPAIR: your last answer held no criterion_verdict. Answer again with only the JSON object "
              '{"criterion_verdict": "sound" | "flawed" | "unattainable", "reason": "..."}; call no tool.')
    for prompt in (ask, ask + repair):
        with tempfile.TemporaryDirectory(prefix="criterion-", dir=store) as folder:
            launch = judge_launch_spec(folder, kind, model=model)
            result = _judge_process([*launch["argv"], "--tools", ""], folder, launch["env"], prompt, runner)
        answer = _neutral_verdict(result)
        if answer:
            return answer
    return {"criterion_verdict": None, "unread": "the neutral reader returned no criterion verdict after one more ask"}


def run_card_remediation(root, mod, kind, commit, model, runner, inspect, *,
                         fixer_clone=None, take=None, game=None, scene=None, scene_at=None, build_at=None, despite=None):
    """Production transport for the mod judge loop. Only sealed refusals can start a repair."""
    import control as C
    import detached_helper as DH

    store = os.path.join(look_store(), mod, kind)
    os.makedirs(store, mode=0o700, exist_ok=True)
    name = "RIMMANDRAKE_CARD_FIX_%s_%s" % (mod.upper(), uuid.uuid4().hex.upper())
    clone = fixer_clone
    latest = {}
    first = None
    round_records = []
    repairs = []
    regressions = {}
    last_commit = commit
    holds = FileHold(os.path.join(look_store(), "file_holds"))

    def record_event(cause, **details):
        event = {"kind": "judge_loop", "look_kind": kind, "mod": mod, "commit": last_commit, "at": iso(),
                 "cause": cause, "looks": [row.get("look_id") for row in round_records], "repairs": repairs, **details}
        unit = os.environ.get("RM_ROLE_UNIT") or os.environ.get("RM_DETACHED_UNIT")
        if unit:        # the tick matches its own look's end by this unit (maturation_dispatch.look_end)
            event["unit"] = unit
        path = os.path.join(root, "design", "concepts", mod, SEALED_REL)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(event, sort_keys=True) + "\n")
        return event

    def get_clone():
        nonlocal clone
        if clone is None:
            try:
                clone, _ = (take or DH.take_clone)(name)
            except RuntimeError as exc:
                raise CouldNotLook(str(exc)) from exc
        return clone

    def judge(*, packet, commit, **_):
        nonlocal latest, first, last_commit
        last_commit = commit
        result = first
        first = None
        if result is None:
            ready, reason = (verify_fork_target(prep, work_markers=["design/concepts/" + mod, commit], repo_root=root)
                             if prep else (True, ""))      # no prepared session: the look moved to the other machine, cold
            if not ready:
                raise CouldNotLook("the prepared session cannot fork for validation: " + reason)
            validation = ({"blind_repairs": packet["blind_repairs"]}
                          if packet.get("blind_repairs") and _accepts_kwarg(inspect, "blind_repairs") else {})
            result = inspect(commit, prep, room, packet["scope"], **validation)
            round_records.append(result)
        if not valid_seal(result):
            raise CouldNotLook(result.get("needs_conductor") or "the judge returned no sealed verdict")
        if set(result["scope"]) != set(packet["scope"]):
            raise CouldNotLook("the validation did not cover its owed scope")
        latest = result
        return result

    def files_for(line_item, pin):
        table = _commit_json(root, pin, "design/concepts/%s/version/test_table.json" % mod)
        return _scope_read_paths(table, [line_item])

    def repair(refusal, launch, pin, mode, earlier=()):
        nonlocal last_commit
        batch = refusal if isinstance(refusal, list) else [refusal]
        published_commit(launch["clone"], pin)
        stage = "blind_challenge" if kind == "blind_round" else "in_game"
        fixer_id = launch.get("session_id") or (
            launch["argv"][launch["argv"].index("--resume") + 1] if "--resume" in launch["argv"] else str(uuid.uuid4())
        )
        env = dict(launch["env"], RM_JUDGE_FIXER=fixer_id,
                   RM_CARDS_LOOK_STORE=look_store(), RM_CONTROL_DB=C.db_path(), RM_CONTROL_MOD=mod,
                   RM_CONTROL_STAGE=stage)
        for key in ("RM_ROLE_UNIT", "RM_DETACHED_UNIT"):
            if key in os.environ:
                env[key] = os.environ[key]
        game_instruction = ""
        if game:
            import driver_lock
            import game_lock as GL
            env = GL.aim_env(game, env)
            env["RM_DRIVER_PID"] = str(driver_lock.owner_pid())
            for key in (GL.GEN_ENV, GL.GAME_ENV, "WSLENV"):
                if key in os.environ:
                    env[key] = os.environ[key]
            game_instruction = (
                " Use the builder's existing driver lock on %s. Do not release it, focus the game, or take another "
                "game. Deploy and load the published repair on this game, and restage scene %s before returning."
                % (game, scene))
        multi_note = (" Repair ALL %d sealed refusals below in this single fix step until you would say every one "
                      "passes, then publish once for a new blind judge to confirm." % len(batch)
                      if len(batch) > 1 else
                      " Fix the fault until you would say it passes, then publish once for a new blind judge to confirm.")
        fresh_note = ("You are a fresh fixer session taking over from the refusing judge's sealed refusal(s) in "
                      "this room and clone. " if launch.get("fresh") else "")
        all_open_exit = bool(batch) and all(isinstance(r, dict) and r.get("open_exit") for r in batch)
        open_exit_note = (
            (" These refusals came from an open blind stage exit at the cycle seal (unmet lane-1 rows, reruns, or "
             "exit checks). If the mod or its check has a real gap, repair it test first and publish as above. If no "
             "code or test edit is needed and a fresh blind look should simply rerun to settle the open exit, make no "
             "edits and return {\"rerun\": true, \"commit\": \"%s\", \"why\": \"<what was verified>\"}." % pin)
            if (mode == "mod_fault" and all_open_exit) else ""
        )
        instruction = (
            ("Repair the sound mod fault. The judged commit is %s.%s Write and run a regression test on the judged "
             "commit before editing the implementation, then run it green. Keep the test in the published fix. "
             "When your fix changes the mod's code (under Source/ other than Source/SelfTest/, Defs/, or Patches/) "
             "and design/concepts/%s/version/build_state.md exists, update the build_state.md rows of the bars you "
             "touched in the same commit (the new blind judge's sealed validation is the independent read of the "
             "change). "
             "Return red_on_judged and green_on_fix as JSON booleans (true: the test failed on the judged commit; "
             "true: it passes on the fix), test_id (the repo-relative test file; or test_ids for several), "
             "and test_command, red_rc, and green_rc (the two exit codes, as integers). If the fault is already gone at the test baseline because "
             "another commit repaired it, do not stop: publish only the regression test, seen red on the judged commit "
             "and green on the baseline, and also return already_repaired_by (the sha on origin/main that repaired it).%s"
             % (latest.get("commit") or pin, multi_note, mod, open_exit_note))
            if mode == "mod_fault" else
            ("Repair the check or scene you found wrong.%s Leave the mod and locked criterion alone. Show a PASS "
             "and a FAIL at relevant thresholds without fitting the test to this evidence. Return pass_at_threshold, "
             "fail_at_threshold and evidence_in_hand_determined." % multi_note)
        )
        ref_section = (("\nSealed refusals (%d)\n%s" % (len(batch), json.dumps(batch)))
                       if len(batch) > 1 else ("\nSealed refusal\n%s" % json.dumps(batch[0])))
        prompt = (
            "%sThe program sealed your decision. Work in the added clone %s. Use %s as the test baseline. "
            "Follow CLAUDE.md there. %s%s Use ./publish from the clone for the changed files. "
            "Return a JSON object with commit (the PUBLISHED sha), published_from and the test readings. "
            "If you cannot finish, return stop_reason. Earlier fix tests: %s. Rerun every listed test on the new "
            "build. Return earlier_tests keyed by test_id, with class green, real_return, or wrong_test. If wrong, "
            "repair the test and return the two fair threshold readings for it.%s"
            % (fresh_note, launch["clone"], pin, instruction, game_instruction, json.dumps(list(earlier)), ref_section)
        )
        argv = [*launch["argv"], "--tools", "Read,Glob,Grep,Bash,Write,Edit",
                "--settings", C.claude_settings(clone=launch["clone"])]
        result = _judge_process(argv, launch["cwd"], env, prompt, runner, limit=time_budget.LAUNCH_S)
        fix = _json_answer(result)
        if mode == "mod_fault" and all_open_exit and isinstance(fix, dict) and fix.get("rerun") is True:
            if fix.get("commit") and published_commit(launch["clone"], fix["commit"]) != pin:
                raise Refused("an open-exit rerun cannot advance the commit without test-first proof")
            fix.pop("test_id", None)
            fix.pop("test_ids", None)
            fix.update(commit=pin, changed_files=[], rerun=True)
            receipt = {"kind": "open_exit_rerun", "commit": pin, "baseline": pin, "look_id": latest.get("look_id"),
                       "clauses": [r.get("clause") for r in batch if isinstance(r, dict) and r.get("clause")],
                       "why": str(fix.get("why") or ""), "fresh_fixer": bool(launch.get("fresh"))}
            if launch.get("fresh") and launch.get("escaped_context_tokens") is not None:
                receipt["escaped_context_tokens"] = launch["escaped_context_tokens"]
            repairs.append(receipt)
            return fix
        if not isinstance(fix, dict) or not fix.get("commit"):
            raise CouldNotLook(str(fix.get("stop_reason") or "the repair gave no published commit")
                               if isinstance(fix, dict) else "the repair gave no readable result")
        if os.path.realpath(str(fix.get("published_from") or "")) != os.path.realpath(launch["clone"]):
            raise Refused("the repair must publish from its assigned clone")
        fixed = published_commit(launch["clone"], fix["commit"])
        if fixed == pin or _is_blind(_git(launch["clone"], "merge-base", "--is-ancestor", pin, fixed)):
            raise Refused("the published repair must advance the judged commit")
        try:
            published_commit(root, fixed)
        except Refused:
            fetched = _git(root, "fetch", "origin", "main")
            if _is_blind(fetched):
                raise CouldNotLook(fetched.cause)
            published_commit(root, fixed)
        changed = _git(root, "diff", "--name-only", "-z", pin, fixed)
        if _is_blind(changed):
            raise CouldNotLook(changed.cause)
        fixed_files = [path for path in os.fsdecode(changed).split("\0") if path]
        if not fixed_files:
            raise Refused("the repair changed no file")
        # Stop 3 attributes paths to this repair alone. Census validation below still
        # reads pin..fixed, including intervening code and page changes by other runs.
        repair_changed = _git(root, "diff", "--name-only", "-z", fixed + "^", fixed)
        if _is_blind(repair_changed):
            raise CouldNotLook(repair_changed.cause)
        repair_files = [path for path in os.fsdecode(repair_changed).split("\0") if path]
        fix.update(commit=fixed, changed_files=repair_files)
        if mode == "mod_fault":
            verify_mod_fix(fix, room)
            tids = [t for t in (fix.get("test_ids") or ()) if isinstance(t, str) and t]
            if isinstance(fix.get("test_id"), str) and fix["test_id"] and fix["test_id"] not in tids:
                tids.insert(0, fix["test_id"])
            if not tids or any(_is_blind(git_show_bytes(root, fixed, _check_safe_rel(t))) for t in tids):
                raise Refused("the repair did not publish its named regression test")
            fix.setdefault("test_id", tids[0])
            fix["test_ids"] = tids
            if (not fix.get("test_command") or type(fix.get("red_rc")) is not int or not fix["red_rc"]
                    or type(fix.get("green_rc")) is not int or fix["green_rc"] != 0):
                raise Refused("the repair did not give its command and red/green exit codes")
            readings = fix.get("earlier_tests") or {}
            for row in earlier:
                reading = earlier_reading(readings, row["test_id"])
                if reading is None or reading.get("class") not in ("green", "real_return", "wrong_test"):
                    raise Refused("the repair did not rerun earlier test %s" % row["test_id"])
                regressions[row["test_id"]] = reading
            import mod_built as MB
            page_rel = "design/concepts/%s/%s" % (mod, MB.PAGE)
            if not _is_blind(git_show_bytes(root, pin, page_rel)):
                code_changed = MB.code_changes_at(root, mod, fixed, fixed_files)
                if code_changed:
                    if page_rel not in fixed_files:
                        raise Refused(
                            "the mod fix changed code (%s) without updating %s in the same commit; path to pass: "
                            "update the %s rows of the bars you touched and publish them with the fix"
                            % (", ".join(code_changed[:3]), page_rel, MB.PAGE))
                    if not MB.page_not_older_than_code(root, mod, fixed):
                        raise Refused(
                            "the mod fix left %s older than the code change in %s; path to pass: "
                            "update %s in the same commit as (or after) the code change"
                            % (page_rel, fixed[:10], page_rel))
        else:
            verify_check_repair(fix)
        if fix.get("already_repaired_by") is not None:     # the fix is only the test; name the commit that repaired
            by = fix["already_repaired_by"]
            if mode != "mod_fault" or not isinstance(by, str) or _is_blind(
                    _git(root, "merge-base", "--is-ancestor", published_commit(root, by), fixed)):
                raise Refused("already_repaired_by must name a commit on origin/main inside the published fix")
            fix["already_repaired_by"] = published_commit(root, by)
        last_commit = fixed
        receipt_keys = ("test_id", "test_ids", "test_command", "red_rc", "green_rc", "pass_at_threshold",
                        "fail_at_threshold", "already_repaired_by")
        receipt = {"kind": mode, "commit": fixed, "baseline": pin, "look_id": latest.get("look_id"),
                   "clauses": [r.get("clause") for r in batch if isinstance(r, dict) and r.get("clause")],
                   "fresh_fixer": bool(launch.get("fresh")),
                   **{key: fix[key] for key in receipt_keys if key in fix}}
        if launch.get("fresh") and launch.get("escaped_context_tokens") is not None:
            receipt["escaped_context_tokens"] = launch["escaped_context_tokens"]
        repairs.append(receipt)
        return fix

    def fix_mod(*, refusal, launch, commit, refusals=None, **_):
        result = repair(refusals or [refusal], launch, commit, "mod_fault", fix_tests)
        for tid in result.get("test_ids") or ([result["test_id"]] if result.get("test_id") else ()):
            if not any(row["test_id"] == tid for row in fix_tests):
                fix_tests.append({"test_id": tid, "commit": result["commit"]})
        return result

    def repair_check(*, refusal, judge_session, refusals=None, launch=None):
        batch = list(refusals) if refusals else [refusal]
        if launch is None:
            sid = judge_session["session_id"]
            ctx = session_context_tokens(judge_session, session_id=sid)
            launch = fixer_launch_spec(sid, room, get_clone(), model=model, context_tokens=ctx)
        fixer_id = launch["session_id"]
        held_items = []
        try:
            for ref in batch:
                item = ref["clause"]
                if item not in held_items:
                    holds.hold(item, fixer_id, files_for(item, last_commit))
                    held_items.append(item)
            return repair(batch, launch, last_commit, "check")
        finally:
            for item in held_items:
                holds.release(item)

    def neutral(item, _, __):
        return neutral_read(item, bars, kind, model, store, runner)

    def touched(before, after):
        import report_cards as RC

        cur_build, cur_ml = build_at(after) if build_at else (None, None)
        _, eligible, _ = look_inputs(root, mod, kind, after, current_build=cur_build, mod_list_hash=cur_ml)
        if kind == "blind_round":
            return eligible
        current_scene = scene_at(after)
        scene_changed = current_scene != scene_at(before)
        return [item for item in eligible if item in current_scene["bars"]
                and (scene_changed or RC.git_touched(root, files_for(item, after))(before, after) is not False)]

    fix_tests = []
    try:
        with tempfile.TemporaryDirectory(prefix="loop-", dir=_room_parent(mod, kind)) as room:
            prep = prepare(root, mod, kind, commit, model, runner, game=game, despite=despite)
            first = inspect(commit, prep, room, None)
            # The refusing session's actual model also selects its repair backend.
            model = (first.get("judge_session") or {}).get("model") or model
            round_records.append(first)
            if first.get("verdict") != "REFUSE" or not first.get("starts_fix"):
                return first
            tt_at = _commit_json(root, commit, "design/concepts/%s/version/test_table.json" % mod)
            bars = _bar_words(root, mod, commit, tt_at,
                              [b["id"] for b in tt_at.get("bars", []) if isinstance(b, dict) and b.get("id")])
            prior = {}
            for row in read_sealed_verdicts(root, mod):
                if (row.get("look_id") != first["look_id"] and row.get("version") == first["version"]
                        and row.get("starts_fix") and valid_seal(row)):
                    for ref in row["refusals"]:
                        item = ref["clause"]
                        prior[item] = prior.get(item, 0) + 1
            loop = run_judge_loop(
                root, mod, kind, commit, first["scope"], room, "judge.md", bars, judge,
                mod_fixer_fn=fix_mod, check_repair_fn=repair_check, neutral_fixer_fn=neutral,
                alarm_fn=lambda item, why: record_event("REFUSAL_NOTHING_COULD_EVER_PASS", bar=item, why=why),
                earlier_tests_fn=lambda _, tests: [row for row in tests
                                                   if regressions[row["test_id"]]["class"] != "green"],
                class_red_test_fn=lambda row, _: regressions[row["test_id"]],
                touched_since_fn=touched, file_holds=holds, line_item_files=files_for,
                prep_rec=prep, fixer_clone=get_clone, model=model, prior_bar_refusals=prior,
                check_ids={tid: (row.get("file") if isinstance(row, dict) else None)
                           for tid, row in (tt_at.get("tests") or {}).items()},
            )
        cause = ("circle" if loop["needs_conductor"] else "loop_reading") if loop["stopped"] else "validated"
        details = {key: loop[key] for key in ("stopped", "needs_conductor", "alarms", "neutral_reads")}
    except LoopStop as exc:
        cause, details = exc.cause, {"why": str(exc)}
    except RouteWait as exc:        # no room, a hold or a stop: it ends by itself and spends no trial of the look
        cause, details = "wait", {"why": str(exc)}
    except HarnessFault as exc:     # the judge's verdict stayed malformed after its one re-ask: ours, never the mod's
        cause, details = "wait", {"why": "harness fault: %s" % exc, "harness_fault": "malformed_verdict"}
    except (Refused, CouldNotLook, OSError, ValueError, C.Unreadable, RL.UnknownModel, subprocess.SubprocessError) as exc:
        cause, details = "real_stop", {"why": str(exc)}
    finally:
        if clone and not fixer_clone and take is None:
            _, why = DH.evict_clone(name, clone)
            if why:
                print(why, file=sys.stderr)
    verdict = latest or (round_records[-1] if round_records else {})
    if callable(getattr(runner, "spend_snapshot", None)):
        snap = runner.spend_snapshot()
        if snap.get("unmeasured"):
            details["spend_unmeasured"] = True
        elif isinstance(snap.get("tokens"), int) and not isinstance(snap.get("tokens"), bool) and snap["tokens"] >= 0:
            details["spend_tokens"] = snap["tokens"]
            details["token_unit"] = snap.get("token_unit") or RL.TOKEN_UNIT
    event = record_event(cause, **details)
    if cause == "validated" and verdict.get("verdict") in ("PASS", "POLISH", "LATER STAGE", "TO HIS EYE"):
        return {**verdict, "loop": event}
    return {"verdict": "STOPPED", "commit": last_commit, "loop": event}


def run_cycle(root, mod, commit, model, cycle, cap, runner, *, take=None, publish=None):
    import detached_helper as DH
    import maturation as M

    name = "RIMMANDRAKE_CARD_LOOK_%s_%s" % (mod.upper(), commit[:12].upper())
    clone, _ = (take or DH.take_clone)(name)
    bounded = card_launch_runner(mod, "blind_round", model, cap, runner)

    def inspect(pin, prep, room, scope, *, blind_repairs=()):
        return look(clone, mod, "blind_round", pin, model, bounded, prep=prep, cycle=cycle, room=room,
                    look_options={"applicable": scope, "open_exit_refuses": True, "blind_repairs": list(blind_repairs)})

    try:
        rec = M.blind_facts(clone, mod)
        if rec.get("owed") != "cycle" or rec.get("cycle") != cycle:
            raise Refused("blind cycle %d is no longer owed" % cycle)
        verdict = run_card_remediation(clone, mod, "blind_round", commit, model, bounded, inspect, fixer_clone=clone)
        paths = ["design/concepts/%s/%s" % (mod, SEALED_REL)]
        if verdict.get("cycle_evidence"):
            paths.append(verdict["cycle_evidence"])
        polish_rel = "design/concepts/%s/version/polish.md" % mod
        polish_dirty = _git(clone, "status", "--porcelain", "--", polish_rel)
        if verdict.get("polish_lines_written") or (not _is_blind(polish_dirty) and bool(polish_dirty.strip())):
            paths.append(polish_rel)
        if verdict.get("sealed") or verdict.get("loop"):
            if publish:
                publish(clone, paths)
            else:
                res = runner(["./publish", "-m", "maturation: %s blind look on %s" % (mod, commit[:12]), *paths],
                             cwd=clone, text=True, capture_output=True, timeout=time_budget.PUBLISH_S)  # budget: class=publish
                if res.returncode or not re.search(r"(?m)^PUBLISHED [0-9a-f]+$", res.stdout):
                    raise Refused((res.stderr or res.stdout or "the verdict could not be published").strip())
        return verdict
    finally:
        bounded.finalize_spend()
        if take is None:
            _, why = DH.evict_clone(name, clone)
            if why:
                print(why, file=sys.stderr)


def _payload_blobs(root, commit, base, scopes, shippable, about=True):
    """-> {path under base: Git blob id} of the shippable files that scopes hold at commit (no About/ when about is
    False: a member of Baroque Biomes deploys without its About folder)."""
    tree = _git(root, "ls-tree", "-r", "-z", commit, "--", *scopes)
    if _is_blind(tree):
        raise CouldNotLook(tree.cause)
    expected = {}
    for entry in tree.split(b"\0"):
        if not entry:
            continue
        metadata, path = entry.split(b"\t", 1)
        mode, _, blob = metadata.split()
        rel = os.fsdecode(path)[len(base):]
        if shippable(rel) and (about or not rel.startswith("About/")):
            if mode not in (b"100644", b"100755"):
                raise CouldNotLook("the commit has no plain payload file for %s" % rel)
            expected[rel] = blob
    return expected


def _homed_parts(root, mod, commit, homes, shippable):
    """-> [(label prefix, deployed folder, {rel: blob}, the deployed files' filter)] of a mod built inside other mods'
    folders: one part per home that ships a file of the mod. homes: build_match.home_folders."""
    if not isinstance(homes, list) or not homes:
        raise CouldNotLook("the deployed folders of the homes of %s could not be found" % mod)
    parts = []
    for h in homes:
        base = h["folder"].rstrip("/") + "/"
        only = [x[len(base):] for x in h.get("only") or ()]
        expected = _payload_blobs(root, commit, base, list(h.get("only") or [h["folder"]]), shippable,
                                  about=not h.get("member"))
        if not expected:
            continue                    # this home ships no file of the mod (its part is C# only, in the home's DLL)
        if not h.get("deployed"):
            raise CouldNotLook("the deployed folder of %s could not be found" % h["folder"])
        keep = ((lambda rel, only=only: any(rel == o or rel.startswith(o + "/") for o in only)) if only else
                (lambda rel, member=bool(h.get("member")): not (member and rel.startswith("About/"))))
        parts.append((base, h["deployed"], expected, keep))
    return parts


def build_refusal(reading):
    """-> the refusal of a loaded_build reading that holds a fault: a WrongBuild when a deploy and a reload cure it (a loaded
    DLL that is not the committed file, a DLL not loaded, a DLL loaded from outside the mod), else a Refused (a wrong game
    or a wrong mod list: a reload of this mod does not cure it)."""
    why = "%s. Path to pass: load the judged build on the named game." % "; ".join(reading["why"])
    return (WrongBuild if reading["verdict"] in BUILD_FAULTS else Refused)(why)


def deployed_commit(root, mod, commit, folder, started, *, expected_folder=None, payload_holds=None):
    """Read the deploy payload against Git's blob IDs and show it was in place before the game started. folder: the
    mod's deployed folder; for a mod built inside other mods' folders (design/concepts/<Mod>/code_home.json), the list
    of its homes that build_match.home_folders reads, each with its own deployed folder: a whole home is read whole, a
    home with an `only` list on the files that `only` names and on no other file of that folder (item
    RIMMANDRAKE_READ_HOMED_MOD_IN_JUDGE_ROOM_DEPLOY)."""
    import build_match as BM
    import deploy_custom_mods as D
    import rerun_relation as RR

    if expected_folder is not None:
        # A generated carrier is produced by the actual composer from the judged
        # commit; all its files, including generated metadata, remain required.
        fmt = _git(root,"rev-parse","--show-object-format")
        if _is_blind(fmt):
            raise CouldNotLook(fmt.cause)
        algorithm = "sha256" if fmt.strip() == b"sha256" else "sha1"
        expected = {}
        for rel,path in BM._files(expected_folder):
            if not D.shippable(rel):
                continue
            size = os.path.getsize(path)
            blob = hashlib.new(algorithm,b"blob %d\0" % size)
            with open(path,"rb") as source:
                for chunk in iter(lambda:source.read(65536),b""):
                    blob.update(chunk)
            expected[rel] = blob.hexdigest().encode("ascii")
        parts = [("",folder,expected,lambda rel:True)]
    elif RR.code_homes(mod, root):
        parts = _homed_parts(root, mod, commit, folder, D.shippable)
    else:
        if not folder:
            raise CouldNotLook("the deployed folder could not be found")
        prefix = "src/RimMandrake/%s/" % mod
        parts = [("", folder, _payload_blobs(root, commit, prefix, [prefix], D.shippable), lambda rel: True)]
    # the deploy keeps every file a DEPLOY_HOLD.txt pattern names out of the game copy (and leaves an old copy as it is):
    # those files are no part of the payload on either side (selftest_judge_deploy_reads_holds.py; GimmeSomeSlack's
    # held northstar/ proof JSONs refused every live look, 2026-12-10)
    holds = D.load_holds() if payload_holds is None else payload_holds

    def unheld(top, rel):
        return D.hold_for(holds, "%s/%s" % (os.path.basename(os.path.normpath(top)), rel)) is None
    parts = [(label, top, {rel: b for rel, b in expected.items() if unheld(top, rel)}, keep)
             for label, top, expected, keep in parts]
    if not any(expected for _l, _f, expected, _k in parts):
        raise CouldNotLook("the commit has no deployed payload for %s" % mod)
    digest = hashlib.sha256()
    try:
        for label, top, expected, keep in parts:
            files = [(rel, path) for rel, path in BM._files(top) if D.shippable(rel) and keep(rel) and unheld(top, rel)]
            deployed_rels = {rel for rel, _ in files}
            if set(expected) != deployed_rels:
                def named(rels):            # the first few names, so the refusal says which files differ
                    rels = sorted(rels)
                    return ", ".join(rels[:5]) + (" and %d more" % (len(rels) - 5) if len(rels) > 5 else "") or "none"
                raise WrongBuild("the deployed payload%s has a different file list from %s (missing: %s; extra: %s); "
                              "deploy and load that commit"
                              % (" of " + label.rstrip("/") if label else "", commit,
                                 named(set(expected) - deployed_rels), named(deployed_rels - set(expected))))
            dirs = {top}
            for rel, path in files:
                parent = os.path.dirname(path)
                while parent not in dirs:
                    dirs.add(parent)
                    parent = os.path.dirname(parent)
                with open(path, "rb") as fh:
                    before = os.fstat(fh.fileno())
                    header = b"%d\0" % before.st_size
                    blob = hashlib.sha256() if len(expected[rel]) == 64 else hashlib.sha1()
                    blob.update(b"blob %d\0" % before.st_size)
                    digest.update(os.fsencode(label + rel) + b"\0" + header)
                    for chunk in iter(lambda: fh.read(65536), b""):
                        blob.update(chunk)
                        digest.update(chunk)
                    after = os.stat(path)
                if (before.st_ino, before.st_size, before.st_ctime_ns, before.st_mtime_ns) != (
                        after.st_ino, after.st_size, after.st_ctime_ns, after.st_mtime_ns):
                    raise CouldNotLook("the deployed file changed during the reading: %s" % (label + rel))
                if blob.hexdigest().encode("ascii") != expected[rel]:
                    raise WrongBuild("the deployed %s differs from %s; deploy and load that commit" % (label + rel, commit))
                if max(after.st_mtime, after.st_ctime) >= started:
                    raise WrongBuild("the deployed %s changed at or after the game start; reload that build" % (label + rel))
            for path in dirs:
                st = os.stat(path)
                if max(st.st_mtime, st.st_ctime) >= started:
                    raise WrongBuild("a deployed directory changed at or after the game start; reload that build")
    except OSError as exc:
        raise CouldNotLook("the deployed payload could not be read: %s" % exc) from exc
    return "sha256:" + digest.hexdigest()


EVERY_THING = 1_000_000     # more things than a capture rect can hold: the cap of jawa/list_things, lifted


class LiveEvidence:
    """The builder's foreground reader keeps the unit's lock and takes evidence from the committed scene contract."""

    def __init__(self, root, mod, game, contract, folder, bridge, commit, scene=None, despite=None):
        self.root, self.mod, self.game = root, mod, game
        self.contract, self.folder, self.bridge = contract, folder, bridge
        self.commit, self.scene = commit, scene
        # --despite-hold WHY: the look reads its driver lock past the game's pipe hold (the walk card's own hold); his
        # OWNER hold still refuses (selftest_judge_beside_despite_hold.py)
        self.despite = despite.strip() if isinstance(despite, str) and despite.strip() else None

    def call(self, tool, **args):
        from scene_core import CallFailed, Fault, ReplyLost
        # One lost reply is answered by one more call on a new connection: the loop's fixer redeploys and restarts this
        # game (its prompt says so), which closes the socket the look opened; three FlowWorks loops stopped as real_stop
        # there on 2026-12-11 (selftest_live_evidence_reconnect.py). The calls here read, pause or capture: a repeat
        # changes nothing. A second lost reply is could-not-look.
        for attempt in (1, 2):
            try:
                answer = self.bridge.call(tool, args)
                break
            except ReplyLost as exc:
                if attempt == 2:
                    raise CouldNotLook("%s: %s" % (tool, exc)) from exc
            except (CallFailed, Fault) as exc:
                raise CouldNotLook("%s: %s" % (tool, exc)) from exc
        if not isinstance(answer, dict) or answer.get("success") is False:
            # the tool's own reason and the arguments: the reading that names the cause at the moment of the fault
            why = (answer.get("message") or answer.get("error")) if isinstance(answer, dict) else type(answer).__name__
            raise CouldNotLook("%s gave no usable evidence: %s (args %s)" % (tool, str(why)[:300], json.dumps(args, default=str)[:300]))  # cut-ok: a display cut of the refusal reason and its arguments, read once
        return answer

    def scene_telemetry(self, until=None):
        """The telemetry record of this scene's run on this game (scene_telemetry.for_look), read from this machine's store."""
        import scene_telemetry as ST
        import site_watch as SW
        try:
            port = SW.port_of(self.game)
        except Exception as exc:  # noqa: BLE001 - a game of another machine has no record here
            return {"match": "none", "why": "no record of %s on this machine: %s" % (self.game, exc)}
        return ST.for_look(port, self.scene, time.time() if until is None else until)

    def site_census(self):
        """One quiet reading of every map through this look's bridge (site_watch.census; judged by site_reading)."""
        import site_watch as SW
        return SW.census(lambda tool, params: self.call(tool, **params), trigger="judge_beside")

    def identity(self):
        import build_match as BM
        import game_instance as GI
        import game_names as GN
        import game_paths as GP
        import loaded_build as LB

        letter = GI.check_name(self.game)     # a NAME ('Steve1') of the default game is still the default game
        mods = os.path.join(GI.game_dir(letter), "Mods")
        config = GP.MODS_CONFIG if letter == GI.DEFAULT else os.path.join(GI.data_dir(letter), "Config", "ModsConfig.xml")
        homes = BM.home_folders(self.root, self.mod, mods)       # a mod built inside other mods' folders
        folder = homes if homes is not None else BM._mod_folder(self.root, self.mod, mods)[1]
        receipt = self.call("jawa/running_mods", **LB.CALL)
        try:
            procs = GI.procs(self.game)
        except GI.Blind as exc:
            raise CouldNotLook(str(exc)) from exc
        if len(procs) != 1 or not procs[0]["start"] or procs[0]["pid"] != (receipt.get("loaded") or {}).get("pid"):
            raise CouldNotLook("the game process and the running mod receipt could not be matched")
        import committed_compose as CC
        import deploy_custom_mods as D
        try:
            manifest = CC.manifest_for(self.root,self.commit,self.mod)
            if manifest is not None:
                folder = BM.deployed_folder(mods,manifest["about"]["packageId"],manifest["target"])
                if not folder:
                    raise CouldNotLook("the committed composed carrier is not deployed")
                with CC.payload(self.root,self.commit,self.mod,D.load_holds(),manifest) as expected:
                    deployed = deployed_commit(self.root,self.mod,self.commit,folder,procs[0]["start"],
                                               expected_folder=expected["folder"],payload_holds=expected["holds"])
                    reading = LB.loaded_host(self.root,expected["pid"],receipt,folder,expected["folder"],
                                             mods_dir=mods,config=config,expected_game=GN.key(GN.show(self.game)))
            else:
                deployed = deployed_commit(self.root,self.mod,self.commit,folder,procs[0]["start"])
                reading = LB.loaded(self.root,self.mod,receipt,mods_dir=mods,config=config,
                                    expected_game=GN.key(GN.show(self.game)))
        except CC.CouldNotCompose as exc:
            raise CouldNotLook(str(exc)) from exc
        if reading["verdict"] in LB.FAULTS:
            raise build_refusal(reading)
        if reading["verdict"] not in (LB.MATCH, LB.NO_ASM) or not reading.get("fingerprint"):
            raise CouldNotLook("the game could not identify its loaded build: %s" % "; ".join(reading["why"]))
        return deployed, reading["fingerprint"]

    def holder(self, _game):
        import game_lock as GL
        reading = GL.query(self.game, pipe=False) if self.despite else GL.query(self.game)
        if not reading.get("mine") or reading.get("pipe_hold") or reading.get("owner_hold"):
            raise Refused("the game's driver lock is unavailable to this run: %s" % reading["line"])
        return reading.get("generation")

    def acquire_for_look(self, game, _look_id):
        self.generation = self.holder(game)

    def restore_builder(self, _game, _previous, _look_id):
        # The foreground command uses the existing driver lock. It leaves that lock with the builder.
        pass

    def loaded_build(self):
        return self.identity()[0]

    def pause(self):
        self.call("rimworld/pause_game", pause=True)

    def read_tick(self):
        if self.holder(self.game) != self.generation:
            raise CouldNotLook("the driver lock changed during the look")
        return self.call("rimworld/get_game_info").get("ticksGame")

    def read_state(self, name):
        """One state read of the scene contract, without the reply's `operation` (the bridge's own id and duration of
        that call, new in every reply): the read is evidence of the game, and the fingerprint of a paused game is one."""
        row = dict(self._read_state(name))
        row.pop("operation", None)
        return row

    def _read_state(self, name):
        if name == "map":
            return self.call("jawa/map_info")
        tr = (self.contract.get("thing_reads") or {}).get(name)
        if tr is not None:
            # a read-only reflection read of the things in one capture rect (the companion's own read-only list holds
            # jawa/thing_read): what a picture alone cannot name, such as the look a lamp stores in its StyleDef
            args = {"members": ",".join(tr["members"]), "rect": ",".join(map(str, self.contract["captures"][tr["rect"]])),
                    "limit": EVERY_THING}
            if tr.get("defName"):
                args["defName"] = ",".join(tr["defName"])
            row = self.call("jawa/thing_read", **args)
            if row.get("truncated") is not False:
                raise CouldNotLook("the thing read %s was incompletely read" % name)
            return row
        cr = (self.contract.get("comp_reads") or {}).get(name)
        if cr is not None:
            # a read-only reflection read of named fields of one map component, every entry of each collection, nested to
            # the declared depth: what neither a picture nor a list of things holds, such as the cells a fallen wire shocks
            row = self.call("jawa/map_comp_read", comp=cr["comp"], members=",".join(cr["members"]),
                            limit=EVERY_THING, depth=cr.get("depth", 1))
            if row.get("cut") != [] or row.get("missing"):
                raise CouldNotLook("the map component read %s was incompletely read (cut %s, missing %s)"
                                   % (name, row.get("cut", "unsaid"), row.get("missing")))
            return row
        if name not in self.contract["captures"]:
            raise CouldNotLook("no capture rect named %s in this scene" % name)
        # the tool returns 200 things when the caller names no limit, and a station can hold more (a burning grass bank
        # held 774, 2026-12-04): name a count that no rect reaches. A list that the tool still cut stops the look below.
        row = self.call("jawa/list_things", rect=",".join(map(str, self.contract["captures"][name])),
                        includePawns=True, limit=EVERY_THING)
        if row.get("isCompleteList") is not True:
            raise CouldNotLook("the things in the capture rect were incompletely read")
        return row

    def process(self):
        """-> {pid, start} of the one game process of this game: an earlier state is attached only in the run of the
        game that it was taken in."""
        import game_instance as GI
        try:
            procs = GI.procs(self.game)
        except GI.Blind as exc:
            raise CouldNotLook(str(exc)) from exc
        if len(procs) != 1 or not procs[0].get("start"):
            raise CouldNotLook("the game process could not be read as one process")
        return {"pid": procs[0]["pid"], "start": procs[0]["start"]}

    def save_state(self, state):
        """Take the program's evidence of the earlier state `state` as the game stands now: the captures and state reads
        that the contract's `states` part names, stamped with the loaded build, the game process and the game tick, and
        keep it (with each picture's sha256) for the look that follows. A tick that moved while it was taken stops it.
        -> the record."""
        part = (self.contract.get("states") or {}).get(state)
        if not isinstance(part, dict) or not self.scene:
            raise Refused("the committed scene names no earlier state %r" % (state,))
        build, _mod_list = self.identity()
        proc = self.process()
        self.pause()
        tick = self.read_tick()
        if tick is None:
            raise CouldNotLook("could not read the game tick of the earlier state %s" % state)
        where = state_dir(self.mod, self.game, self.scene, state)
        os.makedirs(os.path.dirname(where), mode=0o700, exist_ok=True)
        fresh = tempfile.mkdtemp(prefix=state + "-", dir=os.path.dirname(where))
        kept, self.folder = self.folder, fresh
        try:
            caps = []
            for name in part["captures"]:
                path = self.take_capture(name)["path"]
                caps.append({"name": name, "file": os.path.basename(path), "sha256": sha256_file(path)})
            reads = [{"name": n, "data": self.read_state(n)} for n in part.get("state_reads") or ()]
            if self.read_tick() != tick:
                raise CouldNotLook("the game tick moved while the earlier state %s was taken" % state)
            rec = {"mod": self.mod, "game": self.game, "scene": self.scene, "state": state, "part": part,
                   "commit": self.commit, "build": build, "process": proc, "tick": tick, "captures": caps,
                   "state_reads": reads, "at": iso()}
            with open(os.path.join(fresh, "state.json"), "w", encoding="utf-8") as fh:
                json.dump(rec, fh, sort_keys=True)
        except BaseException:
            shutil.rmtree(fresh, ignore_errors=True)
            raise
        finally:
            self.folder = kept
        shutil.rmtree(where, ignore_errors=True)
        os.rename(fresh, where)
        return rec

    def earlier_state(self, state):
        """-> the kept evidence of the earlier state `state` ({build, tick, captures: [{name, path}] copied into this
        look's evidence folder, state_reads: [{name, data}]}), or None when none was taken. Evidence taken in another run
        of the game, for another contract part of the state, or whose picture changed since, stops the look."""
        where = state_dir(self.mod, self.game, self.scene or "", state)
        path = os.path.join(where, "state.json")
        if not self.scene or not os.path.isfile(path):
            return None
        try:
            with open(path, encoding="utf-8") as fh:
                rec = json.load(fh)
        except (OSError, ValueError) as exc:
            raise CouldNotLook("the earlier state %s could not be read: %s" % (state, exc)) from exc
        if rec.get("process") != self.process():
            raise CouldNotLook("the earlier state %s was taken in another run of the game: stage it and capture it again"
                               % state)
        if rec.get("part") != (self.contract.get("states") or {}).get(state) or rec.get("mod") != self.mod \
                or rec.get("scene") != self.scene:
            raise CouldNotLook("the earlier state %s was taken for another contract of the scene: capture it again" % state)
        caps = []
        for c in rec.get("captures") or ():
            src = os.path.join(where, os.path.basename(str(c.get("file"))))
            if not os.path.isfile(src) or sha256_file(src) != c.get("sha256"):
                raise CouldNotLook("the earlier state %s's capture %s is missing or changed since it was taken"
                                   % (state, c.get("name")))
            local = os.path.join(self.folder, "%s.%s" % (state, os.path.basename(src)))
            shutil.copyfile(src, local)
            caps.append({"name": c["name"], "path": local})
        return {"build": rec.get("build"), "tick": rec.get("tick"), "captures": caps,
                "state_reads": list(rec.get("state_reads") or ())}

    def scene_fingerprint(self):
        return _seal_digest({"map": self.read_state("map"), "build": self.identity(),
                             "captures": {name: self.read_state(name) for name in self.contract["captures"]}})

    def look_input_context(self):
        """What this producer staged beyond its committed contract: nothing. It reads no game: a reading (pixels, tick,
        state-read values) decides nothing about whether a sealed look still applies (look_input_identity.py)."""
        import look_input_identity as LI
        return dict(LI.LIVE_EVIDENCE)

    def take_capture(self, name, rect=None):
        import scene_names
        import scene_world

        x, z, w, h = rect if rect is not None else self.contract["captures"][name]
        stem = name + "-" + uuid.uuid4().hex[:8]
        local = os.path.join(self.folder, stem + ".png")
        if self.contract.get("capture_with") == "screen":
            # The game's own screen capture of the rect, copied into the room: jawa/artboard_capture drew one of five Graffiti
            # wall rows where this capture of the same rect at the same tick drew all (ArchBig, 2026-12-06,
            # RIMMANDRAKE_REPAIR_ARTBOARD_CAPTURE_DRAWS_ONE_GRAFFITI_ROW; its cause not found in one pass of captures).
            if self.contract.get("ppc"):
                # A bar read at play zoom is judged at that zoom, measured on the picture (modcheck/play_zoom.py): the plain screen
                # capture of a 28-cell rect came out at about 38 px per cell, and the judge refused three gallery bars for it
                # (ArchBig, 2026-12-06). A rect taller or wider than the screen at that zoom is shot in parts and stitched.
                modcheck = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Utils", "modcheck")
                if modcheck not in sys.path:
                    sys.path.insert(0, modcheck)
                import play_zoom
                if getattr(self, "_zoom", None) is None:
                    self._zoom = play_zoom.Calibration()
                shot = {"success": True, "path": play_zoom.shoot(self, self._zoom, (x, z, w, h), 0, int(self.contract["ppc"]), stem,
                                                                  CouldNotLook)}
            else:
                shot = self.call("rimworld/screenshot_cell_rect", x=x, z=z, width=w, height=h, paddingCells=0)
            made = game_path_here(str(shot.get("croppedPath") or shot.get("path") or ""))
            if not shot.get("success") or not made or not os.path.isfile(made):
                raise CouldNotLook("the program could not take a fresh screen capture of %s" % name)
            shutil.copyfile(made, local)
            return {"path": local}
        path = scene_world.RealWorld().picture_path(self.folder, stem)
        shot = self.call(scene_names.CAPTURE, x=x, z=z, w=w, h=h, ppc=64, path=path, frames=4)
        if not shot.get("fileSizeBytes") or shot.get("cameraRestored") is False or not os.path.isfile(local):
            raise CouldNotLook("the program could not take a fresh capture of %s" % name)
        return {"path": local}


def game_path_here(p):
    r"""A path the game wrote (`C:\Users\...`) as this process reads it: `/mnt/c/Users/...` under WSL, unchanged on Windows
    or when it is already a POSIX path."""
    if os.name != "nt" and re.match(r"^[A-Za-z]:[\\/]", p or ""):
        return "/mnt/%s/%s" % (p[0].lower(), p[3:].replace("\\", "/"))
    return p


_CONTRACT_NAME = r"[A-Za-z0-9_-]+"
_THING_MEMBER = r"[A-Za-z_][A-Za-z0-9_]*"      # one field or property of the thing: never a path or a call
_THING_DEF = r"[A-Za-z0-9_.]+"
_COMP_TYPE = r"[A-Za-z0-9_]+"                  # a substring of a map component's type name: never a pattern
COMP_READ_DEPTH = 4                            # the companion's JawaBenchRenderCore.MaxDepth


def check_scene_contract(contract):
    """-> `contract`, a committed scene of version/judge_look_scenes.json, or Refused naming its fault. Its keys:
    bars, captures (name -> [x, z, w, h]), capture_with, ppc, state_reads (map, a capture name or a thing read name),
    thing_reads (name -> {rect: a capture name, members: [field or property names], defName: [defNames]}: one read-only
    jawa/thing_read over that rect), comp_reads (name -> {comp: a substring of a map component's type name, members: [field or
    property names], depth: 1 to 4, default 1}: one read-only jawa/map_comp_read of every entry of those members), and states
    (name -> {captures: [capture names], state_reads: [...]}: an earlier
    state of the scene whose evidence `judge_beside.py capture` seals before the look, for a bar that one frozen look
    cannot show, such as a switch flipped and back), and
    declared ([{kind, def?, id?, faction?, why}]: the interferer the scene needs, the only thing the quiet reading excuses;
    site_watch.check_declared)."""
    if not isinstance(contract, dict) or not contract.get("bars") or not isinstance(contract.get("captures"), dict) \
            or not contract["captures"]:
        raise Refused("name a committed scene with bars and capture rects in version/judge_look_scenes.json")
    if contract.get("capture_with", "artboard") not in ("artboard", "screen"):
        raise Refused("the committed scene's capture_with is artboard (the default) or screen, not %r" % (contract.get("capture_with"),))
    for name, rect in contract["captures"].items():
        if (not re.fullmatch(_CONTRACT_NAME, name) or not isinstance(rect, list) or len(rect) != 4 or
                not all(type(n) is int for n in rect) or min(rect[:2]) < 0 or min(rect[2:]) < 1):
            raise Refused("the committed scene has a malformed capture rectangle")
    reads = contract.get("thing_reads") or {}
    if not isinstance(reads, dict):
        raise Refused("the committed scene's thing_reads is a map of name to {rect, members, defName}")
    for name, tr in reads.items():
        defs = tr.get("defName") if isinstance(tr, dict) else None
        if not (re.fullmatch(_CONTRACT_NAME, name) and name != "map" and name not in contract["captures"]
                and isinstance(tr, dict) and tr.get("rect") in contract["captures"]
                and isinstance(tr.get("members"), list) and tr["members"]
                and all(isinstance(m, str) and re.fullmatch(_THING_MEMBER, m) for m in tr["members"])
                and (defs is None or (isinstance(defs, list) and defs
                                      and all(isinstance(d, str) and re.fullmatch(_THING_DEF, d) for d in defs)))):
            raise Refused("the committed scene has a malformed thing read %r: a name of its own, the rect of one of its "
                          "captures, and members that are field or property names" % (name,))
    comps = contract.get("comp_reads") or {}
    if not isinstance(comps, dict):
        raise Refused("the committed scene's comp_reads is a map of name to {comp, members, depth}")
    for name, cr in comps.items():
        depth = cr.get("depth", 1) if isinstance(cr, dict) else None
        if not (re.fullmatch(_CONTRACT_NAME, name) and name != "map" and name not in contract["captures"]
                and name not in reads and isinstance(cr, dict)
                and isinstance(cr.get("comp"), str) and re.fullmatch(_COMP_TYPE, cr["comp"])
                and isinstance(cr.get("members"), list) and cr["members"]
                and all(isinstance(m, str) and re.fullmatch(_THING_MEMBER, m) for m in cr["members"])
                and type(depth) is int and 1 <= depth <= COMP_READ_DEPTH):
            raise Refused("the committed scene has a malformed map component read %r: a name of its own, a component type "
                          "name, members that are field or property names, and a depth of 1 to %d"
                          % (name, COMP_READ_DEPTH))
    readable = {"map"} | set(contract["captures"]) | set(reads) | set(comps)
    unreadable = [r for r in contract.get("state_reads") or () if r not in readable]
    if unreadable:
        raise Refused("the committed scene names state reads it cannot take: %s" % ", ".join(map(str, unreadable)))
    import site_watch as SW
    bad = SW.check_declared(contract.get("declared") or []) if isinstance(contract.get("declared") or [], list) \
        else ["declared is a list"]
    if bad:
        raise Refused("the committed scene's declared list is malformed: %s" % "; ".join(bad))
    states = contract.get("states") or {}
    if not isinstance(states, dict):
        raise Refused("the committed scene's states is a map of name to {captures, state_reads}")
    for name, part in states.items():
        if not (re.fullmatch(_CONTRACT_NAME, name) and isinstance(part, dict) and isinstance(part.get("captures"), list)
                and part["captures"] and all(c in contract["captures"] for c in part["captures"])
                and all(r in readable for r in part.get("state_reads") or ())):
            raise Refused("the committed scene has a malformed earlier state %r: name one or more of its captures, and "
                          "state reads it can take" % (name,))
    return contract


def scene_contract_at(root, mod, pin, scene):
    """-> the committed contract of `scene` at commit `pin`, checked (check_scene_contract)."""
    data = _commit_json(root, pin, "design/concepts/%s/version/judge_look_scenes.json" % mod)
    return check_scene_contract((data.get("scenes") or {}).get(scene))


def _held_game(game):
    """-> (the game key, its shown name): the named game, or the one game this builder holds."""
    import game_lock as GL
    import game_names

    if not game:
        games = [g["game"] for g in GL.query_all() if g.get("mine")]
        if len(games) != 1:
            raise Refused("a live look needs one game already held by this builder")
        game = games[0]
    g = GL.check_game(game)
    return g, game_names.show(g)


def capture_state(root, mod, commit, game, scene, state, despite=None):
    """Seal the program's evidence of the earlier state `state` of `scene` as the game stands now (the builder staged
    it), for the live look that follows: -> the record (LiveEvidence.save_state)."""
    import scene_world
    from scene_core import Fault

    g, _shown = _held_game(game)
    contract = scene_contract_at(root, mod, commit, scene)
    if state not in (contract.get("states") or {}):
        raise Refused("the committed scene %s names no earlier state %r" % (scene, state))
    try:
        bridge = scene_world.bridge(g)
    except Fault as exc:
        raise CouldNotLook(str(exc)) from exc
    try:
        live = LiveEvidence(root, mod, g, contract, look_store(), bridge, commit, scene=scene, despite=despite)
        live.generation = live.holder(g)
        return live.save_state(state)
    finally:
        bridge.close()


def read_build_or_reload(read, reload_once, reloads):
    """-> read(), the identity of the build that the game has loaded and deployed. When the read raises WrongBuild (the
    game does not play the build under judgement) and `reload_once` is given, the build is deployed and the game
    reloaded ONCE for this judge loop (`reloads` holds that one use, shared by every look of the loop), and the identity is
    read again; a second WrongBuild goes up as it is. Never a second reload: a deploy that did not cure the build is a
    fault that a loop cannot repair. Danger: the loop ends as real_stop on a loaded DLL that is not the committed build
    (seven loops, 12.3 million weighted tokens in the week to 2026-12-14)."""
    try:
        return read()
    except WrongBuild as exc:
        if reloads or reload_once is None:
            raise
        reloads.append(str(exc))
        reload_once(str(exc))
        try:
            return read()
        except WrongBuild as again:
            raise WrongBuild("after one deploy and reload of the game: %s" % again) from again


def reload_deployed_build(root, mod, commit, game, restage, why, *, runner=subprocess.run, ops=None):
    """Deploy the tree at `root` to `game`, reload the game, and stage the scene again with the `restage` command (the
    builder's own: a reload ends the scene that the builder staged). Raises Refused when the clone's payload of `mod` is
    not the payload of `commit` (a deploy would put another build in the game), CouldNotLook when the deploy, the reload
    or the staging did not finish, and RouteWait when a hold stops the game. `ops`: the module of deploy_state and
    deploy_repair (maturation.py), a stand-in in the selftests."""
    import shlex
    if ops is None:
        import maturation as ops
    paths = ops.deploy_paths(root, mod)
    try:
        diff = runner(["git", "-C", root, "diff", "--quiet", commit, "--", *paths], capture_output=True, timeout=time_budget.CALL_S)
    except (OSError, subprocess.SubprocessError) as exc:
        raise CouldNotLook("the clone's payload could not be compared with %s: %s" % (commit[:12], exc)) from exc
    if diff.returncode == 1:
        raise Refused("the clone's payload of %s differs from the judged commit %s, so a deploy would load another build "
                      "(%s). Path to pass: run the look from a clone at that commit, or deploy and load it by hand."
                      % (mod, commit[:12], why))
    if diff.returncode:
        raise CouldNotLook("the clone's payload could not be compared with %s (git exit %d)" % (commit[:12], diff.returncode))
    reading = ops.deploy_state(root, mod, game=game)
    if reading["state"] not in ("current", "drift"):
        raise CouldNotLook("the deploy plan of %s could not be read: %s" % (mod, reading["why"]))
    state, text = ops.deploy_repair(root, mod, game, reading if reading["state"] == "drift" else None, ops._game_ops(),
                                    "judge loop: load the judged build of %s" % mod,
                                    seat=os.environ.get("RIMFLOW_SEAT") or "BENCH")
    if state == "wait":
        raise RouteWait(text)
    if state != "ok":
        raise CouldNotLook("deploy and reload of the game for the judged build: %s" % text)
    staged = runner(shlex.split(restage), cwd=root, capture_output=True, text=True, timeout=time_budget.LAUNCH_S)
    if staged.returncode:
        raise CouldNotLook("the scene could not be staged again after the reload (`%s` exit %d): %s"
                           % (restage, staged.returncode,
                              (staged.stderr or staged.stdout or "").strip()[-300:]))  # cut-ok: the tail of the staging command's output, shown once in this refusal


def live_look(root, mod, commit, model, runner, game, scene, *, take=None, despite=None, restage=None):
    """The look holds its game's look marker (driver_lock.look_mark) for its whole life: the builder does not give the
    game back while the judge looks, and the held reading reads the silent hold as a look
    (design/specs/2026-12-13-held-game-use/boundary.md)."""
    import game_lock as GL
    import driver_lock

    g, shown = _held_game(game)
    path = GL.lock_path(g)
    if not path:
        return _live_look(root, mod, commit, model, runner, g, shown, scene, take=take, despite=despite, restage=restage)
    with driver_lock.look_mark(path, mod, scene):
        return _live_look(root, mod, commit, model, runner, g, shown, scene, take=take, despite=despite, restage=restage)


def _live_look(root, mod, commit, model, runner, g, game, scene, *, take=None, despite=None, restage=None):
    import scene_world
    from scene_core import Fault

    def scene_at(pin):
        return scene_contract_at(root, mod, pin, scene)

    contract = scene_at(commit)
    store = look_store()
    os.makedirs(store, mode=0o700, exist_ok=True)
    try:
        # WSL python cannot reach the game's socket (NAT mode): scene_world.bridge sends the calls through a python.exe
        # relay there, and the socket itself on Windows (RIMMANDRAKE_ROUTE_LIVE_LOOK_TO_BRIDGE_FROM_WSL)
        bridge = scene_world.bridge(g)
    except Fault as exc:
        raise CouldNotLook(str(exc)) from exc
    try:
        with tempfile.TemporaryDirectory(prefix="evidence-", dir=store) as folder:
            bounded = card_launch_runner(mod, "live_game", model, None, runner, game=g, despite=despite)
            live = LiveEvidence(root, mod, g, contract, folder, bridge, commit, scene=scene, despite=despite)
            generation = live.holder(g)
            live.generation = generation
            reloads = []        # the one deploy and reload that this loop may make (read_build_or_reload)

            def read_identity():
                reload_once = ((lambda why: reload_deployed_build(root, mod, live.commit, g, restage, why))
                               if restage else None)
                return read_build_or_reload(live.identity, reload_once, reloads)

            def inspect(pin, prep, room, scope):
                if live.holder(g) != generation:
                    raise CouldNotLook("the builder's driver lock changed between looks")
                scene_contract = scene_at(pin)
                live.commit = pin
                live.contract = scene_contract
                build, mod_list = read_identity()
                applicable = scene_contract["bars"] if scope is None else set(scene_contract["bars"]) & set(scope)
                options = {"bridge": live, "game_lock": live, "scene_contract": scene_contract, "deployed_build": build,
                           "mod_list_hash": mod_list, "evidence_roots": [folder], "applicable": applicable}
                return look(root, mod, "live_game", pin, model, bounded, prep=prep, game=game, scene=scene,
                            look_options=options, room=room, despite=despite)

            def build_at(pin):
                live.commit = pin
                live.contract = scene_at(pin)
                return read_identity()

            return run_card_remediation(root, mod, "live_game", commit, model, bounded, inspect, game=game, take=take,
                                        scene=scene, scene_at=scene_at, build_at=build_at, despite=despite)
    finally:
        bridge.close()


BUILT_LOOKS = ("blind_round", "live_game")     # looks that judge the mod's behaviour start only on a built mod


def built_or_refuse(root, mod, commit):
    """A blind or live look starts only when mod_built.py reads the mod BUILT at the look's commit (owner, 2026-12-03:
    "there was no deterministic check that a MOD EXISTS before it went into testing?!"; page
    design/specs/2026-12-03-mod-built-check/boundary.md). Raises Refused with the path to pass, or CouldNotLook."""
    import mod_built as MB
    mb = MB.read(root, mod, commit)
    if mb.get("state") == MB.BUILT:
        return mb
    if mb.get("state") == MB.NOT_BUILT:
        raise Refused("%s; path to pass: %s" % (MB.summary(mb, mod), MB.path_to_pass(mb, mod)))
    raise CouldNotLook(MB.summary(mb, mod))


def _read_path(raw):
    """-> the repo path a declared `reads`/`file` value names (rerun_relation._clean: its `::` parts and its prose in
    brackets are cut), or "" when it names no one file or folder (`none`, a glob)."""
    import rerun_relation as RR
    path = RR._clean(raw)
    return "" if path in ("", RR.NONE) or any(ch in path for ch in "*?") else path


def dry_room_faults(root, mod, kind, commit, *, current_build=None, mod_list_hash=None):
    """-> [{"bar", "what", "value", "file", "field"}]: each input of the look's room that names no file at `commit`.
    The same resolution that `look` and `build_room` run, with no model and no game: the bar sources that
    `_bar_words` reads, and the `reads`/`file` paths of the checks that decide or support an owed bar (build_room
    skips a read that is absent, so only this check sees it). A check of stage 8 (his walk) reads no file. Raises
    CouldNotLook when git or the table cannot be read, then builds the room in a throwaway folder: its Refused and
    CouldNotLook go up as they are. Design: design/specs/2026-12-03-mod-built-check/boundary.md, "A look's room is
    built dry"."""
    tt, owed = _look_owed(root, mod, kind, commit, current_build=current_build, mod_list_hash=mod_list_hash)
    prefix = "design/concepts/%s/" % mod
    table_bars = {bar["id"]: bar for bar in tt.get("bars", []) if isinstance(bar, dict) and bar.get("id")}
    tests = tt.get("tests") or {}
    if isinstance(tests, list):
        tests = {t.get("id"): t for t in tests if isinstance(t, dict) and t.get("id")}
    faults, seen = [], {}

    def real(rel):
        if rel not in seen:
            ent = git_ls_tree(root, commit, rel)
            if _is_blind(ent):
                raise CouldNotLook(ent.cause)
            seen[rel] = bool(ent)
        return seen[rel]
    for item in owed:
        bar = table_bars.get(item) or {}
        for source in _bar_source_paths(bar):
            rel = prefix + _check_safe_rel(source)
            if not real(rel):
                faults.append({"bar": item, "what": "bar source", "value": source, "file": rel, "field": "source"})
        for tid in [*(bar.get("decides") or ()), *(bar.get("supports") or ())]:
            spec = tests.get(tid)
            if not isinstance(spec, dict) or str(spec.get("stage")) == "8":
                continue
            for field, raw in [("reads", r) for r in spec.get("reads") or ()] + [("file", spec.get("file"))]:
                if not (isinstance(raw, str) and raw.strip()) or raw.strip().startswith("(") or not _read_path(raw):
                    continue
                rel = _check_safe_rel(_read_path(raw))
                if not real(rel) and not any(f["file"] == rel and f["bar"] == item for f in faults):
                    faults.append({"bar": item, "what": "check %s %s" % (tid, field), "value": raw, "file": rel,
                                   "field": field})
    if faults:
        return faults
    # made where rooms are made (look_rooms), never in a store on a Windows drive: the tick waits for this build
    os.makedirs(look_rooms(), mode=0o700, exist_ok=True)
    room = tempfile.mkdtemp(prefix="dry-room-", dir=look_rooms())
    try:
        # no support tree: it holds no input that a table row names, and the tick waits for this dry build
        build_room(root, commit, mod, kind, room, owed, test_table=tt, bars=_bar_words(root, mod, commit, tt, owed),
                   support_tree=False)
    finally:
        shutil.rmtree(room, ignore_errors=True)
    return []


def dry_room_or_refuse(root, mod, kind, commit):
    """Every look starts only when its room builds dry (`dry_room_faults`). Raises Refused with a form refusal: each
    bad value with its bar and file, and the one REPAIR line (the fault is in the test table, never in the mod, so it
    is repaired where it is found and spends no try)."""
    import form_fault as FF
    faults = dry_room_faults(root, mod, kind, commit)
    if not faults:
        return
    table = "design/concepts/%s/version/test_table.json" % mod
    what = "the %s look of %s cannot build its room at %s: %s" % (
        kind, mod, commit[:12], "; ".join("bar %s: %s %r names no file (%s at %s)" % (
            f["bar"], f["what"], f["value"], f["file"], commit[:12]) for f in faults))
    raise Refused(FF.refusal(what, "in %s set each value above to a file that exists at the judged commit (a bar's "
                             "`source` is a .json under design/concepts/%s/; a check's `reads` and `file` are repo paths), "
                             "or remove it; commit and publish it, then start the look again" % (table, mod)))


RESTAGE_REPAIR = ("REPAIR: a live look of a scene you staged takes `--restage \"<the command that staged this scene>\"`: when "
                  "the game does not play the judged build, the look deploys the tree, reloads the game once and runs that "
                  "command to stage the scene again, instead of ending as a wrong build. Add the flag and look again; a "
                  "caller whose scene lives in its own process and cannot be staged again by a command says why with "
                  "`--no-restage \"<why>\"`")


def restage_repair(restage, no_restage):
    """A live look given neither `--restage` nor `--no-restage` prints the one REPAIR line that names the flag (stderr) and
    goes on: the look is not refused for it, because a build that is already the judged one needs no reload."""
    if not (restage or no_restage):
        print(RESTAGE_REPAIR, file=sys.stderr)


def main(argv=None, *, root=REPO, runner=subprocess.run, take=None, publish=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sh = sub.add_parser("show", help="show sealed judge verdicts for a mod")
    sh.add_argument("mod")
    sh.add_argument("--json", action="store_true")
    for cmd in ("prepare", "look"):
        subp = sub.add_parser(cmd)
        subp.add_argument("mod")
        subp.add_argument("kind", choices=LOOK_KINDS)
        subp.add_argument("--sha", required=cmd == "look")
        subp.add_argument("--provider", choices=("codex", "gemini"), help="explicit provider; keeps the judge role pin unchanged")
        subp.add_argument("--model", default=None,
                          help="default: the role judge of the control store (./pipe model judge)")
    subp.add_argument("--game")
    subp.add_argument("--scene")
    subp.add_argument("--despite-hold", dest="despite", metavar="WHY", default=None,
                      help="act under the named game's pipe hold (pipe off game:<g>), as walk_stage.py does; his OWNER "
                           "hold still refuses")
    subp.add_argument("--restage", metavar="COMMAND", default=None,
                      help="the command that stages this scene again (the builder's own). When the game does not play "
                           "the judged build, a live look deploys the tree, reloads the game ONCE, runs this command and "
                           "goes on; with no command it refuses as before")
    subp.add_argument("--no-restage", dest="no_restage", metavar="WHY", default=None,
                      help="this caller's scene lives in its own process and no command stages it again (said once, with "
                           "the reason): a live look then prints no REPAIR line for the missing --restage and refuses a wrong "
                           "build as before")
    subp.add_argument("--cycle", type=int, help=argparse.SUPPRESS)
    subp.add_argument("--cap-tokens", type=float, help=argparse.SUPPRESS)
    cp = sub.add_parser("capture", help="seal the program's evidence of an earlier state of a live scene (its contract's "
                                        "`states`), staged by the builder, for the live look that follows")
    cp.add_argument("mod")
    cp.add_argument("--sha", required=True, help="the published commit whose judge_look_scenes.json names the state")
    cp.add_argument("--scene", required=True)
    cp.add_argument("--state", required=True)
    cp.add_argument("--game")
    cp.add_argument("--despite-hold", dest="despite", metavar="WHY", default=None,
                    help="act under the named game's pipe hold (pipe off game:<g>)")
    lf = sub.add_parser("lift", help="the Conductor's act: lift the stop that a twice-malformed judge set "
                                      "(judge_malformed_stop.py), so its judge kind may look again")
    lf.add_argument("id")
    lf.add_argument("--why", required=True, help="why the judge's form is right now")
    sa = sub.add_parser("set-aside", help="record a named change and why a picture pass no longer applies")
    sa.add_argument("mod")
    sa.add_argument("--look-id", required=True)
    sa.add_argument("--bar", action="append", required=True)
    sa.add_argument("--change", required=True)
    sa.add_argument("--why", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "lift":
        import judge_malformed_stop as JMS
        try:
            ev = JMS.lift(a.id, a.why, store=look_store())
        except (ValueError, OSError) as exc:
            print("Lift refused: %s" % exc, file=sys.stderr)
            return 2
        print("LIFTED %s: %s" % (ev["id"], ev["why"]))
        return 0
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", a.mod):
        ap.error("expected a mod name")
    if a.cmd == "set-aside":
        try:
            record = set_aside_look(root, a.mod, a.look_id, a.bar, a.change, a.why)
        except (Refused, OSError, ValueError) as exc:
            print("Set-aside refused: %s" % exc, file=sys.stderr)
            return 2
        print("SET ASIDE %s: %s; %s" % (a.look_id, ", ".join(a.bar), record["set_aside"]["why"]))
        return 0
    if a.cmd == "capture":
        try:
            rec = capture_state(root, a.mod, published_commit(root, a.sha), a.game, a.scene, a.state, despite=a.despite)
        except (Refused, CouldNotLook, OSError, ValueError) as exc:
            print("Capture could not finish: %s" % exc, file=sys.stderr)
            return 2
        print(json.dumps({k: rec[k] for k in ("mod", "game", "scene", "state", "build", "tick", "at")}
                         | {"captures": [c["name"] for c in rec["captures"]], "state_reads": [r["name"] for r in rec["state_reads"]]},
                         sort_keys=True))
        return 0
    if a.cmd in ("prepare", "look"):
        entered_cycle = False
        try:
            import control as C
            try:
                # the run's own ordered fix passes its mod's control off (control.blocked_with_order)
                denied = C.blocked_with_order({"family": "card_look", "mod": a.mod, "game": getattr(a, "game", None),
                                               "stage": "blind_challenge" if a.kind == "blind_round" else None,
                                               "despite_hold": getattr(a, "despite", None)}, "judge_beside")
            except C.Unreadable as exc:
                raise CouldNotLook(str(exc)) from exc
            if denied:
                raise Refused(denied)
            refuse_if_malformed_stopped(a.mod, a.kind, scene=getattr(a, "scene", None))     # before any routing or spend
            if a.cmd == "look" and a.kind == "live_game":
                restage_repair(a.restage, a.no_restage)
            if a.provider:
                routed = look_route(a.mod, a.kind, a.model, provider=a.provider, game=getattr(a, "game", None),
                                    despite=getattr(a, "despite", None))
                a.model = routed["model"]
            if a.model is None:
                import role_models as RM
                try:
                    a.model = RM.model("judge")     # the judge's model, read from the store at launch
                except C.Unreadable as exc:
                    raise CouldNotLook(str(exc)) from exc
            head = _git(root, "rev-parse", "HEAD") if not a.sha else a.sha.encode()
            if _is_blind(head):
                raise CouldNotLook(head.cause)
            commit = published_commit(root, head.decode().strip())
            if a.cmd == "look" and a.kind in BUILT_LOOKS:
                built_or_refuse(root, a.mod, commit)
            if a.cmd == "look":
                dry_room_or_refuse(root, a.mod, a.kind, commit)
            if a.cmd == "look" and a.cycle:
                if a.kind != "blind_round" or a.cap_tokens is None or not math.isfinite(a.cap_tokens) or a.cap_tokens <= 0:
                    raise Refused("a blind stage look needs its cycle and spend line")
                entered_cycle = True
                verdict = run_cycle(root, a.mod, commit, a.model, a.cycle, a.cap_tokens, runner, take=take, publish=publish)
                print(json.dumps(verdict, sort_keys=True))
                return 0 if verdict.get("verdict") in ("PASS", "POLISH", "LATER STAGE", "TO HIS EYE") else 1
            if a.cmd == "look" and a.kind == "live_game":
                verdict = live_look(root, a.mod, commit, a.model, runner, a.game, a.scene, take=take, despite=a.despite,
                                     restage=a.restage)
                print(json.dumps(verdict, sort_keys=True))
                return 0 if verdict.get("verdict") in ("PASS", "POLISH", "LATER STAGE", "TO HIS EYE") else 1
            prep = prepare(root, a.mod, a.kind, commit, a.model, runner, game=getattr(a, "game", None))
            if a.cmd == "prepare":
                print("PREPARED %s %s" % (a.mod, a.kind) if prep else "NOT PREPARED %s %s: its routed judge starts cold"
                      % (a.mod, a.kind))
                return 0
            verdict = look(root, a.mod, a.kind, commit, a.model, runner, prep=prep)
            print(json.dumps(verdict, sort_keys=True))
            return 0 if verdict.get("verdict") in ("PASS", "POLISH", "LATER STAGE", "TO HIS EYE") else 1
        except (Refused, CouldNotLook, OSError, ValueError, RL.UnknownModel, subprocess.SubprocessError) as exc:
            if a.cmd == "look" and a.cycle and not entered_cycle:
                role_unit = os.environ.get("RM_ROLE_UNIT")
                if role_unit and role_unit.startswith("rm-card-look-"):
                    _write_unit_spend(role_unit, mod=a.mod, kind=a.kind, tokens=0, processes=0,
                                      unmeasured=False, complete=True)
            print("Look could not finish: %s" % exc, file=sys.stderr)
            if isinstance(exc, OSError):    # an OSError with no path (ENOMEM at 8 s, WreckedMachines 2026-12-11) names no cause:
                import traceback            # the log keeps where it rose, so the next one can be diagnosed
                traceback.print_exc(file=sys.stderr)
            return 2
    recs = read_sealed_verdicts(root, a.mod)
    if a.json:
        print(json.dumps(recs, indent=1, sort_keys=True))
    else:
        if not recs:
            print("%s: no sealed looks recorded" % a.mod)
        for r in recs:
            print("%s  %-14s %-6s commit=%s scope=%s" % (
                r.get("look_id"), r.get("kind"), r.get("verdict"),
                str(r.get("commit") or "")[:12], ",".join(r.get("scope") or ())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
