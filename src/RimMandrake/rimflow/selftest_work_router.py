#!/usr/bin/env python3
"""Fixture checks for design/specs/2026-12-01-work-router/boundary.md."""
import contextlib
import copy
import io
import json
import unittest
from unittest.mock import patch

import work_router as R


NOW = R.AP.stamp("2026-12-01T09:30:00-08:00")
RESET = R.AP.stamp("2026-12-02T13:59:00-08:00")


def meter(left=39, reset=RESET, state="MEASURED"):
    return dict(left=left if state == "MEASURED" else None, last_left=left,
                reset=reset, state=state, ok=state == "MEASURED", age_min=432 if state != "MEASURED" else 4,
                why="last reading is a floor" if state != "MEASURED" else "")


def host(account, slots=2, gemini=None):
    return dict(live_account=account, free_slots=slots, gate=True, load_open=True, gemini_account=gemini)


def snapshot(stale=False, offers=()):
    return dict(schema=1, at=NOW, accounts={"codex": dict(meter(56, state="ESTIMATE" if stale else "MEASURED"),
                                                         provider="Codex", line=0, stale=stale, periods=[]),
                                           "steven": dict(meter(), provider="Claude", line=20, stale=False, periods=[])},
                machines={"Archmagi": host("steven", gemini="agy"), "SteveDesktop": host("steven")},
                lanes={"Codex": {"slots": {"build": 2, "review": 2}, "states": {}, "tickets": {}},
                       "Claude": {"ready": len(offers), "running": 0},
                       "Outside reviewer": {"open": 0}},
                offers=list(offers), waits=[], runs=[], errors={})


check = unittest.TestCase()


# Red first with an empty account projection, which discarded the reading's stale flag and age.
def t_stale_readings_are_labeled():
    row = R.account_row("Codex", meter(56, state="ESTIMATE"), stale=True)
    check.assertTrue(row.get("stale"))
    check.assertEqual((row["age_min"], row["last_left"], row["left"], row["state"]),
                     (432, 56, None, "ESTIMATE"))
    with patch.object(R, "object_file", return_value={"at": NOW - 3600, "codex": meter(56)}):
        reading, stale = R.codex_reading(NOW)
    check.assertTrue(stale)
    check.assertEqual((reading["age_min"], reading["last_left"], reading["left"]), (64, 56, None))

# Red first with a reader that returned an empty dict on a refused file.
def t_unread_sources_keep_their_reasons():
    def bad():
        raise PermissionError("fixture lane denied")
    errors = {}
    check.assertIsNone(R.read_source(errors, "Claude lane", bad))
    check.assertIn("fixture lane denied", errors.get("Claude lane", ""))
    check.assertIn("COULD NOT LOOK", R.render(dict(snapshot(), errors=errors)))

# Red first with no line intervals, so neither the dated change nor the reset appeared.
def t_daily_allowance_keeps_the_weekly_pool():
    plan = copy.deepcopy(R.AP.first_plan())
    step = next(s for s in plan["steps"] if s["use"] == "steven")
    step.pop("when", None)
    step.update(leave=30, schedule="Mon 00:00=30 hold; Wed 06:00=20 hold; Wed 14:00=10 hold")
    plan["steps"] = [step]
    days = R.allowance(plan, {"steven": meter()}, {}, "steven", NOW)
    check.assertEqual(days[0][0]["room_pts"], 19)
    check.assertEqual(days[1][0]["room_pts"], 19)
    check.assertEqual(days[1][1]["line"], 10)
    check.assertEqual(days[1][1]["room_pts"], 29)
    check.assertTrue(days[1][-1]["await_meter"])
    check.assertIsNone(days[1][-1]["room_pts"])

# Red first with no order branch, which produced no decisions for the ordered ticket.
def t_codex_orders_never_fall_back_to_claude():
    check.assertTrue(R.codex_ordered("Order: Run this in Codex."))
    check.assertTrue(R.codex_ordered("**Owner's order:** Codex only."))
    check.assertFalse(R.codex_ordered("This Claude run reviews work written by Codex."))
    ordered = {"item": "ORDERED", "codex_only": True}
    row, = R.plan(snapshot(stale=True, offers=[ordered]))
    check.assertIsNone(row["provider"])
    check.assertIn("Codex", row["why"])
    row, = R.plan(snapshot(offers=[ordered]))
    check.assertEqual(row["provider"], "Codex")

