#!/usr/bin/env python3
"""trap_lint.py - committed code that repeats a mistake the trap files and lessons recorded more than once.

Page: design/specs/2026-12-20-trap-checkers/boundary.md (the sort of every trap and lesson, and why each rule is here).
At ./publish the style door (style_door.py) reads only the change's own files with it (--files); the whole tree is read
in the nightly (publish_tree_checks.json, nightly_only), and at the door when the change edits this lint or its baseline.
Agent-typed commands are held to the same rules by .claude/hooks/block_trap_commands.py.

    python3 src/RimMandrake/Utils/trap_lint.py [--root DIR] [--files P...] [--baseline PATH] [--seed]

Rules (each names the harm it guards; selftests, test fixtures and this lint's own files are not read):

  mktime-timezone   `time.mktime(...) +/- time.timezone` (or altzone) to read a UTC time. mktime applies DST and
                    time.timezone is the standard offset, so the result is an hour off for half the year
                    (tool_traps.md; windows_codex_archive.py let a 100 GB archive be deleted an hour early).
                    Fix: calendar.timegm(time.strptime(s, fmt)).
  pgrep-f-self      `pgrep -f` / `pkill -f` without -A (--ignore-ancestors). The pattern is in the caller's own
                    command line, so the call matches (or kills) its own shell, and a wait loop never ends
                    (five sightings; tool_traps.md). Fix: add -A, or wait on a PID.
  taskkill-im       `taskkill /IM <image>`. It kills every process of that image: every game on a machine that runs
                    two or three, or every seat's python.exe (tool_traps.md; lesson 2026-11-13; the 2026-11-16
                    ExplosiveKnockback pilot).
                    Fix: taskkill /PID <pid> (game_instance.py stop).
  twice-defined     a module that defines one top-level function or class name twice. The second silently replaces
                    the first (two lessons: maturation.py, validation.py). Fix: delete or rename one.
  case-twin-paths   two tracked paths that differ only by case. The Windows build stage copies to NTFS, which folds
                    them, and an rsync --delete then drops files (tool_traps.md; lesson 2026-12-16). Fix: one case.
  help-acts         a script that reads sys.argv, has no help handling (argparse, getopt, or a '-h'/'--help' test)
                    and writes, deletes or runs something. `<script> --help` then does the real work: generators
                    rewrote files and the testq steward acted on it (five lessons). Files that predate the lint are
                    on the baseline (trap_lint_baseline.json); a new script is held to the rule.
                    Fix: parse with argparse (it answers --help and exits 0).

A line is allowed by a `# trap-ok: <why>` comment on it (Python) or on the line before (shell).
Exit 0 none; 1 one or more (each named on a FAIL line); 3 could not look (a file or git could not be read).
"""
import argparse
import ast
import json
import os
import re
import subprocess
import sys
from collections import defaultdict

TOP = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
BASELINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "trap_lint_baseline.json")
OWN = {"src/RimMandrake/Utils/trap_lint.py", ".claude/hooks/block_trap_commands.py"}
OK_MARK = "trap-ok:"

FIX = {
    "mktime-timezone": "use calendar.timegm(time.strptime(s, fmt)) for a UTC time",
    "pgrep-f-self": "add -A (--ignore-ancestors), or wait on a PID",
    "taskkill-im": "kill by PID: taskkill /PID <pid> (game_instance.py stop)",
    "twice-defined": "delete or rename one of the two definitions",
    "case-twin-paths": "keep one case: git mv the newer path into the existing folder's case",
    "help-acts": "parse the arguments with argparse, so --help prints usage and acts on nothing",
}

SEG_SPLIT = re.compile(r"\|\||&&|[;|&\n(){}]|\$\(|`")
TASKKILL = re.compile(r"\btaskkill(?:\.exe)?\b", re.I)
PREFIX = {"sudo", "env", "nohup", "exec", "command", "nice", "stdbuf", "setsid", "time", "xargs", "watch",
          "while", "until", "if", "then", "do", "else", "elif", "!"}
SHELLS = {"cmd", "cmd.exe", "powershell", "powershell.exe", "pwsh", "pwsh.exe", "bash", "sh", "zsh", "ssh",
          "wsl", "wsl.exe"}
ASSIGN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
WRITES = re.compile(r"\.write_text\(|\.write_bytes\(|open\([^)\n]*['\"][wax]b?\+?['\"]|os\.(?:replace|rename|remove|"
                    r"unlink|makedirs)\(|shutil\.|subprocess\.|os\.system\(")
HELP = re.compile(r"argparse|getopt|parse_args\(|['\"]--?h(?:elp)?['\"]")
TOPDEF = re.compile(r"^(?:async\s+def|def|class)\s+(\w+)", re.M)


def is_test(rel):
    base = rel.rsplit("/", 1)[-1]
    return (base.startswith(("selftest", "test_")) or base.endswith("_selftest.py") or "/fixtures/" in rel
            or "/selftest_fixtures/" in rel or rel in OWN)


