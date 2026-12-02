#!/usr/bin/env python3
"""Read new machinery beside its maker. Keep the checks and briefs of existing tickets."""
import argparse
from fnmatch import fnmatch
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys

import fresh_reader as FR
import time_budget

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Utils"))
import shared_lists  # noqa: E402

TOOL = "src/RimMandrake/rimflow/new_machinery_review.py"
ROLE = "src/RimMandrake/rimflow/roles/code_review.md"
PREFIX = "Blind review of new machinery: "
RUN_KEYS = ("RM_ROLE_UNIT", "RM_DETACHED_UNIT", "CLAUDE_CODE_SESSION_ID", "CLAUDE_SESSION_ID", "CODEX_THREAD_ID")


def git(root, *args):
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True,
                          timeout=time_budget.CALL_S).stdout


# a row of the pipeline test list or the boundary page list (one file per row) is data, not machinery
ROWS = (shared_lists.PIPELINE_DIR + "/", shared_lists.PAGES_DIR + "/")


def additions(root, commits):
    """Find matching paths added by the supplied commits and still on the local origin/main; list rows (ROWS) are
    data and never count."""
    origin = git(root, "rev-parse", "--verify", "origin/main").strip()
    globs = shared_lists.need_pipeline_tests(str(root))["pipeline_files"]
    groups = []
    for commit in commits:
        if not re.fullmatch(r"[0-9a-fA-F]{7,40}", commit):
            raise ValueError(f"expected a published commit SHA, got {commit!r}")
        sha = git(root, "rev-parse", "--verify", f"{commit}^{{commit}}").strip()
        try:
            git(root, "merge-base", "--is-ancestor", sha, origin)
        except subprocess.CalledProcessError as e:
            if e.returncode == 1:
                raise ValueError(f"{commit} is not on origin/main") from e
            raise
        added = git(root, "show", "--format=", "--diff-merges=first-parent", "--no-renames", "--diff-filter=A",
                    "--name-only", "-z", sha, "--")
        paths = sorted(p for p in added.split("\0") if p and any(fnmatch(p, pattern) for pattern in globs)
                       and not p.startswith(ROWS))
        if paths:
            present = git(root, "--literal-pathspecs", "ls-tree", "-rz", "--name-only", origin, "--", *paths)
            live = set(present.split("\0"))
            groups.append((sha, [path for path in paths if path in live]))
    return [(sha, paths) for sha, paths in groups if paths]


def _field(it, name):
    """An item's field, from a dict (list_dispatch) or an object."""
    return (it.get(name) if isinstance(it, dict) else getattr(it, name, None)) or ""


def _title(it):
    return _field(it, "title")


def is_review(it):
    return _title(it).startswith(PREFIX)


def parse_title(title):
    files, separator, writer = title.removeprefix(PREFIX).rpartition(" (written by ")
    if not title.startswith(PREFIX) or not separator or not writer.endswith(")"):
        return [], None
    try:
        paths, names = shlex.split(files), shlex.split(writer[:-1])
    except ValueError:
        return [], None
    return (paths, names[0]) if paths and len(names) == 1 and names[0] else ([], None)


def read_additions(root, commits):
    for sha, paths in additions(root, commits):
        rc = FR.read_published(root, sha, paths)
        if rc:
            return rc
    return 0


def boundaries(paths):
    """Find the pages and their registered tests without running them in the dispatcher."""
    import code_review_status as CRS

    root = Path(CRS.ROOT)
    result = {path: [] for path in paths}
    for page in sorted((root / "design/specs").rglob("boundary.md")):
        try:
            files = CRS.code_files(page)
        except CRS.BC.Unreadable:
            continue
        rel = page.relative_to(root).as_posix()
        for path in files.intersection(result):
            result[path].append((rel, CRS.PAGES.get(rel)))
    return result


def brief_text(iid, it):
    paths, maker = parse_title(_title(it))
    if not paths:
        raise ValueError(f"{iid} does not name its files and writer")
    pages = boundaries(paths)
    rows = []
    for path in paths:
        rows.append(f"- {path}")
        for page, tests in pages[path]:
            rows.append(f"  - {page}. Tests: {tests or 'none registered'}.")
        if not pages[path]:
            rows.append("  - No readable boundary page names this file.")
    files = "\n".join(rows)
    return f"""Blind code review of new pipeline machinery for {iid}.

You are the fresh reader for this first code review.
The writing run was {maker}. Before starting the review, verify that you are in a different run:
    python3 {TOOL} independent {shlex.quote(maker)}
If it refuses, stop and report the refusal.

Read and follow `{ROLE}`. Review these files as they stand on origin/main, against their pages and tests:
{files}
Do not read the diff, the writing run's notes, or its earlier findings.

Check each file with `python3 {TOOL} holds <path>` before reviewing it. Leave out files that already have a
review record. If you cannot read a record, report what failed.
After a clean read, record it with `python3 src/RimMandrake/Utils/code_review_status.py mark-clean <path>`.
Publish the changed review record shard under `infrastructure/state/code_review/` so the lane can read it.
For a significant finding, fix it test first and publish the fix. Wait for its sealed fresh read beside this run:
`python3 src/RimMandrake/rimflow/fresh_reader.py read --fix <sha> <paths>`. The check reads the sealed result of
the fixed bytes and any repair it covers. The reader publishes any flag for its own repair.
The lane can close this item when the check holds.

Outcome check: {_field(it, 'effect')}
"""


def main(argv=None, root=FR.REPO, env=None):
    env = os.environ if env is None else env
    identities = [env[key] for key in RUN_KEYS if env.get(key)]
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    file_cmd = commands.add_parser("file", help="compatibility command: read the additions here")
    file_cmd.add_argument("commits", metavar="SHA", nargs="+", help="this run's published commits, oldest first")
    file_cmd.add_argument("--maker", help=argparse.SUPPRESS)
    commands.add_parser("holds").add_argument("paths", nargs="+")
    commands.add_parser("independent").add_argument("maker")
    args = parser.parse_args(argv)
    if args.command == "holds":
        return FR.holds_current(root, args.paths)
    if args.command == "independent":
        if not identities or args.maker in identities:
            print(f"Refused: this review requires a fresh run distinct from {args.maker}.")
            return 2
        print(f"Independent reviewer: {identities[0]}")
        return 0
    try:
        return read_additions(root, args.commits)
    except (FR.beside.CouldNotLook, FR.beside.judge.Refused, OSError, ValueError, subprocess.SubprocessError) as e:
        print(f"Could not read new machinery: {getattr(e, 'stderr', None) or e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
