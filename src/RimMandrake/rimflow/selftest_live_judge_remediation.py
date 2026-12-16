#!/usr/bin/env python3
"""Section 13 simulation through the production judge CLI with fixture transports."""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from selftest_report_cards import JB, MD, MOD, RCON, _CONTROL, _TMP, _make_mod_repo, _valid_refusal, commit_file, git

import detached_helper as DH
import game_lock as GL
import game_names
import scene_world


# DirectSun 0.1.0, look LOOK-DirectSun-blind_round-1-99b9e4 (2026-12-11), from design/concepts/DirectSun/version/
# judge_looks/verdicts.jsonl: the clauses that earlier looks a45fa4 and ed13e9 passed (inv_shade_lessons and
# inv_legacy_strip prove offline, the rest prove in game with an offline check) and the 14 clauses the card look on HEAD
# owed, each decided only by a live scene or the walk, all classed LATER STAGE with no refusal.
DS_PASSED = ["inv_direct_sun_heat", "inv_fixed_sun", "inv_wall_lee", "inv_tree_crowns", "inv_mountain_shade",
             "inv_air_heat", "inv_sand_glare", "inv_decoy_tarp", "inv_shade_lessons", "inv_sky_light", "inv_legacy_strip",
             "inv_shade_takes_light", "sun_felt_by_height", "sun_stands_still", "solid_things_cast_lee",
             "crowns_shade_ground", "mountain_long_shadow", "shade_takes_light", "sand_glare", "one_rule_every_map",
             "switches_off_cleanly", "inv_shade_haze", "inv_settings"]
DS_LATER = ["inv_cover", "inv_standing_lee_casters", "inv_shade_readable", "inv_drawn_crown_shadow", "inv_moving_shade",
            "inv_shade_hop", "inv_mirage", "inv_sun_pathing", "cover_takes_sun", "mountain_band_drawn", "shade_readable",
            "animals_dash_shade", "colonists_keep_to_shade", "whole_camp_under_the_mountain"]
DS_OFFLINE = ("inv_shade_lessons", "inv_legacy_strip")
LATER_CASES = ("later_stage_close", "later_stage_open", "directsun_replay")


