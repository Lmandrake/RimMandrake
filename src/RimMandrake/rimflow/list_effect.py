#!/usr/bin/env python3
"""list_effect.py: the outcome check of a ledger item: its form, its run and the close on it. ticket_close.py runs the pass.

Page: design/specs/2026-11-22-list-outcome-checks/boundary.md; selftest: selftest_list_effect.py. No model, no launch.

A check is one string on the item (`rimflow file --effect`, `rimflow effect <ID> --check`):
    path-has:<repo path>::<text>     the file holds the text            (a missing file: fails)
    path-lacks:<repo path>::<text>   the file exists without the text   (a missing file: unmeasured)
    cmd:<shell command>              bash -c from the clone root: exit 0 holds, 1 fails, anything else unmeasured
A check is accepted only when it is seen failing: now, or (a path check) at the commit where the item was filed, or the
filer states why it cannot be (`--holds-why`). A vacuous command is refused always.
"""
import argparse
import datetime as dt
import fcntl
import json
import os
import itertools
import re
import shlex
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import handoff_record as HR  # noqa: E402

UNIT = "rm-ticket-close.service"


CLOSED = ("done", "dropped", "superseded")


FORMS = "path-has:<repo path>::<text>, path-lacks:<repo path>::<text>, cmd:<shell command>"
# Hang guard (the class of call_deadline_lint.py): a check command that never ends would hold this beat's lock and stop
# every later check. Set far above a real check (a grep or one selftest: seconds), never a speed bar.
# budget: danger=a check command that never ends holds this beat's lock and stops every later check; never reached in the 14
# budget: days to 2026-11-24; no record of its run
CMD_TIMEOUT_S = 600

# A timer's unit has a bare PATH, so a `cmd:python.exe ...` check exited 127 and held its item as unmeasured
# (OPS_LIST_GATE_HOLDS_READY_WORK_ON_COULD_NOT_LOOK_WTHJ, 2026-11-26, 3 episodes). On WSL a cmd: check gets the Windows dirs.
WSL_FLAG = "/proc/sys/fs/binfmt_misc/WSLInterop"
WIN_DIRS = ("/mnt/c/Windows/System32", "/mnt/c/Windows", "/mnt/c/Windows/System32/WindowsPowerShell/v1.0")
WIN_APPS_GLOB = "/mnt/c/Users/*/AppData/Local/Microsoft/WindowsApps"


def cmd_path(base, wsl=None, isdir=os.path.isdir, globber=None):
    """-> PATH for a cmd: check: base, plus on WSL the Windows dirs it lacks, each once."""
    import glob
    parts = (base or "/usr/bin:/bin").split(":")
    if os.path.exists(WSL_FLAG) if wsl is None else wsl:
        parts += [d for d in WIN_DIRS if isdir(d)] + sorted(d for d in (globber or glob.glob)(WIN_APPS_GLOB) if isdir(d))
    out = []
    for d in parts:
        if d and d not in out:
            out.append(d)
    return ":".join(out)
# Text cut: the close event is one ledger line that every replay of every seat reads; the whole output is kept in the
# evidence file, so the line carries only its head.
OUT_IN_EVENT = 400
# Hang guard for the `rimflow close` subprocess (a publish retries a push; minutes at worst).
CLOSE_TIMEOUT_S = 21600  # budget: class=publish


VACUOUS = re.compile(r"^\s*(?:true|/bin/true|/usr/bin/true|:|exit(?:\s+0)?|(?:echo|printf)\b[^|&;$`]*|test\s+1|\[\s+1\s+\])"
                     r"\s*;?\s*$")


# ---- the check ------------------------------------------------------------------------------------------------------

def parse(text):
    """-> {"kind": "path-has"|"path-lacks", "path", "text"} | {"kind": "cmd", "cmd"} | {"kind": "unreadable", "why"}."""
    if not isinstance(text, str) or not text.strip():
        return {"kind": "unreadable", "why": "no check text; the forms are: " + FORMS}
    s = text.strip()
    kind, sep, rest = s.partition(":")
    if not sep or kind not in ("path-has", "path-lacks", "cmd"):
        return {"kind": "unreadable", "why": "%r is not a check; the forms are: %s" % (s[:80], FORMS)}
    if kind == "cmd":
        if not rest.strip():
            return {"kind": "unreadable", "why": "cmd: names no command"}
        return {"kind": "cmd", "cmd": rest.strip()}
    path, sep, want = rest.partition("::")
    path = path.strip()
    if not sep or not want.strip():
        return {"kind": "unreadable", "why": "%s needs <repo path>::<text>, and the text may not be empty" % kind}
    if not path or os.path.isabs(path) or re.match(r"^[A-Za-z]:[\\/]", path) or ".." in path.replace("\\", "/").split("/"):
        return {"kind": "unreadable", "why": "%s reads a relative repo path without `..` (got %r); a file outside the "
                                             "repo is checked with cmd:" % (kind, path)}
    return {"kind": kind, "path": path, "text": want}


