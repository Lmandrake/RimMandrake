#!/usr/bin/env python3
"""account_route.py - which Claude account a NEW process starts on: the account is chosen per process, not per machine.

Page: design/specs/2026-12-20-per-process-accounts/boundary.md (tests: selftest_account_route.py).

The route is one file (route.json in the account plan's folder), written by the plan's switch (account_actuator) or a
hand (`set`). Every launch through claude_bounded.sh asks `dir`: a route to the machine's login account (or no route)
prints nothing and the launch is the old one; a route to another account prints that account's vault
(~/.claude-accounts/<acct>), which the launch exports as CLAUDE_CONFIG_DIR. Live processes keep the account they
started on: a switch moves no login and stops no process.

A vault keeps only the account's own login (.credentials.json, .claude.json, backups, capture.json); every other entry
is a symlink to the same entry of ~/.claude, so sessions, transcripts, settings, hooks and skills are one set for
every account (share()). Claude Code rewrites .credentials.json by tmp file and rename (strace, 2026-12-20), so the
grant itself can never be a link.

    account_route.py dir                  the config dir for a new process now ("" = the login); the cause on stderr;
                                          a route whose login no longer works is moved first (start())
    account_route.py show [--json]        the route, the login, and each account's processes
    account_route.py set <acct> --why ... point new processes at <acct>
    account_route.py share <acct>         link <acct>'s vault to ~/.claude now (merges its own state first)
    account_route.py census [--json]      the Claude processes of this user, by account
    account_route.py check                exit 1 when a vault lacks the login's first-run state (PREFS)
"""
import argparse
import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

KEEP = (".credentials.json", ".claude.json", "backups", "capture.json")   # the account's own; never shared
# What a reader of ~/.claude needs to see a window: its session file and its transcript. Shared even while the vault is
# in use (share_live): 2026-12-23 a routed Conductor window in an unshared vault was invisible to the Dispatcher.
# And skills: Claude Code makes the folder by itself in a vault that has none, and a window that starts there has no
# personal skill (2026-12-23: the Conductor's question-card, "Unknown skill").
LIVE_SHARED = ("sessions", "projects", "skills")
# Names that stand for a moment: a lock (.oauth_refresh.lock, its .owner, history.jsonl.lock) or a file being written
# (.claude.json.tmp.48342.c74...). Never linked, never merged, and an old link to one is taken away. A link to a lock that
# is gone can be neither taken nor made (EEXIST): 2026-12-31 on Guardian a share during a refresh of ~/.claude linked
# .oauth_refresh.lock, and no process on system's vault could refresh its login once the access token ran out.
PASSING_RX = re.compile(r"\.lock(\.|$)|\.tmp(\.|$)")
LIVE_PLAN_DIR = "/mnt/d/ClaudeWork/rimmandrake/switching_plan"           # account_actuator.LIVE_OUT


def accounts_dir() -> Path:
    return Path(os.environ.get("RM_ACCOUNTS_DIR") or Path.home() / ".claude-accounts")


def claude_home() -> Path:
    return Path(os.environ.get("RM_CLAUDE_HOME") or Path.home() / ".claude")


def claude_json() -> Path:
    return Path(os.environ.get("RM_CLAUDE_JSON") or Path.home() / ".claude.json")


def route_file():
    """-> the route file, or None in a test world that names no route of its own: a check that brings its own switcher
    (RM_CLAUDE_ACCOUNT) or runs under a selftest or the door guard without a plan dir of its own never reads the live
    route."""
    if os.environ.get("RM_ACCOUNT_ROUTE_FILE"):
        return Path(os.environ["RM_ACCOUNT_ROUTE_FILE"])
    if os.environ.get("RM_SWITCH_PLAN_DIR"):
        return Path(os.environ["RM_SWITCH_PLAN_DIR"]) / "route.json"
    if (os.environ.get("RM_CLAUDE_ACCOUNT") or os.environ.get("RM_UNDER_SELFTEST")
            or os.environ.get("RM_DOOR_NO_LIVE_READS")):
        return None
    return Path(LIVE_PLAN_DIR) / "route.json"


def _json(path, default=None):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return default


def registry() -> dict:
    """name -> email (lower case), from accounts.tsv."""
    out = {}
    try:
        lines = (accounts_dir() / "accounts.tsv").read_text().splitlines()
    except OSError:
        return out
    for ln in lines:
        parts = ln.split()
        if len(parts) >= 2 and not ln.lstrip().startswith("#"):
            out[parts[0]] = parts[1].lower()
    return out


def email_in(path) -> str | None:
    d = _json(path, {}) or {}
    return ((d.get("oauthAccount") or {}).get("emailAddress") or "").lower() or None


def login_name() -> str | None:
    """The account that ~/.claude.json names, whether ~/.claude still holds its login or not; None when unknown."""
    email = email_in(claude_json())
    return next((n for n, e in registry().items() if e == email), None) if email else None


