#!/usr/bin/env python3
"""Fixture checks for design/specs/2026-12-01-work-router/boundary.md."""
import contextlib
import copy
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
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


@contextlib.contextmanager
def fixture_collection():
    """collect() over fixture sources. Yields the source mocks, keyed by (owner, name)."""
    with contextlib.ExitStack() as stack:
        yield {(obj, name): stack.enter_context(patch.object(obj, name, return_value=value)) for obj, name, value in (
            (R.AP, "clock", NOW), (R.AP, "plan_in_force", (R.AP.first_plan(), None)),
            (R, "claude_readings", {}), (R, "codex_reading", (meter(56), False)),
            (R.AP, "gather", {"live": "steven", "rows": {}, "entry": {}}),
            (R.AP, "can_use", (R.AP.OK, "fixture gate")),
            (R, "object_file", {"account": "steven", "at": NOW}),
            (R, "gemini_account", None), (R.LD, "load_now", SimpleNamespace(ok=True, value=1)),
            (R.LD, "saved_status", {"at": NOW, "items": {}}),
            (R.CL, "saved_status", {"items": {"T": {"job": "/fixture/job"}}}),
            (R.LD, "load_cfg", {}), (R.LD, "sdir", "/fixture"),
            (R.model, "read", []), (R.model, "replay", SimpleNamespace(items={})),
            (R, "offer_rows", []), (R, "detached_records", []), (R, "gemini_runs", []),
            (Path, "iterdir", []),
        )}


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

    # The reader was within its six-hour window when this frame was written.
    # Three minutes later the meter itself is stale even though the frame is still fresh.
    old = dict(meter(56), age_min=359)
    with patch.object(R, "object_file", return_value={"at": NOW - 180, "codex": old}):
        reading, stale = R.codex_reading(NOW)
    check.assertTrue(stale)
    check.assertEqual((reading["age_min"], reading["last_left"], reading["left"]), (362, 56, None))


def t_unread_sources_keep_their_reasons():
    def bad():
        raise PermissionError("fixture lane denied")
    errors = {}
    answer = R.read_source(errors, "Claude lane", bad)
    check.assertEqual((answer.kind, answer.cause), ("could_not_look", "PermissionError: fixture lane denied"))
    check.assertIn("fixture lane denied", errors.get("Claude lane", ""))
    check.assertIn("COULD NOT LOOK", R.render(dict(snapshot(), errors=errors)))


def t_unread_inputs_do_not_look_empty_on_the_page():
    sources = {
        "Claude meter": (R, "claude_readings"),
        "Account plan facts": (R.AP, "gather"),
        "SteveDesktop account notice": (R, "object_file"),
        "Detached records": (R, "detached_records"),
        "Detached projection": (R, "run_rows"),
        "Codex run records": (Path, "iterdir"),
        "Outside reviewer log": (R, "gemini_runs"),
        "Claude lane": (R.LD, "saved_status"),
    }
    with fixture_collection():
        page = R.render(R.collect())
        check.assertIn("0 recorded live or ended today", page)
        check.assertIn("0 shadow rows, 0 recorded waits", page)
        for source, (obj, name) in sources.items():
            with check.subTest(source=source), patch.object(obj, name, side_effect=PermissionError("fixture denied")):
                s = R.collect()
                page = R.render(s)
                error_source = "Detached records" if source == "Detached projection" else source
                check.assertIn(f"{error_source.replace(R.STEVE, 'Guardian')} COULD NOT LOOK", page)     # the page reads Guardian
                check.assertIn("fixture denied", s["errors"][error_source])
                if source == "Claude meter":
                    check.assertIn("| Gemini agy | COULD NOT LOOK |", page)
                elif source == "Account plan facts":
                    check.assertEqual(s["machines"][R.ARCH]["gate_why"], s["errors"][source])
                elif source == "SteveDesktop account notice":
                    check.assertEqual(s["machines"][R.STEVE]["gate_why"], s["errors"][source])
                elif source == "Claude lane":
                    output = io.StringIO()
                    with patch.object(R, "collect", return_value=s), contextlib.redirect_stdout(output):
                        check.assertEqual(R.main(["snapshot"]), 0)
                    check.assertIsNone(json.loads(output.getvalue())["waits"])
                    check.assertIn("**Shadow plan and waits** · COULD NOT LOOK (shadow rows), COULD NOT LOOK (recorded waits)", page)
                else:
                    check.assertIn("**Routes** · COULD NOT LOOK", page)
                    check.assertIn("Recorded spend on runs ended today · COULD NOT LOOK", page)
        readable_run = dict(item="VISIBLE", unit="r", status="finished", ended=NOW - 1)
        with patch.object(R, "detached_records", return_value=[readable_run]), \
                patch.object(R, "gemini_runs", side_effect=PermissionError("fixture log denied")):
            page = R.render(R.collect())
        check.assertIn("**Routes** · COULD NOT LOOK for all sources · 1 recorded live or ended today", page)
        check.assertIn("VISIBLE", page)

    with patch.object(R, "object_file", return_value={"updated": NOW}):
        errors = {}
        result = R.read_source(errors, "Claude meter", R.claude_readings, NOW)
        check.assertEqual(result.kind, "could_not_look")
        check.assertIn("no account readings map", errors["Claude meter"])


def t_missing_gemini_marker_is_an_empty_read():
    with patch.object(Path, "stat", side_effect=FileNotFoundError("no marker")):
        check.assertEqual(R.gemini_account().kind, "empty")
    errors = {}
    with patch.object(Path, "stat", side_effect=PermissionError("marker denied")):
        check.assertEqual(R.read_source(errors, "Gemini sign-in", R.gemini_account).kind, "could_not_look")
    check.assertIn("Gemini sign-in COULD NOT LOOK: PermissionError: marker denied",
                   R.render(dict(snapshot(), errors=errors)))


def t_allowance_names_unread_inputs():
    plan = R.AP.first_plan()
    step = next(s for s in plan["steps"] if s["use"] == "steven")
    plan["steps"] = [dict(step, **{"leave": "entry-5", "when": None, "from": None, "ends": None,
                                  "ends_at_reset_of": None, "schedule": None})]
    days = R.allowance(plan, {"steven": meter()}, {}, "steven", NOW)
    for periods in days:
        check.assertIn("COULD NOT LOOK: no switch-in level for steven", R.allowance_cell(periods))
    plan["steps"][0]["from"] = R.AP.iso(R.day_start(NOW, 3))
    days = R.allowance(plan, {"steven": meter(reset=None)}, {}, "steven", NOW)
    for periods in days:
        check.assertEqual(R.allowance_cell(periods), "no active plan step")
    plan["steps"][0].update({"from": R.AP.iso(NOW - 60), "ends_at_reset_of": "system"})
    days = R.allowance(plan, {"steven": meter()}, {}, "steven", NOW)
    check.assertIn("COULD NOT LOOK: no reset reading for system", R.allowance_cell(days[0]))
    plan["steps"][0].update(ends_at_reset_of=None, when="left:system > 0")
    days = R.allowance(plan, {"steven": meter()}, {}, "steven", NOW)
    check.assertIn("condition are unmeasured", R.allowance_cell(days[0]))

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
    check.assertTrue(R.codex_ordered("Please use Codex only for this ticket."))
    check.assertFalse(R.codex_ordered("Please do not use Codex for this ticket."))
    ordered = {"item": "ORDERED", "codex_only": True}
    row, = R.plan(snapshot(stale=True, offers=[ordered]))
    check.assertIsNone(row["provider"])
    check.assertIn("Codex", row["why"])
    row, = R.plan(snapshot(offers=[ordered]))
    check.assertEqual(row["provider"], "Codex")

def t_a_preference_leaves_a_provider_that_is_out_over_a_day():
    """The promise's own test in this file; the full set (his order, reservation, load refusal, the lift) is in
    selftest_provider_order_leaves_out_provider.py."""
    out = snapshot(offers=[])
    out["accounts"]["codex"].update(left=10, line=20, reset=NOW + 5 * 86400)
    mark = {"item": "PREFERRED", "provider_order": "codex", "codex_only": True, "provider_user": False}
    row, = R.plan(dict(out, offers=[mark]))
    check.assertIn(row["provider"], ("Claude", "Gemini"))
    check.assertEqual(row["order_left"]["from"], "codex")
    row, = R.plan(dict(out, offers=[dict(mark, provider_user=True)]))
    check.assertIsNone(row["provider"])
    check.assertNotIn("order_left", row)


# The two real tickets that sat refused for 2 hours (Archmagi's waiting file, 2026-12-10): control-store code whose title
# holds the word "art" ("art_eval.regen_rounds_before_escalate"; "art image call"). Their titles and checks are copied.
STORE_TICKETS = {
    "RIMMANDRAKE_WIRE_UNREAD_STORE_KEYS_AND_AWAY_HOOK": (
        "Six testing.* keys of the control store have no runtime reader (synthesis rank 3: art_eval.regen_rounds_before_"
        "escalate, mutation.workers and four more), and .claude/hooks/block_card_when_he_is_away.py:37 holds AWAY_S = 1200 "
        "beside slot_allocator.presence.afk_min (rank 8). Wire each key to its reader or delete the key.",
        "cmd:test -f src/RimMandrake/Utils/selftest_store_keys_have_readers.py && python3 "
        "src/RimMandrake/Utils/selftest_store_keys_have_readers.py"),
    "RIMMANDRAKE_HOLD_EVERY_ROLE_MODEL_AND_EFFORT_IN_STORE": (
        "Every role's model and effort lives in the control store: each launched role (builder, fixer, judge, test pilot, "
        "designer, coverage judge, set-down judge, fresh reader, tweak reader, Codex lander, Gemini lane, outside reviewer, "
        "art image call, guiding-prose reader) and each .claude/agents/rm-*.md agent.",
        "cmd:test -f src/RimMandrake/Utils/selftest_role_models_from_store.py && python3 "
        "src/RimMandrake/Utils/selftest_role_models_from_store.py"),
}


def _claude_ordered_items(titles_effects):
    items = {}
    for iid, (title, effect) in titles_effects.items():
        item = R.model.Item(iid, 0)
        item.title, item.provider, item.effect, item.home = title, "claude", effect, None
        items[iid] = item
    return items


def t_a_word_in_the_title_does_not_make_a_ticket_graphics():
    real = dict(STORE_TICKETS)
    real["REAL_PICTURE_TICKET"] = ("Redraw the sprites of the tank", "cmd:python3 src/RimMandrake/Utils/selftest_case.py")
    items = _claude_ordered_items(real)
    lane = {"items": {iid: {"decision": "launch"} for iid in items}}
    with patch.object(R.MW, "mods", return_value=set()), patch.object(R.order_signals, "prose_text", return_value=""):
        offers = R.offer_rows(items, lane, {}, R.LD.load_cfg(), NOW, {})
    by = {o["item"]: o for o in offers}
    for iid in STORE_TICKETS:
        check.assertFalse(by[iid]["art"], iid)
        check.assertFalse(by[iid]["picture"], iid)
    check.assertTrue(by["REAL_PICTURE_TICKET"]["art"])
    rows = {r["item"]: r for r in R.plan(snapshot(offers=offers))}
    for iid in STORE_TICKETS:                                   # ordered to Claude, no picture: Claude starts it
        check.assertEqual(rows[iid]["provider"], "Claude", rows[iid])
    pic = rows["REAL_PICTURE_TICKET"]                           # a real picture stays reserved to Codex
    check.assertIsNone(pic["provider"])
    check.assertIn("reservation graphics -> codex", pic["why"])


def t_structured_provider_orders_bind_shadow():
    items = {}
    for provider in ("codex", "claude", "gemini"):
        item = R.model.Item(provider, 0)
        item.title = "Codex only" if provider == "claude" else "Test-proven work"
        item.provider = provider
        item.effect = "cmd:python3 selftest_case.py"
        item.home = {"home": "pipeline:test"}
        items[provider] = item
    lane = {"items": {iid: {"decision": "launch"} for iid in items}}
    with patch.object(R.MW, "mods", return_value=set()), patch.object(
        R.order_signals, "prose_text", side_effect=lambda iid, model: "Work: read-only" if iid == "gemini" else ""
    ):
        offers = R.offer_rows(items, lane, {}, R.LD.load_cfg(), NOW, {})
    check.assertEqual({o["item"] for o in offers}, set(items))
    # an order to Gemini with a check is routed like any other (RIMMANDRAKE_FIX_ROUTER_PLAN_SAFE_TO_BIND_NO_DEADLOCK):
    # the machines in their order, Archmagi's Gemini first, the Work Desktop when Archmagi's Gemini slots are full; the
    # bound lane sends it as a whole job, and the Work Desktop worker makes no pick of its own beside it
    s = snapshot(offers=offers)
    s["machines"]["Work Desktop"] = dict(load_open=True, gemini_account="agy")
    check.assertEqual({r["item"]: (r["provider"], r["machine"]) for r in R.plan(s)},
                      {"codex": ("Codex", "Archmagi"), "claude": ("Claude", "SteveDesktop"),
                       "gemini": ("Gemini", "Archmagi")})
    s["machines"]["Archmagi"]["gemini_why"] = "its 4 Gemini slots are full"
    row = next(r for r in R.plan(s) if r["item"] == "gemini")
    check.assertEqual((row["provider"], row["machine"]), ("Gemini", "Work Desktop"))
    # Archmagi full and no Work Desktop reading: a wait whose reason names each machine's cause
    no_read = snapshot(offers=offers)
    no_read["machines"]["Archmagi"]["gemini_why"] = "its 4 Gemini slots are full"
    row = next(r for r in R.plan(no_read) if r["item"] == "gemini")
    check.assertIsNone(row["provider"])
    check.assertIn("Archmagi: its 4 Gemini slots are full", row["why"])


# Red first with the empty shadow planner, which dropped all four ready offers.
def t_shadow_routes_use_ready_work_and_reported_room():
    offers = [{"item": "TEST", "test_proven": True}, {"item": "READ", "read_only": True},
              {"item": "WRITE", "model": "opus"}, {"item": "GAME", "needs": "game-up"}]
    s = snapshot(offers=offers)
    s["machines"]["Archmagi"]["free_slots"] = 0
    rows = R.plan(s)
    check.assertEqual([(r["provider"], r["machine"], r["account"]) for r in rows],
                     [("Codex", "Archmagi", "codex"), ("Gemini", "Archmagi", "agy"),
                      ("Claude", "SteveDesktop", "steven"), (None, None, None)])
    check.assertEqual([o["item"] for o in s["offers"]], ["TEST", "READ", "WRITE", "GAME"])
    page = R.render(s)
    check.assertIn("GAME · WAIT", page.split("<details>", 1)[1])

    # The published status can be older than the ledger: the offer filter drops a ticket parked since that tick.
    items = {}
    for iid in ("READY", "PARKED"):
        item = R.model.Item(iid, 0)
        item.title = "Ready work"
        item.home = {"home": "pipeline:test"}
        items[iid] = item
    items["PARKED"].wait_until = R.AP.iso(NOW + 86400)
    lane = {"items": {iid: {"decision": "launch"} for iid in items}}
    with patch.object(R.MW, "mods", return_value=set()), \
            patch.object(R.order_signals, "prose_text", return_value=""):
        ready = R.offer_rows(items, lane, {}, {}, NOW, {})
    check.assertEqual([o["item"] for o in ready], ["READY"])


