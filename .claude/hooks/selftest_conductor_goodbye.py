#!/usr/bin/env python3
"""Selftest for conductor_goodbye.py (CONDUCTOR_GOODBYE_DESIGN_FRESH_EACH_TIME).

Covers: a goodbye is the owner's WHOLE message only (case and punctuation ignored); a goodbye inside a longer message
("goodbye to the old pipe system") never fires; only the Conductor window (seat BENCH, session CONDUCTOR) fires; the
printed close-out carries the ledger, promise, log and restart steps; config off or unreadable -> close-out WITHOUT a
restart, said loudly; settings.json wires it. A mutation check proves the cases can tell a substring matcher apart.
Nothing here restarts anything: the hook only prints.
"""
import contextlib
import io
import json
import tempfile
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
HOOK = HERE / "conductor_goodbye.py"
sys.path.insert(0, str(HERE))
import conductor_goodbye as G  # noqa: E402

FAILS = []


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


LIVE = G._load_schedule()
PH = G.phrases(LIVE)

YES = ["goodbye", "Goodbye!", "  bye. ", "BYE", "gn", "GN!", "good night", "Good night!!", "good-night",
       "done for now.", "Done for now", "that's all", "That’s all.", "thats all", "goodbye\n", "good night 🌙",
       "This is moronic. Goodbye.", "fix the hose\ngoodbye",
       # RIMMANDRAKE_RECOGNISE_GOODNIGHT_AS_LAST_SENTENCE_GOODBYE: his real message 2026-11-19 07:23Z, refused all night
       "Afk. Goodnight.", "Keep going. Good night!"]
NO = ["goodbye to the old pipe system", "bye the way, check the hose", "ok bye", "that's all for the hose, now do Y",
      "gnome", "", "   ", "done", "good", "good night of testing ahead?", "say goodbye to FOUNDRY",
      "no goodbye yet", "goodbye? not yet", "bye bye pipes 2", "done for now with art; next: hoses",
      # review P1-6: non-ASCII words are words, not punctuation
      "please check that. goodbye?", "tell Foundry. bye", "do that. that's all", "goodbye 取消", "bye ñandú", "さようなら bye", "gn сейчас"]


def test_phrases():
    check(bool(PH), "the live schedule carries goodbye_phrases (%s)" % PH)
    for p in YES:
        check(G.is_goodbye(p, PH), "whole-message goodbye fires: %r" % p)
    for p in NO:
        check(not G.is_goodbye(p, PH), "not a whole-message goodbye: %r" % p)
    # mutation check: a substring matcher (the bug this test exists to catch) must fail at least one case
    sub = lambda p, ph: any(x in G.norm(p) for x in ph)  # noqa: E731
    caught = [p for p in NO if sub(p, PH)]
    check(len(caught) >= 3, "mutation: a substring matcher is caught by the negative cases (%d: %s)" % (len(caught), caught[:3]))
    loose = lambda p, ph: G.norm(p).split()[:1] and G.norm(p).split()[0] in ph  # noqa: E731
    check(any(loose(p, PH) for p in NO), "mutation: a first-word matcher is caught too")


def test_window_gate():
    sf = {"name": "CONDUCTOR"}
    check(G.is_conductor({"AGENT_SEAT": "BENCH"}, sf, LIVE)[0], "AGENT_SEAT BENCH + session CONDUCTOR -> the Conductor")
    check(G.is_conductor({"AGENT_SEAT": "BENCH"}, {"name": "CONDUCTOR ▶ SOME_ITEM"}, LIVE)[0],
          "a titled CONDUCTOR session still matches")
    check(G.is_conductor({"AGENT_SEAT": "BENCH"}, {"name": "AGENT BENCH"}, LIVE)[0], "the pre-rename alias matches")
    check(not G.is_conductor({"AGENT_SEAT": "FOUNDRY"}, {"name": "AGENT FOUNDRY"}, LIVE)[0], "FOUNDRY never fires")
    check(not G.is_conductor({}, sf, LIVE)[0], "no AGENT_SEAT (a Remote Control spawn, a helper) never fires")
    check(not G.is_conductor({"AGENT_SEAT": "BENCH"}, {"name": "AGENT CONDUCTOR"}, LIVE)[0],
          "the Conductor role's HOLD window name 'AGENT CONDUCTOR' is not the Conductor window")
    # review P1-7: an unidentified window never gets the close-out (it would file and publish the BENCH shard)
    ok, why = G.is_conductor({"AGENT_SEAT": "BENCH"}, None, LIVE)
    check(not ok and "UNMEASURED" in why, "session file unreadable -> NOT the Conductor, says why (%s)" % why)
    check(G.is_conductor({"AGENT_SEAT": "BENCH"}, sf, {})[0] and not G.is_conductor({"AGENT_SEAT": "BENCH"},
          {"name": "AGENT CONDUCTOR"}, {})[0], "schedule unreadable -> the fixed name CONDUCTOR still identifies it")