def _path_verdict(kind, want, body, exists):
    """-> (verdict, output) for a path check over a file's bytes (body None: could not be read)."""
    if not exists:
        return ("fails", "the file does not exist, so it does not hold the text") if kind == "path-has" else \
            ("unmeasured", "the file does not exist, so it cannot be read for the text")
    if body is None:
        return "unmeasured", "the file could not be read"
    hit = [ln for ln in body.splitlines() if want in ln]
    if kind == "path-has":
        return ("holds", "\n".join(hit[:20])) if want in body else ("fails", "the text is not in the file")
    return ("fails", "\n".join(hit[:20]) or "the text is in the file") if want in body else \
        ("holds", "the file no longer holds the text")


_CHECK_N = itertools.count(1)


def _check_tmp():
    """A fresh TMPDIR for one cmd: check, under the per-run tmp root (run_tmp.py), or None when it cannot be made (the
    check then runs on the inherited TMPDIR). RIMMANDRAKE_BOUND_SCRATCH_REAP_RUN_THAT_GREW_FOUR_MIN_TO_TWO_HOURS: two
    acceptance scripts run as checks left 13 git repos each in /tmp per beat; 3,800 piled up, and the hourly reaper ran
    for 2 h archiving them one by one."""
    try:
        import run_tmp
        return run_tmp.prepare(run_tmp.pid_name("list-effect-check-%d" % next(_CHECK_N)))
    except Exception:  # noqa: BLE001 - a check never fails for want of its scratch dir
        return None


# A check names a machine by its ssh target, and the lanes run on that machine too. Tailscale SSH refuses a machine's
# connection to itself, so the check read unmeasured (exit 255) for good (OPS_DISK_DRAIN_XPPR_XYMP, 2026-12-26). This shell
# function runs the command here, as ssh would: the login shell, from the home folder. No command given: the real ssh.
OWN_SSH = """ssh() {
  local a=("$@") i=0
  while [ "$i" -lt "${#a[@]}" ]; do case "${a[i]}" in
    -[BbcDEeFIiJLlmOoPpQRSWw]) i=$((i+2));; -*) i=$((i+1));; *) break;; esac; done
  case "${a[i]}" in
    %s) if [ "$((i+1))" -lt "${#a[@]}" ]; then
          local sh; sh=$(getent passwd "$(id -u)" | cut -d: -f7)
          ( cd ~ && exec "${sh:-/bin/bash}" -c "${a[*]:i+1}" ); return; fi;;
  esac
  command ssh "$@"
}
"""


def own_ssh():
    """-> OWN_SSH for this machine's ssh target (live_line.HOSTS), or "" on a machine that HOSTS does not name."""
    import live_line
    for name, target in live_line.HOSTS.values():
        if name == live_line._here():
            return OWN_SSH % ("%s|%s" % (target, target.split("@")[-1]))
    return ""


