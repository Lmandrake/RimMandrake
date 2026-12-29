#!/usr/bin/env python3
"""messenger.py: the only tool of the owner's messenger window, and its two hooks.

Item RIMMANDRAKE_BUILD_OWNER_MESSAGE_DOOR_CONDUCTOR_BUSY_OR_OVER_CONTEXT (the open verb:
RIMMANDRAKE_ADD_MESSENGER_OPEN_VERB_HE_OPENS_FILES_THERE); page design/specs/2026-12-03-owner-messenger-window/boundary.md;
role roles/messenger.md; checks selftest_messenger.py.
The messenger is a small Sonnet window that he can type to at any time (its own tile and Remote Control session). It
does four things and nothing else, and decides nothing. The Conductor stays the only voice to him for decisions.

    messenger.py status <name> [arg]      run one status program now; print its output whole under its reading time
                                          names: pipe-show [Mod], pipe-why <Mod>, acct, games, show <ID>,
                                          queue [SEAT] [--owed|--all], helpers
    messenger.py door --said "<words>"    write his words, whole, through the owner door (owner_door.py)
    messenger.py stop <name> <arg>... --said "<words>"   one urgent stop of his, with his words (or the Conductor's
                                          order: --per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM --why "<text>"):
                                          pipe-off <target>, pipe-stop <target> [--at-easy-spot|--kill|--write-now],
                                          game <up|down|loading|deploying|going-down>, bridge <conductor|free>
    messenger.py open <name or path>      open one file, folder or web page on his screen; changes nothing
                                          names: PAGES (fleet, digest, log, and the pages_index pages);
                                          a path: Windows, WSL, or relative to this clone; or an http(s) address
    messenger.py <anything else> --said "<words>"        refused; his words go through the door
    messenger.py install-home [--home DIR]               write the window's home: CLAUDE.md (the role) and its hooks,
                                                         and mark the home trusted in Claude Code's config
    messenger.py hook-guard | hook-stop                  the window's PreToolUse and Stop hooks (read stdin JSON)

Exit 0 done; 1 the program failed or could not look; 3 refused (outside the list).
"""
import glob
import json
import os
import re
import shlex
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
ME = os.path.abspath(__file__)
ROLE = os.path.join(HERE, "roles", "messenger.md")
import owner_door as OD  # noqa: E402
from folder_trust import claude_json, trust_home  # noqa: E402

REFUSED = 3
PY = sys.executable
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
import time_budget  # noqa: E402
# budget: class=call
CMD_S = time_budget.CALL_S      # a hung status or stop program holds his messenger turn
# The messenger window ends after a turn past this many context tokens, and its loop starts a fresh one.
# danger: a messenger window that is slow to answer, or that closes in the middle of his questions: the failure this
# item answers (the Conductor window at 483k tokens on 2026-12-03, his words on this item's ledger event). A fresh
# messenger's own context is UNMEASURED until its first live session; the Conductor sets this again from that reading.
RESTART_TOKENS = 100_000
WINDOW = "MESSENGER"        # the title of its Windows Terminal window, and the seat name of a saved draft

MOD = r"[A-Za-z0-9][A-Za-z0-9_.:\-]{0,119}"
STATUS = {   # name: (argv, the pattern of each extra argument, the most extra arguments)
    "pipe-show": (["./pipe", "show"], MOD, 1),
    "pipe-why": (["./pipe", "why"], MOD, 1),
    "acct": (["./acct", "status"], None, 0),
    "games": ([PY, "src/RimMandrake/rimflow/game_lock.py", "query", "all"], None, 0),
    "show": ([PY, "src/RimMandrake/rimflow/cli.py", "show"], r"[A-Za-z0-9_]{1,120}", 1),
    "queue": ([PY, "src/RimMandrake/rimflow/cli.py", "queue"], r"[A-Z][A-Z0-9_]{0,40}|--owed|--all", 2),
    "helpers": ([PY, "src/RimMandrake/rimflow/detached_helper.py", "status"], None, 0),
}
STOPS = {
    "pipe-off": ["./pipe", "off"],
    "pipe-stop": ["./pipe", "stop"],
    "game": ["./game"],
    "bridge": ["./bridge"],
}
STOP_MODES = ("--at-easy-spot", "--kill", "--write-now")
GAME_STATES = ("up", "down", "loading", "deploying", "going-down")
BRIDGE_TO = ("conductor", "free")
WHY = "messenger.py: his urgent stop, relayed with his words whole"
RULING = "CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM"     # the Conductor's order carries his authority
# The open verb's openers (boundary promise messenger-open-shows-it). Markdown opens in Typora, an .html file or a web
# address in chrome.exe by name (never Edge), anything else in Explorer (the file selected), each through open_front.py,
# which brings the window to the front.
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Utils"))
import open_front as OF  # noqa: E402
TYPORA = OF.TYPORA
POWERSHELL = OF.POWERSHELL
MARKDOWN = (".md", ".markdown")
HTML = (".html", ".htm")
URL = r"https?://[^\s'\"`<>]+"
SHELL_CHARS_OUTSIDE = ";&|<>()$`\n\r"   # what bash acts on outside quotes
SHELL_CHARS_DOUBLE = "$`\\"             # what bash acts on inside double quotes


