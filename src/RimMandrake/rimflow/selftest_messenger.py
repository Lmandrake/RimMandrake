#!/usr/bin/env python3
"""selftest_messenger.py: the owner's messenger window (RIMMANDRAKE_BUILD_OWNER_MESSAGE_DOOR_CONDUCTOR_BUSY_OR_OVER_CONTEXT;
page design/specs/2026-12-03-owner-message-door/boundary.md, the messenger promises).

No check runs a real status or stop command: each one gets a fake runner, and its state folders are temporary.

    selftest_messenger.py             the checks. Exit 0 pass, 1 fail
    selftest_messenger.py --mutants   each planted fault must turn the checks red; the unmutated overlay must pass
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
FAILS = []


def check(ok, name, detail=""):
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, (": " + str(detail)) if (detail and not ok) else ""))
    if not ok:
        FAILS.append(name)


def fresh():
    d = tempfile.mkdtemp(prefix="messenger_test_")
    os.environ["RM_DISPATCHER_STATE"] = d
    os.environ.pop("RM_OWNER_DOOR_DIR", None)
    return d


class Runner:
    def __init__(self, out="OUTPUT LINE 1\nOUTPUT LINE 2", rc=0):
        self.calls, self.out, self.rc = [], out, rc

    def __call__(self, argv, **kw):
        if argv and argv[0] == "date":
            return subprocess.CompletedProcess(argv, 0, stdout="2026-12-03 10:15:00 PST\n", stderr="")
        self.calls.append(argv)
        return subprocess.CompletedProcess(argv, self.rc, stdout=self.out, stderr="")


def t_messenger_status_carries_its_time():
    import messenger as M
    import owner_door as OD
    # messenger-status-carries-its-time
    fresh()
    r = Runner(out="pipe line A\n" + "x" * 20000)
    rc, text = M.status("pipe-show", [], run=r)
    check(rc == 0 and r.calls == [["./pipe", "show"]] and text.startswith("READ AT 2026-12-03 10:15:00 PST")
          and ("pipe line A\n" + "x" * 20000) in text, "messenger-status-carries-its-time", text[:200])
    r2 = Runner()
    M.status("games", [], run=r2)
    M.status("games", [], run=r2)
    check(len(r2.calls) == 2 and r2.calls[0][-2:] == ["query", "all"],
          "messenger-status-carries-its-time (each call runs the program again)", r2.calls)
    rc, text = M.status("show", ["RIMMANDRAKE_X"], run=Runner())
    check(rc == 0, "messenger-status-carries-its-time (an item id is taken)", text[:200])
    rc, text = M.status("show", ["X;rm -rf /"], run=Runner())
    check(rc == M.REFUSED, "messenger-refuses-and-doors (a status argument with shell text is refused)", text)



def t_messenger_stop_list_only():
    import messenger as M
    import owner_door as OD
    # messenger-stop-list-only
    st = fresh()
    r = Runner()
    rc, text = M.stop("pipe-off", ["Ignition"], said="stop Ignition now", run=r)
    a = r.calls[0] if r.calls else []
    check(rc == 0 and a[:3] == ["./pipe", "off", "Ignition"] and a[a.index("--owner-said") + 1] == "stop Ignition now",
          "messenger-stop-list-only (pipe off with his words)", a)
    r = Runner()
    M.stop("game", ["down"], said="game down", run=r)
    check(r.calls == [["./game", "--said", "game down", "down"]], "messenger-stop-list-only (game)", r.calls)
    r = Runner()
    M.stop("bridge", ["free"], said="free the bridge", run=r)
    check(r.calls and r.calls[0][:2] == ["./bridge", "free"] and "free the bridge" in r.calls[0],
          "messenger-stop-list-only (bridge)", r.calls)
    r = Runner()
    M.stop("pipe-stop", ["all"], said="stop everything", run=r)
    check(r.calls and r.calls[0][:3] == ["./pipe", "stop", "all"], "messenger-stop-list-only (pipe stop)", r.calls)
    r = Runner()
    rc, text = M.stop("pipe-off", ["Ignition"], said=None, per_ruling=M.RULING, why="Conductor: stop Ignition", run=r)
    a = r.calls[0] if r.calls else []
    check(rc == 0 and a[:3] == ["./pipe", "off", "Ignition"] and "--owner-said" not in a
          and a[a.index("--per-ruling") + 1] == M.RULING and a[a.index("--why") + 1] == "Conductor: stop Ignition",
          "messenger-stop-list-only (the Conductor's order takes the ruling route)", a)
    r = Runner()
    rc, text = M.stop("game", ["down"], said=None, per_ruling="SOME_OTHER_RULING", why="x", run=r)
    check(rc == M.REFUSED and r.calls == [] and M.RULING in text,
          "messenger-stop-list-only (no words and no Conductor order: refused, naming both routes)", text)
    rows, _ = OD.lines()
    check(rows and all(x["who"] == "MESSENGER" for x in rows) and any("stop Ignition now" in x["words"] for x in rows),
          "messenger-stop-list-only (each stop is told to the Conductor through the door, not as his ledger words)",
          rows[:1])



def t_messenger_refuses_and_doors():
    import messenger as M
    import owner_door as OD
    # messenger-refuses-and-doors
    fresh()
    r = Runner()
    rc, text = M.other(said="Please redesign the Pyrelands sky, and launch a builder.", run=r)
    rows, _ = OD.lines()
    check(rc == M.REFUSED and r.calls == [] and len(rows) == 1
          and rows[0]["words"] == "Please redesign the Pyrelands sky, and launch a builder."
          and rows[0]["who"] == "OWNER" and rows[0].get("via") == "MESSENGER",
          "messenger-refuses-and-doors", (rc, rows))
    rc, text = M.stop("rm-everything", ["x"], said="wipe it", run=r)
    rows, _ = OD.lines()
    check(rc == M.REFUSED and r.calls == [] and rows[-1]["words"] == "wipe it",
          "messenger-refuses-and-doors (a stop not on the list)", (rc, rows[-1:]))
    rc, text = M.status("launch", [], run=r)
    check(rc == M.REFUSED and r.calls == [], "messenger-refuses-and-doors (a status not on the list)", text)
    n = len(OD.lines()[0])
    rc, text = M.status("launch", [], run=r, said="Please launch Ignition")
    rows, _ = OD.lines()
    check(rc == M.REFUSED and r.calls == [] and len(rows) == n + 1 and rows[-1]["words"] == "Please launch Ignition",
          "messenger-refuses-and-doors (an unknown status with his words writes them through the door)", rows[-1:])
    r3 = subprocess.run([sys.executable, os.path.join(HERE, "messenger.py"), "status", "launch", "--said", "launch it"],
                        capture_output=True, text=True, env=dict(os.environ), timeout=60)
    rows, _ = OD.lines()
    check(r3.returncode == M.REFUSED and rows[-1]["words"] == "launch it",
          "messenger-refuses-and-doors (the command line passes his words to the status refusal)", r3.stdout)
    rc, text = M.door(said="  his words,\nwhole  ")
    rows, _ = OD.lines()
    check(rc == 0 and rows[-1]["words"] == "  his words,\nwhole  ", "messenger-refuses-and-doors (door keeps the words)")
    r = subprocess.run([sys.executable, os.path.join(HERE, "messenger.py"), "deploy", "--said", "deploy Ignition"],
                       capture_output=True, text=True, env=dict(os.environ), timeout=60)
    rows, _ = OD.lines()
    check(r.returncode == M.REFUSED and rows[-1]["words"] == "deploy Ignition",
          "messenger-refuses-and-doors (an unknown verb on the command line)", r.stdout + r.stderr)



def t_messenger_guard_allows_only_its_tool():
    import messenger as M
    import owner_door as OD
    # messenger-guard-allows-only-its-tool
    me = os.path.join(HERE, "messenger.py")

    def g(tool, cmd=None):
        return M.guard({"tool_name": tool, "tool_input": {"command": cmd} if cmd is not None else {"file_path": "/x"}})
    ok_cmd = "python3 %s status games" % me
    check(g("Bash", ok_cmd)[0], "messenger-guard-allows-only-its-tool (its own call)")
    check(g("Bash", "python3 %s door --said 'stop; now && then'" % me)[0],
          "messenger-guard-allows-only-its-tool (his words may hold any text, quoted)")
    for bad in ("ls -la", ok_cmd + "; rm -rf /", ok_cmd + " && ./pipe on all", "python3 /tmp/messenger.py status games",
                "python3 %s status games > /tmp/x" % me, "bash -c '%s'" % ok_cmd, "python3 %s $(whoami)" % me):
        allowed, why = g("Bash", bad)
        check(not allowed and "door" in why, "messenger-guard-allows-only-its-tool (refuses %r)" % bad, why)
    for tool in ("Edit", "Write", "Read", "Agent", "WebFetch"):
        check(not g(tool)[0], "messenger-guard-allows-only-its-tool (refuses the %s tool)" % tool)



def t_messenger_restarts_small():
    import messenger as M
    import owner_door as OD
    # messenger-restarts-small
    home = tempfile.mkdtemp(prefix="messenger_home_")
    os.environ["MESSENGER_HOME"] = home
    tx = os.path.join(home, "t.jsonl")

    def write_tx(tokens):
        with open(tx, "w") as f:
            f.write(json.dumps({"type": "assistant", "message": {"usage": {"input_tokens": 10,
                                "cache_read_input_tokens": tokens}}}) + "\n")
    killed = []
    write_tx(M.RESTART_TOKENS // 2)
    out = M.stop_hook({"transcript_path": tx, "stop_hook_active": False}, kill=killed.append, window=lambda: 4242)
    check(out is None and not killed and not os.path.exists(M.flag_path()), "messenger-restarts-small (under: nothing)")
    write_tx(M.RESTART_TOKENS + 10)
    out = M.stop_hook({"transcript_path": tx, "stop_hook_active": False}, kill=killed.append, window=lambda: 4242)
    check(isinstance(out, dict) and out.get("decision") == "block" and os.path.exists(M.flag_path()) and not killed,
          "messenger-restarts-small (over: one last line to him, the flag)", out)
    out = M.stop_hook({"transcript_path": tx, "stop_hook_active": True}, kill=killed.append, window=lambda: 4242)
    check(out is None and killed == [4242], "messenger-restarts-small (then the window ends)", killed)
    loop = os.path.join(REPO, "src", "RimMandrake", "Utils", "messenger_loop.sh")
    stub = os.path.join(home, "stub.sh")
    with open(stub, "w") as f:
        f.write("#!/bin/bash\necho RUN >> %s/runs\nif [ ! -f %s/once ]; then touch %s/once; touch %s; exit 143; fi\n"
                "exit 143\n" % (home, home, home, M.flag_path()))
    os.chmod(stub, 0o755)
    os.remove(M.flag_path())
    p = subprocess.run(["bash", loop, stub], capture_output=True, text=True, timeout=60,
                       env=dict(os.environ, SHELL="/bin/false"))
    runs = open(os.path.join(home, "runs")).read().count("RUN")
    check(runs == 2 and p.returncode == 0, "messenger-restarts-small (the loop starts a fresh window once)",
          (runs, p.returncode, p.stdout, p.stderr))
    blocker = os.path.join(home, "a-file")
    with open(blocker, "w") as f:
        f.write("x")
    bad_home = os.path.join(blocker, "home")            # under a file: install-home cannot write it
    os.remove(os.path.join(home, "runs"))
    p = subprocess.run(["bash", loop, stub], capture_output=True, text=True, timeout=60,
                       env=dict(os.environ, SHELL="/bin/false", MESSENGER_HOME=bad_home))
    check(not os.path.exists(os.path.join(home, "runs")) and p.returncode != 0,
          "messenger-restarts-small (a home that cannot be written starts no window)", (p.returncode, p.stdout))



def t_messenger_tile_is_small():
    import messenger as M
    import owner_door as OD
    # messenger-tile-is-small
    me = os.path.join(HERE, "messenger.py")
    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
    import install_wt_seat_profiles as W
    os.environ.setdefault("ANTHROPIC_DEFAULT_SONNET_MODEL", "claude-sonnet-5-5")
    prof, _ = W.build("MESSENGER")
    cl = prof["commandline"]
    mhome = W.SEATS["MESSENGER"][3][0]
    check(("cd %s " % mhome) in cl and "--remote-control 'MESSENGER'" in cl and "messenger_loop.sh" in cl
          and "AGENT_SEAT" not in cl and not os.path.abspath(mhome).startswith(REPO + os.sep)
          and "--model" in cl and "sonnet" in cl.lower(),
          "messenger-tile-is-small", cl)
    check(("mkdir -p %s && cd %s " % (mhome, mhome)) in cl and prof["startingDirectory"] == W.SEAT_CLONES["BENCH"][1],
          "messenger-tile-is-small (the first launch makes its home; the tile starts in a folder that exists)",
          (cl[:200], prof["startingDirectory"]))
    hd = tempfile.mkdtemp(prefix="messenger_install_")
    M.install_home(hd)
    cm = open(os.path.join(hd, "CLAUDE.md"), encoding="utf-8").read()
    sj = json.load(open(os.path.join(hd, ".claude", "settings.json")))
    hooks = json.dumps(sj.get("hooks"))
    role = open(os.path.join(HERE, "roles", "messenger.md"), encoding="utf-8").read()
    check(role.strip() in cm and "hook-guard" in hooks and "hook-stop" in hooks and me in hooks
          and "PreToolUse" in sj["hooks"] and "Stop" in sj["hooks"],
          "messenger-tile-is-small (its home holds the role and both hooks)", hooks[:300])
    check("The Conductor stays the only voice" in role and "decide nothing" in role,
          "messenger-tile-is-small (the role says the Conductor stays the only voice)")


def mutants():
    import selftest_owner_door as SOD
    import shutil
    plants = [
        ("messenger.py", 'return 0, "READ AT %s', 'return 0, "READ %s', "a status answer without its time"),
        ("messenger.py", '"pipe-off": ["./pipe", "off"]', '"pipe-off": ["./pipe", "on"]', "pipe off runs pipe on"),
        ("messenger.py", "    OD.say(said, who=\"OWNER\", via=\"MESSENGER\"", "    0 and OD.say(said, who=\"OWNER\", "
         "via=\"MESSENGER\"", "a refusal does not write the door"),
        ("messenger.py", "if any(c in cmd_outside for c in SHELL_CHARS_OUTSIDE)", "if False", "the guard lets shell text by"),
        ("messenger.py", "tokens > RESTART_TOKENS", "tokens > RESTART_TOKENS * 100", "the restart never comes"),
        ("messenger.py", "return False, refusal", "return True, refusal", "the guard allows other tools"),
    ]
    bad = 0
    for src, old, new, why in [("messenger.py", "", "", "unmutated")] + plants:
        text = open(os.path.join(HERE, src), encoding="utf-8").read()
        if old and old not in text:
            print("FAIL  MUTANT NOT PLANTED (its text is gone): %s: %s" % (src, why))
            bad += 1
            continue
        root = SOD.overlay(src, text.replace(old, new, 1) if old else text)
        try:
            r = subprocess.run([sys.executable, os.path.join(root, SOD.REL, os.path.basename(__file__))],
                               capture_output=True, text=True, timeout=600)
        finally:
            shutil.rmtree(root, ignore_errors=True)
        ok = (r.returncode == 0) == (not old)
        print("%s  mutant %s: %s (exit %d)" % ("PASS" if ok else "FAIL", src, why, r.returncode))
        if not ok and not old:
            print(r.stdout[-1500:] + r.stderr[-1500:])
        bad += 0 if ok else 1
    return 1 if bad else 0


def main(argv):
    if "--mutants" in argv:
        sys.path.insert(0, HERE)
        return mutants()
    sys.path.insert(0, HERE)
    for t in (t_messenger_status_carries_its_time, t_messenger_stop_list_only, t_messenger_refuses_and_doors,
              t_messenger_guard_allows_only_its_tool, t_messenger_restarts_small, t_messenger_tile_is_small):
        t()
    print("%d failed" % len(FAILS) if FAILS else "all passed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
