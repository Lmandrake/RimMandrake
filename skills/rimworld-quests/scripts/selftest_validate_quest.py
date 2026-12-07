#!/usr/bin/env python3
"""Offline selftest of validate_quest.py (firing routes and CLI --dir / parse-error handling). Needs no game."""
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import validate_quest as v  # noqa: E402

SCRIPT = HERE / "validate_quest.py"

BODY = ("<questNameRules><rulesStrings><li>questName->a</li></rulesStrings></questNameRules>"
        "<questDescriptionRules><rulesStrings><li>questDescription->b</li></rulesStrings></questDescriptionRules>"
        '<root Class="QuestNode_Sequence"><nodes><li Class="QuestNode_End" /></nodes></root>')
GIVER = ("<givenBy><li>Traders</li></givenBy><rootSelectionWeight>1</rootSelectionWeight>"
         "<randomlySelectable>false</randomlySelectable><expireDaysRange>1~2</expireDaysRange>")
DECREE = "<decreeSelectionWeight>1</decreeSelectionWeight>"
RATED = "<defaultChallengeRating>1</defaultChallengeRating>"
CASES = [  # name, def fields, codes that must be present, codes that must be absent
    ("giver-only with a star rating is the ConfigError", GIVER + RATED, {"config-challenge"}, {"never-fires"}),
    ("giver with a star rating and isRootSpecial is clean", GIVER + RATED + "<isRootSpecial>true</isRootSpecial>",
     set(), {"config-challenge", "never-fires", "special-only"}),
    ("giver with weight 0 is never picked", "<givenBy><li>Traders</li></givenBy>", {"never-fires"}, set()),
    ("decree with tags fires", RATED + DECREE + "<decreeTags><li>T</li></decreeTags>", set(),
     {"config-challenge", "never-fires"}),
    ("decree without tags is never picked", RATED + DECREE, {"never-fires"}, {"config-challenge"}),
    ("isRootSpecial alone is noted", "<isRootSpecial>true</isRootSpecial>", {"special-only"}, {"never-fires"}),
    ("no route at all", "", {"never-fires"}, set()),
    ("random pool with a star rating is clean", RATED + "<rootSelectionWeight>1</rootSelectionWeight>"
     "<expireDaysRange>1~2</expireDaysRange>", set(), {"config-challenge", "never-fires", "special-only"}),
]


def run_cli(args, empty_game: Path):
    env = dict(os.environ, XDG_CACHE_HOME=str(empty_game.parent / "cache"))
    r = subprocess.run([sys.executable, str(SCRIPT), "--game", str(empty_game)] + args, env=env,
                       capture_output=True, text=True, timeout=60)
    return r.returncode, r.stdout + r.stderr


