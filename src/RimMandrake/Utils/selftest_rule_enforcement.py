#!/usr/bin/env python3
"""selftest_rule_enforcement.py - the promises of design/specs/2026-12-14-rule-enforcement/boundary.md, one t_ each.

Each test builds a throwaway git repo that holds one rule file (a role text) and runs the real
`rule_enforcement.py` against it with RM_RULE_ENFORCEMENT_ROOT pointing there.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PROG = os.path.join(HERE, "rule_enforcement.py")
ROLE = "src/RimMandrake/rimflow/roles/sample.md"
BASELINE = "src/RimMandrake/Utils/rule_enforcement_baseline.json"
FAILS = []

MARKED = "## Marked\n\n- Do the thing.\n- Enforced by: `tools/checker.py::main` (the publish door).\n"
JUDGED = "## Judged\n\n- Write well.\n- Enforcement: none, taste that no program can decide.\n"
STANDING = "## Standing\n\n- Never do the bad thing.\n- Checked by: no check.\n"


def check(ok, what, got=None):
    print(("PASS " if ok else "FAIL ") + what + ("" if ok else "  got: %r" % (got,)))
    if not ok:
        FAILS.append(what)


def git(root, *args):
    return subprocess.run(["git", "-C", root, *args], capture_output=True, text=True, check=True)


class Repo:
    def __init__(self, sections, baseline_from_tree=True):
        self.root = tempfile.mkdtemp(prefix="rule_enf_")
        git(self.root, "init", "-q", "-b", "main")
        git(self.root, "config", "user.email", "t@t")
        git(self.root, "config", "user.name", "t")
        self.write("tools/checker.py", "print('ok')\n")
        self.write(ROLE, "# Sample role\n\nIntro text.\n\n" + "\n".join(sections))
        if baseline_from_tree:
            rc, out = self.run("baseline")
            assert rc == 0, out
        self.commit("base")
        git(self.root, "update-ref", "refs/remotes/origin/main", "HEAD")

    def write(self, rel, text):
        p = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as fh:
            fh.write(text)

    def read(self, rel):
        with open(os.path.join(self.root, rel)) as fh:
            return fh.read()

    def commit(self, msg):
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", msg, "--allow-empty")

    def run(self, *args):
        env = dict(os.environ, RM_RULE_ENFORCEMENT_ROOT=self.root)
        r = subprocess.run([sys.executable, PROG, *args], capture_output=True, text=True, env=env, cwd=self.root)
        return r.returncode, r.stdout + r.stderr

    def close(self):
        shutil.rmtree(self.root, ignore_errors=True)


def t_an_unmarked_section_not_in_the_baseline_is_refused():
    r = Repo([MARKED, STANDING])
    try:
        r.write(ROLE, r.read(ROLE) + "\n## New rule\n\n- Always ask twice.\n")
        r.commit("new")
        rc, out = r.run("check")
        check(rc == 1 and "UNENFORCED FAULT" in out and "New rule" in out, "a new unmarked section: exit 1, named",
              (rc, out))
        r.write(ROLE, r.read(ROLE).replace("Never do the bad thing.", "Never do the very bad thing."))
        r.commit("changed")
        rc, out = r.run("check")
        check(rc == 1 and "Standing" in out, "a changed standing section: exit 1, named", (rc, out))
    finally:
        r.close()


def t_a_standing_fault_is_counted_not_refused():
    r = Repo([MARKED, STANDING])
    try:
        rc, out = r.run("check")
        check(rc == 0 and "standing 1" in out, "an unchanged unmarked section: exit 0, counted", (rc, out))
        rc, out = r.run("list")
        check(rc == 0 and "UNENFORCED FAULT" in out and "Standing" in out and "Marked" not in out,
              "list names the unmarked section only", (rc, out))
    finally:
        r.close()


def t_a_named_program_must_exist():
    r = Repo([MARKED])
    try:
        r.write(ROLE, r.read(ROLE).replace("tools/checker.py", "tools/gone.py"))
        r.commit("gone")
        rc, out = r.run("check")
        check(rc == 1 and "tools/gone.py" in out, "a named path that does not exist: exit 1, the path named", (rc, out))
        r.write(ROLE, "# Sample role\n\n## Pair\n\n- Rule.\n- Enforced by: `tools/checker.py` and `tools/missing.py`.\n")
        r.commit("pair")
        rc, out = r.run("check")
        check(rc == 1 and "tools/missing.py" in out, "one existing and one missing program: exit 1, missing named",
              (rc, out))
        r.write(ROLE, "# Sample role\n\n## NoProg\n\n- Rule.\n- Enforced by: a careful reviewer.\n")
        r.commit("noprog")
        rc, out = r.run("check")
        check(rc == 1 and "names no program" in out, "an Enforced by line with no program: exit 1", (rc, out))
    finally:
        r.close()


def t_a_marker_is_a_line_of_its_own():
    r = Repo([MARKED])
    try:
        prose = "## Prose\n\n- Write a line `Enforced by: <program>` under each rule; see `Enforcement: none, why`.\n"
        r.write(ROLE, r.read(ROLE) + "\n" + prose)
        r.commit("prose")
        rc, out = r.run("check")
        check(rc == 1 and "UNENFORCED FAULT" in out and "Prose" in out and "names no program" not in out,
              "a mention inside a sentence is neither a marker nor a fault of one", (rc, out))
        r.write("src/RimMandrake/Utils/bare_check.py", "print('ok')\n")
        r.write(ROLE, r.read(ROLE).replace(prose, "## Bare\n\n- Rule.\n- **Enforced by:** `bare_check.py` (door).\n"))
        r.commit("bare")
        rc, out = r.run("check")
        check(rc == 0, "a bare program name is found in the program folders; a bold label is a marker", (rc, out))
        r.write("publish", "#!/bin/sh\nexit 0\n")
        os.chmod(os.path.join(r.root, "publish"), 0o755)
        r.write(ROLE, "# Sample role\n\n## RootDot\n\n- Rule.\n- Enforced by: `./publish` (the door).\n"
                      "\n## RootBare\n\n- Rule.\n- Enforced by: `publish` (the door).\n")
        r.commit("rootprog")
        rc, out = r.run("check")
        check(rc == 0, "a root wrapper named `./publish` or `publish` is found at the repo root", (rc, out))
        r.write(ROLE, "# Sample role\n\n## RootGone\n\n- Rule.\n- Enforced by: `./gone` (missing).\n")
        r.commit("rootgone")
        rc, out = r.run("check")
        check(rc == 1 and "`gone`" in out and "does not exist" in out,
              "a missing `./gone` root wrapper exits 1 naming the missing path", (rc, out))
    finally:
        r.close()


def t_enforcement_none_needs_a_reason():
    r = Repo([JUDGED])
    try:
        rc, out = r.run("check")
        check(rc == 0, "Enforcement: none with a reason is a marker", (rc, out))
        r.write(ROLE, r.read(ROLE).replace("none, taste that no program can decide.", "none,"))
        r.commit("noreason")
        rc, out = r.run("check")
        check(rc == 1 and "Judged" in out, "Enforcement: none with no reason is no marker", (rc, out))
    finally:
        r.close()


def t_the_baseline_may_not_gain():
    r = Repo([MARKED, STANDING])
    try:
        r.write(ROLE, r.read(ROLE) + "\n## New rule\n\n- Always ask twice.\n")
        rc, out = r.run("baseline")
        r.commit("sneak the new section into the baseline")
        rc, out = r.run("check")
        check(rc == 1 and "baseline" in out and "New rule" in out, "a baseline that gains an entry: exit 1", (rc, out))
        # the same tree with no readable base: the growth part could not look, and says so
        base_sha = git(r.root, "rev-parse", "refs/remotes/origin/main").stdout.strip()
        rc, out = r.run("check", "--base", base_sha)
        check(rc == 1 and "gained" in out, "--base REV checks baseline growth against that commit", (rc, out))
        git(r.root, "update-ref", "-d", "refs/remotes/origin/main")
        rc, out = r.run("check")
        check(rc == 0 and "COULD NOT LOOK" in out, "no base: the growth part reads COULD NOT LOOK", (rc, out))
        r.write(ROLE, r.read(ROLE) + "\n## Unbaselined\n\n- No marker.\n")
        rc, out = r.run("check")
        check(rc == 1 and "COULD NOT LOOK" in out and "Unbaselined" in out,
              "no base with a real fault: growth reads COULD NOT LOOK and the rest still decides exit 1", (rc, out))
        r.write(ROLE, r.read(ROLE).replace("\n## Unbaselined\n\n- No marker.\n", ""))
        # a baseline that loses an entry passes
        git(r.root, "update-ref", "refs/remotes/origin/main", "HEAD")
        r.write(ROLE, r.read(ROLE).replace("- Checked by: no check.", "- Enforced by: `tools/checker.py`"))
        r.run("baseline")
        r.commit("repair")
        rc, out = r.run("check")
        check(rc == 0, "a baseline that only loses entries passes", (rc, out))
    finally:
        r.close()
    r = Repo([MARKED])  # an empty baseline at the base: any entry is a gain
    try:
        r.write(ROLE, r.read(ROLE) + "\n## New rule\n\n- Always ask twice.\n")
        r.run("baseline")
        r.commit("sneak into an empty baseline")
        rc, out = r.run("check")
        check(rc == 1 and "gained" in out, "an empty baseline at the base that gains an entry: exit 1", (rc, out))
    finally:
        r.close()


def t_no_wording_heading_or_size_is_pinned():
    r = Repo([MARKED])
    try:
        text = r.read(ROLE).replace("## Marked", "## A wholly new name").replace("Do the thing.", "x " * 4000)
        r.write(ROLE, text)
        r.commit("rename and grow")
        rc, out = r.run("check")
        check(rc == 0, "a marked section passes whatever its heading, words and length", (rc, out))
    finally:
        r.close()


def t_a_missing_baseline_could_not_look():
    r = Repo([MARKED])
    try:
        os.remove(os.path.join(r.root, BASELINE))
        rc, out = r.run("check")
        check(rc == 3 and "COULD NOT LOOK" in out, "a missing baseline: exit 3", (rc, out))
        r.write(BASELINE, "{not json")
        rc, out = r.run("check")
        check(rc == 3 and "COULD NOT LOOK" in out, "a malformed baseline: exit 3", (rc, out))
    finally:
        r.close()


def t_baseline_keeps_only_the_unmarked():
    r = Repo([MARKED, JUDGED, STANDING])
    try:
        data = json.loads(r.read(BASELINE))
        heads = [e["heading"] for e in data["standing"]]
        check(heads == ["Standing"], "the baseline holds the one unmarked section", heads)
    finally:
        r.close()


def main():
    for t in (t_an_unmarked_section_not_in_the_baseline_is_refused, t_a_standing_fault_is_counted_not_refused,
              t_a_named_program_must_exist, t_a_marker_is_a_line_of_its_own, t_enforcement_none_needs_a_reason, t_the_baseline_may_not_gain,
              t_no_wording_heading_or_size_is_pinned, t_a_missing_baseline_could_not_look,
              t_baseline_keeps_only_the_unmarked):
        try:
            t()
        except Exception as e:  # a crash in one test is its FAIL, the rest still run
            check(False, "%s crashed: %s: %s" % (t.__name__, type(e).__name__, e))
    print("FAILED %d" % len(FAILS) if FAILS else "PASS selftest_rule_enforcement")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