def _on(sch):
    """A copy of the schedule with the BENCH restart on (the live one is on; this keeps the tests independent of it)."""
    on = json.loads(json.dumps(sch))
    on["seat_restart"]["seats"]["BENCH"]["enabled"] = True
    return on


def test_live_goodbye_restart_is_on_and_backstop_on():
    # owner 2026-10-29 after blind review 3: the goodbye kill stays on; the backstop came on by his card of 2026-11-01
    raw = LIVE["seat_restart"]["seats"]["BENCH"]
    check(raw.get("enabled") is True and raw.get("backstop") is True and "_why_off" not in raw
          and "acceptable risk" in (raw.get("_why_enabled") or ""),
          "live: seat_restart.seats.BENCH enabled true (his words in _why_enabled), backstop true, no _why_off")
    m = G.message(LIVE, ok_why="ok")
    for need in ("./publish", "conductor/log.md", "instantly",
                 "seat_restart.py request --seat BENCH", "--fresh", "--reason goodbye"):
        check(need in m, "live: the close-out names %r" % need)
    check("Fresh Conductor now" in m and "off pending your choice" not in m,
          "live: the reply line promises the fresh window, not the off notice")


def test_message():
    m = G.message(_on(LIVE), ok_why="ok")
    for need in ("conductor/log.md", "./publish", "instantly",
                 "seat_restart.py request --seat BENCH", "--fresh", "--reason goodbye",
                 "nothing you send is lost", "REFUSED"):
        check(need in m, "the close-out names %r" % need)
    off = json.loads(json.dumps(LIVE))
    off["seat_restart"]["seats"]["BENCH"]["enabled"] = False
    m = G.message(off, ok_why="ok")
    check("seat_restart.py request" not in m and "stays open" in m,
          "seat_restart off for BENCH -> close-out without a restart, window stays open")
    m = G.message({}, ok_why="ok")
    check("seat_restart.py request" not in m and "UNREADABLE" in m, "schedule unreadable -> no restart, said loudly")


def run(prompt, env_seat="BENCH", name="CONDUCTOR", schedule=None):
    env = dict(os.environ)
    env.pop("RIMFLOW_SEAT", None)
    env.pop("RM_ROLE_UNIT", None)       # the Conductor window's view, even when a launched run tests (a role run prints nothing)
    env["AGENT_SEAT"] = env_seat
    env["CONDUCTOR_GOODBYE_SESSION_NAME"] = name               # test seam: no real session file is read
    if schedule:
        env["CONDUCTOR_GOODBYE_SCHEDULE"] = schedule            # test seam: the schedule path
    p = subprocess.run([sys.executable, str(HOOK)], input=json.dumps({"prompt": prompt}), capture_output=True,
                       text=True, env=env, timeout=30)
    return p.returncode, p.stdout


def test_end_to_end():
    rc, out = run("Good night!")
    check(rc == 0 and "GOODBYE" in out and "seat_restart.py request --seat BENCH" in out,
          "e2e: 'Good night!' prints the close-out ending in the restart request (live schedule)")
    onp = os.path.join(tempfile.mkdtemp(), "on.json")
    with open(onp, "w") as f:
        json.dump(_on(LIVE), f)
    rc, out = run("Good night!", schedule=onp)
    check(rc == 0 and "GOODBYE" in out and "seat_restart.py request" in out,
          "e2e: with the BENCH restart switched on, 'Good night!' ends in the request")
    rc, out = run("goodbye to the old pipe system")
    check(rc == 0 and [l for l in out.splitlines() if l] and all(l.startswith("OWED ") for l in out.splitlines() if l),
          "e2e: 'goodbye to the old pipe system' prints only the OWED line (%r)" % out[:120])
    rc, out = run("bye", env_seat="FOUNDRY")
    check(rc == 0 and out == "", "e2e: FOUNDRY saying bye prints nothing")
    p = subprocess.run([sys.executable, str(HOOK)], input="not json", capture_output=True, text=True, timeout=30)
    check(p.returncode == 0 and p.stdout == "", "e2e: unreadable hook input -> silent, exit 0")
    # review P1-7: unidentified window -> a diagnostic only, no ledger or publish steps
    rc, out = run("goodbye", name="__UNREADABLE__")
    check(rc == 0 and "UNMEASURED" in out and "cli.py note" not in out and "./publish" not in out
          and "seat_restart.py request" not in out, "e2e: unidentified window -> diagnostic, no close-out (%r)" % out[:160])
    # review P2-8: schedule unreadable -> the close-out WITHOUT a restart, reached through main()
    rc, out = run("goodbye", schedule="/nonexistent/dispatcher_schedule.json")
    check(rc == 0 and "UNREADABLE" in out and "NO restart" in out and "seat_restart.py request" not in out,
          "e2e: schedule unreadable -> close-out, NO restart, said loudly (%r)" % out[:160])


