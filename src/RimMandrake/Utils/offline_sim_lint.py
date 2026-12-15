#!/usr/bin/env python3
"""offline_sim_lint.py - a new or changed mod design or scope proposal answers "offline simulation: yes or no".

Rule: design/RimMandrake/standing_rulings.md §Each design answers "offline simulation: yes or no, and why". Page:
design/specs/2026-12-14-rule-repairs/boundary.md. Runs at ./publish on a change to a plan.md or a scope proposal.

    python3 src/RimMandrake/Utils/offline_sim_lint.py [--root DIR] [--base REV]

Reads only the designs that changed since the base (`git merge-base HEAD origin/main`, or --base): each
`design/concepts/<Mod>/plan.md` must hold a `## offline simulation` heading whose text starts its answer with yes or
no; each `design/concepts/<Mod>/version/next_version/scope_proposal_*.md` must name "offline simulation" with a yes or
no in the same paragraph. An unchanged design is never read, so an old design without the answer fails only when it
is next changed. Exit 0 every changed design answers; 1 one does not (named); 3 could not look (no base).
"""
import argparse
import fnmatch
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import time_budget  # noqa: E402

TOP = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
PLAN = "design/concepts/*/plan.md"
SCOPE = "design/concepts/*/version/next_version/scope_proposal_*.md"
ANSWER = re.compile(r"\b(yes|no)\b", re.I)


def plan_answers(text):
    m = re.search(r"^##\s+offline simulation\s*$(.*?)(?=^##\s|\Z)", text, re.I | re.M | re.S)
    return bool(m and ANSWER.search(m.group(1)))


def scope_answers(text):
    for para in re.split(r"\n\s*\n", text):
        if re.search(r"offline simulation", para, re.I) and ANSWER.search(para.lower().split("offline simulation", 1)[1]):
            return True
    return False


def changed(root, base):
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
    r = git("diff", "--name-only", "--diff-filter=AMR", "--no-renames", base, "HEAD")
    if r.returncode:
        return None, "git diff against %s failed (%s)" % (base, r.stderr.strip())
    return [p for p in r.stdout.splitlines() if p], base


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=TOP)
    ap.add_argument("--base", default=None)
    a = ap.parse_args(argv)
    paths, base = changed(a.root, a.base)
    if paths is None:
        print("COULD NOT LOOK: %s" % base)
        return 3
    bad, read = [], 0
    for p in paths:
        is_plan, is_scope = fnmatch.fnmatchcase(p, PLAN), fnmatch.fnmatchcase(p, SCOPE)
        if not (is_plan or is_scope):
            continue
        try:
            with open(os.path.join(a.root, p), encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError as e:
            print("COULD NOT LOOK: %s (%s)" % (p, e.strerror or e))
            return 3
        read += 1
        if is_plan and not plan_answers(text):
            bad.append("%s has no `## offline simulation` section that answers yes or no, and why" % p)
        if is_scope and not scope_answers(text):
            bad.append("%s does not answer \"offline simulation: yes or no, and why\"" % p)
    for b in bad:
        print("FAIL: " + b)
    print("FAIL offline_sim_lint: %d of %d changed design(s) do not answer" % (len(bad), read) if bad
          else "PASS offline_sim_lint: %d changed design(s) read since %s, each answers" % (read, base[:10]))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
