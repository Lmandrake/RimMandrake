#!/usr/bin/env python3
"""selftest_stage_ceiling_arrival.py — a stage's ceiling counts only what the mod spent there since it last arrived
(RIMMANDRAKE_TRACE_SLACK_STAGE_SIX_SPEND_BEFORE_FIRST_VISIT). One test per promise on
design/specs/2026-11-19-stage-ceiling/boundary.md, each of the promise's name. The fixture
selftest_stage_ceiling_arrival.json is GimmeSomeSlack's real Stage 6 box as read 2026-11-19: 13 runs, USD 119.42 kept,
nine of them started before the mod arrived at Stage 6 (2026-11-16 11:25:09Z), so the ceiling stopped it falsely.

  python3 selftest_stage_ceiling_arrival.py [--only t_name ...]
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import maturation_dispatch as MD  # noqa: E402

FAILS = []
FX = os.path.join(HERE, "selftest_stage_ceiling_arrival.json")
# The fixture names real units, and void_units() also reads the LIVE void store (run_void.active). A hand void of
# 2026-11-20 on the fixture's USD 30.00 GSS drive unit turned three promises red on every clone (5.47, 89.42, 20.47:
# each exactly 30.00 short). The test reads only the voids it hands in (s["voided"]): an empty store of its own.
import tempfile  # noqa: E402
os.environ["RM_RUN_VOIDS_FILE"] = os.path.join(tempfile.mkdtemp(prefix="stage_ceiling_voids_"), "voids.jsonl")


T = 250_000     # weighted_v2 tokens per list dollar (role_launch.WT_PER_LIST_USD); the fixture was read in dollars


def near(got, usd):
    """The fixture's runs were read in list dollars (the old figures, kept in these checks) and converted once each, so
    a sum lands within 1 token per run of usd * T; the old figures themselves were rounded to the cent (2,500 tokens)."""
    return isinstance(got, int) and abs(got - usd * T) <= 0.005 * T + 13


def check(ok, what):
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        FAILS.append(what)


def facts():
    with open(FX, encoding="utf-8") as fh:
        fx = json.load(fh)
    f = {k: fx[k] for k in ("box_runs", "run_tokens", "runs_seen")}
    f["arrived"] = MD.arrivals(fx["record"])
    return fx, f


def t_counts_only_since_arrival():
    fx, f = facts()
    got = MD.stage_spent(f, "in_game", [], {})
    # the four runs from visit 1's driver on: 30.0 + 1.07 + 3.16 + 1.24 list dollars (35.47), each converted once
    check(near(got, 35.47), "counts-only-since-arrival: GSS Stage 6 counts 35.47 list dollars' weighted tokens of the "
          "box's 119.42 (read %s, bar %s)" % (got, int(35.47 * T)))
    check(MD.over_ceiling(got, fx["cap_tokens"], fx["ceiling_tokens"], "x") is None,
          "counts-only-since-arrival: GSS is under its ceiling with the next run's cap")
    f["box_runs"]["3"] = {"old": 50 * T, "new": 4 * T}
    f["stage_runs"], f["run_tokens"]["old"], f["run_tokens"]["new"] = f["box_runs"]["3"], 50 * T, 4 * T
    f["runs_seen"] += [{"unit": "old", "at": 1.0}, {"unit": "new", "at": 4e9}]
    f["arrived"]["offline_build"] = 2e9
    got = MD.offline_tokens(f, {})
    check(got == 4 * T, "counts-only-since-arrival: the offline build drops a run from before its arrival (got %s)" % got)

    f["box_runs"][MD.M.COL["blind_challenge"]] = {"old": 50 * T, "new": 4 * T}
    f["arrived"]["blind_challenge"] = 2e9
    got = MD.stage_spent(f, "blind_challenge", [], {})
    check(got == 4 * T, "counts-only-since-arrival: blind challenge drops a run from before its arrival (got %s)" % got)


def t_a_move_within_the_stage_is_not_an_arrival():
    fx, _ = facts()
    got = MD.arrivals(fx["record"]).get("in_game")
    want = MD._ts("2026-11-16T03:25:09-08:00")
    check(got == want, "a-move-within-the-stage-is-not-an-arrival: Stage 6 arrival is the move from Stage 4+5, not "
                       "visit 2's road back of 2026-11-17 (got %s, want %s)" % (got, want))
    got = MD.arrivals({"stage": "in_game", "since": "2026-11-17T09:22:15-08:00", "moves": []}).get("in_game")
    check(got == MD._ts("2026-11-17T09:22:15-08:00"), "a-move-within-the-stage-is-not-an-arrival: a record with no "
                                                      "move into its stage reads its since (got %s)" % got)


def t_unknown_arrival_counts_every_run():
    _, f = facts()
    f["arrived"] = {}
    got = MD.stage_spent(f, "in_game", [], {})
    check(near(got, 119.42), "unknown-arrival-counts-every-run: no arrival read counts the whole box (read %s, bar %s)"
          % (got, int(119.42 * T)))


def t_void_runs_spend_nothing():
    _, f = facts()
    s = {"voided": [{"unit": "rm-detached-bench-rimmandrake-drive-gimmesomeslack-in-game-1794834319"}]}
    got = MD.stage_spent(f, "in_game", [], s, both=True)
    check(near(got[0], 5.47) and got[1] == 30 * T, "void-runs-spend-nothing: a voided run after arrival is shown apart "
          "(read %s, bar %s)" % (got, (int(5.47 * T), 30 * T)))


def t_this_steps_launches_count():
    _, f = facts()
    launches = [{"unit": "u-new", "cap_tokens": 15 * T}]
    got = MD.stage_spent(f, "in_game", launches, {})
    check(near(got, 50.47), "this-steps-launches-count: a launch not yet placed counts at its cap (read %s, bar %s)"
          % (got, int(50.47 * T)))
    baseline = MD.stage_spent(f, "in_game", [], {})
    f["run_tokens"]["u-new"] = 123_456
    measured = MD.stage_spent(f, "in_game", launches, {})
    check(measured == baseline + 123_456,
          "this-steps-launches-count: an unplaced Work run adds its measured 123456 tokens (added %s)"
          % (measured - baseline))


def t_counts_weighted_tokens_not_list_dollars():
    # the real path from run records (a Fable 5.2 run priced at Opus rates by the CLI, a legacy dollar run, a run with
    # neither) through the status page's run views to stage_spent and ceiling_gate is its own file: it stands in
    # module functions and its own control store, so it runs apart (RIMMANDRAKE_KEEP_STAGE_CEILING_IN_TOKENS_NOT_LIST_DOLLARS)
    import subprocess
    r = subprocess.run([sys.executable, os.path.join(HERE, "selftest_stage_ceiling_tokens.py")], capture_output=True,
                       text=True, timeout=300)
    tail = (r.stdout or "").strip().splitlines()[-2:]
    check(r.returncode == 0 and "ALL PASS" in (r.stdout or ""), "counts-weighted-tokens-not-list-dollars: "
          "selftest_stage_ceiling_tokens.py passes (rc %s, %s)" % (r.returncode, " / ".join(tail) or r.stderr[-300:]))


def _never_started(promise):
    # Ignition's real in-game run records of 2026-12-04 22:35Z through run_view, gather, stage_spent and ceiling_gate:
    # its own file, as above (RIMMANDRAKE_FIX_STAGE_CEILING_READS_SPENT_AT_NINE_MILLION_REAL)
    import subprocess
    t = "t_" + promise.replace("-", "_")
    r = subprocess.run([sys.executable, os.path.join(HERE, "selftest_stage_ceiling_never_started.py"), "--only", t],
                       capture_output=True, text=True, timeout=300)
    tail = (r.stdout or "").strip().splitlines()[-2:]
    ran_checks = re.search(r"^[1-9][0-9]* case\(s\) read, 0 failed$", r.stdout, re.MULTILINE)
    check(r.returncode == 0 and ran_checks and "ALL PASS" in r.stdout,
          "%s: selftest_stage_ceiling_never_started.py %s passes "
          "(rc %s, %s)" % (promise, t, r.returncode, " / ".join(tail) or r.stderr[-300:]))


def t_a_run_that_never_started_spends_nothing():
    _never_started("a-run-that-never-started-spends-nothing")


def t_a_stage_past_the_ceiling_still_stops():
    _never_started("a-stage-past-the-ceiling-still-stops")


# Ignition at the blind challenge, read 2026-12-08 from the live state on Archmagi (dispatcher/maturation/state.json
# mods.Ignition.blind_auto, the control store's runs rows, version/stage_record.json): the tick stopped it at
# 2026-12-07T00:06Z with 100.0M spent of a 100.0M ceiling (release rel-397d3e009a0e). The stage's box held no run; the
# 100M was the two card-look entries of its book at their 50M caps. The first is visit 0.1.0's look of 2026-12-04, before
# the mod's arrival at the stage on 2026-12-06T18:34:44Z; card looks are not in runs_seen, so its start was never read.
# The second (0.2.0) ended 0.25 s after it started, exit 2, before any model process
# (RIMMANDRAKE_FIX_STAGE_SPEND_CHARGES_GEMINI_JOB_ITS_WHOLE_CAP).
IGN_ARRIVED = 1796584484.0
IGN_BOOK = [{"cycle": 1, "visit_id": "0.1.0#1", "at": 1796347249.07001, "program_look": True,
             "unit": "rm-card-look-ignition-1-751617e68209", "cap_tokens": 50_000_000},
            {"cycle": 1, "visit_id": "0.2.0#1", "at": 1796662222.247973, "program_look": True,
             "unit": "rm-card-look-ignition-1-d75dd3de3023", "cap_tokens": 50_000_000}]


def ign_facts():
    return {"box_runs": {MD.M.COL["blind_challenge"]: {}}, "run_tokens": {}, "runs_seen": [],
            "arrived": {"blind_challenge": IGN_ARRIVED}}


def t_a_launch_before_arrival_counts_nothing():
    got = MD.stage_spent(ign_facts(), "blind_challenge", IGN_BOOK, {}, units=True)
    check(got == {"rm-card-look-ignition-1-d75dd3de3023": 50_000_000},
          "a-launch-before-arrival-counts-nothing: Ignition's 0.1.0 card look of 2026-12-04 is off the blind ceiling "
          "after the 2026-12-06 arrival; the 0.2.0 look stays at its cap (read %s)" % got)
    got = MD.stage_spent(ign_facts(), "blind_challenge", IGN_BOOK, {})
    check(MD.over_ceiling(got, 50_000_000, 100_000_000, "x") is None,
          "a-launch-before-arrival-counts-nothing: the next 50M look fits the 100M ceiling (read %s, was 100000000)"
          % got)
    f = ign_facts()
    f["arrived"] = {}
    got = MD.stage_spent(f, "blind_challenge", IGN_BOOK, {})
    check(got == 100_000_000, "a-launch-before-arrival-counts-nothing: with no arrival read both entries count, as "
                              "before (read %s)" % got)


def t_another_providers_run_counts_no_claude_tokens():
    f = ign_facts()
    f["box_runs"][MD.M.COL["blind_challenge"]] = {"rm-gemini-job-22b48844fc5d4a49bb73245515f0036f": 0}
    book = [{"unit": "whole-job:RIMMANDRAKE_X_Y_Z", "at": 4e9, "cap_tokens": 30_000_000, "provider": "gemini",
             "whole_job": True},
            {"unit": "rm-codex-job-abc", "at": 4e9, "cap_tokens": 20_000_000},
            {"unit": "rm-gemini-job-legacy", "at": 4e9, "cap_tokens": 20_000_000},
            {"unit": "rm-detached-bench-claude-1", "at": 4e9, "cap_tokens": 5_000_000}]
    got = MD.stage_spent(f, "blind_challenge", book, {}, units=True)
    check(got.get("whole-job:RIMMANDRAKE_X_Y_Z") == 0 and got.get("rm-codex-job-abc") == 0
          and got.get("rm-gemini-job-22b48844fc5d4a49bb73245515f0036f") == 0
          and got.get("rm-gemini-job-legacy") == 0,
          "another-providers-run-counts-no-claude-tokens: a Gemini or Codex job counts 0 weighted Claude tokens, never "
          "its cap (read %s)" % got)
    check(got.get("rm-detached-bench-claude-1") == 5_000_000,
          "another-providers-run-counts-no-claude-tokens: a Claude launch with no tokens read still counts its cap "
          "(read %s)" % got.get("rm-detached-bench-claude-1"))


def t_an_unmeasured_run_is_named_in_the_stop():
    f = ign_facts()
    f["arrived"] = {}
    got = MD.unmeasured_units(f, "blind_challenge", IGN_BOOK, {})
    check(got == ["rm-card-look-ignition-1-751617e68209", "rm-card-look-ignition-1-d75dd3de3023"],
          "an-unmeasured-run-is-named-in-the-stop: the units counted at their cap are named (read %s)" % got)
    rows, said = {"mod": "Ignition"}, []
    stopped = MD.reserve_refused({"stage_ceiling_tokens": 100_000_000}, f, rows,
                                 lambda *a: said.append(a), 50_000_000, "blind_challenge", IGN_BOOK, {},
                                 releases=([], 0))
    stop = said[0][1] if said else ""
    before_release, release_marker, _ = stop.partition("; release it: ")
    reservation = "%s of it is launch caps read UNMEASURED" % MD.wt(100_000_000)
    check(stopped and release_marker and reservation in before_release
          and all(entry["unit"] in before_release for entry in IGN_BOOK),
          "an-unmeasured-run-is-named-in-the-stop: the stop reports the 100M reservation and both units before "
          "the release command (read %r)" % stop)


def t_a_box_run_charged_at_its_cap_is_named_in_the_stop():
    unit = "rm-detached-bench-delayed-host-end"
    run = {"unit": unit, "state": "dead", "cap": 200, "at": 4e9, "usd": "UNMEASURED"}
    f = _gather_with_verdicts("Ignition", None, runs=[run])
    got = MD.unmeasured_units(f, "blind_challenge", [], {})
    check(got == [unit], "a-box-run-charged-at-its-cap-is-named-in-the-stop: placed reservation is named (%s)" % got)
    said = []
    stopped = MD.reserve_refused({"stage_ceiling_tokens": 1}, f, {"mod": "Ignition"},
                                 lambda *a: said.append(a), 1, "blind_challenge", [], {}, releases=([], 0))
    text = said[0][1] if said else ""
    check(stopped and unit in text and "UNMEASURED" in text,
          "a-box-run-charged-at-its-cap-is-named-in-the-stop: stop names reservation (%r)" % text)
    for measured in (dict(run, tokens=0, token_unit="weighted_v2"),
                     dict(run, tokens=123, token_unit="weighted_v2"), dict(run, usd=0), dict(run, usd=2)):
        f = _gather_with_verdicts("Ignition", None, runs=[measured])
        check(MD.unmeasured_units(f, "blind_challenge", [], {}) == [],
              "a-box-run-charged-at-its-cap-is-named-in-the-stop: measured tokens or legacy cost are not reservations")
    f = _gather_with_verdicts("Ignition", None, runs=[run])
    check(MD.unmeasured_units(f, "blind_challenge", [], {"voided": [{"unit": unit}]}) == [],
          "a-box-run-charged-at-its-cap-is-named-in-the-stop: void reservation is not named")


def _gather_with_verdicts(mod, verdict_rows, *, look_store_dir=None, arrived=None, runs=None):
    """Run maturation_dispatch.gather on an isolated temp repo holding `verdict_rows` and an optional `look_store_dir`."""
    import shutil
    from unittest.mock import patch

    tmp = tempfile.mkdtemp(prefix="stage_ceiling_card_look_")
    store = look_store_dir if look_store_dir is not None else os.path.join(tmp, "judge_looks")
    os.makedirs(store, exist_ok=True)
    if verdict_rows is not None:
        vp = os.path.join(tmp, MD.LOOK_RECORD % mod)
        os.makedirs(os.path.dirname(vp), exist_ok=True)
        with open(vp, "w", encoding="utf-8") as fh:
            for row in verdict_rows:
                fh.write(json.dumps(row, sort_keys=True) + "\n")
    try:
        with patch.dict(os.environ, {"RM_CARDS_LOOK_STORE": store}), \
             patch.object(MD.MN, "gather", lambda root, live=True, tick=False: {"mods": [{"name": mod, "runs": runs or [], "boxes": {"4+5": {"runs": runs or []}}}]}), \
             patch.object(MD.M, "build_facts", lambda root, m: {"mod": m, "stage": "blind_challenge"}), \
             patch.object(MD.M, "load", lambda root, m: {"stage": "blind_challenge", "moves": []}), \
             patch.object(MD, "add_blind", lambda root, m, f, runs: f), \
             patch.object(MD, "add_ingame", lambda root, m, f, runs: f), \
             patch.object(MD, "killed_runs", lambda runs, *a, **k: {}), \
             patch.object(MD, "lane_on_mod_files", lambda unit, m, *a, **k: None):
            f = MD.gather(tmp, {"advancing": [mod]}, live=False)[mod]
        if arrived is not None:
            f["arrived"] = dict(arrived)
        return f
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _usage_for_tokens(weighted_tokens, model="claude-opus-5-5"):
    """-> a usage dict whose weighted_v2 spend in role_launch is exact (`input_tokens` = weighted_tokens for Opus 5.5)."""
    return {"input_tokens": int(weighted_tokens), "output_tokens": 0,
            "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}


def t_a_card_look_counts_its_measured_spend_not_its_cap():
    import shutil
    import subprocess
    from unittest.mock import patch
    import control as C
    import judge_beside as JB

    # 1. Sealed look rows of known spend_tokens in verdicts.jsonl (both a direct PASS look with no judge_loop record,
    #    matching Ignition's real 0.1.0 look, and a two-look judge_loop with no unmeasured fixers/neutrals).
    u_pass = "rm-card-look-ignition-1-751617e68209"
    u_two = "rm-card-look-ignition-1-aaaa11112222"
    u_loop_total = "rm-card-look-ignition-1-cccc55556666"
    verdicts = [
        {"look_id": "LOOK-Ignition-blind_round-1-429cc4", "kind": "blind_round", "mod": "Ignition", "cycle": 1,
         "commit": "751617e68209e4baa0ff01bfd071bcab647b8185", "at": "2026-12-04T02:00:01Z",
         "verdict": "PASS", "starts_fix": False, "sealed": True, "spend_tokens": 521_239},
        {"look_id": "LOOK-Ignition-blind_round-1-111111", "kind": "blind_round", "mod": "Ignition",
         "commit": "aaaa111122223333444455556666777788889999", "at": "2026-12-07T06:00:00Z",
         "verdict": "REFUSE", "starts_fix": False, "sealed": True, "spend_tokens": 1_200_000},
        {"look_id": "LOOK-Ignition-blind_round-1-222222", "kind": "blind_round", "mod": "Ignition",
         "commit": "aaaa111122223333444455556666777788889999", "at": "2026-12-07T06:10:00Z",
         "verdict": "PASS", "starts_fix": False, "sealed": True, "spend_tokens": 800_000},
        {"kind": "judge_loop", "look_kind": "blind_round", "mod": "Ignition", "unit": u_two,
         "commit": "aaaa111122223333444455556666777788889999", "at": "2026-12-07T06:11:00Z",
         "cause": "validated", "looks": ["LOOK-Ignition-blind_round-1-111111", "LOOK-Ignition-blind_round-1-222222"],
         "repairs": [], "neutral_reads": []},
        {"kind": "judge_loop", "look_kind": "blind_round", "mod": "Ignition", "unit": u_loop_total,
         "commit": "cccc555566667777888899990000111122223333", "at": "2026-12-07T07:00:00Z",
         "cause": "circle", "looks": ["LOOK-Ignition-blind_round-1-333333"],
         "repairs": [{"commit": "dddd0000", "kind": "mod_fault"}], "neutral_reads": [{"bar": "x"}],
         "spend_tokens": 6_100_000, "token_unit": "weighted_v2"},
    ]
    f = _gather_with_verdicts("Ignition", verdicts, arrived={"blind_challenge": IGN_ARRIVED})
    book = [
        {"cycle": 1, "visit_id": "0.2.0#1", "at": IGN_ARRIVED + 100, "program_look": True,
         "unit": u_two, "cap_tokens": 50_000_000},
        {"cycle": 1, "visit_id": "0.2.0#1", "at": IGN_ARRIVED + 200, "program_look": True,
         "unit": u_loop_total, "cap_tokens": 50_000_000},
    ]
    rt = f.get("run_tokens") or {}
    check(rt.get(u_pass) == 521_239,
          "a-card-look-counts-its-measured-spend-not-its-cap: sealed PASS look row gives 521,239 in run_tokens (read %r)"
          % (rt.get(u_pass),))
    check(rt.get(u_two) == 2_000_000,
          "a-card-look-counts-its-measured-spend-not-its-cap: two sealed look rows under judge_loop sum to 2,000,000 "
          "(read %r)" % (rt.get(u_two),))
    check(rt.get(u_loop_total) == 6_100_000,
          "a-card-look-counts-its-measured-spend-not-its-cap: judge_loop carrying unit spend_tokens counts 6,100,000 "
          "(read %r)" % (rt.get(u_loop_total),))
    got_units = MD.stage_spent(f, "blind_challenge", book, {}, units=True)
    check(got_units == {u_two: 2_000_000, u_loop_total: 6_100_000},
          "a-card-look-counts-its-measured-spend-not-its-cap: stage_spent counts measured spend, not 50M caps (read %s)"
          % got_units)
    got_unm = MD.unmeasured_units(f, "blind_challenge", book, {})
    check(got_unm == [],
          "a-card-look-counts-its-measured-spend-not-its-cap: measured card looks are not named UNMEASURED (read %s)"
          % got_unm)
    check(MD.over_ceiling(MD.stage_spent(f, "blind_challenge", book, {}), 50_000_000, 100_000_000, "x") is None,
          "a-card-look-counts-its-measured-spend-not-its-cap: 8.1M spent + 50M cap fits the 100M ceiling")

    # 2. End-to-end card_launch_runner -> <store>/<unit>.spend.json -> gather -> stage_spent:
    #    sums fresh lane-1 (modelUsage with subagent), --fork-session look (usage only, ignoring prepared modelUsage),
    #    --resume fixer (usage only), fresh neutral reader, and a cap-stopped process's watchdog weighted_tokens.
    store = tempfile.mkdtemp(prefix="stage_ceiling_store_")
    try:
        u_live = "rm-card-look-ignition-1-bbbb33334444"
        replies = [
            # call 1: fresh lane-1 with real modelUsage (1.5M) including subagent
            {"usage": _usage_for_tokens(900_000),
             "modelUsage": {"claude-opus-5-5": {"inputTokens": 1_500_000, "outputTokens": 0,
                                                "cacheReadInputTokens": 0, "cacheCreationInputTokens": 0}}},
            # call 2: --fork-session look; modelUsage holds 9M (prepared session), usage holds 733,453 (fork's own)
            {"usage": _usage_for_tokens(733_453),
             "modelUsage": {"claude-opus-5-5": {"inputTokens": 9_000_000, "outputTokens": 0,
                                                "cacheReadInputTokens": 0, "cacheCreationInputTokens": 0}}},
            # call 3: --resume fixer; usage holds 1,100,000
            {"usage": _usage_for_tokens(1_100_000),
             "modelUsage": {"claude-opus-5-5": {"inputTokens": 5_000_000, "outputTokens": 0,
                                                "cacheReadInputTokens": 0, "cacheCreationInputTokens": 0}}},
            # call 4: fresh neutral reader; empty modelUsage dict falls back to usage (250,000)
            {"usage": _usage_for_tokens(250_000), "modelUsage": {"claude-opus-5-5": {}}},
        ]
        idx = [0]

        def fake_runner(argv, **kwargs):
            out = replies[idx[0]]
            idx[0] += 1
            return subprocess.CompletedProcess(argv, 0, stdout=json.dumps(out), stderr="")

        with patch.dict(os.environ, {"RM_ROLE_UNIT": u_live, "RM_CARDS_LOOK_STORE": store}), \
             patch.object(C, "blocked", lambda *a, **k: None), \
             patch.object(MD, "account_gate", lambda: (True, "")), \
             patch.object(MD, "stage_spend", lambda *a, **k: (0, 100_000_000)):
            bounded = JB.card_launch_runner("Ignition", "blind_round", "opus", 50_000_000, fake_runner)
            bounded(["claude", "-p", "--model", "opus"])
            bounded(["claude", "-p", "--resume", "prep-1", "--fork-session", "--model", "opus"])
            bounded(["claude", "-p", "--resume", "judge-1", "--model", "opus"])
            bounded(["claude", "-p", "--model", "opus"])
            # While still running (before finalize_spend), complete is False so gather keeps its cap!
            f_mid = _gather_with_verdicts("Ignition", [], look_store_dir=store, arrived={"blind_challenge": IGN_ARRIVED})
            check(u_live not in (f_mid.get("run_tokens") or {}),
                  "a-card-look-counts-its-measured-spend-not-its-cap: an in-progress card look is not read as final "
                  "before finalize_spend (read %r)" % ((f_mid.get("run_tokens") or {}).get(u_live),))
            bounded.finalize_spend()

        want_total = 1_500_000 + 733_453 + 1_100_000 + 250_000
        f_done = _gather_with_verdicts("Ignition", [], look_store_dir=store, arrived={"blind_challenge": IGN_ARRIVED})
        book_live = [{"cycle": 1, "visit_id": "0.2.0#1", "at": IGN_ARRIVED + 300, "program_look": True,
                      "unit": u_live, "cap_tokens": 50_000_000}]
        check((f_done.get("run_tokens") or {}).get(u_live) == want_total,
              "a-card-look-counts-its-measured-spend-not-its-cap: finalized card_launch_runner spend sums all 4 "
              "processes to %d (read %r)" % (want_total, (f_done.get("run_tokens") or {}).get(u_live)))
        check(MD.stage_spent(f_done, "blind_challenge", book_live, {}) == want_total
              and MD.unmeasured_units(f_done, "blind_challenge", book_live, {}) == [],
              "a-card-look-counts-its-measured-spend-not-its-cap: stage_spent uses the finalized unit spend and drops "
              "UNMEASURED (read %s, unmeasured %s)" % (
                  MD.stage_spent(f_done, "blind_challenge", book_live, {}),
                  MD.unmeasured_units(f_done, "blind_challenge", book_live, {})))

        # 3. A process stopped by spend_watchdog records its weighted_tokens before raising LoopStop.
        u_cap = "rm-card-look-ignition-1-dddd77778888"

        def cap_runner(argv, **kwargs):
            return subprocess.CompletedProcess(
                argv, 1,
                stdout=json.dumps({"type": "result", "subtype": "error_max_budget_usd", "is_error": True,
                                   "stopped_by": "spend_watchdog", "weighted_tokens": 4_200_000}),
                stderr="")

        with patch.dict(os.environ, {"RM_ROLE_UNIT": u_cap, "RM_CARDS_LOOK_STORE": store}), \
             patch.object(C, "blocked", lambda *a, **k: None), \
             patch.object(MD, "account_gate", lambda: (True, "")), \
             patch.object(MD, "stage_spend", lambda *a, **k: (0, 100_000_000)):
            bounded_cap = JB.card_launch_runner("Ignition", "blind_round", "opus", 50_000_000, cap_runner)
            raised = False
            try:
                bounded_cap(["claude", "-p", "--model", "opus"])
            except JB.LoopStop as exc:
                raised = exc.cause == "spend_line"
            bounded_cap.finalize_spend()
        f_cap = _gather_with_verdicts("Ignition", [], look_store_dir=store, arrived={"blind_challenge": IGN_ARRIVED})
        check(raised and (f_cap.get("run_tokens") or {}).get(u_cap) == 4_200_000,
              "a-card-look-counts-its-measured-spend-not-its-cap: watchdog cap stop still records its 4,200,000 "
              "weighted_tokens (raised=%s, read=%r)" % (raised, (f_cap.get("run_tokens") or {}).get(u_cap)))

        # 4. A zero-process early exit (complete=True, processes=0, tokens=0) counts 0, not its 50M cap.
        u_zero = "rm-card-look-ignition-1-d75dd3de3023"
        with open(os.path.join(store, u_zero + ".spend.json"), "w", encoding="utf-8") as fh:
            json.dump({"unit": u_zero, "mod": "Ignition", "kind": "blind_round", "token_unit": "weighted_v2",
                       "tokens": 0, "processes": 0, "unmeasured": False, "complete": True}, fh)
        f_zero = _gather_with_verdicts("Ignition", [], look_store_dir=store, arrived={"blind_challenge": IGN_ARRIVED})
        book_zero = [{"cycle": 1, "visit_id": "0.2.0#1", "at": IGN_ARRIVED + 400, "program_look": True,
                      "unit": u_zero, "cap_tokens": 50_000_000}]
        check(MD.stage_spent(f_zero, "blind_challenge", book_zero, {}) == 0
              and MD.unmeasured_units(f_zero, "blind_challenge", book_zero, {}) == [],
              "a-card-look-counts-its-measured-spend-not-its-cap: zero-process early exit counts 0, not 50M "
              "(read %s)" % MD.stage_spent(f_zero, "blind_challenge", book_zero, {}))
    finally:
        shutil.rmtree(store, ignore_errors=True)


def t_an_incomplete_card_look_stays_unmeasured():
    import shutil
    import subprocess
    from unittest.mock import patch
    import control as C
    import judge_beside as JB

    # 1. Historical judge_loop with repairs (unmeasured fixers, like Ignition 37c47ab3730f) stays UNMEASURED.
    # 2. Historical judge_loop whose look had starts_fix=True and repairs=[] (failed fixer, like Ignition 47178a05cdce)
    #    stays UNMEASURED.
    # 3. Historical judge_loop with looks=[] (failed before sealing) stays UNMEASURED.
    # 4. A unit with spend.json unmeasured=True (or complete=False) stays UNMEASURED even when sealed look rows exist.
    # 5. A unit where one process in card_launch_runner exits non-zero without readable JSON/transcript marks
    #    unmeasured=True and stays UNMEASURED after finalize_spend().
    u_repairs = "rm-card-look-ignition-1-37c47ab3730f"
    u_failed_fix = "rm-card-look-ignition-1-47178a05cdce"
    u_empty = "rm-card-look-ignition-1-eeee00001111"
    u_partial = "rm-card-look-ignition-1-ffff22223333"
    u_crash = "rm-card-look-ignition-1-abcd44445555"
    verdicts = [
        {"look_id": "LOOK-Ignition-blind_round-1-b7a947", "kind": "blind_round", "mod": "Ignition",
         "commit": "37c47ab3730f0000", "verdict": "REFUSE", "starts_fix": True, "sealed": True, "spend_tokens": 3_385_862},
        {"kind": "judge_loop", "look_kind": "blind_round", "mod": "Ignition", "unit": u_repairs,
         "commit": "37c47ab3730f0000", "cause": "circle",
         "looks": ["LOOK-Ignition-blind_round-1-b7a947"],
         "repairs": [{"commit": "49ad9b64", "kind": "mod_fault"}], "neutral_reads": [{"bar": "x"}]},
        {"look_id": "LOOK-Ignition-blind_round-1-7542cf", "kind": "blind_round", "mod": "Ignition",
         "commit": "47178a05cdce0000", "verdict": "REFUSE", "starts_fix": True, "sealed": True, "spend_tokens": 733_453},
        {"kind": "judge_loop", "look_kind": "blind_round", "mod": "Ignition", "unit": u_failed_fix,
         "commit": "47178a05cdce0000", "cause": "real_stop", "looks": ["LOOK-Ignition-blind_round-1-7542cf"],
         "repairs": [], "why": "the repair must publish from its assigned clone"},
        {"kind": "judge_loop", "look_kind": "blind_round", "mod": "Ignition", "unit": u_empty,
         "commit": "eeee000011110000", "cause": "real_stop", "looks": [], "repairs": [],
         "why": "malformed judge verdict after re-ask"},
        {"look_id": "LOOK-Ignition-blind_round-1-999999", "kind": "blind_round", "mod": "Ignition", "unit": u_partial,
         "commit": "ffff222233330000", "verdict": "PASS", "starts_fix": False, "sealed": True, "spend_tokens": 500_000},
    ]
    store = tempfile.mkdtemp(prefix="stage_ceiling_unm_store_")
    try:
        with open(os.path.join(store, u_partial + ".spend.json"), "w", encoding="utf-8") as fh:
            json.dump({"unit": u_partial, "mod": "Ignition", "kind": "blind_round", "token_unit": "weighted_v2",
                       "tokens": 500_000, "processes": 2, "unmeasured": True, "complete": True}, fh)
        with patch.dict(os.environ, {"RM_ROLE_UNIT": u_crash, "RM_CARDS_LOOK_STORE": store}), \
             patch.object(C, "blocked", lambda *a, **k: None), \
             patch.object(MD, "account_gate", lambda: (True, "")), \
             patch.object(MD, "stage_spend", lambda *a, **k: (0, 100_000_000)):
            bounded_crash = JB.card_launch_runner(
                "Ignition", "blind_round", "opus", 50_000_000,
                lambda argv, **k: subprocess.CompletedProcess(argv, 143, stdout="", stderr="killed"))
            bounded_crash(["claude", "-p", "--model", "opus"])
            bounded_crash.finalize_spend()
        u_running = "rm-card-look-ignition-1-aaaa22223333"
        verdicts.append(dict(verdicts[-1], unit=u_running, look_id="LOOK-Ignition-blind_round-1-888888"))
        with open(os.path.join(store, u_running + ".spend.json"), "w", encoding="utf-8") as fh:
            json.dump({"unit": u_running, "mod": "Ignition", "kind": "blind_round", "token_unit": "weighted_v2",
                       "tokens": 500_000, "processes": 1, "unmeasured": False, "complete": False}, fh)
        f = _gather_with_verdicts("Ignition", verdicts, look_store_dir=store, arrived={"blind_challenge": IGN_ARRIVED})
        check(u_running not in f["run_tokens"],
              "an-incomplete-card-look-stays-unmeasured: a sealed PASS cannot replace an in-progress unit's spend")
        units_all = (u_repairs, u_failed_fix, u_empty, u_partial, u_crash, u_running)
        book = [{"cycle": 1, "visit_id": "0.2.0#1", "at": IGN_ARRIVED + 100 + i, "program_look": True,
                 "unit": u, "cap_tokens": 50_000_000}
                for i, u in enumerate(units_all)]
        got = MD.stage_spent(f, "blind_challenge", book, {}, units=True)
        want_caps = {u: 50_000_000 for u in units_all}
        check(got == want_caps,
              "an-incomplete-card-look-stays-unmeasured: every incomplete card look keeps its 50M cap (read %s)" % got)
        got_unm = MD.unmeasured_units(f, "blind_challenge", book, {})
        check(got_unm == sorted(want_caps),
              "an-incomplete-card-look-stays-unmeasured: every incomplete card look stays in unmeasured_units (read %s)"
              % got_unm)
    finally:
        shutil.rmtree(store, ignore_errors=True)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    only = set(argv[argv.index("--only") + 1:]) if "--only" in argv else None
    check(MD.RV.active() == {}, "isolation: the test's own void store is empty (read %d standing voids)"
          % len(MD.RV.active()))
    for t in (t_counts_only_since_arrival, t_a_move_within_the_stage_is_not_an_arrival,
              t_unknown_arrival_counts_every_run, t_void_runs_spend_nothing, t_this_steps_launches_count,
              t_counts_weighted_tokens_not_list_dollars, t_a_run_that_never_started_spends_nothing,
              t_a_stage_past_the_ceiling_still_stops, t_a_launch_before_arrival_counts_nothing,
              t_another_providers_run_counts_no_claude_tokens, t_an_unmeasured_run_is_named_in_the_stop,
              t_a_card_look_counts_its_measured_spend_not_its_cap, t_an_incomplete_card_look_stays_unmeasured, t_a_box_run_charged_at_its_cap_is_named_in_the_stop):
        if only is not None and t.__name__ not in only:
            continue
        print("== %s" % t.__name__)
        try:
            t()
        except Exception as e:      # noqa: BLE001
            check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    if FAILS:
        print("FAILED %d: %s" % (len(FAILS), "; ".join(FAILS[:8])))
        return 1
    print("PASS selftest_stage_ceiling_arrival")
    return 0


if __name__ == "__main__":
    sys.exit(main())
