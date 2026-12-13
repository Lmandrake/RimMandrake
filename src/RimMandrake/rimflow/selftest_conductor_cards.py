#!/usr/bin/env python3
"""selftest_conductor_cards.py - the Conductor's identity is short and its cards exist (item
RIMMANDRAKE_REWRITE_CONDUCTOR_IDENTITY_AND_SPLIT_ROLE_FILE_INTO_CARDS, steps 1 and 2 of the Conductor rebuild).

The harm it guards: a fresh Conductor window reads its identity at every wake (the SessionStart hook injects
infrastructure/agents/CONDUCTOR.md). A long identity, or a role file read whole, fills the window before its first
reply (the review of 2026-12-04 measured 65,681 characters of role file read by 64 of 64 windows). An identity that
names a card or a command that does not exist sends the window to a dead end.

Covered, on files only (nothing launched, nothing written):
  identity   CONDUCTOR.md is under 4,000 characters
  cards      each card in roles/conductor_cards/ is under 5,000 characters
  named      each card that the identity names exists, and each card on disk is named (no orphan card)
  index      roles/conductor.md is under 6,000 characters and names each card
  commands   each command that the identity or a card names (a `python3 <path>`, a `./<tool>`, a `rimflow` verb)
             resolves to a file in the repo
  quick      the headless quick check's instructions are the scheduled-check card (the schedule fixture)
  probes     each check goes red on a planted fault (a long text, a missing card, a dead command)
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
IDENTITY = os.path.join(ROOT, "infrastructure", "agents", "CONDUCTOR.md")
ROLES = os.path.join(HERE, "roles")
INDEX = os.path.join(ROLES, "conductor.md")
CARDS = os.path.join(ROLES, "conductor_cards")
CARD_DIR_REL = "src/RimMandrake/rimflow/roles/conductor_cards/"
QUICK_CARD = CARD_DIR_REL + "scheduled_check.md"
# A test reads the frozen settings fixture, never the live schedule (selftest_tests_read_no_live_settings.py); the
# fixture carries the same Conductor row.
SCHEDULES = (os.path.join(HERE, "fixtures", "settings", "rimflow", "dispatcher_schedule.json"),)
IDENTITY_MAX = 4000
# A card's limit stands 1000 characters above the size the cards are written to (4000). The danger is growth
# without bound, not one more rule line: with the limit at the writing size, each line added to a full card made
# the tip check red and cost a rescue run (red at least 8 times from 2026-12-05 to 2026-12-11, ticket
# RIMMANDRAKE_FIX_TIP_CHECK_RED_691F2E98). The identity keeps 4000: every window reads it at every wake.
CARD_MAX = 5000
# The danger a card's size limit guards: a card that the window reads at each use grows without bound and fills the
# window's context (the Conductor window met its 400,000-token limit several times on 2026-12-11). The Troubleshooter
# card is the standing role's whole definition and is read once in each new window, so its limit is higher: the user
# ordered it written in clear language for future agents (2026-12-11), and 4000 characters held only cut-down rules.
# 24000 since 2026-12-12: the user ordered the card to grow from each day's experience ("make them to the definition
# file, so that you inherit them from now on"), and 12000 was the writing size, the same fault as the comment above
# names. Read once in a window, 24000 characters are about 6,000 tokens of the window's 400,000.
CARD_MAX_BY = {"troubleshooter.md": 24000}
INDEX_MAX = 6000
FAILS = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        FAILS.append(what)


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


CARD_LINE = re.compile(r"^- `([a-z_]+\.md)`", re.M)


def named_cards(text):
    """-> the card file names that a `## Cards` section lists, one `- `name.md`: ...` line each."""
    m = re.search(r"^## Cards\b.*?$(.*?)(?=^## |\Z)", text, re.S | re.M)
    return CARD_LINE.findall(m.group(1)) if m else []


SPAN = re.compile(r"`([^`]+)`")          # a span may wrap onto the next line of a list item
FENCE = re.compile(r"^\s*```.*?^\s*```", re.S | re.M)
TOOL = re.compile(r"^\./([^\s|&;()<>]+)")
PY = re.compile(r"^python3\s+(\S+\.py)\b")


def commands(text):
    """-> [(span, repo path it needs)] for each backticked command: `python3 <path>.py ...`, `./<tool> ...` and
    `rimflow <verb> ...` (the rimflow wrapper is src/RimMandrake/rimflow/cli.py)."""
    out = []
    for span in SPAN.findall(FENCE.sub("", text)):
        if "\n\n" in span:
            continue                     # an unpaired backtick: not a span
        s = " ".join(span.split())
        m = PY.match(s)
        if m:
            out.append((s, m.group(1)))
            continue
        m = TOOL.match(s)
        if m:
            out.append((s, m.group(1)))
            continue
        if s.startswith("rimflow "):
            out.append((s, "src/RimMandrake/rimflow/cli.py"))
    return out


def dead_commands(text, root=ROOT):
    return [(s, p) for s, p in commands(text) if not os.path.isfile(os.path.join(root, p))]


def card_files():
    if not os.path.isdir(CARDS):
        return []
    return sorted(f for f in os.listdir(CARDS) if f.endswith(".md"))


def test_sizes():
    ident = read(IDENTITY)
    check(len(ident) < IDENTITY_MAX, "CONDUCTOR.md is under %d characters (%d)" % (IDENTITY_MAX, len(ident)))
    files = card_files()
    check(len(files) >= 10, "the cards folder holds the ten cards (%d found in %s)" % (len(files), CARD_DIR_REL))
    for f in files:
        n = len(read(os.path.join(CARDS, f)))
        most = CARD_MAX_BY.get(f, CARD_MAX)
        check(n < most, "card %s is under %d characters (%d)" % (f, most, n))
    idx = read(INDEX)
    check(len(idx) < INDEX_MAX, "roles/conductor.md is under %d characters (%d)" % (INDEX_MAX, len(idx)))


def test_named():
    ident = read(IDENTITY)
    names = named_cards(ident)
    check(len(names) >= 10, "the identity lists the cards (%d)" % len(names))
    check(CARD_DIR_REL in ident, "the identity names the cards folder")
    on_disk = set(card_files())
    for n in names:
        check(n in on_disk, "card %s that the identity names exists" % n)
    check(not on_disk - set(names), "each card on disk is named in the identity (orphans: %s)"
          % sorted(on_disk - set(names)))
    idx = read(INDEX)
    for n in sorted(on_disk):
        check(n in idx, "roles/conductor.md names card %s" % n)


def test_commands():
    texts = [("CONDUCTOR.md", read(IDENTITY)), ("roles/conductor.md", read(INDEX))]
    texts += [("card " + f, read(os.path.join(CARDS, f))) for f in card_files()]
    seen = 0
    for label, t in texts:
        seen += len(commands(t))
        dead = dead_commands(t)
        check(not dead, "%s: each command resolves to a file (dead: %s)" % (label, dead[:4]))
    check(seen >= 10, "sanity: the census sees the commands (%d)" % seen)
    check(commands(read(IDENTITY)), "sanity: the identity names at least one command")


def test_quick():
    for p in SCHEDULES:
        sch = json.loads(read(p))
        role = [r for r in sch.get("roles") or [] if r.get("name") == "Conductor"]
        check(role and role[0].get("instructions") == QUICK_CARD,
              "%s: the Conductor's quick check reads the scheduled-check card" % os.path.relpath(p, ROOT))
    check(os.path.isfile(os.path.join(ROOT, QUICK_CARD)), "the scheduled-check card exists")


def test_probes():
    # each check goes red on a planted fault, and passes the good shape
    check(named_cards("## Cards\n- `a.md`: x\n- `b.md`: y\n## Next\n- `c.md`: z\n") == ["a.md", "b.md"],
          "probe: the card list is read from its own section only")
    check(named_cards("no section here\n- `a.md`: x\n") == [], "probe: no Cards section reads no card")
    check(dead_commands("run `python3 src/RimMandrake/rimflow/nope_gone.py x`") ==
          [("python3 src/RimMandrake/rimflow/nope_gone.py x", "src/RimMandrake/rimflow/nope_gone.py")],
          "probe: a dead python3 command is caught")
    check(dead_commands("run `./nope_gone show`") == [("./nope_gone show", "nope_gone")],
          "probe: a dead ./tool is caught")
    check(dead_commands("run `./pipe.missing show`") == [("./pipe.missing show", "pipe.missing")],
          "probe: a dead ./tool with a live filename prefix is caught")
    check(not dead_commands("run `./pipe show` and `rimflow note X` and `python3 src/RimMandrake/rimflow/cli.py`"),
          "probe: live commands pass")
    check(not commands("`--per-ruling X` and `CLAUDE.md` and `effort-high`"), "probe: a flag or a file name is no command")
    check(dead_commands("- run `python3 src/RimMandrake/Utils/gone_tool.py pin <Mod>\n  --id X`") ==
          [("python3 src/RimMandrake/Utils/gone_tool.py pin <Mod> --id X", "src/RimMandrake/Utils/gone_tool.py")],
          "probe: a span that wraps onto the next line is read whole")
    check(not commands("```\npython3 src/RimMandrake/Utils/gone_tool.py\n```\n"), "probe: a fenced block is no span")


def main():
    for t in (test_sizes, test_named, test_commands, test_quick, test_probes):
        try:
            t()
        except Exception as e:  # noqa: BLE001 - a crash is a failure with its cause
            check(False, "%s crashed: %s: %s" % (t.__name__, type(e).__name__, e))
    if FAILS:
        print("FAIL selftest_conductor_cards: %d failure(s)" % len(FAILS))
        return 1
    print("PASS selftest_conductor_cards")
    return 0


if __name__ == "__main__":
    sys.exit(main())