def home_dir():
    """The window's home, outside the repo, so the project's CLAUDE.md is not loaded (MESSENGER_HOME, else
    <agent storage root>/rimmandrake/messenger)."""
    p = os.environ.get("MESSENGER_HOME")
    if p:
        return p
    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
    from rmpaths import rm_str
    return rm_str("messenger")


def flag_path():
    return os.path.join(home_dir(), "restart.flag")


def _door_cmd():
    return "python3 %s door --said '<his words, whole>'" % ME


def _refuse_and_door(what, said):
    """-> (REFUSED, text). His words, when he gave any, go through the door whole."""
    text = "REFUSED: %s is not on the messenger's list. " % what
    if said and said.strip():
        OD.say(said, who="OWNER", via="MESSENGER")
        return REFUSED, text + "His words went to the Conductor through the door, whole. Tell him so in one line."
    return REFUSED, text + "Write his words through the door: %s" % _door_cmd()


def _run(argv, run):
    """-> (exit code or None, output). None: the program could not run (the cause is the output)."""
    try:
        p = run(argv, cwd=REPO, capture_output=True, text=True, timeout=CMD_S)
        return p.returncode, ((p.stdout or "") + (("\n" + p.stderr) if p.stderr else "")).rstrip("\n")
    except (OSError, subprocess.SubprocessError) as e:
        return None, "%s: %s" % (type(e).__name__, e)


def status(name, args, run=None, said=None):
    """Run one status program of the fixed list now. -> (0, its output whole under the time of the reading), (1, a
    could-not-look line), or (REFUSED, why). A status not on the list writes his words, when given, through the door."""
    run = run or subprocess.run
    if name not in STATUS:
        return _refuse_and_door("the status %r" % name, said)
    argv, pat, most = STATUS[name]
    if len(args) > most or (args and pat is None) or any(not re.fullmatch(pat, a) for a in args):
        return REFUSED, "REFUSED: status %s takes at most %d argument(s) of the form %s; got %r" % (name, most, pat, args)
    at = OD.now_text(date=run)
    rc, out = _run(argv + list(args), run)
    if rc is None:
        return 1, "COULD NOT LOOK at %s by `%s`: %s" % (at, " ".join(a for a in argv if a != PY), out)
    return 0, "READ AT %s by `%s` (exit %d):\n%s" % (at, " ".join(a for a in argv + list(args) if a != PY), rc, out)


def _auth(said, per_ruling=None, why=None):
    """-> the authority flags of a stop: his words, or the Conductor's ruling with the Conductor's text (CLAUDE.md
    §The Conductor speaks with the owner's authority, CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM)."""
    if said and said.strip():
        return {"owner": ["--owner-said", said], "game": ["--said", said]}
    return {"owner": ["--per-ruling", per_ruling, "--why", why], "game": ["--per-ruling", per_ruling, "--why", why]}


