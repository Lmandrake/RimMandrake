#!/usr/bin/env python3
"""Read a fix beside its live run. Legacy reader tickets retain their briefs and effect checks.

    fresh_reader.py read --fix <sha> <path>...   start the independent read and wait for its sealed result
    fresh_reader.py file --fix <sha> <path>...   compatibility spelling for a live read
    fresh_reader.py holds <sha> <path>...        check the read or the legacy review record
"""
import argparse
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils"), os.path.join(REPO, "src", "RimMandrake")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import fresh_read_beside as beside

PREFIX = "Fresh read of a fix: "
CRS = os.path.join(REPO, "src", "RimMandrake", "Utils", "code_review_status.py")
PAGE_RX = re.compile(r"(design/specs/[^\s:()]+/boundary\.md)")
TESTS_RX = re.compile(r"((?:src|infrastructure|\.claude)/[^\s:(),]*selftest_[^\s:(),]+\.py)")


def ticket_id(sha):
    return "RIMMANDRAKE_READ_FIX_%s_WITH_FRESH_EYES" % re.sub(r"[^0-9A-Fa-f]", "", str(sha))[:10].upper()


def effect(sha, paths):
    return "cmd:python3 src/RimMandrake/rimflow/fresh_reader.py holds %s %s" % (sha, " ".join(paths))


def title(sha, paths, maker):
    return "%s%s at %s (made by %s; the reader is never that run)" % (PREFIX, ", ".join(paths), sha, maker or "unknown")


def reader_tickets():
    """-> {id: [path]} of every reader ticket in this repo's ledger, in any state. Raises when the ledger cannot be read."""
    import model
    return {i: parse_title(x.title)[0] for i, x in model.replay(model.read()).items.items() if is_reader(x)}


def is_reader(it):
    return str((it or {}).get("title") if isinstance(it, dict) else getattr(it, "title", "") or "").startswith(PREFIX)


def parse_title(t):
    """-> (paths, sha, maker) from a reader ticket's title."""
    m = re.match(re.escape(PREFIX) + r"(.+) at ([0-9a-f]{7,40}) \(made by (.+?); the reader is never that run\)",
                 str(t or ""))    # the maker may hold a space: `file` names a window with no unit "a window"
    if not m:
        return [], None, None
    return [p.strip() for p in m.group(1).split(",") if p.strip()], m.group(2), m.group(3)


def pages(paths, runner=None):
    """-> {path: (page or None, tests or None, state)} from code_review_status.page_states."""
    try:
        import code_review_status as CR
        states = CR.page_states(paths) if runner is None else runner(paths)
    except Exception:       # noqa: BLE001 - the brief then says the page could not be read, never "none"
        states = [("UNREADABLE", p, "code_review_status could not be read") for p in paths]
    out = {}
    for state, rel, detail in states:
        pg, ts = PAGE_RX.search(detail or ""), TESTS_RX.search(detail or "")
        out[rel] = (pg.group(1) if pg else None, ts.group(1) if ts else None, state)
    return out


def brief_block(it, runner=None):
    """-> the reader part of the lane's Work brief for a reader ticket."""
    paths, sha, maker = parse_title(it.get("title") if isinstance(it, dict) else getattr(it, "title", ""))
    pg = pages(paths, runner)
    rows = []
    for p in paths:
        page, tests, state = pg.get(p, (None, None, "UNREADABLE"))
        rows.append("   - %s; its page: %s; its tests: %s (%s)" % (p, page or "no page reads it (NO PAGE or could not "
                                                                     "look)", tests or "none named", state))
    return """
You are the FRESH READER of a fix (CLAUDE.md §Code is clean when its promises are tested). You are not {maker}, the run
that made the fix. Read only these, as they stand on origin/main:
{rows}
Do NOT read the diff of the fix (no `git show`, `git diff` or `git log -p` of {sha}) and do NOT read the findings, notes
or tickets that led to it: judge each file against its page and its tests. Read each file once.
- Nothing significant: `python3 src/RimMandrake/Utils/code_review_status.py mark-clean <path>` for each file.
- A significant finding (measured, or a concrete case: this input, this wrong result): write a test and see it fail,
  fix, see it pass, then `python3 src/RimMandrake/Utils/code_review_status.py flag <path> --why "..."`. There is no
  third read. A nit goes on the page's polish.md, never a ticket.
- A test gap does not flag a file: when the code keeps the promise and only a test was missing (or could not go red),
  write the test, see it FAIL on a planted fault and PASS on the real code, then `mark-clean` each file that you read.
  Flag a file only when you changed it for a broken promise or for a page line or test that read wrong.
Publish the changed review record shard under `infrastructure/state/code_review/` before closing the reader ticket.
""".format(maker=maker or "unknown", sha=sha or "?", rows="\n".join(rows) or "   (the title names no file)")


