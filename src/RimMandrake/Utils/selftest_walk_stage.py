#!/usr/bin/env python3
"""selftest_walk_stage.py - the pure parts of walk_stage.py (the one-call walk stager), no game, no bridge.

Promises: design/specs/2026-11-26-one-call-walk-stage/boundary.md. Each test is named for its promise.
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


def t_a_missing_mod_stops_the_command_before_the_game_lock():
    import modset_builder
    import small_list
    with tempfile.TemporaryDirectory() as d:
        config, spec = os.path.join(d, "walk_stage.json"), os.path.join(d, "small_list.json")
        with open(config, "w", encoding="utf-8") as f:
            json.dump({"save": "WALK", "stations": [{"name": "a", "rect": [1, 1, 1, 1]}]}, f)
        with open(spec, "w", encoding="utf-8") as f:
            json.dump({"tier": "t", "requires": []}, f)
        env = {k: v for k, v in os.environ.items() if k not in (W.HELD_ENV, W.LIST_ENV)}
        env.update({"RM_HOST": "archmagi", W.AIMED_ENV: "a"})
        out = io.StringIO()
        with (patch.dict(os.environ, env, clear=True),
              patch.object(small_list, "scan", return_value={}),
              patch.object(modset_builder, "tier_def", return_value={}),
              patch.object(modset_builder, "resolve_tier", return_value=(LIST, ["mandrake.rm.gone"], [])),
              patch("game_lock.run", return_value=W.EX_OK) as lock,
              patch.object(W.os, "execve", side_effect=AssertionError("offline test must not re-exec")),
              contextlib.redirect_stdout(out)):
            rc = W.main(["M", "--game", "ArchBig", "--config", config, "--spec", spec,
                         "--out", os.path.join(d, "out")])
        last = (out.getvalue().splitlines() or [""])[-1]
        check("a_missing_mod_stops_before_the_game_lock",
              rc == W.EX_FAULT and not lock.called and last.startswith("NOT READY M on ArchBig:")
              and "mandrake.rm.gone" in last, "rc=%s lock=%s out=%r" % (rc, lock.call_count, out.getvalue()))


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
        {"run": "src/RimMandrake/Utils/scene.py", "args": ["accept", "x.py", "--game", "ArchSmall"], "loads": []},
        {"run": "src/RimMandrake/Utils/scene.py", "args": ["accept", "y.py", "--game=archsmall", "--plant", "p"], "loads": []},
        {"run": "src/RimMandrake/Utils/scene.py", "args": ["accept", "z.py"], "loads": []}]}}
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
            patch.object(W, "guard_off", return_value="offline guard"),
            patch.object(W, "hold_for_walk", return_value="offline hold"),
            patch.object(W.Run, "phase", return_value={"ok": True, "save": "WALK_REBUILT"}) as phase,
        ):
            why = "the user's walk"
            rc = W.main(["M", "--game", "ArchBig", "--rebuild", "--config", config, "--out", directory,
                         "--despite-hold", why])
            job = phase.call_args.args[0] if phase.call_count == 1 else {}
            phase.reset_mock()
            stale_save(directory, "BASE", LIST)
            stale_cfg = dict(cfg, rebuild=dict(cfg["rebuild"], steps=[{"load": "BASE"}] + cfg["rebuild"]["steps"]))
            with open(config, "w", encoding="utf-8") as file:
                json.dump(stale_cfg, file)
            with contextlib.redirect_stdout(io.StringIO()) as output:
                stale_rc = W.main(["M", "--game", "ArchBig", "--rebuild", "--config", config, "--out", directory])
        verdict = output.getvalue().splitlines()[-1:]
        check("cli_refuses_a_stale_rebuild_base_before_dispatch",
              stale_rc == W.EX_FAULT and not phase.called and bool(verdict)
              and verdict[0].startswith("NOT READY") and "BASE" in verdict[0] and STALE_CLASS in verdict[0],
              "rc=%s phase=%s verdict=%s" % (stale_rc, phase.call_count, verdict))
        check("cli_dispatches_rebuild_with_the_hold_reason",
              rc == W.EX_OK and job.get("despite") == why, str(job))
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
                "rebuild": {"steps": [{"run": "x.py", "args": [], "loads": []}, {"ticks": 10}], "save_as": "R"}}
        json.dump(good, open(p, "w"))
        check("good_config_loads", raises_stop(W.load_config, "M", p) is None)
        for name, bad, reason in (
            ("no_save", dict(good, save=""), "no `save`"),
            ("bad_rect", dict(good, stations=[{"name": "a", "rect": [1, 2, 0, 4]}]), "rect [x, z, w, h]"),
            ("dup_station", dict(good, stations=[{"name": "a", "rect": [1, 2, 3, 4]}] * 2), "station names repeat: a"),
            ("bad_step", dict(good, rebuild={"steps": [{"go": 1}], "save_as": "R"}), "rebuild step 0"),
            ("run_not_a_string", dict(good, rebuild={"steps": [{"run": 7}], "save_as": "R"}), "rebuild step 0"),
            ("not_an_object", [good], "not a JSON object"),
        ):
            json.dump(bad, open(p, "w"))
            e = raises_stop(W.load_config, "M", p)
            check("config_refuses_" + name, e is not None and e.code == W.EX_FAULT and reason in e.why, str(e))
        real = W.load_config("GimmeSomeSlack")
        numbers = [s.get("number", i) for i, s in enumerate(real["stations"], 1)]
        check("gss_config_keeps_numbered_stations_in_order",
              bool(numbers) and numbers == list(range(1, len(numbers) + 1)), str(numbers))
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
    # 1.7 (Waylith) cold launch: the engine's OnGUI runs before Verse has prefs; four NREs print BEFORE the
    # "RimWorld 1.7.x revN" banner, when no mod has loaded. They are not a mod's and must not stop the walk.
    boot = ("2026-12-11 11:22:59.420  INFO [TextureResidency] Textures are uploaded\n"
            "2026-12-11 11:22:59.815 ERROR [Verse] Root level exception in OnGUI(): System.NullReferenceException: "
            "Object reference not set to an instance of an object.\n   at Verse.Prefs.get_UIScale()\n"
            "2026-12-11 11:22:59.834  INFO [Verse] RimWorld 1.7.5028 rev893\n")
    check("engine_boot_exception_before_verse_banner_is_not_found", W.first_log_exception(boot) is None,
          str(W.first_log_exception(boot)))
    mod_ex = boot + "2026-12-11 11:23:10.000 ERROR [Verse] Exception in X: System.NullReferenceException: boom\n"
    check("exception_after_verse_banner_is_still_found", "boom" in (W.first_log_exception(mod_ex) or ""),
          str(W.first_log_exception(mod_ex)))
    # Ignition rebuild on ArchSmall (2026-12-11 20:10 PST): after the cold load, the rebuild's scene loaded a stage map
    # holding another mod list's map components ("SaveableFromNode exception: System.ArgumentException: Can't load abstract
    # class Verse.MapComponent"). That is a game load, which the session tap judges from the kept save's load; the
    # Player.log scan reads the cold load only, up to the first "Loading game from file".
    later = (mod_ex.replace("ERROR [Verse] Exception in X: System.NullReferenceException: boom\n", "")
             + "2026-12-11 20:10:58.072  INFO [Verse] Loading game from file RM_Stage_ArchSmall_dense with mods:\n"
             "2026-12-11 20:10:59.889 ERROR [Verse] SaveableFromNode exception: System.ArgumentException: Can't load "
             "abstract class Verse.MapComponent\n")
    check("an_exception_of_a_later_game_load_is_not_the_cold_load", W.first_log_exception(later) is None,
          str(W.first_log_exception(later)))
    check("an_exception_before_the_first_game_load_is_still_found",
          "boom" in (W.first_log_exception(mod_ex + later) or ""), str(W.first_log_exception(mod_ex + later)))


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


def _model_doors(src):
    body = src.split('ACCEPT = "walk_stage_accept.json"')[0]
    return [word for word in ("anthropic", "gpt_consult", "role_launch", "detached_helper", "claude -p",
                              '"claude"', "'claude'", '"codex"', "'codex'", '"codex.exe"', "'codex.exe'")
            if word in body]


def t_no_step_names_a_model_door():
    with open(os.path.join(HERE, "walk_stage.py"), encoding="utf-8") as f:
        src = f.read()
    bad = _model_doors(src)
    check("stager_names_no_model_door", not bad, str(bad))
    planted = 'subprocess.run(["codex", "exec", "stage the walk"])\n' + src
    check("stager_detects_a_planted_codex_call", bool(_model_doors(planted)))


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


def t_a_station_wider_than_the_view_is_shot_zoomed_out():
    shoot = getattr(W, "shoot_rect", None)
    refused = {"success": False, "message": "Requested cell rectangle does not fit in the viewport at the selected camera root size."}

    def bridge(fits_at):
        calls = []

        def call(tool, **kw):
            calls.append((tool, kw))
            if tool == "rimworld/get_camera_state":
                return {"rootSize": 20, "sizeRange": {"min": 11, "max": 60}}
            if tool == "rimworld/screenshot_cell_rect":
                root = kw.get("rootSize", 20)
                return {"success": True, "path": "shot_%s.png" % root} if fits_at is not None and root >= fits_at else refused
            return {"success": True}
        return calls, call

    calls, call = bridge(0)
    got = shoot(call, 16, 124, 66, 14, "s") if shoot else None
    check("fitting_rect_shot_once", shoot and got.get("path") == "shot_20.png" and len(calls) == 1, str(calls))
    calls, call = bridge(30)
    got = shoot(call, 16, 124, 66, 14, "s") if shoot else None
    shots = [kw.get("rootSize") for t, kw in calls if t == "rimworld/screenshot_cell_rect"]
    check("wide_rect_shot_zoomed_out", shoot and got.get("path") and shots[0] is None and shots[-1] >= 30
          and all(a < b for a, b in zip(shots[1:], shots[2:])), str(shots))
    check("zoom_put_back_after", shoot and calls[-1] == ("rimworld/set_camera_zoom", {"rootSize": 20.0}), str(calls[-1:]))
    named = dict(refused, requiredRootSize=37.5)

    def told(tool, **kw):
        calls.append((tool, kw))
        if tool == "rimworld/get_camera_state":
            return {"rootSize": 20, "sizeRange": {"min": 0.5, "max": 100}}
        if tool == "rimworld/screenshot_cell_rect":
            return {"success": True, "path": "x.png"} if kw.get("rootSize", 20) >= 37.5 else named
        return {"success": True}
    calls = []
    got = shoot(told, 16, 124, 66, 14, "s") if shoot else None
    shots = [kw.get("rootSize") for t, kw in calls if t == "rimworld/screenshot_cell_rect"]
    check("named_root_size_taken_in_one_step", shoot and got.get("path") == "x.png" and len(shots) == 2 and 37.5 <= shots[1] < 39, str(shots))
    calls, call = bridge(None)
    got = shoot(call, 16, 124, 600, 14, "s") if shoot else None
    shots = [kw.get("rootSize") for t, kw in calls if t == "rimworld/screenshot_cell_rect"]
    check("never_fits_ends_at_camera_max_with_refusal", shoot and got == refused and shots[-1] == 60 and len(shots) < 12, str(shots))
    check("zoom_put_back_after_a_rect_that_never_fits",
          shoot and calls[-1] == ("rimworld/set_camera_zoom", {"rootSize": 20.0}), str(calls[-1:]))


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


def t_a_station_holds_what_its_scene_staged():
    # Ignition visit 1 (2026-12-11): walk_stage.json pinned the Red sky station at (65, 55); after sc_incoming_fire_upwind
    # joined the walk map the allocator put red_sun at (121, 55), and the station showed the incoming-fire station's
    # grass and fires instead of the two water pools. A station's `holds` names defs its scene stages in its rect.
    st = [{"name": "a", "rect": [1, 1, 10, 10]}, {"name": "sky", "rect": [65, 55, 30, 20], "holds": ["RM_Canopy"]}]
    job = {"do": "stage", "action": "load", "save": "WALK", "stations": st, "mod": "M"}

    def game(canopy, seen_include_pawns=None):
        base = _fake_game({"1,1,10,10": 3, "65,55,30,20": 12}, [], [])

        def call(tool, **kw):
            if tool == "jawa/list_things" and kw.get("defName"):
                if seen_include_pawns is not None:
                    seen_include_pawns.append(kw.get("includePawns"))
                n = canopy.get((kw.get("rect"), kw["defName"]), 0)
                if n is None:
                    return {"success": False}
                return {"success": True, "countMatched": n, "isCompleteList": True, "things": [{"def": kw["defName"]}] * n}
            return base(tool, **kw)
        return call

    moved = _run_stage(job, game({}))
    seen_pawns = []
    there = _run_stage(job, game({("65,55,30,20", "RM_Canopy"): 1}, seen_pawns))
    unread = _run_stage(job, game({("65,55,30,20", "RM_Canopy"): None}))
    check("a_station_without_what_it_holds_is_not_ready",
          moved.get("ok") is False and moved.get("step") == "stations" and "RM_Canopy" in str(moved.get("why"))
          and "sky" in str(moved.get("why")) and "[65, 55, 30, 20]" in str(moved.get("why")), str(moved))
    check("a_station_with_what_it_holds_goes_on", there.get("reached") == "hostiles", str(there))
    check("station_holds_check_includes_pawns", seen_pawns == [True], str(seen_pawns))
    check("an_unread_holds_count_decides_nothing", unread.get("reached") == "hostiles", str(unread))
    second_missing = _run_stage(
        dict(job, stations=[st[0], dict(st[1], holds=["RM_Canopy", "Wall"])]),
        game({("65,55,30,20", "RM_Canopy"): 1}),
    )
    why = str(second_missing.get("why"))
    check("a_station_checks_every_def_it_holds",
          second_missing.get("ok") is False and second_missing.get("step") == "stations"
          and "sky" in why and "Wall" in why and str(st[1]["rect"]) in why, str(second_missing))
    joint = W.joint_config([
        ("ModA", {"save": "WALK_A", "stations": [{"name": "a", "rect": [1, 1, 10, 10]}]}),
        ("ModB", {"save": "WALK_B", "stations": [{"name": "sky", "rect": [65, 55, 30, 20], "holds": ["RM_Canopy"]}]}),
    ])
    check("joint_walk_keeps_station_holds",
          "holds" not in joint["stations"][0] and joint["stations"][1].get("holds") == ["RM_Canopy"], str(joint))
    bad = {}
    if os.path.exists(W.config_path("Ignition")):
        with open(W.config_path("Ignition"), encoding="utf-8") as f:
            bad = dict(json.load(f))
    if bad:
        bad["stations"] = [dict(bad["stations"][0], holds="RM_Canopy")]
        d = tempfile.mkdtemp()
        try:
            p = os.path.join(d, "walk_stage.json")
            with open(p, "w") as f:
                json.dump(bad, f)
            try:
                W.load_config("Ignition", p)
                refused = ""
            except W.Stop as e:
                refused = str(e)
        finally:
            shutil.rmtree(d, ignore_errors=True)
        check("holds_must_be_a_list_of_def_names", "holds" in refused, refused or "accepted")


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
               "rebuild": {"steps": [{"run": "x.py", "args": [], "loads": []}, {"load": "S_EARLY"}], "save_as": "R"}}
        json.dump(cfg, open(p, "w"))
        check("a_load_step_is_a_good_config", raises_stop(W.load_config, "M", p) is None)
        json.dump(dict(cfg, rebuild={"steps": [{"load": ""}], "save_as": "R"}), open(p, "w"))
        check("an_empty_load_step_is_refused", raises_stop(W.load_config, "M", p) is not None)
    finally:
        shutil.rmtree(d)
    other = {"save": "T", "stations": [{"name": "b", "rect": [50, 2, 3, 4]}],
             "rebuild": {"steps": [{"run": "y.py", "args": [], "loads": []}], "save_as": "R2"}}
    e = raises_stop(W.joint_config, [("O", other), ("M", cfg)])
    check("a_later_load_step_in_a_joint_walk_is_refused", e is not None and "M" in e.why, str(e))


# --- station labels (design/specs/2026-11-26-one-call-walk-stage/boundary.md, "Station labels") ----------------------
LB_TT = {"tests": {"sc_a": {"kind": "live_minimal", "observes": "the wall holds its mark"},
                   "sc_b": {"kind": "live_minimal", "observes": "the judge picks the scrawl"},
                   "sc_c": {"kind": "live_minimal", "observes": "never run"},
                   "T_OFF": {"kind": "offline", "observes": "the lint", "runs_today": {"result": "PASS"}},
                   "LOOK_X": {"kind": "look", "observes": "the owner walks the mod"}},
         "bars": [{"id": "bar_a", "decides": ["sc_a", "LOOK_X"], "offline_decides": ["T_OFF"]},
                  {"id": "bar_b", "decides": ["sc_b"]},
                  {"id": "bar_c", "decides": ["sc_c"]}]}
LB_CARRIED = {"sc_a": {"verdict": "PASS"}, "sc_b": {"verdict": "FAIL"}}
LB_CFG = {"save": "S", "stations": [
    {"name": "Wall", "rect": [10, 10, 6, 4], "bars": ["bar_a"], "look": "the mark on the wall",
     "test_now": "marks weather slowly"},
    {"name": "Pair", "rect": [30, 10, 6, 4], "bars": ["bar_b", "bar_c"], "look": "scrawl beside tally",
     "test_now": "the scrawl inspects uglier", "open": ["four marks are lost at play zoom"]},
    {"name": "Ladder", "rect": [50, 10, 6, 4], "bars": ["bar_a"], "look": "one mark per craft"}]}


QUIET_CENSUS = {"success": True, "ticksGame": 100, "storyteller": True, "queued": 0, "calm": False, "readErrors": [],
                "maps": [{"id": 0, "index": 0, "current": True, "hostiles": [], "hostilesTotal": 0, "lords": [],
                          "threats": [], "colonists": [], "fires": 0, "fireCells": [], "conditions": []}]}


def _fake_label_game(placed, sizes, sidecar, stop_at="jawa/clear_ui", map_size=60):
    """A game for _stage that goes through the stations, hostiles, pause, labels and save, and stops at stop_at. It keeps
    the labels it is given in `placed` and the size of each op in `sizes`; save_sidecar records its save in `sidecar`."""
    loaded = []

    def call(tool, **kw):
        if tool == stop_at:
            raise _Stop()
        if tool == "rimworld/load_game_ready":
            loaded.append(kw.get("saveName"))
            return {"success": True}
        if tool == "jawa/companion_handshake":
            return {"game": {"programState": "Playing", "save": loaded[-1] if loaded else None}}
        if tool == "jawa/list_things":
            return {"success": True, "countMatched": 2}
        if tool == "jawa/list_pawns":
            return {"pawns": []}
        if tool == "rimworld/get_game_info":
            return {"ticksGame": 100}
        if tool == "jawa/map_info":
            return {"sizeX": map_size, "sizeZ": map_size}
        if tool == "jawa/review_label":
            act = kw.get("action")
            if act == "clear":
                every = not kw.get("tag")           # the real tool: an empty tag clears every label of the map
                n = len([l for l in placed if every or l["tag"] == kw.get("tag")])
                placed[:] = [l for l in placed if not every and l["tag"] != kw.get("tag")]
                return {"success": True, "installed": True, "removed": n, "count": len(placed)}
            if act == "add":
                refused, added = [], 0
                for line in kw["ops"].split("\n"):
                    f = line.split("|")
                    sizes.append(f[5] if len(f) > 5 else "medium")
                    if not (0 <= int(f[0]) < map_size and 0 <= int(f[1]) < map_size) or (len(f) > 5 and f[5] not in ("tiny", "small", "medium")):
                        refused.append(line)
                        continue
                    placed.append({"x": int(f[0]), "z": int(f[1]), "text": f[2], "sub": f[3],
                                   "tag": f[6] if len(f) > 6 and f[6] else kw.get("tag")})
                    added += 1
                return {"success": not refused, "installed": True, "added": added, "refused": refused,
                        "count": len(placed)}
            if act == "list":
                return {"success": True, "installed": True, "labels": list(placed), "count": len(placed)}
            if act == "save_sidecar":
                sidecar.append(kw.get("saveName"))
                return {"success": True, "installed": True, "added": len(placed)}
        if tool == "jawa/site_census":
            return QUIET_CENSUS
        return {"success": True}
    return call


def t_each_station_gets_a_label():
    labels, notes = W.walk_labels([("M", LB_CFG)])
    check("each_station_gets_a_label_offline", [(l["mod"], l["n"], l["name"]) for l in labels] ==
          [("M", 1, "Wall"), ("M", 2, "Pair"), ("M", 3, "Ladder")], str(labels))
    check("the_title_is_station_n_name", labels and labels[0]["title"] == "STATION 1: WALL", str(labels[:1]))
    placed, sizes, side = [{"x": 1, "z": 1, "text": "old", "sub": "", "tag": W.LABEL_TAG}], [], []
    job = {"do": "stage", "action": "load", "save": "S", "stations": LB_CFG["stations"], "mod": "M", "labels": labels}
    res = _run_stage(job, _fake_label_game(placed, sizes, side))
    mine = [l for l in placed if l["tag"] == W.LABEL_TAG]
    check("each_station_gets_a_label_on_the_map", res.get("reached") == "hostiles" and res.get("labels") == 3
          and sorted(l["text"] for l in mine) == sorted(l["title"] for l in labels)
          and all(0 <= l["x"] < 60 and 0 <= l["z"] < 60 for l in mine), "res=%s placed=%s" % (res, placed))
    base = _fake_label_game([], [], [])

    def missing_ladder(tool, **kw):
        result = base(tool, **kw)
        if tool == "jawa/review_label" and kw.get("action") == "list":
            rows = [row for row in result["labels"] if row["text"] != "STATION 3: LADDER"]
            return dict(result, labels=rows, count=len(rows))
        return result

    short = _run_stage(job, missing_ladder)
    check("missing_station_label_on_readback_is_not_ready",
          short.get("ok") is False and short.get("step") == "labels", str(short))
    edge = W.label_ops([dict(labels[0], x=80, z=-3)], 60, 60)
    check("a_label_past_the_map_edge_is_moved_onto_the_map",
          [tuple(map(int, o.split("|")[:2])) for o in edge] == [(59, 0)], str(edge))


def t_an_older_sign_restating_a_station_is_replaced():
    labels, _ = W.walk_labels([("M", LB_CFG)])
    old = [{"x": 11, "z": 20, "text": "SIGN C1 [NEW SINCE YOUR LAST LOOK] Wall - DO: look", "sub": "C1 Wall", "tag": None},
           {"x": 31, "z": 20, "text": "SIGN C2 Pair", "sub": "", "tag": None},
           {"x": 5, "z": 5, "text": "Removed since your last look", "sub": "a note about walls", "tag": None}]
    placed, sizes, side = [dict(o) for o in old], [], []
    job = {"do": "stage", "action": "load", "save": "S", "stations": LB_CFG["stations"], "mod": "M", "labels": labels}
    res = _run_stage(job, _fake_label_game(placed, sizes, side))
    texts = [l["text"] for l in placed]
    check("an_older_sign_restating_a_station_is_removed",
          not any(t.startswith("SIGN") for t in texts) and res.get("superseded") == 2, "res=%s texts=%s" % (res, texts))
    check("an_old_label_that_restates_no_station_is_kept", "Removed since your last look" in texts, str(texts))
    check("every_station_still_has_its_label", sorted(l["text"] for l in placed if l["tag"] == W.LABEL_TAG) ==
          sorted(l["title"] for l in labels), str(texts))
    placed2 = []
    res2 = _run_stage(job, _fake_label_game(placed2, [], []))
    check("a_map_with_no_older_sign_is_not_cleared", res2.get("superseded") == 0 and len(placed2) == 3, str(res2))
    dropped, kept = W.superseded_signs(old + [{"x": 1, "z": 1, "text": "STATION 1: WALL", "sub": "", "tag": W.LABEL_TAG}], labels)
    check("a_station_label_is_never_an_older_sign", len(dropped) == 2 and len(kept) == 1, "%s %s" % (dropped, kept))


def t_a_label_can_be_put_where_it_does_not_cover_a_neighbour():
    cfg = {"save": "S", "stations": [dict(LB_CFG["stations"][0], label_at=[12, 40]), LB_CFG["stations"][1]]}
    labels, _ = W.walk_labels([("M", cfg)])
    check("label_at_moves_the_label", (labels[0]["x"], labels[0]["z"]) == (12, 40) and
          (labels[1]["x"], labels[1]["z"]) == (33, 16), str([(l["x"], l["z"]) for l in labels]))
    with tempfile.TemporaryDirectory() as d:
        for bad in ([1], "x", [1.5, 2]):
            path = os.path.join(d, "w.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"save": "S", "stations": [dict(cfg["stations"][0], label_at=bad)]}, f)
            error = raises_stop(W.load_config, "M", path)
            check("a_bad_label_at_is_refused", error is not None and "label_at" in error.why, str(bad))


def t_a_label_holds_look_test_now_and_open():
    labels, _ = W.walk_labels([("M", LB_CFG)])
    sub = labels[1]["sub"].replace(W.SIGN_BREAK, " ")
    check("a_label_holds_look_test_now_and_open",
          "LOOK: scrawl beside tally" in sub and "TEST NOW: the scrawl inspects uglier" in sub and "OPEN:" in sub,
          labels[1]["sub"])
    md = W.grid_key_md(W.grid_key([("M", LB_CFG)]), "S", labels)
    check("the_grid_key_shows_the_three_parts",
          all(t in md for t in ("STATION 2: PAIR", "scrawl beside tally", "the scrawl inspects uglier",
                                "four marks are lost at play zoom")), md)


def t_a_label_size_is_tiny_small_or_medium():
    labels, notes = W.walk_labels([("M", dict(LB_CFG, label_size="huge"))])
    check("a_bad_label_size_is_a_note", any("label_size" in n for n in notes) and
          all(l["size"] in W.LABEL_SIZES for l in labels), "%s %s" % (notes, [l["size"] for l in labels]))
    ops = W.label_ops([dict(l, size="large") for l in labels], 60, 60)
    check("an_op_never_carries_another_size", ops and all(o.split("|")[5] in W.LABEL_SIZES for o in ops), str(ops))
    placed, sizes, side = [], [], []
    job = {"do": "stage", "action": "load", "save": "S", "stations": LB_CFG["stations"], "mod": "M",
           "labels": [dict(l, size="huge") for l in labels]}
    _run_stage(job, _fake_label_game(placed, sizes, side))
    check("no_size_outside_the_three_is_sent", sizes and all(z in W.LABEL_SIZES for z in sizes), str(sizes))
    small, _ = W.walk_labels([("M", dict(LB_CFG, label_size="small"))])
    check("an_allowed_size_is_kept", all(l["size"] == "small" for l in small))


def t_a_station_with_no_test_now_still_gets_a_label():
    labels, notes = W.walk_labels([("M", LB_CFG)])
    ladder = labels[2]
    check("a_station_with_no_test_now_still_gets_a_label",
          ladder["title"] == "STATION 3: LADDER" and "TEST NOW" not in ladder["sub"] and "LOOK: one mark" in
          ladder["sub"].replace(W.SIGN_BREAK, " "), str(ladder))
    check("a_station_with_no_test_now_is_a_note", len(notes) == 1 and "Ladder" in notes[0] and "test_now" in notes[0],
          str(notes))


def t_the_labels_go_in_the_save_sidecar():
    labels, _ = W.walk_labels([("M", LB_CFG)])
    placed, sizes, side = [], [], []
    job = {"do": "stage", "action": "load", "save": "S", "stations": LB_CFG["stations"], "mod": "M", "labels": labels}
    res = _run_stage(job, _fake_label_game(placed, sizes, side))
    check("the_loaded_save_gets_its_sidecar", side == ["S"], "%s %s" % (side, res))
    placed, sizes, side = [], [], []
    job = dict(job, action="load_resave", resave="S_SMALL")
    res = _run_stage(job, _fake_label_game(placed, sizes, side))
    check("the_keeper_gets_its_sidecar", side == ["S_SMALL"], "%s %s" % (side, res))

    def thin(tool, **kw):           # a sidecar that holds fewer labels than the map: NOT READY
        r = base(tool, **kw)
        return dict(r, added=0) if tool == "jawa/review_label" and kw.get("action") == "save_sidecar" else r
    base = _fake_label_game([], [], [])
    res = _run_stage(dict(job, action="load"), thin)
    check("a_thin_sidecar_is_not_ready", res.get("ok") is False and res.get("step") == "labels", str(res))


def t_a_joint_walk_labels_each_mod():
    other = {"save": "T", "stations": [{"name": "Far", "rect": [100, 100, 4, 4], "bars": ["bar_x"], "look": "far",
                                        "test_now": "x", "open": ["far thing is unseen"]}]}
    labels, notes = W.walk_labels([("M", LB_CFG), ("O", other)], joint=True)
    check("a_joint_walk_labels_each_mod", [(l["mod"], l["n"]) for l in labels] == [("M", 1), ("M", 2), ("M", 3), ("O", 1)]
          and labels[3]["title"] == "STATION 1: FAR (O)" and labels[3]["open"] == ["far thing is unseen"]
          and not any("far thing" in o for l in labels[:3] for o in l["open"]), str(labels))


def t_a_stale_test_now_is_named():
    d = tempfile.mkdtemp()
    try:
        g = lambda *a: subprocess.run(["git", "-C", d] + list(a), capture_output=True, text=True, check=True).stdout
        g("init", "-q")
        g("config", "user.email", "t@t")
        g("config", "user.name", "t")
        cfgp = os.path.join(d, "design", "concepts", "M", "version", "walk_stage.json")
        os.makedirs(os.path.dirname(cfgp))
        os.makedirs(os.path.join(d, "src", "RimMandrake", "M"))
        open(os.path.join(d, "src", "RimMandrake", "M", "a.cs"), "w").write("1")
        json.dump(LB_CFG, open(cfgp, "w"), indent=1)
        g("add", "-A")
        g("commit", "-qm", "test_now written")
        check("a_fresh_test_now_is_not_stale", W.test_now_stale(d, "M") is None, str(W.test_now_stale(d, "M")))
        open(os.path.join(d, "src", "RimMandrake", "M", "a.cs"), "w").write("2")
        g("commit", "-qam", "the mod moved")
        moved = g("rev-parse", "--short", "HEAD").strip()
        line = W.test_now_stale(d, "M") or ""
        check("a_stale_test_now_is_named", "stale" in line and moved in line, line)
    finally:
        shutil.rmtree(d)


def t_the_ready_line_counts_the_labels():
    part = W.labels_part(9, ["note: x"], "TEST NOW is stale: M changed in abc1234")
    check("the_ready_line_counts_the_labels", "labels 9 placed" in part and "abc1234" in part, part)


def t_a_staged_walk_leaves_the_game_held():
    # The Jawa walk, 2026-12-31 3:20 PM PST: the staged game was free for a moment and a queued run took it. At READY the
    # lock frees, so the hold must stand before that; an acceptance leaves none; a hold of the user's is left as it is.
    import control
    with tempfile.TemporaryDirectory(prefix="st_walk_stage_stands_") as d:
        db = os.path.join(d, "control.db")
        cfg = os.path.join(d, "fixture.json")
        with open(cfg, "w", encoding="utf-8") as f:
            json.dump({"save": "WALK", "stations": [{"name": "a", "rect": [1, 1, 1, 1]}]}, f)
        env = {"RM_HOST": "archmagi", W.AIMED_ENV: "a", W.HELD_ENV: "1", "RM_CONTROL_DB": db, "RM_UNDER_SELFTEST": "1",
               "RIMFLOW_LEDGER": os.path.join(d, "events.jsonl"),
               W.LIST_ENV: json.dumps({"want": LIST, "spec": {"tier": "t"}, "rows": []})}
        at_guard = []

        def stage(extra=None):
            at_guard.clear()
            with (patch.dict(os.environ, dict(env, **(extra or {}))), patch.object(W.Run, "deploy"),
                  patch.object(W.Run, "game_up"), patch.object(W.Run, "stage", return_value={"ok": True, "save": "WALK"}),
                  patch.object(W, "guard_off", side_effect=lambda g: at_guard.append(control.game_held(g)) or "guard"),
                  patch.object(control, "_guard_pause", return_value=""), patch.object(W, "_win", side_effect=str),
                  contextlib.redirect_stdout(io.StringIO()) as out):
                rc = W.main(["M", "--game", "ArchBig", "--config", cfg, "--out", os.path.join(d, "out")])
            return rc, out.getvalue()

        control.init(db)
        rc, text = stage({getattr(W, "ACCEPT_ENV", "RM_WALK_STAGE_ACCEPT"): "1"})
        check("an_acceptance_leaves_no_hold", rc == W.EX_OK and control.game_held("a", p=db) is None, text)
        rc, text = stage()
        check("a_staged_walk_leaves_the_game_held",
              rc == W.EX_OK and at_guard and "walk of M" in str(at_guard[0]) and control.game_held("a", p=db), text)
        control.switch("game:a", False, "over", p=db)
        control.switch("game:a", True, "the user's own words", p=db)
        rc, text = stage()
        check("a_standing_hold_is_left_as_it_is",
              rc == W.EX_OK and "the user's own words" in control.game_held("a", p=db), text)
        rc, text = stage({"RM_CONTROL_DB": d})
        check("a_game_that_cannot_be_held_is_not_ready", rc == W.EX_BLIND and "NOT READY" in text and "hold" in text, text)


def t_despite_hold_stages_under_a_pipe_hold():
    import io
    import contextlib
    import control
    import driver_lock

    with tempfile.TemporaryDirectory(prefix="st_walk_stage_hold_") as d:
        lock = os.path.join(d, "DRIVER_LOCK.json")
        db = os.path.join(d, "control.db")
        os.makedirs(os.path.join(d, "instances", "b"))
        os.makedirs(os.path.join(d, "items"))
        control.init(db)
        control.switch("game:a", True, "the user's walk", p=db)
        cfg_path = os.path.join(d, "walk_stage.json")
        cfg = {"save": "S", "stations": [{"name": "s1", "rect": [1, 2, 3, 4]}]}
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f)
        marker = os.path.join(d, "child_ran.json")
        stub = os.path.join(d, "stub_child.py")
        with open(stub, "w", encoding="utf-8") as f:
            f.write(
                "import json, os, sys\n"
                "rec = {'argv': sys.argv[1:], 'held_env': os.environ.get(%r),\n"
                "       'lock_exists': os.path.exists(%r)}\n"
                "json.dump(rec, open(%r, 'w'))\n"
                "sys.exit(0)\n" % (W.HELD_ENV, lock, marker)
            )
        base_env = {k: v for k, v in os.environ.items() if k not in (
            W.AIMED_ENV, W.HELD_ENV, W.LIST_ENV, "RM_GAME_INSTANCE", "RM_GAME_USERDATA", "RM_GAME_LOGDIR",
            "RM_HOST_GUARD_GEN", "RM_HOST_GUARD_GAME", "RM_DRIVER_PID", "RM_ROLE_UNIT", "RIMFLOW_BRIDGE_SEAT",
            "MATURATION_BRIDGE_IDLE")}
        base_env.update(
            RIMFLOW_DRIVER_LOCK=lock, RM_INSTANCES_ROOT=os.path.join(d, "instances"), RM_CONTROL_DB=db,
            RIMFLOW_LEDGER=os.path.join(d, "events.jsonl"), RIMFLOW_ITEMS=os.path.join(d, "items"),
            RIMFLOW_OWNER_ACT_STAMP=os.path.join(d, "stamp.json"), RIMFLOW_PROBE="no-reading",
            RIMFLOW_BRIDGE_LOCK=os.path.join(d, "bridge.lock"), RIMFLOW_SEAT="BENCH", RM_HOST="archmagi",
            RM_UNDER_SELFTEST="1",
        )
        base_env[W.AIMED_ENV] = "a"

        def run_cli(argv, extra_env=None, joint_cfgs=None):
            if os.path.exists(marker):
                os.remove(marker)
            env = dict(base_env, **(extra_env or {}))
            out, err = io.StringIO(), io.StringIO()

            def fake_list(self):
                self.want, self.spec = list(LIST), {"tier": "t"}

            patches = [
                patch.dict(os.environ, env, clear=True),
                patch.object(sys, "argv", ["walk_stage.py"] + list(argv)),
                patch.object(W, "__file__", stub),
                patch.object(W.Run, "the_list", fake_list),
                patch.object(W, "clone_behind", return_value=[]),
            ]
            if joint_cfgs is not None:
                patches.append(patch.object(W, "load_config", side_effect=lambda m, p=None: joint_cfgs[m]))
            with contextlib.ExitStack() as stack:
                for p in patches:
                    stack.enter_context(p)
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    try:
                        rc = W.main(argv)
                    except SystemExit as e:
                        rc = e.code if isinstance(e.code, int) else 2
            ran = json.load(open(marker, encoding="utf-8")) if os.path.exists(marker) else None
            return rc, out.getvalue(), err.getvalue(), ran

        out_dir = os.path.join(d, "out")
        base_args = ["M", "--game", "ArchBig", "--config", cfg_path, "--out", out_dir]

        rc, text, err, ran = run_cli(base_args)
        check("pipe_hold_refuses_without_despite_hold",
              rc == W.EX_HELD and ran is None and not os.path.exists(lock)
              and "NOT READY" in text and "--despite-hold" in text,
              "rc=%s ran=%s text=%r err=%r" % (rc, ran, text, err))

        rc, text, err, ran = run_cli(base_args + ["--despite-hold", "   "])
        check("blank_despite_hold_refused",
              rc == W.EX_HELD and ran is None and not os.path.exists(lock),
              "rc=%s ran=%s text=%r err=%r" % (rc, ran, text, err))

        rc, text, err, ran = run_cli(base_args + ["--despite-hold", "staging the user's walk"])
        check("despite_hold_stages_under_pipe_hold",
              rc == W.EX_OK and ran is not None and ran["lock_exists"] and ran["held_env"] == "1"
              and not os.path.exists(lock) and control.game_held("a", p=db) is not None,
              "rc=%s ran=%s lock=%s text=%r err=%r" % (rc, ran, os.path.exists(lock), text, err))

        joint_cfgs = {
            "M1": {"save": "S1", "stations": [{"name": "a", "rect": [1, 1, 2, 2]}]},
            "M2": {"save": "S2", "stations": [{"name": "b", "rect": [10, 10, 2, 2]}]},
        }
        rc, text, err, ran = run_cli(["joint", "M1", "M2", "--game", "ArchBig", "--out", out_dir,
                                      "--despite-hold", "staging joint walk"], joint_cfgs=joint_cfgs)
        check("joint_despite_hold_stages_under_pipe_hold",
              rc == W.EX_OK and ran is not None and ran["lock_exists"] and not os.path.exists(lock),
              "rc=%s ran=%s text=%r err=%r" % (rc, ran, text, err))

        sleeper = subprocess.Popen(["sleep", "300"])
        try:
            ident = {"pid": sleeper.pid, "start": driver_lock._proc_start(sleeper.pid),
                     "boot_id": driver_lock.current_boot_id(), "platform": "wsl",
                     "host": __import__("socket").gethostname()}
            now = "2026-12-06T20:35:00Z"
            owner_rec = {"seat": "OWNER", "purpose": "his walk", "identity": ident,
                         "acquired": now, "heartbeat": now, "generation": 5}
            with open(lock, "w", encoding="utf-8") as f:
                json.dump(owner_rec, f)
            rc, text, err, ran = run_cli(base_args + ["--despite-hold", "staging the user's walk"])
            check("despite_hold_still_refuses_owner_lock",
                  rc == W.EX_HELD and ran is None and json.load(open(lock, encoding="utf-8")) == owner_rec
                  and "--despite-hold" not in text,
                  "rc=%s ran=%s text=%r err=%r" % (rc, ran, text, err))

            other_rec = dict(owner_rec, seat="BENCH", purpose="another live driver", generation=6)
            with open(lock, "w", encoding="utf-8") as f:
                json.dump(other_rec, f)
            rc, text, err, ran = run_cli(base_args + ["--despite-hold", "staging the user's walk"])
            check("despite_hold_still_refuses_live_driver_lock",
                  rc == W.EX_HELD and ran is None and json.load(open(lock, encoding="utf-8")) == other_rec,
                  "rc=%s ran=%s text=%r err=%r" % (rc, ran, text, err))
        finally:
            sleeper.kill()
            sleeper.wait()
            if os.path.exists(lock):
                os.remove(lock)

        rc, text, err, ran = run_cli(base_args + ["--despite-hold", "staging the user's walk"],
                                     extra_env={"RM_CONTROL_DB": d})
        check("despite_hold_still_refuses_unreadable_store",
              rc == W.EX_BLIND and ran is None and "COULD NOT LOOK" in err,
              "rc=%s ran=%s text=%r err=%r" % (rc, ran, text, err))

        # Subprocess forwarding: deploy --apply (and retry after DLL stop), stop, launch
        for despite_val in ("staging the user's walk", None):
            try:
                R = W.Run("M", "ArchBig", out_dir, despite=despite_val)
            except TypeError as e:
                check("run_accepts_despite_" + ("set" if despite_val else "none"), False, str(e))
                continue
            R.letter, R.want, R.spec = "a", list(LIST), {"tier": "t"}
            seen = []

            def fake_sh(step, argv, timeout=W.STEP_S):
                seen.append((step, list(argv)))
                if step == "deploy" and "--apply" not in argv:
                    return 1, "1 file differs"
                if step == "deploy" and sum(1 for s, a in seen if s == "deploy" and "--apply" in a) == 1:
                    return 1, "locked by the running game"
                if step == "game" and "pid" in argv:
                    return (0, "1234") if any("deploy" == s for s, _ in seen) and not any("stop" in a for _, a in seen) else (1, "")
                return 0, "ok"

            with patch.object(R, "sh", side_effect=fake_sh), \
                 patch.object(R, "modsconfig", return_value=list(LIST)), \
                 patch.object(W, "deploy_args", return_value=["--mod", "M"]), \
                 patch.object(W, "clone_behind", return_value=[]):
                R.deploy()
                R.game_up()
            applies = [a for s, a in seen if s == "deploy" and "--apply" in a]
            stops = [a for s, a in seen if s == "game" and "stop" in a]
            launches = [a for s, a in seen if s == "game" and "launch" in a]
            if despite_val:
                has = lambda cmds: bool(cmds) and all("--despite-hold" in a and despite_val in a for a in cmds)
                check("despite_hold_forwarded_to_deploy_stop_launch",
                      len(applies) == 2 and has(applies) and has(stops) and has(launches),
                      "applies=%s stops=%s launches=%s" % (applies, stops, launches))
            else:
                none = lambda cmds: bool(cmds) and all("--despite-hold" not in a for a in cmds)
                check("no_despite_hold_omits_flag_from_deploy_stop_launch",
                      len(applies) == 2 and none(applies) and none(stops) and none(launches),
                      "applies=%s stops=%s launches=%s" % (applies, stops, launches))


def t_a_load_window_is_answered_before_the_captures():
    """ArchSmall 2026-12-11: VEF's "New faction" dialog covered all 34 captures and the stage still said READY. A known
    load window is answered ("Don't ask for this faction again", the answer the save keeps) before the labels and captures; an unknown force-pause window is NOT READY."""
    def game(windows):
        inner = _fake_label_game([], [], [], stop_at="jawa/clear_ui")
        clicks = []

        def call(tool, **kw):
            if tool == "jawa/window_list_close":
                return {"success": True, "windows": [dict(w) for w in windows]}
            if tool == "rimworld/get_ui_layout":
                return {"success": True, "surfaces": [{"type": w["type"], "children": [
                    {"label": "Spawn", "targetId": "spawn-%s" % w["ID"]},
                    {"label": "Do nothing", "targetId": "skip-%s" % w["ID"]},
                    {"label": "Don't ask for this faction again", "targetId": "nothing-%s" % w["ID"]}]} for w in windows[:1]]}
            if tool == "rimworld/click_ui_target":
                clicks.append(kw.get("targetId"))
                if kw.get("targetId", "").startswith("nothing-"):
                    windows[:] = [w for w in windows if "nothing-%s" % w["ID"] != kw["targetId"]]
                return {"success": True}
            return inner(tool, **kw)
        return call, clicks

    job = {"do": "stage", "action": "load", "save": "S", "stations": LB_CFG["stations"], "mod": "M", "labels": []}
    wins = [{"type": "VEF.Factions.Dialog_NewFactionSpawning", "ID": 7, "forcePause": True, "optionalTitle": "New faction"}]
    call, clicks = game(wins)
    res = _run_stage(job, call)
    check("a_faction_dialog_is_answered_do_nothing_before_the_captures",
          res.get("step") is None and res.get("load_windows") == ["Dialog_NewFactionSpawning -> Don't ask for this faction again"]
          and clicks == ["nothing-7"] and not wins, "res=%s clicks=%s" % (res, clicks))
    stuck = [{"type": "SomeMod.Dialog_Unknown", "ID": 9, "forcePause": True, "optionalTitle": "?"}]
    call2, clicks2 = game(stuck)
    res2 = _run_stage(job, call2)
    check("an_unknown_window_over_the_map_is_not_ready",
          res2.get("step") == "windows" and "Dialog_Unknown" in str(res2.get("why")) and not clicks2, "res=%s" % res2)
    call3, _ = game([])
    res3 = _run_stage(job, call3)
    check("no_window_no_answer", res3.get("step") is None and res3.get("load_windows") == [], "res=%s" % res3)


def t_a_rebuild_child_gets_the_hold_reason():
    # Ignition 0.2.0 walk (2026-12-11 14:11 PST): `walk_stage.py Ignition --rebuild --despite-hold WHY` passed the pipe hold
    # itself, but its rebuild child (scene.py accept walk_turn_north.py) was refused OWNER_HOLD: the reason never reached it
    import walk_stage as WS
    d = tempfile.mkdtemp()
    try:
        marker = os.path.join(d, "env.json")
        stub = os.path.join(d, "stub_rebuild.py")
        with open(stub, "w", encoding="utf-8") as f:
            f.write("import json, os\njson.dump({'despite': os.environ.get(%r)}, open(%r, 'w'))\n"
                    % (getattr(WS, "DESPITE_ENV", "RM_DESPITE_HOLD"), marker))
        cfg = {"save": "S", "stations": [{"name": "a", "rect": [1, 1, 10, 10]}],
               "rebuild": {"steps": [{"run": stub, "args": [], "loads": []}], "save_as": "R"}}
        job = WS.stage_job(cfg, "rebuild", None, "M", game="ArchBig", despite="the user's walk")
        check("a_stage_job_carries_the_hold_reason", job.get("despite") == "the user's walk", str(job.get("despite")))
        job = dict(job, repo=d, out=d)
        failed = []
        WS._rebuild(job, lambda *a, **k: {}, lambda *a: None, lambda s, why, blind=False: failed.append(why))
        got = json.load(open(marker)) if os.path.exists(marker) else {}
        check("a_rebuild_child_gets_the_hold_reason", not failed and got.get("despite") == "the user's walk",
              "failed=%s got=%s" % (failed, got))
        os.remove(marker)
        job2 = dict(WS.stage_job(cfg, "rebuild", None, "M", game="ArchBig"), repo=d, out=d)
        saved = os.environ.pop(getattr(WS, "DESPITE_ENV", "RM_DESPITE_HOLD"), None)
        try:
            WS._rebuild(job2, lambda *a, **k: {}, lambda *a: None, lambda s, why, blind=False: failed.append(why))
        finally:
            if saved is not None:
                os.environ[getattr(WS, "DESPITE_ENV", "RM_DESPITE_HOLD")] = saved
        got = json.load(open(marker)) if os.path.exists(marker) else {"despite": "unread"}
        check("a_rebuild_child_without_a_reason_gets_none", got.get("despite") is None, str(got))
    except TypeError as e:              # the base: stage_job takes no reason
        check("a_rebuild_child_gets_the_hold_reason", False, "raised TypeError: %s" % e)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t_a_rebuild_arms_the_exception_tap_at_its_load():
    # Ignition 0.2.0 walk rebuild (ArchSmall, 2026-12-11 20:10 PST): the tap was armed before the rebuild's scene run, so
    # the scene's load of the stage map RM_Stage_ArchSmall_dense (map components of EnvironmentalHazards and Pyrelands,
    # which the small list does not load: "Can't load abstract class Verse.MapComponent") made the walk NOT READY,
    # though the walk save itself loaded with no error. The window must open at the load of the save that is kept.
    import walk_stage as WS
    calls = []

    def call(tool, **k):
        calls.append((tool, k.get("action"), k.get("saveName")))
        return {}
    def run_scene(argv, **kwargs):
        calls.append(("scene", os.path.basename(argv[1]), None))
        return subprocess.CompletedProcess(argv, 0, "", "")

    with tempfile.TemporaryDirectory() as directory:
        job = {"rebuild": {"steps": [{"run": "scene.py"}, {"ticks": 5}, {"load": "WALK_EARLY"}]},
               "save_as": "R", "repo": directory, "out": directory}
        with patch.object(WS.subprocess, "run", side_effect=run_scene):
            WS._rebuild(job, call, lambda *a: None, lambda s, why, blind=False: calls.append(("FAIL", why, None)))
    arm = [i for i, c in enumerate(calls) if c[:2] == ("jawa/first_exception", "arm")]
    load = [i for i, c in enumerate(calls) if c == ("rimworld/load_game_ready", None, "WALK_EARLY")]
    scene = [i for i, c in enumerate(calls) if c == ("scene", "scene.py", None)]
    check("a_rebuild_arms_the_exception_tap_at_its_load",
          len(scene) == len(arm) == len(load) == 1 and scene[0] < arm[0] == load[0] - 1
          and not any(c[0] == "FAIL" for c in calls), str(calls))


def t_a_bare_wsl_path_still_finds_windows_python():
    # RIMMANDRAKE_REPAIR_FLOWWORKS_FORM_REFUSAL_AT_THE_RUN_ELEVEN (2026-12-13): the walk-look unit ran with a bare PATH
    # and no WSL_INTEROP; walk_stage.py stopped at probe with "no python.exe on PATH" although WindowsApps held python.exe.
    import io
    with tempfile.TemporaryDirectory() as d:
        win_apps = os.path.join(d, "WindowsApps")
        os.makedirs(win_apps)
        fake_py = os.path.join(win_apps, "python.exe")
        with open(fake_py, "w", encoding="utf-8") as f:
            f.write("#!/bin/sh\n")
        os.chmod(fake_py, 0o755)

        wp = getattr(W, "windows_python", None)
        wi = getattr(W, "windows_interop", None)
        check("windows_python_helper_exists", callable(wp) and callable(wi), "missing windows_python/windows_interop")
        if not (callable(wp) and callable(wi)):
            return

        # Bare PATH on WSL finds python.exe in the Windows install dirs and marks it repaired.
        exe, repaired = wp(path="/usr/bin:/bin", wsl=True, globber=lambda pat: [win_apps] if "WindowsApps" in pat else [])
        check("bare_wsl_path_finds_python_exe_as_repair", exe == fake_py and repaired is True, (exe, repaired))

        # Already on PATH: returns it with repaired=False (correct case stays quiet).
        exe2, repaired2 = wp(path=win_apps + ":/usr/bin", wsl=True, globber=lambda pat: [])
        check("python_exe_on_path_not_marked_repaired", exe2 == fake_py and repaired2 is False, (exe2, repaired2))

        # Off WSL with bare PATH: returns (None, False) rather than inventing a Windows path.
        exe3, repaired3 = wp(path="/usr/bin:/bin", wsl=False, globber=lambda pat: [win_apps])
        check("off_wsl_bare_path_returns_none", exe3 is None and repaired3 is False, (exe3, repaired3))

        # WSL_INTEROP unset or dead: picks a live socket and marks it repaired; live socket stays untouched.
        soc, srep = wi(environ={}, wsl=True, exists=lambda p: p in ("/run/WSL/1_interop", "/run/WSL/9_interop"),
                       works=lambda p: p == "/run/WSL/9_interop",
                       globber=lambda pat: ["/run/WSL/1_interop", "/run/WSL/9_interop"])
        check("unset_interop_repairs_to_live_socket", soc == "/run/WSL/9_interop" and srep is True, (soc, srep))
        soc2, srep2 = wi(environ={"WSL_INTEROP": "/run/WSL/1_interop"}, wsl=True,
                         exists=lambda p: p in ("/run/WSL/1_interop", "/run/WSL/9_interop"),
                         works=lambda p: p == "/run/WSL/9_interop",
                         globber=lambda pat: ["/run/WSL/1_interop", "/run/WSL/9_interop"])
        check("dead_interop_repairs_to_live_socket", soc2 == "/run/WSL/9_interop" and srep2 is True, (soc2, srep2))
        soc3, srep3 = wi(environ={"WSL_INTEROP": "/run/WSL/9_interop"}, wsl=True,
                         exists=lambda p: p == "/run/WSL/9_interop", works=lambda p: True, globber=lambda pat: [])
        check("live_interop_stays_untouched", soc3 == "/run/WSL/9_interop" and srep3 is False, (soc3, srep3))

        # End-to-end Run.phase: bare PATH + unset WSL_INTEROP repairs both, notes the repair, and passes repaired env.
        seen = {}
        out_dir = os.path.join(d, "out")
        R = W.Run("FlowWorks", "ArchBig", out_dir)

        def fake_run(argv, **kw):
            seen["argv"] = argv
            env = kw.get("env") or {}
            seen["env"] = {key: env[key] for key in ("PATH", "WSL_INTEROP") if key in env}
            seen["stdin"] = kw.get("stdin")
            with open(os.path.join(out_dir, "result_probe.json"), "w", encoding="utf-8") as f:
                json.dump({"ok": True, "running": ["ludeon.rimworld"]}, f)
            return subprocess.CompletedProcess(argv, 0, "", "")

        for name, path, repaired_path in (
            ("phase_repairs_bare_wsl_path_and_interop", "/usr/bin:/bin", True),
            ("phase_repairs_interop_with_python_already_on_path", win_apps + ":/usr/bin", False),
        ):
            seen.clear()
            buf = io.StringIO()
            with patch.dict(os.environ, {"PATH": path}, clear=False), \
                    patch.object(W, "windows_python", return_value=(fake_py, repaired_path)), \
                    patch.object(W, "windows_interop", return_value=("/run/WSL/9_interop", True)), \
                    patch.object(W, "_win", lambda p: p), \
                    patch.object(W.subprocess, "run", side_effect=fake_run), \
                    patch.object(sys, "stdout", buf):
                os.environ.pop("WSL_INTEROP", None)
                got = R.phase({"do": "probe"})
            check(name, got.get("ok") is True and seen.get("argv", [None])[0] == fake_py
                  and win_apps in seen.get("env", {}).get("PATH", "").split(":")
                  and seen.get("env", {}).get("WSL_INTEROP") == "/run/WSL/9_interop"
                  and seen.get("stdin") == subprocess.DEVNULL
                  and any(line.startswith("NOTE (form, repaired):") and "WSL_INTEROP" in line
                          for line in buf.getvalue().splitlines()),
                  str((got, seen, buf.getvalue())))

        # When no python.exe exists anywhere, Run.phase still stops with EX_BLIND (exit 2).
        with patch.object(W, "windows_python", lambda *a, **k: (None, False)), \
                patch.object(W, "_win", lambda p: p):
            err = raises_stop(R.phase, {"do": "probe"})
        check("phase_still_stops_ex_blind_when_no_python_exe_anywhere",
              err is not None and err.code == W.EX_BLIND and "python.exe" in err.why, str(err))


def t_a_not_ready_line_stays_one_line():
    # RIMMANDRAKE_REPAIR_PYRELANDS_FORM_REFUSAL_AT_THE_RUN_FIFTEEN (2026-12-13): walk_stage.py printed a multi-line
    # RimWorld SaveableFromNode exception after NOT READY, so the last stdout line was the XML Subnode and
    # walk_look_worker recorded COULD NOT LOOK instead of NOT READY.
    import io
    import game_lock
    multiline_why = (
        "SaveableFromNode exception: System.ArgumentException: Can't load abstract class Verse.MapComponent\r\n"
        "[Ref 4AA1F715]\n"
        "   at Verse.ScribeExtractor.SaveableFromNode[T](XmlNode subNode, Object[] ctorArgs)\n"
        "Subnode:\n"
        "<li Class=\"RimMandrake.EnvironmentalHazards.RM_MapComponent_ThresholdSmokeColumn\" /> (tick 677500)"
    )

    def run_stop(stop_err, check_game_err=None):
        with tempfile.TemporaryDirectory(prefix="st_not_ready_one_line_") as d:
            env = {W.AIMED_ENV: "a", W.HELD_ENV: "1",
                   W.LIST_ENV: json.dumps({"want": [], "spec": {"tier": "t"}, "rows": []})}
            buf = io.StringIO()
            with (
                patch.dict(os.environ, env),
                patch.object(game_lock, "check_game",
                             side_effect=check_game_err if check_game_err else (lambda g: "a")),
                patch.object(game_lock, "run", side_effect=AssertionError("offline test must not take the game lock")),
                patch.object(W, "load_config", return_value={"save": "S", "stations": [{"name": "s", "rect": [1, 2, 3, 4]}]}),
                patch.object(W, "walk_labels", return_value=([], [])),
                patch.object(W, "test_now_stale", return_value=None),
                patch.object(W.Run, "deploy"),
                patch.object(W.Run, "game_up"),
                patch.object(W.Run, "stage", side_effect=stop_err),
                patch.object(sys, "stdout", buf),
            ):
                rc = W.main(["Pyrelands", "--game", "ArchBig", "--out", d])
            rec_path = os.path.join(d, "walk_stage.json")
            rec = json.load(open(rec_path, encoding="utf-8")) if os.path.exists(rec_path) else None
            return rc, buf.getvalue(), rec

    rc, out, rec = run_stop(W.Stop("exception", multiline_why, W.EX_FAULT))
    # the patched letter "a" names ArchBig on Archmagi and Steve1 on SteveDesktop: the game's name is not what is tested
    lines = [re.sub(r"^NOT READY Pyrelands on \S+: ", "NOT READY Pyrelands on ArchBig: ", ln) for ln in out.splitlines() if ln.strip()]
    last = lines[-1] if lines else ""
    expected = "NOT READY Pyrelands on ArchBig: exception: " + " ".join(multiline_why.split())
    check("multiline_exception_prints_single_not_ready_line",
          rc == W.EX_FAULT and last == expected,
          "rc=%s last=%r out=%r" % (rc, last, out))
    check("walk_stage_json_keeps_raw_multiline_why",
          isinstance(rec, dict) and rec.get("ok") is False and rec.get("why") == "exception: " + multiline_why,
          str(rec))

    rc2, out2, _ = run_stop(W.Stop("stations", "every station is bare", W.EX_FAULT))
    lines2 = [re.sub(r"^NOT READY Pyrelands on \S+: ", "NOT READY Pyrelands on ArchBig: ", ln) for ln in out2.splitlines() if ln.strip()]
    check("single_line_stop_stays_unchanged",
          rc2 == W.EX_FAULT and lines2[-1] == "NOT READY Pyrelands on ArchBig: stations: every station is bare",
          "rc=%s lines=%r" % (rc2, lines2))

    rc3, out3, _ = run_stop(None, check_game_err=ValueError("unknown game\nsecond line"))
    lines3 = [re.sub(r"^NOT READY Pyrelands on \S+: ", "NOT READY Pyrelands on ArchBig: ", ln) for ln in out3.splitlines() if ln.strip()]
    check("multiline_game_error_prints_single_not_ready_line",
          rc3 == W.EX_FAULT and len(lines3) == 1
          and lines3[0] == "NOT READY Pyrelands on ArchBig: game: unknown game second line",
          "rc=%s lines=%r" % (rc3, lines3))


STALE_CLASS = "RimMandrake.EnvironmentalHazards.RM_MapComponent_ThresholdSmokeColumn"   # removed at dbb3ca19ed


def stale_save(d, name, mods, classes=(STALE_CLASS,)):
    os.makedirs(os.path.join(d, "Saves"), exist_ok=True)
    with open(os.path.join(d, "Saves", name + ".rws"), "w", encoding="utf-8") as f:
        f.write("<?xml version=\"1.0\"?>\n<savegame><meta><gameVersion>1.6</gameVersion><modIds>%s</modIds></meta>"
                "<game><maps><li><components>%s</components></li></maps></game></savegame>" % (
                    "".join("<li>%s</li>" % m for m in mods), "".join("<li Class=\"%s\" />" % c for c in classes)))


def t_no_save_that_names_a_removed_class_is_loaded():
    """The Pyrelands walk look of 2026-12-13 21:27 PST: its rebuild reloaded a site save of 2026-11-29 that names a class
    Ignition 0.2.0 removed; the load logged one exception and the staging ended NOT READY after its whole rebuild. The
    decide step reads each save the staging will load first, and no such save is loaded."""
    d = tempfile.mkdtemp()
    try:
        S = os.path.join(d, "Saves")
        stale_save(d, "WALK", LIST)
        a, n, why = W.save_decision(LIST, S, "WALK")
        check("a_walk_save_naming_a_removed_class_is_rebuilt_not_loaded",
              a == "rebuild" and STALE_CLASS in why, "%s %s %s" % (a, n, why))
        stale_save(d, "BASE", LIST)
        cfg = {"save": "WALK", "stations": [{"name": "a", "rect": [1, 2, 3, 4]}],
               "rebuild": {"steps": [{"load": "BASE"}, {"run": "x.py", "args": [], "loads": ["RM_Stage_{game}_dense"]},
                                     {"load": "WRITTEN_BY_X"}], "save_as": "R"}}
        check("a_rebuild_loads_what_stands_before_it_writes",
              W.rebuild_loads(cfg["rebuild"], "ArchBig") == ["BASE", "RM_Stage_ArchBig_dense"],
              str(W.rebuild_loads(cfg["rebuild"], "ArchBig")))
        e = raises_stop(W.check_loads, ["BASE", "RM_Stage_ArchBig_dense"], S)
        check("a_rebuild_base_naming_a_removed_class_stops_at_decide",
              e is not None and e.code == W.EX_FAULT and "BASE" in e.why and STALE_CLASS in e.why, str(e))
        save(d, "FRESH", LIST)
        rows = W.check_loads(["FRESH", "NOT_HERE"], S)
        check("a_clean_base_passes_and_a_missing_one_is_named_not_a_fault",
              any("FRESH" in r and "CLEAN" in r for r in rows) and any("NOT_HERE" in r and "COULD NOT READ" in r for r in rows),
              str(rows))
        p = os.path.join(d, "walk_stage.json")
        json.dump(dict(cfg, rebuild={"steps": [{"run": "x.py", "args": []}], "save_as": "R"}), open(p, "w"))
        e = raises_stop(W.load_config, "M", p)
        check("a_run_step_must_say_which_saves_it_loads", e is not None and "loads" in e.why, str(e))
        for f in sorted(os.listdir(os.path.join(W.REPO, "design", "concepts"))):
            if os.path.isfile(W.config_path(f)):
                e = raises_stop(W.load_config, f)
                check("real_config_loads_" + f, e is None, str(e))
        py = W.load_config("Pyrelands")
        check("pyrelands_rebuild_needs_no_preexisting_save",
              W.rebuild_loads(py["rebuild"], "ArchBig") == [],
              str(W.rebuild_loads(py["rebuild"], "ArchBig")))
    finally:
        shutil.rmtree(d)


def t_captures_hide_labels_and_restore_them():
    # RIMMANDRAKE_FIX_FLOWWORKS_WALK_LOOK_FAULTS_BEFORE_HIS_WALK (2026-12-14): review_label boxes drawn during
    # captures covered neighbouring stations' whole.png (Steel_Scrapper, Four_fountain_liquids) and leaked OPEN
    # text into judge pictures. Captures must hide labels before shooting and restore them right after.
    edge = {"name": "Edge", "rect": [221, 225, 30, 26]}
    stations = LB_CFG["stations"] + [edge]
    labels, _ = W.walk_labels([("M", dict(LB_CFG, stations=stations))])
    with tempfile.TemporaryDirectory() as d:
        pic = os.path.join(d, "shot.png")
        with open(pic, "wb") as f:
            f.write(b"PNG")
        placed, sizes, side = [], [], []
        visible = [True]
        shot_vis = []
        shot_rects = []
        base = _fake_label_game(placed, sizes, side, stop_at=None, map_size=250)

        def call(tool, **kw):
            if tool == "jawa/review_label" and kw.get("action") in ("hide", "show"):
                visible[0] = kw["action"] == "show"
                return {"success": True, "installed": True, "visible": visible[0]}
            if tool == "rimworld/screenshot_cell_rect":
                shot_vis.append(visible[0])
                shot_rects.append((kw["x"], kw["z"], kw["width"], kw["height"]))
                return {"success": True, "path": pic}
            if tool == "jawa/first_exception":
                return {"state": "NONE_SEEN"}
            return base(tool, **kw)

        job = {"do": "stage", "action": "load", "save": "S", "out": d,
               "stations": stations, "mod": "M", "labels": labels}
        res = {"ok": False, "steps": []}
        W._stage(job, call, res, lambda s, w: res["steps"].append((s, w)))
        check("captures_hide_labels_while_shooting",
              res.get("ok") is True and len(shot_vis) == len(stations) and all(v is False for v in shot_vis),
              "ok=%s shot_vis=%s" % (res.get("ok"), shot_vis))
        check("edge_station_capture_is_clamped", (221, 225, 29, 25) in shot_rects, str(shot_rects))
        check("captures_restore_labels_after_shooting",
              visible[0] is True,
              "visible after _stage = %s" % visible[0])


def t_a_load_exception_stops_before_captures():
    # Synthetic bridge fixture: a known failing load needs no images; a clean load still captures every station.
    first = {"text": "synthetic load exception", "tick": 100}
    for state in ("SEEN", "NONE_SEEN", "LATE"):
        with tempfile.TemporaryDirectory() as d:
            pic = os.path.join(d, "shot.png")
            with open(pic, "wb") as f:
                f.write(b"PNG")
            shots = []
            base = _fake_label_game([], [], [], stop_at=None, map_size=250)

            def call(tool, **kw):
                if tool == "rimworld/screenshot_cell_rect":
                    shots.append(kw)
                    return {"success": True, "path": pic}
                if tool == "jawa/first_exception":
                    seen = state == "SEEN" or (state == "LATE" and bool(shots))
                    return {"state": "SEEN" if seen else "NONE_SEEN",
                            "window": {"firstException": first if seen else None},
                            "session": {"firstException": first if seen else None}}
                return base(tool, **kw)

            job = {"do": "stage", "action": "load", "save": "S", "out": d,
                   "stations": LB_CFG["stations"], "mod": "M", "labels": []}
            res = {"ok": False, "steps": []}
            W._stage(job, call, res, lambda s, w: res["steps"].append((s, w)))
            if state == "SEEN":
                check("a_load_exception_stops_before_captures", not shots and res.get("step") == "exception"
                      and res.get("first_exception") == first["text"] and not res.get("ok"),
                      "shots=%s result=%s" % (len(shots), res))
            elif state == "LATE":
                check("a_capture_exception_is_still_refused", len(shots) == len(job["stations"])
                      and res.get("step") == "exception" and not res.get("ok"), str(res))
            else:
                check("a_clean_load_still_captures", res.get("ok") is True
                      and len(shots) == len(job["stations"]), "shots=%s result=%s" % (len(shots), res))


def t_a_rebuild_step_names_its_save_with_the_rebuilds_stamp():
    # a rebuild step's own save gets the rebuild's stamp: a fixed name met the save of an earlier rebuild and the
    # keeper refused it (Pyrelands --rebuild, ArchBig, 2026-12-13 22:42 PST: "PYRELANDS_WALK_REBUILT_STAGED.rws already exists")
    sj = W.stage_job({"save": "WALK", "stations": [], "rebuild": {"steps": [
        {"run": "x.py", "args": ["{out}", "X_{stamp}"], "loads": []}, {"load": "X_{stamp}"}], "save_as": "R"}},
        "rebuild", None, "M")
    stamp = sj["save_as"][len("R_"):]
    check("a_rebuild_step_names_its_save_with_the_rebuilds_stamp",
          sj["rebuild"]["steps"][0]["args"] == ["{out}", "X_" + stamp] and sj["rebuild"]["steps"][1]["load"] == "X_" + stamp,
          json.dumps(sj["rebuild"]))


def t_a_rebuild_child_shares_the_bridge_lineage():
    """bridge_phase arms jawa/first_exception and then runs rebuild scripts as child processes. Exporting
    RM_BRIDGE_LINEAGE before connecting RimBridge keeps bridge_concurrency_guard from mistaking walk_stage's own live
    parent process for a foreign concurrent client when a rebuild script calls northstar_site.fresh_quicktest_world."""
    import bridge_concurrency_guard as BCG
    import rimbridge_client as rbc
    d = tempfile.mkdtemp()
    seen = {}
    try:
        jf = os.path.join(d, "job.json")
        rf = os.path.join(d, "res.json")
        with open(jf, "w", encoding="utf-8") as f:
            json.dump({"do": "probe", "result": rf}, f)

        class _FakeRB:
            def __init__(self, host, port, token, timeout=None):
                seen["lineage_at_connect"] = os.environ.get(BCG.LINEAGE_ENV)

            def connect(self):
                return self

            def call(self, tool, params, check=False):
                return {"packageIds": ["ludeon.rimworld"]}

        saved_env = os.environ.pop(BCG.LINEAGE_ENV, None)
        saved_wslenv = os.environ.get("WSLENV")
        try:
            with patch.object(rbc, "resolve_endpoint", return_value=("127.0.0.1", 5175, "tok")), \
                 patch.object(rbc, "RimBridge", _FakeRB):
                W.bridge_phase(jf)
            lin = seen.get("lineage_at_connect")
            check("bridge_phase_exports_lineage_before_connect", bool(lin), str(seen))
            # A parent row carrying that lineage must not block a child with another pid sharing the lineage,
            # while a child with no lineage IS flagged.
            log = os.path.join(d, "bridge_calls.jsonl")
            now = 1797230000
            t_iso = "2026-12-14T06:33:19Z"
            row = {"ev": "start", "cid": "c1", "t": t_iso, "tool": "jawa/first_exception", "mutating": True,
                   "pid": 11111, "os": os.name, "lineage": lin, "endpoint": "127.0.0.1:5175"}
            end = {"ev": "end", "cid": "c1", "t": t_iso}
            with open(log, "w", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n" + json.dumps(end) + "\n")
            same = BCG.foreign_activity(log=log, now=now, own_pid=22222, alive=lambda _r: True,
                                        lineage=lin or "", endpoint="127.0.0.1:5175")
            other = BCG.foreign_activity(log=log, now=now, own_pid=22222, alive=lambda _r: True,
                                         lineage="", endpoint="127.0.0.1:5175")
            check("child_with_shared_lineage_passes_guard_while_stranger_stops",
                  bool(lin) and same is None and other is not None, "same=%r other=%r" % (same, other))
        finally:
            if saved_env is None:
                os.environ.pop(BCG.LINEAGE_ENV, None)
            else:
                os.environ[BCG.LINEAGE_ENV] = saved_env
            if saved_wslenv is None:
                os.environ.pop("WSLENV", None)
            else:
                os.environ["WSLENV"] = saved_wslenv
    finally:
        shutil.rmtree(d)


def t_a_save_built_before_a_rebuild_script_edit_is_rebuilt():
    """Pyrelands walk_look arrival 3 (2026-12-14): walk_build.py was fixed (abb151c2f7), then walk_stage.py copied
    and loaded the older PYRELANDS_0.3.0_WALK.rws from another game because its mod list still matched. A save whose
    recorded rebuild stamp differs from the current rebuild config and run scripts must trigger a rebuild."""
    d = tempfile.mkdtemp()
    try:
        repo = os.path.join(d, "repo")
        os.makedirs(os.path.join(repo, "scripts"))
        script = os.path.join(repo, "scripts", "build.py")
        with open(script, "w", encoding="utf-8") as f:
            f.write("print('v1')\n")
        cfg = {"save": "WALK", "stations": [], "rebuild": {"save_as": "WALK_REBUILT",
               "steps": [{"run": "scripts/build.py", "args": ["{out}"], "loads": []}]}}
        h1 = W.rebuild_digest(cfg, root=repo)
        check("rebuild_digest_is_nonempty_for_rebuild_cfg", isinstance(h1, str) and len(h1) >= 16, str(h1))
        check("rebuild_digest_is_none_without_rebuild", W.rebuild_digest({"save": "WALK", "stations": []}, root=repo) is None)

        here, other = os.path.join(d, "b"), os.path.join(d, "a")
        S = os.path.join(here, "Saves")
        save(here, "WALK", LIST)
        a, n, why = W.save_decision(LIST, S, "WALK", rebuild_hash=h1)
        check("unstamped_standing_save_is_still_loadable", (a, n) == ("load", "WALK"), "%s %s %s" % (a, n, why))

        W.write_rebuild_stamp(S, "WALK", h1)
        a, n, why = W.save_decision(LIST, S, "WALK", rebuild_hash=h1)
        check("stamped_save_with_matching_hash_loads", (a, n) == ("load", "WALK"), "%s %s %s" % (a, n, why))

        with open(script, "w", encoding="utf-8") as f:
            f.write("print('v2')\n")
        h2 = W.rebuild_digest(cfg, root=repo)
        check("editing_rebuild_script_changes_digest", h2 != h1, "h1=%s h2=%s" % (h1, h2))
        a, n, why = W.save_decision(LIST, S, "WALK", rebuild_hash=h2)
        check("stale_stamped_save_rebuilds_after_script_edit", a == "rebuild" and "stamp" in why, "%s %s %s" % (a, n, why))

        # bring_save copies the rebuild stamp sidecar alongside the .rws so a fresh save from another game stays fresh.
        save(other, "FRESH", LIST)
        W.write_rebuild_stamp(os.path.join(other, "Saves"), "FRESH", h2)
        got = W.bring_save(["FRESH"], here, [other])
        check("bring_save_copies_rebuild_stamp_sidecar",
              os.path.exists(W.rebuild_stamp_path(S, "FRESH"))
              and W.save_decision(LIST, S, "FRESH", rebuild_hash=h2)[:2] == ("load", "FRESH"),
              "got=%s" % (got,))

        # Run.stage wires rebuild_digest into save_decision and writes the sidecar beside the rebuilt save.
        import game_instance
        stage_here = os.path.join(d, "stage_here")
        stage_saves = os.path.join(stage_here, "Saves")
        save(stage_here, "WALK", LIST)
        W.write_rebuild_stamp(stage_saves, "WALK", h1)
        R = W.Run("M", "ArchBig", os.path.join(d, "stage_out"))
        R.letter, R.want, R.spec = "a", list(LIST), {"tier": "t"}

        def fake_phase(job):
            save(stage_here, "WALK_REBUILT_1", LIST)
            save(stage_here, "WALK", LIST)
            return {"ok": True, "save": "WALK_REBUILT_1"}

        with (
            patch.object(W, "REPO", repo),
            patch.object(W, "userdata", return_value=stage_here),
            patch.object(game_instance, "instances", return_value=["a"]),
            patch.object(W, "_win", side_effect=str),
            patch.object(R, "phase", side_effect=fake_phase) as phase_mock,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            R.stage(cfg)
        dispatched = phase_mock.call_args.args[0] if phase_mock.call_count == 1 else {}
        check("stage_rebuilds_stale_save_and_writes_rebuild_stamp",
              dispatched.get("action") == "rebuild"
              and W.read_rebuild_stamp(stage_saves, "WALK_REBUILT_1") == h2
              and W.read_rebuild_stamp(stage_saves, "WALK") == h2,
              "action=%s rebuilt_stamp=%s cfg_stamp=%s" % (
                  dispatched.get("action"),
                  W.read_rebuild_stamp(stage_saves, "WALK_REBUILT_1"),
                  W.read_rebuild_stamp(stage_saves, "WALK")))
    finally:
        shutil.rmtree(d)


def t_a_dated_walk_is_loaded_without_rebuilding():
    import game_instance
    with tempfile.TemporaryDirectory() as d:
        here, other = os.path.join(d, "a"), os.path.join(d, "b")
        cfg = {"save": "WALK", "stations": [], "rebuild": {"save_as": "WALK", "steps": [{"ticks": 1}]}}
        digest = W.rebuild_digest(cfg)
        older, newest, wrong = "WALK_20261214_010000", "WALK_20261215_010000", "WALK_20261215_020000"
        for name, mods in ((older, LIST), (newest, LIST), (wrong, ["wrong.mod"])):
            save(other, name, mods)
            W.write_rebuild_stamp(os.path.join(other, "Saves"), name, digest)
        stale = "WALK_20261215_013000"
        save(other, stale, LIST)
        stale_digest = W.rebuild_digest(dict(cfg, rebuild=dict(cfg["rebuild"], steps=[{"ticks": 2}])))
        W.write_rebuild_stamp(os.path.join(other, "Saves"), stale, stale_digest)
        os.makedirs(os.path.join(other, "JawaBenchReviewSigns"))
        labels = os.path.join(other, "JawaBenchReviewSigns", newest + ".txt")
        with open(labels, "w") as f:
            f.write("walk station labels")
        local = os.path.join(d, "with_configured_save")
        save(local, "WALK", LIST)
        decision, copied = W.recover_walk_save(LIST, "WALK", "M", local, [other], rebuild_hash=digest)
        check("local_configured_walk_precedes_foreign_dated_keepers",
              decision[:2] == ("load", "WALK") and not copied, str((decision, copied)))

        r = W.Run("M", "ArchBig", os.path.join(d, "out"))
        r.letter, r.want = "a", LIST
        def phase_result(job):
            if job["action"] != "load":
                save(here, newest, LIST)
            return {"ok": True, "save": newest}
        with (patch.object(W, "userdata", side_effect=lambda n: here if n == "a" else other),
              patch.object(game_instance, "instances", return_value=["a", "b"]),
              patch.object(r, "phase", side_effect=phase_result) as phase,
              contextlib.redirect_stdout(io.StringIO())):
            r.stage(cfg)
        job = phase.call_args.args[0]
        copied = os.path.join(here, "Saves", newest + ".rws")
        check("a_dated_walk_is_loaded_without_rebuilding", (job["action"], job["save"]) == ("load", newest), str(job))
        check("dated_walk_copy_keeps_save_identity", os.path.exists(copied) and
              open(copied, "rb").read() == open(os.path.join(other, "Saves", newest + ".rws"), "rb").read())
        check("dated_walk_copy_keeps_labels_and_stamp", os.path.exists(os.path.join(here, "JawaBenchReviewSigns", newest + ".txt"))
              and W.read_rebuild_stamp(os.path.join(here, "Saves"), newest) == digest)
        # The local dated keeper must be found on the next staging too.
        with (patch.object(W, "userdata", return_value=here), patch.object(game_instance, "instances", return_value=["a"]),
              patch.object(r, "phase", side_effect=phase_result) as phase,
              contextlib.redirect_stdout(io.StringIO())):
            r.stage(cfg)
        check("local_dated_keeper_is_reused", phase.call_args.args[0]["action"] == "load")
        decision, copied = W.recover_walk_save(LIST, "WALK", "M", here, [other], rebuild=True, rebuild_hash=digest)
        check("explicit_walk_rebuild_is_preserved", decision[0] == "rebuild" and not copied)
        # A foreign SMALL twin must not decide the load when a different local file owns that name.
        save(here, "EXACT_SMALL", ["wrong.mod"])
        save(other, "EXACT_SMALL", LIST)
        save(other, "EXACT", LIST)
        decision, copied = W.recover_walk_save(LIST, "EXACT", "M", here, [other])
        check("foreign_small_twin_does_not_choose_an_incompatible_local_save",
              decision[:2] == ("load", "EXACT") and W.save_mods(os.path.join(here, "Saves", "EXACT.rws")) == LIST,
              str((decision, copied)))


def t_a_stored_walk_is_loaded_without_rebuilding():
    import gzip
    import game_instance
    import rmpaths
    with tempfile.TemporaryDirectory() as d:
        repo, here, data = (os.path.join(d, x) for x in ("repo", "here", "data"))
        cfg = {"save": "WALK", "stations": [], "rebuild": {"save_as": "WALK", "steps": [{"ticks": 1}]}}
        for runtime in (False, True):
            name = "WALK_20261215_030000"
            store = os.path.join(data, "range_saves", "M") if runtime else os.path.join(repo, "design", "concepts", "M", "version", "range_saves")
            os.makedirs(store, exist_ok=True)
            save(d, "fixture", LIST)
            raw = open(os.path.join(d, "Saves", "fixture.rws"), "rb").read()
            opener, suffix = (open, ".rws") if runtime else (gzip.open, ".rws.gz")
            with opener(os.path.join(store, name + suffix), "wb") as f:
                f.write(raw)
            if not runtime:
                W.write_rebuild_stamp(store, name, W.rebuild_digest(cfg, repo))
                os.makedirs(os.path.join(store, "JawaBenchReviewSigns"))
                with open(os.path.join(store, "JawaBenchReviewSigns", name + ".txt"), "w") as f:
                    f.write("stored labels")
            # The runtime copy is a legacy keeper without a stamp; absence alone is no rebuild reason.
            with gzip.open(os.path.join(store, "WALK_OTHER_20261216_030000.rws.gz"), "wb") as f:
                f.write(raw)
            r = W.Run("M", "ArchBig", os.path.join(d, "out"))
            r.letter, r.want = "a", LIST
            def phase_result(job):
                if job["action"] != "load":
                    save(here, name, LIST)
                return {"ok": True, "save": name}
            with (patch.object(W, "REPO", repo), patch.object(W, "userdata", return_value=here),
                  patch.object(game_instance, "instances", return_value=["a"]),
                  patch.dict(os.environ, {"RM_DATA_ROOT": data}),
                  patch.object(rmpaths, "rm_str", side_effect=lambda *parts: os.path.join(data, *parts)),
                  patch.object(r, "phase", side_effect=phase_result) as phase,
                  contextlib.redirect_stdout(io.StringIO())):
                r.stage(cfg)
            job = phase.call_args.args[0]
            check("a_stored_walk_is_loaded_without_rebuilding_" + str(runtime),
                  (job["action"], job["save"]) == ("load", name), str(job))
            dest = os.path.join(here, "Saves", name + ".rws")
            check("stored_walk_expands_identical_save_bytes_" + str(runtime),
                  os.path.exists(dest) and open(dest, "rb").read() == raw)
            if not runtime:
                check("stored_walk_keeps_stamp_and_labels",
                      W.read_rebuild_stamp(os.path.join(here, "Saves"), name) == W.rebuild_digest(cfg, repo)
                      and os.path.exists(os.path.join(here, "JawaBenchReviewSigns", name + ".txt")))
            shutil.rmtree(here, ignore_errors=True)
            shutil.rmtree(store)


def t_a_walk_restart_does_not_wait_for_a_graceful_close():
    r = W.Run("M", "ArchBig", "unused", despite="authorized staging")
    r.letter = "a"
    with (patch.object(r, "is_up", return_value=True), patch.object(r, "gi", return_value=(0, "stopped")) as gi,
          contextlib.redirect_stdout(io.StringIO())):
        r.stop_game("a new deploy")
    args = gi.call_args.args
    check("a_walk_restart_does_not_wait_for_a_graceful_close", "--force" in args and
          args[args.index("--instance") + 1] == "a" and "--despite-hold" in args, str(args))
    with patch.object(r, "is_up", return_value=True), patch.object(r, "gi", return_value=(3, "held")):
        error = raises_stop(r.stop_game, "a new deploy")
    check("held_walk_stop_remains_a_fault", error is not None)
    with patch.object(r, "is_up", return_value=False), patch.object(r, "gi") as gi:
        r.stop_game("a new deploy")
    check("down_walk_game_is_not_stopped", not gi.called)


def t_walk_config_declared_interferers_are_excused():
    """A mod's walk_stage.json may declare intentional walk-site elements (e.g. Ignition's staged fires and RM_SmokySky).
    load_config validates them via site_watch.check_declared, joint_config merges them, stage_job forwards them, and
    _stage judges the quiet reading with site_watch.WALK_DECLARED + job['declared'], so it excuses only what was
    declared while still refusing undeclared interferers."""
    import site_watch as SW
    decl = [
        {"kind": "fire", "why": "the walk stages active burning grass stations"},
        {"kind": "condition", "def": "RM_SmokySky", "why": "the walk's red sky station raises smoky sky"},
    ]
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "walk_stage.json")
        base = {"save": "WALK_S", "stations": [{"name": "Fire", "rect": [1, 1, 10, 10]}], "declared": decl}
        with open(p, "w") as f:
            json.dump(base, f)
        cfg = W.load_config("M", path=p)
        check("load_config_keeps_valid_declared", cfg.get("declared") == decl, repr(cfg.get("declared")))
        for bad in ("not-a-list", [{"kind": "fire", "why": "short"}], [{"kind": "goblin", "why": "a goblin stands here"}]):
            with open(p, "w") as f:
                json.dump(dict(base, declared=bad), f)
            err = raises_stop(W.load_config, "M", path=p)
            check("load_config_refuses_bad_declared_%s" % type(bad).__name__, err is not None, str(bad))

    joint = W.joint_config([
        ("ModA", {"save": "A", "stations": [{"name": "A1", "rect": [1, 1, 10, 10]}], "declared": decl[:1]}),
        ("ModB", {"save": "B", "stations": [{"name": "B1", "rect": [20, 1, 10, 10]}], "declared": decl[1:]}),
    ])
    check("joint_config_merges_declared", joint.get("declared") == decl, repr(joint.get("declared")))

    job = W.stage_job(cfg, "load", "WALK_S", "M")
    check("stage_job_forwards_declared", job.get("declared") == decl, repr(job.get("declared")))

    # Run _stage offline with a fake bridge returning fires + RM_SmokySky and read its site verdict.
    with tempfile.TemporaryDirectory() as out:
        from PIL import Image
        shot_png = os.path.join(out, "raw.png")
        Image.new("RGB", (64, 64), (10, 20, 30)).save(shot_png)
        census_reply = {
            "success": True, "ticksGame": 604, "storyteller": True, "queued": 0, "calm": False, "readErrors": [],
            "maps": [
                {"id": 0, "index": 0, "current": False, "hostiles": [], "hostilesTotal": 0, "lords": [], "threats": [],
                 "colonists": [], "fires": 0, "fireCells": [], "conditions": []},
                {"id": 1, "index": 1, "current": True, "hostiles": [], "hostilesTotal": 0, "lords": [], "threats": [],
                 "colonists": [], "fires": 4, "fireCells": ["3,3"],
                 "conditions": [{"def": "RM_SmokySky", "forcedWeather": False}]},
            ],
        }
        def fake_call(tool, **kw):
            if tool == "jawa/companion_handshake":
                return {"game": {"programState": "Playing", "save": "WALK_S"}}
            if tool == "jawa/first_exception":
                return {"state": "NONE_SEEN", "window": {}}
            if tool == "jawa/list_things":
                return {"success": True, "countMatched": 5}
            if tool == "jawa/kill_hostiles":
                return {"success": True, "killed": 0}
            if tool == "jawa/list_pawns":
                return {"success": True, "pawns": []}
            if tool == "rimworld/get_game_info":
                return {"ticksGame": 604}
            if tool == "jawa/map_info":
                return {"sizeX": 100, "sizeZ": 100}
            if tool == "rimworld/screenshot_cell_rect":
                return {"success": True, "path": shot_png}
            if tool == "jawa/site_census":
                return census_reply
            return {"success": True}
        def staged():
            res = {"ok": False, "steps": []}
            with patch.object(W.time, "sleep", lambda _s: None), \
                 patch.object(W, "answer_load_windows", return_value=([], [])):
                W._stage(dict(job, out=out, labels=[]), fake_call, res, lambda *a: None)
            return res
        res = staged()
        check("the_declared_walk_site_reads_quiet", res.get("ok") is True and res["site"]["state"] == SW.QUIET, repr(res))
        census_reply["maps"][1]["conditions"].append({"def": "WeatherController", "forcedWeather": False})
        res = staged()
        check("undeclared_weather_controller_still_breaches",
              res.get("ok") is False and res["site"]["state"] == SW.BREACH and "WeatherController" in res["why"], repr(res))


def t_a_rebuild_failure_shows_the_refusal_not_telemetry():
    """Ignition walk_look Run 9 (2026-12-16): walk_dense_stage.py exited 1 with
    `REFUSED: dense stage is not quiet after make: condition: game condition WindyGameCondition, map 0`,
    followed by 5 `[scene-telemetry]` / `[bridge split]` lines. Taking raw `[-3:]` hid the actual refusal
    behind bridge telemetry footers in walk_look_arrival_1.json."""
    with tempfile.TemporaryDirectory() as d:
        stub = os.path.join(d, "fail_with_telemetry.py")
        with open(stub, "w", encoding="utf-8") as f:
            f.write(
                "import sys\n"
                "print('MADE settlement stage RM_Stage_ArchSmall_dense')\n"
                "print('REFUSED: dense stage is not quiet after make: condition: game condition WindyGameCondition, map 0')\n"
                "print('[scene-telemetry] walk_dense_stage.py | CALL REFUSED jawa/set_current_map -987654', file=sys.stderr)\n"
                "print('[scene-telemetry] RUN walk_dense_stage.py ends in 18.1s: TEST FAULT (site)', file=sys.stderr)\n"
                "print('[bridge split] 18.3 s wall: load 4.6 / ticks 0.0', file=sys.stderr)\n"
                "sys.exit(1)\n"
            )
        only_tel = os.path.join(d, "fail_only_telemetry.py")
        with open(only_tel, "w", encoding="utf-8") as f:
            f.write(
                "import sys\n"
                "print('[scene-telemetry] RUN stub ends in 1.0s: TEST FAULT', file=sys.stderr)\n"
                "sys.exit(1)\n"
            )
        seen = []

        def fail(step, why, blind=False):
            seen.append((step, why, blind))
            raise RuntimeError("stopped")

        job = {"repo": d, "out": d, "save_as": "W",
               "rebuild": {"steps": [{"run": "fail_with_telemetry.py", "args": [], "loads": []}]}}
        try:
            W._rebuild(job, lambda *a, **k: {"success": True}, lambda *a: None, fail)
        except RuntimeError:
            pass
        why = seen[0][1] if seen else ""
        check("a_rebuild_failure_shows_the_refusal_not_telemetry",
              len(seen) == 1 and "REFUSED:" in why and "WindyGameCondition" in why
              and "[bridge split]" not in why,
              repr(seen))

        # Guard (stays green): a failure with only telemetry lines still falls back to showing them.
        seen.clear()
        job2 = {"repo": d, "out": d, "save_as": "W",
                "rebuild": {"steps": [{"run": "fail_only_telemetry.py", "args": [], "loads": []}]}}
        try:
            W._rebuild(job2, lambda *a, **k: {"success": True}, lambda *a: None, fail)
        except RuntimeError:
            pass
        why2 = seen[0][1] if seen else ""
        check("a_rebuild_failure_with_only_telemetry_still_reports_it",
              len(seen) == 1 and "[scene-telemetry]" in why2,
              repr(seen))


def t_a_stale_clone_refuses_to_deploy():
    """RIMMANDRAKE_FROM_THE_FLOWWORKS_RAILING_WORKER_S_END (part 1): walk_stage.py must not deploy mods from a clone
    behind origin/main under src/RimMandrake (ArchBig got an old FlowWorks DLL from a stale bench clone on 2026-12-15).
    Tests real local bare origin + clone: level and ahead clones deploy; unrelated ledger commits outside
    src/RimMandrake do not block; commits behind under src/RimMandrake refuse before game_lock.run and before
    deploy_custom_mods.py (>5 truncated with (+N more)); fetch/rev-list/timeout errors stop EX_BLIND with diagnostics."""
    def git(cwd, *args):
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
                   GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
        r = subprocess.run(["git", "-C", cwd] + list(args), capture_output=True, text=True, env=env, timeout=30)
        assert r.returncode == 0, "git %s failed: %s %s" % (args, r.stdout, r.stderr)
        return r.stdout.strip()

    with tempfile.TemporaryDirectory() as d:
        bare = os.path.join(d, "origin.git")
        upstream = os.path.join(d, "upstream")
        clone = os.path.join(d, "clone")
        os.makedirs(bare)
        git(bare, "init", "--bare", "-b", "main")
        subprocess.run(["git", "clone", bare, upstream], capture_output=True, text=True, check=True, timeout=30)
        os.makedirs(os.path.join(upstream, "src", "RimMandrake", "FlowWorks"), exist_ok=True)
        os.makedirs(os.path.join(upstream, "infrastructure", "state", "ledger", "events"), exist_ok=True)
        with open(os.path.join(upstream, "src", "RimMandrake", "FlowWorks", "a.cs"), "w") as fh:
            fh.write("v1\n")
        git(upstream, "add", ".")
        git(upstream, "commit", "-m", "initial commit")
        git(upstream, "push", "-u", "origin", "main")
        subprocess.run(["git", "clone", bare, clone], capture_output=True, text=True, check=True, timeout=30)

        # Level clone -> clone_behind returns [] and R.deploy() actually calls deploy_custom_mods.py.
        check("level_clone_is_not_behind", W.clone_behind(clone) == [], repr(W.clone_behind(clone)))
        R_ok = W.Run("FlowWorks", "ArchBig", os.path.join(d, "out_ok"))
        R_ok.letter, R_ok.want, R_ok.spec = "a", list(LIST), {"tier": "t"}
        ok_called = []
        with patch.object(W, "REPO", clone), \
             patch.object(W, "deploy_args", return_value=["--mod", "FlowWorks"]), \
             patch.object(R_ok, "sh", side_effect=lambda *a, **k: (ok_called.append(a), (0, "Everything in sync"))[1]):
            R_ok.deploy()
        check("level_clone_runs_deploy", len(ok_called) == 1 and "deploy_custom_mods.py" in ok_called[0][1][1],
              repr(ok_called))

        # Clone ahead of origin/main (local commit) + unrelated ledger commit on origin/main -> still 0 behind!
        with open(os.path.join(clone, "src", "RimMandrake", "FlowWorks", "local.cs"), "w") as fh:
            fh.write("local\n")
        git(clone, "add", ".")
        git(clone, "commit", "-m", "local unpushed work")
        with open(os.path.join(upstream, "infrastructure", "state", "ledger", "events", "BENCH.jsonl"), "a") as fh:
            fh.write('{"event":"note"}\n')
        git(upstream, "add", ".")
        git(upstream, "commit", "-m", "ledger note only")
        git(upstream, "push", "origin", "main")
        check("ahead_clone_and_ledger_only_upstream_is_not_behind", W.clone_behind(clone) == [],
              repr(W.clone_behind(clone)))

        # Advance origin/main under src/RimMandrake by 6 commits without syncing clone.
        for i in range(1, 7):
            with open(os.path.join(upstream, "src", "RimMandrake", "FlowWorks", "a.cs"), "a") as fh:
                fh.write("fix %d\n" % i)
            git(upstream, "add", ".")
            git(upstream, "commit", "-m", "FlowWorks railing fix %d" % i)
        git(upstream, "push", "origin", "main")

        behind = W.clone_behind(clone)
        check("stale_clone_lists_commits_behind",
              len(behind) == 6 and any("FlowWorks railing fix 6" in x for x in behind)
              and all("ledger note only" not in x for x in behind), repr(behind))

        # Run.deploy() refuses before invoking deploy_custom_mods.py, naming count, commits, (+1 more) and ./sync.
        R = W.Run("FlowWorks", "ArchBig", os.path.join(d, "out"))
        R.letter, R.want, R.spec = "a", list(LIST), {"tier": "t"}
        called = []
        with patch.object(W, "REPO", clone), \
             patch.object(R, "sh", side_effect=lambda *a, **k: (called.append(a), (0, "Everything in sync"))[1]):
            err = raises_stop(R.deploy)
        check("stale_clone_refuses_before_deploy",
              err is not None and err.step == "deploy" and err.code == W.EX_FAULT
              and "6 commit(s) behind origin/main" in err.why and "(+1 more)" in err.why and "./sync" in err.why
              and "FlowWorks railing fix 6" in err.why and not called, "err=%r called=%r" % (err, called))

        # stage_main refuses stale clone BEFORE acquiring game_lock.run.
        cfg_p = os.path.join(d, "walk_stage.json")
        with open(cfg_p, "w", encoding="utf-8") as fh:
            json.dump({"save": "WALK", "stations": [{"name": "a", "rect": [1, 1, 1, 1]}]}, fh)
        env_cli = {k: v for k, v in os.environ.items() if k not in (W.HELD_ENV, W.LIST_ENV)}
        env_cli.update({"RM_HOST": "archmagi", W.AIMED_ENV: "a"})
        buf = io.StringIO()
        with patch.dict(os.environ, env_cli, clear=True), \
             patch.object(W, "REPO", clone), \
             patch.object(W.Run, "the_list", lambda self: setattr(self, "want", list(LIST)) or setattr(self, "spec", {"tier": "t"})), \
             patch("game_lock.run", return_value=W.EX_OK) as lock_mock, \
             patch.object(W.os, "execve", side_effect=AssertionError("offline test must not re-exec")), \
             contextlib.redirect_stdout(buf):
            rc_cli = W.main(["FlowWorks", "--game", "ArchBig", "--config", cfg_p, "--out", os.path.join(d, "cli_out")])
        check("stale_clone_refuses_before_game_lock",
              rc_cli == W.EX_FAULT and not lock_mock.called and "6 commit(s) behind origin/main" in buf.getvalue(),
              "rc=%s lock=%s out=%r" % (rc_cli, lock_mock.call_count, buf.getvalue()))

        # Fetch failure stops EX_BLIND with git stderr diagnostic and deploys nothing.
        git(clone, "remote", "set-url", "origin", os.path.join(d, "no_such_origin.git"))
        called2 = []
        with patch.object(W, "REPO", clone), \
             patch.object(R, "sh", side_effect=lambda *a, **k: (called2.append(a), (0, "Everything in sync"))[1]):
            err2 = raises_stop(R.deploy)
        check("fetch_failure_stops_blind_with_stderr",
              err2 is not None and err2.step == "deploy" and err2.code == W.EX_BLIND
              and "no_such_origin.git" in err2.why and not called2,
              "err=%r called=%r" % (err2, called2))

        # rev-list failure and TimeoutExpired both stop EX_BLIND.
        with patch.object(W, "_git_run", side_effect=[(0, "", ""), (128, "", "bad revision FETCH_HEAD")]):
            err3 = raises_stop(W.clone_behind, clone)
        check("rev_list_failure_stops_blind",
              err3 is not None and err3.code == W.EX_BLIND and "bad revision FETCH_HEAD" in err3.why, repr(err3))
        with patch.object(W, "_git_run", side_effect=subprocess.TimeoutExpired("git", 120)):
            err4 = raises_stop(W.clone_behind, clone)
        check("fetch_timeout_stops_blind",
              err4 is not None and err4.code == W.EX_BLIND and "TimeoutExpired" in err4.why, repr(err4))


def main():
    for t in (t_a_dated_walk_is_loaded_without_rebuilding, t_a_stored_walk_is_loaded_without_rebuilding,
              t_a_walk_restart_does_not_wait_for_a_graceful_close, t_a_missing_mod_is_named,
              t_a_missing_mod_stops_the_command_before_the_game_lock, t_the_save_is_loaded_only_on_the_list, t_a_game_on_the_list_is_reused,
              t_a_bad_config_is_refused_by_name, t_an_explicit_station_number_stays_in_the_grid_key,
              t_a_logged_exception_is_found, t_a_save_comes_with_its_labels,
              t_the_model_watch_can_see, t_the_model_watch_can_read_processes_without_proc,
              t_no_step_names_a_model_door, t_the_acceptance_verdict_needs_every_row,
              t_an_unknown_game_is_refused_by_name, t_a_bare_wsl_path_still_finds_windows_python,
              t_a_not_ready_line_stays_one_line,
              t_a_station_past_the_map_edge_is_clamped, t_a_station_wider_than_the_view_is_shot_zoomed_out,
              t_a_composed_mod_deploys_through_its_compose, t_a_rebuild_runs_on_the_named_game,
              t_an_empty_stage_is_not_ready, t_a_station_holds_what_its_scene_staged,
              t_a_rebuild_keeps_the_save_its_scene_wrote,
              t_each_station_gets_a_label, t_an_older_sign_restating_a_station_is_replaced,
              t_a_load_window_is_answered_before_the_captures,
              t_a_label_can_be_put_where_it_does_not_cover_a_neighbour, t_a_label_holds_look_test_now_and_open,
              t_a_label_size_is_tiny_small_or_medium,
              t_a_station_with_no_test_now_still_gets_a_label, t_the_labels_go_in_the_save_sidecar,
              t_a_joint_walk_labels_each_mod, t_a_stale_test_now_is_named, t_the_ready_line_counts_the_labels,
              t_a_staged_walk_leaves_the_game_held, t_despite_hold_stages_under_a_pipe_hold, t_a_rebuild_child_gets_the_hold_reason,
              t_a_rebuild_arms_the_exception_tap_at_its_load, t_no_save_that_names_a_removed_class_is_loaded,
              t_captures_hide_labels_and_restore_them, t_a_load_exception_stops_before_captures, t_a_rebuild_step_names_its_save_with_the_rebuilds_stamp,
              t_a_rebuild_child_shares_the_bridge_lineage,
              t_a_save_built_before_a_rebuild_script_edit_is_rebuilt,
              t_walk_config_declared_interferers_are_excused,
              t_a_rebuild_failure_shows_the_refusal_not_telemetry,
              t_a_stale_clone_refuses_to_deploy):
        try:
            t()
        except Exception as e:  # noqa: BLE001 - a case that raises is a red case, and the others still run
            check(t.__name__[2:], False, "raised %s: %s" % (type(e).__name__, e))
    print("selftest_walk_stage: %s (%d fail)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