def head_words(seg):
    """The words of one command segment from its command word on: env assignments and wrappers (sudo, timeout N,
    while, if, ...) dropped. A mention (grep pgrep notes.txt, echo, a path) keeps its own command word in front."""
    words = seg.split() if isinstance(seg, str) else seg
    i = 0
    while i < len(words):
        w = os.path.basename(words[i].strip("'\"").replace("\\", "/")).lower()
        if ASSIGN.match(words[i]) or w in PREFIX or (w.startswith("-") and i and words[0] in ("env", "xargs")):
            i += 1
        elif w == "timeout":
            i += 1
            while i < len(words) and words[i].startswith("-"):
                i += 2 if words[i] in ("-k", "-s", "--kill-after", "--signal") else 1
            i += 1                                        # the duration
        else:
            break
    return words[i:]


def _pgrep_args(words):
    short = "".join(w[1:] for w in words if re.fullmatch(r"-[A-Za-z]+", w))
    full = "f" in short or "--full" in words
    anc = "A" in short or "--ignore-ancestors" in words
    pattern = any(not w.startswith("-") for w in words)     # prose such as "never `pkill -f`" names no pattern
    return full and not anc and pattern


HEREDOC = re.compile(r"(?<!<)<<(-?)\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\2")


def strip_heredocs(text):
    """The command text with every heredoc body left out (a body is data, often Python, never commands)."""
    out, pending = [], []
    for line in (text or "").split("\n"):
        if pending:
            dash, word = pending[0]
            if (line.lstrip("\t") if dash else line) == word:
                pending.pop(0)
            continue
        out.append(line)
        pending.extend((m.group(1) == "-", m.group(3)) for m in HEREDOC.finditer(line))
    return "\n".join(out)


def command_hits(text, depth=0):
    """Rule names a piece of command text breaks, read as shell: split on ; | && || & ( ) newline, and only where
    pgrep, pkill or taskkill is the command word (a shell such as cmd.exe /c or ssh host is read inside)."""
    out = []
    for seg in SEG_SPLIT.split(strip_heredocs(text) if not depth else text):
        words = head_words(seg)
        if not words:
            continue
        head = os.path.basename(words[0].strip("'\"").replace("\\", "/")).lower()
        if head in ("pgrep", "pkill") and _pgrep_args(words[1:]):
            out.append("pgrep-f-self")
        elif head in ("taskkill", "taskkill.exe") and any(w.strip("'\"").upper() == "/IM" for w in words[1:]):
            out.append("taskkill-im")
        elif head in SHELLS and depth < 3:
            rest = [w.strip("'\"") for w in words[1:]]
            while rest and rest[0][:1] in "-/":               # cmd /c, powershell -Command, bash -c, ssh -o X
                rest = rest[2:] if head == "ssh" and rest[0] in ("-p", "-i", "-o", "-l", "-F", "-J") else rest[1:]
            if head == "ssh" and rest:
                rest = rest[1:]                                # the host
            inner = " ".join(rest).replace('"', " ").replace("'", " ")
            out.extend(command_hits(inner, depth + 1))
    return out


def argv_hits(elts):
    """Rule names an argv list of string constants breaks (["pgrep", "-f", pat], ["taskkill", "/IM", img])."""
    words = [e for e in elts if isinstance(e, str)]
    return command_hits(" ".join(words)) if words and len(words) == len(elts) else []


def _docstring_ids(tree):
    ids = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body:
            first = n.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and \
                    isinstance(first.value.value, str):
                ids.add(id(first.value))
    return ids


def _is_time_attr(n, names):
    return (isinstance(n, ast.Attribute) and n.attr in names and isinstance(n.value, ast.Name)
            and n.value.id == "time") or (isinstance(n, ast.Name) and n.id in names)


def _is_mktime(n):
    return isinstance(n, ast.Call) and _is_time_attr(n.func, {"mktime"})


def py_hits(rel, src):
    """[(rule, line, text)] for one Python file's source."""
    tree = ast.parse(src, filename=rel)
    if not ("mktime" in src or "pgrep" in src or "pkill" in src or "taskkill" in src.lower()
            or len(TOPDEF.findall(src)) != len(set(TOPDEF.findall(src)))):
        return []
    lines = src.splitlines()
    found = []
    docs = _docstring_ids(tree)
    for n in ast.walk(tree):
        if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Add, ast.Sub)):
            sides = (n.left, n.right)
            if any(_is_mktime(s) for s in sides) and any(_is_time_attr(s, {"timezone", "altzone"}) for s in sides):
                found.append(("mktime-timezone", n.lineno))
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs:
            found.extend((r, n.lineno) for r in command_hits(n.value))
        elif isinstance(n, (ast.List, ast.Tuple)) and n.elts and isinstance(n.elts[0], ast.Constant):
            vals = [e.value if isinstance(e, ast.Constant) else None for e in n.elts]
            found.extend((r, n.lineno) for r in argv_hits(vals))
    seen = {}
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if n.name in seen:
                found.append(("twice-defined", n.lineno))
            seen[n.name] = n.lineno
    out = []
    for rule, ln in dict.fromkeys(found):
        text = lines[ln - 1].strip() if 0 < ln <= len(lines) else ""
        if OK_MARK not in text:
            out.append((rule, ln, text))
    return out


