#!/usr/bin/env python3
"""selftest_judge_malformed_alert.py: the promises of design/specs/2026-12-14-judge-malformed-alert/boundary.md,
one test each, by name, each with a planted fault.

The user, 2026-12-14: "A judge emitting malformed results should alert the conductor immediately. That's a major fault."
Danger: a judge that always answered malformed ended its loop as `wait`, which spends no trial and starts a fresh look, so it was
asked again on every fresh look until the stage's spend stop, and nobody was told. Fixtures only: a temporary repository, a
stand-in judge, a temporary look store and a temporary Conductor log. No model call and no game.

    python3 src/RimMandrake/rimflow/selftest_judge_malformed_alert.py [--only t_name,...]     exit 0 all pass, 1 a failure
"""
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "Utils")]
_ISOLATE = tempfile.mkdtemp(prefix="st_jma_")
os.environ["RM_CARDS_LOOK_STORE"] = os.path.join(_ISOLATE, "looks")
os.environ["RM_CONDUCTOR_LOG"] = os.path.join(_ISOLATE, "conductor_log.md")
import selftest_walk_look as SWL  # noqa: E402  (it points the environment at a store of its own on import: each test sets its own below)
import selftest_judge_loop_preflight as P  # noqa: E402  its fixtures: a stand-in judge that gives answers in turn
import selftest_report_cards as RCT  # noqa: E402
import judge_beside as JB  # noqa: E402
import judge_malformed_stop as JMS  # noqa: E402

FAILS = []
MOD = RCT.MOD
LOG = os.environ["RM_CONDUCTOR_LOG"]


def ok(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)
    return cond


def fresh():
    """A look store and a Conductor log of their own for one test."""
    d = tempfile.mkdtemp(dir=_ISOLATE)
    os.environ["RM_CARDS_LOOK_STORE"] = os.path.join(d, "looks")
    os.environ["RM_CONDUCTOR_LOG"] = global_log = os.path.join(d, "log.md")
    return global_log


def lines(log):
    try:
        with open(log, encoding="utf-8") as fh:
            return [x for x in fh.read().splitlines() if "NEEDS CONDUCTOR (judge malformed)" in x]
    except FileNotFoundError:
        return []


def t_a_second_malformed_verdict_writes_one_conductor_line_at_once():
    log = fresh()
    prefixes = []

    def long_malformed(sha):
        v = P._malformed(sha)
        # The stand-in's verdict is dumped with sorted keys. Put a marker at character 301.
        pad = "xy"[len(prefixes)]
        v["answer"] = pad * (300 - len('{"answer": "')) + "PAST_CUTOFF" + pad * 900
        prefixes.append(json.dumps(v, sort_keys=True)[:300])
        return v

    out, asks = P._asked([long_malformed, long_malformed])
    got = lines(log)
    one = isinstance(out, JB.HarnessFault) and len(got) == 1
    text = got[0] if got else ""
    named = (MOD in text and "B1" in text and "code_fix" in text and "would_pass" in text
             and re.search(r"model \S+", text) is not None and text.count("Answer 1:") == 1 and text.count("Answer 2:") == 1)
    cut = len(prefixes) == 2 and "PAST_CUTOFF" not in text and all(
        "Answer %d: %r." % (i, prefix) in text for i, prefix in enumerate(prefixes, 1))
    stop = [s for s in JMS.stops().values()]
    lift_cmd = len(stop) == 1 and ("judge_beside.py lift " + stop[0]["id"]) in text
    kept = len(stop) == 1 and stop[0]["answers"] == prefixes
    # the correct case stays green: a first malformed verdict that the one re-ask repairs writes no line and no stop
    log2 = fresh()
    fixed, _ = P._asked([P._malformed, RCT._valid_refusal])
    quiet = isinstance(fixed, dict) and fixed.get("verdict") == "REFUSE" and not lines(log2) and not JMS.stops()
    return ok(one and named and cut and lift_cmd and kept and quiet,
              "a-second-malformed-verdict-writes-one-conductor-line-at-once: %d line (%s), lift command %s, the stop keeps both answers cut to "
              "%d characters %s, a repaired first answer writes none %s" % (len(got), "names mod, check, model, answers and "
              "fault" if named else "FIELDS MISSING: " + text[:200], lift_cmd, JMS.ANSWER_CHARS, kept, quiet)
              + ", exact log excerpts %s" % cut)


