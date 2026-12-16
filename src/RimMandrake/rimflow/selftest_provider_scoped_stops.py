#!/usr/bin/env python3
"""Provider stop regressions: isolated stores, real hand facts, no provider starts."""
import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import codex_lane as CL
import control as C
import detached_helper as DH
import list_dispatch as LD
import model
import probe_result as PR
import start_check as SC
import work_bundle as WB

IID = "RIMMANDRAKE_CHECK_PROVIDER_STOP_SCOPE"


class ProviderScopedStops(unittest.TestCase):
    def setUp(self):
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.stack.enter_context(patch.dict(os.environ, RM_CONTROL_DB=str(self.root / "control.db"),
                                           RM_CONTROL_UNSEEDED="1", RM_CONTROL_SNAPSHOT="",
                                           RM_HOST="test", RM_DISPATCHER_STATE=str(self.root / "dispatcher")))
        C.init()
        events = [dict(event="file", id=IID, title="Check pipeline dispatch", kind="task", needs="offline",
                       seat="BENCH", ts="2026-12-14T00:00:00Z", **{"for": "BENCH"}),
                  dict(event="home", id=IID, home="pipeline:dispatch", group="pipeline", seat="BENCH",
                       ts="2026-12-14T00:00:01Z")]
        world = model.replay(events)
        for guard in (
            patch.object(SC, "read_items", return_value=world.items),
            patch.object(model, "ITEMS", str(self.root)),
            patch.object(LD, "_mods", return_value=[]),
            patch.object(LD, "held_work", return_value=None),
            patch.object(LD, "_game_pause_setting", return_value={"on": False}),
            patch.object(LD, "_pause_setting", return_value={"on": False}),
            patch.object(LD, "_paused", return_value=None),
            patch.object(LD, "load_now", return_value=PR.value(0)),
            patch.object(LD, "sdir", return_value=str(self.root)),
            patch.object(WB, "all_bundles", return_value={}),
            patch.object(DH, "item_held", return_value=False),
        ):
            self.stack.enter_context(guard)

    def stop(self, scope, **kwargs):
        return C.switch(scope, True, "hold Claude starts", **kwargs)

    def send(self, provider="codex", model_name=None):
        with patch.object(CL, "share", return_value=(True, "")), patch.object(CL, "execute") as execute:
            reply = CL.send(IID, provider=provider, model=model_name, cfg={},
                            fx={"codex_advice": lambda: None})
        return reply, execute

    def test_a_provider_stop_holds_only_that_provider(self):
        specs = {p: dict(family="detached", provider=p, unit="rm-probe-" + p, item=IID)
                 for p in ("claude", "codex", "gemini")}
        admitted = {p: C.admit(s) for p, s in specs.items()}
        self.stop("family:detached", extra={"provider": "claude"})
        fresh = C.admit(dict(specs["claude"], unit="rm-probe-claude-fresh"))
        self.assertFalse(fresh["ok"], fresh)
        self.assertIn("family:detached", fresh["why"])
        self.assertIn("OFF", C.blocked(specs["claude"]))
        for p in ("codex", "gemini"):
            self.assertIsNone(C.blocked(specs[p]), p)
        with C.read() as conn:
            states = {p: conn.execute("SELECT state FROM runs WHERE id=?", (a["run"],)).fetchone()[0]
                      for p, a in admitted.items()}
        self.assertEqual(states, {"claude": "cancelled", "codex": "admitted", "gemini": "admitted"})
        self.assertIn("OFF", C.blocked(dict(specs["gemini"], model="claude-opus")))
        self.assertIn("OFF", C.blocked({"family": "detached"}))
        self.assertIsNone(C.blocked({"family": "codex_lane"}))
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            rc = C.main(["off", "family:list_dispatch", "--provider", "claude", "--why", "hold starts"])
        self.assertEqual(rc, 0, output.getvalue())
        row = next(r for r in C.switches() if r["scope"] == "family:list_dispatch")
        self.assertEqual(json.loads(row["extra"])["provider"], "claude")
        self.assertIn("provider=claude", C.describe(row))
        with self.assertRaises(C.Refused):
            self.stop("all", extra={"provider": "typo"})
        self.assertFalse(any(r["scope"] == "all" for r in C.switches()))
        C.switch("family:detached", False, "test ends")
        self.stop("family:codex_lane", extra={"provider": "gemini"})
        self.assertIn("OFF", C.blocked({"family": "codex_lane", "model": "gemini-4-neon-high"}))
        self.assertIsNone(C.blocked({"family": "codex_lane", "model": "codex"}))
        self.assertIsNone(C.blocked({"family": "codex_lane", "model": "claude-opus"}))

    def test_a_hand_send_reads_the_actual_provider(self):
        for family in ("list_dispatch", "detached"):
            self.stop("family:" + family, extra={"provider": "claude"})
        for provider, model_name in (("codex", None), ("gemini", "gemini-4-neon-high")):
            with self.subTest(provider=provider):
                reply, execute = self.send(provider, model_name)
                self.assertEqual(reply.get("why"), "whole item sent by hand", reply)
                execute.assert_called_once()
                facts = CL.mod_facts(IID, 1797370000, None, provider=provider, model=model_name)
                self.assertIsNone(facts["items"][IID]["off"])
        reply, execute = self.send("gemini", "claude-opus")
        self.assertEqual(reply["decision"], "refused", reply)
        execute.assert_not_called()

    def test_ordinary_stops_and_owner_holds_still_bind(self):
        for scope, extra, layer in (("family:list_dispatch", None, "control"),
                                    ("item:" + IID, None, "control"),
                                    ("item:" + IID, {"provider": "claude"}, "owner")):
            with self.subTest(scope=scope, layer=layer):
                self.stop(scope, extra=extra, layer=layer, said="hold this work")
                reply, execute = self.send()
                self.assertEqual(reply["decision"], "refused", reply)
                execute.assert_not_called()
                C.switch(scope, False, "test ends", layer=layer, said="release test")
        with patch.object(C, "read", side_effect=C.Unreadable("store unavailable")):
            reply, execute = self.send()
        self.assertEqual(reply["decision"], "refused", reply)
        self.assertIn("could not be read", reply["why"])
        execute.assert_not_called()


def t_a_provider_stop_holds_only_that_provider():
    suite = unittest.TestSuite([ProviderScopedStops("test_a_provider_stop_holds_only_that_provider")])
    assert unittest.TextTestRunner().run(suite).wasSuccessful()


def t_a_hand_send_reads_the_actual_provider():
    suite = unittest.TestSuite([ProviderScopedStops("test_a_hand_send_reads_the_actual_provider")])
    assert unittest.TextTestRunner().run(suite).wasSuccessful()


def t_ordinary_stops_and_owner_holds_still_bind():
    suite = unittest.TestSuite([ProviderScopedStops("test_ordinary_stops_and_owner_holds_still_bind")])
    assert unittest.TextTestRunner().run(suite).wasSuccessful()


def main():
    t_a_provider_stop_holds_only_that_provider()
    t_a_hand_send_reads_the_actual_provider()
    t_ordinary_stops_and_owner_holds_still_bind()


if __name__ == "__main__":
    main()