def t_shadow_names_the_gemini_whole_job_destination():
    offer = {"item": "BUILD", "provider_order": "gemini", "read_only": False, "needs": "offline"}
    s = snapshot(offers=[offer])
    row, = R.plan(s)
    check.assertEqual((row["provider"], row["machine"]), ("Gemini", "Archmagi"))
    s["machines"]["Archmagi"].update(load_open=False, load_why="at the machine's load line")
    s["machines"]["SteveDesktop"]["gemini_why"] = "Gemini CLI or sign-in marker is missing"
    s["machines"]["Work Desktop"] = dict(load_open=True, gemini_account="agy")
    row, = R.plan(s)
    check.assertEqual((row["provider"], row["machine"]), ("Gemini", "Work Desktop"))
    del s["machines"]["Work Desktop"]
    row, = R.plan(s)
    check.assertIsNone(row["provider"])
    check.assertIn("Archmagi: at the machine's load line", row["why"])
    check.assertIn("Guardian: Gemini CLI or sign-in marker is missing", row["why"])


def t_gemini_room_does_not_reopen_steve_claude_route():
    import control as C
    import control_snapshot
    import gemini_lane
    import test_process
    import whole_jobs

    offers = [dict(item=provider, provider_order=provider, needs="offline")
              for provider in ("claude", "gemini")]
    s = snapshot(offers=offers)
    dispatch = dict(at=NOW, machines={R.ARCH: dict(live=2, max_live=2),
                                      R.STEVE: dict(live=0, max_live=2, gate=True,
                                                    codex=dict(load=20, cores=18))})
    with patch.object(R.LD, "load_now", return_value=R.PR.value(1)), \
            patch.object(R.LD, "host_load", return_value=R.PR.value({"load": 20, "cores": 18})), \
            patch.object(R, "object_file", return_value=dict(account="steven", at=R.AP.iso(NOW))), \
            patch.object(R, "gemini_account", return_value=R.PR.empty()), \
            patch.object(R.CL, "saved_status", return_value={"items": {}}), \
            patch.object(R.CL, "desktop_landed", return_value={}), \
            patch.object(gemini_lane, "desktop_room", return_value=dict(why="worker offline")), \
            patch.object(test_process, "under_test", return_value=False), \
            patch.object(C, "test_process", return_value=True), \
            patch.object(control_snapshot, "use_snapshot", return_value=False), \
            patch.object(whole_jobs, "read_room", return_value=dict(load=2, cores=18)):
        s["machines"] = R.machines_of(dispatch, dict(machine_load_per_core=1), None, None, NOW, s["errors"])
    claude, gemini = R.plan(s)
    check.assertEqual((gemini["provider"], gemini["machine"]), ("Gemini", R.STEVE))
    check.assertIsNone(claude["provider"], claude)


def t_whole_job_screen_shows_queue_start_and_end_evidence():
    s = snapshot()
    s["whole_jobs"] = [
        dict(item="WAIT", machine=None, provider="Gemini", status="queued", since=NOW - 60,
             why="Archmagi is at its load line"),
        dict(item="LIVE", machine="SteveDesktop", provider="Codex", status="running", since=NOW),
        dict(item="END", machine="Archmagi", provider="Gemini", status="ended", since=NOW - 120, why="done"),
    ]
    page = R.render(s)
    check.assertIn("WAIT · Gemini · queued", page)
    check.assertIn("Archmagi is at its load line", page)
    check.assertIn("LIVE · Codex on Guardian · running", page)
    check.assertEqual(R.destination(dict(machine="SteveDesktop", provider="Claude", account="lukas")),
                      "Guardian / Claude / lukas")
    check.assertIn("END · Gemini on Archmagi · ended", page)
    for item, recorded_time in (("WAIT", "Tue 09:29 PST"), ("LIVE", "Tue 09:30 PST"),
                                ("END", "Tue 09:28 PST")):
        row, = [line for line in page.splitlines() if line.startswith(f"- {item} · ")]
        check.assertIn(recorded_time, row)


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
    # The account plan's slow gather writes its frame, so collection asks for the read-only one.
    with fixture_collection() as reads:
        R.collect()
    reads[R.AP, "gather"].assert_called_once_with(NOW, False)
    with patch.object(R.DH.os, "makedirs", side_effect=AssertionError("a status reader made a directory")), \
            patch.object(R.DH.os, "listdir", side_effect=FileNotFoundError("missing fixture")):
        errors = {}
        check.assertEqual(R.read_source(errors, "Detached records", R.detached_records, errors).kind,
                          "could_not_look")
        check.assertIn("missing fixture", errors["Detached records"])


# RIMMANDRAKE_MEASURE_ROUTER_PLAN_AGAINST_REAL_PLACEMENT: the page job keeps each cycle's plan rows (with the snapshot
# time) in a jsonl, so a later read can join a plan to the real placement. Red first: main wrote no such log.
def t_page_keeps_each_cycle_plan_rows_with_their_snapshot_time():
    import tempfile
    s = snapshot(offers=[{"item": "T", "codex_only": True}])
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "router", "plan_log.jsonl")
        with patch.object(R, "collect", return_value=s), patch.dict(os.environ, {"RM_ROUTER_PLAN_LOG": path}):
            for _ in range(2):
                with contextlib.redirect_stdout(io.StringIO()):
                    check.assertEqual(R.main(["page"]), 0)
        with open(path, encoding="utf-8") as f:
            lines = [json.loads(line) for line in f]
        check.assertEqual(len(lines), 2)
        check.assertEqual(lines[0]["at"], NOW)
        check.assertEqual([r["item"] for r in lines[0]["rows"]], ["T"])
        check.assertEqual(set(lines[0]["rows"][0]), {"item", "machine", "provider", "account", "why"})
        # a read command writes nothing, and a page with no log path writes no log
        before = os.listdir(os.path.join(tmp, "router"))
        with patch.object(R, "collect", return_value=s), patch.dict(os.environ, {"RM_ROUTER_PLAN_LOG": path}):
            with contextlib.redirect_stdout(io.StringIO()):
                R.main(["plan"])
        check.assertEqual(os.listdir(os.path.join(tmp, "router")), before)
        check.assertEqual(sum(1 for _ in open(path, encoding="utf-8")), 2)
        with patch.object(R, "collect", return_value=s), patch.dict(os.environ, {}, clear=False):
            os.environ.pop("RM_ROUTER_PLAN_LOG", None)
            with contextlib.redirect_stdout(io.StringIO()):
                check.assertEqual(R.main(["page"]), 0)
        check.assertEqual(sum(1 for _ in open(path, encoding="utf-8")), 2)


# RIMMANDRAKE_MEASURE_ROUTER_PLAN_AGAINST_REAL_PLACEMENT: each real launch is joined to the LAST plan row for its item
# taken at or before the launch; a launch with no such row is counted apart, never as agreement.
def t_agreement_joins_each_launch_to_the_last_plan_before_it():
    log = [
        {"at": 100, "rows": [{"item": "T", "machine": "Archmagi", "provider": "Claude", "account": "steven"},
                             {"item": "W", "machine": None, "provider": None, "account": None}]},
        {"at": 200, "rows": [{"item": "T", "machine": "Archmagi", "provider": "Codex", "account": "codex"}]},
    ]
    runs = [
        {"item": "T", "at": 150, "provider": "Claude", "machine": "Archmagi"},     # last plan before it: at 100, agrees
        {"item": "T", "at": 250, "provider": "Codex", "machine": "SteveDesktop"},  # last plan: at 200, machine differs
        {"item": "T", "at": 260, "provider": "Claude", "machine": "Archmagi"},     # last plan: at 200, provider differs
        {"item": "U", "at": 150, "provider": "Claude", "machine": "Archmagi"},     # never planned
        {"item": "T", "at": 50, "provider": "Claude", "machine": "Archmagi"},      # before the first plan line
        {"item": "W", "at": 150, "provider": "Claude", "machine": "Archmagi"},     # planned to wait, launched anyway
    ]
    out = R.agreement(log, runs)
    check.assertEqual(out["launches"], 6)
    check.assertEqual(out["agree"], 1)
    check.assertEqual(out["provider_differs"], 1)
    check.assertEqual(out["machine_differs"], 1)
    check.assertEqual(out["no_plan_before"], 2)       # U, and T at 50
    check.assertEqual(out["planned_to_wait"], 1)      # W
    check.assertEqual(out["planned_to_wait"] + out["agree"] + out["provider_differs"] + out["machine_differs"]
                      + out["no_plan_before"], out["launches"])
    check.assertEqual(R.agreement([], runs)["no_plan_before"], 6)


# Real record, 2026-12-07: `work_router.py agreement` counted 9 launches as "planned to wait" and could not say which wait was
# right, because the log kept no reason. Each row keeps the plan's own `why`, cut to 200 characters.
def t_plan_log_rows_keep_the_reason_of_the_plan():
    import tempfile
    reason = "the Work Desktop worker holds it (an open take): " + "ticket evidence " * 12
    held = {"item": "T", "codex_only": False, "lane_hold": reason}
    s = snapshot(offers=[held, {"item": "U", "codex_only": True}])
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "plan_log.jsonl")
        R.record_plan(s, path)
        with open(path, encoding="utf-8") as f:
            rows = {r["item"]: r for r in json.loads(f.readline())["rows"]}
    check.assertIsNone(rows["T"]["provider"])
    check.assertEqual(rows["T"]["why"], reason[:200])
    check.assertTrue(rows["U"]["why"])
    check.assertLessEqual(len(rows["U"]["why"]), 200)


def t_an_unpublished_filing_cannot_queue_a_whole_job():
    import whole_jobs as WJ

    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory, "checkout")
        origin = Path(directory, "origin.git")
        root.mkdir()

        def git(*args):
            subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=True)

        git("init", "--bare", str(origin))
        git("init", "-b", "main")
        git("config", "user.name", "Router Selftest")
        git("config", "user.email", "router@example.invalid")
        git("remote", "add", "origin", str(origin))
        shard = root / "infrastructure/state/ledger/events/BENCH.jsonl"
        shard.parent.mkdir(parents=True)
        iid = "RIMMANDRAKE_TEST_FILING_IS_PUBLISHED"
        existing = [dict(event="file", id=iid + "_OTHER"),
                    dict(event="finding", id=iid + "_OTHER", name=iid),
                    dict(event="spawn", id=iid + "_OTHER", name=iid + "_CHILD")]
        shard.write_text("".join(json.dumps(event) + "\n" for event in existing))
        git("add", str(shard))
        git("commit", "-m", "Existing filing")
        git("push", "origin", "main")
        with shard.open("a") as f:
            filing = dict(event="file", id=iid, title="A title with a line separator")
            f.write(json.dumps(filing, separators=(",", ":"), ensure_ascii=False) + "\n")
        with patch.object(WJ.LD, "REPO", str(root)), patch.object(WJ, "local_host", return_value=R.ARCH), \
                patch.object(WJ.CL, "send", return_value={"decision": "codex_live",
                    "why": "awaiting launch receipt: no open ledger item"}) as send:
            assert R.ticket_is_published(iid + "_CHILD")
            with contextlib.redirect_stdout(io.StringIO()) as output:
                code = R.main(["send", iid, "--host", R.STEVE])
            receipt = json.loads(output.getvalue())
            assert code == 4 and receipt["decision"] == "refused", receipt
            assert "No job started" in receipt["why"] and "origin/main" in receipt["why"], receipt
            assert "Publish" in receipt["why"] and "retry" in receipt["why"], receipt
            send.assert_not_called()

            git("add", str(shard))
            git("commit", "-m", "Publish the filing")
            git("push", str(origin), "main")  # The local origin/main still predates this push.
            send.return_value = {"decision": "queued", "why": "awaiting pickup"}
            with contextlib.redirect_stdout(io.StringIO()) as output:
                assert R.main(["send", iid, "--host", R.STEVE]) == 0
            assert json.loads(output.getvalue())["decision"] == "queued"
            send.assert_called_once()


def t_dec1_replay_shows_four_wrong_provider_starts():
    fixture = R.object_file(R.REPLAY_FIXTURE)
    result = R.replay(fixture)
    check.assertEqual(len(result["wrong_starts"]), 4)
    check.assertEqual({r["machine"] for r in result["wrong_starts"]}, {"SteveDesktop"})
    check.assertEqual(sorted(r["ordered"] for r in result["wrong_starts"]), ["codex"] * 4)
    check.assertEqual({r["new_verdict"] for r in result["wrong_starts"]}, {"ordered"})


def t_replay_counts_reset_room_only_with_evidence():
    fixture = R.object_file(R.REPLAY_FIXTURE)
    check.assertIsNone(R.replay(fixture)["points_erased"])
    check.assertIn("reset", R.replay(fixture)["reset_gap"])
    fixture["resets"] = [
        {"left": 28, "line": 10, "waited": True, "source": "paired observation"},
        {"left": 20, "line": 5, "waited": False, "source": "paired observation"},
    ]
    check.assertEqual(R.replay(fixture)["points_erased"], 18)
    fixture["resets"][0]["left"] = None
    check.assertIsNone(R.replay(fixture)["points_erased"])


def t_dec1_evening_replay_keeps_source_evidence():
    fixture = R.object_file(R.REPLAY_FIXTURE)
    result = R.replay(fixture)
    check.assertEqual(len(result.get("evening_sends") or ()), 11)
    by_unit = {row["attempt"]: row for row in result["evening_sends"] if row.get("attempt")}
    for attempt, load in (("273c480b470a421d9f0f02522f363f4a", 17.1),
                          ("9fdacb5f50c040e78d0de878015a7e34", 15.0)):
        check.assertEqual(by_unit[attempt]["pickup_load"], load)
        check.assertEqual(by_unit[attempt]["pickup_now"], "queued")


def t_agy_pools_stay_separate_in_router_room_and_runs():
    import gemini_lane as GL

    with tempfile.TemporaryDirectory() as directory:
        snap = Path(directory, "snapshot.json")
        snap.write_text(json.dumps({
            "valid_until": NOW + 120,
            "fleet": {
                "antigravity": {
                    "observed_at": NOW - 30,
                    "rows": [
                        {"pool": "Gemini Models", "window": "Weekly", "left_pct": 0.0,
                         "resets_at": NOW + 36000, "measured_at": NOW - 60},
                        {"pool": "Gemini Models", "window": "Five Hour", "left_pct": 95.0,
                         "resets_at": NOW + 3600, "measured_at": NOW - 60},
                        {"pool": "Claude and GPT models", "window": "Weekly", "left_pct": 96.0,
                         "resets_at": NOW + 72000, "measured_at": NOW - 60},
                        {"pool": "Claude and GPT models", "window": "Five Hour", "left_pct": 96.0,
                         "resets_at": NOW + 7200, "measured_at": NOW - 60},
                    ],
                },
            },
        }), encoding="utf-8")
        agy = R.agy_readings(NOW, snapshot_path=snap)
        rows = R.account_rows(None, None, {}, meter(56), False, NOW, {}, agy=agy)
        check.assertIn(GL.POOL, rows)
        check.assertIn(GL.CLAUDE_POOL, rows)
        check.assertEqual(rows[GL.POOL]["left"], 0.0)
        check.assertEqual(rows[GL.CLAUDE_POOL]["left"], 96.0)

        s = snapshot(offers=[
            {"item": "GEM", "provider_order": "gemini", "needs": "offline"},
            {"item": "OPUS_BRIDGE", "provider_order": "gemini", "model": "claude-opus-5-5-high", "needs": "bridge"},
        ])
        s["accounts"].update({GL.POOL: rows[GL.POOL], GL.CLAUDE_POOL: rows[GL.CLAUDE_POOL]})
        gem, opus = R.plan(s)
        check.assertIsNone(gem["provider"], gem)
        check.assertEqual((opus["provider"], opus["machine"], opus["account"]),
                          ("Gemini", R.ARCH, GL.CLAUDE_POOL), opus)
        page = R.render(s)
        check.assertIn("agy claude+gpt", page)
        check.assertIn("96% LEFT", page)

        # Weekly room alone cannot admit work before an exhausted five-hour window resets.
        agy[GL.POOL].update(week_pct_left=95.0, session_pct_left=0.0)
        s["accounts"].update(R.account_rows(None, None, {}, meter(56), False, NOW, {}, agy=agy))
        gem, _ = R.plan(s)
        check.assertIsNone(gem["provider"], gem)

        # codex_runs books an agy claude- run to agy claude+gpt, not agy.
        import os

        jobs = Path(directory, "codex_lane", "jobs")
        for name, model_name in (("a1", "gemini-4-neon-high"), ("a2", "claude-opus-5-5-high")):
            j = jobs / name
            j.mkdir(parents=True)
            (j / "job.json").write_text(json.dumps({"item": name.upper(), "provider": "gemini",
                                                    "model": model_name, "at": NOW - 60}))
            res_p = j / "result.json"
            res_p.write_text(json.dumps({"state": "whole_returned"}))
            os.utime(res_p, (NOW - 30, NOW - 30))
        with patch.object(R.LD, "sdir", return_value=directory):
            run_list = R.codex_runs({"items": {}}, {}, NOW, {})
        by_item = {r["item"]: r["account"] for r in run_list}
        check.assertEqual(by_item, {"A1": GL.POOL, "A2": GL.CLAUDE_POOL})


