#!/usr/bin/env python3
"""selftest: the fresh judge beside the live game is a written step of every role that holds a game with work to judge
(owner, 2026-12-01: "Not only does the instant judge appear without reload, but if he finds something he does not like,
he can then ask questions and deduce a fix and fix it right there. Then a new judge could even be summoned again to
check that it all looks good. That's perfectly valid so long as the new judge doesn't consort with the builder until
after his decision."). Item RIMMANDRAKE_SEAT_FRESH_JUDGE_BESIDE_LIVE_GAME_BUILDER_REACTS_LIVE.

- one source: the marked block in roles/builder.md; maturation.FRESH_JUDGE is read from it, and no other brief source
  carries a pasted copy of its lines.
- the block says the step: no reload, no second staging; the judge gets captures, state reads and the bar, never the
  builder's reasoning, theory or verdict before it decides; a refusing judge may ask, fix and repair in the same game,
  test first; a new fresh judge checks each repair on the same condition; the builder keeps the game and releases it
  when the last judge decided; the stop level; the blind boundaries that stay; the mechanics (Agent tool, rm-judge).
- the briefs that hold a game carry it: the Stage 3 builder (brief_text), the road-back and live fixers
  (maturation_autonomy.fixer_brief), the in-game driver (ingame_brief_text), the fast add (fast_add.render).
- no brief of those roles still says "You start no helpers and no subagents." without the exception; the Sitting's agent
  file (rm-testpilot) has the Agent tool and names the exception.
- the rule's homes: a section in standing_rulings.md with his words and the measure, one section in root CLAUDE.md.
Each check prints what it read.
"""
import glob
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)

import maturation as M  # noqa: E402
import maturation_autonomy as MA  # noqa: E402

BUILDER = os.path.join(HERE, "roles", "builder.md")
fails = []


def check(ok, what):
    print("%s %s" % ("ok  " if ok else "FAIL", what))
    if not ok:
        fails.append(what)


def read(p):
    with open(p, encoding="utf-8") as fh:
        return fh.read()


def flat(t):
    return re.sub(r"\s+", " ", t)


builder = read(BUILDER)
block = getattr(M, "FRESH_JUDGE", "")
check(bool(block) and "**The fresh judge beside the game**" in block,
      "maturation.FRESH_JUDGE exists and is the block (%d chars)" % len(block))
check(bool(block) and block in builder, "roles/builder.md carries the block in place")
reader = getattr(M, "read_fresh_judge", None)
check(callable(reader) and reader() == block, "FRESH_JUDGE is read from builder.md, not written in code")

fb = flat(block)
for words in ("Do not reload the game", "Do not stage the scene again", "a run that did not make the work",
              "the captures, the state reads and the bar", "not your reasoning, your theory or your verdict",
              "before it writes its decision", "test first", "A new fresh judge checks each repair",
              "You keep the game", "when the last judge has decided", "the judge loop repeats via forks",
              "stopping only on a circle", "refuses flaws, not polish",
              "the one blind round of a version (Stages 4 and 5)", "the fresh reader of a code fix", "the examiner",
              "the challenger", "the coverage judge", "A resume never crosses", "rm-judge", "Agent tool"):
    check(words in fb, "the block says %r" % words)
spend = re.findall(r"(?i)\$\d|\busd\b|budget|\bcap\b|\bcaps\b", block)
check(not spend, "the block states no spend, cap or budget (found %d: %s)" % (len(spend), spend))
check("%" not in block, "the block holds no %% sign (it is joined into %%-formatted briefs)")

# the briefs of the roles that hold a game
root = tempfile.mkdtemp(prefix="fresh_judge_st_")
try:
    os.makedirs(os.path.join(root, "design", "concepts", "Mod"))
    text, _ = M.brief_text(root, "Mod")
    check(bool(block) and block in text, "the Stage 3 builder brief carries the block")
    try:
        ig, _ = M.ingame_brief_text(root, "Mod")
    except Exception as e:      # a mod with no records: say what refused, the check then fails
        ig = "COULD NOT RENDER: %r" % (e,)
    check(bool(block) and block in ig, "the in-game driver brief carries the block (%d chars)" % len(ig))
    check("You start no helpers and no subagents." not in ig,
          "the in-game driver brief no longer forbids every subagent")