def t_answer_prefix_preserves_whitespace():
    log = fresh()
    answers = [" " * 300 + "invalid verdict", "first\n  second\t" + "z" * 300]
    JMS.record("code_fix", MOD, ["B1"], "opus", answers, "planted")
    got = lines(log)
    prefixes = [a[:300] for a in answers]
    kept = next(iter(JMS.stops().values()))["answers"]
    quoted = len(got) == 1 and all("Answer %d: %r." % (i, prefix) in got[0]
                                   for i, prefix in enumerate(prefixes, 1))
    return ok(kept == prefixes and quoted, "original answer prefixes stored %s and quoted on one line %s"
              % (kept == prefixes, quoted))


def t_the_same_event_stops_every_further_look_of_that_judge_kind_on_that_check():
    log = fresh()
    first, _ = P._asked([P._malformed, P._malformed])
    stop_id = next(iter(JMS.stops()))
    again, asks = P._asked([RCT._valid_refusal])           # the next look: the judge must not be asked
    refused = isinstance(again, JB.MalformedStop) and isinstance(again, JB.RouteWait) and asks == []
    text = str(again)
    repair = "REPAIR:" in text and stop_id in text and "judge_beside.py lift" in text and "NEEDS CONDUCTOR (judge malformed)" in text
    # it spends no trial of the mod: a wait, which the tick reads as no fault and no try
    import maturation_autonomy as AUT
    import maturation_dispatch as MD
    waits = AUT.wait_refusal(text) and MD.card_look_refusal_spends(text) is False
    # another judge kind, another check, another scene and another mod are not stopped
    other_kind = not JMS.open_stops(MOD, "blind_round", checks=["B1"])
    other_check = not JMS.open_stops(MOD, "code_fix", checks=["B9"])
    other_mod = not JMS.open_stops("OtherMod", "code_fix", checks=["B1"])
    same = bool(JMS.open_stops(MOD, "code_fix", checks=["B1"]))
    JMS.record("live_game", MOD, ["B1"], "opus", ["a", "b"], "planted", scene="bay_a", store=os.environ["RM_CARDS_LOOK_STORE"])
    other_scene = not JMS.open_stops(MOD, "live_game", scene="bay_b", checks=["B1"])
    same_scene = bool(JMS.open_stops(MOD, "live_game", scene="bay_a", checks=["B1"]))
    one_line = len(lines(log)) == 2                          # only code_fix and live_game stops wrote a line; refused look wrote none
    # the tick's launch of a blind look reads the same stop before it makes a clone or starts a unit
    JMS.record("blind_round", MOD, ["B1", "B2"], "opus", ["a", "b"], "planted", store=os.environ["RM_CARDS_LOOK_STORE"])
    launched = []

    def never_called(*a, **k):
        launched.append((a, k))
        return subprocess.CompletedProcess(a, 0, "", "")

    with patch.object(MD.RC, "git_head", return_value="a" * 40), \
            patch.object(MD.subprocess, "run", return_value=subprocess.CompletedProcess(["git"], 0, "", "")), \
            patch.object(JB, "built_or_refuse", lambda *a, **k: None):
        rc_tick, msg_tick, unit_tick = MD.launch_card_look(_ISOLATE, MOD, "opus", 1, 0.0, 1000.0, runner=never_called)
    tick = (rc_tick == 2 and unit_tick is None and not launched and AUT.wait_refusal(msg_tick)
            and MD.card_look_refusal_spends(msg_tick) is False and "REPAIR:" in msg_tick)
    return ok(first is not None and refused and repair and waits and other_kind and other_check and other_mod and same
              and other_scene and same_scene and one_line and tick,
              "the-same-event-stops-every-further-look-of-that-judge-kind-on-that-check: refused %s with a REPAIR line naming "
              "the stop and its log line %s, a wait that spends no trial %s, other kind/check/mod/scene free %s, one log line %s, the "
              "tick's launch reads it %s" % (refused, repair, waits, other_kind and other_check and other_mod and other_scene and same_scene,
                                             one_line, tick))