def t_shadow_sends_gemini_overflow_to_the_work_desktop():
    """RIMMANDRAKE_FIND_WHY_ROUTER_SENDS_WORK_DESKTOP_NOTHING (2026-12-07 1:00 AM PST): the plan named Archmagi for 11
    Gemini rows and the Work Desktop for none while Archmagi's 4 Gemini slots were full and the Work Desktop had room.
    Archmagi takes Gemini work while its own lane slots have room; then the Work Desktop, up to its own slots."""
    import control_snapshot
    import gemini_lane
    import test_process
    import whole_jobs

    import control_settings as S
    names = ("ticket_lane.gemini_max_live", "ticket_lane.gemini_desktop_max_live")
    prior = S.read_snapshot(names)
    S.set_values(dict(zip(names, (2, 1))), "set capacity in isolated router test store")
    try:
        offers = [dict(item="LIST", provider_order="gemini", needs="offline", has_check=False),
                  dict(item="CHECKED", provider_order="gemini", needs="offline", has_check=True)]
        dispatch = dict(at=NOW, machines={R.ARCH: dict(live=0, max_live=2), R.STEVE: dict(live=0, max_live=2)})
        cfg = dict(machine_load_per_core=1, codex_lane=dict(gemini=True))

        def plan_for(sent):
            lane = {"items": {"G%d" % i: dict(state="sent", kind="gemini", host=host) for i, host in enumerate(sent)}}
            s = snapshot(offers=offers)
            with patch.object(R.LD, "load_now", return_value=R.PR.value(1)), \
                    patch.object(R.LD, "host_load", return_value=R.PR.could_not_look("stubbed")), \
                    patch.object(R, "object_file", return_value=dict(account="steven", at=R.AP.iso(NOW))), \
                    patch.object(R, "gemini_account", return_value=R.PR.value("agy")), \
                    patch.object(R.CL, "saved_status", return_value=lane), \
                    patch.object(gemini_lane, "desktop_room", return_value=dict(load=2, cores=16, why=None)), \
                    patch.object(test_process, "under_test", return_value=False), \
                    patch.object(control_snapshot, "use_snapshot", return_value=False), \
                    patch.object(whole_jobs, "read_room", return_value=dict(why="Gemini CLI or sign-in marker is missing")):
                # under_test False turns on SteveDesktop's snapshot read (control_snapshot.use_snapshot), which would
                # read Archmagi's pushed slot counts instead of the ones this test set in its own store
                s["machines"] = R.machines_of(dispatch, cfg, None, None, NOW, s["errors"])
            return {r["item"]: r for r in R.plan(s)}

        rows = plan_for([None])                          # one of Archmagi's two slots held
        check.assertEqual((rows["LIST"]["provider"], rows["LIST"]["machine"]), ("Gemini", R.ARCH))
        # a ticket ordered to Gemini with a check is routed like any other: Archmagi while its slots have room
        check.assertEqual((rows["CHECKED"]["provider"], rows["CHECKED"]["machine"]), ("Gemini", R.ARCH))
        rows = plan_for([gemini_lane.WORK_DESKTOP])
        check.assertEqual(rows["LIST"]["machine"], R.ARCH)
        check.assertEqual(rows["CHECKED"]["machine"], R.ARCH)
        rows = plan_for([None, None])                    # Archmagi's slots full: the Work Desktop
        check.assertEqual((rows["LIST"]["provider"], rows["LIST"]["machine"]), ("Gemini", gemini_lane.WORK_DESKTOP))
        rows = plan_for([None, None, gemini_lane.WORK_DESKTOP])      # both full: it waits, and the row says why for each
        check.assertIsNone(rows["LIST"]["provider"], rows["LIST"])
        check.assertIn("Archmagi: its 2 Gemini slots are full", rows["LIST"]["why"])
        check.assertIn("Work Desktop: its 1 Gemini slots are full", rows["LIST"]["why"])
        # a Stage 3 build or a game home asks for a live game: never the Work Desktop (two came back so, 2026-12-06)
        offers[:] = [dict(item="RIMMANDRAKE_AUTOBUILD_X_ONE_BARS_LEFT", provider_order="gemini", needs="offline"),
                     dict(item="ART", provider_order="gemini", needs="offline", home="game:art-review")]
        rows = plan_for([None, None])
        for iid in ("RIMMANDRAKE_AUTOBUILD_X_ONE_BARS_LEFT", "ART"):
            check.assertNotEqual(rows[iid]["machine"], gemini_lane.WORK_DESKTOP, rows[iid])

    finally:
        S.set_values(prior, "restore isolated router test store capacity")


def t_gemini_overflow_goes_to_guardian_up_to_its_own_slots():
    """agy is on Guardian since 2026-12-23: Gemini work goes there when Archmagi's slots are full, up to Guardian's own
    cap (memory), and then to the Work Desktop. A Guardian with no sign-in still takes none."""
    import control_snapshot
    import gemini_lane
    import test_process
    import whole_jobs

    import control_settings as S
    names = ("ticket_lane.gemini_max_live", "ticket_lane.gemini_guardian_max_live")
    prior = S.read_snapshot(names)
    S.set_values(dict(zip(names, (1, 2))), "set capacity in isolated router test store")
    try:
        offers = [dict(item="LIST", provider_order="gemini", needs="offline", has_check=False)]
        dispatch = dict(at=NOW, machines={R.ARCH: dict(live=0, max_live=2), R.STEVE: dict(live=0, max_live=2)})

        def plan_for(sent, room=dict(load=2, cores=18, why=None)):
            lane = {"items": {"G%d" % i: dict(state="sent", kind="gemini", host=host) for i, host in enumerate(sent)}}
            s = snapshot(offers=offers)
            with patch.object(R.LD, "load_now", return_value=R.PR.value(1)), \
                    patch.object(R.LD, "host_load", return_value=R.PR.value({"load": 2.0, "cores": 18})), \
                    patch.object(R, "object_file", return_value=dict(account="steven", at=R.AP.iso(NOW))), \
                    patch.object(R, "gemini_account", return_value=R.PR.value("agy")), \
                    patch.object(R.CL, "saved_status", return_value=lane), \
                    patch.object(gemini_lane, "desktop_room", return_value=dict(load=2, cores=16, why=None)), \
                    patch.object(test_process, "under_test", return_value=False), \
                    patch.object(control_snapshot, "use_snapshot", return_value=False), \
                    patch.object(whole_jobs, "read_room", return_value=dict(room)):
                s["machines"] = R.machines_of(dispatch, dict(machine_load_per_core=1, codex_lane=dict(gemini=True)),
                                              None, None, NOW, s["errors"])
            return {r["item"]: r for r in R.plan(s)}["LIST"], s["machines"]

        row, _ = plan_for([])
        check.assertEqual(row["machine"], R.ARCH, row)
        row, _ = plan_for([R.STEVE, R.STEVE])
        check.assertEqual(row["machine"], R.ARCH, row)
        row, _ = plan_for([None])
        check.assertEqual((row["provider"], row["machine"], row["account"]), ("Gemini", R.STEVE, "agy"), row)
        row, _ = plan_for([None, R.STEVE])
        check.assertEqual(row["machine"], R.STEVE, row)
        row, machines = plan_for([None, R.STEVE, R.STEVE])
        check.assertEqual(row["machine"], gemini_lane.WORK_DESKTOP, row)
        check.assertIn("its 2 Gemini slots are full", machines[R.STEVE]["gemini_why"])
        row, _ = plan_for([None], room=dict(why="Gemini CLI or sign-in marker is missing"))
        check.assertEqual(row["machine"], gemini_lane.WORK_DESKTOP, row)
    finally:
        S.set_values(prior, "restore isolated router test store capacity")


def t_unordered_sonnet_offline_tickets_route_to_gemini():
    """RIMMANDRAKE_OPEN_GEMINI_TO_EVERY_SONNET_LEVEL_TICKET_NOT_READ_ONLY: an unordered, not read-only, offline
    Sonnet-class (or unset-model) ticket routes to Gemini when Gemini has room, including checkless tickets as
    check-first whole jobs; offers naming Opus/Fable, blind judge roles, art jobs, reserved jobs and non-offline
    work do not."""
    offers = [
        {"item": "SONNET", "model": "sonnet", "read_only": False, "needs": "offline", "has_check": True},
        {"item": "UNSET", "read_only": False, "needs": "offline", "has_check": False},
        {"item": "SONNET_ID", "model": "claude-sonnet-5-5-high", "read_only": False, "needs": "offline"},
        {"item": "OPUS", "model": "opus", "read_only": False, "needs": "offline"},
        {"item": "FABLE", "model": "claude-fable-5-2", "read_only": False, "needs": "offline"},
        {"item": "JUDGE", "model": "sonnet", "blind_judge": True, "read_only": False, "needs": "offline"},
        {"item": "JUDGE_ROLE", "role": "blind_judge", "read_only": False, "needs": "offline"},
        {"item": "ART_PIC", "picture": True, "read_only": False, "needs": "offline"},
        {"item": "ART_HOME", "home": "game:art-canon", "read_only": False, "needs": "offline"},
        {"item": "RESERVED", "reserved": "codex", "read_only": False, "needs": "offline"},
        {"item": "BRIDGE", "model": "sonnet", "read_only": False, "needs": "bridge"},
    ]
    s = snapshot(offers=offers)
    s["accounts"]["agy"] = dict(meter(71.0), provider="Gemini", stale=False, periods=[], session={})
    rows = {r["item"]: r for r in R.plan(s)}
    check.assertEqual((rows["SONNET"]["provider"], rows["SONNET"]["machine"], rows["SONNET"]["account"]),
                      ("Gemini", R.ARCH, "agy"))
    check.assertEqual((rows["UNSET"]["provider"], rows["UNSET"]["machine"], rows["UNSET"]["account"]),
                      ("Gemini", R.ARCH, "agy"))
    check.assertIn("check-first", rows["UNSET"]["why"])
    check.assertEqual((rows["SONNET_ID"]["provider"], rows["SONNET_ID"]["machine"], rows["SONNET_ID"]["account"]),
                      ("Gemini", R.ARCH, "agy"))
    for iid in ("OPUS", "FABLE", "JUDGE", "JUDGE_ROLE", "BRIDGE"):
        check.assertEqual(rows[iid]["provider"], "Claude", (iid, rows[iid]))
    # Graphics/art and Codex-reserved jobs stay off Gemini and route to Codex (their reserved provider).
    for iid in ("ART_PIC", "ART_HOME", "RESERVED"):
        check.assertEqual(rows[iid]["provider"], "Codex", (iid, rows[iid]))

    # When Gemini's pool is exhausted, unordered Sonnet-class work falls back to Claude.
    s["accounts"]["agy"] = dict(meter(0.0), provider="Gemini", stale=False, periods=[], session={})
    s["offers"] = [offers[0]]
    row, = R.plan(s)
    check.assertEqual(row["provider"], "Claude", row)

    # offer_rows propagates model, blind_judge and art from Workshop status and ledger items.
    items = {}
    for iid, title, home, group, shape in (
        ("W_SONNET", "Fix parser", "pipeline:test", None, None),
        ("W_OPUS", "Design parser", "pipeline:test", None, None),
        ("W_JUDGE", "Judge change", "pipeline:test", None,
         {"parts": [{"name": "p1", "route": {"who": "judge", "ask": "judge it", "resumes": "close"}}]}),
        ("W_ART", "Wire sprite facing", "game:ship", "art", None),
    ):
        it = R.model.Item(iid, 0)
        it.title = title
        it.home = {"home": home, **({"group": group} if group else {})}
        it.shape = shape
        items[iid] = it
    lane = {"items": {
        "W_SONNET": {"decision": "launch", "model": "sonnet"},
        "W_OPUS": {"decision": "launch", "model": "opus"},
        "W_JUDGE": {"decision": "judge", "stage": "ready"},
        "W_ART": {"decision": "launch", "model": "sonnet"},
    }}
    with patch.object(R.MW, "mods", return_value=set()), patch.object(R.order_signals, "prose_text", return_value=""):
        projected = R.offer_rows(items, lane, {}, R.LD.load_cfg(), NOW, {})
    s2 = snapshot(offers=projected)
    s2["accounts"]["agy"] = dict(meter(71.0), provider="Gemini", stale=False, periods=[], session={})
    check.assertEqual({r["item"]: r["provider"] for r in R.plan(s2)},
                      {"W_SONNET": "Gemini", "W_OPUS": "Claude", "W_JUDGE": "Claude", "W_ART": "Codex"})


def t_bundle_is_asked_once():
    """RIMMANDRAKE_ROUTE_WHOLE_BUNDLE_ONCE_NOT_EACH_MEMBER: five offers of one system group into one bundle offer
    and R.plan evaluates and returns one route row for the whole bundle."""
    offers = [
        {"item": "T1", "system": "pipeline:tools", "model": "sonnet", "needs": "offline", "has_check": True},
        {"item": "T2", "system": "pipeline:tools", "model": "opus", "needs": "offline", "has_check": True},
        {"item": "T3", "system": "pipeline:tools", "test_proven": True, "needs": "offline", "has_check": True},
        {"item": "T4", "system": "pipeline:tools", "read_only": True, "needs": "offline", "has_check": True},
        {"item": "T5", "system": "pipeline:tools", "needs": "offline", "has_check": False},
    ]
    s = snapshot(offers=offers)
    s["accounts"]["agy"] = dict(meter(85.0), provider="Gemini", stale=False, periods=[], session={})
    calls = []
    real_route = R._route_offer

    def counting_route(offer, snap, marks=None):
        calls.append(offer["item"])
        return real_route(offer, snap, marks)

    with patch.object(R, "_route_offer", side_effect=counting_route):
        rows = R.plan(s, group_bundles=True)
    check.assertEqual(len(calls), 1, calls)
    check.assertEqual(len(rows), 1, rows)
    check.assertEqual(rows[0]["item"], "T1", rows[0])
    check.assertEqual(R.merge_bundle_offer("pipeline:tools", offers)["model"], "opus")
    check.assertEqual((rows[0]["provider"], rows[0]["model"]), ("Claude", "opus"), rows[0])
    check.assertEqual(rows[0]["system"], "pipeline:tools", rows[0])
    check.assertEqual(rows[0]["members"], ["T1", "T2", "T3", "T4", "T5"], rows[0])
    # Also when snapshot carries pre-grouped bundles with member_offers:
    s_b = snapshot(offers=[])
    s_b["accounts"]["agy"] = dict(meter(85.0), provider="Gemini", stale=False, periods=[], session={})
    s_b["bundles"] = [{"item": "T1", "system": "pipeline:tools", "members": ["T1", "T2", "T3", "T4", "T5"],
                       "member_offers": offers}]
    calls.clear()
    with patch.object(R, "_route_offer", side_effect=counting_route):
        rows_b = R.plan(s_b)
    check.assertEqual(len(calls), 1, calls)
    check.assertEqual(len(rows_b), 1, rows_b)
    check.assertEqual(rows_b[0]["members"], ["T1", "T2", "T3", "T4", "T5"], rows_b[0])