def run(text, root, timeout=None, env_extra=None):
    """-> (verdict, output): verdict holds | fails | unmeasured. Never raises. A cmd: check gets its own TMPDIR, deleted
    when the command ends, whatever its verdict. env_extra (check_once.py: the read recorder) is added to its env.
    Called from a user service, the command runs in a transient scope of its own (own_cgroup.run)."""
    p = parse(text)
    if p["kind"] == "unreadable":
        return "unmeasured", p["why"]
    if p["kind"] == "cmd":
        tmp = _check_tmp()
        env = dict(os.environ, PATH=cmd_path(os.environ.get("PATH")))
        if tmp:
            env.update(TMPDIR=tmp, TMP=tmp, TEMP=tmp)
        env.update(env_extra or {})
        try:    # in a scope of its own from a user service (own_cgroup): a check's memory is never the beat's or the
            # list tick's, whose 2G group four check children filled at every tick of 2026-11-27 and 11-28
            import own_cgroup
            r = own_cgroup.run(["bash", "-c", own_ssh() + p["cmd"]], cwd=root, capture_output=True, text=True, errors="replace",
                               timeout=CMD_TIMEOUT_S if timeout is None else timeout, stdin=subprocess.DEVNULL, env=env)
        except subprocess.TimeoutExpired:
            return "unmeasured", "the command ran past its %gs deadline" % (CMD_TIMEOUT_S if timeout is None else timeout)
        except OSError as e:
            return "unmeasured", "the command could not start: %s" % e
        finally:
            if tmp:     # a child the deadline left running may still write here: run_tmp.sweep takes what remains
                shutil.rmtree(tmp, ignore_errors=True)
        out = ((r.stdout or "") + (r.stderr or "")).strip()
        if r.returncode == 0:
            return "holds", out
        if r.returncode == 1:
            return "fails", out
        return "unmeasured", ("exit %d (only 0 holds and 1 fails)" % r.returncode) + ("\n" + out if out else "")
    full = os.path.join(root, p["path"])
    if not os.path.exists(full):
        return _path_verdict(p["kind"], p["text"], None, False)
    try:
        with open(full, encoding="utf-8", errors="replace") as f:
            body = f.read()
    except OSError:
        body = None
    return _path_verdict(p["kind"], p["text"], body, True)


def _git(root, *args):
    """-> probe_result: value(stdout), or could_not_look(cause) when git cannot answer (no repo, no such object)."""
    import probe_result as PR
    try:
        r = subprocess.run(["git", "-C", root] + list(args), capture_output=True, text=True, timeout=60,
                           stdin=subprocess.DEVNULL, errors="replace")
    except (OSError, subprocess.TimeoutExpired) as e:
        return PR.could_not_look("git %s: %s" % (args[0], e))
    if r.returncode:
        return PR.could_not_look("git %s exit %d: %s" % (args[0], r.returncode, (r.stderr or "").strip()))
    return PR.value(r.stdout)


def live_changes(iid, root):
    """One log for the item being closed. Return the published changes that oblige a live line, newest first."""
    import live_line
    import probe_result as PR
    got = _git(root, "log", "origin/main", "--format=%x1e%H%x00%ct%x00%s", "--name-status", "-z",
               "--no-renames", "--diff-merges=first-parent", "-F", "--grep=" + iid)
    if not got.ok:
        return got
    named = re.compile(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(iid))
    changes = []
    for chunk in got.value.split("\x1e")[1:]:
        sha, at, subject, *files = chunk.rstrip("\0").split("\0")
        if named.search(subject):
            changes.extend((path, sha, int(at), status.strip()) for status, path in zip(files[::2], files[1::2])
                           if live_line.needs_line([path]))
    return PR.value(changes) if changes else PR.empty()


