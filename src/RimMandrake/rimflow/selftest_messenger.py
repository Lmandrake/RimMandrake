#!/usr/bin/env python3
"""selftest_messenger.py: the owner's messenger window (RIMMANDRAKE_BUILD_OWNER_MESSAGE_DOOR_CONDUCTOR_BUSY_OR_OVER_CONTEXT;
page design/specs/2026-12-03-owner-messenger-window/boundary.md; the open verb:
RIMMANDRAKE_ADD_MESSENGER_OPEN_VERB_HE_OPENS_FILES_THERE).

No check runs a real status, stop or open command: each one gets a fake runner, and its state folders are temporary.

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



def _ps_script(argv):
    """-> the PowerShell script of an opener call (its -EncodedCommand decoded), or None."""
    import base64
    if not argv or not os.path.basename(argv[0]).lower().startswith("powershell") or "-EncodedCommand" not in argv:
        return None
    return base64.b64decode(argv[argv.index("-EncodedCommand") + 1]).decode("utf-16-le")


def _ps_quoted(s):
    return "'" + s.replace("'", "''") + "'"


def t_messenger_open_shows_it():
    import messenger as M
    import owner_door as OD
    # messenger-open-shows-it
    fresh()
    os.environ["WSL_DISTRO_NAME"] = "Ubuntu"
    d = tempfile.mkdtemp(prefix="messenger_open_")
    os.makedirs(os.path.join(d, "a folder"))
    for name in ("page one.md", "notes.markdown", "notes.txt", "view.html", "it's.md", "x'; Remove-Item C:\\ -Recurse; '.md"):
        with open(os.path.join(d, name), "w") as f:
            f.write("x")
    before = sorted(os.listdir(d))
    n_door = len(OD.lines()[0])
    unc = lambda p: "\\\\wsl.localhost\\Ubuntu" + p.replace("/", "\\")

    import open_front as OF

    def one(target, **kw):
        r = Runner(out=OF.FAKE_ANSWER)
        rc, text = M.open_target(target, run=r, **kw)
        return rc, text, r.calls

    # a known page name, from the code that owns its path; any letter case
    rc, text, calls = one("fleet", exists=lambda p: True)
    sc = _ps_script(calls[0]) if len(calls) == 1 else None
    win = "D:\\ClaudeWork\\augur\\dashboard\\FLEET_NOW.md"
    check(rc == 0 and sc is not None and _ps_quoted("C:\\Program Files\\Typora\\Typora.exe") in sc
          and _ps_quoted('"%s"' % win) in sc
          and "Start-Process" in sc and text.startswith("READ AT 2026-12-03 10:15:00 PST") and win in text,
          "messenger-open-shows-it (fleet opens FLEET_NOW.md in Typora)", (rc, text, sc))
    rc, text, calls = one("FLEET", exists=lambda p: True)
    sc = _ps_script(calls[0]) if len(calls) == 1 else None
    check(rc == 0 and sc is not None and "D:\\ClaudeWork\\augur\\dashboard\\FLEET_NOW.md" in sc and M.TYPORA in sc,
          "messenger-open-shows-it (FLEET, any letter case, opens FLEET_NOW.md in Typora)", (rc, text, sc))
    # WSL paths for both Markdown extensions, including a name with spaces
    for name in ("page one.md", "notes.markdown"):
        q = os.path.join(d, name)
        rc, text, calls = one(q)
        sc = _ps_script(calls[0]) if len(calls) == 1 else None
        check(rc == 0 and sc is not None and _ps_quoted('"%s"' % unc(q)) in sc and M.TYPORA in sc,
              "messenger-open-shows-it (%s opens in Typora)" % name, (rc, text, sc))
    p = os.path.join(d, "page one.md")
    # a Windows path: read as its /mnt form, opened by its Windows form
    seen = []
    rc, text, calls = one("D:/ClaudeWork/augur/dashboard/FLEET_NOW.md",
                          exists=lambda q: seen.append(q) or True)
    sc = _ps_script(calls[0]) if len(calls) == 1 else None
    check(rc == 0 and seen and seen[0] == "/mnt/d/ClaudeWork/augur/dashboard/FLEET_NOW.md"
          and sc is not None and win in sc,
          "messenger-open-shows-it (a Windows path)", (seen, sc))
    # a path relative to the clone of messenger.py
    rel = "design/specs/2026-12-03-owner-messenger-window/boundary.md"
    rc, text, calls = one(rel)
    sc = _ps_script(calls[0]) if len(calls) == 1 else None
    check(rc == 0 and sc is not None and unc(os.path.join(REPO, rel)) in sc,
          "messenger-open-shows-it (a path relative to the clone)", (rc, text, sc))
    # any other file, and a folder: Explorer through open_front (the file selected in its folder)
    for q, arg in ((os.path.join(d, "notes.txt"), '/select,"%s"' % unc(os.path.join(d, "notes.txt"))),
                   (os.path.join(d, "a folder"), unc(os.path.join(d, "a folder")))):
        rc, text, calls = one(q)
        sc = _ps_script(calls[0]) if len(calls) == 1 else None
        check(rc == 0 and sc is not None and ("Start-Process -FilePath 'explorer.exe' -ArgumentList %s" % _ps_quoted(arg))
              in sc and text.startswith("READ AT") and "in Explorer; IN FRONT" in text,
              "messenger-open-shows-it (%s opens in Explorer, in front)" % os.path.basename(q), (rc, text, sc and sc[-400:]))
    # an .html file and a web address: chrome.exe by name, never Edge
    rc, text, calls = one(os.path.join(d, "view.html"))
    sc = _ps_script(calls[1]) if len(calls) == 2 else None      # the first call looks for a window that shows it already
    check(rc == 0 and sc is not None and "chrome.exe" in sc and "msedge" not in sc.lower()
          and unc(os.path.join(d, "view.html")) in sc,
          "messenger-open-shows-it (an .html file opens in chrome.exe)", (rc, text, sc))
    rc, text, calls = one("https://github.com/x/y?a=1&b=2")
    sc = _ps_script(calls[0]) if len(calls) == 1 else None
    check(rc == 0 and sc is not None and "chrome.exe" in sc and _ps_quoted('--new-window "https://github.com/x/y?a=1&b=2"') in sc
          and "msedge" not in sc.lower(),
          "messenger-open-shows-it (a web address opens in chrome.exe)", (rc, text, sc))
    # his text reaches the opener as data only
    for name in ("it's.md", "x'; Remove-Item C:\\ -Recurse; '.md"):
        q = os.path.join(d, name)
        rc, text, calls = one(q)
        sc = _ps_script(calls[0]) if len(calls) == 1 else None
        start = [ln for ln in (sc or "").splitlines() if "Start-Process" in ln]
        check(rc == 0 and sc is not None and _ps_quoted('"%s"' % unc(q)) in sc and len(start) == 1
              and start[0].count("'") == M.TYPORA.count("'") + 4 + 2 * unc(q).count("'") + 8,
              "messenger-open-shows-it (a quote in a path stays inside its PowerShell string: %r)" % name, sc)
    rc, text, calls = one("-ExecutionPolicy")
    check(rc == M.REFUSED and calls == [], "messenger-open-shows-it (a target that starts with a dash is refused)",
          (rc, text, calls))
    rc, text, calls = one("https://x.example/a'b")
    check(rc != 0 and calls == [], "messenger-open-shows-it (a web address with a quote is refused)", (rc, text, calls))
    # it changes nothing
    check(sorted(os.listdir(d)) == before and len(OD.lines()[0]) == n_door,
          "messenger-open-shows-it (it changes nothing: no file, no door line)", sorted(os.listdir(d)))
    # A started opener can still fail to put a measured window in front.
    behind = json.loads(OF.FAKE_ANSWER)
    behind.update({"raise": "failed", "fg": {"h": 2, "title": "Conductor"}})
    unseen = dict(behind, window=None)
    unseen["raise"] = "none"
    for result, message in ((behind, "NOT IN FRONT"), (unseen, "COULD NOT LOOK")):
        rc, text = M.open_target(p, run=Runner(out=json.dumps(result)))
        check(rc == 1 and text.startswith("READ AT 2026-12-03 10:15:00 PST") and message in text,
              "messenger-open-shows-it (%s exits 1 under the reading time)" % message, (rc, text))
    # the opener's own failure is shown, not hidden
    r = Runner(out="Start-Process : This command cannot be run", rc=1)
    rc, text = M.open_target(p, run=r)
    check(rc == 1 and "cannot be run" in text and text.startswith("READ AT"),
          "messenger-open-shows-it (an opener that fails says so)", text)
    with open(os.path.join(HERE, "roles", "messenger.md"), encoding="utf-8") as f:
        open_role = f.read().split("**Open a file or page on his screen.**", 1)[-1].split("## Anything else", 1)[0]
    check("COULD NOT OPEN" in open_role,
          "messenger-open-shows-it (the role tells him about an opener failure)")
    # the command line
    r3 = subprocess.run([sys.executable, os.path.join(HERE, "messenger.py"), "open"],
                        capture_output=True, text=True, env=dict(os.environ), timeout=60)
    check(r3.returncode == M.REFUSED and "fleet" in r3.stdout,
          "messenger-open-shows-it (open with no target is refused and names the pages)", r3.stdout)
    fake = os.environ["MESSENGER_FAKE_OPENER"]
    before = read_opener_calls(fake)
    r3 = subprocess.run([sys.executable, os.path.join(HERE, "messenger.py"), "open", *p.split(" ")],
                        capture_output=True, text=True, env=dict(os.environ), timeout=60)
    calls = read_opener_calls(fake)[len(before):]
    script = _ps_script(calls[0]) if len(calls) == 1 else None
    check(r3.returncode == 0 and script is not None and _ps_quoted('"%s"' % unc(p)) in script,
          "messenger-open-shows-it (the CLI joins a path split across arguments)", r3.stdout + r3.stderr)


def read_opener_calls(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f]



def t_messenger_open_names_from_their_owners():
    import messenger as M
    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
    import pages_index
    import delegated_digest
    import detached_helper
    # messenger-open-names-from-their-owners
    for k, (_, winp, _) in pages_index.KEPT.items():
        got = M.page_path(k)
        check(got == M.to_wsl(winp), "messenger-open-names-from-their-owners (%s from pages_index.KEPT)" % k, got)
    check(M.page_path("log") == detached_helper.conductor_log_path(),
          "messenger-open-names-from-their-owners (log from detached_helper)", M.page_path("log"))
    d = tempfile.mkdtemp(prefix="messenger_digest_")
    for n in ("delegated_digest_2026-12-01.md", "delegated_digest_2026-12-03.md",
              "delegated_digest_2026-12-04.FAILED.md", "other_2026-12-09.md"):
        with open(os.path.join(d, n), "w") as f:
            f.write("x")
    old = delegated_digest.OUT_DIR
    delegated_digest.OUT_DIR = d
    try:
        got = M.page_path("digest")
        check(got == os.path.join(d, "delegated_digest_2026-12-03.md"),
              "messenger-open-names-from-their-owners (digest: the newest delegated_digest_<date>.md)", got)
        delegated_digest.OUT_DIR = tempfile.mkdtemp(prefix="messenger_nodigest_")
        r = Runner()
        rc, text = M.open_target("digest", run=r)
        check(rc == 1 and "COULD NOT FIND" in text and r.calls == [],
              "messenger-open-names-from-their-owners (no digest yet: COULD NOT FIND)", text)
    finally:
        delegated_digest.OUT_DIR = old
    src = open(os.path.join(HERE, "messenger.py"), encoding="utf-8").read()
    check(not any(w in src for w in ("CODEBASE_NOW", "FLEET_NOW", "conductor/log.md", "delegated_digest_2")),
          "messenger-open-names-from-their-owners (messenger.py writes no path of a name)")
    check(all(k in M.PAGES for k in ("codebase", "fleet", "digest", "log")),
          "messenger-open-names-from-their-owners (the four names of the brief)", sorted(M.PAGES))


def t_messenger_open_could_not_find():
    import messenger as M
    import owner_door as OD
    # messenger-open-could-not-find
    fresh()
    for target in ("/mnt/d/no/such/file.md", "D:\\no\\such\\file.md", "no_such_page_word"):
        r = Runner()
        rc, text = M.open_target(target, run=r)
        check(rc == 1 and r.calls == [] and text.startswith("READ AT 2026-12-03 10:15:00 PST")
              and "COULD NOT FIND" in text and all(k in text for k in ("codebase", "fleet", "digest", "log"))
              and (target in text or M.to_wsl(target) in text),
              "messenger-open-could-not-find (%s)" % target, text)
    r3 = subprocess.run([sys.executable, os.path.join(HERE, "messenger.py"), "open", "/mnt/d/no/such/x.md"],
                        capture_output=True, text=True, env=dict(os.environ), timeout=60)
    check(r3.returncode == 1 and r3.stdout.startswith("READ AT") and "COULD NOT FIND" in r3.stdout,
          "messenger-open-could-not-find (on the command line)", r3.stdout + r3.stderr)


def t_messenger_open_never_opens_under_test():
    import messenger as M
    import test_process
    # messenger-open-never-opens-under-test
    fresh()
    d = tempfile.mkdtemp(prefix="messenger_noopen_")
    md = os.path.join(d, "x.md")
    with open(md, "w") as f:
        f.write("x")
    real = M.subprocess.run
    started = []

    def spy(argv, **kw):
        if argv and argv[0] != "date":
            started.append(argv)
        return real(argv, **kw) if argv and argv[0] == "date" else subprocess.CompletedProcess(argv, 0, "", "")
    fake = os.environ.pop("MESSENGER_FAKE_OPENER")
    M.subprocess.run = spy
    try:
        rc, text = M.open_target(md)                    # no fake opener given, none named: refused, nothing starts
    finally:
        M.subprocess.run = real
        os.environ["MESSENGER_FAKE_OPENER"] = fake
    check(test_process.under_test() and rc == 1 and started == [] and "test process" in text,
          "messenger-open-never-opens-under-test (in a test, with no fake opener, nothing starts)", (rc, text, started))
    n0 = len(open(fake).read().splitlines()) if os.path.exists(fake) else 0
    r = subprocess.run([sys.executable, os.path.join(HERE, "messenger.py"), "open", md],
                       capture_output=True, text=True, env=dict(os.environ), timeout=60)
    got = open(fake).read().splitlines()[n0:] if os.path.exists(fake) else []
    check(r.returncode == 0 and len(got) == 1 and json.loads(got[0])[0] == M.POWERSHELL,
          "messenger-open-never-opens-under-test (the command line in a test records its opener, never runs it)",
          (r.returncode, r.stdout, got))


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
    check(g("Bash", "python3 %s open fleet" % me)[0] and g("Bash", "python3 %s open 'D:\\x (y)\\a b.md'" % me)[0],
          "messenger-guard-allows-only-its-tool (its open verb, a path in single quotes)")
    for bad in ("python3 %s open fleet; calc.exe" % me, "python3 %s open fleet && explorer.exe" % me,
                "powershell.exe Start-Process notepad.exe", "/mnt/c/Program\\ Files/Typora/Typora.exe x.md",
                "ls -la", ok_cmd + "; rm -rf /", ok_cmd + " && ./pipe on all", "python3 /tmp/messenger.py status games",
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
    out = M.stop_hook({"transcript_path": tx, "stop_hook_active": False}, kill=killed.append, window=lambda: 4242,
                      held=lambda pid: None)
    check(out is None and not killed and not os.path.exists(M.flag_path()), "messenger-restarts-small (under: nothing)")
    write_tx(M.RESTART_TOKENS + 10)
    out = M.stop_hook({"transcript_path": tx, "stop_hook_active": False}, kill=killed.append, window=lambda: 4242,
                      held=lambda pid: None)
    check(isinstance(out, dict) and out.get("decision") == "block" and os.path.exists(M.flag_path()) and not killed,
          "messenger-restarts-small (over: one last line to him, the flag)", out)
    out = M.stop_hook({"transcript_path": tx, "stop_hook_active": True}, kill=killed.append, window=lambda: 4242,
                      held=lambda pid: None)
    check(out is None and killed == [4242], "messenger-restarts-small (then the window ends)", killed)
    # design/specs/2026-12-29-unsent-draft/boundary.md: text that he has not sent holds the messenger's restart too
    del killed[:]
    out = M.stop_hook({"transcript_path": tx, "stop_hook_active": True}, kill=killed.append, window=lambda: 4242,
                      held=lambda pid: "unsent text")
    check(out is None and not killed and not os.path.exists(M.flag_path()),
          "messenger-keeps-an-unsent-draft (text before the end: no kill, the flag goes)", killed)
    out = M.stop_hook({"transcript_path": tx, "stop_hook_active": False}, kill=killed.append, window=lambda: 4242,
                      held=lambda pid: "unsent text")
    check(out is None and not os.path.exists(M.flag_path()), "messenger-keeps-an-unsent-draft (no word of a restart)", out)
    import seat_draft as SD
    sent, saves, real = [], [], SD.save_window
    SD.save_window = lambda *a: saves.append(a)
    try:
        for why, want in (("he typed in the window 3 s ago", []), (None, [4242])):
            open(M.flag_path(), "w").close()
            M.end_window(4242, tx, hold=lambda p, t: (why, dict(SD.EMPTY), None), kill=lambda p, s: sent.append(p), wait_s=0)
            check(sent == want and os.path.exists(M.flag_path()) is (why is None) and len(saves) == len(want),
                  "messenger-keeps-an-unsent-draft (read again before the signal, and saved: %s)" % why, (sent, saves))
    finally:
        SD.save_window = real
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
    os.remove(os.path.join(home, "runs"))
    with open(stub, "w") as f:
        f.write('#!/bin/bash\necho RUN >> "$MESSENGER_HOME/runs"\n'
                'touch "$MESSENGER_HOME/restart.flag"\nexit 143\n')
    p = subprocess.run(["bash", loop, stub], capture_output=True, text=True, timeout=10,
                       env=dict(os.environ, SHELL="/bin/false"))
    with open(os.path.join(home, "runs")) as f:
        runs = f.read().splitlines()
    check(runs == ["RUN"] * 3 and p.returncode == 0 and not os.path.exists(M.flag_path()),
          "messenger-restarts-small (three quick restarts stop the loop)", (runs, p.returncode))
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
    # its home is trusted before the first launch, so the first window registers (polish line of 2026-12-03)
    cj = os.environ["MESSENGER_CLAUDE_JSON"]
    with open(cj, "w") as f:
        json.dump({"projects": {"/other": {"hasTrustDialogAccepted": False, "x": 1}}, "keep": [1, 2]}, f)
    h2 = tempfile.mkdtemp(prefix="messenger_trust_")
    M.install_home(h2)
    cfg = json.load(open(cj))
    check(cfg["projects"].get(os.path.abspath(h2), {}).get("hasTrustDialogAccepted") is True
          and cfg["projects"]["/other"] == {"hasTrustDialogAccepted": False, "x": 1} and cfg["keep"] == [1, 2],
          "messenger-tile-is-small (install-home marks its home trusted and keeps every other key)", cfg)
    m0 = os.stat(cj).st_mtime_ns
    check(M.trust_home(h2) is False and os.stat(cj).st_mtime_ns == m0,
          "messenger-tile-is-small (a trusted home is not written again)")
    gone = os.path.join(tempfile.mkdtemp(prefix="messenger_nocfg_"), ".claude.json")
    got = M.trust_home(h2, path=gone)
    check(getattr(got, "kind", None) == "could_not_look" and not os.path.exists(gone),
          "messenger-tile-is-small (no config: COULD NOT LOOK, nothing is made)", str(got))
    bad = os.path.join(tempfile.mkdtemp(prefix="messenger_badcfg_"), ".claude.json")
    with open(bad, "w") as f:
        json.dump({"projects": []}, f)
    got = M.trust_home(h2, path=bad)
    check(getattr(got, "kind", None) == "failed" and json.load(open(bad)) == {"projects": []},
          "messenger-tile-is-small (a config of another shape: FAILED, left as it was)", str(got))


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
        ("messenger.py", "        if ext in MARKDOWN:", "        if False:", "markdown opens with show.sh"),
        ("messenger.py", 'MARKDOWN = (".md", ".markdown")', 'MARKDOWN = (".md",)',
         ".markdown opens with show.sh"),
        ("messenger.py", "if not wsl or not exists(wsl):", "if not wsl:", "a missing path goes to the opener"),
        ("messenger.py", "name = target.lower()", "name = target", "a page name in capitals is not known"),
        ("messenger.py", "return max(days, key=os.path.basename)", "return min(days, key=os.path.basename)",
         "digest opens the oldest digest"),
        ("messenger.py", 'if target.startswith("-"):', 'if False:', "a target that starts with a dash reaches the opener"),
        ("messenger.py", "    trust_home(home)\n", "\n", "install-home leaves its home untrusted"),
        ("messenger.py", "    if not test_process.under_test():", "    if True:", "a test reaches the real opener"),
        ("folder_trust.py", 'entry["hasTrustDialogAccepted"] = True', 'cfg = {"projects": {os.path.abspath(home): '
         '{"hasTrustDialogAccepted": True}}}', "the trust write drops every other key"),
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
    # no check writes Claude Code's real config (install-home marks its home trusted there)
    os.environ["MESSENGER_CLAUDE_JSON"] = os.path.join(tempfile.mkdtemp(prefix="messenger_cfg_"), ".claude.json")
    # no check, and no command line that a check starts, opens a window on his screen (a Typora window named x.md
    # opened on his desktop on 2026-12-04 from a planted fault of this selftest): every opener call is recorded here
    os.environ["MESSENGER_FAKE_OPENER"] = os.path.join(tempfile.mkdtemp(prefix="messenger_opener_"), "calls.jsonl")
    if "--mutants" in argv:
        sys.path.insert(0, HERE)
        return mutants()
    sys.path.insert(0, HERE)
    import messenger as M
    # messenger-open-never-opens-under-test: first, before any check can start a command line that opens
    if M._opener() is subprocess.run:
        check(False, "messenger-open-never-opens-under-test (the opener in a test is the real one: no check runs, "
                     "so none opens a window on his screen)")
        return 1
    for t in (t_messenger_status_carries_its_time, t_messenger_stop_list_only, t_messenger_refuses_and_doors,
              t_messenger_open_shows_it, t_messenger_open_names_from_their_owners, t_messenger_open_could_not_find,
              t_messenger_open_never_opens_under_test,
              t_messenger_guard_allows_only_its_tool, t_messenger_restarts_small, t_messenger_tile_is_small):
        t()
    print("%d failed" % len(FAILS) if FAILS else "all passed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