def t_only_the_conductors_command_lifts_the_stop():
    fresh()
    P._asked([P._malformed, P._malformed])
    stop_id = next(iter(JMS.stops()))
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        no_why = None
        try:
            JB.main(["lift", stop_id])
        except SystemExit as exc:
            no_why = exc.code
        unknown = JB.main(["lift", "JMS-nobody", "--why", "x"])
    still = bool(JMS.open_stops(MOD, "code_fix"))
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        lifted = JB.main(["lift", stop_id, "--why", "the judge's form is fixed in the brief"])
    free = not JMS.open_stops(MOD, "code_fix")
    again, asks = P._asked([RCT._valid_refusal])           # after the lift the judge is asked
    asked = isinstance(again, dict) and len(asks) == 1
    with contextlib.redirect_stderr(io.StringIO()):
        twice = JB.main(["lift", stop_id, "--why", "again"])
    return ok(no_why == 2 and unknown == 2 and still and lifted == 0 and free and asked and twice == 2,
              "only-the-conductors-command-lifts-the-stop: no --why refused (%s), unknown id refused (%s), the stop stood "
              "until the lift %s, the lift freed it %s, the next look asked the judge %s, a second lift refused (%s)"
              % (no_why, unknown, still, free, asked, twice))


def _walk_fixture():
    d = tempfile.mkdtemp(dir=_ISOLATE)
    return SWL, d, SWL._folder(d)


def _walk(SWL, d, judge, **kw):
    out = io.StringIO()
    rooms = tempfile.mkdtemp(dir=_ISOLATE)
    with contextlib.redirect_stdout(out), patch.object(SWL.WL, "_rooms", return_value=rooms), \
            patch.object(SWL.WL, "SHOW_PPC", SWL.SHOW):
        return SWL.WL.judge(d, mod="M", launch=judge, route=SWL._route, workers=1, passes=1, last=None, **kw)


def t_the_walk_judge_alerts_and_stops_in_the_same_way():
    log = fresh()
    SWL, d, doc = _walk_fixture()
    bad = SWL.FakeJudge(lambda n: "not json at all, I could not read the pictures")
    rec = _walk(SWL, d, bad)
    got = lines(log)
    stops = list(JMS.stops().values())
    asked_twice = len(bad.calls) == 2 * len(doc["stations"])        # each part: two answers, never a third
    one_each = len(got) == len(doc["stations"]) and len(stops) == len(doc["stations"]) \
        and all(s["kind"] == "walk_look" and s["mod"] == "M" and len(s["answers"]) == 2 for s in stops)
    # the next look of the same walk is refused before any judge is started
    again = SWL.FakeJudge(lambda n: SWL._clean(doc))
    rec2 = _walk(SWL, d, again)
    refused = not again.calls and "REPAIR:" in (rec2.get("why") or "") and rec2["state"] == SWL.WL.COULD_NOT_LOOK \
        and len(lines(log)) == len(got)
    # a walk of other stations is not stopped
    SWL2, d2, doc2 = _walk_fixture()
    other = [dict(st, key=st["key"] + "_other", name=st["name"] + "_other") for st in SWL.STATIONS]
    d3 = tempfile.mkdtemp(dir=_ISOLATE)
    doc3 = SWL._folder(d3, stations=other)
    free = SWL.FakeJudge(lambda n: SWL._clean(doc3))
    rec3 = _walk(SWL, d3, free)
    unstopped = bool(free.calls) and rec3["state"] == SWL.WL.READY
    return ok(rec["state"] == SWL.WL.COULD_NOT_LOOK and asked_twice and one_each and refused and unstopped,
              "the-walk-judge-alerts-and-stops-in-the-same-way: %d asks for %d stations %s, one line and one stop each %s, "
              "the next look refused with no judge started %s, other stations free %s"
              % (len(bad.calls), len(doc["stations"]), asked_twice, one_each, refused, unstopped))