def simulate(case, kind="live_game"):
    root, _, table = _make_mod_repo()
    base = "design/concepts/%s/version/" % MOD
    source = "src/RimMandrake/%s/Kernel.cs" % MOD
    table["bars"] = [{"id": "B1", "text": "works cleanly", "proves_at": "6" if kind == "live_game" else "4-5",
                      "decides": ["B1"]}]
    if kind == "blind_round":
        commit_file(root, base + "VERSION.json", json.dumps({"version": table["version"]}))
        commit_file(root, base + "stage_record.json", json.dumps({"version": table["version"],
                                                                  "stage": "blind_challenge",
                                                                  "cycles": {"total": 2, "visit": 1}, "moves": []}))
    passed_ids, later_ids = ["B1"], ["B2"]
    if case == "directsun_replay":
        passed_ids, later_ids = DS_PASSED, DS_LATER
        table["bars"] = [{"id": b, "text": "bar " + b, "proves_at": "4-5" if b in DS_OFFLINE else "6", "decides": [b]}
                         for b in DS_PASSED + DS_LATER]
        table["tests"] = {b: {"id": b, "bar": b, "kind": "offline" if b in DS_OFFLINE else "scene",
                              "stage": "4-5" if b in DS_OFFLINE else "6", "command": "check " + b,
                              "file": source, "reads": ["src/RimMandrake/Utils/shared_helper.py"]}
                          for b in DS_PASSED + DS_LATER}
    elif case in LATER_CASES:
        # DirectSun 0.1.0, 2026-12-11: its earlier looks passed every bar that has an offline check; the fresh card look on
        # HEAD owed only bars whose one check is a live scene, and classed them all LATER STAGE
        table["bars"].append({"id": "B2", "text": "shows in the game", "proves_at": "6", "decides": ["B2"]})
        table["tests"]["B2"] = {"id": "B2", "bar": "B2", "kind": "scene", "stage": "6", "command": "scene B2"}
    if case == "scene_scope":
        table["bars"].append({"id": "B2", "text": "the scene includes another reading", "proves_at": "6",
                              "decides": ["B1"]})
    commit_file(root, base + "test_table.json", json.dumps(table))
    scene_path = base + "judge_look_scenes.json"
    scene = {"bars": ["B1"], "captures": {"station": [1, 2, 3, 4]}, "state_reads": ["station"]}
    sha = commit_file(root, scene_path, json.dumps({"scenes": {"fixture": scene}}))
    git(root, "update-ref", "refs/remotes/origin/main", sha)
    transcripts = Path(tempfile.mkdtemp(dir=_TMP))
    store = os.path.join(transcripts, "judge-store")
    fixer_clone = tempfile.mkdtemp(dir=_TMP)
    git(root, "clone", "-q", root, fixer_clone)
    git(fixer_clone, "config", "user.email", "t@example.invalid")
    git(fixer_clone, "config", "user.name", "t")
    git(fixer_clone, "update-ref", "refs/remotes/origin/main", sha)
    prepared, judged, fixed, checks, captured, closed, publications = [], [], [], [], [], [], []
    packet_inputs = {}
    if case in LATER_CASES and case != "later_stage_open":      # "open": the offline bar holds no sealed blind PASS
        JB.seal_verdict(root, MOD, {
            "look_id": "LOOK-%s-blind_round-1-seed01" % MOD, "mod": MOD, "kind": "blind_round", "card": "blind_challenge",
            "commit": sha, "version": table["version"], "scope": passed_ids, "verdict": "PASS",
            "passed": [{"clause": b, "evidence": [source]} for b in passed_ids], "refusals": [], "later_stage": [],
            "could_not_look": [], "bar_flawed": [], "to_his_eye": [], "polish": [], "void": False,
            "starts_fix": False, "holds_card": False, "calibration_status": "CALIBRATED",
            "spend_tokens": 1, "at": "2026-12-11T20:00:00Z"})
    repaired_by = []
    game_commit = sha
    game_generation = 23
    driver_events = []
    bridge_calls = []
    fingerprints = {}
    scope_start = None
    look_inputs = JB.look_inputs
    gather = JB.gather_live_evidence

    def scoped_inputs(*args, **kwargs):
        nonlocal scope_start
        result = look_inputs(*args, **kwargs)
        scope_start = len(bridge_calls)
        return result

    def gather_packet(*args, **kwargs):
        # The packet needs its own evidence. Any additional read can reject a moving scene.
        start = len(bridge_calls)
        evidence = gather(*args, **kwargs)
        fingerprints[game_commit] = evidence["scene_fp_start"]
        packet_calls = bridge_calls[start:]
        # The fingerprint reads the map and station. The packet reads the station once more.
        assert Counter(packet_calls) == Counter({
            "rimworld/pause_game": 1, "rimworld/get_game_info": 1, "jawa/map_info": 1,
            "jawa/list_things": 2, "jawa/site_census": 1, "jawa/artboard_capture": 1,
        }), packet_calls
        del bridge_calls[start:]
        return evidence

    def query_driver(game):
        driver_events.append(("query", game_generation))
        return {"mine": True, "generation": game_generation}

    selected_game = game_names.show("b")
    sealed_unit = "fixture-live-judge-" + case

    def image_bytes(commit):
        # Actual decodable pixels preserve the old exact build-to-capture check.
        from PIL import Image
        data = io.BytesIO()
        Image.frombytes("L", (len(commit), 1), commit.encode()).save(data, format="PNG")
        return data.getvalue()

    class Bridge:
        def call(self, tool, args):
            assert not closed
            bridge_calls.append(tool)
            if tool == "jawa/artboard_capture":
                Path(args["path"]).write_bytes(image_bytes(game_commit))
                driver_events.append(("capture", game_generation))
                captured.append(game_commit)
                return {"fileSizeBytes": len(image_bytes(game_commit)), "cameraRestored": True}
            if tool == "rimworld/get_game_info":
                return {"ticksGame": 42}
            if tool == "jawa/site_census":       # a quiet site: one map, nothing on it (judge_beside.site_reading)
                import site_watch as SW
                return {"success": True, "ticksGame": 42, "storyteller": False, "queued": 0,
                        "maps": SW.quiet_fixture()["maps"]}
            return {"success": True, "isCompleteList": True}

        def close(self):
            closed.append(game_generation)

    def identity(live):
        assert not closed and live.commit == game_commit
        return game_commit, "fixture-list"

    def model(argv, *, cwd, env, input=None, **_):
        nonlocal game_commit, game_generation
        answer = "READY"
        resume = argv[argv.index("--resume") + 1] if "--resume" in argv else None
        sid = argv[argv.index("--session-id") + 1] if "--session-id" in argv else resume
        # the one re-ask of a malformed verdict resumes the judge's own session with the faults named (JB.reask_or_same):
        # the fixture answers it from the packet that the session was given, as the real session holds it
        reask = input.startswith(JB.REASK_PROMPT) and "--fork-session" not in argv
        if reask:
            input = packet_inputs[resume] + "\nCorrect these contract errors in your answer: " + input[len(JB.REASK_PROMPT):]
        elif input.startswith("Judge packet\n"):
            packet_inputs[sid] = input
        if "--tools" in argv and argv[argv.index("--tools") + 1] == "Read":
            prepared.append(sid)
        elif "--add-dir" in argv:
            assert resume == judged[-1][0]
            assert not closed and "--fork-session" not in argv
            assert JB.read_sealed_verdicts(root, MOD)[-1]["verdict"] == "REFUSE"
            assert "Correct these contract errors" not in input
            clone = argv[argv.index("--add-dir") + 1]
            assert os.path.realpath(clone) != os.path.realpath(cwd)
            assert env["RM_JUDGE_FIXER"] == resume
            holds = JB.FileHold(os.path.join(store, "file_holds"))
            assert holds.held_by(source) == ("B1", resume)
            check_file = "src/RimMandrake/%s/check_fixture.py" % MOD
            check = [sys.executable, check_file]
            if case == "already_repaired":
                # another builder's commit repaired the fault after the judged commit, before this fixer ran
                other = commit_file(clone, source, "class Kernel { int ok() => 2; }\n")
                if "already_repaired_by" not in input or judged[-1][1] not in input:
                    answer = {"stop_reason": "fault_not_present_at_baseline: no test can be red on the baseline"}
                    (transcripts / (sid + ".jsonl")).write_text("{}\n")
                    return subprocess.CompletedProcess(argv, 0, json.dumps({
                        "session_id": sid, "result": json.dumps(answer),
                        "usage": {"input_tokens": 100, "output_tokens": 10, "cache_creation_input_tokens": 0,
                                  "cache_read_input_tokens": 0},
                        "modelUsage": {"claude-opus-4-7": {}}}), "")
            test_commit = commit_file(clone, check_file, "from pathlib import Path\nimport sys\n"
                                      "sys.exit('=> 2' not in Path(%r).read_text())\n" % source)
            if case == "already_repaired":    # only the test is published: red on the judged commit's source
                red = 0 if "=> 2" in git(clone, "show", judged[-1][1] + ":" + source) else 1
                game_commit = test_commit
            else:
                red = subprocess.run(check, cwd=clone).returncode
                game_commit = commit_file(clone, source, "class Kernel { int ok() => 2; }\n")
            if case == "scene_scope":
                updated = dict(scene, bars=["B1", "B2"])
                game_commit = commit_file(clone, scene_path, json.dumps({"scenes": {"fixture": updated}}))
            green = subprocess.run(check, cwd=clone).returncode
            checks.append((red, green))
            git(clone, "update-ref", "refs/remotes/origin/main", game_commit)
            if clone != root:
                git(root, "fetch", "-q", clone, game_commit + ":refs/remotes/origin/main")
            fixed.append(game_commit)
            if case == "lock_changed":
                game_generation += 1
            answer = {"commit": game_commit, "published_from": clone, "red_on_judged": red != 0,
                      "green_on_fix": green == 0, "test_id": check_file, "test_command": check,
                      "red_rc": red, "green_rc": green}
            if case == "already_repaired":
                answer["already_repaired_by"] = other
                repaired_by.append(other)
        elif input.startswith("Judge packet\n"):
            packet_text, _, correction = input.partition("\nCorrect these contract errors in your answer: ")
            packet, _ = json.JSONDecoder().raw_decode(packet_text.split("\n", 1)[1])
            assert reask or ("--fork-session" in argv and resume == prepared[0] and sid != resume)
            assert not closed and "RM_JUDGE_FIXER" not in env
            # Only a blind-round validator receives the original refusal case; no proposed solution is sent.
            if kind == "blind_round" and fixed:
                assert packet["evidence"]["blind_repairs"][0]["refusals"][0]["observed"]
                assert "smallest_fix" not in packet_text
            else:
                assert "wrong number" not in packet_text and "smallest_fix" not in packet_text
            assert packet["commit"] == game_commit
            if kind == "live_game":
                if not reask:
                    assert scope_start is not None
                    assert not bridge_calls[scope_start:], bridge_calls[scope_start:]
                capture, = packet["evidence"]["captures"]
                station, = packet["evidence"]["state_reads"]
                assert station["name"] == "station" and station["tick"] == 42 and station["build"] == game_commit, station
                assert station["data"] == {"success": True, "isCompleteList": True}, station
                assert (Path(cwd) / capture["path"]).read_bytes() == image_bytes(game_commit)
            judged.append((sid, packet["commit"], bool(correction)))
            if case in LATER_CASES:
                owed = later_ids if case != "later_stage_open" else passed_ids + later_ids
                assert sorted(packet["scope"]) == sorted(owed), packet["scope"]
                answer = {"verdict": "LATER STAGE",
                          "passed": [{"clause": b, "evidence": [source]} for b in passed_ids]
                          if case == "later_stage_open" else [],
                          "later_stage": [{"clause": b, "stage": "in_game", "evidence": [],
                                           "why": "round_checks names no check of this bar for this look; its only "
                                                  "check is a live scene"} for b in later_ids]}
            elif case in ("form", "corrected_refusal") and not correction and not fixed:
                answer = {"verdict": "REFUSE", "refusals": [], "passed": [None]}
            elif case == "circle" or (case != "form" and not fixed):
                answer = _valid_refusal(game_commit, crit_text="works cleanly")
                if kind == "blind_round":
                    answer["refusals"][0]["key"]["target_id"] = "B1"
                answer["refusals"][0]["evidence"] = packet["files"]
                assert packet["criterion_hashes"]["B1"] == answer["refusals"][0]["criterion_hash"]
                if case == "spend":
                    _CONTROL.set_limit(MOD, "spend_in_game", 100, "fixture reached its card line")
                if case == "stop":
                    _CONTROL.order_runs([sealed_unit], "write_now", "fixture account stop")
            else:
                answer = {"verdict": "PASS", "passed": [{"clause": b, "evidence": list(packet["files"])}
                                                        for b in packet["scope"]], "blind_receipt": {
                    "reruns": [{"test": "B1", "command": "pytest", "rc": 0, "result": "PASS"}],
                    "faults": [], "tests_edited": [],
                    "planted_results": [{"id": "fixture-plant", "caught": True, "tree_clean_after": True}]}}
        elif "Run the independent lane-1" in input:
            answer = {"lane1_rows": [{"id": "probe", "bars": ["B1"], "verdict": "PASS",
                                     "kind": "check", "cases": 1, "detail": "fixture response"}]}
        else:
            raise AssertionError("unexpected process")
        (transcripts / (sid + ".jsonl")).write_text("{}\n")
        response = {"session_id": sid, "result": answer if isinstance(answer, str) else json.dumps(answer),
                    "usage": {"input_tokens": 100, "output_tokens": 10,
                              "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0},
                    "modelUsage": {"claude-opus-4-7": {}}}
        return subprocess.CompletedProcess(argv, 0, json.dumps(response), "")

    out = io.StringIO()
    with contextlib.redirect_stdout(out), patch.object(DH, "find_transcript",
             side_effect=lambda sid: str(transcripts / (sid + ".jsonl"))), \
         patch.object(DH, "carry_session", return_value="fixture transcript"), \
         patch.object(GL, "query", side_effect=query_driver), \
         patch.object(JB, "look_inputs", side_effect=scoped_inputs), \
         patch.object(JB, "gather_live_evidence", side_effect=gather_packet), \
         patch.object(JB.LiveEvidence, "identity", identity), \
         patch.object(scene_world, "bridge", side_effect=lambda _: Bridge()), \
         patch.object(scene_world.RealWorld, "picture_path",
                      side_effect=lambda folder, name: os.path.join(folder, name + ".png")), \
         patch.object(RCON, "status", return_value="UNTESTED" if case == "advisory" else "CALIBRATED"), \
         patch.dict(os.environ, {"RM_CARDS_LOOK_STORE": store, "RM_ROLE_UNIT": sealed_unit}):
        if kind == "live_game":
            rc = JB.main(["look", MOD, kind, "--sha", sha, "--game", selected_game, "--scene", "fixture"],
                         root=root, runner=model, take=lambda _: (fixer_clone, "fixture"))
        else:
            def start(argv, **_):
                script = next(i for i, word in enumerate(argv) if word.endswith("/judge_beside.py"))
                return subprocess.CompletedProcess(argv, JB.main(argv[script + 1:], root=root, runner=model,
                                                   take=lambda _: (root, "fixture"),
                                                   publish=lambda _, paths: publications.extend(paths)), "", "")

            rc, _, _ = MD.launch_card_look(root, MOD, "opus", 2, 1_000_000, lambda: 0, runner=start)

    seals = JB.read_sealed_verdicts(root, MOD)
    assert out.getvalue().strip(), "the production look wrote no result"
    result = json.loads(out.getvalue().strip().splitlines()[-1])
    if case == "form":
        assert rc == 0 and not fixed and [corrected for _, _, corrected in judged] == [False, True]
        assert [row["verdict"] for row in seals] == ["PASS"]
    elif case in LATER_CASES:
        import maturation as M
        row = seals[-1]
        assert rc == 0 and not fixed and len(judged) == 1 and row["verdict"] == "LATER STAGE", (result, rc, seals)
        assert not row["passed"] or case == "later_stage_open"
        assert sorted(c["clause"] for c in row["later_stage"]) == sorted(later_ids), row["later_stage"]   # owed there
        if case != "later_stage_open":
            # the look ended LATER STAGE only and no offline bar is open: the cycle is written and its exit reads met
            assert row.get("cycle") == 2 and row["cycle_evidence"].endswith("blind_challenge/cycle_2"), row
            assert "cycle_close_open" not in row and result.get("cycle_evidence") == row["cycle_evidence"], result
            read = M.read_exit(root, MOD, 2, tt=table, scope=M.round_scope(root, MOD, table), verdict_root=root)
            assert read["state"] == "met", read
        else:
            # B1 has no sealed blind PASS and no rerun in this cycle: no cycle record, and the row says why
            assert "cycle" not in row and "B1" in row["cycle_close_open"], row
            assert not (Path(root) / base / "blind_challenge" / "cycle_2").exists()
    elif case == "lock_changed":
        assert checks == [(1, 0)] and len(fixed) == 1
        assert [row["verdict"] for row in seals] == ["REFUSE"], result
        assert rc == 1 and result["verdict"] == "STOPPED", result
        assert result["loop"]["cause"] == "real_stop", result
        assert "driver lock changed between looks" in result["loop"]["why"], result
        assert [commit for _, commit, _ in judged] == [sha]
    elif case in ("spend", "stop", "advisory"):
        assert rc == 1 and not fixed and len(judged) == 1
        assert [row["verdict"] for row in seals] == ["REFUSE"]
        if case == "advisory":
            assert result["starts_fix"] is False
        else:
            assert result["loop"]["cause"] == ("spend_line" if case == "spend" else "real_stop")
    else:
        assert checks == [(1, 0)], (result, rc, judged)
        expected = [sha, sha, fixed[0]] if case == "corrected_refusal" else [sha, fixed[0]]
        assert [commit for _, commit, _ in judged] == expected
        # a re-ask for the form resumes the judge's own session, so it is one more call of a session already counted
        assert len({sid for sid, _, _ in judged}) == len(expected) - sum(bool(asked) for _, _, asked in judged)
        assert [row["forked_from"] for row in seals] == [prepared[0]] * 2
        assert seals[-1]["commit"] == fixed[0]
        if case == "circle":
            assert rc == 1 and "fault key" in json.dumps(result) and "returned" in json.dumps(result)
            assert "fault key" in (Path(root) / base / "judge_looks/verdicts.jsonl").read_text()
        else:
            assert rc == 0 and [row["verdict"] for row in seals] == ["REFUSE", "PASS"]
    if kind == "live_game":
        assert driver_events[0][0] == "query", driver_events
        assert closed and all(generation == game_generation for generation in closed)
        # Each original scene is captured once, for its packet, however many model calls judge it: the look's identity
        # reads no game (look_input_identity.py), and no recheck reads it between scope and judge.
        expected_captures = list([sha] if case == "lock_changed" else [sha] + fixed)
        assert captured == expected_captures, (captured, expected_captures)
        for row in seals:
            assert row.get("tick_start") == 42, row
            assert row.get("scene_fp") == fingerprints[row["commit"]], row
    else:
        if case == "later_stage_open":
            assert base + "blind_challenge/cycle_2" not in publications
        else:
            assert base + "blind_challenge/cycle_2" in publications
        if case not in LATER_CASES:
            assert JB.cycle_inputs_current(root, MOD, 2, fixed[0])
    if case == "scene_scope":
        assert seals[-1]["scope"] == ["B1", "B2"], seals[-1]["scope"]
    if case == "already_repaired":
        # the line repaired by another commit goes on to a fresh judge, with the repairing commit on the receipt
        repairs = result.get("loop", {}).get("repairs") or []
        assert repaired_by and [row.get("already_repaired_by") for row in repairs] == repaired_by, result
    assert all(JB.valid_seal(row) for row in seals)


def main():
    import selftest_maturation as SM
    # a bare class word for an earlier test is the same reading as {"class": ...}; no reading and a wrong shape are none
    assert JB.earlier_reading({"t.py": "green"}, "t.py") == {"class": "green"}, "a bare class word is a reading"
    assert JB.earlier_reading({"t.py": {"class": "real_return"}}, "t.py") == {"class": "real_return"}
    assert JB.earlier_reading({"t.py": "green"}, "other.py") is None and JB.earlier_reading(["t.py"], "t.py") is None
    assert JB.earlier_reading({"t.py": 0}, "t.py") is None
    print("PASS earlier_reading")
    # One fixer holds two line items whose files overlap (a repair batch of two clauses on one scene folder). The
    # second hold is the same writer, so it stands; another fixer is still refused; a release frees the files.
    # Harm: Ignition's blind look rm-card-look-ignition-1-b8587e7953d7 ended STOPPED at 12:24 AM PST 2026-12-11 after
    # 3539127 weighted tokens, "builder publish held back ... held by fixer 4908aaa9 on each_effect_once", refused by
    # its own fixer's first hold.
    hold_store = tempfile.mkdtemp(dir=_TMP)
    fh = JB.FileHold(hold_store)
    fh.hold("each_effect_once", "fixer-1", ["src/M/scenes/dense.py", "src/M/scenes/"])
    fh.hold("ash_storm", "fixer-1", ["src/M/scenes/dense.py"])
    other = JB.FileHold(hold_store)
    try:
        other.hold("third", "fixer-2", ["src/M/scenes/dense.py"])
        raise AssertionError("another fixer took a held file")
    except JB.Refused as e:
        assert "held by fixer fixer-1" in str(e), e
    # A competing writer cannot claim a file protected solely by the folder hold.
    sibling = "src/M/scenes/other.py"
    try:
        other.hold("sibling", "fixer-2", [sibling])
        raise AssertionError("another fixer took a file inside a held folder")
    except JB.Refused as e:
        assert "held by fixer fixer-1 on each_effect_once" in str(e), e
    fh.release("each_effect_once")
    other.hold("sibling", "fixer-2", [sibling])
    other.release("sibling")
    try:
        other.hold("third", "fixer-2", ["src/M/scenes/dense.py"])
        raise AssertionError("another fixer took a file still held by ash_storm")
    except JB.Refused as e:
        assert "held by fixer fixer-1 on ash_storm" in str(e), e
    fh.release("ash_storm")
    other.hold("third", "fixer-2", ["src/M/scenes/dense.py"])
    other.release("third")
    print("PASS one fixer holds two overlapping line items")
    # a LATER STAGE end whose cycle could not close still stops the tick, and its stop line says why no cycle was written
    end = MD.look_end({"look_rows": [{"look_id": "L1", "verdict": "LATER STAGE", "calibration_status": "CALIBRATED",
                                      "at": "2026-12-11T00:00:00Z", "cycle_close_open": "offline bar B1 has no row"}]},
                      {"program_look": True, "unit": "rm-card-look-x-1-abc", "at": 0})
    assert end["cause"] == "look_later stage" and "cycle did not close: offline bar B1 has no row" in end["why"], end
    print("PASS look_end names why a LATER STAGE end wrote no cycle")
    cases = 3  # earlier reading, overlapping file hold, and later-stage exit groups
    SM.stub_built()     # the look's fixture stands for a built mod; the mod-built door's cases: selftest_mod_built.py
    try:
        for case, kind in [("pass", "live_game"), ("circle", "live_game"), ("form", "live_game"),
                           ("corrected_refusal", "live_game"), ("scene_scope", "live_game"), ("advisory", "live_game"),
                           ("lock_changed", "live_game"), ("pass", "blind_round"),
                           ("stop", "live_game"), ("spend", "live_game"),
                           ("already_repaired", "blind_round"), ("later_stage_close", "blind_round"),
                           ("later_stage_open", "blind_round"), ("directsun_replay", "blind_round")]:
            simulate(case, kind)
            print("PASS", kind, case)
            cases += 1
        print("live judge remediation worst=0 limit=0 cases=%d" % cases)
    finally:
        shutil.rmtree(_TMP)


if __name__ == "__main__":
    main()