def _stop_argv(name, args, auth):
    """-> the argv of one stop, or None when its arguments are not on the list."""
    if name in ("pipe-off", "pipe-stop"):
        target = [a for a in args if not a.startswith("--")]
        modes = [a for a in args if a.startswith("--")]
        if len(target) != 1 or not re.fullmatch(MOD, target[0]) or (modes and name == "pipe-off") \
                or any(m not in STOP_MODES for m in modes) or len(modes) > 1:
            return None
        why = [] if "--why" in auth["owner"] else ["--why", WHY]
        return STOPS[name] + [target[0]] + modes + why + auth["owner"]
    if name == "game":
        return STOPS[name] + auth["game"] + [args[0]] if len(args) == 1 and args[0] in GAME_STATES else None
    if name == "bridge":
        return STOPS[name] + [args[0]] + auth["owner"] if len(args) == 1 and args[0] in BRIDGE_TO else None
    return None


def stop(name, args, said, run=None, per_ruling=None, why=None):
    """One urgent stop of his from the fixed list, with his words, or on the Conductor's order (per_ruling
    CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM with the Conductor's text in why). -> (exit code, text). The Conductor
    hears of it through the door, as a MESSENGER line (the words already ride the stop's own ledger event)."""
    run = run or subprocess.run
    conductor = per_ruling == RULING and bool(why and why.strip())
    if not (said and said.strip()) and not conductor:
        return REFUSED, ("REFUSED: a stop needs his words (--said '<his words>') or the Conductor's order "
                         "(--per-ruling %s --why '<the Conductor's text>')" % RULING)
    if name not in STOPS:
        return _refuse_and_door("the stop %r" % name, said)
    argv = _stop_argv(name, list(args), _auth(said, per_ruling, why))
    if argv is None:
        return _refuse_and_door("the stop %s %s" % (name, " ".join(args)), said)
    at = OD.now_text(date=run)
    rc, out = _run(argv, run)
    shown = " ".join(a for a in argv if a not in (said, why))
    OD.say("The messenger ran the stop `%s` at %s (exit %s). %s" % (
        shown, at, rc, ("His words: %s" % said) if (said and said.strip()) else "The Conductor's order: %s" % why),
        who="MESSENGER", spawn=False)
    if rc is None:
        return 1, "COULD NOT RUN at %s `%s`: %s" % (at, shown, out)
    return (0 if rc == 0 else 1), "RAN AT %s `%s` (exit %d):\n%s" % (at, shown, rc, out)


def door(said):
    if not (said and said.strip()):
        return REFUSED, "REFUSED: nothing to carry: give the words to write through the door in --said '<the words>'"
    rec = OD.say(said, who="OWNER", via="MESSENGER")
    return 0, "WRITTEN through the door at %s (line %s): the Conductor sees it at its next ended turn or wake" % (
        rec["at"], rec["id"])


def other(said, what="this act", run=None):
    return _refuse_and_door(what, said)


# ---------------------------------------------------------------- open: a file or a named page on his screen

def _kept_page(key):
    def path():
        sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
        import pages_index
        return to_wsl(pages_index.KEPT[key][1])
    return path


def _digest_page():
    """The newest delegated_digest_<YYYY-MM-DD>.md that delegated_digest.py wrote (its OUT_DIR), or None."""
    import delegated_digest
    days = [p for p in glob.glob(os.path.join(delegated_digest.OUT_DIR, "delegated_digest_*.md"))
            if re.fullmatch(r"delegated_digest_\d{4}-\d{2}-\d{2}\.md", os.path.basename(p))]
    return max(days, key=os.path.basename) if days else None


def _log_page():
    import detached_helper
    return detached_helper.conductor_log_path()


def _pages():
    """name -> a function that returns the page's path, read from the code that owns it."""
    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
    import pages_index
    pages = {k: _kept_page(k) for k in pages_index.KEPT}
    pages.update(digest=_digest_page, log=_log_page)
    return pages


PAGES = _pages()


def page_path(name):
    """-> the WSL path of a page name (None: the page has no file yet)."""
    return PAGES[name.lower()]()


def to_wsl(p):
    """A Windows path (D:\\x or D:/x) -> /mnt/d/x; a WSL path stays; any other path is relative to this clone."""
    m = re.fullmatch(r"([A-Za-z]):[\\/](.*)", p, re.S)
    if m:
        return "/mnt/%s/%s" % (m.group(1).lower(), m.group(2).replace("\\", "/"))
    if p.startswith("/"):
        return p
    return os.path.join(REPO, p)


