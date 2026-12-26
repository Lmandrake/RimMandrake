#!/usr/bin/env python3
"""selftest_install_wt_seat_profiles.py — the WT seat profiles start the wake ritual unattended.

Owner, 2026-10-28 14:13 PDT: "Why did we not start up bench or foundry upon wake? The agents reappered but static.
... Then let's fix the wake ritual to start the agent." Every launch of the AGENT BENCH tile (cold
boot via the fleet shortcut, `claude-account use` relaunch, seat_loop.sh's first launch) must carry a first prompt, so
the seat begins work without anyone typing. Covered, on build() only (nothing is read or written outside memory):
  plain path     seat_restart off: the commandline is LAUNCH + one single-quoted first prompt, then `exec $SHELL -l`
  wrapped path   seat_restart on: seat_loop.sh's FIRST launch carries a first prompt that runs `seat_restart.py wake`
  wording        BENCH's prompt runs seat_restart.py wake --seat CONDUCTOR once, answers first and orders no status
                 report (the owner's card of 2026-12-04)
  quoting        the prompt sits inside `bash -lc "..."` in a JSON string: no quote, $, backtick, backslash or !
  untouched      HESTIA, EMERGENCY, SERVER and ARTIST get no first prompt; LAUNCH itself is unchanged (seat_restart
                 and the dispatcher's recover argv compare against it)
"""
import os
import re
import shlex
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ.setdefault("RM_UNDER_SELFTEST", "1")
os.environ.setdefault("ANTHROPIC_DEFAULT_FABLE_MODEL", "claude-fable-selftest")
import install_wt_seat_profiles as W  # noqa: E402

FAILS = []


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        FAILS.append(what)


def inner_of(commandline):
    m = re.fullmatch(r'wsl\.exe -d \S+ -- bash -lc "(.*)"', commandline)
    return m.group(1) if m else None


def launch_argv(inner, wrapped):
    """The claude_bounded.sh argv bash will see, from the `cd … && export … && <launch>` inner string."""
    if inner.endswith(W.SHELL_TAIL):
        inner = inner[:-len(W.SHELL_TAIL)]
    tail = inner.split(" && ")[-1]
    argv = shlex.split(tail)
    if wrapped:
        argv = argv[2:]            # seat_loop.sh SEAT
    return argv


def build_with(seats_on, seat):
    real = W.restart_seats
    try:
        W.restart_seats = lambda path=None: set(seats_on)
        return W.build(seat)[0]["commandline"]
    finally:
        W.restart_seats = real


SAFE = re.compile(r"[A-Za-z0-9 .,:/_\-]+")


def test_plain_path_has_first_prompt():
    for seat in ("BENCH",):
        cl = build_with((), seat)
        inner = inner_of(cl)
        check(inner is not None and inner.endswith(W.SHELL_TAIL), f"{seat} plain: still drops to a login shell")
        argv = launch_argv(inner, wrapped=False)
        rc = argv.index("--remote-control")
        want = "CONDUCTOR" if seat == "BENCH" else f"AGENT {seat}"   # CONDUCTOR_RCNAME_RENAME_DISPATCHER_ALIAS
        check(argv[rc + 1] == want == W.session_name_for(seat), f"{seat} plain: --remote-control keeps its explicit label")
        check(argv[argv.index("--name") + 1] == want, f"{seat} plain: --name is {want}")
        check(len(argv) == rc + 3, f"{seat} plain: exactly one positional first prompt after the label ({argv[rc:]})")
        prompt = argv[-1]
        check(prompt.lower().startswith("wake"), f"{seat} plain: the prompt opens with the word wake ({prompt[:40]})")
        check("seat_restart.py wake --seat CONDUCTOR once" in prompt,
              f"{seat} plain: the prompt runs the wake of seat_restart.py once")
        check("answer that message first" in prompt and "end the turn" in prompt,
              f"{seat} plain: the prompt answers a waiting message first, else ends the turn")
        check(SAFE.fullmatch(prompt) is not None, f"{seat} plain: the prompt is shell/JSON-safe ({prompt!r})")
        check(argv[:-1] == shlex.split(W.LAUNCH.format(script=W.BOUNDED.format(home=W.SEAT_CLONES[seat][0]),
                                                        label=want, model=W.seat_model(seat),
                                                        effort=W.seat_effort(seat))),
              f"{seat} plain: the argv is LAUNCH unchanged + the prompt")
    b = launch_argv(inner_of(build_with((), "BENCH")), False)[-1]
    check("next --seat" not in b and "Write no status report" in b and "v3" not in b,
          "BENCH plain: wakes and orders no status report, does not pull the queue")