def t_bundle_takes_strictest_need():
    """A bundle takes the strictest need of its members: a bridge member makes the bundle need the bridge;
    a provider-ordered member makes the bundle take that provider; host refusals union across members."""
    # Case 1: one bridge member among offline members forces the whole bundle onto Archmagi (Claude, not Gemini/Steve).
    bridge_offers = [
        {"item": "B1", "system": "pipeline:bridge", "model": "sonnet", "needs": "offline"},
        {"item": "B2", "system": "pipeline:bridge", "model": "sonnet", "needs": "bridge"},
        {"item": "B3", "system": "pipeline:bridge", "model": "sonnet", "needs": "offline"},
    ]
    merged = R.merge_bundle_offer("pipeline:bridge", bridge_offers)
    check.assertEqual(merged["needs"], "bridge", merged)
    s = snapshot(offers=bridge_offers)
    s["accounts"]["agy"] = dict(meter(85.0), provider="Gemini", stale=False, periods=[], session={})
    row, = R.plan(s, group_bundles=True)
    check.assertEqual((row["provider"], row["machine"]), ("Claude", R.ARCH), row)
    check.assertEqual(row["members"], ["B1", "B2", "B3"], row)

    # Case 2: one Codex-ordered member among unordered members makes the whole bundle take Codex.
    codex_offers = [
        {"item": "C1", "system": "pipeline:codex", "needs": "offline"},
        {"item": "C2", "system": "pipeline:codex", "needs": "offline", "provider_order": "codex"},
        {"item": "C3", "system": "pipeline:codex", "needs": "offline"},
    ]
    s_c = snapshot(offers=codex_offers)
    s_c["accounts"]["agy"] = dict(meter(85.0), provider="Gemini", stale=False, periods=[], session={})
    row_c, = R.plan(s_c, group_bundles=True)
    check.assertEqual(row_c["provider"], "Codex", row_c)
    check.assertEqual(row_c["members"], ["C1", "C2", "C3"], row_c)

    # Case 3: one Gemini-ordered member among unordered members makes the whole bundle take Gemini.
    gem_offers = [
        {"item": "G1", "system": "pipeline:gem", "needs": "offline", "model": "opus"},
        {"item": "G2", "system": "pipeline:gem", "needs": "offline", "provider_order": "gemini"},
    ]
    s_g = snapshot(offers=gem_offers)
    s_g["accounts"]["agy"] = dict(meter(85.0), provider="Gemini", stale=False, periods=[], session={})
    row_g, = R.plan(s_g, group_bundles=True)
    check.assertEqual(row_g["provider"], "Gemini", row_g)
    check.assertEqual(row_g["members"], ["G1", "G2"], row_g)

    # Case 4: host refusal on any member applies to the bundle.
    host_offers = [
        {"item": "H1", "system": "pipeline:host", "needs": "offline", "model": "opus"},
        {"item": "H2", "system": "pipeline:host", "needs": "offline", "model": "opus",
         "host_no": {R.STEVE: "tools on Archmagi only"}},
    ]
    s_h = snapshot(offers=host_offers)
    row_h, = R.plan(s_h, group_bundles=True)
    check.assertEqual((row_h["provider"], row_h["machine"]), ("Claude", R.ARCH), row_h)


    # An unordered offline bundle with an Opus member requires Claude even when Gemini has room.
    model_offers = [
        {"item": "M1", "system": "pipeline:model", "model": "sonnet", "needs": "offline"},
        {"item": "M2", "system": "pipeline:model", "model": "opus", "needs": "offline"},
    ]
    s_m = snapshot(offers=model_offers)
    s_m["accounts"]["agy"] = dict(meter(85.0), provider="Gemini", stale=False, periods=[], session={})
    row_m, = R.plan(s_m, group_bundles=True)
    check.assertEqual(row_m["provider"], "Claude", row_m)
    merged = R.merge_bundle_offer("pipeline:model", model_offers)
    check.assertEqual(merged["model"], "opus", merged)


def t_different_orders_never_share_a_bundle():
    """Two members with different provider orders are never put in one bundle; this is the one case that splits."""
    offers = [
        {"item": "G1", "system": "pipeline:tools", "provider_order": "gemini", "needs": "offline"},
        {"item": "G2", "system": "pipeline:tools", "provider_order": "gemini", "needs": "offline"},
        {"item": "G3", "system": "pipeline:tools", "provider_order": "gemini", "needs": "offline"},
        {"item": "C1", "system": "pipeline:tools", "provider_order": "codex", "needs": "offline"},
        {"item": "C2", "system": "pipeline:tools", "provider_order": "codex", "needs": "offline"},
    ]
    grouped = R.group_offers(offers)
    check.assertEqual(len(grouped), 2, grouped)
    by_order = {o["provider_order"]: o["members"] for o in grouped}
    check.assertEqual(by_order, {"gemini": ["G1", "G2", "G3"], "codex": ["C1", "C2"]}, by_order)

    s = snapshot(offers=offers)
    s["accounts"]["agy"] = dict(meter(85.0), provider="Gemini", stale=False, periods=[], session={})
    rows = R.plan(s, group_bundles=True)
    check.assertEqual(len(rows), 2, rows)
    by_prov = {r["provider"]: r["members"] for r in rows}
    check.assertEqual(by_prov, {"Gemini": ["G1", "G2", "G3"], "Codex": ["C1", "C2"]}, by_prov)

    # Legacy codex_only also conflicts with gemini order, and unordered stays separate when two orders conflict.
    mixed = [
        {"item": "M1", "system": "pipeline:mix", "provider_order": "gemini", "needs": "offline"},
        {"item": "M2", "system": "pipeline:mix", "codex_only": True, "needs": "offline"},
        {"item": "M3", "system": "pipeline:mix", "needs": "offline"},
    ]
    g_mix = R.group_offers(mixed)
    check.assertEqual([o["members"] for o in g_mix], [["M1"], ["M2"], ["M3"]], g_mix)


def t_held_member_is_left_out_with_its_reason():
    """A member held by list_dispatch.lane_hold is left out of its bundle and waits alone with its reason."""
    reason = R.CL.DESKTOP_TAKE_WHY
    offers = [
        {"item": "A1", "system": "pipeline:tools", "needs": "offline", "model": "opus"},
        {"item": "A2", "system": "pipeline:tools", "needs": "offline", "model": "opus"},
        {"item": "A3", "system": "pipeline:tools", "needs": "offline", "model": "opus", "lane_hold": reason},
        {"item": "A4", "system": "pipeline:tools", "needs": "offline", "model": "opus"},
        {"item": "A5", "system": "pipeline:tools", "needs": "offline", "model": "opus"},
    ]
    grouped = R.group_offers(offers)
    check.assertEqual(len(grouped), 2, grouped)
    s = snapshot(offers=offers)
    rows = R.plan(s, group_bundles=True)
    check.assertEqual(len(rows), 2, rows)
    by_item = {r["item"]: r for r in rows}
    check.assertEqual(by_item["A1"]["members"], ["A1", "A2", "A4", "A5"], by_item["A1"])
    check.assertEqual(by_item["A1"]["provider"], "Claude", by_item["A1"])
    check.assertIsNone(by_item["A3"]["provider"], by_item["A3"])
    check.assertEqual(by_item["A3"]["why"], reason, by_item["A3"])
    check.assertNotIn("A3", by_item["A1"]["members"])


def t_unbound_lane_is_unchanged():
    """With router.binds off, the lane reads no plan and keeps its exact existing bundle grouping."""
    import tempfile
    import shutil
    import os

    tmp = tempfile.mkdtemp(prefix="selftest_wr_unbound_")
    old_ld = os.environ.get("RM_LIST_DISPATCH_DIR")
    old_wb = os.environ.get("RM_WORK_BUNDLE_DIR")
    os.environ["RM_LIST_DISPATCH_DIR"] = os.path.join(tmp, "ld")
    os.environ["RM_WORK_BUNDLE_DIR"] = os.path.join(tmp, "wb")
    os.makedirs(os.environ["RM_LIST_DISPATCH_DIR"], exist_ok=True)
    os.makedirs(os.environ["RM_WORK_BUNDLE_DIR"], exist_ok=True)
    try:
        items = {
            iid: {
                "state": "open", "effect": "path-has:design/x.md::y", "verdict": "fails", "out": "FAIL",
                "title": "Fix", "mod_work": {"mod": None}, "mod": None, "off": False, "held": False,
                "blocked": False, "wait_until": None, "claimed": None, "home": home, "events": 3,
                "depth": 0, "needs": "offline", **({"provider": prov} if prov else {}),
            }
            for iid, home, prov in (
                ("U1", "pipeline:a", None), ("U2", "pipeline:a", None), ("U3", "pipeline:a", None),
                ("U4", "pipeline:b", None), ("U5", "pipeline:b", None),
                ("UC", "pipeline:a", "codex"),
            )
        }
        cfg = R.LD.load_cfg()
        cfg["codex_lane"] = dict(cfg.get("codex_lane") or {}, enabled=False)
        cfg["claude_pause"] = {"on": False}
        cfg["hosts"] = {}
        cfg["max_live"] = 4
        cfg["bundle_hold_h"] = 0
        facts = {
            "items": items, "runs": {}, "other_live": 0,
            "systems": {i: items[i]["home"] for i in items},
            "bundles_live": {}, "join": {}, "onboard": None,
            "load": 1.0, "cores": 14, "recent": None, "hosts": {}, "pool": None, "games": None,
        }
        fx = {
            "facts": lambda st: facts,
            "account": lambda: (True, ""),
            "router_binds": lambda: False,
            "router_plan": lambda *a: (_ for _ in ()).throw(AssertionError("plan must not be read when unbound")),
            "claude_for_mod_builds": lambda: False,
        }
        rd = R.LD.tick(cfg, False, fx=fx, now=NOW)
        check.assertIs(rd["router"]["binds"], False, rd["router"])
        check.assertEqual(rd["items"]["U1"]["decision"], "would_launch", rd["items"]["U1"])
        check.assertEqual(rd["items"]["U1"]["bundle"]["members"], ["U1", "U2", "U3"], rd["items"]["U1"])
        check.assertEqual(rd["items"]["U2"]["decision"], "bundled", rd["items"]["U2"])
        check.assertEqual(rd["items"]["U3"]["decision"], "bundled", rd["items"]["U3"])
        check.assertEqual(rd["items"]["U4"]["decision"], "would_launch", rd["items"]["U4"])
        check.assertEqual(rd["items"]["U4"]["bundle"]["members"], ["U4", "U5"], rd["items"]["U4"])
        check.assertEqual(rd["items"]["UC"]["decision"], "ordered", rd["items"]["UC"])
    finally:
        if old_ld is None:
            os.environ.pop("RM_LIST_DISPATCH_DIR", None)
        else:
            os.environ["RM_LIST_DISPATCH_DIR"] = old_ld
        if old_wb is None:
            os.environ.pop("RM_WORK_BUNDLE_DIR", None)
        else:
            os.environ["RM_WORK_BUNDLE_DIR"] = old_wb
        shutil.rmtree(tmp, ignore_errors=True)


def t_plan_row_names_model_and_effort():
    """RIMMANDRAKE_ROUTER_NAMES_MODEL_AND_EFFORT_STEP_TWO: every routed plan row carries model and effort from effort.py."""
    import effort as EF

    s = snapshot(offers=[
        {"item": "C_TEST", "provider_order": "claude", "effect": "cmd:python3 src/RimMandrake/rimflow/selftest_a.py", "needs": "offline"},
        {"item": "C_DOC", "provider_order": "claude", "effect": "path-has:design/x.md::y", "needs": "offline"},
        {"item": "G_DEF", "provider_order": "gemini", "needs": "offline"},
        {"item": "G_XH", "provider_order": "gemini", "model": "gemini-4-neon", "effort": "xhigh", "needs": "offline"},
        {"item": "X_DEF", "provider_order": "codex", "needs": "offline"},
        {"item": "X_R2", "provider_order": "codex", "model": "gpt-6.2-sol", "effort": "xhigh", "needs": "offline"},
    ])
    s["accounts"]["agy"] = dict(meter(80.0), provider="Gemini", stale=False, periods=[], session={})
    rows = {r["item"]: r for r in R.plan(s)}
    check.assertEqual((rows["C_TEST"]["provider"], rows["C_TEST"].get("model"), rows["C_TEST"].get("effort")),
                      ("Claude", "sonnet", EF.level("sonnet")))
    check.assertEqual((rows["C_DOC"]["provider"], rows["C_DOC"].get("model"), rows["C_DOC"].get("effort")),
                      ("Claude", "opus", EF.level("opus")))
    gm, ge = EF.route_start("gemini", 1)
    check.assertEqual((rows["G_DEF"]["provider"], rows["G_DEF"].get("model"), rows["G_DEF"].get("effort")),
                      ("Gemini", gm, ge))
    check.assertEqual((rows["G_XH"]["provider"], rows["G_XH"].get("model"), rows["G_XH"].get("effort")),
                      ("Gemini", "gemini-4-neon-xhigh", "xhigh"))
    xm, xe = EF.route_start("codex", 1)
    check.assertEqual((rows["X_DEF"]["provider"], rows["X_DEF"].get("model"), rows["X_DEF"].get("effort")),
                      ("Codex", xm, xe))
    check.assertEqual((rows["X_R2"]["provider"], rows["X_R2"].get("model"), rows["X_R2"].get("effort")),
                      ("Codex", "gpt-6.2-sol", "xhigh"))


def t_first_choice_equals_pick_model():
    """RIMMANDRAKE_ROUTER_NAMES_MODEL_AND_EFFORT_STEP_TWO: first-choice model equals list_dispatch.pick_model."""
    import effort as EF

    cfg = R.LD.load_cfg()
    for effect in (
        "cmd:python3 src/RimMandrake/rimflow/selftest_foo.py",
        "cmd:python3 src/RimMandrake/rimflow/bar_accept.py",
        "path-has:design/x.md::section",
        "cmd:false",
        None,
    ):
        want_m, _ = R.LD.pick_model(cfg, effect)
        want_e = EF.level(want_m)
        s = snapshot(offers=[{"item": "FC", "provider_order": "claude", "effect": effect, "needs": "offline"}])
        row, = R.plan(s)
        check.assertEqual((row["provider"], row.get("model"), row.get("effort")), ("Claude", want_m, want_e), (effect, row))