def main():
    bad = 0
    total = len(CASES)
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        src = tmp / "Defs" / "q.xml"
        src.parent.mkdir()
        src.write_text("<Defs/>")
        for name, fields, want, absent in CASES:
            el = ET.fromstring("<QuestScriptDef><defName>T</defName>%s%s</QuestScriptDef>" % (fields, BODY))
            rep = v.Report()
            v.check_def("T", el, {"nodes": []}, rep, src)
            got = {i[2] for i in rep.items}
            if want - got or absent & got:
                bad += 1
                print("FAIL %s: missing %s, unwanted %s" % (name, want - got, absent & got))

        empty_game = tmp / "no_game"

        # CLI --dir must report unparseable XML as ERROR (exit 1), never silently exit 0
        dir_bad = tmp / "dir_bad"
        dir_bad.mkdir()
        (dir_bad / "broken.xml").write_text("<Defs><QuestScriptDef><defName>B</defName><unclosed></Defs>")
        rc, out = run_cli(["--dir", str(dir_bad)], empty_game)
        total += 1
        if rc != 1 or "[unparseable]" not in out:
            bad += 1
            print("FAIL --dir with unparseable XML: rc=%s out=%r" % (rc, out.strip()))

        # CLI --dir with a valid non-quest XML alongside a valid quest XML exits 0 with no [no-quest]
        dir_mix = tmp / "dir_mix"
        dir_mix.mkdir()
        (dir_mix / "other.xml").write_text("<Defs><HistoryEventDef><defName>H</defName></HistoryEventDef></Defs>")
        (dir_mix / "ok.xml").write_text(
            "<Defs><QuestScriptDef><defName>Q</defName><rootSelectionWeight>1</rootSelectionWeight>"
            "<expireDaysRange>1~2</expireDaysRange>%s</QuestScriptDef></Defs>" % BODY
        )
        rc, out = run_cli(["--dir", str(dir_mix)], empty_game)
        total += 1
        if rc != 0 or "[no-quest]" in out or "[unparseable]" in out or "1 QuestScriptDef(s)" not in out:
            bad += 1
            print("FAIL --dir with valid non-quest XML: rc=%s out=%r" % (rc, out.strip()))

        # Direct path to a valid non-quest XML still warns [no-quest] (exit 0)
        rc, out = run_cli([str(dir_mix / "other.xml")], empty_game)
        total += 1
        if rc != 0 or "[no-quest]" not in out:
            bad += 1
            print("FAIL direct non-quest XML warns [no-quest]: rc=%s out=%r" % (rc, out.strip()))

        # Direct path to a missing XML reports ERROR [unparseable] cleanly (exit 1, no traceback)
        rc, out = run_cli([str(tmp / "missing.xml")], empty_game)
        total += 1
        if rc != 1 or "[unparseable]" not in out or "Traceback" in out:
            bad += 1
            print("FAIL missing direct XML path: rc=%s out=%r" % (rc, out.strip()))

        # The node index reads Assembly-CSharp.dll where each RimWorld build keeps it: 1.6 under
        # RimWorldWin64_Data/Managed, 1.7 (Waylith) in the install root (Steam install, 1.7.5028, 2026-12-07).
        # A 1.7 install must not leave node names unchecked, and an install that moves from 1.6 to 1.7 in place
        # must not keep the 1.6 node list from the cache.
        def fake_asm(path: Path, nodes):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"\0".join(n.encode() for n in nodes) + b"\0")

        node_def = ("<Defs><QuestScriptDef><defName>N</defName>"
                    '<root Class="QuestNode_Sequence"><nodes><li Class="%s" /><li Class="QuestNode_End" />'
                    "</nodes></root></QuestScriptDef></Defs>")
        bogus = tmp / "bogus.xml"
        bogus.write_text(node_def % "QuestNode_Bogusxyz")
        game17 = tmp / "game17"
        fake_asm(game17 / "Assembly-CSharp.dll", ["QuestNode_Sequence", "QuestNode_End"])
        rc, out = run_cli([str(bogus)], game17)
        total += 1
        if rc != 1 or "[unknown-node]" not in out:
            bad += 1
            print("FAIL 1.7 layout (DLL in the install root) checks node names: rc=%s out=%r" % (rc, out.strip()))

        inherited = tmp / "inherited.xml"
        inherited.write_text(
            '<Defs><QuestScriptDef Name="Base" Abstract="True">'
            '<root Class="QuestNode_Sequence"><nodes><li Class="QuestNode_End" /></nodes></root>'
            '</QuestScriptDef><QuestScriptDef ParentName="Base"><defName>Child</defName>'
            '<root Class="QuestNode_Bogusxyz"><nodes><li Class="QuestNode_End" /></nodes></root>'
            '</QuestScriptDef></Defs>'
        )
        rc, out = run_cli([str(inherited)], game17)
        total += 1
        if rc != 1 or "Child  [unknown-node]" not in out or "QuestNode_Bogusxyz" not in out:
            bad += 1
            print("FAIL inherited root checks the child's Class: rc=%s out=%r" % (rc, out.strip()))

        moved = tmp / "moved_game"
        fake_asm(moved / "RimWorldWin64_Data" / "Managed" / "Assembly-CSharp.dll", ["QuestNode_Sequence", "QuestNode_End"])
        rc, out = run_cli([str(bogus)], moved)            # fills the cache with the 1.6 node list
        newer = tmp / "newer.xml"
        newer.write_text(node_def % "QuestNode_OnlyInNewBuild")
        (moved / "RimWorldWin64_Data" / "Managed" / "Assembly-CSharp.dll").unlink()
        fake_asm(moved / "Assembly-CSharp.dll", ["QuestNode_Sequence", "QuestNode_End", "QuestNode_OnlyInNewBuild"])
        rc2, out2 = run_cli([str(newer)], moved)
        total += 1
        if rc != 1 or rc2 != 0 or "[unknown-node]" in out2:
            bad += 1
            print("FAIL an install moved 1.6 -> 1.7 in place re-reads its node list: rc=%s/%s out=%r"
                  % (rc, rc2, out2.strip()))

        updated = tmp / "updated_game"
        dll = updated / "Assembly-CSharp.dll"
        fake_asm(dll, ["QuestNode_Sequence", "QuestNode_End"])
        rc, out = run_cli([str(newer)], updated)
        fake_asm(dll, ["QuestNode_Sequence", "QuestNode_End", "QuestNode_OnlyInNewBuild"])
        rc2, out2 = run_cli([str(newer)], updated)
        total += 1
        if rc != 1 or "[unknown-node]" not in out or rc2 != 0 or "[unknown-node]" in out2:
            bad += 1
            print("FAIL updating the DLL at the same path re-reads its node list: rc=%s/%s out=%r"
                  % (rc, rc2, out2.strip()))

    print("%s: %d cases, %d failed" % ("FAIL" if bad else "PASS", total, bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