def login_blank() -> bool:
    """~/.claude was read and holds no login: no credential file, or one whose refresh token is empty (Claude Code
    blanks a login it could not refresh and leaves the file and the email). A file that cannot be read is not blank."""
    p = claude_home() / ".credentials.json"
    try:
        d = json.loads(p.read_text())
    except FileNotFoundError:
        return claude_home().is_dir()
    except (OSError, ValueError):
        return False
    return isinstance(d, dict) and not (d.get("claudeAiOauth") or {}).get("refreshToken")


def login() -> str | None:
    """The machine's login account (the one ~/.claude holds a login of); None when unknown or when it holds none: no
    process may be sent there (2026-12-22 on Archmagi: ~/.claude blank, its email still system's)."""
    return None if login_blank() else login_name()


def read_route() -> dict | None:
    f = route_file()
    d = _json(f) if f else None
    return d if isinstance(d, dict) and isinstance(d.get("account"), str) and d["account"] else None


def write_route(account: str, why: str, by: str = "hand") -> dict:
    f = route_file()
    if f is None:
        raise RuntimeError("no route file in this world (RM_CLAUDE_ACCOUNT or a selftest without RM_SWITCH_PLAN_DIR)")
    prev = read_route()
    rec = {"account": account, "at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
           "why": why, "by": by, "from": (prev or {}).get("account")}
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_name(f.name + ".tmp")
    tmp.write_text(json.dumps(rec, sort_keys=True))
    os.replace(tmp, f)
    return rec


def vault(account: str) -> Path:
    return accounts_dir() / account


def vault_problem(account: str) -> str | None:
    """None when <account>'s vault can carry a process now; else why not."""
    reg = registry()
    if account not in reg:
        return "%s is not in accounts.tsv" % account
    v = vault(account)
    cred = _json(v / ".credentials.json")
    if not isinstance(cred, dict):
        return "%s has no login in its vault (%s)" % (account, v / ".credentials.json")
    o = cred.get("claudeAiOauth") or {}
    if not o.get("refreshToken"):
        return "%s's vault login has no refresh token" % account
    exp = o.get("refreshTokenExpiresAt")
    if isinstance(exp, (int, float)) and exp / 1000 < time.time():
        return "%s's vault login expired" % account
    em = email_in(v / ".claude.json")
    if em and em != reg[account]:
        return "%s's vault holds %s, the registry says %s" % (account, em, reg[account])
    return None


def usable(account: str) -> bool:
    """May a process be routed to <account> now: it is the login, or its vault holds a good login."""
    return account == login() or vault_problem(account) is None


# ---------------------------------------------------------------- does the login of a vault still work?
# A vault can read well (`claude auth status`: loggedIn true) while its login is dead: the access token has run out and
# the refresh fails. 2026-12-31 on Guardian that state ended each run that started on system from 12:30 PM PST. Only a
# use of the login shows it, so a login is tested when its access token has run out, by the switcher's own `warm` (one
# short model call, which refreshes a good login: the first run there would have done the same).
# budget: danger=a dead route asked by each start and each pass, about 33 s of the CLI's retries each time; evidence=that
# budget: many starts in ten minutes wait once; a renewed credential ends the verdict at once; longest=33 s (2026-12-31)
DEAD_REUSE_S = 600
# budget: danger=a hung switcher holds a launch for ever; evidence=its own claude call ends at 180 s and its lock wait has
# budget: no end; a cut test is no reading and the launch goes on; longest=33 s (Guardian, 2026-12-31)
WARM_DEADLINE_S = 600


def _switcher() -> str | None:
    """claude-account; None in a test world that brings none, so no check ever refreshes a live login."""
    if os.environ.get("RM_CLAUDE_ACCOUNT"):
        return os.environ["RM_CLAUDE_ACCOUNT"]
    if (os.environ.get("RM_UNDER_SELFTEST") or os.environ.get("RM_DOOR_NO_LIVE_READS")
            or os.environ.get("RM_ACCOUNTS_DIR")):      # scratch vaults: the live switcher would test the live vault
        return None
    return shutil.which("claude-account") or str(Path.home() / ".local" / "bin" / "claude-account")


def token_end(account: str) -> float | None:
    """When the access token in <account>'s vault runs out (epoch s); None when its credential does not say."""
    v = ((_json(vault(account) / ".credentials.json", {}) or {}).get("claudeAiOauth") or {}).get("expiresAt")
    return v / 1000 if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0 else None


def _notes_file() -> Path | None:
    f = route_file()
    return f.with_name("dead_logins.json") if f else None


def dead_notes() -> dict:
    """-> {account: {"account", "at", "tested" (epoch), "token_end", "why", "to", "why_not"}}: each login of this machine
    that was found dead and has not been renewed since. A refresh or a new sign-in changes the credential: its note is
    then no longer true and is left out."""
    d = _json(_notes_file()) if _notes_file() else None
    return {a: x for a, x in d.items() if isinstance(x, dict) and x.get("token_end") == token_end(a)} if isinstance(
        d, dict) else {}


