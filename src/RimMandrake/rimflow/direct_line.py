"""The direct line: a known job opened in one line and closed in one line, held by one worker from its start to its end
(owner 2026-12-05, "Known work is done directly; the pipeline is for what must be found out", and his addition of
1:45 PM: "Ceremony-free closure of items ... NO constant ticket updating, kill agent, new agent nonsense!!!").
Boundary: design/specs/2026-12-05-direct-line/boundary.md.

The cli's `rimflow direct open|mark|release|close` and detached_helper's `launch --direct` use this module. It holds no
state of its own: a direct line is a plain ledger item of kind "direct" (model.DIRECT_KIND); its mark (mine | open |
taken) is folded by model._apply_file and model._fold_direct_note.

The one hold at close is the owner's card of 2026-12-05 "Code yes, the rest no": a known job that changes code gets one
fresh read before its line closes; a job that changes only text, data, art or records closes with no read. A file that
is FLAGGED (nobody reads it again), READ in a sealed record, or covered by a sealed judge look owes nothing
(fresh_reader._paths_to_read). Nothing here refuses for form.
"""
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

# close_check.SOURCE_EXTS less ".xml": a def or a patch is the game's data, and the owner's card of 2026-12-05 sends
# "text, data, art or records" to a close with no read
CODE_EXTS = (".py", ".cs", ".sh", ".ps1", ".js", ".ts", ".csproj")
PROJECT = "RIMMANDRAKE"
GIT_TIMEOUT_S = 60      # a hang guard: one local git read takes well under a second
READ_CARD = "the owner's card of 2026-12-05, \"Code yes, the rest no\""


class CouldNotLook(Exception):
    """A read that could not be made. Never read as "nothing owed"."""


def git(root, *args, preserve_output=False):
    try:
        p = subprocess.run(("git",) + args, cwd=str(root), capture_output=True, timeout=GIT_TIMEOUT_S)
    except (OSError, subprocess.SubprocessError) as e:
        raise CouldNotLook("git %s: %s" % (" ".join(args[:2]), e))
    if p.returncode != 0:
        raise CouldNotLook("git %s exited %s: %s" % (" ".join(args[:2]), p.returncode,  # cut-ok: a printed reason
                                                     os.fsdecode(p.stderr).strip()[:200]))       # cut-ok: a printed reason
    out = os.fsdecode(p.stdout)
    return out if preserve_output else out.strip()


def is_sha(text):
    return bool(re.fullmatch(r"[0-9a-f]{7,40}", (text or "").strip()))


def changed_paths(root, sha):
    """-> the repo paths the commit `sha` changed (against its first parent). Raises CouldNotLook."""
    out = git(root, "diff-tree", "--no-commit-id", "--name-only", "-z", "-r", "--root", "-m", "--first-parent",
              sha, preserve_output=True)
    return list(dict.fromkeys(p for p in out.split("\0") if p))


def readable_paths(root, sha):
    """-> the repo paths the commit `sha` added, changed or renamed: those that a fresh read can read. A deleted path has no
    bytes to read, and fresh_reader.py reads the same filter. changed_paths keeps the deleted paths, which the direct
    record needs. Raises CouldNotLook."""
    out = git(root, "diff-tree", "--no-commit-id", "--name-only", "-z", "-r", "--root", "-m", "--first-parent",
              "--diff-filter=ACMRT", sha, preserve_output=True)
    return list(dict.fromkeys(p for p in out.split("\0") if p))


def code_paths(paths):
    return [p for p in paths if p.endswith(CODE_EXTS)]


def _paths_to_read(root, full, paths):
    """fresh_reader's own rule of which paths still owe a read (sealed read, FLAGGED, sealed judge look, tweak
    receipt); its prints go nowhere."""
    import contextlib
    import io
    import fresh_reader as FR
    with contextlib.redirect_stdout(io.StringIO()):
        return FR._paths_to_read(Path(root), FR.beside.record_store(), full, paths)


def read_owed(root, sha, to_read=None):
    """-> (full sha, [code paths of `sha` that owe a fresh read]). [] when the commit changes no code, or each of its code
    files has its read. Raises CouldNotLook when the commit, origin/main or the read records cannot be read; the caller
    keeps the line open and says so."""
    full = git(root, "rev-parse", "--verify", (sha or "").strip() + "^{commit}")
    try:     # the same rule as the ordinary close: ./publish rebases a local commit, and its sha stops existing
        git(root, "merge-base", "--is-ancestor", full, "origin/main")
    except CouldNotLook:
        raise CouldNotLook("%s is not on origin/main: ./publish rebases a local commit and its sha stops existing, so "
                           "publish it first, then close with the sha ./publish prints" % full[:11])
    code = code_paths(readable_paths(root, full))
    if not code:
        return full, []
    try:
        return full, list((to_read or _paths_to_read)(root, full, code))
    except CouldNotLook:
        raise
    except Exception as e:  # noqa: BLE001 - a read record that cannot be read is could not look, never "nothing owed"
        raise CouldNotLook("the fresh read records of %s: %s: %s"   # cut-ok: a printed reason, never stored
                           % (full[:11], type(e).__name__, str(e)[:200]))     # cut-ok: a printed reason, never stored


def read_command(sha, paths):
    return "python3 src/RimMandrake/rimflow/fresh_reader.py read --fix %s %s" % (sha, shlex.join(paths))


def mint_id(line, known):
    """-> a new item id made from the line: RIMMANDRAKE_ and its words, upper snake, <= model.NAME_MAX_LEN; _2, _3 ...
    when the id is taken. Never refuses: a line with no usable word gets RIMMANDRAKE_DO_DIRECT_LINE."""
    import model as LM
    words = [w for w in re.split(r"[^A-Za-z0-9]+", line or "") if w]
    if words and words[0][0].isdigit():
        words.insert(0, "DO")
    words = [w.upper() for w in words] or ["DO", "DIRECT", "LINE"]
    if len(words) == 1:
        words.insert(0, "DO")
    base = PROJECT
    for w in words[:9]:
        if len(base) + 1 + len(w) > LM.NAME_MAX_LEN - 3:     # room for a _N suffix
            break
        base += "_" + w
    if base == PROJECT:
        base = PROJECT + "_DO_DIRECT_LINE"
    iid, n = base, 1
    while iid in known:
        n += 1
        iid = "%s_%d" % (base, n)
    return iid
