#!/usr/bin/env python3
"""Offline regression for the art work classification and its admission routes."""
import contextlib
import json
from io import StringIO
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import codex_lane as CL
import control
import detached_helper as DH
import list_dispatch as LD
import list_home as LH
import mod_owner_hold as MOH
import model
import probe_result as PR
import start_check as SC
import work_bundle as WB
import work_router as WR
import whole_jobs as WJ
from selftest_list_dispatch import CFG, _game_world, _dec, _onboard_members, run

GRAVSHIP = "GRAVSHIP_FACING_GAPS_REDRAW_BORROWED_SIDES"
WINCH = "RIMMANDRAKE_FINISH_SALVAGE_WINCH_ART_AND_KEELHOIST_PAIR_STILL_A_CAPSTAN"
SUMP = "SUMP_MECHANICS_1"
ART_WORD = "SUMP_WIRE_ART_AND_KEELHOIST"
NOW = 1796198160
FILED = "2026-11-21T00:00:00Z"
WINCH_PATH = "src/RimMandrake/TheSump/Defs/ThingDefs_Buildings/RM_SalvageWinch.xml"
GRAVSHIP_PATH = "src/RimMandrake/GelatinousSlime/Defs/ThingDefs_Buildings/SlimeArchiveVat.xml"
PAUSE = {"on": True, "reason": "one advancing mod", "advancing_mods": ["FlowWorks"]}
TICKETS = {
    GRAVSHIP: ("game:ship", "Rotatable Graphic_Multi buildings miss a facing: RM_ArchiveVat", "cmd:false", FILED),
    WINCH: (None, "The salvage winch still borrows the capstan turret base sprite", "cmd:false", FILED),
    SUMP: ("mod:Ignition", "Build and prove the Sump mechanics", "cmd:false", FILED),
    ART_WORD: ("game:ship", "Art and KeelHoist mechanics", "cmd:false", FILED),
}


def mark(iid, home):
    return dict(id=iid, event="home", home=home, group="art", flag="LOOKS CURRENT",
                seat="BENCH", ts=FILED)


@contextlib.contextmanager
def hand_reading():
    events = [dict(id=iid, event="file", kind="bug", title=title, effect=effect,
                   needs="offline", seat="BENCH", ts=ts, **{"for": "BENCH"})
              for iid, (_home, title, effect, ts) in TICKETS.items()]
    events += [mark(GRAVSHIP, "game:ship"), mark(WINCH, "unplaced"),
               dict(mark(SUMP, "mod:Ignition"), group="by-rule-name"),
               dict(mark(ART_WORD, "game:ship"), group="ship")]
    items = model.replay(events).items
    with tempfile.TemporaryDirectory() as tmp, contextlib.ExitStack() as stack:
        root = Path(tmp)
        (root / (WINCH + ".md")).write_text(
            f"Draw the sprite for {WINCH_PATH}. Judge it with design/RimMandrake/art_judge_brief.md.",
            encoding="utf-8")
        (root / (GRAVSHIP + ".md")).write_text(f"Draw a facing and wire it into the def at {GRAVSHIP_PATH}.", encoding="utf-8")
        holds = root / "mod_owner_hold.json"
        holds.write_text(json.dumps({"holds": [
            {"mod": "GelatinousSlime", "date": "2026-11-16", "said": "Hold this mod"}]}), encoding="utf-8")
        for guard in (
            patch.object(SC, "read_items", return_value=items),
            patch.object(model, "ITEMS", str(root)),
            patch.object(control, "blocked", return_value=None),
            patch.object(LD, "_game_pause_setting", return_value=PAUSE),
            patch.object(LD, "_paused", return_value=None),
            patch.object(LD, "load_now", return_value=PR.value(1)),
            patch.object(MOH, "load", lambda path=None: MOH.load_file(holds)),
            patch.object(WB, "all_bundles", return_value={}),
            patch.object(DH, "item_held", return_value=None),
            patch.object(LD, "sdir", return_value=tmp),
        ):
            stack.enter_context(guard)
        yield


class ArtPassesGamePause(unittest.TestCase):
    def t_art_never_waits_for_the_game_work_pause(self):
        tick, _ = _game_world(PAUSE, extra=TICKETS, extra_events=[mark(GRAVSHIP, "game:ship")])
        decision, why = _dec(tick(), GRAVSHIP)
        self.assertEqual(decision, "would_launch", why)
        old = dict(TICKETS, **{GRAVSHIP: ("game:ship", TICKETS[GRAVSHIP][1], None, FILED)})
        _, gather_old = _game_world(PAUSE, extra=old, extra_events=[mark(GRAVSHIP, "game:ship")])
        members, left = _onboard_members(gather_old(), "art:game:ship")
        self.assertIn(GRAVSHIP, members, left)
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

    def t_owner_hold_still_binds_art_install_work(self):
        with hand_reading():
            facts = CL.hand_facts(GRAVSHIP, NOW)
            reason = WJ.refusal(facts, GRAVSHIP, "codex", NOW)
            self.assertIn("HELD BY OWNER", reason)
            self.assertIn("GelatinousSlime", reason)
            self.assertIn("lift", reason)
            self.assertIsNone(facts["items"][GRAVSHIP]["off"])
            with patch.object(CL, "execute") as execute:
                reply = CL.send(GRAVSHIP, cfg={}, now=NOW)
            self.assertEqual(reply["why"], reason)
            execute.assert_not_called()

    def t_game_mechanics_and_a_title_that_says_art_still_wait(self):
        with hand_reading():
            for iid in (SUMP, ART_WORD):
                with self.subTest(iid=iid):
                    facts = CL.hand_facts(iid, NOW)
                    self.assertTrue(facts["items"][iid]["off"].startswith(LD.GAME_PAUSE_PREFIX), facts)
                    self.assertIn("pause game off", WJ.refusal(facts, iid, "codex", NOW))
            self.assertFalse(LH.is_art_work({"home": "game:ship", "group": "ship", "title": "Art"}))


if __name__ == "__main__":
    loader = unittest.TestLoader()
    loader.testMethodPrefix = "t_"
    unittest.main(testLoader=loader)