def _keep_note(account: str, **fields) -> dict:
    f = _notes_file()
    with open(accounts_dir() / ".dead.lock", "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        notes = dead_notes()
        now = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
        notes[account] = {"account": account, "at": now, "to": None, "why_not": "", **notes.get(account, {}), **fields}
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_name(f.name + ".tmp")
        tmp.write_text(json.dumps(notes, sort_keys=True))
        os.replace(tmp, f)
    return notes[account]


def login_answers(account: str) -> tuple:
    """-> (True | False | None, why): does the login in <account>'s vault still work? True without a test while its access
    token is valid. None: no reading (the machine login, which nothing here refreshes; a network fault; no switcher), and
    then nothing may be decided by it. False is written as a note (dead_notes)."""
    if account == login():
        return None, "%s is the machine login: nothing here refreshes it" % account
    end = token_end(account)
    if end is None:
        return None, "%s's credential names no end of its access token" % account
    if end > time.time() + 60:
        return True, ""
    old = dead_notes().get(account)
    if old and 0 <= time.time() - (old.get("tested") or 0) < DEAD_REUSE_S:
        return False, old["why"]
    exe = _switcher()
    if exe is None or route_file() is None:
        return None, "a test world with no switcher of its own"
    share(account)                      # takes away a link to a lock that is gone (PASSING_RX): the refresh needs the lock
    try:
        r = subprocess.run([exe, "--json", "warm", account], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           timeout=WARM_DEADLINE_S)
        said = str(json.loads(r.stdout)["results"][account]["result"])
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError) as e:
        return None, "the login of %s could not be tested: %s" % (account, type(e).__name__)
    if not said.startswith("failed"):
        return True, said
    # Claude Code blanks a login whose refresh token the server refuses (2.1.352, measured 2026-12-31), and the switcher
    # may name that failure by another word of the output ("failed-model"): the vault itself says it.
    blank = vault_problem(account)
    if said != "failed-auth" and not blank:
        return None, "the test of the login of %s ended %s: no reading" % (account, said)
    if not blank and token_end(account) != end:       # another process renewed it during the test
        return True, "renewed by another process"
    why = "its access token ran out at %s and a refresh is refused (%s)" % (
        datetime.fromtimestamp(end).astimezone().strftime("%Y-%m-%d %H:%M %Z"), said)
    _keep_note(account, tested=time.time(), token_end=token_end(account), why=why)
    return False, why


def room() -> list:
    """The accounts of the plan whose week is over its line, in the plan's order. Raises what a reader raises."""
    import account_plan as AP
    import account_usage as AU
    now = time.time()
    rules, why = AP.rules_now()
    if rules is None:
        raise RuntimeError(why)
    rows = AU.read_now(now).get("accounts") or {}
    out = []
    for a in rules["order"]:
        left = (AP.reading(rows.get(a) or {}, now) or {}).get("left")
        line = (rules["accounts"].get(a) or {}).get("leave_pct_left")
        if left is not None and line is not None and left > line and AP.closed_short_window(rows.get(a), now) is None:
            out.append(a)
    return out


def _carrier(dead: str) -> tuple:
    """-> (the account that takes the route from <dead>, "") or (None, why none does). The machine login, as for each
    vault that cannot carry a process; with none there, the plan's next account with room whose own login works."""
    lg = login()
    if lg and lg != dead:
        return lg, ""
    if (route_file().parent / "HOLD").exists():
        return None, "the plan's HOLD stands (%s)" % (route_file().parent / "HOLD")
    try:
        names = room()
    except Exception as e:  # noqa: BLE001  could not look: nothing moves on an unknown level
        return None, "the levels of the other accounts could not be read (%s: %s)" % (type(e).__name__, e)
    for a in names:
        if a != dead and vault_problem(a) is None and login_answers(a)[0] is not False:
            return a, ""
    return None, "no account has room and a login that works"


def mend() -> dict:
    """Test the login that the route names and move the route off a dead one. Run by each start (start()) and by each pass
    of the account plan, on this machine and on each other one. -> dead_notes()."""
    r = read_route()
    if r and r["account"] != login():
        dead = r["account"]
        bad = vault_problem(dead)
        ok, why = (False, bad) if bad else login_answers(dead)
        if ok is False:
            to, why_not = _carrier(dead)
            if to:
                write_route(to, "the login of %s is dead: %s" % (dead, why), by="dead-login")
            _keep_note(dead, tested=time.time(), token_end=token_end(dead), why=why, to=to, why_not=why_not)
    return dead_notes()


def note_text(note: dict, machine: str) -> str:
    """The line a person reads."""
    then = ("New runs there start on %s." % note["to"] if note.get("to") else
            "The route still names it, so new runs there FAIL (%s)." % note["why_not"] if note.get("why_not") else
            "The plan may not route to it.")
    return ("the login of %s on %s is dead: %s. %s Way back, on %s: `claude-account warm %s`; when it says failed-auth "
            "again, a new sign-in: `claude-account enroll %s` (skill rimflow-operations, section 3)." % (
                note["account"], machine, note.get("why"), then, machine, note["account"], note["account"]))