def t_reservation_is_read_with_its_evidence():
    """RIMMANDRAKE_ROUTER_NAMES_MODEL_AND_EFFORT_STEP_TWO: control-store reservations bind graphics->Codex and
    audio->Gemini and print their evidence on wait or refusal."""
    import control as C
    import control_settings as CS

    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "control.db"
        C.init(p=db)
        CS.migrate("router-reservations", p=db)
        res = R.active_reservations(p=db)
        by_job = {r["job"]: r for r in res}
        check.assertEqual(by_job["graphics"]["provider"], "codex")
        check.assertEqual(by_job["audio"]["provider"], "gemini")
        check.assertTrue(by_job["graphics"]["evidence"] and by_job["graphics"]["date"])
        check.assertTrue(by_job["audio"]["evidence"] and by_job["audio"]["date"])

        # Graphics waits for Codex when Codex is closed and prints the reservation evidence.
        s = snapshot(offers=[
            {"item": "G1", "picture": True, "needs": "offline"},
            {"item": "G_CONFLICT", "picture": True, "provider_order": "claude", "needs": "offline"},
            {"item": "A1", "audio": True, "needs": "offline"},
        ])
        s["reservations"] = res
        s["accounts"]["codex"] = dict(meter(0.0), provider="Codex", line=25.0, stale=False, periods=[])
        s["accounts"]["agy"] = dict(meter(0.0), provider="Gemini", stale=False, periods=[], session={})
        rows = {r["item"]: r for r in R.plan(s)}
        check.assertIsNone(rows["G1"]["provider"], rows["G1"])
        check.assertIn(by_job["graphics"]["evidence"], rows["G1"]["why"])
        check.assertIsNone(rows["G_CONFLICT"]["provider"], rows["G_CONFLICT"])
        check.assertIn(by_job["graphics"]["evidence"], rows["G_CONFLICT"]["why"])
        check.assertIsNone(rows["A1"]["provider"], rows["A1"])
        check.assertIn(by_job["audio"]["evidence"], rows["A1"]["why"])


def t_unknown_model_is_never_guessed():
    """An unknown model or effort prints valid model names and starts nothing."""
    import effort as EF

    s = snapshot(offers=[
        {"item": "U_CLAUDE", "provider_order": "claude", "model": "haiku-bogus", "needs": "offline"},
        {"item": "U_GEMINI", "provider_order": "gemini", "model": "gemini-99-bogus", "needs": "offline"},
        {"item": "U_CODEX", "provider_order": "codex", "model": "gpt-99-bogus", "needs": "offline"},
        {"item": "U_EFFORT", "provider_order": "codex", "model": "gpt-6.2-sol", "effort": "bogus", "needs": "offline"},
        {"item": "OK_CLAUDE", "provider_order": "claude", "model": "sonnet", "needs": "offline"},
    ])
    rows = {r["item"]: r for r in R.plan(s)}
    for iid, prov in (("U_CLAUDE", "claude"), ("U_GEMINI", "gemini"), ("U_CODEX", "codex"), ("U_EFFORT", "codex")):
        check.assertIsNone(rows[iid]["provider"], (iid, rows[iid]))
        check.assertIsNone(rows[iid].get("model"), (iid, rows[iid]))
        check.assertIsNone(rows[iid].get("effort"), (iid, rows[iid]))
        for valid in EF.known_models(prov):
            check.assertIn(valid, rows[iid]["why"], (iid, valid, rows[iid]["why"]))
    # Stays green: known model routes cleanly.
    check.assertEqual((rows["OK_CLAUDE"]["provider"], rows["OK_CLAUDE"].get("model"), rows["OK_CLAUDE"].get("effort")),
                      ("Claude", "sonnet", "high"))


def t_climb_route_beats_first_choice():
    """RIMMANDRAKE_ROUTER_NAMES_MODEL_AND_EFFORT_STEP_TWO: a pending climb route beats the first-choice pick_model."""
    s = snapshot(offers=[{
        "item": "CLIMB_WINS",
        "effect": "cmd:python3 src/RimMandrake/rimflow/selftest_a.py",  # first choice would be sonnet/high
        "needs": "offline",
        "routes_tried": ["claude/sonnet/high", "claude/opus/xhigh"],
        "climb": {"at": NOW - 60, "step": "model", "to": "claude/opus/xhigh", "why": "check failed"},
    }])
    row, = R.plan(s)
    check.assertEqual((row["provider"], row.get("model"), row.get("effort")), ("Claude", "opus", "xhigh"), row)


def t_read_only_reads_follow_gemini_first_setting():
    """RIMMANDRAKE_ROUTE_READ_ONLY_READS_TO_GEMINI_IN_PLAN: unordered offline read-only reads follow
    ticket_lane.codex_lane.gemini_first when Gemini is open in the account plan, and keep today's
    placement when the setting is off or Gemini is closed."""
    offer = {"item": "READ_OPUS", "read_only": True, "model": "opus", "needs": "offline", "has_check": True}
    s_on = snapshot(offers=[offer])
    s_on["accounts"]["agy"] = dict(meter(85.0), provider="Gemini", line=60.0, stale=False, periods=[], session={})
    with patch.object(R.CL, "gemini_first_on", return_value=(True, "on")):
        row, = R.plan(s_on)
        check.assertEqual((row["provider"], row["machine"], row["account"]), ("Gemini", R.ARCH, "agy"), row)

    # Setting off: keeps today's placement (Claude for model='opus').
    with patch.object(R.CL, "gemini_first_on", return_value=(False, "off")):
        row_off, = R.plan(s_on)
        check.assertEqual(row_off["provider"], "Claude", row_off)

    # Gemini closed at/under its account-plan leave line: keeps today's placement.
    s_closed = snapshot(offers=[offer])
    s_closed["accounts"]["agy"] = dict(meter(50.0), provider="Gemini", line=60.0, stale=False, periods=[], session={})
    with patch.object(R.CL, "gemini_first_on", return_value=(True, "on")):
        row_closed, = R.plan(s_closed)
        check.assertEqual(row_closed["provider"], "Claude", row_closed)

    # Gemini closed with no active step in the account plan: keeps today's placement.
    s_nostep = snapshot(offers=[offer])
    s_nostep["accounts"]["agy"] = dict(meter(85.0), provider="Gemini", line=None,
                                       line_note="no active plan step", stale=False, periods=[], session={})
    with patch.object(R.CL, "gemini_first_on", return_value=(True, "on")):
        row_nostep, = R.plan(s_nostep)
        check.assertEqual(row_nostep["provider"], "Claude", row_nostep)


def t_read_only_read_waits_when_gemini_slots_are_full():
    """RIMMANDRAKE_FIX_ROUTER_PLAN_READS_WAIT_WHEN_GEMINI_FULL: with gemini_first on and Gemini open in the account plan,
    a read that no Gemini machine can take now waits with the cause named; it is never placed on Claude."""
    offer = {"item": "READ_OPUS", "read_only": True, "model": "opus", "needs": "offline", "has_check": True}
    snap = snapshot(offers=[offer])
    snap["accounts"]["agy"] = dict(meter(85.0), provider="Gemini", line=60.0, stale=False, periods=[], session={})
    snap["machines"]["Archmagi"]["gemini_why"] = "its 4 Gemini slots are full"
    with patch.object(R.CL, "gemini_first_on", return_value=(True, "on")):
        row, = R.plan(snap)
        check.assertIsNone(row["provider"], row)
        check.assertIn("its 4 Gemini slots are full", row["why"], row)
    with patch.object(R.CL, "gemini_first_on", return_value=(False, "off")):     # setting off: today's placement
        row_off, = R.plan(snap)
        check.assertEqual(row_off["provider"], "Claude", row_off)


def t_claude_start_pause_is_a_plan_wait():
    """RIMMANDRAKE_FIX_ROUTER_PLAN_READS_WAIT_WHEN_GEMINI_FULL: while the lane's Claude start pause is on, no plan row
    names Claude and the wait names the pause; with the pause off the account plan alone decides."""
    offer = {"item": "WRITE_OPUS", "read_only": False, "model": "opus", "needs": "offline"}
    snap = snapshot(offers=[offer])
    why = R.claude_pause_of({"claude_pause": {"on": True, "reason": "fixture"}})
    check.assertIn("Claude start pause: on (fixture", why)
    for name in ("Archmagi", "SteveDesktop"):
        snap["machines"][name]["claude_pause"] = why
    row, = R.plan(snap)
    check.assertIsNone(row["provider"], row)
    check.assertIn("Claude start pause", row["why"], row)
    closed_snap = copy.deepcopy(snap)
    for name in ("Archmagi", "SteveDesktop"):
        closed_snap["machines"][name].update(gate=False, gate_why="account plan closed")
    closed_row, = R.plan(closed_snap)
    check.assertIsNone(closed_row["provider"], closed_row)
    check.assertIn("Claude start pause", closed_row["why"], closed_row)
    check.assertNotIn("account plan closed", closed_row["why"], closed_row)
    for bad_on in ("", 0, None, "false"):
        bad_why = R.claude_pause_of({"claude_pause": {"on": bad_on}})
        check.assertTrue(bad_why and "Claude start pause" in bad_why, (bad_on, bad_why))
    check.assertIsNone(R.claude_pause_of({"claude_pause": {"on": False}}))
    check.assertEqual(R.plan(snapshot(offers=[offer]))[0]["provider"], "Claude")


def t_a_claude_wait_names_each_machines_cause_not_the_account():
    """RIMMANDRAKE_FIND_WHY_STEVEDESKTOP_IDLES_WHILE_TICKETS_WAIT: 14 startable tickets waited from 12:00 to 12:45 PM PST
    on 2026-12-13 under the plan text 'wait for a Claude host with room on its plan account' while the real causes were
    a full Claude slot count on SteveDesktop and the load line on Archmagi; demand_line read that text as 'wait for an
    account reset'. An unpinned Claude offer that no host takes names each machine's own cause. An account that is at
    its line still reads as the account."""
    offer = {"item": "WRITE_OPUS", "read_only": False, "model": "opus", "needs": "offline"}
    snap = snapshot(offers=[offer])
    snap["machines"]["Archmagi"].update(load_open=False, load_why="Archmagi: 1.30 per CPU (load 18.2, 14 CPUs) is at or over the machine's line")
    snap["machines"]["SteveDesktop"]["free_slots"] = 0
    row, = R.plan(snap)
    check.assertIsNone(row["provider"], row)
    check.assertNotIn("plan account", row["why"], row)
    check.assertIn("Guardian: no free Claude slots", row["why"], row)
    check.assertIn("Archmagi: 1.30 per CPU", row["why"], row)
    # stays green: an account at its line is still said as the account
    spent = snapshot(offers=[offer])
    spent["accounts"]["steven"]["left"] = 10
    row, = R.plan(spent)
    check.assertIsNone(row["provider"], row)
    check.assertIn("account steven is at its line", row["why"], row)
    # stays green: a host with room still takes it
    check.assertEqual(R.plan(snapshot(offers=[offer]))[0]["provider"], "Claude")


def t_long_work_prefers_gemini_or_codex_near_claude_switch():
    """RIMMANDRAKE_PREFER_CODEX_GEMINI_NEAR_CLAUDE_RESET_WORK_SURVIVES: in the hour before a planned Claude account
    switch, unordered offline long work starts on Gemini (native agy pool only, never agy claude+gpt) or Codex
    (only above its leave line with fresh meter and free slot), falling back to Claude when neither has room."""
    check.assertEqual(R.PLANNED_SWITCH_WINDOW_S, 3600)

    # 1. planned_claude_switch reads account_plan.decide / week_ahead on real plan data.
    plan = copy.deepcopy(R.AP.first_plan())
    acct_a, acct_b = R.AP.claude_accounts(plan)[:2]
    plan["steps"] = [
        {"name": acct_a, "use": acct_a, "leave": 50},
        {"name": acct_b, "use": acct_b, "leave": 10},
    ]
    def _row(left, reset_at=RESET):
        return {
            "source": "MEASURED", "week_pct_left": left, "week_resets_at": R.AP.iso(reset_at),
            "age_min": 2.0, "stale": False,
        }
    frame_near = {
        "now": NOW, "live": acct_a, "burn_h": 2.0, "burn_live": {"rate": 2.0, "stale": False}, "entry": {},
        "rows": {acct_a: _row(51.5), acct_b: _row(80.0)},  # 1.5 pts at 2 pts/h -> switch in <= 1 h
        "state": {}, "markers": {}, "runs": [], "notice": {},
    }
    sw_near = R.planned_claude_switch(plan, frame_near, NOW)
    check.assertIsNotNone(sw_near)
    check.assertEqual((sw_near["from"], sw_near["to"]), (acct_a, acct_b), sw_near)
    check.assertTrue(0 <= sw_near["at"] - NOW <= R.PLANNED_SWITCH_WINDOW_S, sw_near)

    frame_far = dict(frame_near, rows={acct_a: _row(60.0), acct_b: _row(80.0)})  # 10 pts at 2 pts/h -> 5 h away
    sw_far = R.planned_claude_switch(plan, frame_far, NOW)
    check.assertIsNotNone(sw_far)
    check.assertGreater(sw_far["at"] - NOW, R.PLANNED_SWITCH_WINDOW_S, sw_far)

    frame_unmeasured = dict(frame_near, burn_h=None, burn_live=None)
    check.assertIsNone(R.planned_claude_switch(plan, frame_unmeasured, NOW))

    plan_held = copy.deepcopy(plan)
    plan_held["holds"] = [{"id": "h1", "at": R.AP.iso(NOW - 60), "ends": R.AP.iso(NOW + 7200), "why": "fixture hold"}]
    check.assertIsNone(R.planned_claude_switch(plan_held, frame_near, NOW))

    frame_at_line = dict(frame_near, rows={acct_a: _row(50.0), acct_b: _row(80.0)})
    sw_now = R.planned_claude_switch(plan, frame_at_line, NOW)
    check.assertIsNotNone(sw_now)
    check.assertEqual((sw_now["at"], sw_now["from"], sw_now["to"]), (NOW, acct_a, acct_b), sw_now)

    # 2. Inside the hour before a planned switch: long offline Opus work goes to native Gemini (agy) first.
    long_opus = {"item": "LONG_OPUS", "model": "opus", "read_only": False, "needs": "offline"}
    s = snapshot(offers=[long_opus])
    live_acct = s["machines"][R.ARCH]["live_account"]
    sw = {"at": NOW + 1800, "from": live_acct, "to": "next_claude", "why": "its step is finished"}
    s["planned_claude_switch"] = sw
    s["accounts"]["agy"] = dict(meter(75.0), provider="Gemini", line=40.0, stale=False, periods=[], session={})
    s["accounts"]["agy claude+gpt"] = dict(meter(10.0), provider="Claude", stale=False, periods=[],
                                           session={"closed_until": NOW + 7200})
    row, = R.plan(s)
    check.assertEqual((row["provider"], row["machine"], row["account"]), ("Gemini", R.ARCH, "agy"), row)
    check.assertTrue(str(row.get("model") or "").startswith("gemini-"), row)
    check.assertIn("planned Claude switch", row["why"], row)

    # 3. Limit B (agy 5-hour pool exhausted or agy at leave line or Gemini slots full): falls over to Codex,
    # never touching agy claude+gpt.
    for label, mutate in (
        ("5h_closed", lambda snap: snap["accounts"]["agy"].update(session={"closed_until": NOW + 7200})),
        ("at_line", lambda snap: snap["accounts"]["agy"].update(left=40.0, line=40.0)),
        ("slots_full", lambda snap: snap["machines"][R.ARCH].update(gemini_why="its 4 Gemini slots are full")),
    ):
        s_cx = copy.deepcopy(s)
        mutate(s_cx)
        row_cx, = R.plan(s_cx)
        check.assertEqual((row_cx["provider"], row_cx["machine"], row_cx["account"]), ("Codex", R.ARCH, "codex"),
                          (label, row_cx))
        check.assertIn("planned Claude switch", row_cx["why"], (label, row_cx))

    # Sonnet/unset long work also falls over to Codex instead of the switching Claude account when Gemini is closed.
    s_sonnet = copy.deepcopy(s)
    s_sonnet["offers"] = [{"item": "LONG_SONNET", "model": "sonnet", "read_only": False, "needs": "offline"}]
    s_sonnet["accounts"]["agy"]["session"] = {"closed_until": NOW + 7200}
    row_sn, = R.plan(s_sonnet)
    check.assertEqual((row_sn["provider"], row_sn["account"]), ("Codex", "codex"), row_sn)

    # 4. Limit A (Codex stale/unmeasured, at/under leave line, or 0 free slots) + Gemini closed: falls back to Claude.
    for label, mutate in (
        ("codex_stale", lambda snap: snap["accounts"]["codex"].update(stale=True, left=None, state="ESTIMATE")),
        ("codex_at_line", lambda snap: snap["accounts"]["codex"].update(left=25.0, line=25.0)),
        ("codex_full", lambda snap: snap["lanes"]["Codex"]["slots"].update(build=0)),
    ):
        s_fb = copy.deepcopy(s)
        s_fb["accounts"]["agy"]["session"] = {"closed_until": NOW + 7200}
        mutate(s_fb)
        row_fb, = R.plan(s_fb)
        check.assertEqual(row_fb["provider"], "Claude", (label, row_fb))

    # 5. Exclusions stay on Claude even inside the 1-hour switch window.
    exclusions = [
        {"item": "ORD_CLAUDE", "model": "opus", "provider_order": "claude", "needs": "offline"},
        {"item": "KEEP_OPUS", "model": "opus", "keep_model": True, "needs": "offline"},
        {"item": "BRIDGE", "model": "opus", "needs": "bridge"},
        {"item": "JUDGE", "model": "opus", "blind_judge": True, "needs": "offline"},
        {"item": "AFTER_GEM", "model": "opus", "after_gemini": True, "needs": "offline"},
        {"item": "FABLE", "model": "claude-fable-5-2", "needs": "offline"},
        {"item": "SHORT_OPUS", "model": "opus", "short": True, "needs": "offline"},
        {"item": "PIN_SESS", "model": "opus", "pin_session": "sess-1", "needs": "offline"},
    ]
    s_ex = copy.deepcopy(s)
    s_ex["offers"] = exclusions
    rows_ex = {r["item"]: r for r in R.plan(s_ex)}
    for ex in exclusions:
        check.assertEqual(rows_ex[ex["item"]]["provider"], "Claude", (ex["item"], rows_ex[ex["item"]]))

    # 6. Outside the 1-hour window (or past switch, or unaffected Claude host on another account): stays on Claude.
    for label, sw_val in (
        ("over_hour", {"at": NOW + 3601, "from": live_acct, "to": "next_claude", "why": "later"}),
        ("past", {"at": NOW - 60, "from": live_acct, "to": "next_claude", "why": "stale"}),
        ("none", None),
    ):
        s_out = copy.deepcopy(s)
        s_out["planned_claude_switch"] = sw_val
        row_out, = R.plan(s_out)
        check.assertEqual(row_out["provider"], "Claude", (label, row_out))

    s_other = copy.deepcopy(s)
    s_other["accounts"]["other_claude"] = dict(meter(60.0), provider="Claude", line=10.0, stale=False, periods=[])
    s_other["machines"][R.STEVE] = host("other_claude")
    row_other, = R.plan(s_other)
    check.assertEqual((row_other["provider"], row_other["machine"], row_other["account"]),
                      ("Claude", R.STEVE, "other_claude"), row_other)

    # 7. collect() carries planned_claude_switch from the account plan onto the snapshot.
    with fixture_collection(), patch.object(R, "planned_claude_switch", return_value=sw):
        collected = R.collect()
    check.assertEqual(collected.get("planned_claude_switch"), sw)