def test_his_goodbye_asks_for_the_restart_by_program():
    calls = []
    on = _on(LIVE)
    check(G.fire(on, 4242, spawn=lambda argv, **kw: calls.append((argv, kw))) and len(calls) == 1,
          "a goodbye starts the request itself, once")
    argv, kw = calls[0]
    check(all(w in argv for w in ("request", "GOODBYE", "--fresh", "--now", "4242")),
          "the request is a fresh GOODBYE of this window (%s)" % argv)
    check(any(os.path.basename(w) == "seat_restart.py" for w in argv)
          and "--seat" in argv and argv[argv.index("--seat") + 1:argv.index("--seat") + 2] == ["BENCH"],
          "the request targets seat_restart.py for --seat BENCH (%s)" % argv)
    check(kw.get("start_new_session") is True, "the request outlives the window that it ends")
    off = json.loads(json.dumps(on))
    off["seat_restart"]["seats"]["BENCH"]["enabled"] = False
    for sch, pid, why in ((off, 4242, "restart off"), ({}, 4242, "no schedule"), (on, None, "no window process")):
        check(not G.fire(sch, pid, spawn=lambda *a, **k: calls.append(1)) and len(calls) == 1, "%s: nothing is started" % why)
    os.environ["CONDUCTOR_GOODBYE_SESSION_NAME"] = "CONDUCTOR"
    try:
        check(G._window_pid() is None, "a test's window is never the live one")
    finally:
        del os.environ["CONDUCTOR_GOODBYE_SESSION_NAME"]

    real_fire = G.fire
    with tempfile.TemporaryDirectory() as td:
        log_path = os.path.join(td, "request.log")

        def run_main(prompt, seat="BENCH", sf={"name": "CONDUCTOR"}):
            fired, out = [], io.StringIO()
            env = {k: v for k, v in os.environ.items()
                   if not k.startswith("CONDUCTOR_GOODBYE_") and k not in ("RIMFLOW_SEAT", "RM_ROLE_UNIT")}
            env["AGENT_SEAT"] = seat
            with patch.dict(os.environ, env, clear=True), \
                    patch.object(sys, "stdin", io.StringIO(json.dumps({"prompt": prompt}))), \
                    patch.object(G, "_load_schedule", return_value=on), \
                    patch.object(G, "_session_file", return_value=sf), \
                    patch.object(G, "_window_pid", return_value=4242), \
                    patch.object(G, "REQUEST_LOG", log_path), \
                    patch.object(G, "fire", side_effect=lambda s, p: real_fire(s, p, spawn=lambda a, **k: fired.append((a, k)))), \
                    patch.object(G, "send_restart", return_value=None), \
                    patch.object(G, "restart_notice", return_value=None), \
                    patch.object(G, "owed_reading", return_value=("OWED 0", {})), \
                    patch.object(G, "untracked_lines", return_value=[]), \
                    contextlib.redirect_stdout(out):
                rc = G.main()
            return rc, out.getvalue(), fired

        rc, out, fired = run_main("Good night!")
        check(rc == 0 and len(fired) == 1 and "4242" in fired[0][0] and "already asked for the restart" in out,
              "main() on a Conductor goodbye spawns the restart request once with pid 4242 (%d; %r)" % (len(fired), out[:120]))
        for label, kw in (("non-goodbye message", {"prompt": "goodbye to the old pipe system"}),
                          ("non-BENCH seat", {"prompt": "bye", "seat": "FOUNDRY"}),
                          ("unreadable window", {"prompt": "goodbye", "sf": None})):
            rc, _out, fired = run_main(**kw)
            check(rc == 0 and fired == [], "main() on %s never fires a restart (%d)" % (label, len(fired)))


def test_wired():
    with open(ROOT / ".claude/settings.json", encoding="utf-8") as f:
        s = json.load(f)
    cmds = [h.get("command", "") for blk in s["hooks"].get("UserPromptSubmit", []) for h in blk.get("hooks", [])]
    check(any("conductor_goodbye.py" in c for c in cmds), "settings.json runs conductor_goodbye.py on UserPromptSubmit")


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
            except Exception as e:  # noqa: BLE001
                import traceback
                traceback.print_exc()
                check(False, "%s raised %s: %s" % (name, type(e).__name__, e))
    print("\n%s: %d failure(s)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    sys.exit(1 if FAILS else 0)