def test_wrapped_path_has_first_prompt():
    cl = build_with({"BENCH"}, "BENCH")
    inner = inner_of(cl)
    check(inner is not None and "seat_loop.sh BENCH " in inner, "BENCH wrapped: seat_loop.sh still wraps it")
    argv = launch_argv(inner, wrapped=True)
    rc = argv.index("--remote-control")
    check(argv[rc + 1] == "CONDUCTOR" and len(argv) == rc + 3,
          f"BENCH wrapped: label then exactly one first prompt ({argv[rc:]})")
    prompt = argv[-1]
    check(prompt.lower().startswith("wake") and prompt == W.WAKE_PROMPT["BENCH"],
          f"BENCH wrapped: the Conductor keeps its own wake prompt under seat_loop.sh ({prompt[:80]})")
    check(SAFE.fullmatch(prompt) is not None, f"BENCH wrapped: the prompt is shell/JSON-safe ({prompt!r})")


def test_others_untouched():
    for seat in ("HESTIA", "EMERGENCY"):
        argv = launch_argv(inner_of(build_with((), seat)), wrapped=False)
        check(argv == shlex.split(W.launch_line(seat)), f"{seat}: no first prompt added ({argv})")
    for seat, command in (("SERVER", W.SERVER_CMD.format(label=W.session_name_for("SERVER"))),
                          ("ARTIST", "journalctl --user -fu rm-artpiped")):
        inner = inner_of(build_with((), seat))
        console = inner.rsplit(" && ", 1)[-1].removesuffix("; exec $SHELL -l")
        check(shlex.split(console) == shlex.split(command), f"{seat}: no extra console arguments ({console})")
    check(W.LAUNCH.endswith("--remote-control '{label}'"), "LAUNCH itself is unchanged")


def test_only_touches_only_named_tiles():
    import json, subprocess, tempfile
    d = {"profiles": {"list": [{"guid": W.seat_guid("BUILD"), "name": "old"}, {"guid": "{x}", "name": "Artist"}]},
         "schemes": [{"name": "Seat BUILD"}]}
    with tempfile.TemporaryDirectory() as td:
        f = os.path.join(td, "settings.json")
        json.dump(d, open(f, "w"))
        r = subprocess.run([sys.executable, os.path.join(HERE, "install_wt_seat_profiles.py"), "--settings", f,
                            "--only", "bench", "--apply"], capture_output=True, text=True)
        out = json.load(open(f))
    check(r.returncode == 0, f"--only bench --apply runs ({r.stderr[-200:]})")
    names = [p["name"] for p in out["profiles"]["list"]]
    check("CONDUCTOR" in names and "AGENT FOUNDRY" not in names, "--only adds just the named tile (BENCH is shown as CONDUCTOR)")
    check("old" in names, "--only leaves retired profiles alone")
    check("defaults" not in out["profiles"], "--only leaves the font defaults alone")


def test_matching_tile_counts_as_no_update():
    """"N to update" counts only tiles whose live profile differs from build(): a plan run after --apply reads
    ", 0 to update," (the outcome check of RIMMANDRAKE_APPLY_FLEET_WAKE_PROMPT_TO_TERMINAL_PROFILE reads that line)."""
    import json, subprocess, tempfile
    d = {"profiles": {"list": [{"guid": W.seat_guid("BENCH"), "name": "old"}]}, "schemes": []}
    run = lambda f, *a: subprocess.run([sys.executable, os.path.join(HERE, "install_wt_seat_profiles.py"), "--settings",
                                        f, "--only", "BENCH", *a], capture_output=True, text=True)
    with tempfile.TemporaryDirectory() as td:
        f = os.path.join(td, "settings.json")
        json.dump(d, open(f, "w"))
        before = run(f).stdout
        run(f, "--apply")
        after = run(f).stdout
    check(", 1 to update," in before, f"a drifted tile counts as 1 to update ({before[:120]!r})")
    check(", 0 to update," in after, f"a tile that matches counts as 0 to update after --apply ({after[:120]!r})")


def test_tab_closes_only_when_fleet_stopped():
    """Run the real tile tail under bash with a stub launcher: 143 (fleet SIGTERM) closes the tab, any other status
    leaves a login shell (stubbed to print MARK so we can see it was reached)."""
    import subprocess, tempfile
    with tempfile.TemporaryDirectory() as d:
        sh = os.path.join(d, "fakeshell")
        with open(sh, "w") as fh:
            fh.write("#!/bin/sh\necho SHELL-REACHED\nexit 0\n")
        os.chmod(sh, 0o755)
        for status, closes in ((143, True), (0, False), (1, False), (137, False), (130, False)):
            r = subprocess.run(["bash", "-c", f"(exit {status}){W.SHELL_TAIL}"], env=dict(os.environ, SHELL=sh),
                               capture_output=True, text=True, timeout=20)
            check(("SHELL-REACHED" not in r.stdout) == closes, f"status {status}: tab {'closes' if closes else 'keeps a shell'}")
            if closes:
                check(r.returncode == 0, "fleet-stop close exits 0 so WT closeOnExit=graceful really closes the tab")


