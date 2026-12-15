#!/usr/bin/env python3
"""Offline regression for the art work classification and its admission routes."""
import contextlib
import json
from io import StringIO
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import codex_lane as CL
import control
import detached_helper as DH
import list_dispatch as LD
import list_effect as LE
import list_home as LH
import model
import probe_result as PR
import start_check as SC
import work_bundle as WB
import work_router as WR
import whole_jobs as WJ
from selftest_list_dispatch import CFG, _game_world, _dec, run

GRAVSHIP = "GRAVSHIP_FACING_GAPS_REDRAW_BORROWED_SIDES"
WINCH = "RIMMANDRAKE_FINISH_SALVAGE_WINCH_ART_AND_KEELHOIST_PAIR_STILL_A_CAPSTAN"
SUMP = "SUMP_MECHANICS_1"
ART_WORD = "SUMP_WIRE_ART_AND_KEELHOIST"
SWEETLINE = "SWEETLINE_CANOPY_REDRAW_TRUNKS_THAT_EARN_IT"
HELD_WORK = "SWEETLINE_FIX_SCRATCHING_JOB"
NOW = 1796198160
FILED = "2026-11-21T00:00:00Z"
WINCH_PATH = "src/RimMandrake/TheSump/Defs/ThingDefs_Buildings/RM_SalvageWinch.xml"
GRAVSHIP_PATH = "src/RimMandrake/GelatinousSlime/Defs/ThingDefs_Buildings/SlimeArchiveVat.xml"
SWEETLINE_PATH = "src/RimMandrake/LeaningScrub/Defs/ThingDefs_Plants/RM_SweetlineTree.xml"
SWEETLINE_TITLE = ("Paint real trunk + canopy art for RM_SweetlineTree (14 letters): today's pools are script-derived "
                  "stand-ins (canopy_art.py: geometric crown-base cut, bole fades upward; canopy = whole picture at "
                  "32 px/cell). Judge via art pipeline, install via art ledger; keep letters A-N aligned")
PAUSE = {"on": True, "reason": "one advancing mod", "advancing_mods": ["FlowWorks"]}
TICKETS = {
    GRAVSHIP: ("game:ship", "Rotatable Graphic_Multi buildings miss a facing: RM_ArchiveVat", "cmd:false", FILED),
    WINCH: (None, "The salvage winch still borrows the capstan turret base sprite", "cmd:false", FILED),
    SUMP: ("mod:Ignition", "Build and prove the Sump mechanics", "cmd:false", FILED),
    ART_WORD: ("game:ship", "Art and KeelHoist mechanics", "cmd:false", FILED),
}


def _kind_bundle_members(facts, iid):
    """Members of the launched kind bundle that holds iid, with the lane's slots free so only pause and hold can refuse.
    Art bundles by kind since fd985eee23, not by onboard home."""
    rows, launches = LD.decide(dict(CFG, max_live=99), {}, dict(facts, runs={}), NOW)[:2]
    for row in rows:
        if row["item"] in launches and iid in ((row.get("bundle") or {}).get("members") or ()):
            return set(row["bundle"]["members"]), row
    return set(), [r for r in rows if r["item"] == iid]


def mark(iid, home):
    return dict(id=iid, event="home", home=home, group="art", flag="LOOKS CURRENT",
                seat="BENCH", ts=FILED)