def flag_kind(rel):
    """-> "present" when `rel` is FLAGGED now and the flag was made on its present bytes, "older" when it is FLAGGED on
    older bytes (flagged before a later fix changed it), None when it is not flagged. Raises when the flags cannot be
    read. `check --record` reads DIRTY on a FLAGGED file (selftest_code_review_page_state.py pins it), so the flag is
    read here."""
    import code_review_status as CRS
    path = rel if os.path.isabs(rel) else os.path.join(REPO, rel)    # as `check --record` reads it: cwd=REPO
    try:
        rec = CRS.flags().get(CRS.canonical_rel(CRS.repo_rel(path)))
    except CRS.FlagsUnreadable as e:
        raise OSError(str(e))
    if not rec:
        return None
    return "present" if rec.get("sha256") is not None and rec.get("sha256") == CRS.file_hash(rec["path"]) else "older"


def flagged_on_bytes(rel):
    """-> True when `rel` is FLAGGED now and the flag was made on its present bytes."""
    return flag_kind(rel) == "present"


def holds(sha, paths, runner=None, flagged=None):
    """-> 0 when each path has a review record (READ-CLEAN on its present bytes, or FLAGGED: on its present bytes, or
    before a later fix, since nobody reviews a FLAGGED file again), 1 when one lacks it, 2 when it could not be read."""
    import time_budget
    run = runner or (lambda argv: subprocess.run(argv, cwd=REPO, capture_output=True, text=True,
                                                 timeout=time_budget.CALL_S))
    # a flag on older bytes holds too: a file FLAGGED before a later fix is never reviewed again (code_review.md, "If
    # you are the reader of a FLAGGED file, stop"); its weekly examination reads it
    is_flagged = flagged or flag_kind
    worst = 0
    for p in paths:
        try:
            r = run([sys.executable, CRS, "check", "--record", p])
        except (OSError, subprocess.SubprocessError) as e:
            print("could not look: %s: %s" % (p, e))
            worst = 2
            continue
        out = (r.stdout or "").strip()
        if r.returncode == 0:
            print(out or "could not look: %s printed nothing (rc 0)" % p)
            worst = max(worst, 0 if out else 2)
            continue
        try:
            k = is_flagged(p)
            if k:
                print("FLAGGED  %s  (%s)" % (p, "a flag on its present bytes: the reader found and fixed" if k is True
                                             or k == "present" else "flagged on older bytes, before a later fix: nobody "
                                             "reviews it again; the weekly examination reads it"))
                continue
        except Exception as e:  # noqa: BLE001 - flags that cannot be read leave the answer unknown, never DIRTY
            print(out or "could not look: %s printed nothing (rc %s)" % (p, r.returncode))
            print("could not look: the flags of %s: %s" % (p, e))
            worst = 2
            continue
        print(out or "could not look: %s printed nothing (rc %s)" % (p, r.returncode))
        worst = max(worst, 1 if out.startswith(("DIRTY", "STALE", "OPEN")) or (r.returncode == 1 and out) else 2)
    return worst


def _sealed_look(sha, paths):
    return sealed_look(REPO, sha, paths)


def owed_paths(sha, paths, holds_fn=None, look_fn=None):
    """-> the paths that still owe a fresh read: those whose `holds` is not 0 and that have no sealed verdict of a
    judge_beside look. A file READ-CLEAN on its present bytes, FLAGGED (nobody reviews it again), or covered by a
    sealed look verdict owes none, and a ticket for it is refused by the filing gate (its check holds)."""
    chk_look = look_fn or _sealed_look
    if chk_look(sha, paths):
        return []
    return [p for p in paths if not chk_look(sha, [p]) and (holds_fn or holds)(sha, [p]) != 0]


def sealed_look(root, sha, paths, mod=None):
    import judge_beside as JB

    record = JB.has_sealed_look(sha, paths, root=root, mod=mod)
    if not record:
        return None
    body = {key: value for key, value in record.items() if key != "seal_sha256"}
    return record if record.get("seal_sha256") == beside.digest(body) else None


def covered_elsewhere(root, sha, path):
    parts = path.split("/")
    if len(parts) < 4 or parts[:2] not in (["src", "RimMandrake"], ["design", "concepts"]):
        return False
    mod = parts[2]
    if not Path(root, "design", "concepts", mod).is_dir():
        return False
    if sealed_look(root, sha, [path], mod=mod):
        return True
    if not beside.git(root, "log", "-1", "--format=%s", sha).startswith("tweak:"):
        return False
    # Tweak receipts already bind the reviewed paths to the landed bytes.
    from tweak import Refused, reviewed_commit
    try:
        return reviewed_commit(root, mod, sha, path=path)
    except Refused as error:
        raise beside.CouldNotLook(str(error)) from error


