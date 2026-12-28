#!/usr/bin/env python3
"""PreToolUse/Bash hook — refuse a `git push` whose HEAD carries a bad ledger shard.

Git plan §2.5: shards merge with `merge=union`, so git itself never stops a torn line,
a missing newline or an in-place edit from landing. `src/RimMandrake/Utils/ledger_lint.py
--rev HEAD --base <upstream>` does; this hook only runs it before a push and relays a
refusal. Fails OPEN on any parse/git/subprocess problem — a broken guard must never
wedge a push; the lint is runnable by hand and runs in run_selftests.py too.
Failing open is never silent in git-native mode: a lint that could not run (exit 2)
or crashed (any exit without its summary line — a traceback exits 1 too, which used to
read as a refusal with no findings) prints a "NOT linted" warning to stderr.
"""
import json
import os
import re
import shlex
import subprocess
import sys

TAKES_ARG = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}


def pushed_head(cwd, refspec):
    """The commit a `git push <remote> <src>:<dst>` publishes: <src>, not HEAD
    (ART_LEDGER_SEAT_DEFAULT_1 — `git push origin <sha>:main` used to be checked
    against whatever HEAD happened to be). Falls back to HEAD."""
    src = (refspec or "").lstrip("+").split(":", 1)[0] if refspec else ""
    if src:
        r = subprocess.run(["git", "-C", cwd, "rev-parse", "--verify", "-q", src + "^{commit}"],
                           capture_output=True, text=True, timeout=8)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    return "HEAD"


def is_push(tok):
    i = 1
    where = None
    while i < len(tok) and tok[i].startswith("-"):
        if tok[i] == "-C" and i + 1 < len(tok):
            where = tok[i + 1]
        i += 1 if tok[i] not in TAKES_ARG else 2
    return (i < len(tok) and tok[i] == "push"), where


def push_refspec(tok):
    """The refspec argument of a `git push` token list, or None."""
    i = 1
    while i < len(tok) and tok[i] != "push":
        i += 1 if tok[i] not in TAKES_ARG else 2
    pos = [a for a in tok[i + 1:] if not a.startswith("-")]
    return pos[1] if len(pos) > 1 else None


def push_dst(refspec):
    """The ref a refspec writes on the remote: <dst> of <src>:<dst>, else <src> itself.
    No refspec -> "" (the current branch, which may be main)."""
    if not refspec:
        return ""
    s = refspec.lstrip("+")
    return s.split(":", 1)[1] if ":" in s else s


BASE_BRANCH = ("main", "refs/heads/main")
# git's tree with no file. A commit of it is a name's claim (refs/tickets/claims/*, Lodestar's ticket.py): linted against
# main, every ledger line read as removed, and no ticket could be filed.
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"


def already_on_base(cwd, rev, dst, base="origin/main"):
    """True when the push cannot drop a ledger line: it does not write main, and its
    commit holds no file at all, or is an ancestor of the base, so every line it carries
    is already on the base and was linted when it landed. Linting such a commit against the base instead reads
    every LATER base line as NOT_APPEND (the false refusal of an older pass tag).
    A push that writes main is never skipped: rewinding main really drops lines."""
    if dst in ("", "HEAD") or dst in BASE_BRANCH:
        return False
    tree = subprocess.run(["git", "-C", cwd, "rev-parse", "--verify", "-q", rev + "^{tree}"],
                          capture_output=True, text=True, timeout=8)
    if tree.stdout.strip() == EMPTY_TREE:
        return True
    r = subprocess.run(["git", "-C", cwd, "merge-base", "--is-ancestor",
                        rev + "^{commit}", base], capture_output=True, text=True, timeout=8)
    return r.returncode == 0


ZERO = "0" * 40
SUMMARY = re.compile(r"^ledger_lint: \d+ findings? over ", re.M)


def verdict(r):
    """-> ("refuse", finding lines) | ("clean", []) | ("blind", reason lines) for one
    finished ledger_lint run. Exit 1 is a refusal only when the lint reached its summary
    line; exit 1 without it is a Python crash (traceback), not a finding."""
    if r.returncode == 0 and SUMMARY.search(r.stdout or ""):
        return "clean", []
    if r.returncode == 1 and SUMMARY.search(r.stdout or ""):
        return "refuse", [l for l in r.stdout.splitlines()
                          if not l.startswith(("note:", "ledger_lint:"))]
    tail = ((r.stdout or "") + (r.stderr or "")).strip().splitlines()[-3:]
    return "blind", ["exit %s" % r.returncode] + tail