@contextlib.contextmanager
def hand_reading(sweetline_effect=None):
    tickets = dict(TICKETS, **{
        SWEETLINE: ("mod:LeaningScrub", SWEETLINE_TITLE, sweetline_effect, FILED),
        HELD_WORK: ("pipeline:repair", f"Fix scratching behavior in {SWEETLINE_PATH}", "cmd:false", FILED),
    })
    events = [dict(id=iid, event="file", kind="bug", title=title, effect=effect,
                   needs="offline", seat="BENCH", ts=ts, **{"for": "BENCH"})
              for iid, (_home, title, effect, ts) in tickets.items()]
    events += [mark(GRAVSHIP, "game:ship"), mark(WINCH, "unplaced"),
               mark(SWEETLINE, "mod:LeaningScrub"), dict(mark(HELD_WORK, "pipeline:repair"), group="repair"),
               dict(mark(SUMP, "mod:Ignition"), group="by-rule-name"),
               dict(mark(ART_WORD, "game:ship"), group="ship")]
    world = model.replay(events)
    with tempfile.TemporaryDirectory() as tmp, contextlib.ExitStack() as stack:
        root = Path(tmp)
        (root / (WINCH + ".md")).write_text(
            f"Draw the sprite for {WINCH_PATH}. Judge it with design/RimMandrake/art_judge_brief.md.",
            encoding="utf-8")
        (root / (GRAVSHIP + ".md")).write_text(f"Draw a facing and wire it into the def at {GRAVSHIP_PATH}.", encoding="utf-8")
        (root / (SWEETLINE + ".md")).write_text(f"Install through the art ledger and wire {SWEETLINE_PATH}.", encoding="utf-8")
        holds = root / "mod_owner_hold.json"
        holds.write_text(json.dumps({"holds": [
            {"mod": mod, "date": "2026-11-16", "said": "Hold this mod"}
            for mod in ("GelatinousSlime", "LeaningScrub")]}), encoding="utf-8")
        stack.enter_context(patch.dict(os.environ, RM_CONTROL_DB=str(root / "control.db"), RM_OWNER_HOLD_FILE=str(holds)))
        control.init()
        for guard in (
            patch.object(SC, "read_items", return_value=world.items),
            patch.object(model, "ITEMS", str(root)),
            patch.object(model, "read", return_value=events),
            patch.object(LE, "_world", return_value=world),
            patch.object(LD, "_game_pause_setting", return_value=PAUSE),
            patch.object(LD, "_paused", return_value=None),
            patch.object(LD, "load_now", return_value=PR.value(1)),
            patch.object(LD, "_runs_kept", return_value=({}, PR.value(0))),
            patch.object(LD, "readiness_texts", return_value={}),
            patch.object(LD, "host_facts", return_value={}),
            patch.object(LD, "_pool", return_value=None),
            patch.object(WB, "all_bundles", return_value={}),
            patch.object(DH, "item_held", return_value=None),
            patch.object(LD, "sdir", return_value=tmp),
        ):
            stack.enter_context(guard)
        yield world.items


