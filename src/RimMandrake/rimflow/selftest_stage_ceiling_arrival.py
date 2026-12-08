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
    got = MD.stage_spent(f, "in_game", [{"unit": "u-new", "cap_tokens": 15 * T}], {})
    check(near(got, 50.47), "this-steps-launches-count: a launch not yet placed counts at its cap (read %s, bar %s)"
          % (got, int(50.47 * T)))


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
            {"unit": "rm-detached-bench-claude-1", "at": 4e9, "cap_tokens": 5_000_000}]
    got = MD.stage_spent(f, "blind_challenge", book, {}, units=True)
    check(got.get("whole-job:RIMMANDRAKE_X_Y_Z") == 0 and got.get("rm-codex-job-abc") == 0
          and got.get("rm-gemini-job-22b48844fc5d4a49bb73245515f0036f") == 0,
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


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    only = set(argv[argv.index("--only") + 1:]) if "--only" in argv else None
    check(MD.RV.active() == {}, "isolation: the test's own void store is empty (read %d standing voids)"
          % len(MD.RV.active()))
    for t in (t_counts_only_since_arrival, t_a_move_within_the_stage_is_not_an_arrival,
              t_unknown_arrival_counts_every_run, t_void_runs_spend_nothing, t_this_steps_launches_count,
              t_counts_weighted_tokens_not_list_dollars, t_a_run_that_never_started_spends_nothing,
              t_a_stage_past_the_ceiling_still_stops, t_a_launch_before_arrival_counts_nothing,
              t_another_providers_run_counts_no_claude_tokens, t_an_unmeasured_run_is_named_in_the_stop):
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