def t_a_long_tick_does_not_close_a_host_to_a_hand_launch():
    """2026-12-12: the ticket lane's tick started 17 Codex jobs one after another and ended 21.5 min after it read each
    host's room, so its published reading was older than AP.NOTICE_FRESH_S when it landed and when the next one landed.
    Every hand launch was refused "Claude slot reading is stale" for over 40 min while SteveDesktop had a free slot
    (the user's walk fixes waited). A stale row of a remote host is read from the host for the route, once; when that
    read fails the row stays stale."""
    import gemini_lane

    cfg = dict(machine_load_per_core=1.25, hosts={R.STEVE: dict(max_live=6, min_left_pct=5)})
    old = NOW - R.AP.NOTICE_FRESH_S - 300
    read_then = {R.STEVE: dict(live=6, left=80.0, left_why=None, pool_more=484, pool_why=None, account="steven", gate=True,
                               gate_why="yes", load=5.5, cores=18, load_why=None)}
    facts = dict(items={}, runs={}, load=4.0, cores=14, hosts=read_then)
    dispatch = dict(at=old, machines=R.LD.machine_reading(cfg, facts))
    fresh = {R.STEVE: dict(read_then[R.STEVE], live=4)}

    def run(reply):
        errors, reads = {}, []

        def read(c, live):
            reads.append(dict(live))
            if isinstance(reply, Exception):
                raise reply
            return reply
        with patch.object(R.LD, "load_now", return_value=R.PR.value(4.0)), \
                patch.object(R.LD, "host_facts", side_effect=read), \
                patch.object(R.LD, "own_live_now", return_value=R.PR.could_not_look("the records folder is gone")), \
                patch.object(R, "object_file", return_value=dict(account="steven", at=R.AP.iso(NOW))), \
                patch.object(R, "gemini_account", return_value=R.PR.empty()), \
                patch.object(R.CL, "saved_status", return_value={"items": {}}), \
                patch.object(R.CL, "desktop_landed", return_value={}), \
                patch.object(gemini_lane, "desktop_room", return_value=dict(why="worker offline")):
            return R.machines_of(dispatch, cfg, {"live": "steven"}, None, NOW, errors), errors, reads

    machines, errors, reads = run(fresh)
    check.assertEqual(len(reads), 1, reads)
    check.assertIs(machines[R.STEVE]["slots_stale"], False, machines[R.STEVE])
    check.assertEqual(machines[R.STEVE]["free_slots"], 2, machines[R.STEVE])
    check.assertEqual(machines[R.STEVE]["slots_at"], NOW, machines[R.STEVE])
    check.assertIs(machines[R.ARCH]["slots_stale"], True, machines[R.ARCH])     # its own read failed: it stays stale
    s = snapshot()
    s["machines"] = machines
    offer = dict(item="HAND_STEVE", kind="hand_launch", needs="offline", provider_order="claude",
                 model="sonnet", pins=dict(machine=R.STEVE))
    routed = R._route_offer(offer, s)
    check.assertEqual((routed["provider"], routed["machine"]), ("Claude", R.STEVE), routed)

    # the host cannot be read now: the row stays stale and says so
    machines, errors, reads = run(OSError("ssh: connect to host stevedesktop-wsl: timed out"))
    check.assertEqual(len(reads), 1, reads)
    check.assertIs(machines[R.STEVE]["slots_stale"], True, machines[R.STEVE])
    check.assertEqual(machines[R.STEVE]["slots_at"], old, machines[R.STEVE])


    # The tick has published fresh room while its prior ticket rows retain their older date.
    dispatch["machines_at"] = NOW
    machines, errors, reads = run(OSError("fresh published room needs no remote read"))
    check.assertEqual(reads, [], reads)
    for name in (R.ARCH, R.STEVE):
        check.assertIs(machines[name]["slots_stale"], False, machines[name])
        check.assertEqual(machines[name]["slots_at"], NOW, machines[name])
    check.assertNotIn("(last tick, stale)", R.render(dict(snapshot(), machines=machines)))
    # A newer ticket date must not make older machine facts fresh.
    dispatch.update(at=NOW, machines_at=old)
    machines, errors, reads = run(fresh)
    check.assertEqual(len(reads), 1, reads)
    check.assertIs(machines[R.ARCH]["slots_stale"], True, machines[R.ARCH])
    stale_page = R.render(dict(snapshot(), machines=machines))
    arch_line = next(line for line in stale_page.splitlines() if line.startswith(f"- {R.ARCH} "))
    check.assertIn("(last tick, stale)", arch_line)


def t_a_long_tick_does_not_close_this_machine_to_a_hand_launch():
    """2026-12-24: a list tick spent 15.5 min on two queued launches before it published its room, so Archmagi's row of
    the tick before was older than AP.NOTICE_FRESH_S and two hand launches were queued "Archmagi: Claude slot reading is
    stale" while the machine had room. The stale row of this machine is counted again from its run records, once; the
    count is the count of now (a full one refuses); a count that cannot be made leaves the row stale."""
    import gemini_lane

    cfg = dict(machine_load_per_core=1.25, max_live=2, hosts={})
    old = NOW - R.AP.NOTICE_FRESH_S - 300
    facts = dict(items={"LANE_ITEM": {"effect": "true"}, "OTHER_ITEM": {}}, runs={}, load=4.0, cores=14, hosts={})
    dispatch = dict(at=old, machines=R.LD.machine_reading(cfg, facts))
    check.assertEqual(dispatch["machines"][R.ARCH].get("slot_items"), ["LANE_ITEM"], dispatch["machines"][R.ARCH])

    def run(reply):
        errors, reads = {}, []
        with patch.object(R.LD, "load_now", return_value=R.PR.value(4.0)), \
                patch.object(R.LD, "own_live_now", side_effect=lambda ids, since: reads.append((ids, since)) or reply), \
                patch.object(R.AP, "can_use", return_value=(R.AP.OK, "yes")), \
                patch.object(R, "object_file", return_value=dict(account="steven", at=R.AP.iso(NOW))), \
                patch.object(R, "gemini_account", return_value=R.PR.empty()), \
                patch.object(R.CL, "saved_status", return_value={"items": {}}), \
                patch.object(R.CL, "desktop_landed", return_value={}), \
                patch.object(gemini_lane, "desktop_room", return_value=dict(why="worker offline")):
            return R.machines_of(dispatch, cfg, {"live": "steven"}, {"accounts": {}}, NOW, errors), errors, reads

    def route(machines):
        s = snapshot()
        s["machines"] = dict(s["machines"], **{R.ARCH: machines[R.ARCH]})
        return R._route_offer(dict(item="HAND_ARCH", kind="hand_launch", needs="offline", provider_order="claude",
                                   model="sonnet", pins=dict(machine=R.ARCH)), s)

    machines, errors, reads = run(R.PR.value(1))
    arch = machines[R.ARCH]
    check.assertEqual(reads, [(["LANE_ITEM"], old)], reads)
    check.assertEqual((arch["slots_stale"], arch["live"], arch["free_slots"], arch["slots_at"]), (False, 1, 1, NOW), arch)
    routed = route(machines)
    check.assertEqual((routed["provider"], routed["machine"]), ("Claude", R.ARCH), routed)

    # the machine filled up since the tick's reading: no start on the old count
    machines, errors, reads = run(R.PR.value(2))
    check.assertEqual(machines[R.ARCH]["free_slots"], 0, machines[R.ARCH])
    routed = route(machines)
    check.assertIsNone(routed.get("machine"), routed)
    check.assertIn("no free Claude slots", str(routed), routed)

    # the records cannot be counted: the row stays stale, with its cause
    machines, errors, reads = run(R.PR.could_not_look("the run-record folder could not be listed"))
    check.assertEqual((machines[R.ARCH]["slots_stale"], machines[R.ARCH]["slots_at"]), (True, old), machines[R.ARCH])
    check.assertTrue(any("could not be listed" in v for v in errors.values()), errors)

    # a fresh reading is not counted again
    dispatch["machines_at"] = NOW
    machines, errors, reads = run(R.PR.value(2))
    check.assertEqual((reads, machines[R.ARCH]["free_slots"]), ([], 2), reads)


t_room_freshness_uses_machine_time = t_a_long_tick_does_not_close_a_host_to_a_hand_launch


def t_lane_off_does_not_close_a_host_to_a_hand_launch():
    """2026-12-11: with the ticket lane switched off, the tick stopped reading each host's launch room
    (list_dispatch.host_facts_unread, a waste fix of that day) and published gate None with "launch room is not read".
    The router read that row for a hand launch and refused every launch pinned to SteveDesktop ("account system gate
    not read"), so the machine stood idle. A row that is unread only because the lane is off is read from the host for
    the route; a row that is unread for another cause stays unread."""
    import gemini_lane

    cfg = dict(machine_load_per_core=1.25, hosts={R.STEVE: dict(max_live=6, min_left_pct=5)})
    why = "the ticket lane is switched off (OFF (family:list_dispatch)): %s" % R.LD.ROOM_NOT_READ
    facts = dict(items={}, runs={}, load=4.0, cores=14, hosts=R.LD.host_facts_unread(cfg, {}, why))
    dispatch = dict(at=NOW, machines=R.LD.machine_reading(cfg, facts))
    fresh = {R.STEVE: dict(live=1, left=80.0, left_why=None, pool_more=484, pool_why=None, account="steven", gate=True,
                           gate_why="yes", load=5.5, cores=18, load_why=None)}

    def run(dispatch, reads):
        errors = {}
        with patch.object(R.LD, "load_now", return_value=R.PR.value(4.0)), \
                patch.object(R.LD, "host_facts", side_effect=lambda c, live: (reads.append(dict(live)) or fresh)), \
                patch.object(R, "object_file", return_value=dict(account="steven", at=R.AP.iso(NOW))), \
                patch.object(R, "gemini_account", return_value=R.PR.empty()), \
                patch.object(R.CL, "saved_status", return_value={"items": {}}), \
                patch.object(R.CL, "desktop_landed", return_value={}), \
                patch.object(gemini_lane, "desktop_room", return_value=dict(why="worker offline")):
            return R.machines_of(dispatch, cfg, {"live": "steven"}, None, NOW, errors), errors

    reads = []
    machines, errors = run(dispatch, reads)
    check.assertEqual(len(reads), 1, reads)
    check.assertIs(machines[R.STEVE]["gate"], True, machines[R.STEVE])
    check.assertEqual(machines[R.STEVE]["free_slots"], 5, machines[R.STEVE])
    check.assertNotIn(f"{R.STEVE} account gate", errors, errors)
    s = snapshot()
    s["machines"] = machines
    offer = dict(item="HAND_STEVE", kind="hand_launch", needs="offline", provider_order="claude",
                 model="sonnet", pins=dict(machine=R.STEVE))
    routed = R._route_offer(offer, s)
    check.assertEqual((routed["provider"], routed["machine"]), ("Claude", R.STEVE), routed)

    # unread for another cause (the host could not be reached): no second read, the gate stays unread
    other = dict(at=NOW, machines=R.LD.machine_reading(cfg, dict(items={}, runs={}, load=4.0, cores=14, hosts={
        R.STEVE: dict(live=None, left=None, pool_more=None, gate=None, gate_why="TimeoutExpired: ssh")})))
    reads = []
    machines, errors = run(other, reads)
    check.assertEqual(reads, [], reads)
    check.assertIsNone(machines[R.STEVE]["gate"], machines[R.STEVE])