def at_commit(text, root, filed_ts):
    """-> (verdict, rev) of a path check over the repo as it stood when the item was filed; (None, why) when that cannot
    be read (a cmd check, no git, no commit before the filing)."""
    p = parse(text)
    if p["kind"] not in ("path-has", "path-lacks"):
        return None, "a cmd: check cannot be run on a past commit"
    when = dt.datetime.fromtimestamp(filed_ts, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    got = _git(root, "rev-list", "-1", "--before=" + when, "HEAD")
    if not got.ok:
        return None, got.cause
    rev = got.value.strip()
    if not rev:
        return None, "no commit before %s here" % when
    listed = _git(root, "ls-tree", "--name-only", rev, "--", p["path"])
    if not listed.ok:
        return None, listed.cause
    exists = bool(listed.value.strip())
    body = _git(root, "show", "%s:%s" % (rev, p["path"])) if exists else None
    body = body.value if body is not None and body.ok else None     # unreadable at rev: _path_verdict says unmeasured
    return _path_verdict(p["kind"], p["text"], body, exists)[0], rev


def unpublished_named(p, root):
    """-> the repo paths that a cmd: check names and whose bytes here differ from origin/main: edited, or deleted here.
    A file origin lacks is not listed, staged or committed here or not: a check that runs it reads unmeasured on the
    beats until it lands. Empty when git cannot say (no repo, no origin/main): the gate then accepts as it did before
    this guard."""
    if p.get("kind") != "cmd":
        return []
    try:
        lex = shlex.shlex(p["cmd"], posix=True, punctuation_chars=True)
        lex.whitespace_split = True
        toks = list(lex)
    except ValueError:
        toks = p["cmd"].split()
    named = sorted({t for t in toks if t and not os.path.isabs(t) and ".." not in t.split("/")
                    and not t.startswith("-") and not set(t) <= set("();<>|&")})
    if not named:
        return []
    got = _git(root, "-c", "core.quotepath=off", "--literal-pathspecs", "diff", "--name-only", "--diff-filter=a",
               "origin/main", "--", *named)
    return sorted(x for x in got.value.splitlines() if x.strip()) if got.ok else []


def attach_gate(text, root, filed_ts=None, holds_why=None, now=None):
    """-> (seen, None) to accept the check, or (None, refusal with its path to pass).
    seen = {"verdict": "fails"|"holds", "at", "rev"?, "why"?, "out"}: the reading that shows the check can fail."""
    now = time.time() if now is None else now
    p = parse(text)
    if p["kind"] == "unreadable":
        return None, "outcome check refused: %s" % p["why"]
    if p["kind"] == "cmd" and VACUOUS.match(p["cmd"]):
        return None, ("outcome check refused: %r passes whatever the work did, so it can close an item that is not done. "
                      "Path to pass: a command that exits 1 until the work is done (grep -q, test -f, a selftest)." % p["cmd"])
    verdict, out = run(text, root)
    head = (out or "")[:OUT_IN_EVENT]
    if verdict == "unmeasured":
        return None, ("outcome check refused: it is unmeasured here (%s). Path to pass: repair the check so it reads "
                      "holds or fails from the clone root." % head)
    if verdict == "fails":
        ahead = unpublished_named(p, root)
        if ahead:
            return None, ("outcome check refused: it names %s, which differs here from origin/main, and the beats run "
                          "origin's copy: there it may hold, and close the item before the work lands. Path to pass: "
                          "put the new check in a new file (absent on origin it reads unmeasured until it lands), or "
                          "shape before you edit %s; pull first if this clone is behind origin." % (
                              ", ".join(ahead), "it" if len(ahead) == 1 else "them"))
        return {"verdict": "fails", "at": int(now), "out": head}, None
    if filed_ts is not None:
        then, rev = at_commit(text, root, filed_ts)
        if then == "fails":
            return {"verdict": "fails", "at": int(now), "rev": rev[:12], "out": "holds now; failed at %s, where the "
                    "item was filed" % rev[:12]}, None
        if then == "holds":
            gone = "it held already at %s, where the item was filed" % rev[:12]
        else:
            gone = rev
    else:
        gone = "the item is new"
    if holds_why and str(holds_why).strip():
        return {"verdict": "holds", "at": int(now), "why": str(holds_why).strip(), "out": head}, None
    return None, ("outcome check refused: it holds now and cannot be seen failing (%s), so it cannot tell done from not "
                  "done. Path to pass: a check that fails until the work is done, or --holds-why \"<why it cannot be "
                  "seen failing>\" when the work is done already." % gone)


# ---- the beat -------------------------------------------------------------------------------------------------------

def check_root():
    return os.environ.get("RM_LIST_EFFECT_ROOT") or REPO


def sdir(create=True):
    d = os.environ.get("RM_LIST_EFFECT_DIR")
    if not d:
        import doorbell
        d = os.path.join(doorbell.state_dir(), "list_effect")
    if create:
        os.makedirs(d, exist_ok=True)
    return d


def _world(observe=None):
    """-> the World of the ledger, folded with `observe` (replay's observer). An observer marked `world_free` (it reads
    only the events and their `ok`) is called over the finished fold instead
    (model.replay_observer), so that the World can be the machine's kept one when this program shares it
    (ledger_index.share)."""
    import model as LM
    if os.environ.get("RIMFLOW_LEDGER"):        # a throwaway ledger, as cli._bind_paths reads it
        LM.EVENTS = os.environ["RIMFLOW_LEDGER"]
    if os.environ.get("RIMFLOW_ITEMS"):
        LM.ITEMS = os.environ["RIMFLOW_ITEMS"]
        LM.CLOSED = os.path.join(LM.ITEMS, "closed")
    if observe is None or not getattr(observe, "world_free", False) or not LM._LI.sharing():
        return LM.replay(observe=observe)
    evs = LM.read()
    world = LM.replay(evs)
    LM.replay_observer(evs, world, observe)
    return world


LIVE_WAIT, LIVE_BLIND = 5, 6          # close results separate from a refused close
LIVE_WAIT_PREFIX = "close: live promise pending: "


def close_item(iid, text, why, publish, ring_class=None, live=None):
    """`rimflow close <iid> --no-code <text>` as the pipeline's act. -> (rc, output). An item that is already done is
    closed (rc 0): its own run closed it between the tick's read and this close. ring_class: `--ring-class` for an alarm
    item whose ring read real state truly (the upkeep pass closes such an item once its alarm reads clear). live: the
    `--live` line, for an alarm item that holds none."""
    argv = [sys.executable, os.path.join(HERE, "cli.py"), "close", iid, "--no-code", text, "--seat", "BENCH",
            "--why", why] + (["--publish"] if publish else []) + (["--ring-class", ring_class] if ring_class else []) \
        + (["--live", live] if live else [])
    env = dict(os.environ)
    env["RM_ROLE_UNIT"] = os.environ.get("RM_ROLE_UNIT") or UNIT
    env["RIMFLOW_SEAT"] = "BENCH"
    for k in ("CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID"):     # never a window's session
        env.pop(k, None)
    try:
        r = subprocess.run(argv, cwd=REPO, env=env, capture_output=True, text=True, timeout=CLOSE_TIMEOUT_S,
                           stdin=subprocess.DEVNULL, errors="replace")
    except (OSError, subprocess.TimeoutExpired) as e:
        return 99, "%s: %s" % (type(e).__name__, e)
    said = ((r.stdout or "") + (r.stderr or "")).strip()
    pending = next((line for line in (r.stdout or "").splitlines() if line.startswith(LIVE_WAIT_PREFIX)), None)
    if pending and r.returncode in (0, 4):   # the note can be published through the normal success path
        return LIVE_WAIT, said
    if r.returncode and re.search(r"(?<![A-Za-z0-9_])%s is already `done`" % re.escape(iid), said):
        # Model's SECOND-close refusal: this item's run closed it first.
        return 0, said
    if r.returncode and "WRITTEN, NOT PUBLISHED" in said and "closed at" in said:
        return WRITTEN_NOT_LANDED, said         # the close stands and only waits for its publish: not a refusal
    if r.returncode:
        return r.returncode, refusal_line(said)
    return r.returncode, said


WRITTEN_NOT_LANDED = 4      # a rimflow write's --publish exit: the event stands, its landing failed (ledger_landing.py)


# The publish wrapper's line after a verb that wrote nothing: a consequence of the refusal, never its cause.
NOTHING_TO_PUBLISH = "nothing to publish: this command wrote no ledger or prose path"
# Match specific gates first. The close gate uses "has not earned its close" for guards and commit faults too.
# Each row holds the cause, the gate's words, the brief repair for the tick, and the action for the closing run.
CLOSE_CAUSES = (
    ("a card's picked option names work the close does not account for", re.compile(r"decided by card"),
     "name each piece of work in the close's words (done in <sha> | filed <ID>)",
     "account for each piece of work named on the card (`done in <sha>` or `filed <ID>`) in the close words, "
     "then run `python3 src/RimMandrake/rimflow/cli.py close {item} ...` again in this same run"),
    ("an operational item needs its live line",
     re.compile(r"needs a live line|live line does not hold|Live promise needed|--live"),
     "close with --live naming what must stay alive (CLAUDE.md §An operational item is done only when it is running)",
     "verify what must stay alive holds now, then run `python3 src/RimMandrake/rimflow/cli.py close {item} --sha "
     '<published sha> --live "<unit=...|hook=...|once: ...>" --publish` again in this same run'),
    ("unbuilt parts named without a remainder ticket",
     re.compile(r"--remainder|--no-remainder|parts named as not built|\bunbuilt\b", re.I),
     'file the remainder ticket or pass --remainder <ID> / --no-remainder "<why>"',
     "file the remainder ticket (or confirm none is owed) and pass `--remainder <ID>` or "
     '`--no-remainder "<why>"` on `python3 src/RimMandrake/rimflow/cli.py close {item} ...` again in this same run'),
    ("the close commit (--sha) is missing, unpublished or wrong",
     re.compile(r"needs --sha|is a local commit|touches nothing but the ledger|changes only the ledger|"
                r"touches none of the \d+ paths|does not resolve to a commit|--no-code needs the words|"
                r"--sha names the commit"),
     "land with ./publish and pass the published --sha <sha> (or --why / --no-code)",
     "land your changes with `./publish` and pass the published sha on `python3 src/RimMandrake/rimflow/cli.py "
     "close {item} --sha <published sha> --publish` (or `--why` / `--no-code` if applicable) again in this same run"),
    ("a guard", re.compile(r"\bguard\b", re.I), "read the guard's own line: it names its path to pass",
     "show the class guard test failing with `python3 src/RimMandrake/rimflow/cli.py guard {item} --test "
     "<selftest*.py>`, commit and publish the fix and test, then run `python3 src/RimMandrake/rimflow/cli.py "
     "close {item} --sha <published sha> --publish` again in this same run"),
    ("an owed criterion", re.compile(r"has not earned its close|still owes|owed criterion|An owed criterion"),
     "verify the criterion at its level (rimflow verify --criterion), or a Work run does the owed work",
     "verify each owed criterion at its level (`python3 src/RimMandrake/rimflow/cli.py verify {item} --criterion <C> "
     '--result pass --config <cfg> --evidence <path>`) or pass `--evidence "<what ran and its result>"`, then '
     "run `python3 src/RimMandrake/rimflow/cli.py close {item} ...` again in this same run"),
)

RUN_REPAIRS = tuple(c[0] for c in CLOSE_CAUSES)


def _refusal_text(said):
    return " ".join(" ".join(ln.split()) for ln in str(said or "").splitlines()
                    if ln.strip() and ln.strip() != NOTHING_TO_PUBLISH)


def _close_cause(text):
    head = _refusal_head(text)
    if head is not None and head not in RUN_REPAIRS:
        return None
    # The wrap and the close gate's boilerplate both mention repairs that might have nothing to do with this refusal.
    body = re.sub(r"^close refused \(.+?\):\s*", "", text)
    body = re.split(r"\bA criterion passes with\b|;\s*repair:", body, maxsplit=1)[0]
    # Preserve a readable specific cause under a legacy generic heading, and the named
    # cause when its body was truncated. Both use the existing specific-first ordering.
    return next(((cause, brief, repair) for cause, rx, brief, repair in CLOSE_CAUSES
                 if cause == head or rx.search(body)), None)


def close_repair(iid, said):
    """Return the known refusal cause and its repair for this item, or None."""
    match = _close_cause(_refusal_text(said))
    if match:
        cause, _, repair = match
        return cause, repair.format(item=iid)
    return None


def _refusal_head(why):
    """-> the <cause> inside 'close refused (<cause>): ...' (allowing nested parens such as '(--sha)'), else None."""
    s = str(why or "")
    m = re.match(r"close refused \((.+?)\):", s)
    if m:
        return m.group(1)
    m = re.match(r"close refused \(([^)]*)\)", s)
    return m.group(1) if m else None


def refusal_line(said):
    """-> 'close refused (<cause>): <the close's own words>; repair: <repair>'. The publish wrapper's line is dropped."""
    text = _refusal_text(said)
    match = _close_cause(text)
    if match:
        cause, repair, _ = match
        return "close refused (%s): %s; repair: %s" % (cause, text, repair)
    return "close refused (a cause this tool does not know): %s" % (text or "(the close printed nothing)")


def conductor_need(text, now, path=None, source="list_effect"):
    """One Needs Conductor line in the Conductor log (guarded from a test process), labelled by source."""
    import detached_helper as DH
    import doorbell
    import conductor_log_guard
    path = path or DH.conductor_log_path()
    if (os.path.abspath(path) == os.path.abspath(DH.REAL_LOG)
            and os.environ.get("RM_DISPATCHER_STATE", doorbell.DEFAULT_STATE) != doorbell.DEFAULT_STATE):
        raise RuntimeError("refusing to write the REAL conductor log from a test process: " + path)
    conductor_log_guard.refuse_if_test(path)
    conductor_log_guard.append(path, "\n%s — NEEDS CONDUCTOR (%s): %s\n" % (DH.iso(now), source, text))
    return path
