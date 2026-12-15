#!/usr/bin/env python3
"""Offline regression for design/specs/2026-12-10-delta-rerun-cause/boundary.md. No game access."""
import io
import json
import os
import tempfile
import unittest
import traceback
from contextlib import redirect_stdout
from unittest.mock import patch

import build_match as B
import maturation as M
import rerun_relation as R


ASSERT = unittest.TestCase()

def row():
    return dict(mod_hash="old", mod_sha="old", game_build="1.7", active_mods=["core"], tier="small")

def t_missing_walk_defers_untouched_rows():
    tests = [(t, {}) for t in ("changed", "kept", "unknown", "new", "unread")]
    last = {t: row() for t, _ in tests if t != "new"}
    relation = {"rows": {"changed": {"state": "touched", "why": "member changed"},
                         "kept": {"state": "untouched"},
                         "unread": {"state": "unreadable", "why": "declaration missing"}}}
    res = B.compare(tests, last, {"why": ["no walk savegame"]}, lambda _: (None, "unused"), relation)
    ASSERT.assertEqual(set(res["rerun"]), {"changed", "new", "unread"})
    ASSERT.assertEqual(set(res["waiting"]), {"kept", "unknown"})
    ASSERT.assertEqual(res["count"], 0)
    # The advance gate also needs the unread-walk fact now that waiting is separate from reruns.
    import selftest_wrong_check_fixed_in_sitting as fixture
    root = fixture.visit("delta_unread_walk", [])
    waiting = dict(res, rerun=[])
    reading = dict(state="not_met", why=["walk missing"], build_match=waiting)
    with patch.object(M, "read_ingame_exit", return_value=reading):
        gate = M.evaluate(root, fixture.MOD, "pre_human", steward="the rows were read")
    ASSERT.assertTrue(any(r["clause"] == "build_match" for r in gate["verdict"]["refusals"]), gate["verdict"]["passed"])
    ASSERT.assertTrue(res["walk_why"])
    ASSERT.assertTrue(all(not r["counts"] for r in res["rows"].values()))
    # The actual command must not print waiting rows as RERUN or pass an unreadable walk.
    with tempfile.TemporaryDirectory() as root, patch.object(B, "check_visit", return_value=res):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = B.main(["check", "--root", root, "--mod", "Mod"])
    ASSERT.assertEqual(rc, 1)
    names = {line.split()[1].rstrip(":") for line in out.getvalue().splitlines() if line.startswith("RERUN ")}
    ASSERT.assertEqual(names, {"changed", "new", "unread"})
    ASSERT.assertIn("WAIT  read the walk build", out.getvalue())
    only_wait = B.compare([("kept", {})], last, {"why": ["missing save"]}, lambda _: (None, ""), relation)
    with tempfile.TemporaryDirectory() as root, patch.object(B, "check_visit", return_value=only_wait):
        with redirect_stdout(io.StringIO()):
            ASSERT.assertEqual(B.main(["check", "--root", root, "--mod", "Mod"]), 1)
    # A missing relation waits for a reading rather than silently starting a full pass.
    no_rel = B.compare([("kept", {}), ("new", {})], {"kept": row()},
                       {"why": ["no walk savegame"]}, lambda _: (None, "unused"), None)
    ASSERT.assertEqual(no_rel["rerun"], ["new"])
    ASSERT.assertEqual(no_rel["waiting"], ["kept"])
    ASSERT.assertEqual(no_rel["count"], 0)

def t_readable_walk_still_checks_build_and_list():
    r = row()
    walk = dict(mod_hash="new", game_build="1.7", active_mods=["core"], why=[])
    rel = {"rows": {"kept": {"state": "untouched", "old": "old"}}}
    tiers = lambda _: (["core"], "")
    ASSERT.assertEqual(B.compare([("kept", {})], {"kept": r}, walk, tiers, rel)["count"], 1)
    for change in ({"game_build": "1.6"}, {"active_mods": ["other"]}):
        with patch.object(B, "other_tier_match", return_value=(None, "")):
            got = B.compare([("kept", {})], {"kept": dict(r, **change)}, walk, tiers, rel)
        ASSERT.assertEqual(got["rerun"], ["kept"])
        ASSERT.assertEqual(got["count"], 0)

def t_sitting_brief_uses_source_relation():
    with tempfile.TemporaryDirectory() as root:
        os.makedirs(os.path.join(root, "design", "concepts", "Mod"))
        brief = M.ingame_brief_text(root, "Mod")[0]
    # Commands after a fix are distinct from the walk match at the exit.
    first = brief.split("If you change the mod in the sitting,", 1)[1].split("Run each", 1)[0]
    fix = brief.split("**Mod wrong, and you can fix it**", 1)[1].split("**Mod wrong, and you cannot", 1)[0]
    ASSERT.assertIn("rerun_relation.py --mod Mod", first)
    ASSERT.assertIn("rerun_relation.py --mod Mod", fix)
    ASSERT.assertNotIn("build_match.py check", first + fix)
    ASSERT.assertIn("existing selectors", first)
    ASSERT.assertIn("does not owe unrelated one-off checks", first)
    ASSERT.assertIn("build_match.py check --mod Mod", brief)
    # Shared duties are rendered later in the same brief. They must not send a
    # repair or a concurrently supplied row back through the walk exit reader.
    duties = brief.split("**What you find, you fix in this sitting:", 1)[1].split(
        "## The fresh judge beside the game", 1)[0]
    ASSERT.assertNotIn("build_match.py check", duties)
    ASSERT.assertIn("rerun_relation.py --mod <Mod>", duties)
    ASSERT.assertEqual(duties.count("rerun_relation.py --mod <Mod>"), 2)

def check_poll_relation(table_rev, touched, waiting):
    new = "faba43d998"
    table = R.Git(B.REPO).show(table_rev, "design/concepts/GimmeSomeSlack/version/test_table.json")
    ASSERT.assertIsNotNone(table, table_rev)
    tests = M.ingame_tests(json.loads(table))
    last = {t: dict(row(), mod_sha=new + "~1") for t, _ in tests}
    rel = R.relate(B.REPO, "GimmeSomeSlack", dict(tests), last, new=new)
    ASSERT.assertEqual((len(rel["touched"]), len(rel["untouched"])), (touched, waiting))
    res = B.compare(tests, last, {"why": ["the walk savegame (none named) is not on disk"]},
                    lambda _: (None, "unused"), rel)
    ASSERT.assertEqual(set(res["rerun"]), set(rel["touched"]))
    ASSERT.assertEqual(len(res["waiting"]), waiting)
    ASSERT.assertEqual(res["count"], 0)


def t_gss_poll_fix_reruns_only_related_checks():
    check_poll_relation("faba43d998", 159, 75)


def test_later_standing_commands():
    # Six more commands differ from the original run when using the standing table.
    check_poll_relation("46859c0ec9", 165, 69)


def main():
    tests = (t_missing_walk_defers_untouched_rows, t_readable_walk_still_checks_build_and_list,
             t_sitting_brief_uses_source_relation, t_gss_poll_fix_reruns_only_related_checks,
             test_later_standing_commands)
    bad = 0
    for test in tests:
        try:
            test()
            print("PASS " + test.__name__)
        except Exception:
            bad += 1
            print("FAIL " + test.__name__)
            traceback.print_exc()
    return int(bool(bad))


if __name__ == "__main__":
    raise SystemExit(main())
