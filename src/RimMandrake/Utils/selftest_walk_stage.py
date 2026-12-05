#!/usr/bin/env python3
"""selftest_walk_stage.py - the pure parts of walk_stage.py (the one-call walk stager), no game, no bridge.

Promises: design/specs/2026-11-26-one-call-walk-stage/boundary.md. Each test is named for its promise.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import walk_stage as W  # noqa: E402

FAILS = []
LIST = ["brrainz.harmony", "ludeon.rimworld", "brrainz.rimbridgeserver", "ray1203.simplecamerasetting",
        "void.charactereditor", "mandrake.rm.gimmesomeslack"]


def check(name, ok, detail=""):
    print("%s %s%s" % ("ok  " if ok else "FAIL", name, (": " + detail) if detail and not ok else ""))
    if not ok:
        FAILS.append(name)


def raises_stop(fn, *a, **k):
    try:
        fn(*a, **k)
    except W.Stop as e:
        return e
    return None


def save(d, name, mods):
    os.makedirs(os.path.join(d, "Saves"), exist_ok=True)
    with open(os.path.join(d, "Saves", name + ".rws"), "w", encoding="utf-8") as f:
        f.write("<?xml version=\"1.0\"?>\n<savegame><meta><gameVersion>1.6</gameVersion><modIds>%s</modIds></meta>"
                "<game/></savegame>" % "".join("<li>%s</li>" % m for m in mods))


def t_a_missing_mod_is_named():
    spec = {"tier": "t", "requires": ["ludeon.rimworld"]}
    want, bad = W.list_verdict(spec, LIST, ["mandrake.rm.gone"], [])
    check("missing_mod_is_named", not want and any("mandrake.rm.gone" in b for b in bad), str(bad))
    spec = {"tier": "t", "requires": ["mandrake.rm.planted"], "also": {"some.other": "C# reaches it"}}
    want, bad = W.list_verdict(spec, LIST, [], [])
    check("named_mod_off_the_list_is_named", not want and any("mandrake.rm.planted" in b for b in bad)
          and any("some.other" in b for b in bad), str(bad))
    want, bad = W.list_verdict({"tier": "t", "requires": ["x.a"]}, LIST, ["x.abc"], [])
    check("a_named_mod_is_not_hidden_by_a_longer_id", any(b.startswith("x.a is named") for b in bad), str(bad))
    want, bad = W.list_verdict({"tier": "t", "requires": ["Ludeon.RimWorld"]}, LIST, [], [])
    check("clean_list_passes", want == LIST and not bad, str(bad))
    want, bad = W.list_verdict({"tier": "t"}, LIST, [], ["tier t is refused: x"])
    check("tier_refusal_stops", not want and bad == ["tier t is refused: x"], str(bad))


def t_the_save_is_loaded_only_on_the_list():
    d = tempfile.mkdtemp()
    try:
        S = os.path.join(d, "Saves")
        check("absent_save_rebuilds", W.save_decision(LIST, S, "WALK")[0] == "rebuild")
        save(d, "WALK", LIST)
        check("save_on_the_list_loads", W.save_decision(LIST, S, "WALK")[:2] == ("load", "WALK"))
        check("rebuild_asked_rebuilds", W.save_decision(LIST, S, "WALK", rebuild=True)[0] == "rebuild")
        save(d, "WALK", [m for m in LIST if m != "void.charactereditor"])
        a, n, why = W.save_decision(LIST, S, "WALK")
        check("save_lacking_only_harness_loads_and_resaves", (a, n) == ("load_resave", "WALK"), why)
        save(d, "WALK", [m for m in LIST if m != "mandrake.rm.gimmesomeslack"])
        a, n, why = W.save_decision(LIST, S, "WALK")
        check("save_lacking_the_mod_rebuilds", a == "rebuild" and "mandrake.rm.gimmesomeslack" in why, why)
        save(d, "WALK", LIST + ["other.mod"])
        a, n, why = W.save_decision(LIST, S, "WALK")
        check("save_with_an_extra_mod_rebuilds", a == "rebuild" and "other.mod" in why, why)
        save(d, "WALK_SMALL", LIST)
        check("resaved_copy_is_loaded_first", W.save_decision(LIST, S, "WALK")[:2] == ("load", "WALK_SMALL"))
        save(d, "WALK_SMALL", [m for m in LIST if m != "void.charactereditor"])   # the tier gained a harness mod later
        a, n, why = W.save_decision(LIST, S, "WALK")
        name = getattr(W, "resave_name", None)
        check("resaved_copy_lacking_a_harness_mod_is_saved_once_as_save_small",
              (a, n) == ("load_resave", "WALK_SMALL") and name is not None and name("WALK") == "WALK_SMALL"
              and W.stage_job({"save": "WALK", "stations": []}, a, n, "M")["resave"] == "WALK_SMALL",
              "%s %s %s" % (a, n, name and W.stage_job({"save": "WALK", "stations": []}, a, n, "M")["resave"]))
        with open(os.path.join(S, "BROKEN.rws"), "w") as f:
            f.write("not a save")
        check("unreadable_header_rebuilds", W.save_decision(LIST, S, "BROKEN")[0] == "rebuild")
    finally:
        shutil.rmtree(d)


def t_a_rebuild_runs_on_the_named_game():
    # Ignition visit 3 (2026-12-05): walk_stage.json pinned its rebuild step to `--game ArchSmall`; asked for ArchBig, the
    # rebuild was refused NO_GAME on the stopped ArchSmall and the walk was NOT READY
    cfg = {"save": "WALK", "stations": [{"name": "a", "rect": [1, 1, 1, 1]}],
           "rebuild": {"save_as": "WALK_REBUILT", "steps": [
        {"run": "src/RimMandrake/Utils/scene.py", "args": ["accept", "x.py", "--game", "ArchSmall"]},
        {"run": "src/RimMandrake/Utils/scene.py", "args": ["accept", "y.py", "--game=archsmall", "--plant", "p"]},
        {"run": "src/RimMandrake/Utils/scene.py", "args": ["accept", "z.py"]}]}}
    try:
        job = W.stage_job(cfg, "rebuild", None, "M", game="ArchBig")
        args = [s["args"] for s in job["rebuild"]["steps"]]
    except TypeError as e:
        args = "stage_job takes no game: %s" % e
    check("a_rebuild_runs_on_the_named_game",
          args == [["accept", "x.py", "--game", "ArchBig"], ["accept", "y.py", "--game=ArchBig", "--plant", "p"],
                   ["accept", "z.py"]] and cfg["rebuild"]["steps"][0]["args"][-1] == "ArchSmall", args)


    # Exercise the CLI's staging process with the lock and list already supplied.
    import game_instance

    with tempfile.TemporaryDirectory() as directory:
        config = os.path.join(directory, "fixture.json")
        with open(config, "w", encoding="utf-8") as file:
            json.dump(cfg, file)
        save(directory, "WALK_REBUILT", LIST)
        env = {"RM_HOST": "archmagi", W.AIMED_ENV: "a", W.HELD_ENV: "1",
               W.LIST_ENV: json.dumps({"want": LIST, "spec": {"tier": "t"}, "rows": []})}
        with (
            patch.dict(os.environ, env),
            patch("game_lock.run", side_effect=AssertionError("offline test must not take the game lock")),
            patch.object(W.os, "execve", side_effect=AssertionError("offline test must not re-exec")),
            patch.object(W.Run, "deploy"),
            patch.object(W.Run, "game_up"),
            patch.object(game_instance, "instances", return_value=["a"]),
            patch.object(W, "userdata", return_value=directory),
            patch.object(W, "_win", side_effect=str),
            patch.object(W.Run, "phase", return_value={"ok": True, "save": "WALK_REBUILT"}) as phase,
        ):
            rc = W.main(["M", "--game", "ArchBig", "--rebuild", "--config", config, "--out", directory])
        job = phase.call_args.args[0] if phase.call_count == 1 else {}
        steps = (job.get("rebuild") or {}).get("steps", [])
        check("cli_dispatches_rebuild_on_the_named_game",
              rc == W.EX_OK and job.get("action") == "rebuild" and
              [step["args"] for step in steps] == [
                  ["accept", "x.py", "--game", "ArchBig"],
                  ["accept", "y.py", "--game=ArchBig", "--plant", "p"],
                  ["accept", "z.py"],
              ], str(job))


def t_a_game_on_the_list_is_reused():
    check("down_game_launches", W.restart_why(LIST, None, False) == "the game is down")
    check("new_deploy_restarts", "deploy" in (W.restart_why(LIST, LIST, True) or ""))
    check("other_list_restarts", "lacks void.charactereditor" in (W.restart_why(LIST, LIST[:-2] + LIST[-1:], False) or ""))
    check("same_list_reuses", W.restart_why(LIST, list(reversed(LIST)), False) is None)


def t_a_bad_config_is_refused_by_name():
    d = tempfile.mkdtemp()
    try:
        p = os.path.join(d, "walk_stage.json")
        e = raises_stop(W.load_config, "M", p)
        check("absent_config_stops", e is not None and e.code == W.EX_FAULT and "walk_stage.json" in e.why)
        with open(p, "w") as f:
            f.write("{not json")
        e = raises_stop(W.load_config, "M", p)
        check("unreadable_config_could_not_look", e is not None and e.code == W.EX_BLIND)
        good = {"save": "S", "stations": [{"name": "a", "rect": [1, 2, 3, 4]}],
                "rebuild": {"steps": [{"run": "x.py", "args": []}, {"ticks": 10}], "save_as": "R"}}
        json.dump(good, open(p, "w"))
        check("good_config_loads", raises_stop(W.load_config, "M", p) is None)
        for name, bad in (("no_save", dict(good, save="")),
                          ("bad_rect", dict(good, stations=[{"name": "a", "rect": [1, 2, 0, 4]}])),
                          ("dup_station", dict(good, stations=[{"name": "a", "rect": [1, 2, 3, 4]}] * 2)),
                          ("bad_step", dict(good, rebuild={"steps": [{"go": 1}], "save_as": "R"})),
                          ("run_not_a_string", dict(good, rebuild={"steps": [{"run": 7}], "save_as": "R"})),
                          ("not_an_object", [good])):
            json.dump(bad, open(p, "w"))
            e = raises_stop(W.load_config, "M", p)
            check("config_refuses_" + name, e is not None and e.code == W.EX_FAULT, str(e))
        real = W.load_config("GimmeSomeSlack")
        numbers = [s["name"].split("_", 1)[0] for s in real["stations"]]
        check("gss_config_keeps_numbered_stations_in_order",
              len(numbers) >= 48 and numbers == ["%02d" % n for n in range(1, len(numbers) + 1)], str(numbers))
        for s in real["rebuild"]["steps"]:
            if "run" in s:
                check("gss_rebuild_script_exists_" + os.path.basename(s["run"]), os.path.isfile(os.path.join(W.REPO, s["run"])))
    finally:
        shutil.rmtree(d)


def t_an_explicit_station_number_stays_in_the_grid_key():
    first = {"name": "first", "rect": [1, 2, 3, 4], "number": 47}
    second = {"name": "second", "rect": [4, 5, 6, 7], "number": 48}
    with tempfile.TemporaryDirectory() as directory:
        path = os.path.join(directory, "walk.json")
        with open(path, "w", encoding="utf-8") as file:
            json.dump({"save": "S", "stations": [first, second]}, file)
        rows = W.grid_key([("M", W.load_config("M", path))])
        check("explicit_numbers_stay_in_the_grid_key", [row["n"] for row in rows] == [47, 48])
        for number in ([], 0, 47):
            with open(path, "w", encoding="utf-8") as file:
                json.dump({"save": "S", "stations": [first, dict(second, number=number)]}, file)
            error = raises_stop(W.load_config, "M", path)
            check("invalid_station_number_is_refused", error is not None and "station numbers" in error.why, str(number))


def t_a_logged_exception_is_found():
    log = ("Mono path[0] = ...\n[JawaBench] first-exception tap armed (JawaBenchFirstException)\n"
           "Could not find def X\nNullReferenceException: Object reference not set\n  at Verse.Foo ()\n"
           "Exception in Verse.Bar: boom\n")
    check("first_log_exception_found", (W.first_log_exception(log) or "").startswith("NullReferenceException:"),
          str(W.first_log_exception(log)))
    check("clean_log_has_none", W.first_log_exception("Mono path\n[JawaBench] first-exception tap armed\n") is None)


def t_a_save_comes_with_its_labels():
    d = tempfile.mkdtemp()
    try:
        here, other = os.path.join(d, "b"), os.path.join(d, "a")
        save(other, "WALK", LIST)
        os.makedirs(os.path.join(other, "JawaBenchReviewSigns"))
        open(os.path.join(other, "JawaBenchReviewSigns", "WALK.txt"), "w").write("# map 0\n1|2|label\n")
        got = W.bring_save(["WALK_SMALL", "WALK"], here, [other])
        check("save_and_labels_copied_from_other_game",
              len(got) == 2 and os.path.exists(os.path.join(here, "Saves", "WALK.rws"))
              and os.path.exists(os.path.join(here, "JawaBenchReviewSigns", "WALK.txt")), str(got))
        save(here, "WALK", LIST[:1])
        check("save_here_never_overwritten", W.bring_save(["WALK"], here, [other]) == []
              and W.save_mods(os.path.join(here, "Saves", "WALK.rws")) == LIST[:1])
    finally:
        shutil.rmtree(d)


def t_the_model_watch_can_see():
    d = tempfile.mkdtemp()
    try:
        fake = os.path.join(d, "claude")
        os.symlink(sys.executable, fake)
        probe = os.path.join(d, "spawn.py")
        cmd = [fake, "-c", "import time; time.sleep(1.5)"]
        open(probe, "w").write("import subprocess\nsubprocess.run(%r, timeout=30)\n" % (cmd,))
        rc, _, seen = W._watched([sys.executable, probe], os.path.join(d, "a.log"))
        check("model_watch_sees_a_claude_child", rc == 0 and len(seen) == 1, str(seen))
        open(probe, "w").write("import time\ntime.sleep(1)\n")
        rc, _, seen = W._watched([sys.executable, probe], os.path.join(d, "b.log"))
        check("model_watch_quiet_without_one", rc == 0 and seen == [], str(seen))
    finally:
        shutil.rmtree(d)


def t_the_model_watch_can_read_processes_without_proc():
    ps = " 41 40 /bin/sh fixture\n 42 41 /fixture/codex --test\n 43 39 /fixture/claude --test\n"
    with patch.object(W.os.path, "isdir", return_value=False), patch.object(
        W.os, "listdir", side_effect=FileNotFoundError("/proc is unavailable")
    ), patch.object(W.subprocess, "run", return_value=W.subprocess.CompletedProcess([], 0, ps)) as run:
        try:
            detected = W._children_claude(40)
        except OSError as exc:
            check("model_watch_can_work_without_proc", False, str(exc))
            return
    check("model_watch_can_work_without_proc", detected == [(42, "/fixture/codex --test")], str(detected))
    check("model_watch_uses_ps_without_proc", run.call_count == 1)


def t_no_step_names_a_model_door():
    src = open(os.path.join(HERE, "walk_stage.py"), encoding="utf-8").read()
    body = src.split('ACCEPT = "walk_stage_accept.json"')[0]
    bad = [w for w in ("anthropic", "gpt_consult", "role_launch", "detached_helper", "claude -p", '"claude"', "'claude'")
           if w in body]
    check("stager_names_no_model_door", not bad, str(bad))


def t_the_acceptance_verdict_needs_every_row():
    cfg = {"stations": [{"name": "a", "rect": [1, 1, 1, 1]}, {"name": "b", "rect": [1, 1, 1, 1]}]}
    good = {"planted": {"exit": 1, "names_mod": True, "model_processes": []},
            "real": {"exit": 0, "last": "READY M on ArchSmall: ...", "model_processes": []},
            "read": {"save": "S", "programState": "Playing", "paused": True, "hostiles": 0},
            "captures": {"a": "x.png", "b": "y.png"}}
    check("verdict_pass", W.verdict(good, cfg)["result"] == "PASS")
    for name, bad in (("planted_exit_0", dict(good, planted=dict(good["planted"], exit=0))),
                      ("planted_unnamed", dict(good, planted=dict(good["planted"], names_mod=False))),
                      ("real_not_ready", dict(good, real=dict(good["real"], exit=1, last="NOT READY"))),
                      ("not_paused", dict(good, read=dict(good["read"], paused=False))),
                      ("hostile_left", dict(good, read=dict(good["read"], hostiles=1))),
                      ("hostiles_unread", dict(good, read=dict(good["read"], hostiles=None))),
                      ("capture_missing", dict(good, captures={"a": "x.png", "b": None})),
                      ("model_ran", dict(good, real=dict(good["real"], model_processes=[(1, "claude")]))),
                      ("planted_model_ran", dict(good, planted=dict(good["planted"], model_processes=[(1, "claude")]))),
                      ("save_unread", dict(good, read=dict(good["read"], save=None))),
                      ("not_playing", dict(good, read=dict(good["read"], programState="Entry"))),
                      ("capture_count_short", dict(good, captures={"a": "x.png"}))):
        check("verdict_fails_" + name, W.verdict(bad, cfg)["result"] == "FAIL")


def t_an_unknown_game_is_refused_by_name():
    p = subprocess.run([sys.executable, os.path.join(HERE, "walk_stage.py"), "GimmeSomeSlack", "--game", "NoSuchGame"],
                       capture_output=True, text=True, timeout=120)  # budget: danger=a hung import; measured need 1 s
    check("unknown_game_refused_by_name", p.returncode == W.EX_FAULT and "NoSuchGame" in p.stdout, p.stdout + p.stderr)


def t_a_station_past_the_map_edge_is_clamped():
    clamp = getattr(W, "clamp_rect", None)
    got = clamp((221, 225, 30, 26), 250, 250) if clamp else None
    check("station_18_map_edge_clamped", got == (221, 225, 29, 25), str(got))
    check("rect_inside_unchanged", clamp and clamp((10, 20, 5, 6), 250, 250) == (10, 20, 5, 6))
    check("rect_left_of_zero_clamped", clamp and clamp((-3, -2, 10, 10), 250, 250) == (0, 0, 7, 8))
    check("rect_off_the_map_is_none", clamp and clamp((260, 10, 5, 5), 250, 250) is None)


def t_a_composed_mod_deploys_through_its_compose():
    folded = {"Pyrelands": ("RimMandrake.Biomes", "Pyrelands"), "MovingDunes": ("RimMandrake.Biomes", "MovingDunes")}
    da = getattr(W, "deploy_args", None)
    check("composed_mod_uses_compose", da is not None and da(["Pyrelands"], folded) == ["--compose", "biomes"],
          str(da and da(["Pyrelands"], folded)))
    check("standalone_mod_uses_mod", da is not None and da(["GimmeSomeSlack"], folded) == ["--mod", "GimmeSomeSlack"])
    check("joint_mix_rides_with", da is not None and da(["Pyrelands", "FlowWorks", "MovingDunes"], folded)
          == ["--compose", "biomes", "--with", "FlowWorks"], str(da and da(["Pyrelands", "FlowWorks", "MovingDunes"], folded)))
    real = W.deploy_args(["Pyrelands"]) if da else None
    check("real_manifest_folds_pyrelands",
          real is not None and real[:2] == ["--compose", "biomes"] and "Pyrelands" not in real, str(real))
    ign = W.deploy_args(["Ignition"]) if da else None
    check("ignition_deploys_biomes_and_small_list_deps",
          ign is not None and ign[:2] == ["--compose", "biomes"]
          and "--with" in ign and "Ignition" in ign and "GimmeSomeSlack" in ign, str(ign))

class _Stop(Exception):
    pass


def _fake_game(things_per_rect, saved, loaded, stop_at="jawa/kill_hostiles"):
    """-> call(tool, **kw) for walk_stage._stage: a game that loads and saves, holds things_per_rect[rect] things in
    each station rect, and stops the stage at stop_at (the steps after the stage check are tested elsewhere)."""
    def call(tool, **kw):
        if tool == stop_at:
            raise _Stop()
        if tool == "rimworld/load_game_ready":
            loaded.append(kw.get("saveName"))
            return {"success": True}
        if tool == "rimworld/save_game":
            saved.append(kw.get("saveName"))
            return {"success": True}
        if tool == "jawa/companion_handshake":
            return {"game": {"programState": "Playing", "save": loaded[-1] if loaded else None}}
        if tool == "jawa/list_things":
            n = things_per_rect.get(kw.get("rect"), 0)
            if n is None:
                return {"success": False}
            return {"success": True, "countMatched": n, "isCompleteList": True, "things": [{"def": "Wall"}] * n}
        return {"success": True}
    return call


def _run_stage(job, call):
    res, steps = {"steps": []}, []
    try:
        W._stage(job, call, res, lambda name, what: steps.append(name))
    except _Stop:
        res["reached"] = "hostiles"
    return res


def t_an_empty_stage_is_not_ready():
    # Ignition visit 3 (2026-12-05): the rebuild ran walk_turn_north.py to the end of its scenario, which clears the
    # stations, and kept that bare map as IGNITION_0.1.0_WALK_REBUILT; the judge's look found bare ground at every station
    st = [{"name": "a", "rect": [1, 1, 10, 10]}, {"name": "b", "rect": [20, 1, 10, 10]}]
    job = {"do": "stage", "action": "load", "save": "WALK", "stations": st, "mod": "M"}
    bare = _run_stage(job, _fake_game({}, [], []))
    one = _run_stage(job, _fake_game({"1,1,10,10": 3}, [], []))
    check("an_empty_stage_is_not_ready",
          bare.get("ok") is False and bare.get("step") == "stations" and "reached" not in bare
          and one.get("reached") == "hostiles", "bare=%s one=%s" % (bare, one))

    unread = _run_stage(job, _fake_game({"20,1,10,10": None}, [], []))
    check("an_unread_station_does_not_count_as_empty", unread.get("reached") == "hostiles", str(unread))


def t_a_rebuild_keeps_the_save_its_scene_wrote():
    # a rebuild step {"load": NAME} loads the save the scene itself wrote mid-run (walk_turn_north's EARLY_LOOK save at
    # +600), so the keeper is that state and not the cleared map at the scenario's end
    st = [{"name": "a", "rect": [1, 1, 10, 10]}]
    saved, loaded = [], []
    job = {"do": "stage", "action": "rebuild", "save": None, "stations": st, "mod": "M", "save_as": "WALK_REBUILT_1",
           "repo": HERE, "out": tempfile.mkdtemp(), "rebuild": {"steps": [{"load": "WALK_EARLY"}]}}
    res = _run_stage(job, _fake_game({"1,1,10,10": 3}, saved, loaded))
    shutil.rmtree(job["out"], ignore_errors=True)
    check("a_rebuild_keeps_the_save_its_scene_wrote",
          loaded == ["WALK_EARLY"] and res.get("reached") == "hostiles", "loaded=%s res=%s" % (loaded, res))
    d = tempfile.mkdtemp()
    try:
        p = os.path.join(d, "walk_stage.json")
        cfg = {"save": "S", "stations": [{"name": "a", "rect": [1, 2, 3, 4]}],
               "rebuild": {"steps": [{"run": "x.py", "args": []}, {"load": "S_EARLY"}], "save_as": "R"}}
        json.dump(cfg, open(p, "w"))
        check("a_load_step_is_a_good_config", raises_stop(W.load_config, "M", p) is None)
        json.dump(dict(cfg, rebuild={"steps": [{"load": ""}], "save_as": "R"}), open(p, "w"))
        check("an_empty_load_step_is_refused", raises_stop(W.load_config, "M", p) is not None)
    finally:
        shutil.rmtree(d)
    other = {"save": "T", "stations": [{"name": "b", "rect": [50, 2, 3, 4]}],
             "rebuild": {"steps": [{"run": "y.py", "args": []}], "save_as": "R2"}}
    e = raises_stop(W.joint_config, [("O", other), ("M", cfg)])
    check("a_later_load_step_in_a_joint_walk_is_refused", e is not None and "M" in e.why, str(e))



def main():
    for t in (t_a_missing_mod_is_named, t_the_save_is_loaded_only_on_the_list, t_a_game_on_the_list_is_reused,
              t_a_bad_config_is_refused_by_name, t_an_explicit_station_number_stays_in_the_grid_key,
              t_a_logged_exception_is_found, t_a_save_comes_with_its_labels,
              t_the_model_watch_can_see, t_the_model_watch_can_read_processes_without_proc,
              t_no_step_names_a_model_door, t_the_acceptance_verdict_needs_every_row,
              t_an_unknown_game_is_refused_by_name, t_a_station_past_the_map_edge_is_clamped,
              t_a_composed_mod_deploys_through_its_compose, t_a_rebuild_runs_on_the_named_game,
              t_an_empty_stage_is_not_ready, t_a_rebuild_keeps_the_save_its_scene_wrote):
        t()
    print("selftest_walk_stage: %s (%d fail)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