def t_the_walk_grouping_reader_alerts_and_stops_in_the_same_way():
    log = fresh()
    import walk_look as WL
    rooms = tempfile.mkdtemp(dir=_ISOLATE)
    calls = []

    def launch(spec, text, resume=None):
        calls.append(text)
        return {"result": "no JSON here", "session_id": "s", "usage": {}}
    st = {"key": "ground_cords_modern", "name": "g", "look": "l", "test_now": "t"}
    entries = [{"id": "1-1", "src": "1", "n": 1, "cells": [1, 1, 1, 1], "file": "f", "what": "w"}]
    with patch.object(WL, "launch_spec", return_value={"cwd": rooms, "argv": ["claude"], "env": {}, "mode": "cold"}):
        read = WL._reader(launch, "opus", None, 2, rooms, "M")
        first = read(st, entries)
        n_first = len(calls)
        second = read(st, entries)
    stop = JMS.open_stops("M", WL.GROUP_KIND, checks=["ground_cords_modern"])
    return ok(first[0] is None and n_first == 2 and len(calls) == 2 and second[0] is None and "REPAIR:" in second[1]
              and len(lines(log)) == 1 and len(stop) == 1,
              "the-walk-grouping-reader-alerts-and-stops-in-the-same-way: asked %d times (not a third), one line %d, the "
              "second read made no call and says %r" % (n_first, len(lines(log)), (second[1] or "")[:60]))


def t_the_cleanse_reviewer_alerts_and_stops_in_the_same_way():
    log = fresh()
    import selftest_designer_cleanse as SDC
    DC = SDC.DC
    repo = SDC.fake_repo()
    SDC.lay(SDC.good(), repo=repo)
    nojson = {"is_error": False, "result": "I liked it."}
    fx = SDC.FX(repo, claude=[nojson, {"is_error": False, "result": "Still no JSON."}])
    with contextlib.redirect_stdout(io.StringIO()):
        rec = DC.review_mod("Demo", fx, author="codex")
    got = lines(log)
    told = rec["state"] == "blocked" and len(got) == 1 and "I liked it." in got[0] and "Still no JSON." in got[0]
    n = [c[0] for c in fx.calls].count("claude")
    repo2 = SDC.fake_repo()
    SDC.lay(SDC.good(), repo=repo2)
    fx2 = SDC.FX(repo2, claude=[SDC.review_json([])], blinds=[SDC.sort_right])
    with contextlib.redirect_stdout(io.StringIO()):
        rec2 = DC.review_mod("Demo", fx2, author="codex")
    refused = rec2["state"] == "blocked" and [c[0] for c in fx2.calls].count("claude") == 0 and len(lines(log)) == 1
    return ok(told and n == 2 and refused,
              "the-cleanse-reviewer-alerts-and-stops-in-the-same-way: blocked with one line naming both answers %s after %d "
              "asks, the next review made no call %s" % (told, n, refused))


def t_converge_respects_a_stopped_cold_sort():
    import selftest_designer_cleanse as SDC
    log = fresh()
    repo, out = SDC.proposal()
    SDC.legacy_review(out, [SDC.STR])
    bad = {"is_error": False, "result": "no JSON"}
    fx = SDC.FX(repo, blinds=[bad, bad, SDC.sort_right])
    fx.snap()
    with contextlib.redirect_stdout(io.StringIO()):
        first = SDC.DC.converge_mod("Demo", fx, clone=repo)
        stops = JMS.open_stops("Demo", SDC.DC.REVIEWER_KIND)
        before = len(fx.calls)
        again = SDC.DC.converge_mod("Demo", fx, clone=repo)
    calls = [c[0] for c in fx.calls]
    return ok(first["state"] == again["state"] == "blocked" and len(stops) == len(lines(log)) == 1
              and calls[:before].count("blind") == 2 and not calls[before:]
              and JMS.refusal(stops[0]) in again["why"],
              "converge stops after two unreadable cold sorts and gives repair on retry, calls %s then %s"
              % (calls[:before], calls[before:]))


def t_a_stop_that_cannot_be_read_is_never_no_stop():
    fresh()
    os.makedirs(os.environ["RM_CARDS_LOOK_STORE"], exist_ok=True)
    with open(JMS.path(), "w", encoding="utf-8") as fh:
        fh.write("{not json\n")
    try:
        JB.refuse_if_malformed_stopped(MOD, "code_fix")
        what = "no refusal"
    except JB.CouldNotLook as exc:
        what = "could not look: %s" % str(exc)[:60]
    return ok(what.startswith("could not look"),
              "a-stop-that-cannot-be-read-is-never-no-stop: an unreadable stop file reads %s, never as no stop" % what)


