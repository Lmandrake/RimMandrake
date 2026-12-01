"""live_session.py -- take a north-star script from "authored" to "one live run recorded" in one command, so the
bridge never idles between scripts (design/RimMandrake/debug_process.md, "Keep the bridge busy").

Run from WSL (python3), repo root as cwd, bridge HELD (`rimflow bridge who`):

  python3 src/RimMandrake/Utils/northstar_driver/live_session.py --mod Warcasket --tier warcasket \
      --plan src/RimMandrake/Warcasket/northstar_plan.py [--deploy-mod Warcasket ...] [--compose]

Steps (each prints one line; any failure stops with the step name):
  1 stop this process's game (graceful taskkill by pid, wait for exit): RM_GAME_INSTANCE says which, nothing set is game a
  2 modset_builder --tier <tier> --apply            (backs ModsConfig up itself; the pre-session list is also
                                                     copied to deployed/config/ModsConfig.pre-session.<ts>.xml)
  3 deploy_custom_mods --compose biomes / --mod X --apply   (only what you name)
  4 launch via Steam (a named game starts directly), wait for `Bridge token:` or its port line in Player.log
  5 start a quicktest world (rimworld/start_debug_game_ready) unless --no-quicktest (the plan's own site prep,
    e.g. Pyrelands' northstar_site.py, builds its own)
  6 northstar_driver cli run (Windows python) -> Transient/northstar/<Mod>_<ts>.json, summary printed

It never restores the owner's mod list: that is `--restore` at the END of a batch (modset_builder --restore is
wrong after several tiers; the pre-session copy is the authority).
"""
import argparse
import glob
import os
import re
import shutil
import shlex
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
_UTILS = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if _UTILS not in sys.path:
    sys.path.insert(0, _UTILS)
import bridge_holder  # noqa: E402
import game_instance  # noqa: E402
from game_paths import MODS_CONFIG as MODSCONFIG, PLAYER_LOG  # noqa: E402


def say(step, msg):
    print("[%s] %s" % (step, msg), flush=True)


def sh(argv, timeout=600, cwd=ROOT):
    p = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=timeout,
                       encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def running():
    try:
        return game_instance.running()
    except game_instance.Blind as e:    # no answer is no exit: the stop keeps waiting, a load keeps loading
        say("game", "cannot tell: %s" % e)
        return True


def stop_game():
    if not running():
        return say("1 stop", "game not running")
    try:
        rc, out = game_instance.stop()
    except (game_instance.Blind, game_instance.Refused) as e:
        sys.exit("[1 stop] %s (nothing stopped)" % e)
    if rc != 0:
        sys.exit("[1 stop] %s" % out)
    t0 = time.monotonic()
    while running() and time.monotonic() - t0 < 90:
        time.sleep(2)
    if running():
        sys.exit("[1 stop] game still running after 90 s (not force-killing)")
    time.sleep(5)       # modset_builder refuses while Player.log was touched in the last 3 min of an exit
    say("1 stop", "game exited")


def wait_for_process(timeout_s, clock=time.monotonic, sleep=time.sleep):
    """Steam may return long before its game exists; absence is not an exit yet."""
    deadline = clock() + timeout_s
    while not running():
        remaining = deadline - clock()
        if remaining <= 0:
            return False
        sleep(min(3, remaining))
    return True


def launch_and_wait(budget=None):
    import load_policy       # the ONE declared deadline policy (Utils/load_policy.json)
    profile = load_policy.profile_for(load_policy.active_count_from_modsconfig())
    if budget is None:
        budget = profile["process_to_bridge_deadline_s"]
    import logwait
    cursor = logwait.LogCursor(PLAYER_LOG)     # before the launch, so the last session's token cannot answer
    game = game_instance.current()
    try:
        rc, out = game_instance.launch(game)
    except (game_instance.Refused, game_instance.Blind) as e:
        sys.exit("[4 launch] %s" % e)
    if rc != 0:
        sys.exit("[4 launch] %s" % out)
    if not wait_for_process(profile["launch_to_process_s"]):
        sys.exit("[4 launch] " + load_policy.deadline_exceeded(
            "waiting for Steam to create the game process", profile["launch_to_process_s"],
            profile["launch_to_process_s"]))
    marker = "Bridge token:" if game == game_instance.DEFAULT else "%s %d" % (game_instance.PORT_LINE, game_instance.port(game))
    r = cursor.wait(marker, budget, abort=lambda: None if running() else "game process gone")
    if r["ok"]:
        return say("4 launch", "bridge up after %d s" % r["waited_s"])
    sys.exit("[4 launch] %s" % r["why"])


