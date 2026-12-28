#!/usr/bin/env python3
"""selftest_seat_model_from_store.py — acceptance & unit tests for seat window model/effort in the control store.

Item RIMMANDRAKE_SET_SEAT_MODEL_IN_STORE_NO_PUBLISH; boundary page
design/specs/2026-12-09-seat-model-in-store/boundary.md.

Sets seat models and efforts in a fixture control store via `./pipe model` (no publish, no git commit, under 1 s) and
proves that `seat_restart.relaunch_argv`, `dispatcher.load_schedule`/`recover`, `effort.level`,
`install_wt_seat_profiles.launch_line`, and `messenger_loop.sh` carry the updated values.

    python3 src/RimMandrake/Utils/selftest_seat_model_from_store.py    exit 0 = pass, 1 = fail
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
RIMFLOW = os.path.join(REPO, "src", "RimMandrake", "rimflow")
for _p in (RIMFLOW, HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

TMP = tempfile.mkdtemp(prefix="selftest_seat_model_from_store_")
os.environ["RM_UNDER_SELFTEST"] = "1"
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "state")
os.environ["RM_CONTROL_MODS"] = "Pyrelands,WreckedMachines"
os.environ["RM_CONTROL_MOD_FOLDERS"] = "Pyrelands,WreckedMachines"
os.environ["ANTHROPIC_DEFAULT_FABLE_MODEL"] = "claude-fable-5-2"
os.environ.pop("RM_CONTROL_SNAPSHOT", None)

FAILS = []


def check(ok, msg, got=""):
    tail = "" if ok or got == "" else "  got: %s" % (str(got)[:500],)
    print("%s %s%s" % ("PASS" if ok else "FAIL", msg, tail))
    if not ok:
        FAILS.append(msg)


def _fresh_db(name):
    import control as C
    p = os.path.join(TMP, name + ".db")
    if os.path.exists(p):
        os.unlink(p)
    C.init(p, seed_settings=True)
    return p


def _run_pipe(db, *args, timeout=10):
    env = dict(os.environ, RM_CONTROL_DB=db, RM_UNDER_SELFTEST="1",
               RM_CONTROL_MODS="Pyrelands,WreckedMachines",
               RM_CONTROL_MOD_FOLDERS="Pyrelands,WreckedMachines",
               ANTHROPIC_DEFAULT_FABLE_MODEL="claude-fable-5-2")
    env.pop("RM_CONTROL_SNAPSHOT", None)
    t0 = time.monotonic()
    r = subprocess.run([os.path.join(REPO, "pipe"), *args], cwd=REPO, env=env,
                       capture_output=True, text=True, timeout=timeout)
    dt = time.monotonic() - t0
    return r.returncode, ((r.stdout or "") + (("\n" + r.stderr) if r.stderr else "")).strip(), dt


def _launch_id(tier):
    """The `--model` argument a tier launches as: its id when the environment sets one (ANTHROPIC_DEFAULT_<TIER>_MODEL),
    else the bare alias; the tile line never carries the bare alias when the variable is set."""
    import role_launch
    return role_launch.launch_model(tier)


def _flag_val(argv, flag):
    i = argv.index(flag)
    return argv[i + 1]


def t_seat_model_and_effort_live_in_control_store():
    import control_settings as CS
    import seat_model as SM

    db = _fresh_db("store_live")
    for key in ("seat_windows.conductor.model", "seat_windows.conductor.effort",
                "seat_windows.messenger.model", "seat_windows.messenger.effort"):
        check(key in CS.DECLARATIONS, "setting %s is declared in control_settings.py" % key)
    check("seat-window-models" in CS.STEPS, "migration step seat-window-models is in control_settings.STEPS")

    cond = SM.read_seat("conductor", p=db)
    msg = SM.read_seat("messenger", p=db)
    check(cond["model"] == "claude-fable-5-2" and cond["effort"] == "medium",
          "fixture store seeds Conductor as claude-fable-5-2 / medium", cond)
    check(msg["model"] == "sonnet" and msg["effort"] == "low",
          "fixture store seeds Messenger as sonnet / low", msg)

    rc, out, _ = _run_pipe(db, "settings", "seat_windows.conductor.model")
    check(rc == 0 and "claude-fable-5-2" in out, "./pipe settings reads seat_windows.conductor.model", (rc, out))


def t_pipe_model_sets_seat_model_and_effort_fast_no_commit():
    import seat_model as SM

    db = _fresh_db("pipe_fast")
    head_before = subprocess.run(["git", "-C", REPO, "rev-parse", "HEAD"],
                                 capture_output=True, text=True, check=True).stdout.strip()
    status_before = subprocess.run(["git", "-C", REPO, "status", "--porcelain"],
                                   capture_output=True, text=True, check=True).stdout

    rc, out, dt = _run_pipe(db, "model", "conductor", "sonnet", "--why", "save quota")
    check(rc == 0, "./pipe model conductor sonnet exits 0", (rc, out))
    check(dt < 1.0, "./pipe model conductor sonnet returns in under 1 s (%.3f s)" % dt, dt)
    check("claude-fable-5-2" in out and "sonnet" in out,
          "output prints old and new model values", out)
    check("next seat restart" in out.lower(),
          "output says the value applies at the next seat restart", out)
    got = SM.read_seat("conductor", p=db)
    check(got["model"] == "sonnet" and got["effort"] == "medium",
          "model updated to sonnet while effort stayed medium", got)

    # Effort beside model (positional) and bench alias
    import control as C
    before_rev = C._q("SELECT MAX(rev) AS rev FROM acts", p=db, one=True)["rev"]
    rc2, out2, dt2 = _run_pipe(db, "model", "bench", "fable", "high", "--why", "complex work")
    check(rc2 == 0 and dt2 < 1.0, "./pipe model bench fable high exits 0 under 1 s (%.3f s)" % dt2, (rc2, out2))
    check("sonnet" in out2 and "claude-fable-5-2" in out2 and "medium" in out2 and "high" in out2,
          "positional effort beside model prints old and new for both model and effort", out2)
    check("next seat restart" in out2.lower(), "dual update says applies at the next seat restart", out2)
    got2 = SM.read_seat("conductor", p=db)
    check(got2["model"] == "claude-fable-5-2" and got2["effort"] == "high",
          "bench alias updated both conductor model and effort atomically", got2)

    acts = C._q("SELECT id, after FROM acts WHERE rev > ? ORDER BY rev", (before_rev,), p=db)
    check(len(acts) == 1 and json.loads(acts[0]["after"]) == {
        "seat_windows.conductor.model": "claude-fable-5-2", "seat_windows.conductor.effort": "high",
    }, "combined bench change writes one act with both values", [dict(row) for row in acts])
    if len(acts) == 1:
        rc, out, _ = _run_pipe(db, "undo", acts[0]["id"], "--why", "undo both seat settings")
        prior = SM.read_seat("conductor", p=db)
        check(rc == 0 and prior["model"] == "sonnet" and prior["effort"] == "medium",
              "one undo restores both seat settings", (out, prior))
        rc, out, _ = _run_pipe(db, "model", "bench", "fable", "high", "--why", "restore the dual fixture update")
        check(rc == 0, "restore the dual fixture update", out)

    # Effort-only via --effort
    rc3, out3, dt3 = _run_pipe(db, "model", "conductor", "--effort", "low", "--why", "light session")
    check(rc3 == 0 and dt3 < 1.0, "./pipe model conductor --effort low exits 0 under 1 s (%.3f s)" % dt3, (rc3, out3))
    check("high" in out3 and "low" in out3 and "next seat restart" in out3.lower(),
          "effort-only update prints old -> new effort and next seat restart", out3)
    got3 = SM.read_seat("conductor", p=db)
    check(got3["model"] == "claude-fable-5-2" and got3["effort"] == "low",
          "effort-only update preserved model and changed effort", got3)

    # Undo restores prior value
    act_id = next((w for w in out3.split() if w.startswith("ct_")), None)
    check(act_id is not None, "output names an act id for undo", out3)
    rc_u, out_u, _ = _run_pipe(db, "undo", act_id, "--why", "revert effort")
    check(rc_u == 0 and SM.read_seat("conductor", p=db)["effort"] == "high",
          "./pipe undo restores prior seat effort", (rc_u, out_u, SM.read_seat("conductor", p=db)))

    # Messenger via --effort beside model
    rc4, out4, dt4 = _run_pipe(db, "model", "messenger", "opus", "--effort", "medium", "--why", "messenger test")
    check(rc4 == 0 and dt4 < 1.0, "./pipe model messenger opus --effort medium exits 0 under 1 s (%.3f s)" % dt4,
          (rc4, out4))
    check("sonnet" in out4 and "opus" in out4 and "low" in out4 and "medium" in out4
          and "next seat restart" in out4.lower(),
          "messenger update prints old/new model+effort and next seat restart", out4)
    got4 = SM.read_seat("messenger", p=db)
    check(got4["model"] == "opus" and got4["effort"] == "medium",
          "messenger model and effort stored cleanly", got4)

    # Read-only query
    rc5, out5, _ = _run_pipe(db, "model", "conductor")
    check(rc5 == 0 and "claude-fable-5-2" in out5 and "high" in out5,
          "read-only ./pipe model conductor prints current model and effort", (rc5, out5))

    # Resetting seats with 'default' restores each seat's shipped defaults (both positional and --effort)
    rc6, out6, dt6 = _run_pipe(db, "model", "messenger", "default", "default", "--why", "reset messenger defaults")
    check(rc6 == 0 and dt6 < 1.0, "./pipe model messenger default default exits 0 under 1 s (%.3f s)" % dt6, (rc6, out6))
    got6 = SM.read_seat("messenger", p=db)
    check(got6["model"] == "sonnet" and got6["effort"] == "low",
          "messenger default default restores shipped sonnet / low", got6)
    rc7, out7, dt7 = _run_pipe(db, "model", "conductor", "sonnet", "low", "--why", "move off conductor defaults")
    check(rc7 == 0 and dt7 < 1.0, "move conductor off defaults under 1 s (%.3f s)" % dt7, (rc7, out7))
    rc8, out8, dt8 = _run_pipe(db, "model", "conductor", "default", "--effort", "default",
                               "--why", "reset conductor defaults")
    check(rc8 == 0 and dt8 < 1.0, "./pipe model conductor default --effort default exits 0 under 1 s (%.3f s)" % dt8,
          (rc8, out8))
    got8 = SM.read_seat("conductor", p=db)
    check(got8["model"] == "claude-fable-5-2" and got8["effort"] == "medium",
          "conductor default --effort default restores shipped claude-fable-5-2 / medium", got8)

    head_after = subprocess.run(["git", "-C", REPO, "rev-parse", "HEAD"],
                                capture_output=True, text=True, check=True).stdout.strip()
    status_after = subprocess.run(["git", "-C", REPO, "status", "--porcelain"],
                                  capture_output=True, text=True, check=True).stdout
    check(head_before == head_after and status_before == status_after,
          "./pipe model wrote no git commit and changed no tracked file",
          (head_before, head_after, status_before != status_after))


def t_seat_restart_launch_line_carries_store_model_and_effort():
    import dispatcher as DP
    import effort as EF
    import install_wt_seat_profiles as W
    import seat_restart as SR

    db = _fresh_db("launch_line")
    with patch.dict(os.environ, {"RM_CONTROL_DB": db}), \
            patch.object(SR, "hard_stop_reason", lambda: None):
        sch0 = DP.load_schedule()
        cfg0 = SR.config(sch0)["BENCH"]
        argv0 = SR.relaunch_argv("BENCH", cfg0, "goodbye")
        check(_flag_val(argv0, "--model") == "claude-fable-5-2" and _flag_val(argv0, "--effort") == "medium",
              "initial seat_restart.relaunch_argv carries seeded store model/effort", argv0[:-1])

        # Change Conductor to sonnet / low via ./pipe model, no publish, under 1 s
        rc, out, dt = _run_pipe(db, "model", "conductor", "sonnet", "low", "--why", "quota switch")
        check(rc == 0 and dt < 1.0, "switch conductor to sonnet low under 1 s (%.3f s)" % dt, (rc, out))

        # Even using the OLD cfg0 (without reloading schedule) AND with freshly loaded schedule,
        # seat_restart.relaunch_argv carries the new store values immediately!
        argv_old_cfg = SR.relaunch_argv("BENCH", cfg0, "goodbye")
        check(_flag_val(argv_old_cfg, "--model") == "sonnet" and _flag_val(argv_old_cfg, "--effort") == "low",
              "seat_restart.relaunch_argv reads store live even with prior cfg", argv_old_cfg[:-1])

        sch1 = DP.load_schedule()
        cfg1 = SR.config(sch1)["BENCH"]
        argv1 = SR.relaunch_argv("BENCH", cfg1, "goodbye")
        check(_flag_val(argv1, "--model") == "sonnet" and _flag_val(argv1, "--effort") == "low",
              "seat_restart.relaunch_argv with reloaded schedule carries --model sonnet --effort low", argv1[:-1])

        # Switch back to fable / high
        rc2, out2, dt2 = _run_pipe(db, "model", "conductor", "fable", "high", "--why", "back to fable")
        check(rc2 == 0 and dt2 < 1.0, "switch conductor to fable high under 1 s (%.3f s)" % dt2, (rc2, out2))
        argv2 = SR.relaunch_argv("BENCH", cfg1, "goodbye")
        check(_flag_val(argv2, "--model") == "claude-fable-5-2" and _flag_val(argv2, "--effort") == "high",
              "seat_restart.relaunch_argv carries --model claude-fable-5-2 --effort high", argv2[:-1])

        # effort.level(window="conductor"/"bench") and dispatcher.recover follow the store
        check(EF.level("claude-fable-5-2", window="conductor") == "high"
              and EF.level("claude-fable-5-2", window="bench") == "high",
              "effort.level reads conductor window effort from store",
              (EF.level("claude-fable-5-2", window="conductor"), EF.level("claude-fable-5-2", window="bench")))
        seen = []
        DP.recover({"clone": TMP, "seat": "BENCH", "session_name": "CONDUCTOR", "model": "sonnet"},
                   "sid-1", "wake",
                   runner=lambda a, **k: seen.append(a) or subprocess.CompletedProcess(a, 0, "", ""))
        check(seen and _flag_val(seen[0], "--model") == "claude-fable-5-2"
              and _flag_val(seen[0], "--effort") == "high",
              "dispatcher.recover carries store model and effort for BENCH", seen)

        # Messenger in store -> install_wt_seat_profiles.launch_line + messenger_loop.sh carry it
        rc3, out3, dt3 = _run_pipe(db, "model", "messenger", "opus", "medium", "--why", "messenger store check")
        check(rc3 == 0 and dt3 < 1.0, "switch messenger to opus medium under 1 s (%.3f s)" % dt3, (rc3, out3))
        mline = W.launch_line("MESSENGER").split()
        check(_flag_val(mline, "--model") == _launch_id("opus") and _flag_val(mline, "--effort") == "medium",
              "install_wt_seat_profiles.launch_line(MESSENGER) carries store model/effort", mline)
        check(EF.level("opus", window="messenger") == "medium",
              "effort.level(window='messenger') reads store effort", EF.level("opus", window="messenger"))

        # messenger_loop.sh refreshes --model and --effort from the control store on launch
        mhome = os.path.join(TMP, "mhome")
        os.makedirs(os.path.join(mhome, ".claude"), exist_ok=True)
        with open(os.path.join(mhome, ".claude", "settings.json"), "w", encoding="utf-8") as fh:
            json.dump({"hooks": {}}, fh)
        out_args = os.path.join(TMP, "m_args.txt")
        stub = os.path.join(TMP, "m_stub.sh")
        with open(stub, "w", encoding="utf-8") as fh:
            fh.write("#!/usr/bin/env bash\nprintf '%%s\\n' \"$@\" > %s\nexit 143\n" % out_args)
        os.chmod(stub, 0o755)
        loop = os.path.join(REPO, "src", "RimMandrake", "Utils", "messenger_loop.sh")
        env = dict(os.environ, RM_CONTROL_DB=db, MESSENGER_HOME=mhome,
                   MESSENGER_CLAUDE_JSON=os.path.join(TMP, "m_claude.json"), SHELL="/bin/false")
        with open(env["MESSENGER_CLAUDE_JSON"], "w", encoding="utf-8") as fh:
            json.dump({"projects": {}}, fh)
        r = subprocess.run(["bash", loop, stub, "--name", "MESSENGER", "--model", "sonnet", "--effort", "low",
                            "--remote-control", "MESSENGER"],
                           cwd=REPO, env=env, capture_output=True, text=True, timeout=15)
        got_args = open(out_args, encoding="utf-8").read().splitlines() if os.path.exists(out_args) else []
        check(r.returncode == 0 and _flag_val(got_args, "--model") == "opus"
              and _flag_val(got_args, "--effort") == "medium",
              "messenger_loop.sh substitutes store model/effort into launch argv", (r.returncode, got_args, r.stderr))

        # seat_loop.sh refreshes --model and --effort from the control store on initial launch
        sl_out = os.path.join(TMP, "sl_args.txt")
        sl_stub = os.path.join(TMP, "sl_stub.sh")
        with open(sl_stub, "w", encoding="utf-8") as fh:
            fh.write("#!/usr/bin/env bash\nprintf '%%s\\n' \"$@\" > %s\nexit 143\n" % sl_out)
        os.chmod(sl_stub, 0o755)
        sl_loop = os.path.join(REPO, "src", "RimMandrake", "Utils", "seat_loop.sh")
        sl_env = dict(os.environ, RM_CONTROL_DB=db, RM_DISPATCHER_STATE=os.path.join(TMP, "sl_state"),
                      SHELL="/bin/false")
        os.makedirs(sl_env["RM_DISPATCHER_STATE"], exist_ok=True)
        rs = subprocess.run(["bash", sl_loop, "BENCH", sl_stub, "--name", "CONDUCTOR", "--model", "sonnet",
                             "--effort", "low", "--remote-control", "CONDUCTOR"],
                            cwd=REPO, env=sl_env, capture_output=True, text=True, timeout=15)
        sl_got = open(sl_out, encoding="utf-8").read().splitlines() if os.path.exists(sl_out) else []
        check(rs.returncode == 0 and _flag_val(sl_got, "--model") == "claude-fable-5-2"
              and _flag_val(sl_got, "--effort") == "high",
              "seat_loop.sh substitutes store model/effort into BENCH launch argv", (rs.returncode, sl_got, rs.stderr))


def t_unknown_seat_model_or_effort_is_refused_by_name():
    import control as C
    import seat_model as SM

    db = _fresh_db("refused")
    before_c = SM.read_seat("conductor", p=db)
    before_m = SM.read_seat("messenger", p=db)
    n0 = len(C.log(200, db))

    cases = (
        ("banned haiku", ("model", "conductor", "haiku", "--why", "bad"), "haiku"),
        ("unknown model", ("model", "conductor", "bogus-99", "--why", "bad"), "bogus-99"),
        ("unknown effort positional", ("model", "conductor", "fable", "turbo", "--why", "bad"), "turbo"),
        ("unknown effort flag", ("model", "messenger", "--effort", "extreme", "--why", "bad"), "extreme"),
        ("conflicting effort", ("model", "conductor", "fable", "high", "--effort", "low", "--why", "bad"), "both"),
        ("unknown seat prefix", ("model", "seat:nowhere", "fable", "--why", "bad"), "nowhere"),
        ("effort on mod pin", ("model", "Pyrelands", "fable", "low", "--why", "bad"), "seat"),
        ("missing --why", ("model", "conductor", "sonnet"), "--why"),
    )
    for label, args, needle in cases:
        rc, out, _ = _run_pipe(db, *args)
        check(rc == C.REFUSED and needle.lower() in out.lower(),
              "refused (%s): exit REFUSED naming %r" % (label, needle), (rc, out))

    check(SM.read_seat("conductor", p=db) == before_c and SM.read_seat("messenger", p=db) == before_m
          and len(C.log(200, db)) == n0,
          "refused commands wrote nothing to the store", (len(C.log(200, db)), n0))


def t_unreadable_store_fails_closed_at_launch():
    import control as C
    import control_settings as CS
    import dispatcher as DP
    import effort as EF
    import install_wt_seat_profiles as W
    import seat_model as SM
    import seat_restart as SR

    corrupt = os.path.join(TMP, "corrupt.db")
    with open(corrupt, "wb") as fh:
        fh.write(b"not a sqlite database" * 64)
    missing = os.path.join(TMP, "does_not_exist.db")

    for label, bad_path in (("corrupt", corrupt), ("missing", missing)):
        got_sm = None
        try:
            SM.read_seat("conductor", p=bad_path)
        except (CS.SettingUnreadable, C.Unreadable) as exc:
            got_sm = str(exc)
        check(got_sm is not None, "seat_model.read_seat fails closed on %s store" % label, got_sm)

        got_sr = None
        with patch.dict(os.environ, {"RM_CONTROL_DB": bad_path}), \
                patch.object(SR, "hard_stop_reason", lambda: None):
            try:
                SR.relaunch_argv("BENCH", {"session_name": "CONDUCTOR", "clone": TMP, "kind": "conductor"})
            except (CS.SettingUnreadable, C.Unreadable) as exc:
                got_sr = str(exc)
        check(got_sr is not None, "seat_restart.relaunch_argv fails closed on %s store" % label, got_sr)

        sl_out = os.path.join(TMP, "sl_bad_%s.txt" % label)
        sl_stub = os.path.join(TMP, "sl_bad_%s_stub.sh" % label)
        with open(sl_stub, "w", encoding="utf-8") as fh:
            fh.write("#!/usr/bin/env bash\nprintf '%%s\\n' \"$@\" > %s\nexit 143\n" % sl_out)
        os.chmod(sl_stub, 0o755)
        sl_loop = os.path.join(REPO, "src", "RimMandrake", "Utils", "seat_loop.sh")
        sl_env = dict(os.environ, RM_CONTROL_DB=bad_path, RM_DISPATCHER_STATE=os.path.join(TMP, "sl_bad_state"),
                      SHELL="/bin/false")
        os.makedirs(sl_env["RM_DISPATCHER_STATE"], exist_ok=True)
        rs = subprocess.run(["bash", sl_loop, "BENCH", sl_stub, "--name", "CONDUCTOR", "--model", "claude-fable-5-2",
                             "--effort", "medium", "--remote-control", "CONDUCTOR"],
                            cwd=REPO, env=sl_env, capture_output=True, text=True, timeout=15)
        check(rs.returncode != 0 and not os.path.exists(sl_out) and bool((rs.stderr or "").strip()),
              "seat_loop.sh fails closed on %s store without launching stale model" % label,
              (rs.returncode, os.path.exists(sl_out), rs.stderr))

        ml_home = os.path.join(TMP, "ml_bad_home_%s" % label)
        os.makedirs(os.path.join(ml_home, ".claude"), exist_ok=True)
        with open(os.path.join(ml_home, ".claude", "settings.json"), "w", encoding="utf-8") as fh:
            json.dump({"hooks": {}}, fh)
        ml_claude = os.path.join(TMP, "ml_bad_claude_%s.json" % label)
        with open(ml_claude, "w", encoding="utf-8") as fh:
            json.dump({"projects": {}}, fh)
        ml_out = os.path.join(TMP, "ml_bad_%s.txt" % label)
        ml_stub = os.path.join(TMP, "ml_bad_%s_stub.sh" % label)
        with open(ml_stub, "w", encoding="utf-8") as fh:
            fh.write("#!/usr/bin/env bash\nprintf '%%s\\n' \"$@\" > %s\nexit 143\n" % ml_out)
        os.chmod(ml_stub, 0o755)
        ml_loop = os.path.join(REPO, "src", "RimMandrake", "Utils", "messenger_loop.sh")
        ml_env = dict(os.environ, RM_CONTROL_DB=bad_path, MESSENGER_HOME=ml_home,
                      MESSENGER_CLAUDE_JSON=ml_claude, SHELL="/bin/false")
        rm = subprocess.run(["bash", ml_loop, ml_stub, "--name", "MESSENGER", "--model", "sonnet",
                             "--effort", "low", "--remote-control", "MESSENGER"],
                            cwd=REPO, env=ml_env, capture_output=True, text=True, timeout=15)
        check(rm.returncode != 0 and not os.path.exists(ml_out) and bool((rm.stderr or "").strip()),
              "messenger_loop.sh fails closed on %s store without launching stale model" % label,
              (rm.returncode, os.path.exists(ml_out), rm.stderr))

    # Unmigrated seat-window-models rows: every reader stops with SettingMissing (no fallback to a default).
    unmigrated = os.path.join(TMP, "unmigrated_seat_models.db")
    if os.path.exists(unmigrated):
        os.unlink(unmigrated)
    C.init(unmigrated, seed_settings=False)
    CS.seed_fixture_store(unmigrated, steps=["role-schedule", "role-caps", "slot-allocator", "steering-restart"])
    with patch.dict(os.environ, {"RM_CONTROL_DB": unmigrated}), \
            patch.object(SR, "hard_stop_reason", lambda: None):
        readers = (
            ("seat_model.read_seat", lambda: SM.read_seat("conductor", p=unmigrated)),
            ("seat_model.read_seat_effort", lambda: SM.read_seat_effort("conductor", p=unmigrated)),
            ("dispatcher.load_schedule", lambda: DP.load_schedule()),
            ("seat_restart.relaunch_argv",
             lambda: SR.relaunch_argv("BENCH", {"session_name": "CONDUCTOR", "clone": TMP, "kind": "conductor"})),
            ("dispatcher.recover",
             lambda: DP.recover({"clone": TMP, "seat": "BENCH", "session_name": "CONDUCTOR", "model": "sonnet"},
                                "sid-1", "wake",
                                runner=lambda a, **k: subprocess.CompletedProcess(a, 0, "", ""))),
            ("effort.floor", lambda: EF.floor(window="conductor")),
            ("install_wt_seat_profiles.seat_model", lambda: W.seat_model("BENCH")),
        )
        for rname, fn in readers:
            got_miss = None
            try:
                fn()
            except CS.SettingMissing as exc:
                got_miss = str(exc)
            check(got_miss is not None and "seat_windows." in got_miss,
                  "%s raises SettingMissing when seat-window-models is missing" % rname, got_miss)


def t_bare_cli_tier_is_kept_for_the_store_rule():
    """Only bare `fable` resolves to an id; a bare `sonnet`/`opus` stays the alias the store rule
    seat_windows.known_claude_models accepts, even where the environment names a provider id for that tier."""
    import control_settings as CS
    import role_launch as RL
    import seat_model as SM

    ids = {"sonnet": "us.anthropic.claude-sonnet-5", "opus": "us.anthropic.claude-opus-5-5", "fable": "claude-fable-5-2"}
    with patch.object(RL, "model_id", lambda alias, env=None: ids.get(alias)):
        for seat, name in (("conductor", "sonnet"), ("messenger", "opus"), ("messenger", "default")):
            got = SM.validate_model(name, seat=seat)
            want = SM.SEATS[seat]["default_model"] if name == "default" else name
            other = "messenger" if seat == "conductor" else "conductor"
            vals = {SM.SEATS[seat]["model_setting"]: got, SM.SEATS[other]["model_setting"]: "sonnet"}
            check(got == want and CS._seat_window_models_ok(vals),
                  "bare %s for %s stays %r and passes the store rule with a provider id in the env" % (name, seat, want),
                  got)
        check(SM.validate_model("fable") == "claude-fable-5-2", "bare fable still resolves to its full id",
              SM.validate_model("fable"))


def t_non_seat_windows_stay_unchanged():
    import effort as EF
    import install_wt_seat_profiles as W
    import seat_restart as SR

    db = _fresh_db("stays_green")
    with patch.dict(os.environ, {"RM_CONTROL_DB": db}), \
            patch.object(SR, "hard_stop_reason", lambda: None):
        # Non-window effort floors unchanged
        check(EF.level("opus") == "high" and EF.level("sonnet") == "high" and EF.level("claude-fable-5-2") == "low",
              "non-window effort defaults stay high/high/low")
        # Non-store seat FOUNDRY in seat_restart keeps cfg model + table effort
        f_argv = SR.relaunch_argv("FOUNDRY", {"session_name": "AGENT FOUNDRY", "clone": TMP, "model": "sonnet"})
        check(_flag_val(f_argv, "--model") == "sonnet" and _flag_val(f_argv, "--effort") == "high",
              "non-store seat FOUNDRY keeps its cfg model and effort floor", f_argv[:-1])
        # Non-store seat FOUNDRY in seat_loop.sh passes through argv unchanged
        f_out = os.path.join(TMP, "sl_foundry.txt")
        f_stub = os.path.join(TMP, "sl_foundry_stub.sh")
        with open(f_stub, "w", encoding="utf-8") as fh:
            fh.write("#!/usr/bin/env bash\nprintf '%%s\\n' \"$@\" > %s\nexit 143\n" % f_out)
        os.chmod(f_stub, 0o755)
        sl_loop = os.path.join(REPO, "src", "RimMandrake", "Utils", "seat_loop.sh")
        f_env = dict(os.environ, RM_CONTROL_DB=os.path.join(TMP, "missing_for_foundry.db"),
                     RM_DISPATCHER_STATE=os.path.join(TMP, "sl_foundry_state"), SHELL="/bin/false")
        os.makedirs(f_env["RM_DISPATCHER_STATE"], exist_ok=True)
        rf = subprocess.run(["bash", sl_loop, "FOUNDRY", f_stub, "--name", "AGENT FOUNDRY", "--model", "sonnet",
                             "--effort", "high", "--remote-control", "AGENT FOUNDRY"],
                            cwd=REPO, env=f_env, capture_output=True, text=True, timeout=15)
        f_got = open(f_out, encoding="utf-8").read().splitlines() if os.path.exists(f_out) else []
        check(rf.returncode == 0 and _flag_val(f_got, "--model") == "sonnet" and _flag_val(f_got, "--effort") == "high",
              "seat_loop.sh passes non-store seat FOUNDRY argv through unchanged", (rf.returncode, f_got, rf.stderr))
        # Non-store tile HESTIA keeps Opus high
        h_line = W.launch_line("HESTIA").split()
        check(_flag_val(h_line, "--model") == _launch_id("opus") and _flag_val(h_line, "--effort") == "high",
              "non-store tile HESTIA keeps opus / high", h_line)


def main():
    tests = (
        t_bare_cli_tier_is_kept_for_the_store_rule,
        t_seat_model_and_effort_live_in_control_store,
        t_pipe_model_sets_seat_model_and_effort_fast_no_commit,
        t_seat_restart_launch_line_carries_store_model_and_effort,
        t_unknown_seat_model_or_effort_is_refused_by_name,
        t_unreadable_store_fails_closed_at_launch,
                 t_non_seat_windows_stay_unchanged,
        )
    try:
        for fn in tests:
            try:
                fn()
            except Exception as exc:  # noqa: BLE001
                check(False, "%s crashed: %s: %s" % (fn.__name__, type(exc).__name__, exc))
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    if FAILS:
        print("\n%d failure(s): %s" % (len(FAILS), ", ".join(FAILS)))
        return 1
    print("\nall passed (%d tests)" % len(tests))
    return 0


if __name__ == "__main__":
    sys.exit(main())