# ---------------------------------------------------------------- processes
def _claude_pids():
    me, uid, out = os.getpid(), os.getuid(), []
    for name in os.listdir("/proc"):
        if not name.isdigit() or int(name) == me:
            continue
        p = "/proc/" + name
        try:
            if os.stat(p).st_uid != uid:
                continue
            comm = Path(p, "comm").read_text().strip()
            exe = os.readlink(p + "/exe")
        except OSError:
            continue
        if comm == "claude" or "/claude/versions/" in exe:
            out.append(int(name))
    return sorted(out)


def _config_dir_of(pid):
    try:
        raw = Path("/proc/%d/environ" % pid).read_bytes()
    except OSError:
        return None, False
    for item in raw.split(b"\0"):
        if item.startswith(b"CLAUDE_CONFIG_DIR="):
            return item.split(b"=", 1)[1].decode(errors="replace"), True
    return None, True


def _environ(pid):
    try:
        raw = Path("/proc/%d/environ" % pid).read_bytes()
    except OSError:
        return None
    return dict(x.decode(errors="replace").split("=", 1) for x in raw.split(b"\0") if b"=" in x)


def processes(pids_fn=_claude_pids, env_fn=_environ) -> list:
    """-> [{"pid", "account", "seat", "unit"}]: each Claude process of this user, its account (census's rule), its
    AGENT_SEAT and its detached run unit (RM_DETACHED_UNIT; None for a seat window, HanSolo or a hand session)."""
    envs = {pid: env_fn(pid) for pid in pids_fn()}
    acct = {}
    for a, pids in census(pids_fn=lambda: sorted(envs), env_fn=lambda p: (
            None if envs[p] is None else envs[p].get("CLAUDE_CONFIG_DIR"), envs[p] is not None)).items():
        for pid in pids:
            acct[pid] = a
    return [{"pid": pid, "account": acct[pid], "seat": (envs[pid] or {}).get("AGENT_SEAT") or None,
             "unit": (envs[pid] or {}).get("RM_DETACHED_UNIT") or None} for pid in sorted(envs)]


def census(pids_fn=_claude_pids, env_fn=_config_dir_of) -> dict:
    """-> {account: [pid, ...]}: each Claude process on the account of its CLAUDE_CONFIG_DIR vault, or on the login
    account when it has none. A config dir that is no vault counts under "other:<dir>"; an unreadable env under
    "unreadable"."""
    vaults = {}
    for n in registry():
        try:
            vaults[os.path.realpath(vault(n))] = n
        except OSError:
            pass
    home = os.path.realpath(claude_home())
    lg = login_name() or "login-unknown"
    out = {}
    for pid in pids_fn():
        d, ok = env_fn(pid)
        if not ok:
            acct = "unreadable"
        elif not d:
            acct = lg
        else:
            rd = os.path.realpath(os.path.expanduser(d))
            acct = vaults.get(rd) or (lg if rd == home else "other:" + d)
        out.setdefault(acct, []).append(pid)
    return out


# ---------------------------------------------------------------- the shared state
def _aside(path: Path, account: str) -> Path:
    cand = path.with_name(path.name + ".from-" + account)
    i = 2
    while cand.exists() or cand.is_symlink():
        cand = path.with_name("%s.from-%s.%d" % (path.name, account, i))
        i += 1
    return cand


def _same_file(a: Path, b: Path) -> bool:
    try:
        if a.stat().st_size != b.stat().st_size:
            return False
        return a.read_bytes() == b.read_bytes()
    except OSError:
        return False


def _merge(src: Path, dst: Path, account: str, moved: list, top: bool = True) -> None:
    """Move src (a vault's own entry) into dst (the same entry of ~/.claude). Inside a folder a clash keeps both. A
    top-level FILE of both is one file that Claude Code rewrote by rename through the vault's link (measured
    2026-12-20: mcp-needs-auth-cache.json), so the newer one wins, as it would have in one shared file; keeping both
    would add a copy at every merge."""
    if not (dst.exists() or dst.is_symlink()):
        os.rename(src, dst)
        moved.append(str(dst))
        return
    if src.is_dir() and not src.is_symlink() and dst.is_dir():
        for child in sorted(src.iterdir()):
            _merge(child, dst / child.name, account, moved, top=False)
        src.rmdir()
        return
    if src.is_file() and dst.is_file() and _same_file(src, dst):
        src.unlink()
        return
    if top and src.is_file() and dst.is_file() and not dst.is_symlink():
        if src.stat().st_mtime > dst.stat().st_mtime:
            os.replace(src, dst)
            moved.append(str(dst))
        else:
            src.unlink()
        return
    to = _aside(dst, account)
    os.rename(src, to)
    moved.append(str(to))


def _key(path: Path):
    st = path.lstat()
    return st.st_dev, st.st_ino