def git_pre_push(stdin_lines, cwd):
    """Git-native mode (`--git-pre-push`): lint each pushed local sha against the
    remote sha (or origin/main for a new branch). Returns 1 to refuse, else 0."""
    root = subprocess.run(["git", "-C", cwd, "rev-parse", "--show-toplevel"],
                          capture_output=True, text=True, timeout=8).stdout.strip()
    script = os.path.join(root, "src", "RimMandrake", "Utils", "ledger_lint.py")
    if not root or not os.path.isfile(script):
        return 0
    for line in stdin_lines:
        parts = line.split()
        if len(parts) < 4 or parts[1] == ZERO:
            continue
        existing = parts[3] != ZERO
        replaces_branch = parts[2] in BASE_BRANCH or (existing and parts[2].startswith("refs/heads/"))
        if not replaces_branch and already_on_base(cwd, parts[1], parts[2]):
            continue
        base = parts[3] if existing else "origin/main"
        replaces = ["--replaces"] if replaces_branch else []
        r = subprocess.run([sys.executable or "python3", script, "--rev", parts[1],
                            "--root", root, "--base", base] + replaces,
                           capture_output=True, text=True, timeout=40)
        kind, found = verdict(r)
        if kind == "blind":
            sys.stderr.write("pre-push WARNING: ledger_lint could not run on %s — push NOT "
                             "linted (failing open):\n  %s\n" % (parts[0], "\n  ".join(found)))
        elif kind == "refuse":
            sys.stderr.write("pre-push REFUSED (ledger_lint) on %s:\n  %s\n" % (parts[0], "\n  ".join(found[:12])))
            return 1
    return 0


def main():
    if "--git-pre-push" in sys.argv:
        try:
            return git_pre_push(sys.stdin.read().splitlines(), os.getcwd())
        except Exception as e:
            sys.stderr.write("pre-push: ledger guard crashed, failing open: %r\n" % (e,))
            return 0
    try:
        payload = json.load(sys.stdin)
        cmd = payload.get("tool_input", {}).get("command", "")
        cwd = payload.get("cwd") or os.getcwd()
    except Exception:
        return 0
    if "git" not in cmd or "push" not in cmd:
        return 0
    for seg in re.split(r"&&|\|\||[;|\n]", cmd):
        try:
            tok = shlex.split(seg.strip())
        except ValueError:
            continue
        if not tok:
            continue
        if tok[0] == "cd" and len(tok) > 1:
            cwd = os.path.join(cwd, os.path.expanduser(tok[1]))
            continue
        if tok[0] != "git":
            continue
        push, where = is_push(tok)
        if not push:
            continue
        where = os.path.join(cwd, where) if where else cwd
        try:
            root = subprocess.run(["git", "-C", where, "rev-parse", "--show-toplevel"],
                                  capture_output=True, text=True, timeout=8).stdout.strip()
            script = os.path.join(root, "src", "RimMandrake", "Utils", "ledger_lint.py")
            if not root or not os.path.isfile(script):
                continue
            spec = push_refspec(tok)
            rev = pushed_head(where, spec)
            if already_on_base(where, rev, push_dst(spec)):
                continue
            # git refuses an unforced rewind itself; a forced push of main drops whatever main has and this lacks
            forced = any(a in ("-f", "--force") or a.startswith("--force-with-lease") for a in tok) \
                or (spec or "").startswith("+")
            replaces = ["--replaces"] if forced and push_dst(spec) in BASE_BRANCH else []
            r = subprocess.run([sys.executable or "python3", script, "--rev", rev,
                                "--root", root, "--base", "origin/main"] + replaces,
                               capture_output=True, text=True, timeout=40)
        except Exception:
            return 0
        kind, found = verdict(r)
        if kind != "refuse":
            continue                       # clean, or blind -> fail open (git pre-push warns)
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": (
                "Blocked by project house rule: ledger shards are append-only and "
                "union-merged (git plan §2.5), so ledger_lint.py must pass on HEAD "
                "before a push. Findings:\n  " + "\n  ".join(found[:12]) +
                "\nFix forward: never edit or delete a ledger line — append a "
                "correcting event; a torn line is repaired with "
                "src/RimMandrake/Utils/repair_torn_ledger.py."),
        }}))
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