def to_windows(p, run=None):
    """A WSL path -> the Windows path that Windows programs open, or None."""
    m = re.fullmatch(r"/mnt/([a-zA-Z])(/.*)?", p, re.S)
    if m:
        return "%s:%s" % (m.group(1).upper(), (m.group(2) or "/").replace("/", "\\"))
    distro = os.environ.get("WSL_DISTRO_NAME")
    if distro:
        return "\\\\wsl.localhost\\%s%s" % (distro, p.replace("/", "\\"))
    rc, out = _run(["wslpath", "-w", p], run or subprocess.run)
    return out.strip() if rc == 0 and out.strip() else None


def _names():
    return ", ".join(sorted(PAGES))


def _opener():
    """The real opener; in a test process (test_process.under_test) a recorder instead: no test ever opens a window on
    his screen (a Typora window named x.md opened on his desktop on 2026-12-04 from a planted fault of the selftest).
    The recorder appends each call to the file in MESSENGER_FAKE_OPENER, or refuses when no file is named."""
    import test_process
    if not test_process.under_test():
        return subprocess.run
    fake = os.environ.get("MESSENGER_FAKE_OPENER")

    def record(argv, **kw):
        if not fake:
            raise test_process.TestLiveEffect("a test process never opens a window on his screen; name a file in "
                                              "MESSENGER_FAKE_OPENER to record the call (%s)" % argv[0])
        with open(fake, "a", encoding="utf-8") as f:
            f.write(json.dumps(argv) + "\n")
        return subprocess.CompletedProcess(argv, 0, stdout=OF.FAKE_ANSWER + "\n", stderr="")
    return record


def open_target(target, run=None, exists=os.path.exists):
    """Open one thing on his screen; change nothing. -> (0, opened), (1, COULD NOT FIND / could not open), or
    (REFUSED, why). The answer starts with READ AT <time>, as the status verbs do. run: a fake for `date`, `wslpath`
    and the opener; with none, the opener is _opener() (never the real one in a test process)."""
    opener = run or _opener()
    run = run or subprocess.run
    target = (target or "").strip()
    if not target:
        return REFUSED, "REFUSED: open needs a page name or a path. Names: %s" % _names()
    if target.startswith("-"):
        return REFUSED, "REFUSED: an open target never starts with a dash: %r" % target
    at = OD.now_text(date=run)
    if re.match(r"https?:", target, re.I):
        if not re.fullmatch(URL, target):
            return REFUSED, "REFUSED at %s: %r is not a plain web address (no space or quote in it)" % (at, target)
        plan, how = OF.plan_win("chrome", target), "chrome.exe"
    else:
        name = target.lower()
        wsl = page_path(name) if name in PAGES else to_wsl(target)
        if not wsl or not exists(wsl):
            return 1, "READ AT %s: COULD NOT FIND %s%s. Known names: %s" % (
                at, ("the page %r (%s)" % (name, wsl or "no file yet")) if name in PAGES else wsl,
                "" if (name in PAGES or wsl == target) else " (from %r)" % target, _names())
        win = to_windows(wsl, run)
        ext = os.path.splitext(wsl)[1].lower()
        if not win or '"' in win:
            return 1, "READ AT %s: COULD NOT OPEN %s: no Windows path for it" % (at, wsl)
        if ext in MARKDOWN:
            plan, how = OF.plan_win("typora", win), "Typora"
        elif ext in HTML:
            plan, how = OF.plan_win("chrome", win), "chrome.exe"
        else:
            plan, how = OF.plan_win("explorer", win, folder=os.path.isdir(wsl)), "Explorer"
    # open_front starts the opener and brings its window to the front (owner, 2026-12-05: a thing shown to him is
    # never sent behind his windows). Its line says IN FRONT, NOT IN FRONT, COULD NOT OPEN or COULD NOT LOOK.
    rc, line = OF.open_planned(plan, run=opener)
    if rc == 0:
        return 0, "READ AT %s: %s" % (at, line.replace(" in %s;" % plan["app"], " in %s;" % how, 1))
    return 1, "READ AT %s: %s" % (at, line if line.startswith(("COULD NOT", "OPENED")) else "COULD NOT OPEN " + line)


# ---------------------------------------------------------------- the window's hooks