def test_retired_foundry_tile_is_removed():
    """FOUNDRY is a retired seat (owner by card 2026-11-02) and its clone /home/mandrake/rm/foundry is gone; its tile
    launched a window into that missing clone (found 2026-11-25). --apply removes it and its scheme."""
    import json, subprocess, tempfile
    d = {"profiles": {"list": [{"guid": W.seat_guid("FOUNDRY"), "name": "AGENT FOUNDRY"}, {"guid": "{x}", "name": "Mine"}]},
         "schemes": [{"name": "Seat FOUNDRY"}, {"name": "Mine"}]}
    with tempfile.TemporaryDirectory() as td:
        f = os.path.join(td, "settings.json")
        json.dump(d, open(f, "w"))
        r = subprocess.run([sys.executable, os.path.join(HERE, "install_wt_seat_profiles.py"), "--settings", f,
                            "--apply"], capture_output=True, text=True)
        out = json.load(open(f))
    names = [p["name"] for p in out["profiles"]["list"]]
    schemes = [s["name"] for s in out.get("schemes", [])]
    check(r.returncode == 0, f"--apply runs ({r.stderr[-200:]})")
    check("AGENT FOUNDRY" not in names and "Seat FOUNDRY" not in schemes, "retired FOUNDRY tile and scheme are removed")
    check("Mine" in names and "Mine" in schemes, "a hand-made profile and scheme stay")


def test_retired_hansolo_tile_is_removed_alone():
    """The owner, 2026-12-25: the HANSOLO tile leaves the fleet. `--only HANSOLO --apply` removes that profile and its
    scheme, and leaves every other tile as it is live, a drifted one included."""
    import json, subprocess, tempfile
    d = {"profiles": {"list": [{"guid": W.seat_guid("HANSOLO"), "name": "HANSOLO"}, {"guid": W.seat_guid("BENCH"), "name": "old"},
                               {"guid": W.seat_guid("FOUNDRY"), "name": "AGENT FOUNDRY"}]},
         "schemes": [{"name": "Seat HANSOLO"}, {"name": "Seat FOUNDRY"}]}
    with tempfile.TemporaryDirectory() as td:
        f = os.path.join(td, "settings.json")
        json.dump(d, open(f, "w"))
        r = subprocess.run([sys.executable, os.path.join(HERE, "install_wt_seat_profiles.py"), "--settings", f,
                            "--only", "HANSOLO", "--apply"], capture_output=True, text=True)
        out = json.load(open(f))
    check(r.returncode == 0 and "1 retired profile(s) to remove" in r.stdout, f"--only HANSOLO runs ({r.stdout[:200]}{r.stderr[-200:]})")
    check([p["name"] for p in out["profiles"]["list"]] == ["old", "AGENT FOUNDRY"], f"only HANSOLO is gone ({out['profiles']['list']})")
    check(out["schemes"] == [{"name": "Seat FOUNDRY"}] and "defaults" not in out["profiles"], "and only its scheme")


def test_restart_seats_unreadable_control_store():
    """restart_seats() promises: Unreadable -> none (the plain launch line, as before)."""
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        keep = {k: os.environ.get(k) for k in ("RM_CONTROL_DB", "RM_UNDER_SELFTEST")}
        try:
            os.environ.pop("RM_UNDER_SELFTEST", None)
            os.environ["RM_CONTROL_DB"] = os.path.join(td, "missing.db")
            check(W.restart_seats() == set(), "restart_seats: missing control store -> empty set")
            bad = os.path.join(td, "corrupt.db")
            open(bad, "w").write("not sqlite")
            os.environ["RM_CONTROL_DB"] = bad
            check(W.restart_seats() == set(), "restart_seats: corrupt control store -> empty set")
        finally:
            for k, v in keep.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


if __name__ == "__main__":
    test_restart_seats_unreadable_control_store()
    test_only_touches_only_named_tiles()
    test_matching_tile_counts_as_no_update()
    test_plain_path_has_first_prompt()
    test_tab_closes_only_when_fleet_stopped()
    test_wrapped_path_has_first_prompt()
    test_others_untouched()
    test_retired_foundry_tile_is_removed()
    test_retired_hansolo_tile_is_removed_alone()
    print(f"\n{'FAIL' if FAILS else 'OK'}: {len(FAILS)} failure(s)")
    sys.exit(1 if FAILS else 0)
