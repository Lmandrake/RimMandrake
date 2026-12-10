#!/usr/bin/env python3
"""selftest: the owner's ruling of 2026-11-19 (about 6:28 PM PST) reaches every fixer, judge and monitor text.

"TOUCHING code has a COST ... the fixer is you unless you can prove you don't have the resources" and, on the same
card, "Stop rule in every judge brief (Recommended)" (item RIMMANDRAKE_ENACT_TOUCHING_CODE_COSTS_SEE_IT_DO_IT;
design/RimMandrake/standing_rulings.md §Touching code has a cost; if you see it, do it).

- PRESENT: each file carries the words of the two tests, or its stopping level.
- The ruling of 2026-12-09 (a known fix is done now, by every role; never a ticket for it) is pinned PRESENT and ABSENT.
- The extension of 2026-11-20 (a wrong check is repaired or removed in the sitting) is pinned the same way (WRONG).
- ABSENT: the lines that the ruling made false stay deleted (the CHARTER's "File a
  ticket only for a fix that is not small", the agents' "Do not pick up more work.", designer.md's "The Conductor
  cannot supply these" and "first-touch certification stay his").
- The checker is mutated in place on every run: each PRESENT pin dropped from its text, and each ABSENT line planted
  back, must turn the check red; the real texts must stay green.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))

RULE = "Touching code has a cost; if you see it, do it"
AGENTS = [".claude/agents/rm-%s.md" % a for a in ("bridge", "builder", "consult", "fixer", "judge", "testpilot")]
AGENT_PINS = [RULE.split(";")[0], "Test 1, before you touch code", "Test 2: ",
              "A real chance to void a run is always a yes", "gets no fix and no ticket"]

PRESENT = {
    "design/RimMandrake/standing_rulings.md": [
        "## " + RULE,
        "**Test 1, the worth of the touch, asked before the touch.**", "**Test 2, if you see it, do it", "Never file a ticket for a known fix.",
        "**Test 1 comes first.**", "Until a calibration run checks a brief's stop rule, that rule is only words",
        "Hand off only with the evidence that §" + RULE + " lists"],
    "infrastructure/agents/CHARTER.md": ["standing_rulings.md` §" + RULE],
    ".claude/agents/rm-fixer.md": ["Report `not worth the touch: <why>` to your parent, and stop."],
    ".claude/agents/rm-builder.md": ["Report `not worth the touch: <why>` to your parent."],
    ".claude/agents/rm-judge.md": ["## When the look is enough, and when to stop", "never a third look",
                                   "the judge loop repeats via forks until a judge passes",
                                   "A flaw that you see and can fix, you fix in your run, test first",
                                   "a new judge that did not make the fix validates it"],
    "src/RimMandrake/rimflow/roles/operations.md": ["**When an alarm run is enough:**", "`not worth the touch: <why>`",
                                                    "Test 2: if yes, you make the fix in this run, test first."],
    "src/RimMandrake/rimflow/roles/conductor_cards/brief.md": ["- The two tests, when the work can touch code",
                                                               "It states the level that is enough, when to stop looking"],
    "src/RimMandrake/rimflow/roles/conductor_cards/pipeline.md": ["NOT WORTH THE TOUCH"],
    "src/RimMandrake/rimflow/roles/designer.md": ["§Touching code has a cost; if you see it, do it. File a repair ticket only"
                                                  " when it passes test 1",
                                                  "Only `his_words` is the user's alone"],
    "src/RimMandrake/Utils/findings_judge_prompt.md": ["`retire` with `--why \"not worth the touch: <why>\"`",
                                                       "Enough: each signature"],
    "design/RimMandrake/scene_look_judge_brief.md": ["## When the look is enough, and when to stop",
                                                     "There is no third look"],
}
for a in AGENTS:
    PRESENT.setdefault(a, []).extend(AGENT_PINS)

# the extension of 2026-11-20 (RIMMANDRAKE_ENACT_WRONG_CHECK_FIXED_IN_SITTING_NOT_RETURNED): a wrong check is repaired or
# removed in the sitting and never sends the mod back; selftest_wrong_check_fixed_in_sitting.py tests the code
WRONG = {
    "design/RimMandrake/standing_rulings.md": [
        "**A fault is fixed in the sitting; a wrong check is repaired or removed there; neither sends the mod back**",
        "The guard that replaces distrust", "A mod does not wait a stage for a game that sits unused",
        "**Any role that needs the live game to finish a fix takes it when it is free**"],
    "infrastructure/agents/CHARTER.md": ["wrong-check repairs", "standing_rulings.md` §Touching code has a cost"],
    "design/specs/2026-11-13-maturation-pipeline.md": ["A wrong check or scene never goes back",
                                                       "a fixed mod owes ONE fresh reader of each fix"],
}
for k, v in WRONG.items():
    PRESENT.setdefault(k, []).extend(v)

ABSENT = {
    "infrastructure/agents/CHARTER.md": ["File a ticket only for a fix that is not small."],
    "src/RimMandrake/rimflow/roles/designer.md": ["The Conductor cannot supply these",
                                                  "first-touch certification stay his",
                                                  "first-touch certification stay the user's"],
}
for a in AGENTS:
    ABSENT.setdefault(a, []).append("Do not pick up more work.")
ABSENT.update({
    "src/RimMandrake/rimflow/maturation.py": ["a check you judge wrong is a note to the",
                                             "files each failed line as a named item"],
    "src/RimMandrake/rimflow/maturation_autonomy.py": ["File EACH failed or UNMEASURED line as a",
                                                      "A failed or UNMEASURED line is filed as a NAMED item"],
    "src/RimMandrake/rimflow/maturation_dispatch.py": ["each failed line item down its road back"],
})
# the follow-up ruling of 2026-11-20 deleted "set aside" for a check no bar needs ("The next judge will hit it again")
# the ruling of 2026-12-09 (a known fix is done now; a ticket is only for set-down work) deleted the lines that sent a
# known fix to a ticket. Danger: another pipeline takes the ticket and duplicates, or nobody takes it and the filer waits.
for path, words in {"design/RimMandrake/standing_rulings.md": ["Hand it off with a ticket (carrying both",
                                                               "File the ticket with its acceptance test. Then do the fix",
                                                               "files the ticket and launches a fixer on the ticket"],
                    "src/RimMandrake/rimflow/roles/conductor_cards/diagnosis.md": ["Which ticket fixes the cause"],
                    "src/RimMandrake/rimflow/roles/designer.md": ["File the fault as a system item with its acceptance test"]}.items():
    ABSENT.setdefault(path, []).extend(words)
for path, words in {"design/RimMandrake/standing_rulings.md": ["set it aside as not counted, with one line on the polish"],
                    "infrastructure/agents/CHARTER.md": ["or set aside with one polish line when no bar needs it"],
                    "design/specs/2026-11-13-maturation-pipeline.md": ["it is set aside with one polish line"]}.items():
    ABSENT.setdefault(path, []).extend(words)


def flat(s):
    return re.sub(r"\s+", " ", s)


def check(texts):
    """-> list of failures over {path: text}; a missing file is a failure by name, never a pass."""
    fails = []
    for path in sorted(set(PRESENT) | set(ABSENT)):
        t = texts.get(path)
        if t is None:
            fails.append("%s: could not read" % path)
            continue
        t = flat(t)
        fails += ["%s lacks %r" % (path, w) for w in PRESENT.get(path, []) if flat(w) not in t]
        fails += ["%s still says %r" % (path, w) for w in ABSENT.get(path, []) if flat(w) in t]
    return fails


def read_all():
    texts = {}
    for path in set(PRESENT) | set(ABSENT):
        try:
            with open(os.path.join(ROOT, path), encoding="utf-8") as fh:
                texts[path] = fh.read()
        except OSError:
            pass
    return texts


def mutants(texts):
    """-> (name, mutated texts) for every pin: each must turn check() red."""
    for path, words in PRESENT.items():
        for w in words:
            m = dict(texts)
            m[path] = flat(m.get(path, "")).replace(flat(w), "")
            yield "drop %r from %s" % (w[:40], path), m
    for path, words in ABSENT.items():
        for w in words:
            m = dict(texts)
            m[path] = m.get(path, "") + "\n" + w + "\n"
            yield "plant %r in %s" % (w[:40], path), m
    m = dict(texts)
    m.pop("infrastructure/agents/CHARTER.md", None)
    yield "CHARTER.md unreadable", m


def main():
    texts = read_all()
    fails = check(texts)
    missed = [name for name, m in mutants(texts) if not check(m)] if not fails else []
    pins = sum(len(v) for v in PRESENT.values()) + sum(len(v) for v in ABSENT.values())
    if fails or missed:
        print("FAIL selftest_touching_code_cost_rule: %d failure(s), %d mutant(s) not caught" % (len(fails), len(missed)))
        for f in fails:
            print("  - " + f)
        for f in missed:
            print("  - NOT CAUGHT: " + f)
        return 1
    print("PASS selftest_touching_code_cost_rule: %d pins over %d files; every mutant caught" % (
        pins, len(set(PRESENT) | set(ABSENT))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