def t_a_model_with_its_own_meter_goes_where_that_meter_has_room():
    """The promise's own test in this file, on the router's plain offer; the launch itself and the launcher's binding are
    in selftest_model_account.py. The readings of 2026-12-24 5:58 PM PST: steven live at 0% Fable, system at 81%."""
    import selftest_model_account as MA

    def placed(model, snap):
        return R._route_offer({"item": "X", "needs": "offline", "model": model, "provider_order": "claude"}, snap)
    got = placed("claude-fable-5-2", MA._world())
    assert (got["provider"], got["account"]) == ("Claude", "system") and "steven 0%" in got["why"], got
    assert placed("claude-opus-5-6", MA._world())["account"] == "steven"
    assert placed("claude-fable-5-2", MA._world(fable={"steven": None}))["account"] == "steven"
    none = placed("claude-fable-5-2", MA._world(fable={"system": 0.0, "lukas": 0.0}))
    assert none["provider"] is None and all(a + " 0%" in none["why"] for a in ("steven", "system", "lukas")), none


def t_hand_launch_is_offered_only_claude():
    """The promise's own test in this file; the launch itself (no --model, a router world that names Gemini) is in
    selftest_hand_launch_routes_claude_only.py. The request detached_helper sends orders Claude, so the router names
    no model that the Claude-only launcher refuses."""
    import argparse
    import detached_helper as DH

    s = snapshot(offers=[])
    s["accounts"]["agy"] = dict(meter(71.0), provider="Gemini", stale=False, periods=[], session={})
    plain = R.route_start({"item": "X", "kind": "hand_launch", "needs": "offline"}, snapshot=s, binds=True,
                          holds=lambda _m: None, stops=lambda _s: None)
    check.assertEqual(plain["provider"], "Gemini", plain)
    seen = []
    fx = {"router_binds": lambda: True, "on_stevedesktop": False,
          "router_route": lambda req: seen.append(req) or R.route_start(req, snapshot=s, binds=True,
                                                                        holds=lambda _m: None, stops=lambda _s: None)}
    args = argparse.Namespace(item="X", host=None, resume=None, model=None, effort=None, despite_off=None,
                              ordered_fix=None, despite_load=None, by_program=None)
    out = DH.route_hand_launch(args, {}, model_stated=False, router_fx=fx)
    check.assertEqual(seen[0]["provider_order"], "claude")
    check.assertTrue(out["ok"], out)
    check.assertEqual(out["route"]["provider"], "Claude", out)


def t_a_codex_burst_goes_to_the_machine_with_more_room():
    """The promise's own test in this file; the lane tick with 21 offers is
    selftest_codex_lane.py::t_a_burst_of_codex_sends_spreads_over_both_machines."""
    cfg = {"hosts": {R.STEVE: {}}, "machine_load_per_core": 1.25}
    facts = {"load": 2.0, "cores": 14, "hosts": {R.STEVE: {"codex": {"tools": True, "load": 3.0, "cores": 18,
                                                                       "pool": True}}}}
    placed = {}
    for _ in range(21):
        host, _why = R.workshop_host("codex", cfg, facts, {"needs": "offline"}, placed)
        placed[host or R.ARCH] = placed.get(host or R.ARCH, 0) + 1
    check.assertTrue(placed.get(R.STEVE) and placed.get(R.ARCH), placed)
    check.assertLessEqual(abs(placed[R.STEVE] - placed[R.ARCH]), 4, placed)


def t_reachable_machine_carries_load_and_line():
    """RIMMANDRAKE_FIND_WHY_ROUTER_READS_NO_LOAD_ON_STEVEDESKTOP: SteveDesktop's machine row carries numeric load and
    load_line (from live host_load when not under test, or from dispatch machine_reading / codex fallback), so a pinned
    hand launch under waiting_policy is admitted rather than refused 'COULD NOT LOOK: machine load or machine line'."""
    import control as C
    import control_snapshot
    import gemini_lane
    import test_process
    import whole_jobs

    cfg = dict(machine_load_per_core=1.25, hosts={R.STEVE: dict(max_live=6, min_left_pct=5)})
    # 1. End-to-end from list_dispatch.machine_reading -> work_router.machines_of -> _route_offer under waiting_policy.
    facts = dict(items={}, runs={}, load=4.0, cores=14,
                 hosts={R.STEVE: dict(live=0, left=80.0, pool_more=3, account="steven", gate=True,
                                      gate_why="yes", load=5.5, cores=18)})
    dispatch = dict(at=NOW, machines=R.LD.machine_reading(cfg, facts))
    errors = {}
    with patch.object(R.LD, "load_now", return_value=R.PR.value(4.0)), \
            patch.object(R, "object_file", return_value=dict(account="steven", at=R.AP.iso(NOW))), \
            patch.object(R, "gemini_account", return_value=R.PR.empty()), \
            patch.object(R.CL, "saved_status", return_value={"items": {}}), \
            patch.object(R.CL, "desktop_landed", return_value={}), \
            patch.object(gemini_lane, "desktop_room", return_value=dict(why="worker offline")):
        machines = R.machines_of(dispatch, cfg, {"live": "steven"}, None, NOW, errors)
    check.assertEqual(machines[R.STEVE]["load"], 5.5, machines[R.STEVE])
    check.assertEqual(machines[R.STEVE]["load_line"], 22.5, machines[R.STEVE])
    check.assertTrue(machines[R.STEVE]["load_open"], machines[R.STEVE])
    check.assertNotIn(f"{R.STEVE} load", errors, errors)

    # Under waiting_policy enabled, a hand launch pinned to SteveDesktop is admitted (never COULD NOT LOOK).
    s = snapshot()
    s["machines"] = machines
    s["waiting_policy"] = dict(enabled=True, c_share=0.88, d_share=0.79, e_share=0.58, freeze_wait_s=300.0)
    offer = dict(item="HAND_STEVE", kind="hand_launch", needs="offline", provider_order="claude",
                 model="opus", pins=dict(machine=R.STEVE))
    routed = R._route_offer(offer, s)
    check.assertEqual((routed["provider"], routed["machine"]), ("Claude", R.STEVE), routed)

    # 2. Even when reading.json (dispatch) lacks SteveDesktop load/cores/machine_line, live machines_of reads host_load.
    stale_dispatch = dict(at=NOW, machines={R.ARCH: dict(live=0, max_live=2, cores=14, machine_line=17.5),
                                            R.STEVE: dict(live=2, max_live=6, gate=True, gate_why="yes")})
    errors_live = {}
    with patch.object(R.LD, "load_now", return_value=R.PR.value(4.0)), \
            patch.object(R.LD, "host_load", return_value=R.PR.value({"load": 6.25, "cores": 18})), \
            patch.object(R, "object_file", return_value=dict(account="steven", at=R.AP.iso(NOW))), \
            patch.object(R, "gemini_account", return_value=R.PR.empty()), \
            patch.object(R.CL, "saved_status", return_value={"items": {}}), \
            patch.object(R.CL, "desktop_landed", return_value={}), \
            patch.object(gemini_lane, "desktop_room", return_value=dict(why="worker offline")), \
            patch.object(test_process, "under_test", return_value=False), \
            patch.object(C, "test_process", return_value=True), \
            patch.object(control_snapshot, "use_snapshot", return_value=False), \
            patch.object(whole_jobs, "read_room", return_value=dict(why="Gemini CLI or sign-in marker is missing")):
        machines_live = R.machines_of(stale_dispatch, cfg, {"live": "steven"}, None, NOW, errors_live)
    check.assertEqual(machines_live[R.STEVE]["load"], 6.25, machines_live[R.STEVE])
    check.assertEqual(machines_live[R.STEVE]["load_line"], 22.5, machines_live[R.STEVE])
    check.assertTrue(machines_live[R.STEVE]["load_open"], machines_live[R.STEVE])
    check.assertNotIn(f"{R.STEVE} load", errors_live, errors_live)


def t_gemini_sign_in_is_found_off_the_path():
    # systemd's user PATH lacks ~/.local/bin; a unit started there read "Gemini sign-in evidence is missing" for
    # hours while Gemini jobs ran beside it (2026-12-12, and again 2026-12-13 12:46 to 2:13 AM PST)
    with tempfile.TemporaryDirectory() as home:
        marker = Path(home) / ".gemini/antigravity-cli/antigravity-oauth-token"
        marker.parent.mkdir(parents=True)
        marker.write_text("x")
        with patch.dict(os.environ, {"HOME": home, "PATH": "/usr/bin:/bin"}):
            none = R.gemini_account()
            assert none.ok and not none.value, "no agy anywhere is no sign-in: %r" % (none,)
            exe = Path(home) / ".local/bin/agy"
            exe.parent.mkdir(parents=True)
            exe.write_text("#!/bin/sh\n")
            exe.chmod(0o755)
            found = R.gemini_account()
            assert found.ok and found.value == "agy", "agy in ~/.local/bin and off the PATH is still a sign-in: %r" % (found,)


def t_reachable_machine_without_load_fails_check():
    """machine_load_check goes red whenever a reachable machine has no numeric load or load_line reading, and stays
    green when every reachable machine carries both readings (even over its line) or when an unreachable machine has none."""
    # Red: reachable SteveDesktop with null load/load_line (exact 2026-12-10 12:33 PM PST symptom).
    broken = snapshot()
    broken["machines"][R.STEVE].update(live=2, gate=True, load=None, load_line=None, load_open=None)
    broken["errors"][f"{R.STEVE} load"] = "COULD NOT LOOK: the dispatcher publishes no remote load"
    bad = R.machine_load_check(broken)
    check.assertTrue(bad and any("Guardian" in line and "load" in line and "load_line" in line for line in bad), bad)

    # Red: reachable Archmagi with missing load_line.
    broken_arch = snapshot()
    broken_arch["machines"][R.ARCH].update(load=4.0, load_line=None)
    bad_arch = R.machine_load_check(broken_arch)
    check.assertTrue(bad_arch and any(R.ARCH in line and "load_line" in line for line in bad_arch), bad_arch)

    # Red: explicit reachable={STEVE: True} catches missing load even when live/gate are None.
    quiet_steve = snapshot()
    quiet_steve["machines"][R.STEVE].update(live=None, gate=None, load=None, load_line=None)
    bad_explicit = R.machine_load_check(quiet_steve, reachable={R.ARCH: True, R.STEVE: True})
    check.assertTrue(bad_explicit and any("Guardian" in line for line in bad_explicit), bad_explicit)

    # Stays green: all reachable machines carry numeric load and load_line (including over load line).
    healthy = snapshot()
    healthy["machines"][R.ARCH].update(load=25.0, load_line=17.5, load_open=False)
    healthy["machines"][R.STEVE].update(live=2, gate=True, load=5.5, load_line=22.5, load_open=True)
    check.assertEqual(R.machine_load_check(healthy, reachable={R.ARCH: True, R.STEVE: True}), [])

    # Non-finite load or line values leave a reachable machine without a usable reading.
    for field in ("load", "load_line"):
        for value in (float("nan"), float("inf")):
            with check.subTest(field=field, value=value):
                nonfinite = copy.deepcopy(healthy)
                nonfinite["machines"][R.STEVE][field] = value
                bad = R.machine_load_check(nonfinite)
                check.assertEqual(len(bad), 1, bad)
                check.assertIn(f"Guardian: reachable machine has no {field} reading", bad[0])

    # Stays green: genuinely unreachable SteveDesktop with null load/load_line does not false-alarm.
    unreachable = snapshot()
    unreachable["machines"][R.ARCH].update(load=4.0, load_line=17.5, load_open=True)
    unreachable["machines"][R.STEVE].update(live=None, gate=None, load=None, load_line=None)
    check.assertEqual(R.machine_load_check(unreachable, reachable={R.ARCH: True, R.STEVE: False}), [])
    check.assertEqual(R.machine_load_check(unreachable), [])

    # CLI check-loads returns 1 on a reachable machine missing load/load_line and 0 when healthy.
    with patch.object(R, "collect", return_value=broken):
        check.assertEqual(R.main(["check-loads"]), 1)
    with patch.object(R, "collect", return_value=healthy):
        check.assertEqual(R.main(["check-loads"]), 0)


def t_collection_reads_only_the_callers_sources():
    import whole_jobs as WJ
    offer = dict(item="T", codex_only=True, needs="offline")
    live_builder = dict(item="BUILD", unit="u-build", status="running", at=NOW - 60, host=R.ARCH,
                        env={"RM_CONTROL_STAGE": "offline_build", "RM_CONTROL_MOD": "M"})
    ended_run = dict(item="OLD", unit="u-old", status="finished", at=NOW - 120, ended=NOW - 30, host=R.ARCH)
    omitted = ("burn_mode", "allowance", "outside_tickets", "codex_runs", "gemini_runs", "fleet_runs")
    with fixture_collection() as reads, contextlib.ExitStack() as stack:
        reads[R, "detached_records"].side_effect = lambda *_a: [dict(live_builder), dict(ended_run)]
        stack.enter_context(patch.object(R.DH, "unit_reading", return_value="live"))
        calls = {name: stack.enter_context(patch.object(obj, name, return_value=value))
                 for obj, name, value in (
                     (R.AP, "burn_mode", {}), (R, "allowance", []),
                     (R, "outside_tickets", []), (R, "codex_runs", []),
                     (R, "gemini_runs", []), (WJ, "fleet_runs", ([], {})),
                     (R, "agy_readings", {}), (R.WS, "policy", {"enabled": False}),
                 )}
        with patch.object(R, "offer_rows", return_value=[offer]) as offers:
            full = R.collect()
            check.assertEqual({r["item"] for r in full["runs"]}, {"BUILD", "OLD"})
            expected = R.plan(full)
            for call in calls.values():
                call.reset_mock()
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                check.assertEqual(R.main(["plan"]), 0)
            check.assertEqual(json.loads(output.getvalue())["rows"], expected)
            for name in omitted:
                check.assertEqual(calls[name].call_count, 0, name)
            for scope in ("plan", "start"):
                scoped = R.collect(scope=scope)
                check.assertEqual([(r["item"], r["builder"]) for r in scoped["runs"]], [("BUILD", True)], scope)
            for call in calls.values():
                call.reset_mock()
            offers.reset_mock()
            start = R.route_start(offer, binds=True, holds={}, stops={}, reservations=[])
            check.assertEqual(start["provider"], expected[0]["provider"])
            offers.assert_not_called()
            for name in omitted:
                check.assertEqual(calls[name].call_count, 0, name)
            offers.reset_mock()
            with patch.object(R, "account_rows") as accounts:
                with contextlib.redirect_stdout(io.StringIO()):
                    R.main(["check-loads"])
                accounts.assert_not_called()
                offers.assert_not_called()


def t_bundles_preserve_mod_room_and_reservations():
    plain_mod = dict(item="B0", system="mod:M", needs="offline", provider_order="claude")
    base = dict(item="B", system="mod:M", needs="offline", provider_order="claude", mod="M")
    merged = R.merge_bundle_offer("mod:M", [plain_mod, base])
    s = snapshot(offers=[merged])
    for machine in s["machines"].values():
        machine.update(pool_more_mod=0, pool_why_mod="fast disk floor")
    row, = R.plan(s)
    check.assertIsNone(row["provider"], row)
    for field, value in (("reservation", {"job": "custom", "provider": "codex"}),
                         ("reserved_job", "custom"), ("job_class", "custom"), ("role", "custom")):
        with check.subTest(field=field):
            plain = dict(item="R0", system="pipeline:p", needs="offline")
            offer = dict(item="R", system="pipeline:p", needs="offline", **{field: value})
            bundled = R.merge_bundle_offer("pipeline:p", [plain, offer])
            s = snapshot(offers=[bundled])
            s["reservations"] = [dict(job="custom", provider="codex", evidence="fixture")]
            row, = R.plan(s)
            check.assertEqual(row["provider"], "Codex", row)
    s = snapshot(offers=[R.merge_bundle_offer("mod:M", [plain_mod, base])])
    row, = R.plan(s)
    check.assertEqual(row["provider"], "Claude", row)