def t_a_test_process_never_writes_a_stop_to_the_real_look_store():
    import detached_helper as DH
    real = os.path.join(DH.state_dir(), "judge_looks")
    try:
        JMS.record("code_fix", MOD, ["B1"], "opus", ["a", "b"], "planted", store=real, need=lambda *_: None)
        wrote = True
    except JMS.TestWroteRealStore:
        wrote = False
    return ok(not wrote and not os.path.exists(os.path.join(real, JMS.FILE)),
              "a-test-process-never-writes-a-stop-to-the-real-look-store: refused %s, no file at %s" % (not wrote, real))


def t_a_live_look_without_restage_prints_the_repair_line_that_names_the_flag():
    fresh()
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        JB.restage_repair(None, None)
        missing = err.getvalue()
    err2 = io.StringIO()
    with contextlib.redirect_stderr(err2):
        JB.restage_repair("python3 stage.py --scene s", None)
        JB.restage_repair(None, "the scene lives in this process")
    named = missing.startswith("REPAIR:") and "--restage" in missing and "--no-restage" in missing
    # through main(): the live look of a call with no flag prints it; a call with the flag prints none, and passes the command on
    seen, printed = {}, {}

    def run(argv):
        e = io.StringIO()
        with patch.object(JB, "live_look", lambda *a, **k: seen.update(restage=k.get("restage")) or {"verdict": "PASS"}), \
                patch.object(JB, "published_commit", lambda root, sha: sha), \
                patch.object(JB, "built_or_refuse", lambda *a, **k: None), patch.object(JB, "dry_room_or_refuse", lambda *a, **k: None), \
                patch.object(JB, "_git", lambda *a, **k: b"a" * 40), \
                contextlib.redirect_stderr(e), contextlib.redirect_stdout(io.StringIO()), \
                patch("control.blocked", lambda *a, **k: None):
            rc = JB.main(["look", MOD, "live_game", "--sha", "a" * 40, "--scene", "sc", "--model", "opus"] + argv)
        return rc, e.getvalue()
    rc1, e1 = run([])
    rc2, e2 = run(["--restage", "python3 stage.py --scene sc"])
    flag_passed = seen.get("restage") == "python3 stage.py --scene sc"
    # --restage reaches reload_deployed_build inside _live_look when the loaded build is wrong
    reloaded = []

    class FakeBridge:
        def close(self):
            pass

    class FakeLive:
        def __init__(self, *a, **k):
            self.commit = "a" * 40
            self.contract = {"bars": ["B1"]}
            self.calls = 0

        def holder(self, _g):
            return "gen-1"

        def identity(self):
            self.calls += 1
            if self.calls == 1:
                raise JB.WrongBuild("stale dll")
            return "build-ok", "list-ok"

    import scene_world
    with patch.object(JB, "scene_contract_at", lambda *a, **k: {"bars": ["B1"]}), \
            patch.object(scene_world, "bridge", lambda _g: FakeBridge()), \
            patch.object(JB, "card_launch_runner", lambda *a, **k: (lambda *_a, **_k: {})), \
            patch.object(JB, "LiveEvidence", FakeLive), \
            patch.object(JB, "reload_deployed_build", lambda root, mod, commit, g, restage, why: reloaded.append(restage)), \
            patch.object(JB, "look", lambda *a, **k: {"verdict": "PASS"}), \
            patch.object(JB, "run_card_remediation",
                         lambda root, mod, kind, commit, model, runner, inspect, **k: inspect(commit, None, None, None)):
        res_live = JB._live_look(_ISOLATE, MOD, "a" * 40, "opus", lambda *a, **k: {}, "ArchBig", "ArchBig", "sc",
                                 restage="python3 stage.py --scene sc")
    reached_reload = res_live == {"verdict": "PASS"} and reloaded == ["python3 stage.py --scene sc"]
    return ok(named and not err2.getvalue() and rc1 == 0 and "REPAIR:" in e1 and "--restage" in e1 and rc2 == 0
              and "REPAIR:" not in e2 and flag_passed and reached_reload,
              "a-live-look-without-restage-prints-the-repair-line-that-names-the-flag: the line names the flag %s, with the "
              "flag or the reason none is printed %s, main prints it for a bare call %s, passes the command on %s, and reaches "
              "reload_deployed_build %s"
              % (named, not err2.getvalue(), "REPAIR:" in e1, flag_passed, reached_reload))