class ArtPassesGamePause(unittest.TestCase):
    def t_art_never_waits_for_the_game_work_pause(self):
        tick, _ = _game_world(PAUSE, extra=TICKETS, extra_events=[mark(GRAVSHIP, "game:ship")])
        decision, why = _dec(tick(), GRAVSHIP)
        self.assertEqual(decision, "would_launch", why)
        old = dict(TICKETS, **{GRAVSHIP: ("game:ship", TICKETS[GRAVSHIP][1], None, FILED)})
        _, gather_old = _game_world(PAUSE, extra=old, extra_events=[mark(GRAVSHIP, "game:ship")])
        members, rows = _kind_bundle_members(gather_old(), GRAVSHIP)
        self.assertIn(GRAVSHIP, members, rows)
        self.assertEqual(WB.onboard_class("art:game:ship", {"game": "off"}), (True, None))
        with patch.object(LD, "_game_pause_setting", side_effect=OSError("settings unreadable")):
            facts = LD.work_of(model.replay([dict(id=GRAVSHIP, event="file", kind="bug", title="Facings",
                                                  seat="BENCH", ts=FILED, **{"for": "BENCH"}), mark(GRAVSHIP, "game:ship")]).items[GRAVSHIP],
                               lambda: self.fail("art does not need a game-pause mod reading"))
            self.assertEqual(LD._game_paused(GRAVSHIP, facts), (None, None))

    def t_art_bundle_keeps_its_homes_host_requirement(self):
        item = SimpleNamespace(id=GRAVSHIP, home={"home": "game:art-canon", "group": "art"})
        system = WB.system_of(item, lambda _: {"mod": None})
        cfg = dict(CFG, hosts={"SteveDesktop": {"max_live": 2, "min_left_pct": 5}},
                   archmagi_only_homes={"game:art-canon": "art tools live on Archmagi"})
        homes = {system: {"members": [GRAVSHIP], "open": 1}}
        rows, launched, _ = run({}, cfg=cfg, onboard={"homes": homes},
                                hosts={"SteveDesktop": {"live": 0, "left": 50.0}})
        self.assertIn(GRAVSHIP, launched, rows)
        self.assertIsNone(rows[GRAVSHIP].get("host"), rows[GRAVSHIP])

    def t_art_send_and_preview_share_admission(self):
        with hand_reading():
            facts = CL.hand_facts(WINCH, NOW)
            self.assertIsNone(WJ.refusal(facts, WINCH, "codex", NOW))
            with patch.object(WR, "ticket_is_published", return_value=True), \
                    patch.object(WJ, "send") as send, contextlib.redirect_stdout(StringIO()) as output:
                self.assertEqual(WR.main(["send", WINCH, "--provider", "codex", "--dry-run"]), 0)
            self.assertEqual(json.loads(output.getvalue())["decision"], "admissible")
            send.assert_not_called()
            with patch.object(CL, "share", return_value=(True, "")), patch.object(CL, "execute") as execute:
                reply = CL.send(WINCH, cfg={}, now=NOW, fx={"codex_advice": lambda: None})
            self.assertEqual(reply["why"], "whole item sent by hand", reply)
            execute.assert_called_once()

    def t_art_of_a_held_mod_can_enter_a_bundle(self):
        with hand_reading():
            facts = LD.gather({}, NOW, run_many=lambda *a, **k: ({}, {}))
            members, rows = _kind_bundle_members(facts, SWEETLINE)
            self.assertIn(SWEETLINE, members, rows)

    def t_art_of_a_held_mod_passes_the_lane_row(self):
        with hand_reading("cmd:false") as items:
            facts = LD.gather({}, NOW, run_many=lambda *a, **k: ({"cmd:false": ("fails", "red")}, {}))
            rows, launches, _ = run(facts["items"], cfg=dict(CFG, max_live=4), systems=facts["systems"])
            self.assertIn(SWEETLINE, launches, rows[SWEETLINE])
            self.assertEqual(rows[HELD_WORK]["decision"], "held", rows[HELD_WORK])
            self.assertIn("HELD BY OWNER: LeaningScrub", rows[HELD_WORK]["why"])
            offers = WR.offer_rows(items, {"items": rows}, {}, {}, NOW, {})
            planned = WR.plan({"offers": offers, "machines": {}, "accounts": {}, "lanes": {}})
            self.assertIn(SWEETLINE, {row["item"] for row in planned})
            self.assertNotIn(HELD_WORK, {row["item"] for row in planned})

    def t_owner_hold_allows_art_install_work(self):
        with hand_reading():
            for iid in (GRAVSHIP, SWEETLINE):
                with self.subTest(iid=iid):
                    facts = CL.hand_facts(iid, NOW)
                    self.assertTrue(LH.is_art_work(facts["items"][iid]))
                    self.assertIsNone(WJ.refusal(facts, iid, "codex", NOW))
            with patch.object(WR, "ticket_is_published", return_value=True), \
                    patch.object(WJ, "send") as send, contextlib.redirect_stdout(StringIO()) as output:
                receipt = WR.main(["send", SWEETLINE, "--provider", "codex", "--dry-run"])
            self.assertEqual(receipt, 0, output.getvalue())
            self.assertEqual(json.loads(output.getvalue())["decision"], "admissible")
            send.assert_not_called()
            with patch.object(CL, "share", return_value=(True, "")), patch.object(CL, "execute") as execute:
                reply = CL.send(SWEETLINE, cfg={}, now=NOW, fx={"codex_advice": lambda: None})
            self.assertEqual(reply["why"], "whole item sent by hand", reply)
            execute.assert_called_once()

    def t_nonart_of_a_held_mod_still_reads_the_hold(self):
        with hand_reading():
            facts = CL.hand_facts(HELD_WORK, NOW)
            reason = WJ.refusal(facts, HELD_WORK, "codex", NOW)
            self.assertIn("HELD BY OWNER: LeaningScrub", reason)
            with patch.object(CL, "execute") as execute:
                reply = CL.send(HELD_WORK, cfg={}, now=NOW)
            self.assertEqual(reply["why"], reason)
            execute.assert_not_called()

    def t_a_mod_pipe_off_still_holds_its_art(self):
        with hand_reading():
            control.switch("mod:LeaningScrub", True, "Stop the mod by pipe", now=NOW, until=NOW + 3650 * 86400)
            control.switch("mod:LeaningScrub", True, "Hold this mod", layer="owner", said="Hold this mod", now=NOW)
            facts = CL.hand_facts(SWEETLINE, NOW)
            reason = WJ.refusal(facts, SWEETLINE, "codex", NOW)
            self.assertIn("Stop the mod by pipe", reason)

    def t_game_mechanics_and_a_title_that_says_art_still_wait(self):
        with hand_reading():
            for iid in (SUMP, ART_WORD):
                with self.subTest(iid=iid):
                    facts = CL.hand_facts(iid, NOW)
                    off = facts["items"][iid]["off"]
                    # it waits: on the game work pause, or on the one-mod rule that control reads first (a mod's ticket
                    # whose mod is not on the store's advancing list; design/specs/2026-12-02-noon-holds-off/boundary.md)
                    self.assertTrue(off.startswith((LD.GAME_PAUSE_PREFIX, "NOT ADVANCING:")), facts)
                    lift = "pause game off" if off.startswith(LD.GAME_PAUSE_PREFIX) else "pipe set mod_pipeline.advancing"
                    self.assertIn(lift, WJ.refusal(facts, iid, "codex", NOW))
            self.assertFalse(LH.is_art_work({"home": "game:ship", "group": "ship", "title": "Art"}))


if __name__ == "__main__":
    loader = unittest.TestLoader()
    loader.testMethodPrefix = "t_"
    unittest.main(testLoader=loader)