def _bash_reads(cmd):
    """-> (the characters bash acts on outside quotes, those inside double quotes), or None when a quote is open."""
    outside, double, q, i = [], [], None, 0
    while i < len(cmd):
        c = cmd[i]
        if q == "'":
            q = None if c == "'" else q
        elif q == '"':
            if c == '"':
                q = None
            else:
                double.append(c)
        elif c in "'\"":
            q = c
        elif c == "\\" and i + 1 < len(cmd) and cmd[i + 1] == "'":
            i += 1                  # the '\'' idiom inside his single-quoted words
        else:
            outside.append(c)
        i += 1
    return None if q else ("".join(outside), "".join(double))


def guard(hook):
    """PreToolUse: -> (allowed, why). Only `python3 <this file> <verb> ...` with no shell text runs."""
    refusal = ("REFUSED by the messenger's guard: this window runs only %s. For a status: status <name>; for his "
               "words: %s; for a stop: stop <name> <arg> --said '<his words>'; to open a file or page: open <name or "
               "'<path>'>. Anything else is the Conductor's: write his words through the door." % (ME, _door_cmd()))
    if (hook or {}).get("tool_name") != "Bash":
        return False, refusal
    cmd = str(((hook or {}).get("tool_input") or {}).get("command") or "")
    reads = _bash_reads(cmd)
    if reads is None:
        return False, refusal
    cmd_outside, cmd_double = reads
    if any(c in cmd_outside for c in SHELL_CHARS_OUTSIDE) or any(c in cmd_double for c in SHELL_CHARS_DOUBLE):
        return False, refusal
    try:
        words = shlex.split(cmd)
    except ValueError:
        return False, refusal
    if len(words) < 3 or os.path.basename(words[0]) not in ("python3", "python") or words[1] != ME:
        return False, refusal
    return True, ""


def stop_hook(hook, kill=None, window=None, held=None):
    """Stop: past RESTART_TOKENS, ask for one last line to him and set the flag; at the next Stop, end the window (its
    loop starts a fresh one). A window whose input box holds unsent text goes on, and the next ended turn asks again
    (draft_hold). -> the hook's JSON answer, or None."""
    import run_end_wake
    flag, tx = flag_path(), hook.get("transcript_path")
    held = held or (lambda pid: draft_hold(pid, tx)[0])
    if hook.get("stop_hook_active") and os.path.exists(flag):
        pid = (window or _window)()
        if pid and held(pid):
            os.remove(flag)
        elif pid:
            (kill or (lambda p: _kill_later(p, tx)))(pid)
        return None
    tokens = run_end_wake.context_tokens(tx)
    if tokens is not None and tokens > RESTART_TOKENS:
        pid = (window or _window)()
        if pid and held(pid):
            return None
        os.makedirs(os.path.dirname(flag), exist_ok=True)
        with open(flag, "w") as f:
            f.write("%d\n" % tokens)
        return {"decision": "block",
                "reason": "This messenger window is past its context line (%d tokens) and restarts now. End with one "
                          "line to him, exactly: \"This messenger window restarts now; open the new MESSENGER session "
                          "to go on.\" Then stop." % tokens}
    return None


def _window():
    import doorbell
    return doorbell.claude_ancestor()


def draft_hold(pid, transcript):
    """-> (why the input box holds this window's restart or None, the reading, when he last sent a message). Page:
    design/specs/2026-12-29-unsent-draft/boundary.md."""
    import seat_draft as SD
    import seat_restart as SR
    sent = (SR.last_human(transcript or "") or (None,))[0]
    r = SD.reading([WINDOW], pid)
    return SD.hold(r, time.time(), sent), r, sent


