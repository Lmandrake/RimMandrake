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
                                          names: PAGES (maturation, fleet, digest, log, and the pages_index pages);
                                          a path: Windows, WSL, or relative to this clone; or an http(s) address
    messenger.py <anything else> --said "<words>"        refused; his words go through the door
    messenger.py install-home [--home DIR]               write the window's home: CLAUDE.md (the role) and its hooks,
                                                         and mark the home trusted in Claude Code's config
    messenger.py hook-guard | hook-stop                  the window's PreToolUse and Stop hooks (read stdin JSON)

Exit 0 done; 1 the program failed or could not look; 3 refused (outside the list).
"""
import base64
import glob
import json
import os
import re
import shlex
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
ME = os.path.abspath(__file__)
ROLE = os.path.join(HERE, "roles", "messenger.md")
LOOP = os.path.join(REPO, "src", "RimMandrake", "Utils", "messenger_loop.sh")
import owner_door as OD  # noqa: E402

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
# address in chrome.exe by name (never Edge), anything else with show.sh (Explorer, the file selected).
TYPORA = r"C:\Program Files\Typora\Typora.exe"
POWERSHELL = shutil.which("powershell.exe") or "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
SHOW = os.path.join(REPO, "src", "RimMandrake", "Utils", "show.sh")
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


def _ps(script):
    """-> the argv of one PowerShell script, passed as -EncodedCommand so no text of his is parsed by a shell. The
    progress stream is off: with output redirected, PowerShell writes it as a CLIXML record into the answer."""
    script = "$ProgressPreference = [System.Management.Automation.ActionPreference]::SilentlyContinue; " + script
    return [POWERSHELL, "-NoProfile", "-NonInteractive", "-EncodedCommand",
            base64.b64encode(script.encode("utf-16-le")).decode("ascii")]


def _ps_str(s):
    return "'" + s.replace("'", "''") + "'"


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
        return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")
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
        argv, how, shown = _ps("Start-Process -FilePath chrome.exe -ArgumentList %s" % _ps_str(target)), \
            "chrome.exe", target
    else:
        name = target.lower()
        wsl = page_path(name) if name in PAGES else to_wsl(target)
        if not wsl or not exists(wsl):
            return 1, "READ AT %s: COULD NOT FIND %s%s. Known names: %s" % (
                at, ("the page %r (%s)" % (name, wsl or "no file yet")) if name in PAGES else wsl,
                "" if (name in PAGES or wsl == target) else " (from %r)" % target, _names())
        win = to_windows(wsl, run)
        ext = os.path.splitext(wsl)[1].lower()
        if ext in MARKDOWN + HTML and (not win or '"' in win):
            return 1, "READ AT %s: COULD NOT OPEN %s: no Windows path for it" % (at, wsl)
        if ext in MARKDOWN:
            argv, how = _ps("Start-Process -FilePath %s -ArgumentList %s" % (_ps_str(TYPORA), _ps_str('"%s"' % win))), \
                "Typora"
        elif ext in HTML:
            argv, how = _ps("Start-Process -FilePath chrome.exe -ArgumentList %s" % _ps_str('"%s"' % win)), \
                "chrome.exe"
        else:
            argv, how = [SHOW, wsl], "Explorer (show.sh)"
        shown = win or wsl
    rc, out = _run(argv, opener)
    if rc is None:
        return 1, "READ AT %s: COULD NOT OPEN %s in %s: %s" % (at, shown, how, out)
    if rc != 0:
        return 1, "READ AT %s: COULD NOT OPEN %s in %s (exit %d):\n%s" % (at, shown, how, rc, out)
    return 0, "READ AT %s: OPENED %s in %s%s" % (at, shown, how, ("\n" + out) if out else "")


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


def stop_hook(hook, kill=None, window=None):
    """Stop: past RESTART_TOKENS, ask for one last line to him and set the flag; at the next Stop, end the window (its
    loop starts a fresh one). -> the hook's JSON answer, or None."""
    import run_end_wake
    flag = flag_path()
    if hook.get("stop_hook_active") and os.path.exists(flag):
        pid = (window or _window)()
        if pid:
            (kill or _kill_later)(pid)
        return None
    tokens = run_end_wake.context_tokens(hook.get("transcript_path"))
    if tokens is not None and tokens > RESTART_TOKENS:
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


def _kill_later(pid):
    """End the window a moment after this hook returns (the reply is already out)."""
    subprocess.Popen(["sh", "-c", "sleep 2; kill -TERM %d" % int(pid)], stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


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
        f.write(head + role)
    settings = {"hooks": {
        "PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "timeout": 20,
                                                   "command": "python3 %s hook-guard" % ME}]}],
        "Stop": [{"hooks": [{"type": "command", "timeout": 30, "command": "python3 %s hook-stop" % ME}]}],
    }}
    with open(os.path.join(home, ".claude", "settings.json"), "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2)
    trust_home(home)
    return home


def claude_json():
    """Claude Code's user config (MESSENGER_CLAUDE_JSON for a test, else <CLAUDE_CONFIG_DIR or ~>/.claude.json)."""
    return os.environ.get("MESSENGER_CLAUDE_JSON") or os.path.join(
        os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~"), ".claude.json")


def trust_home(home, path=None):
    """Mark the home trusted in Claude Code's config, so the first window of a new home does not wait at the folder trust
    dialog and never register with Remote Control (seen live 2026-12-03). -> True written, False already trusted, or a
    probe_result could-not-look answer (the config is missing or unreadable) or failed answer (its shape is not Claude
    Code's); nothing is written then: Claude Code makes the file, never this tool. It writes only when the entry is
    missing, so a running window's own write is rarely raced."""
    import probe_result
    path = path or claude_json()
    try:
        with open(path, encoding="utf-8") as f:
            cfg = json.load(f)
    except (OSError, ValueError) as e:
        return probe_result.could_not_look("%s: %s: %s" % (path, type(e).__name__, e))
    entry = cfg.get("projects", {}).get(os.path.abspath(home), {}) \
        if isinstance(cfg, dict) and isinstance(cfg.get("projects", {}), dict) else None
    if not isinstance(entry, dict):
        return probe_result.failed("%s: not the shape of Claude Code's config (projects.<home> is not an object)" % path)
    cfg.setdefault("projects", {})[os.path.abspath(home)] = entry
    if entry.get("hasTrustDialogAccepted") is True:
        return False
    entry["hasTrustDialogAccepted"] = True
    tmp = "%s.messenger-%d.tmp" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
    shutil.copymode(path, tmp)
    os.replace(tmp, path)
    return True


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