def current_completed(root, path):
    """Does the current file have a sealed read of its landed bytes?"""
    rel = ":(literal)" + path
    sha = beside.git(root, "log", "-1", "--format=%H", "origin/main", "--", rel)
    if not sha or not completed_paths(root, sha, [path]):
        return False
    current = beside.git(root, "hash-object", "--", path)
    landed = beside.git(root, "rev-parse", sha + ":" + path)
    return current == landed


def holds_current(root, paths, legacy_sha=None):
    legacy = []
    for path in paths:
        try:
            if current_completed(root, path):
                print("Fresh read already complete: " + path)
                continue
        except (beside.CouldNotLook, OSError, ValueError, subprocess.SubprocessError) as error:
            print("could not read a sealed result for %s: %s" % (path, error), file=sys.stderr)
        legacy.append(path)
    return holds(legacy_sha, legacy) if legacy else 0


def unread_fix_commands(root, store, session):
    """On Stop, show the run's uncovered published fixes while it can still call its reader."""
    from review_identity import MAKER_SESSION, parse_makers
    from work_bundle import is_code

    trailer = f"{MAKER_SESSION}: {session}"
    rows = beside.git(root, "log", "--fixed-strings", "--grep=" + trailer,
                     "--format=%H%x1f%(trailers:only,unfold)%x1e", "origin/main")
    commands = []
    for row in rows.split("\x1e"):
        if not row.strip():
            continue
        sha, stamps = row.strip().split("\x1f", 1)
        if session not in parse_makers(stamps)["session"]:
            continue
        names = beside.git(root, "-c", "core.quotePath=false", "diff-tree", "--root", "--no-commit-id",
                          "--name-only", "-r", "-z", "--diff-filter=ACMRT", sha).split("\0")
        paths = [p for p in names if is_code(p) and not beside.completed(store, sha, [p])
                 and not covered_elsewhere(root, sha, p)]
        if paths:
            commands.append(shlex.join(["python3", "src/RimMandrake/rimflow/fresh_reader.py", "read", "--fix", sha, *paths]))
    return list(reversed(commands))


def stop_check(stdin):
    if os.environ.get("RM_INLINE_READER_REPAIR"):
        return 0
    payload = json.loads(stdin or "{}")
    session = payload.get("session_id") if isinstance(payload, dict) else None
    if not session:
        return 0
    commands = unread_fix_commands(Path(REPO), beside.record_store(), session)
    if commands:
        reason = "Your published fixes still owe a sealed fresh read. Run these commands beside this run:\n"
        print(json.dumps({"decision": "block", "reason": reason + "\n".join(commands)}))
    return 0


def completed_paths(root, sha, paths):
    full = beside.published_sha(root, sha)
    store = beside.record_store()
    return all(beside.completed(store, full, [path]) or covered_elsewhere(root, full, path) for path in paths)


def read_published(root, sha, paths):
    """Read the published bytes beside the caller. Both CLI spellings use this path."""
    root = Path(root)
    full = beside.published_sha(root, sha)
    store = beside.record_store()
    owed = [path for path in paths if not beside.completed(store, full, [path])
            and not covered_elsewhere(root, full, path)]
    if not owed:
        print("Fresh read already complete.")
        return 0
    beside.check_stops(owed)
    directory = beside.read_fix(root, store, full, owed, lambda packet: beside.read_with_codex(store, packet),
                                repair=lambda records: beside.repair_with_codex(root, store, records))
    print("Fresh read complete: %s" % directory)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("read", aliases=["file"])
    f.add_argument("--fix", required=True, help="the published sha of the fix")
    f.add_argument("--maker", help=argparse.SUPPRESS)  # old callers gave this label to the ticket
    f.add_argument("paths", nargs="+")
    h = sub.add_parser("holds")
    h.add_argument("sha")
    h.add_argument("paths", nargs="+")
    sub.add_parser("stop-check", help="read the Stop hook's session id from stdin")
    a = ap.parse_args(argv)
    if a.cmd == "holds":
        return holds_current(REPO, a.paths, legacy_sha=a.sha)

    try:
        if a.cmd == "stop-check":
            return stop_check(sys.stdin.read())
        return read_published(REPO, a.fix, a.paths)
    except (beside.CouldNotLook, beside.judge.Refused, OSError, ValueError, subprocess.SubprocessError) as e:
        print("COULD NOT LOOK: %s" % e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