finally:
    shutil.rmtree(root, ignore_errors=True)
for kind, b in (("road-back fixer, offline", MA.fixer_brief("RIMMANDRAKE_X_Y_Z", "Mod", 5)),
                ("road-back fixer, live", MA.fixer_brief("RIMMANDRAKE_X_Y_Z", "Mod", 5, live=True))):
    check(bool(block) and block in b, "the %s brief carries the block" % kind)

import fast_add as FA  # noqa: E402
ctx = {k: "x" for k in sorted(set(FA.SLOT_RX.findall(read(FA.TEMPLATE))))}
ctx.update(FA.brief_ctx(ROOT, "Mod", {"version": "0.1.0", "stage": "his_walk"},
                        {"id": "RIMMANDRAKE_X_Y_Z", "idea": "i", "said_at": "t", "design": "d", "bar": "b", "test": "t"},
                        "his words", None, "none"))
try:
    fa = FA.render(ctx)
except Exception as e:
    fa = "COULD NOT RENDER: %r" % (e,)
check(bool(block) and block in fa, "the fast add worker brief carries the block")

pilot = read(os.path.join(ROOT, ".claude", "agents", "rm-testpilot.md"))
tools = re.search(r"(?m)^tools:(.*)$", pilot)
check(bool(tools) and re.search(r"\bAgent\b", tools.group(1)), "rm-testpilot has the Agent tool (%s)"
      % (tools.group(1).strip() if tools else "no tools line"))
check(not re.search(r"(?m)^- No subagents\.$", pilot), "rm-testpilot no longer forbids every subagent")
check("fresh judge beside the game" in pilot, "rm-testpilot names the exception")

import brief_new as BN  # noqa: E402
check("fresh judge beside" in BN.LINES.get("no_helper", ""), "the Conductor's no-helper line names the exception")

# one source: every substantial line of the block appears in no other brief source
lines = [x.strip() for x in block.split("\n") if len(x.strip()) >= 50]
srcs = [p for p in (glob.glob(os.path.join(HERE, "*.py")) + glob.glob(os.path.join(HERE, "roles", "*.md"))
                    + glob.glob(os.path.join(ROOT, ".claude", "agents", "*.md")))
        if os.path.abspath(p) not in (os.path.abspath(BUILDER), os.path.abspath(__file__))]
copies = []
for p in srcs:
    t = read(p)
    copies += ["%s: %s" % (os.path.relpath(p, ROOT), x[:50]) for x in lines if x in t]
check(bool(lines) and not copies, "no pasted copy of the block's %d lines in %d other brief sources (%d found%s)"
      % (len(lines), len(srcs), len(copies), (": " + "; ".join(copies[:3])) if copies else ""))

# the rule's homes
sr = read(os.path.join(ROOT, "design", "RimMandrake", "standing_rulings.md"))
m = re.search(r"(?m)^## A fresh judge beside the live game.*?(?=^## )", sr, re.S)
sec = flat(m.group(0)) if m else ""
check(bool(sec), "standing_rulings.md has the section")
check("doesn't consort with the builder until after his decision" in sec, "the section quotes his words")
check("stage_record" in sec and "early_rows.jsonl" in sec, "the section says how to read the measure")
cm = read(os.path.join(ROOT, "CLAUDE.md"))
m = re.search(r"(?m)^## A fresh judge may judge beside the live game.*?(?=^## )", cm, re.S)
check(bool(m) and "standing_rulings.md` §A fresh judge beside the live game" in flat(m.group(0)),
      "root CLAUDE.md has the rule section with its pointer")

if fails:
    print("FAIL selftest_fresh_judge_beside_game: %d" % len(fails))
    sys.exit(1)
print("PASS selftest_fresh_judge_beside_game")