def help_acts(src):
    """True when a script reads sys.argv, answers no --help, and writes or runs something."""
    return ("__main__" in src and "sys.argv" in src and not HELP.search(src) and bool(WRITES.search(src)))


def sh_hits(src):
    out = []
    prev = ""
    for i, line in enumerate(src.splitlines(), 1):
        code = line.split(" #", 1)[0] if not line.lstrip().startswith("#") else ""
        if code and OK_MARK not in line and OK_MARK not in prev:
            out.extend((r, i, line.strip()) for r in dict.fromkeys(command_hits(code)))
        prev = line
    return out


def case_twins(paths):
    """[(path_a, path_b)] of tracked paths (or folders) equal when lowercased."""
    seen = defaultdict(set)
    for p in paths:
        parts = p.split("/")
        for i in range(1, len(parts) + 1):
            pre = "/".join(parts[:i])
            seen[pre.lower()].add(pre)
    return sorted(tuple(sorted(v))[:2] for v in seen.values() if len(v) > 1)


def tracked(root):
    r = subprocess.run(["git", "-C", root, "ls-files", "-z"], capture_output=True, timeout=300)
    if r.returncode:
        raise OSError("git ls-files exited %d: %s" % (r.returncode, r.stderr.decode(errors="replace").strip()))
    return [p for p in r.stdout.decode("utf-8", "surrogateescape").split("\0") if p]


def touches(pair, paths):
    """True when one of `paths` is a path of the case-twin pair or lies under it (a pair may be two folders)."""
    return any(p == x or p.startswith(x + "/") for p in paths for x in pair)


def lint(root, files=None, baseline=None):
    """-> (fails [(rule, rel, line, text)], unreadable [(rel, why)]). files=None reads the whole tree; files=[...] reads
    those files and the case twins they take part in (the door's reading of a change: style_door.py)."""
    every = tracked(root)
    chosen = every if files is None else [os.path.relpath(os.path.abspath(f), root) for f in files]
    fails, bad = [], []
    twins = case_twins(every)
    if files is not None:
        twins = [t for t in twins if touches(t, chosen)]
    fails.extend(("case-twin-paths", a, 0, "%s and %s" % (a, b)) for a, b in twins)
    grandfathered = set((baseline or {}).get("help-acts", []))
    for rel in chosen:
        if not rel.endswith((".py", ".sh", ".ps1")) or is_test(rel) or rel.startswith("infrastructure/state/"):
            continue
        path = os.path.join(root, rel)
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                src = fh.read()
        except FileNotFoundError:
            continue                     # deleted in the working tree: nothing to read
        except OSError as e:
            bad.append((rel, "%s: %s" % (type(e).__name__, e)))
            continue
        if rel.endswith(".py"):
            try:
                fails.extend((r, rel, ln, t) for r, ln, t in py_hits(rel, src))
            except (SyntaxError, ValueError) as e:
                bad.append((rel, "does not parse: %s" % e))
            if rel not in grandfathered and not rel.startswith(".claude/hooks/") and help_acts(src):
                fails.append(("help-acts", rel, 0, "reads sys.argv, answers no --help, and writes or runs"))
        else:
            fails.extend((r, rel, ln, t) for r, ln, t in sh_hits(src))
    return fails, bad


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=TOP)
    ap.add_argument("--files", nargs="+")
    ap.add_argument("--baseline", default=BASELINE)
    ap.add_argument("--seed", action="store_true", help="write every current help-acts file onto the baseline")
    a = ap.parse_args(argv)
    root = os.path.abspath(a.root)
    try:
        base = {}
        if os.path.exists(a.baseline):
            with open(a.baseline, encoding="utf-8") as fh:
                base = json.load(fh)
    except (OSError, ValueError) as e:
        print("COULD NOT LOOK: baseline %s: %s" % (a.baseline, e))
        return 3
    try:
        fails, bad = lint(root, a.files, {} if a.seed else base)
    except (OSError, subprocess.SubprocessError) as e:
        print("COULD NOT LOOK: %s" % e)
        return 3
    if a.seed:
        keep = sorted({rel for r, rel, _l, _t in fails if r == "help-acts"})
        with open(a.baseline, "w", encoding="utf-8") as fh:
            json.dump({"_doc": "trap_lint.py help-acts: scripts that predate the rule (2026-12-20). Remove a line "
                               "when its script gains argparse; add none by hand.", "help-acts": keep}, fh, indent=1)
        print("seeded %d help-acts file(s) into %s" % (len(keep), a.baseline))
        fails = [f for f in fails if f[0] != "help-acts"]
    for rule, rel, ln, text in fails:
        where = rel if not ln else "%s:%d" % (rel, ln)
        print("FAIL %s %s  %s  -> %s" % (rule, where, text[:160], FIX[rule]))  # cut-ok: display; the place is named
    for rel, why in bad:
        print("COULD NOT LOOK %s: %s" % (rel, why))
    if bad:
        return 3
    if fails:
        print("trap_lint: %d place(s). Allow one on purpose with a `# trap-ok: <why>` comment." % len(fails))
        return 1
    print("trap_lint: OK (no trap repeated)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
