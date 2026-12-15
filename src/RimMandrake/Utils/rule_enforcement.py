#!/usr/bin/env python3
"""rule_enforcement.py - every new or changed requirement in a rule file names the program that enforces it.

Page: design/specs/2026-12-14-rule-enforcement/boundary.md. Census: design/RimMandrake/rule_enforcement_census_2026-12-14.md.
Rule: design/RimMandrake/standing_rulings.md §A prose requirement names the program that enforces it.

    rule_enforcement.py check [--base REV]   exit 0 no new fault; 1 a fault (each named, with its repair); 3 could not look
    rule_enforcement.py list                 every unmarked section, one `UNENFORCED FAULT` line each
    rule_enforcement.py baseline             rewrite the baseline from this tree (a gain is refused by `check`)

A section is a `## ` heading and all under it. It is marked by a line `Enforced by: `<program path>`...` (each named
path must exist) or `Enforcement: none, <reason>`. An unmarked section that is in the baseline (same file, heading and
text) is a standing fault: counted, not refused. Any other unmarked section is a new or changed requirement with no
marker: refused. The baseline may lose entries and never gain one (read against `git merge-base HEAD origin/main`).
The check pins no wording, heading or size: a marked section passes whatever it says.
RM_RULE_ENFORCEMENT_ROOT points the program at another tree (the selftest's throwaway repos).
"""
import argparse
import glob
import hashlib
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import time_budget  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.environ.get("RM_RULE_ENFORCEMENT_ROOT") or os.path.abspath(os.path.join(HERE, "..", "..", ".."))
BASELINE = "src/RimMandrake/Utils/rule_enforcement_baseline.json"
RULE_FILES = (
    "design/RimMandrake/standing_rulings.md",
    "design/RimMandrake/delegation_policy.md",
    "design/RimMandrake/biome_rulings.md",
    "infrastructure/agents/CHARTER.md",
    "GUIDING_PRINCIPLES.md",
    "CODE_REVIEW_STANDARD.md",
    "src/RimMandrake/rimflow/roles/*.md",
)
WHOLE = "(whole file)"
# A marker is a line of its own: an optional list bullet and bold, then the label. A mention inside a sentence is prose.
LEAD = r"^\s*(?:[-*]\s+)?(?:\*\*)?"
ENFORCED_RX = re.compile(LEAD + r"Enforced by:(?:\*\*)?\s*(.*)")
NONE_RX = re.compile(LEAD + r"Enforcement:(?:\*\*)?\s*none\s*,\s*(.*)")
# Where a bare program name (no folder) is looked for, in this order.
PROGRAM_DIRS = ("", "src/RimMandrake/Utils", "src/RimMandrake/rimflow", ".claude/hooks")
TICK_RX = re.compile(r"`([^`]+)`")
FENCE_RX = re.compile(r"^\s*(```|~~~)")
REPAIR = "add a line `Enforced by: `<program path>` (<what runs it>)` or `Enforcement: none, <reason>` to the section"


FIRST = frozenset({("(first)", "", "")})   # the base held no baseline file at all: nothing to compare


class CouldNotLook(Exception):
    pass


def rule_paths(root):
    out = []
    for g in RULE_FILES:
        out += sorted(os.path.relpath(p, root) for p in glob.glob(os.path.join(root, g)))
    return out


def sections(text):
    """-> [(heading, body)] for each `## ` section; one WHOLE section when the file has none."""
    out, head, body, fence = [], None, [], False
    for line in text.splitlines():
        if FENCE_RX.match(line):
            fence = not fence
        if not fence and line.startswith("## "):
            if head is not None:
                out.append((head, "\n".join(body)))
            head, body = line[3:].strip(), [line]
        elif head is not None:
            body.append(line)
    if head is not None:
        out.append((head, "\n".join(body)))
    if not out and text.strip():
        out.append((WHOLE, text))
    return out


def text_sha(body):
    return hashlib.sha1(" ".join(body.split()).encode()).hexdigest()[:16]


def program_path(token, root=None):
    p = token.strip().split("::")[0].split("§")[0].strip()
    p = p.split()[0] if p.split() else ""
    had_dot_slash = p.startswith("./")
    p = p[2:] if had_dot_slash else p
    if not p:
        return None
    if had_dot_slash or "/" in p or p.endswith((".py", ".sh", ".json")):
        return p
    if root is not None:
        cand = os.path.join(root, p)
        if os.path.isfile(cand) and os.access(cand, os.X_OK):
            return p
    return None


def program_exists(root, p):
    if "/" in p:
        return os.path.exists(os.path.join(root, p))
    return any(os.path.exists(os.path.join(root, d, p)) for d in PROGRAM_DIRS)


def marker(body, root):
    """-> (marked, faults): faults are the missing or empty program names of `Enforced by:` lines."""
    marked, faults = False, []
    for line in body.splitlines():
        m = ENFORCED_RX.match(line)
        if m:
            paths = [p for p in (program_path(t, root) for t in TICK_RX.findall(m.group(1))) if p]
            if not paths:
                faults.append("an `Enforced by:` line names no program in backticks")
                continue
            missing = [p for p in paths if not program_exists(root, p)]
            faults += ["`Enforced by:` names `%s`, which does not exist" % p for p in missing]
            marked = marked or not missing
        n = NONE_RX.match(line)
        if n and re.search(r"[A-Za-z]{2}", n.group(1)):
            marked = True
    return marked, faults