# Red first with the empty shadow planner, which dropped all four ready offers.
def t_shadow_routes_use_ready_work_and_reported_room():
    offers = [{"item": "TEST", "test_proven": True}, {"item": "READ", "read_only": True},
              {"item": "WRITE"}, {"item": "GAME", "needs": "game-up"}]
    s = snapshot(offers=offers)
    s["machines"]["Archmagi"]["free_slots"] = 0
    rows = R.plan(s)
    check.assertEqual([(r["provider"], r["machine"], r["account"]) for r in rows],
                     [("Codex", "Archmagi", "codex"), ("Gemini", "Archmagi", "agy"),
                      ("Claude", "SteveDesktop", "steven"), (None, None, None)])
    check.assertEqual([o["item"] for o in s["offers"]], ["TEST", "READ", "WRITE", "GAME"])
    page = R.render(s)
    check.assertIn("GAME · WAIT", page.split("<details>", 1)[1])

# Red first with an empty renderer, which hid the morning's stale meter and empty queue.
def t_dec1_morning_shows_why_codex_is_idle():
    page = R.render(snapshot(stale=True))
    check.assertIn("Codex idle", page)
    check.assertIn("no ready ticket", page)
    check.assertIn("STALE", page)
    check.assertIn("56% last seen", page)
    check.assertIn("fresh Codex meter", page)

# Red first with an empty run projection, which dropped the live run and the run that ended today.
def t_routes_use_recorded_evidence_and_weighted_spend():
    records = [dict(item="TODAY", unit="a", host="SteveDesktop", status="finished", ended=NOW-60,
                    at=NOW-90, why="remote had room", tokens=42, token_unit="weighted_v2", cost_usd=400),
               dict(item="LIVE", unit="b", status="running", at=NOW-86400, account="system"),
               dict(item="YESTERDAY", unit="c", status="finished", ended=NOW-86400, at=NOW-86500)]
    runs = R.run_rows(records, {"a": "route reason"}, NOW, {})
    check.assertEqual({r["item"] for r in runs}, {"TODAY", "LIVE"})
    today = next(r for r in runs if r["item"] == "TODAY")
    check.assertEqual((today["machine"], today["account"], today["why"]), ("SteveDesktop", None, "route reason"))
    page = R.render(dict(snapshot(), runs=runs))
    check.assertIn("42 weighted tokens", page)
    check.assertIn("route reason", page)
    check.assertNotIn("400", page)

# Red first with a placeholder main that emitted no JSON or page from the fixture reader.
def t_commands_only_read_and_render():
    s = snapshot(offers=[{"item": "T", "codex_only": True}])
    with patch.object(R, "collect", return_value=s) as reader:
        for command in ("snapshot", "plan", "page"):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                check.assertEqual(R.main([command]), 0)
            if command == "page":
                check.assertIn("WOULD", out.getvalue())
            else:
                check.assertEqual(json.loads(out.getvalue())["schema"], 1)
        check.assertEqual(reader.call_count, 3)
    with patch.object(R.DH.os, "makedirs", side_effect=AssertionError("a status reader made a directory")), \
            patch.object(R.DH.os, "listdir", side_effect=FileNotFoundError("missing fixture")):
        errors = {}
        check.assertIsNone(R.read_source(errors, "Detached records", R.detached_records, errors))
        check.assertIn("missing fixture", errors["Detached records"])


def main():
    tests = (
        t_stale_readings_are_labeled,
        t_unread_sources_keep_their_reasons,
        t_daily_allowance_keeps_the_weekly_pool,
        t_codex_orders_never_fall_back_to_claude,
        t_shadow_routes_use_ready_work_and_reported_room,
        t_dec1_morning_shows_why_codex_is_idle,
        t_routes_use_recorded_evidence_and_weighted_spend,
        t_commands_only_read_and_render,
    )
    for test in tests:
        test()
    print(f"work router: {len(tests)} promises passed")


if __name__ == "__main__":
    main()
