#!/usr/bin/env python3
"""selftest_acts_count_prose.py - live prose never spells out how many acts the user keeps.

Danger guarded: a spelled count of the user's acts ("four acts", "five-acts ruling", "his six acts") sat in about 150 live
files; each time the list changed, a run reworded ~89 files (two runs on 2026-12-20), and files it missed stated a wrong
count. The list lives once, in design/RimMandrake/delegation_policy.md §2; prose says "the user's acts" and points there.
Kept: ids that carry a count (RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS), dated records (design/specs/,
conversations/, chronicle/, closed items, the review log), and counts of other lists ("four mindful acts" is gone, but
"two acts after a stop order" never matched).
Covered, on files only (nothing launched, nothing written):
  prose   CLAUDE.md, LEXICON.md, the rule and role files, skills, lessons, the pipeline's code (its strings and comments).
  probe   a planted bad line is caught and a good one passes (the instrument can see).
"""
import fnmatch
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
from rule_prose import is_rule_prose, warning  # noqa: E402
FAILS = []

N = r"(?:four|five|six|seven|eight)"
BAD = re.compile(
    r"\b(?:user|owner)['’]s %(n)s acts?\b"          # the user's four acts
    r"|\b(?:user|owner) retains %(n)s acts\b"
    r"|\bhis %(n)s acts\b"                           # his five acts
    r"|\bthe %(n)s (?:owner |user )?acts\b"          # the four acts, the five owner acts
    r"|\b%(n)s acts (?:stay|that stay)\b"           # Only four acts stay with the user
    r"|\bonly %(n)s acts\b"
    r"|\b%(n)s-acts? (?:ruling|gates?)\b"            # the five-acts ruling
    r"|\bof %(n)s acts\b" % {"n": N}, re.I)
CONST = re.compile(r"(?<!BUT_)\b(?:FOUR|FIVE|SIX|SEVEN)_ACTS\b")      # a constant; the ruling id carries BUT_FIVE_ACTS

LIVE = ["CLAUDE.md", "LEXICON.md", "PURPOSE.md", "GUIDING_PRINCIPLES.md", "design/RimMandrake/standing_rulings.md",
        "design/RimMandrake/delegation_policy.md", "infrastructure/agents/*.md", "skills/*.md", "skills/*/*.md",
        "skills/*/*/*.md", "src/RimMandrake/rimflow/roles/*.md", "src/RimMandrake/rimflow/roles/*/*.md",
        "src/RimMandrake/rimflow/*.py", "src/RimMandrake/Utils/*.py", ".claude/*.md", ".claude/agents/*.md",
        ".claude/hooks/*.py", "infrastructure/state/lessons/*.md", "infrastructure/state/facts/*.md"]
# dated records and this test (its probes name the bad forms)
NOT_LIVE = ("infrastructure/agents/outside_reviewer_log.md", "infrastructure/agents/outside_review/*",
            "infrastructure/agents/gemini_worker/jobs/*", "src/RimMandrake/rimflow/selftest_acts_count_prose.py")


def check(ok, what, detail=""):
    print(("ok   " if ok else "FAIL ") + what + ("" if ok else "  " + str(detail)[:1500]))
    if not ok:
        FAILS.append(what)


def bad_lines(text):
    """-> [(line number, line)] that spell a count of the user's acts."""
    return [(n, ln.strip()) for n, ln in enumerate(text.splitlines(), 1) if BAD.search(ln) or CONST.search(ln)]


def prose_files():
    r = subprocess.run(["git", "-C", ROOT, "ls-files"], capture_output=True, text=True, timeout=60)  # budget: class=call
    if r.returncode != 0:
        return None
    return [f for f in r.stdout.split("\n") if f and any(fnmatch.fnmatch(f, p) for p in LIVE)
            and not any(fnmatch.fnmatch(f, p) for p in NOT_LIVE)
            and not (f.startswith("design/RimMandrake/") and re.search(r"20\d\d-\d\d-\d\d", f))]


def t_live_prose_spells_no_count_of_acts():
    files = prose_files()
    check(files is not None and len(files) >= 100 and "CLAUDE.md" in files,
          "the instrument finds the live prose (%s files)" % (len(files) if files else files))
    hits = []
    for rel in files or []:
        try:
            with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
                text = fh.read()
        except (OSError, UnicodeDecodeError):
            continue        # a media file or a file gone since ls-files: not prose
        for n, line in bad_lines(text):
            if is_rule_prose(rel):
                print(warning(rel, "line %d: spelled count of the user's acts: %s" % (n, line[:160])))
            else:
                hits.append("%s:%d: %s" % (rel, n, line[:160]))
    check(not hits, "no live file spells a count of the user's acts (%d lines): say \"the user's acts\" and point at "
          "design/RimMandrake/delegation_policy.md §2" % len(hits), "\n" + "\n".join(hits))


def t_the_check_can_see():
    bad = ["Only four acts stay with the user.", "one of the user's five acts", "under the five-acts ruling",
           "his six acts", "the four acts that stay with the user", "FIVE_ACTS = (", "the five owner acts",
           "a list of four acts", "The owner retains eight acts."]
    good = ["Only the user's acts stay with the user.", "RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS",
            "two acts after a stop order", "seven changes are seven acts", "the user's acts (delegation_policy.md §2)",
            "Those five act only with fixedIdeo."]
    check(all(bad_lines(x) for x in bad), "a planted spelled count is caught", [x for x in bad if not bad_lines(x)])
    check(not any(bad_lines(x) for x in good), "an id that carries a count and other counts pass",
          [x for x in good if bad_lines(x)])


def main():
    for t in (t_live_prose_spells_no_count_of_acts, t_the_check_can_see):
        print("== %s" % t.__name__)
        try:
            t()
        except Exception as e:      # noqa: BLE001
            import traceback
            traceback.print_exc()
            check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    if FAILS:
        print("FAILED %d: %s" % (len(FAILS), "; ".join(FAILS[:6])))
        return 1
    print("PASS selftest_acts_count_prose")
    return 0


if __name__ == "__main__":
    sys.exit(main())