def _link_tree(src: Path, dst: Path, account: str, named: set, moved: list) -> None:
    """Give every file of src a name in dst by a hard link: one file under two names, so a process that holds it open
    or appends by either path writes the same file. Takes nothing from src. named: the files this share has already
    named in dst, so a second pass skips them, and a later rewrite of one (by rename) reads as that file's newer state."""
    dst.mkdir(parents=True, exist_ok=True)
    for p in sorted(src.iterdir()):
        to = dst / p.name
        try:
            if p.is_dir() and not p.is_symlink():
                if (to.exists() or to.is_symlink()) and not to.is_dir():
                    to = _aside(to, account)
                _link_tree(p, to, account, named, moved)
                continue
            key = _key(p)
            if key in named:
                continue
            if not (to.exists() or to.is_symlink()):
                os.link(p, to, follow_symlinks=False)
            elif key != _key(to):
                newer = p.lstat().st_mtime > to.lstat().st_mtime
                if _key(to) in named:                   # a rewrite of a file this share had named: the newer wins
                    if newer:
                        to.unlink()
                        os.link(p, to, follow_symlinks=False)
                elif not _same_file(p, to):             # two files of one name: keep both, the newer under the name
                    aside = _aside(to, account)
                    if newer:
                        os.rename(to, aside)
                        os.link(p, to, follow_symlinks=False)
                    else:
                        os.link(p, aside, follow_symlinks=False)
                    moved.append(str(aside))
            named.add(key)
        except FileNotFoundError:                       # its process removed it while this pass ran
            continue


def _share_live(src: Path, dst: Path, account: str, moved: list) -> None:
    """Turn the vault's own folder src into a link to dst while processes use it: name every file in dst, swap the
    folder for the link, then name what was written between the two. Raises OSError with src's files all still kept."""
    named, olds = set(), []
    _link_tree(src, dst, account, named, moved)
    for i in range(3):                                  # a writer may make the folder again between the two calls
        old = accounts_dir() / (".shared-%s-%s-%d-%d" % (account, src.name, os.getpid(), i))
        os.rename(src, old)
        olds.append(old)
        try:
            os.symlink(dst, src)
            break
        except FileExistsError:
            continue
    for old in olds:
        _link_tree(old, dst, account, named, moved)
        shutil.rmtree(old)                              # every file in it has its name in dst now
    if not src.is_symlink():
        raise OSError("%s was made again at every try" % src)


def _set_own_skills_aside(src: Path, dst: Path, account: str, moved: list) -> None:
    """A skill of the vault's own skills folder src that dst (~/.claude/skills) has by the same name leaves src: dst's
    stands, the vault's copy is kept in ~/.claude/skills.from-<account>, so it is neither listed as a second skill nor
    written into the repo that dst's link leads to. synced and the dot folders are Claude Code's own: they merge."""
    own = None
    for p in sorted(src.iterdir()):
        to = dst / p.name
        if p.name == "synced" or p.name.startswith(".") or not (to.exists() or to.is_symlink()):
            continue
        if p.is_symlink() and os.path.realpath(p) == os.path.realpath(to):
            p.unlink()
            continue
        if own is None:
            own = _aside(dst, account)
            own.mkdir()
        os.rename(p, own / p.name)
        moved.append(str(own / p.name))


# The first-run state of Claude Code, kept in each config dir's .claude.json: a vault without it opens every window on
# the "Welcome to Claude Code" screen (2026-12-21 09:13 PST Fleet launch on Archmagi [measured]). The login's values
# are copied in where the vault holds none.
PREFS = ("hasCompletedOnboarding", "lastOnboardingVersion", "theme", "bypassPermissionsModeAccepted")


def _wanted(have: dict) -> dict:
    """-> what the vault's .claude.json lacks of the login's: the user MCP servers (always the login's) and every PREFS
    key the login holds and the vault does not."""
    login_json = _json(claude_json(), {}) or {}
    want = {}
    mcp = login_json.get("mcpServers") or {}
    if (have.get("mcpServers") or {}) != mcp:
        want["mcpServers"] = mcp
    for k in PREFS:
        if login_json.get(k) is not None and have.get(k) is None:
            want[k] = login_json[k]
    return want


def lacking() -> dict:
    """-> {account: [keys]}: each vault whose .claude.json lacks a PREFS key that the login holds (`account_route.py
    check` exits 1 on any)."""
    out = {}
    for a in sorted(registry()):
        have = _json(vault(a) / ".claude.json")
        if isinstance(have, dict):
            miss = sorted(k for k in _wanted(have) if k in PREFS)
            if miss:
                out[a] = miss
    return out


def _sync_mcp(v: Path, idle) -> bool:
    """The user-level MCP servers and the first-run state (PREFS) live in ~/.claude.json, which a vault does not share
    (it holds the account's own login record): copy them into the vault's .claude.json. Only while no process uses the
    vault (the caller's rule), so no live writer of that file is raced. -> True when it wrote."""
    vj = v / ".claude.json"
    have = _json(vj)
    if not isinstance(have, dict):
        return False
    want = _wanted(have)
    if not want or not idle():
        return False
    tmp = vj.with_name(".claude.json.route-tmp")
    tmp.write_text(json.dumps({**have, **want}, indent=2))
    os.chmod(tmp, 0o600)
    os.replace(tmp, vj)
    return True