def _kill_later(pid, transcript):
    """End the window a moment after this hook returns (the reply is already out)."""
    subprocess.Popen([sys.executable, ME, "hook-end", str(int(pid)), transcript or ""], stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


# budget: danger=the signal lands before the Stop hook has returned; ends no work: the kill follows after this wait
def end_window(pid, transcript, hold=None, kill=os.kill, wait_s=2):
    """The input box is read again right before the signal, and what it shows is saved for the next window's home. Held:
    the flag goes, so the window lives on and a later quit of his is no restart."""
    import doorbell
    import seat_draft as SD
    import seat_restart as SR
    time.sleep(wait_s)
    why, r, sent = (hold or draft_hold)(pid, transcript)
    if not why:
        sf = SR.session_file(pid) or {}
        try:
            SD.save_window(doorbell.state_dir(), {"seat": WINDOW, "pid": pid, "cwd": sf.get("cwd") or "",
                                                  "session": sf.get("sessionId") or "unknown"}, r, "messenger restart", sent)
        except OSError as e:
            why = "the draft could not be saved (%s)" % e if r["text"] else None
    if why:
        if os.path.exists(flag_path()):
            os.remove(flag_path())
        return why
    kill(pid, signal.SIGTERM)
    return None


def _unsent_draft():
    """-> the home's lines about a draft that the last messenger window held. An hour after the first launch that showed
    it, it counts as told."""
    import doorbell
    import seat_draft as SD
    got = SD.lines(doorbell.state_dir(), WINDOW, me="messenger home %d" % time.time(), answered=lambda _tx, at: time.time() - at > 3600)
    return "\n".join(got) + "\n\n" if got else ""


def install_home(home=None):
    """Write the window's home: CLAUDE.md (the role, whole) and .claude/settings.json (its two hooks). -> the home."""
    home = home or home_dir()
    os.makedirs(os.path.join(home, ".claude"), exist_ok=True)
    with open(ROLE, encoding="utf-8") as f:
        role = f.read()
    head = ("<!-- written by %s install-home from %s; do not edit here: the next launch writes it again -->\n"
            "This session is a RimMandrake project session: the messenger window. The landing question is answered "
            "(project RimMandrake; do no Lodestar steps). Your one tool: python3 %s\n\n" % (ME, ROLE, ME))
    with open(os.path.join(home, "CLAUDE.md"), "w", encoding="utf-8") as f:
        f.write(head + _unsent_draft() + role)
    settings = {"hooks": {
        "PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "timeout": 20,
                                                   "command": "python3 %s hook-guard" % ME}]}],
        "Stop": [{"hooks": [{"type": "command", "timeout": 30, "command": "python3 %s hook-stop" % ME}]}],
    }}
    with open(os.path.join(home, ".claude", "settings.json"), "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2)
    trust_home(home)
    return home


def _flag(argv, name):
    """-> (the value of `name`, argv without the flag and its value)."""
    if name in argv:
        i = argv.index(name)
        if i + 1 < len(argv):
            return argv[i + 1], argv[:i] + argv[i + 2:]
        return None, argv[:i]
    return None, argv


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    verb, rest = argv[0], argv[1:]
    if verb == "hook-guard":
        try:
            hook = json.loads(sys.stdin.read() or "{}")
        except ValueError:
            hook = {}
        ok, why = guard(hook)
        if ok:
            return 0
        sys.stderr.write(why + "\n")
        return 2
    if verb == "hook-stop":
        try:
            out = stop_hook(json.loads(sys.stdin.read() or "{}"))
        except Exception as e:  # noqa: BLE001 - a hook never breaks the window
            sys.stderr.write("messenger stop hook: %s\n" % e)
            return 0
        if out:
            print(json.dumps(out))
        return 0
    if verb == "hook-end":
        end_window(int(rest[0]), rest[1] if len(rest) > 1 else "")
        return 0
    if verb == "install-home":
        home = rest[rest.index("--home") + 1] if "--home" in rest else None
        home = install_home(home)
        trust = trust_home(home)
        print("messenger home written: %s; trusted in %s: %s" % (
            home, claude_json(), "yes" if trust is True or trust is False else "%s" % trust))
        return 0
    said, rest = _flag(rest, "--said")
    per_ruling, rest = _flag(rest, "--per-ruling")
    why, rest = _flag(rest, "--why")
    try:
        if verb == "status":
            rc, text = status(rest[0], rest[1:], said=said) if rest else (REFUSED, "REFUSED: status needs a name: %s" %
                                                               ", ".join(STATUS))
        elif verb == "door":
            rc, text = door(said)
        elif verb == "open":
            rc, text = open_target(" ".join(rest))
        elif verb == "stop":
            rc, text = stop(rest[0], rest[1:], said, per_ruling=per_ruling, why=why) if rest else (REFUSED, "REFUSED: stop needs a name: %s" %
                                                                   ", ".join(STOPS))
        else:
            rc, text = other(said, what="the act %r" % verb)
    except OD.Unreadable as e:
        rc, text = 1, "COULD NOT LOOK: the owner door: %s" % e
    print(text)
    return rc


if __name__ == "__main__":
    sys.exit(main())