def read_baseline_text(text, where):
    try:
        data = json.loads(text)
        rows = data["standing"]
        return {(r["file"], r["heading"], r["sha"]) for r in rows}
    except (ValueError, KeyError, TypeError) as e:
        raise CouldNotLook("the baseline %s cannot be read (%s: %s)" % (where, type(e).__name__, e))


def read_baseline(root):
    try:
        with open(os.path.join(root, BASELINE), encoding="utf-8") as fh:
            return read_baseline_text(fh.read(), BASELINE)
    except OSError as e:
        raise CouldNotLook("the baseline %s cannot be read (%s)" % (BASELINE, e.strerror or e))


def survey(root):
    """-> (rows, faults): rows [(file, heading, sha, marked)], faults [(file, heading, why)] of the marker lines."""
    rows, faults = [], []
    for rel in rule_paths(root):
        try:
            with open(os.path.join(root, rel), encoding="utf-8") as fh:
                text = fh.read()
        except OSError as e:
            raise CouldNotLook("%s cannot be read (%s)" % (rel, e.strerror or e))
        for head, body in sections(text):
            marked, bad = marker(body, root)
            rows.append((rel, head, text_sha(body), marked))
            faults += [(rel, head, why) for why in bad]
    return rows, faults


def base_baseline(root, base):
    """-> (entries or None, note). None when the base cannot be read; FIRST when the base held no baseline file."""
    def git(*args):
        try:
            return subprocess.run(["git", "-C", root, *args], capture_output=True, text=True, timeout=time_budget.CALL_S)
        except subprocess.TimeoutExpired:
            return subprocess.CompletedProcess(args, 124, "", "git timed out after %s s" % time_budget.CALL_S)
    if base is None:
        r = git("merge-base", "HEAD", "origin/main")
        if r.returncode:
            return None, "no merge-base with origin/main (%s)" % (r.stderr.strip() or "exit %d" % r.returncode)
        base = r.stdout.strip()
    r = git("cat-file", "-e", "%s^{commit}" % base)
    if r.returncode:
        return None, "the base %s is not a commit here" % base
    r = git("show", "%s:%s" % (base, BASELINE))
    if r.returncode:
        if "does not exist" in r.stderr or "exists on disk, but not in" in r.stderr:
            return FIRST, "the base %s holds no baseline (its first landing)" % base[:10]
        return None, "git show of the base baseline failed (%s)" % r.stderr.strip()
    try:
        return read_baseline_text(r.stdout, "at %s" % base[:10]), "base %s" % base[:10]
    except CouldNotLook as e:
        return None, str(e)


def cmd_check(root, base):
    standing = read_baseline(root)
    rows, faults = survey(root)
    bad = 0
    for rel, head, why in faults:
        print("FAIL: FAULT %s § %s: %s" % (rel, head, why))
        bad += 1
    marked = sum(1 for r in rows if r[3])
    held = 0
    for rel, head, sha, ok in rows:
        if ok:
            continue
        if (rel, head, sha) in standing:
            held += 1
            continue
        print("FAIL: UNENFORCED FAULT %s § %s: a new or changed section with no marker; %s" % (rel, head, REPAIR))
        bad += 1
    before, note = base_baseline(root, base)
    if before is None:
        print("baseline growth: COULD NOT LOOK (%s); the rest of the check decided" % note)
    elif before is not FIRST:
        gained = sorted(standing - before)
        for rel, head, _sha in gained:
            print("FAIL: the baseline gained %s § %s (against %s): a section may leave the baseline, never join it; %s"
                  % (rel, head, note, REPAIR))
        bad += len(gained)
        if not gained:
            print("baseline growth: none (%d entries against %d at %s)" % (len(standing), len(before), note))
    else:
        print("baseline growth: not compared, %s" % note)
    print("rule_enforcement: %d sections in %d rule files; marked %d; standing %d (UNENFORCED FAULT, counted: "
          "`rule_enforcement.py list`); new faults %d" % (len(rows), len({r[0] for r in rows}), marked, held, bad))
    print("FAIL rule_enforcement: %d fault(s)" % bad if bad else "PASS rule_enforcement")
    return 1 if bad else 0


def cmd_list(root):
    rows, _faults = survey(root)
    n = 0
    for rel, head, _sha, ok in rows:
        if not ok:
            print("UNENFORCED FAULT %s § %s" % (rel, head))
            n += 1
    print("%d unmarked section(s) of %d" % (n, len(rows)))
    return 0


def cmd_baseline(root):
    rows, _faults = survey(root)
    standing = [{"file": r[0], "heading": r[1], "sha": r[2]} for r in rows if not r[3]]
    data = {
        "_doc": "Standing UNENFORCED FAULTs: rule-file sections that carry neither `Enforced by:` nor `Enforcement: none, "
                "<reason>`, as of the census of 2026-12-14. Written only by `rule_enforcement.py baseline`; `check` "
                "refuses an entry the base did not hold. sha = sha1 of the section text, whitespace collapsed. Page: "
                "design/specs/2026-12-14-rule-enforcement/boundary.md.",
        "standing": standing,
    }
    path = os.path.join(root, BASELINE)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1)
        fh.write("\n")
    print("baseline: %d unmarked section(s) of %d written to %s" % (len(standing), len(rows), BASELINE))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--base", default=None, help="the commit whose baseline this one may not exceed")
    sub.add_parser("list")
    sub.add_parser("baseline")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "check":
            return cmd_check(TOP, a.base)
        if a.cmd == "list":
            return cmd_list(TOP)
        return cmd_baseline(TOP)
    except CouldNotLook as e:
        print("COULD NOT LOOK: %s" % e)
        return 3


if __name__ == "__main__":
    sys.exit(main())