def t_all_blind_readers_stay_separate_and_use_judge_routes():
    for flag in ("blind", "fresh_reader"):
        offer = dict(item="READ", system="mod:M", needs="offline", read_only=True,
                     effect="cmd:python3 src/RimMandrake/rimflow/selftest_a.py", **{flag: True})
        grouped = R.group_offers([offer, dict(item="BUILD", system="mod:M")])
        check.assertEqual(len(grouped), 2, (flag, grouped))
        s = snapshot(offers=[offer])
        s["gemini_first"] = True
        row, = R.plan(s)
        check.assertEqual((row["provider"], row["model"]), ("Claude", "opus"), row)
        check.assertTrue(row["blind"])
    check.assertEqual(len(R.group_offers([dict(item="A", system="mod:M"), dict(item="B", system="mod:M")])), 1)


def t_judge_moves_only_for_a_measured_load_line():
    offer = dict(item="LOOK", kind="judge", provider_order="claude", judge_prefer=R.ARCH, needs="bridge")
    for change, destination, cause in (
            ({"load": None}, None, "unreadable"),
            ({"load_line": None}, None, "unreadable"),
            ({"disk_open": False, "disk_why": "fast disk floor"}, None, "disk floor"),
            ({"load": 12, "load_why": "measured load line"}, R.STEVE, "load line"),
            ({}, R.ARCH, "room")):
        s = snapshot()
        s["waiting_policy"] = {"enabled": True}
        for h in s["machines"].values():
            h.update(load=1, load_line=10)
        s["machines"][R.ARCH].update(change)
        row = R._route_offer(offer, s, marks=[], reservations=[])
        check.assertEqual(row["machine"], destination, (change, row))
        check.assertIn(cause, row["why"], row)


def t_plan_history_keeps_needed_rows_and_joins_once():
    midnight = R.day_start(NOW)
    historical = [dict(at=midnight-1000+n, rows=[
        dict(item="T", provider="Codex" if n == 199 else "Claude", machine=R.ARCH if n == 199 else R.STEVE),
        dict(item="CLOSED", provider="Claude" if n == 199 else "Codex", machine=R.STEVE if n == 199 else R.ARCH),
        dict(item="LIVE_PRE", provider="Claude" if n == 199 else "Codex", machine=R.ARCH),
        dict(item="UNOBSERVED", provider="Claude", machine=R.STEVE),
    ]) for n in range(200)]
    historical.extend([
        dict(at=midnight-790, rows=[dict(item="LIVE_PRE", provider="Codex", machine=R.STEVE),
                                    dict(item="T", provider="Codex", machine=R.ARCH)]),
        dict(at=midnight+10, rows=[dict(item="T", provider="Codex", machine=R.ARCH)]),
        dict(at=midnight+20, rows=[dict(item="T", provider="Codex", machine=R.ARCH)]),
    ])
    runs = [dict(item="LIVE_PRE", at=midnight-800, provider="Claude", machine=R.ARCH),
            dict(item="T", at=midnight+1, provider="Codex", machine=R.ARCH),
            dict(item="CLOSED", at=midnight+2, provider="Claude", machine=R.STEVE)]
    s = dict(snapshot(offers=[dict(item="T", codex_only=True)]), open_items=["T"], runs=runs)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp, "plan.jsonl")
        path.write_text("".join(json.dumps(line)+"\n" for line in historical))
        R.record_plan(s, path)
        kept = [json.loads(line) for line in path.read_text().splitlines()]
    check.assertEqual([line["at"] for line in kept], [midnight-801, midnight-790, midnight+10, midnight+20, NOW])
    check.assertEqual({r["item"] for r in kept[0]["rows"]}, {"T", "CLOSED", "LIVE_PRE"})
    check.assertEqual(R.agreement(kept, runs), R.agreement(historical, runs))
    check.assertEqual(R.agreement(kept, runs)["agree"], 3)
    class CountRows(list):
        visits = 0
        def __iter__(self):
            for row in super().__iter__():
                type(self).visits += 1
                yield row
    log = [dict(at=n, rows=CountRows([dict(item="T", provider="Codex", machine=R.ARCH)])) for n in range(250)]
    many = [dict(item="T", at=300+n, provider="Codex", machine=R.ARCH) for n in range(40)]
    out = R.agreement(log, many)
    check.assertEqual(out["agree"], 40)
    check.assertEqual(CountRows.visits, 250)


def t_page_evaluates_its_plan_once():
    s = snapshot(offers=[dict(item="T", codex_only=True)])
    expected = R.render(s)
    with tempfile.TemporaryDirectory() as tmp, patch.object(R, "collect", return_value=s), \
            patch.dict(os.environ, {"RM_ROUTER_PLAN_LOG": str(Path(tmp, "plan.jsonl"))}), \
            patch.object(R, "plan", wraps=R.plan) as planner:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            check.assertEqual(R.main(["page"]), 0)
        check.assertEqual(output.getvalue(), expected)
        check.assertEqual(json.loads(Path(tmp, "plan.jsonl").read_text())["rows"][0]["provider"], "Codex")
        check.assertEqual(planner.call_count, 1)


def t_collection_shares_one_codex_lane_reading():
    with fixture_collection() as reads:
        s = R.collect()
        check.assertIn("Codex", s["lanes"])
        check.assertEqual(reads[R.CL, "saved_status"].call_count, 1)
    with fixture_collection() as reads:
        reads[R.CL, "saved_status"].side_effect = PermissionError("fixture codex lane denied")
        s = R.collect()
        check.assertEqual(reads[R.CL, "saved_status"].call_count, 1)
        check.assertIn("fixture codex lane denied", s["errors"].get("Codex lane", ""))
    with fixture_collection() as reads:
        R.machines_of({}, {}, {}, None, NOW, {})
        reads[R.CL, "saved_status"].assert_called_once()


def t_antigravity_fallback_reads_once_and_keeps_failure_cause():
    rows = [dict(pool=pool, window="Weekly", left_pct=left, measured_at=NOW-1, resets_at=NOW+3600)
            for pool, left in (("Gemini Models", 90), ("Claude and GPT models", 80))]
    with patch.object(R.AS, "read_antigravity", return_value=rows) as reader:
        accounts = R.account_rows(None, None, {}, meter(), False, NOW, {})
        check.assertEqual((accounts["agy"]["left"], accounts["agy claude+gpt"]["left"]), (90, 80))
        check.assertEqual(reader.call_count, 1)
    errors = {}
    with patch.object(R.AS, "read_antigravity", side_effect=PermissionError("fixture quota denied")):
        accounts = R.account_rows(None, None, {}, meter(), False, NOW, errors)
    check.assertIn("fixture quota denied", errors["Antigravity meter"])
    check.assertIsNone(accounts["agy"]["left"])
    with patch.object(R.AS, "read_antigravity") as reader:
        R.account_rows(None, None, {}, meter(), False, NOW, errors)
        reader.assert_not_called()


def t_codex_idle_names_reserved_and_ordered_work():
    for offer in (dict(item="ART", art=True), dict(item="ORDER", provider_order="codex")):
        s = snapshot(offers=[offer])
        rows = R.plan(s)
        check.assertEqual(rows[0]["provider"], "Codex")
        check.assertIn("ready Codex work in the shadow plan", R.codex_idle(s, rows))
    check.assertIn("no ready ticket", R.codex_idle(snapshot(), []))
    claude_snap = snapshot(offers=[dict(item="CLAUDE", provider_order="claude")])
    claude_rows = R.plan(claude_snap)
    check.assertEqual(claude_rows[0]["provider"], "Claude")
    check.assertIn("no ready Codex ticket", R.codex_idle(claude_snap, claude_rows))


def t_check_loads_probes_only_missing_remote_readings():
    import test_process as TP
    s = snapshot()
    for h in s["machines"].values():
        h.update(load=1, load_line=10)
    with patch.object(R, "collect", return_value=s), patch.object(TP, "under_test", return_value=False), \
            patch.object(R, "_probe_remote_reachable", return_value=R.PR.value(True)) as probe:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            check.assertEqual(R.main(["check-loads"]), 0)
            probe.assert_not_called()
            for field, bad_value in (("load", None), ("load_line", None),
                                     ("load", float("nan")), ("load_line", float("inf"))):
                with check.subTest(field=field, bad_value=bad_value):
                    s["machines"][R.STEVE].update({"load": 1, "load_line": 10, field: bad_value})
                    probe.reset_mock()
                    probe.return_value = R.PR.value(True)
                    check.assertEqual(R.main(["check-loads"]), 1)
                    probe.assert_called_once_with(R.STEVE)
                    probe.reset_mock()
                    probe.return_value = R.PR.could_not_look("fixture offline")
                    check.assertEqual(R.main(["check-loads"]), 0)
                    probe.assert_called_once_with(R.STEVE)

        # With no live count or gate, snapshot-only reachability would silently skip a host that answers SSH.
        s["machines"][R.STEVE].update(live=None, gate=None, load=None, load_line=None)
        probe.reset_mock()
        probe.return_value = R.PR.value(True)
        with contextlib.redirect_stderr(io.StringIO()) as errors:
            check.assertEqual(R.main(["check-loads"]), 1)
        probe.assert_called_once_with(R.STEVE)
        check.assertIn(f"Guardian: reachable machine has no load, load_line reading", errors.getvalue())


def t_waiting_disk_guard_applies_to_all_providers():
    for provider, expected in (("codex", "Codex"), ("gemini", "Gemini"), ("claude", "Claude")):
        open_snap = snapshot()
        open_snap["waiting_policy"] = {"enabled": True}
        for h in open_snap["machines"].values():
            h.update(load=1, load_line=10, disk_open=True)
        open_row = R._route_offer(dict(item="DISK", provider_order=provider), open_snap, marks=[], reservations=[])
        check.assertEqual(open_row["provider"], expected, (provider, open_row))
        closed_snap = copy.deepcopy(open_snap)
        for h in closed_snap["machines"].values():
            h.update(disk_open=False, disk_why="disk floor")
        row = R._route_offer(dict(item="DISK", provider_order=provider), closed_snap, marks=[], reservations=[])
        check.assertIsNone(row["provider"], (provider, row))
        if provider in ("gemini", "claude"):
            check.assertIn("disk floor", row["why"], (provider, row))


def t_load_only_collection_keeps_published_core_counts():
    dispatch = dict(at=NOW, items={}, machines={R.ARCH: dict(cores=4),
                                               R.STEVE: dict(cores=3, load=1)})
    cfg = dict(machine_load_per_core=1)
    with fixture_collection(), patch.object(R.os, "cpu_count", return_value=64):
        full = R.machines_of(dispatch, cfg, {}, None, NOW, {})
        loads = R.machines_of(dispatch, cfg, {}, None, NOW, {}, loads_only=True)
    for name, expected_line in ((R.ARCH, 4), (R.STEVE, 3)):
        check.assertEqual(loads[name]["load"], full[name]["load"])
        check.assertEqual(loads[name]["load_line"], full[name]["load_line"], name)
        check.assertEqual(loads[name]["load_line"], expected_line, name)

    # Without published cores or a line, check-loads still needs a local line.
    del dispatch["machines"][R.ARCH]["cores"]
    with fixture_collection(), patch.object(R.os, "cpu_count", return_value=64):
        for loads_only in (False, True):
            machines = R.machines_of(dispatch, cfg, {}, None, NOW, {}, loads_only=loads_only)
            check.assertEqual(machines[R.ARCH]["load_line"], 64, loads_only)


def main():
    tests = (
        t_load_only_collection_keeps_published_core_counts,
        t_waiting_disk_guard_applies_to_all_providers,
        t_check_loads_probes_only_missing_remote_readings,
        t_codex_idle_names_reserved_and_ordered_work,
        t_antigravity_fallback_reads_once_and_keeps_failure_cause,
        t_collection_shares_one_codex_lane_reading,
        t_page_evaluates_its_plan_once,
        t_plan_history_keeps_needed_rows_and_joins_once,
        t_judge_moves_only_for_a_measured_load_line,
        t_all_blind_readers_stay_separate_and_use_judge_routes,
        t_bundles_preserve_mod_room_and_reservations,
        t_collection_reads_only_the_callers_sources,
        t_stale_readings_are_labeled,
        t_unread_sources_keep_their_reasons,
        t_unread_inputs_do_not_look_empty_on_the_page,
        t_missing_gemini_marker_is_an_empty_read,
        t_allowance_names_unread_inputs,
        t_daily_allowance_keeps_the_weekly_pool,
        t_codex_orders_never_fall_back_to_claude,
        t_a_word_in_the_title_does_not_make_a_ticket_graphics,
        t_structured_provider_orders_bind_shadow,
        t_shadow_routes_use_ready_work_and_reported_room,
        t_shadow_names_the_gemini_whole_job_destination,
        t_gemini_room_does_not_reopen_steve_claude_route,
        t_whole_job_screen_shows_queue_start_and_end_evidence,
        t_dec1_morning_shows_why_codex_is_idle,
        t_a_preference_leaves_a_provider_that_is_out_over_a_day,
        t_a_model_with_its_own_meter_goes_where_that_meter_has_room,
        t_hand_launch_is_offered_only_claude,
        t_a_codex_burst_goes_to_the_machine_with_more_room,
        t_routes_use_recorded_evidence_and_weighted_spend,
        t_commands_only_read_and_render,
        t_page_keeps_each_cycle_plan_rows_with_their_snapshot_time,
        t_agreement_joins_each_launch_to_the_last_plan_before_it,
        t_plan_log_rows_keep_the_reason_of_the_plan,
        t_an_unpublished_filing_cannot_queue_a_whole_job,
        t_dec1_replay_shows_four_wrong_provider_starts,
        t_replay_counts_reset_room_only_with_evidence,
        t_dec1_evening_replay_keeps_source_evidence,
        t_agy_pools_stay_separate_in_router_room_and_runs,
        t_shadow_sends_gemini_overflow_to_the_work_desktop,
        t_gemini_overflow_goes_to_guardian_up_to_its_own_slots,
        t_unordered_sonnet_offline_tickets_route_to_gemini,
        t_bundle_is_asked_once,
        t_bundle_takes_strictest_need,
        t_different_orders_never_share_a_bundle,
        t_held_member_is_left_out_with_its_reason,
        t_unbound_lane_is_unchanged,
        t_plan_row_names_model_and_effort,
        t_first_choice_equals_pick_model,
        t_reservation_is_read_with_its_evidence,
        t_unknown_model_is_never_guessed,
        t_climb_route_beats_first_choice,
        t_read_only_reads_follow_gemini_first_setting,
        t_read_only_read_waits_when_gemini_slots_are_full,
        t_claude_start_pause_is_a_plan_wait,
        t_a_claude_wait_names_each_machines_cause_not_the_account,
        t_long_work_prefers_gemini_or_codex_near_claude_switch,
        t_a_long_tick_does_not_close_a_host_to_a_hand_launch,
        t_a_long_tick_does_not_close_this_machine_to_a_hand_launch,
        t_lane_off_does_not_close_a_host_to_a_hand_launch,
        t_reachable_machine_carries_load_and_line,
        t_reachable_machine_without_load_fails_check,
        t_gemini_sign_in_is_found_off_the_path,
    )
    for test in tests:
        test()
    print(f"work router: {len(tests)} promises passed")


if __name__ == "__main__":
    main()
