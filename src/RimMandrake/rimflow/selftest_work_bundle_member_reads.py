#!/usr/bin/env python3
"""A road-back member selection prepares the ledger view once and keeps its membership.

Offline fixture only: no ledger, store, game, subprocess or launched worker is used.
"""
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import work_bundle as W


class MemberReads(unittest.TestCase):
    def members(self, dictionaries=False):
        def item(iid, **kw):
            values = dict.fromkeys(W.ITEM_FIELDS)
            values.update(id=iid, state="proposed", blocked=False, effect="cmd:check", kind="bug")
            values.update(kw)
            return values if dictionaries else types.SimpleNamespace(**values)
        items = {"READY_%03d" % n: item("READY_%03d" % n) for n in range(80)}
        items.update({"OTHER_%03d" % n: item("OTHER_%03d" % n) for n in range(400)})
        items.update({"LEASED": item("LEASED"), "REFUSED": item("REFUSED"),
                      "BLOCKED": item("BLOCKED", blocked=True, blocked_reason="fresh block"),
                      "STALE": item("STALE", blocked=True, blocked_reason="old block", effect=None),
                      "STALE_CHECKED": item("STALE_CHECKED", blocked=True, blocked_reason="old block"),
                      "WAITING": item("WAITING", wait_until=2000),
                      "OWED": item("OWED", kind="owed"), "EXCLUDED": item("EXCLUDED"),
                      "DONE": item("DONE", state="done")})
        def ident(it):
            return it["id"] if isinstance(it, dict) else it.id
        def reading(it):
            return {"mod": "Other" if ident(it).startswith("OTHER_") else "Foo"}
        def stale(it):
            return "idle block with no end" if ident(it) in ("STALE", "STALE_CHECKED") else None
        expected = ["READY_%03d" % n for n in range(80)]
        # Test the existing old-ticket behavior without replacing the actual readiness rule.
        with patch.object(W, "is_old", lambda it: ident(it) == "STALE"):
            with patch.object(W, "_item_view", wraps=W._item_view) as view:
                got = W.mod_members("Foo", {"EXCLUDED"}, 1000, items=dict(reversed(list(items.items()))),
                                    reading=reading, prose_of=lambda iid: "", onboard=True,
                                    refused={"REFUSED": "a bundle refused it"},
                                    leased=lambda it: ident(it) == "LEASED", stale=stale)
        return got, view.call_count, expected + ["STALE"]

    def test_mod_members_prepare_one_ledger_view(self):
        for dictionaries in (False, True):
            with self.subTest(dictionaries=dictionaries):
                got, calls, expected = self.members(dictionaries)
                self.assertEqual(got, expected)
                self.assertEqual(calls, 1, "one ledger view for all candidate checks")

    def test_membership_keeps_blocks_leases_waits_and_stale_exception(self):
        for dictionaries in (False, True):
            got, _, expected = self.members(dictionaries)
            self.assertEqual(got, expected)


if __name__ == "__main__":
    unittest.main()