def my_holder():
    return bridge_holder.identity((os.environ.get("RIMFLOW_SEAT") or os.environ.get("AGENT_SEAT") or "BENCH").upper())


def own_hold(who):
    """Is this `rimflow bridge who` reading this process's own hold?"""
    return bridge_holder.held_by(who) == my_holder()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mod", required=True)
    ap.add_argument("--tier", required=True)
    ap.add_argument("--plan", required=True)
    ap.add_argument("--deploy-mod", action="append", default=[])
    ap.add_argument("--compose", action="store_true", help="deploy_custom_mods --compose biomes --apply")
    ap.add_argument("--no-quicktest", action="store_true")
    ap.add_argument("--no-restart", action="store_true", help="game already up on the right tier")
    ap.add_argument("--extra", default="", help="extra args for the driver run")
    a = ap.parse_args()

    host = game_instance.bridge_host_args(game_instance.current())
    rc, who = sh(["python3", "src/RimMandrake/rimflow/cli.py", "bridge", "who", *host], timeout=120)
    if rc != 0 or not own_hold(who):
        sys.exit("bridge is not held by %s: %s" % (my_holder(), who.strip()[:120]))

    if not a.no_restart:
        stop_game()
        pre = os.path.join(ROOT, "deployed", "config", "ModsConfig.pre-session.%s.xml" % time.strftime("%Y%m%dT%H%M%S"))
        if not glob.glob(os.path.join(ROOT, "deployed", "config", "ModsConfig.pre-session.*.xml")):
            os.makedirs(os.path.dirname(pre), exist_ok=True)
            shutil.copy(MODSCONFIG, pre)
            say("2 tier", "pre-session list saved -> %s" % os.path.relpath(pre, ROOT))
        rc, out = sh(["python3", "src/RimMandrake/Utils/modset_builder.py", "--tier", a.tier, "--apply"], timeout=300)
        if rc != 0:
            sys.exit("[2 tier] modset_builder failed:\n" + out[-600:])
        say("2 tier", re.findall(r"wrote\s+->.*", out)[-1] if re.findall(r"wrote\s+->.*", out) else "applied")
        for argv in ([["python3", "src/RimMandrake/Utils/deploy_custom_mods.py", "--compose", "biomes", "--apply"]] if a.compose else []) + \
                    [["python3", "src/RimMandrake/Utils/deploy_custom_mods.py", "--mod", m, "--apply"] for m in a.deploy_mod]:
            rc, out = sh(argv, timeout=600)
            tail = [l for l in out.splitlines() if l.strip()][-1:] or [""]
            if rc != 0:
                sys.exit("[3 deploy] %s failed:\n%s" % (" ".join(argv[2:]), out[-600:]))
            say("3 deploy", "%s -> %s" % (" ".join(argv[2:4]), tail[0].strip()[:100]))
        launch_and_wait()
    else:
        say("2-4", "--no-restart: assuming the game is up on %s" % a.tier)

    if not a.no_quicktest:
        rc, out = sh(["python.exe", "src/RimMandrake/bridgetools/prove_quicktest_world.py"], timeout=420)
        say("5 world", (out.strip().splitlines() or ["(no output)"])[-1][:140])
        if rc != 0:
            sys.exit("[5 world] quicktest world did not reach Playing:\n" + out[-500:])

    argv = ["python.exe", "src/RimMandrake/Utils/northstar_driver/cli.py", "run", "--mod", a.mod, "--plan", a.plan] + shlex.split(a.extra)
    t0 = time.monotonic()
    try:
        rc, out = sh(argv, timeout=7000)
    except subprocess.TimeoutExpired as e:
        rc = 2
        streams = [data.decode("utf-8", "replace") if isinstance(data, bytes) else (data or "")
                   for data in (e.stdout, e.stderr)]
        out = "\n".join(streams + [str(e)])
    log = os.path.join(ROOT, "Transient", "northstar", "%s_session_%s.log" % (a.mod, time.strftime("%Y%m%dT%H%M%S")))
    os.makedirs(os.path.dirname(log), exist_ok=True)
    with open(log, "w", encoding="utf-8") as f:
        f.write(out)
    say("6 run", "exit %s in %d s; log %s" % (rc, time.monotonic() - t0, os.path.relpath(log, ROOT)))
    for line in out.splitlines():
        if line.startswith("component ") or re.match(r"^\w+: (GREEN|NOT GREEN|REFUSED)", line):
            print(line[:300])
    return rc


if __name__ == "__main__":
    sys.exit(main())