def share(account: str, users_fn=None) -> dict:
    """Link every entry of ~/.claude but KEEP into <account>'s vault, merging the vault's own entries into ~/.claude
    first. -> {"ok": bool, "linked": [...], "merged": [...], "why": text}. While a Claude process uses the vault only
    LIVE_SHARED is shared; every other own entry waits (then ok is False and the missing links are still made)."""
    v, home = vault(account), claude_home()
    out = {"ok": True, "linked": [], "merged": [], "why": ""}
    if not v.is_dir() or not home.is_dir():
        return {**out, "ok": False, "why": "no vault %s or no %s" % (v, home)}
    lock = accounts_dir() / ".route.lock"
    with open(lock, "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        busy = None
        for name in sorted(os.listdir(v)):
            if name in KEEP or name.startswith((".route", ".credentials.json.tmp")):
                continue
            p = v / name
            target = home / name
            if PASSING_RX.search(name):
                if p.is_symlink():
                    p.unlink()
                continue
            if p.is_symlink():
                continue
            if busy is None:
                busy = (users_fn or (lambda a: census().get(a, [])))(account)
            if p.is_dir() and (name == "skills" or (busy and name in LIVE_SHARED)):
                try:
                    if name == "skills":
                        _set_own_skills_aside(p, target, account, out["merged"])
                    _share_live(p, target, account, out["merged"])
                    out["linked"].append(name)
                except OSError as e:                    # a launch never fails for the share
                    out["ok"] = False
                    out["why"] = "%s is not shared: %s: %s" % (name, type(e).__name__, e)
                continue
            if busy:
                out["ok"] = False
                out["why"] = "%d Claude process(es) use the vault now (%s); its own state is merged later" % (
                    len(busy), ", ".join(map(str, busy[:5])))
                continue
            _merge(p, target, account, out["merged"])
            os.symlink(target, p)
            out["linked"].append(name)
        if _sync_mcp(v, idle=lambda: not (busy if busy is not None else
                                          (users_fn or (lambda a: census().get(a, [])))(account))):
            out["linked"].append(".claude.json mcpServers and first-run state")
        for name in sorted(os.listdir(home)):
            if name in KEEP or PASSING_RX.search(name) or ".credentials.json" in name:
                continue
            p = v / name
            if p.exists() or p.is_symlink():
                continue
            os.symlink(home / name, p)
            out["linked"].append(name)
    return out


# ---------------------------------------------------------------- a model with a weekly meter of its own (Fable)
RUN_ACCOUNT = "RM_RUN_ACCOUNT"      # the account of one run alone, in its environment: detached_helper sets it, `dir` reads it


def levels_for(model, now=None) -> dict | None:
    """-> {account: {"left", "line", "model_weeks", "closed_until"}}: each Claude account's week for the choice of
    for_model, from the meters and the account plan of this machine; None when no account has a meter of `model`'s own.
    Raises what a reader raises."""
    import account_plan as AP
    import account_usage as AU
    now = time.time() if now is None else now
    rows = AU.read_now(now).get("accounts") or {}
    if not any(AU.scope_for(model, r.get("model_weeks") or ()) for r in rows.values()):
        return None
    plan, why = AP.load_plan()
    if plan is None:
        raise RuntimeError("the account plan: %s" % why)
    rd = {a: AP.reading(r, now) for a, r in rows.items()}
    env = AP.Env(now, lambda a: (rd.get(a) or {}).get("left"), lambda a: (rd.get(a) or {}).get("reset"))
    return {a: {"left": (rd.get(a) or {}).get("left"), "line": (AP.rule_of(plan, a, env) or {}).get("line"),
                "model_weeks": (rows.get(a) or {}).get("model_weeks"),
                "closed_until": AP.closed_short_window(rows.get(a), now)} for a in AP.claude_accounts(plan)}


def for_model(model, live, levels, usable=lambda a: True) -> dict | None:
    """The account a run of `model` starts on, by that model's own weekly meter. -> None when no account has such a meter
    (Opus today), else {"account", "why", "refused"}: the live account while its
    meter has room, else the other account with the most of that meter left. An unread meter is room, after every read
    one. An account that is not live also needs its whole week over its line and a login that can carry a process
    (usable). None has room: account None, and `refused` names each account's percent.
    Danger it guards: a run on an empty model meter ends at its first request (2026-12-24: "You've hit your Fable
    limit"). The floor is the plan's machine-safety floor; no line of the plan is read as another."""
    import account_plan as AP
    import account_usage as AU
    own = {}        # account -> (the scope's name, percent left or None)
    for a, r in (levels or {}).items():
        weeks = r.get("model_weeks") or {}
        scope = AU.scope_for(model, weeks)
        own[a] = (scope, (weeks.get(scope) or {}).get("pct_left") if scope else None)
    name = next((s for s, _ in own.values() if s), None)
    if name is None:
        return None

    def left(a):
        return own.get(a, (None, None))[1]

    def text(a):
        p = left(a)
        return "%s %s" % (a, "UNMEASURED" if p is None else "%g%%" % p)

    def shut(a):
        """Why a run of `model` cannot start on `a`, else None."""
        if left(a) is not None and left(a) <= AP.SAFETY_LEAVE_FLOOR_PCT:
            return text(a)
        if a == live:
            return None         # the launch gate of the live account judges its whole week
        r = levels.get(a) or {}
        if r.get("left") is None or r.get("line") is None:
            return "%s (its whole week or its line is not read)" % text(a)
        if r["left"] <= r["line"]:
            return "%s (its whole week is at its line: %g%% left)" % (text(a), r["left"])
        if r.get("closed_until") is not None:
            return "%s (%s)" % (text(a), AP.short_window_reason(a, r["closed_until"]))
        return None if usable(a) else "%s (no usable login on this machine)" % text(a)

    first = [live] if live else []
    rest = sorted((a for a in own if a not in first), key=lambda a: -1 if left(a) is None else left(a), reverse=True)
    causes = []
    for a in first + rest:
        bad = shut(a)
        if bad is None:
            return {"account": a, "refused": None, "why": "" if a == live else "%s week: %s; live account %s" % (
                name, text(a), text(live) if live else "none")}
        causes.append(bad)
    return {"account": None, "why": "", "refused": "no Claude account has %s room (%s week left: %s)" % (
        name, name, ", ".join(causes))}


# ---------------------------------------------------------------- the decision for a new process
def pick(run_account=None) -> dict:
    """-> {"account", "dir" ("" = the login's ~/.claude), "why"}: where a new process starts now. run_account: the account
    its launch chose for this process alone (RUN_ACCOUNT); one that cannot carry a process is left for the route."""
    if run_account and usable(run_account):
        if run_account == login():
            return {"account": run_account, "dir": "", "why": "this run is on %s, the machine login" % run_account}
        share(run_account)
        return {"account": run_account, "dir": str(vault(run_account)), "why": "this run is on %s" % run_account}
    lg = login()
    said = lg or ("NONE (~/.claude holds no login: a process there cannot start)" if login_blank() else "UNKNOWN")
    r = read_route()
    if not r:
        return {"account": lg, "dir": "", "why": "no route: the machine login %s" % said}
    want = r["account"]
    if want == lg:
        return {"account": lg, "dir": "", "why": "the route is the machine login %s" % lg}
    bad = vault_problem(want)
    if bad:
        return {"account": lg, "dir": "", "why": "route %s not usable (%s): the machine login %s" % (want, bad, said)}
    sh = share(want)
    why = "route %s (machine login %s)" % (want, said)
    if not sh["ok"]:
        why += "; vault not fully shared: " + sh["why"]
    return {"account": want, "dir": str(vault(want)), "why": why}


def start(run_account=None) -> dict:
    """pick() for a process that starts now, after a test of the login it would start on: never on one that is known dead
    while another account can carry it."""
    p = pick(run_account)
    r = read_route()
    lost = bool(r) and not p["dir"] and p["account"] != r["account"] and not (      # pick() left a route it cannot use
        run_account and p["account"] == run_account)
    if not lost and (not p["dir"] or login_answers(p["account"])[0] is not False):
        return p
    if run_account and p["account"] == run_account:
        q = start()
        return {**q, "why": "the login of %s, which this run names, is dead; %s" % (run_account, q["why"])}
    mend()
    q = pick()
    if lost:
        return {**q, "why": "%s; now: %s" % (p["why"], q["why"])}
    return q if q["account"] != p["account"] else {**p, "why": p["why"] + "; ITS LOGIN IS DEAD and nothing takes over"}


_ACCOUNT_RX = re.compile(r'"accountUuid":"([0-9a-fA-F-]{36})"')    # a quoted one in a message is escaped: no match


def session_account(transcript) -> str | None:
    """The account a session last ran on, by the accountUuid its transcript records; None when it cannot be told."""
    try:
        said = _ACCOUNT_RX.findall(Path(transcript).read_text(errors="replace"))
    except OSError:
        return None
    if not said:
        return None

    def uuid_of(path):
        return ((_json(path, {}) or {}).get("oauthAccount") or {}).get("accountUuid")

    lg = login()
    if lg and uuid_of(claude_json()) == said[-1]:
        return lg
    return next((a for a in sorted(registry()) if uuid_of(vault(a) / ".claude.json") == said[-1]), None)


def resume_env(env: dict, transcript) -> dict | None:
    """-> env for `claude -p --resume` of the session of <transcript>, on the account it ran on: Claude Code refuses a
    resume on another account. None when that account cannot be told or cannot carry a process: the caller starts fresh."""
    env = dict(env)
    account = session_account(transcript)
    if account is None or not usable(account):
        return None
    if account == login():
        env.pop("CLAUDE_CONFIG_DIR", None)
        env["RM_ACCOUNT_ROUTE"] = "off"             # claude_routed.sh: the login, not the route
    else:
        share(account)
        env["CLAUDE_CONFIG_DIR"] = str(vault(account))
    return env


def resume_elsewhere(transcript, run_account=None) -> tuple:
    """-> (why, account): why a run that starts now may not `--resume` the session of <transcript>, or None when it may,
    and the account the run starts on. Claude Code refuses to send a session's history to another account, and no program
    here overrides that (never --allow-account-switch): the caller starts FRESH. An account that cannot be read, of the
    session or of the run, counts as another one. run_account: as for pick(). A test world with no route of its own is
    not asked: (None, None)."""
    if route_file() is None or (os.environ.get("RM_UNDER_SELFTEST") and read_route() is None):
        return None, None
    began = session_account(transcript) if transcript else None
    try:
        here = pick(run_account)["account"]
    except Exception as e:  # noqa: BLE001  could not look: another account, said
        return "the session began on account %s, this run's account is UNMEASURED (%s: %s)" % (
            began or "UNMEASURED", type(e).__name__, e), None
    if began and began == here:
        return None, here
    return "the session began on account %s, this run is on %s" % (began or "UNMEASURED", here or "UNMEASURED"), here


def overlay(status: dict) -> dict:
    """A claude-account status with `live` set to the account new processes start on, the login kept as `login`: None
    when the switcher names no live account, as it does while ~/.claude holds no login."""
    if not isinstance(status, dict) or "live" not in status:
        return status
    r = read_route()
    if not r or r["account"] == status["live"] or vault_problem(r["account"]):
        return status
    return {**status, "login": status["live"] or None, "live": r["account"], "routed": True}


def stores(procs_fn=None) -> list:
    """-> [{"account", "dir" ("" = ~/.claude), "route": bool, "pids": [...]}]: each login store that something needs
    now: the one a new process starts on (the route), first, then each other one that a live Claude process runs on. A
    store that nothing uses is not listed: its login may be blank and nothing is lost by it."""
    p = pick()
    out = [{"account": p["account"] or login_name(), "dir": p["dir"], "route": True, "pids": []}]
    by_dir = {os.path.realpath(vault(n)): (n, str(vault(n))) for n in registry()}
    home = os.path.realpath(claude_home())
    for pid, d in (procs_fn or _config_dirs)():
        rd = os.path.realpath(os.path.expanduser(d)) if d else home
        acct, sdir = (login_name(), "") if rd == home else by_dir.get(rd, (None, None))
        if sdir is None:        # a config dir that is no vault of ours holds no login we know
            continue
        row = next((r for r in out if r["dir"] == sdir), None)
        if row is None:
            row = {"account": acct, "dir": sdir, "route": False, "pids": []}
            out.append(row)
        row["pids"].append(pid)
    return out


def _config_dirs():
    return [(pid, d) for pid in _claude_pids() for d, ok in (_config_dir_of(pid),) if ok]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("dir")
    s = sub.add_parser("show")
    s.add_argument("--json", action="store_true")
    s = sub.add_parser("set")
    s.add_argument("account")
    s.add_argument("--why", required=True)
    s = sub.add_parser("share")
    s.add_argument("account")
    sub.add_parser("check")
    s = sub.add_parser("census")
    s.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "dir":
        try:
            p = start(os.environ.get(RUN_ACCOUNT))
        except Exception as e:  # noqa: BLE001  a launch never fails for the route: the old launch
            print("account_route: %s: %s; the machine login" % (type(e).__name__, e), file=sys.stderr)
            print("")
            return 0
        print("account_route: %s" % p["why"], file=sys.stderr)
        print("%s\t%s" % (p["dir"], p["account"] or ""))
        return 0
    if a.cmd == "set":
        if a.account not in registry():
            print("REFUSED: %s is not in %s" % (a.account, accounts_dir() / "accounts.tsv"))
            return 2
        bad = None if a.account == login() else vault_problem(a.account)
        if not bad and login_answers(a.account)[0] is False:
            bad = note_text(dead_notes()[a.account], "this machine")
        if bad:
            print("REFUSED: %s" % bad)
            return 2
        rec = write_route(a.account, a.why)
        print("route: new Claude processes start on %s (was %s)" % (rec["account"], rec["from"] or "the login"))
        print("undo: account_route.py set %s --why \"...\"" % (rec["from"] or login() or "<login>"))
        return 0
    if a.cmd == "check":
        bad = lacking()
        for acct_, keys in bad.items():
            print("LACKS %s: %s (repair: account_route.py share %s, while no Claude process uses it)" % (
                acct_, ", ".join(keys), acct_))
        print("every vault holds the login's first-run state" if not bad else "%d vault(s) lack it" % len(bad))
        return 1 if bad else 0
    if a.cmd == "share":
        print(json.dumps(share(a.account), indent=1))
        return 0
    c = census()
    if a.cmd == "census":
        print(json.dumps(c) if a.json else "\n".join("%s: %d (%s)" % (k, len(v), " ".join(map(str, v)))
                                                       for k, v in sorted(c.items())) or "no Claude process")
        return 0
    info = {"route": read_route(), "login": login(), "pick": pick(), "processes": {k: len(v) for k, v in c.items()},
            "dead_logins": dead_notes()}
    if a.json:
        print(json.dumps(info, indent=1))
    else:
        print("new processes: %s (%s)" % (info["pick"]["account"], info["pick"]["why"]))
        print("machine login: %s" % (info["login"] or ("none (~/.claude holds no login)" if login_blank() else "UNKNOWN")))
        for note in dead_notes().values():
            print("DEAD: %s" % note_text(note, "this machine"))
        print("processes by account: %s" % (", ".join("%s %d" % kv for kv in sorted(info["processes"].items())) or "none"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