SCAN_SKIP = ("selftest_", "Calibration", "calibration", "judge_beside.py")
LOOK_LINE = re.compile(r"judge_beside\.py.*\blook\b.*\blive_game\b")


def callers_without_the_flag(root):
    """-> [(path, line number)] of each line of a program under src/ that starts or prints a live look and names neither flag."""
    bad = []
    src = os.path.join(root, "src", "RimMandrake")
    for base, _dirs, files in os.walk(src):
        for f in files:
            if not f.endswith(".py") or any(k in f for k in SCAN_SKIP):
                continue
            path = os.path.join(base, f)
            try:
                with open(path, encoding="utf-8") as fh:
                    text = fh.read().splitlines()
            except (OSError, UnicodeDecodeError):
                continue
            for n, line in enumerate(text, 1):
                if LOOK_LINE.search(line) and "--restage" not in line and "--no-restage" not in line:
                    bad.append((os.path.relpath(path, root), n))
    return bad


def t_every_caller_that_stages_a_scene_and_starts_a_live_look_passes_restage():
    root = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
    bad = callers_without_the_flag(root)
    # planted fault: a caller line with neither flag is found, one with a flag is not
    d = tempfile.mkdtemp(dir=_ISOLATE)
    os.makedirs(os.path.join(d, "src", "RimMandrake", "X"))
    with open(os.path.join(d, "src", "RimMandrake", "X", "caller.py"), "w", encoding="utf-8") as fh:
        fh.write("cmd = 'python3 src/RimMandrake/rimflow/judge_beside.py look Mod live_game --sha s --scene a'\n"
                 "ok = 'python3 src/RimMandrake/rimflow/judge_beside.py look Mod live_game --sha s --scene a --restage \"c\"'\n")
    planted = callers_without_the_flag(d)
    # vine_crown_owner's own call (a subprocess, whose scene lives in its process) says so
    with open(os.path.join(root, "src", "RimMandrake", "LeaningScrub", "vine_crown_owner.py"), encoding="utf-8") as fh:
        owner = "'--no-restage'" in fh.read()
    with open(os.path.join(root, "src", "RimMandrake", "rimflow", "roles", "builder.md"), encoding="utf-8") as fh:
        role = fh.read()
    told = "--restage" in role and "REPAIR line that names the flag" in role and "--no-restage" in role
    return ok(not bad and planted == [(os.path.join("src", "RimMandrake", "X", "caller.py"), 1)] and owner and told,
              "every-caller-that-stages-a-scene-and-starts-a-live-look-passes-restage: %d program lines without a flag %s, the "
              "planted bare caller is found %s, the in-process caller says why %s, the builder role names both flags %s"
              % (len(bad), bad[:3], planted != [], owner, told))


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    only = set(argv[argv.index("--only") + 1].split(",")) if "--only" in argv else None
    import selftest_maturation as SM
    SM.stub_built()
    tests = [t_a_second_malformed_verdict_writes_one_conductor_line_at_once,
             t_answer_prefix_preserves_whitespace,
             t_converge_respects_a_stopped_cold_sort,
             t_the_same_event_stops_every_further_look_of_that_judge_kind_on_that_check,
             t_only_the_conductors_command_lifts_the_stop,
             t_the_walk_judge_alerts_and_stops_in_the_same_way,
             t_the_walk_grouping_reader_alerts_and_stops_in_the_same_way,
             t_the_cleanse_reviewer_alerts_and_stops_in_the_same_way,
             t_a_stop_that_cannot_be_read_is_never_no_stop,
             t_a_test_process_never_writes_a_stop_to_the_real_look_store,
             t_a_live_look_without_restage_prints_the_repair_line_that_names_the_flag,
             t_every_caller_that_stages_a_scene_and_starts_a_live_look_passes_restage]
    try:
        for test in tests:
            if only is None or test.__name__ in only:
                test()
    finally:
        shutil.rmtree(_ISOLATE, ignore_errors=True)
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
