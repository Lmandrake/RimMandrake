#!/usr/bin/env python3
"""list_effect.py: an outcome check on a list item, and the timed beat that closes an item whose check passes.

Item RIMMANDRAKE_BUILD_LIST_OUTCOME_CHECKS_SEVEN_DONE_NEVER_CLOSED, step 1 of
design/specs/2026-11-22-coordination-every-agent-must-use/plan.md. Page: design/specs/2026-11-22-list-outcome-checks/
boundary.md; selftest: selftest_list_effect.py. Why: 7 of the 48 Conductor debts in the census of 2026-11-22 were done
and never closed. No model, no tokens. It LAUNCHES NOTHING and files nothing (step 2 adds the launch).

A check is one string on the item (`rimflow file --effect`, `rimflow effect <ID> --check`):
    path-has:<repo path>::<text>     the file holds the text            (a missing file: fails)
    path-lacks:<repo path>::<text>   the file exists without the text   (a missing file: unmeasured)
    cmd:<shell command>              bash -c from the clone root: exit 0 holds, 1 fails, anything else unmeasured
A check is accepted only when it is seen failing: now, or (a path check) at the commit where the item was filed, or the
filer states why it cannot be (`--holds-why`). A vacuous command is refused always.

    python3 src/RimMandrake/rimflow/list_effect.py tick [--apply]    one beat; closes only with --apply
    python3 src/RimMandrake/rimflow/list_effect.py status            the last reading
    python3 src/RimMandrake/rimflow/list_effect.py check "<check>"   run one check here: holds|fails|unmeasured, output
    python3 src/RimMandrake/rimflow/list_effect.py closed [--started] ID...   a check's helper: exit 0 every ID is
            done, dropped or superseded (--started: or taken up: doing, built, validated); 1 one is not (named, never
            filed included); 2 the ledger could not be read
            (a check reads `cmd:python3 src/RimMandrake/rimflow/list_effect.py closed A B`)

Per open item that carries a check, one decision:
    pipeline_paused | off | blind   the pause, a `pipe off` (all, family:list_effect, item:<ID>), or an unreadable store
    work            the check fails (step 2 launches one helper; this step does nothing)
    blind           the check could not be run: nothing
    alarm_clear_wait the check holds, but the item's alarm still rings (list_dispatch.settled_ring_waits): no close until
                    it reads clear
    run_live        the check holds, but a run holds the item (run_hold: its live unit, its live bundle or its lease): no
                    close until that run ends; could not look whether a run holds it: blind
    closed_by_check the check holds: `rimflow close --no-code` with the check, head sha and output (seat BENCH,
                    role_unit rm-list-effect.service: the pipeline's act, never his or the Conductor's)
    close_refused   `rimflow close` refused: said once on the Needs Conductor line per refusal cause at one state of
                    the open item, never while a live run works it; no second close until the item or its check
                    changes (a program never sends the same refused input again unchanged)
    would_close     a dry beat
Runs on rm-list-effect.timer from the dispatch clone. Reading: <RM_DISPATCHER_STATE>/list_effect/reading.json
(RM_LIST_EFFECT_DIR overrides); evidence/<ID>-<epoch>.txt beside it holds each close's whole output.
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

ITEM = "RIMMANDRAKE_BUILD_LIST_OUTCOME_CHECKS_SEVEN_DONE_NEVER_CLOSED"
UNIT = "rm-list-effect.service"
FAMILY = "list_effect"
CLOSED = ("done", "dropped", "superseded")
FORMS = "path-has:<repo path>::<text>, path-lacks:<repo path>::<text>, cmd:<shell command>"
PAC = dt.timezone(dt.timedelta(hours=-8), "PST")
# Hang guard (the class of call_deadline_lint.py): a check command that never ends would hold this beat's lock and stop
# every later check. Set far above a real check (a grep or one selftest: seconds), never a speed bar.
# budget: danger=a check command that never ends holds this beat's lock and stops every later check; never reached in the 14
# budget: days to 2026-11-24; no record of its run
CMD_TIMEOUT_S = 600

# A list_dispatch tick has a bare PATH, so a `cmd:python.exe ...` check exited 127 and held its item as unmeasured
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


def holds(text, root):
    """-> "holds" | "fails" | "unmeasured"."""
    return run(text, root)[0]


def decide(item, verdict):
    """-> close | work | blind | no_effect | closed. item = {"state", "effect"}."""
    if (item or {}).get("state") in CLOSED:
        return "closed"
    if not (item or {}).get("effect"):
        return "no_effect"
    return {"holds": "close", "fails": "work"}.get(verdict, "blind")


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


def _read(p, default):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _write(p, obj):
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
    os.replace(p + ".tmp", p)


def pac(t):
    return dt.datetime.fromtimestamp(t, PAC).strftime("%Y-%m-%d %I:%M %p %Z").replace(" 0", " ")


def _world(observe=None):
    """-> the World of the ledger, folded with `observe` (replay's observer). An observer marked `world_free` (it reads
    only the events and their `ok`, as list_dispatch.Openings) is called over the finished fold instead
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


def _events():
    import model as LM
    if os.environ.get("RIMFLOW_LEDGER"):
        LM.EVENTS = os.environ["RIMFLOW_LEDGER"]
    return LM.read()


def _pause(now):
    import pipeline_pause as PP     # an unreadable pause store reads paused (its own rule)
    return PP.blocks(None, now)


def _blocked(iid):
    import control as C
    return C.blocked({"family": FAMILY, "item": iid})


LIVE_WAIT, LIVE_BLIND = 5, 6          # shared close results for both ticks, separate from a refused close
LIVE_WAIT_PREFIX = "close: live promise pending: "


def close_item(iid, text, why, publish, ring_class=None, live=None):
    """`rimflow close <iid> --no-code <text>` as the pipeline's act. -> (rc, output). An item that is already done is
    closed (rc 0): its own run closed it between the tick's read and this close. ring_class: `--ring-class` for an alarm
    item whose ring read real state truly (list_dispatch closes such an item once its alarm reads clear). live: the
    `--live` line, for an alarm item that holds none (list_dispatch.ALARM_ONCE_LINE)."""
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


def run_can_repair(why):
    """-> the cause of a refused close's line (refusal_line) when a run can do its repair (RUN_REPAIRS), else None."""
    match = _close_cause(_refusal_text(why))
    return match[0] if match else None


def same_run_refusal(iid, said):
    """-> form_fault.refusal(...) ('REFUSED (form): ...\\nREPAIR: ...') returning a repairable close refusal with its
    concrete path to pass directly to the closing run so the same run repairs and runs `cli.py close` again (CLAUDE.md
    §A fault of form is repaired where it is found). -> None for an unknown cause or empty input. Never raises."""
    item = str(iid or "").strip() or "<ID>"
    match = close_repair(item, said)
    if not match:
        return None
    cause, repair = match
    import form_fault as FF
    return FF.refusal("%s: %s: %s" % (item, cause, _refusal_text(said)), repair)


def lane_takes(it, mods=None):
    """-> True when the Workshop Pipeline's lane works the item (it is no one mod's work by mod_work), False when it is a
    mod's. Raises when that could not be read (the caller rings, as before). Only a lane item's refusal goes to a lane
    run."""
    import model as LM
    import mod_work as MW
    r = MW.reading(it, MW.mods() if mods is None else mods, LM.ITEMS)
    if not isinstance(r, dict) or r.get("unreadable"):
        raise RuntimeError("mod_work could not read it: %s" % (r.get("unreadable") if isinstance(r, dict) else r))
    return not r.get("mod")


def refusal_line(said):
    """-> 'close refused (<cause>): <the close's own words>; repair: <repair>'. The publish wrapper's line is dropped."""
    text = _refusal_text(said)
    match = _close_cause(text)
    if match:
        cause, repair, _ = match
        return "close refused (%s): %s; repair: %s" % (cause, text, repair)
    return "close refused (a cause this tool does not know): %s" % (text or "(the close printed nothing)")


def refusal_cause(why):
    """-> the cause a refused close's line names (refusal_line), else the whole line: the ring's key."""
    head = _refusal_head(why)
    return head if head is not None else " ".join(str(why or "").split())


def live_runs_on(iid, records=None, lane_status=None):
    """Return live detached and Workshop worker units on the item. An unreadable run state raises."""
    import detached_helper as DH
    units = [rec["unit"] for rec in (DH.all_records() if records is None else records) if rec.get("item") == iid
             and rec.get("status") in ("launching", "running") and DH.live_status(rec) in ("launching", "running")]
    if units:
        return units

    import codex_lane as CL
    try:
        lane = (lane_status or CL.saved_status)()
    except FileNotFoundError:
        return []
    rec = lane.get("items", {}).get(iid)
    if not rec or rec.get("state") != "sent":
        return []
    # The lane records a remote attempt before sending it. Read the current receipt, even if
    # Workshop has yet to record the end (or the launch acknowledgement) in its saved state.
    CL.sync_host_results({"items": {iid: rec}})
    alive = CL.sent_alive(rec)
    if alive is False:
        return []
    if alive is True and rec.get("unit"):
        return [rec["unit"]]
    import game_names
    raise RuntimeError("Workshop cannot confirm unit state for %s on %s" %
                       (rec.get("unit") or rec.get("attempt"), game_names.show_machine(rec.get("host") or "this host")))


def live_bundle_of(iid):
    """-> the id of a live work bundle that holds the item as a member, or None. Raises when the store cannot be read."""
    import work_bundle as WB
    return _bundle_items(WB.all_bundles()).get(iid)


def _bundle_items(bundles):
    import work_bundle as WB
    grouped = {}
    for bid, rec in sorted(bundles.items()):
        if rec.get("state") in WB.LIVE_STATES:
            for item in rec.get("members") or []:
                grouped.setdefault(item, bid)
    return grouped


class _BeatReads:
    """Lazy store snapshots for one beat; a close invalidates holds before the next item is read."""

    def __init__(self):
        self.holds = {}
        self.mods = None

    def invalidate(self):
        self.holds.clear()

    def _kept(self, key, load):
        if key not in self.holds:
            self.holds[key] = load()
        return self.holds[key]

    def live_runs(self, iid):
        import detached_helper as DH
        import codex_lane as CL

        def records():
            grouped = {}
            for rec in DH.all_records():
                grouped.setdefault(rec.get("item"), []).append(rec)
            return grouped

        def lane():
            try:
                return CL.saved_status()
            except FileNotFoundError:
                return {"items": {}}

        return self._kept(("runs", iid), lambda: live_runs_on(
            iid, self._kept("records", records).get(iid, []), lambda: self._kept("lane", lane)))

    def bundle_of(self, iid):
        import work_bundle as WB

        def bundles():
            return _bundle_items(WB.all_bundles())

        return self._kept("bundles", bundles).get(iid)

    def lane_takes(self, it):
        import mod_work as MW
        if self.mods is None:
            self.mods = MW.mods()
        return lane_takes(it, self.mods)


def run_hold(it, now, ended, units=(), bundle=None):
    """-> why a run holds the item, else None. Pure over its inputs. A run holds it when its unit is live (units), a live
    work bundle holds it (bundle), or its lease holds it (work_bundle.lease_hold: a live lease, or a launched run's lapsed
    lease while no end note names its unit, `ended`; also a live lease on any open state such as built/validated). Item
    RIMMANDRAKE_HOLD_EFFECT_CLOSE_WHILE_RUN_LIVE_TWO_MISFIRES and RIMMANDRAKE_REPAIR_REFUSED_CLOSE_IN_SAME_RUN_NOT_COLD_CLOSE_FIX."""
    import model as LM
    import work_bundle as WB
    if units:
        return "run %s is live on it" % ", ".join(units)
    if bundle:
        return "the live work bundle %s holds it" % bundle
    lh = WB.lease_hold(it, now, ended)
    if lh is True:
        ls = getattr(it, "lease", None) or {}
        return "its lease is live to %s (%s)" % (ls.get("expires"), ls.get("role_unit") or ls.get("seat") or "a window")
    if lh:
        return lh
    if getattr(it, "state", None) not in CLOSED and LM.lease_status(it, now) == "live":
        ls = getattr(it, "lease", None) or {}
        return "its lease is live to %s (%s)" % (ls.get("expires"), ls.get("role_unit") or ls.get("seat") or "a window")
    return None


HOLD_TAIL = "; the tick closes it after that run ends (or that run closes it)"


def close_handoff(iid, row, now, evidence, ring=None):
    """Record the result against the ledger after the close command has returned."""
    ticket_state = None
    try:
        ticket_state = HR.ledger_state(iid)
        record = {"writer": "list_effect", "ticket": iid, "ticket_state": ticket_state, "evidence": evidence}
        if ring is None:
            record.update(kind="check holds and item closed, still told", outcome="done")
        else:
            closed = ticket_state in HR.CLOSED
            record.update(kind="check holds, close refused", outcome="refused",
                          reason="already-closed" if closed else "close-refused",
                          text=f"NEEDS CONDUCTOR (list_effect): {ring['text']}")
        row["handoff_record"] = HR.write(record, now=dt.datetime.fromtimestamp(now, dt.timezone.utc))[0]
    except (OSError, HR.Refused) as exc:
        row["handoff_failed"] = str(exc)
    return ticket_state


# One ring per refusal cause at one state of the item (its check, its state word): a run's note changes the item, so
# the beat sends the close again, and the same refusal then rang again each beat. No ring while a live run works the
# item: the run's own end line reaches the Conductor, and the ring waits for it. Why: item
# RIMMANDRAKE_RING_REFUSED_CLOSE_ONCE_FOUR_RINGS_ONE_ITEM, four lines for TELEMETRY_COLONY_VITALS_BUILD_SPEC_SAID_SO
# (one owed criterion) on 2026-11-27 while run rm-detached-bench-telemetry-colony-vitals-build-spec-said-1795778940
# worked to earn it.
def ring_once(iid, s, row, fx, do_need, now):
    """Say the item's pending ring (s["ring"]) on the Needs Conductor line unless the same cause at the same state was
    said already (s["rung"]) or a live run works the item (the ring stays pending for a later beat)."""
    ring = s.get("ring")
    if not ring:
        return
    rung = s.get("rung") or {}
    if rung.get("key") == ring["key"]:
        s.pop("ring", None)
        row["why"] = "%s | no ring: this cause at this state was said to the Conductor at %s" % (
            row.get("why"), pac(rung.get("at") or now))
        return
    try:
        units = fx.get("live_runs", live_runs_on)(iid)
    except Exception as e:  # noqa: BLE001 - could not look whether a run is live: it rings, as before
        units = []
        row["live_could_not_look"] = "could not look whether a run is live on it: %s: %s" % (type(e).__name__,
                                                                                           _one(e, 200))
    if units:
        row["why"] = ("%s | no ring while run %s works the item: it rings once after that run ends, if this refusal "
                      "still stands" % (row.get("why"), ", ".join(units)))
        return
    ticket_state = close_handoff(iid, row, now, ring.get("evidence"), ring)
    if ticket_state in HR.CLOSED:
        row["why"] = "%s | no ring: the ticket is %s" % (row.get("why"), ticket_state)
        s.pop("ring", None)
        return
    try:
        if HR.old_line_owed(row.pop("handoff_record", None)):   # live: a program takes the record (§7 step 3)
            do_need(ring["text"], now)
    except Exception as e:  # noqa: BLE001 - said on the row; the ring stays pending for the next beat
        row["need_failed"] = "%s: %s" % (type(e).__name__, e)
        return
    s["rung"] = {"key": ring["key"], "at": now}
    s.pop("ring", None)


def conductor_need(text, now, path=None, source="list_effect"):
    """One Needs Conductor line in the Conductor log (the guards red_dispatch.conductor_need uses), labelled by source."""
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


def _one(s, n):
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[: n - 1] + "…"


def tick(apply=False, publish=True, root=None, fx=None, now=None):
    """One beat. -> the reading. fx (tests): pause(now), blocked(iid), close(iid, text, why, publish), need(text, now),
    run_many(texts, root, world, write) (check_once.run_many), lane_takes(it), live_runs(iid) (live_runs_on),
    bundle_of(iid) (live_bundle_of), events() (the ledger's events, for the end notes of runs)."""
    fx = fx or {}
    root = root or check_root()
    now = time.time() if now is None else now
    d = sdir(create=apply)
    lock = None
    if apply:
        lock = open(os.path.join(d, "tick.lock"), "w")
        fcntl.flock(lock, fcntl.LOCK_EX)
    try:
        return _tick(apply, publish, root, fx, now, d)
    finally:
        if lock:
            lock.close()


def _tick(apply, publish, root, fx, now, d):
    reads = _BeatReads()
    fx = dict(fx)
    for name in ("live_runs", "bundle_of", "lane_takes"):
        fx.setdefault(name, getattr(reads, name))
    st = _read(os.path.join(d, "state.json"), {}) if apply else {}
    items_st = st.setdefault("items", {})
    w = _world()
    pause = fx.get("pause", _pause)
    blocked = fx.get("blocked", _blocked)
    do_close = fx.get("close", close_item)
    do_need = fx.get("need", conductor_need)
    try:
        paused = pause(now)
    except Exception as e:  # noqa: BLE001 - a pause that cannot be read is a pause
        paused = "the pause store could not be read (%s: %s)" % (type(e).__name__, e)
    got = _git(root, "rev-parse", "--short=12", "HEAD")
    head = got.value.strip() if got.ok else "UNMEASURED (%s)" % got.cause
    rows, todo = {}, []
    for iid in sorted(w.items):
        it = w.items[iid]
        eff = getattr(it, "effect", None)
        if not eff or it.state in CLOSED:
            continue
        row = rows[iid] = {"effect": eff, "state": it.state}
        if paused:
            row["decision"], row["why"] = "pipeline_paused", paused
            continue
        try:
            off = blocked(iid)
        except Exception as e:  # noqa: BLE001 - a store that cannot be read is never "nothing is off"
            row["decision"] = "blind"
            row["why"] = "the control store could not be read (%s: %s)" % (type(e).__name__, e)
            continue
        if off:
            row["decision"], row["why"] = "off", off
            continue
        todo.append(iid)
    # each check once, in parallel under a bound, a kept result where its reads are unchanged (check_once.py)
    import check_once
    ran, cstats = fx.get("run_many", check_once.run_many)([rows[i]["effect"] for i in todo], root, world=w,
                                                          write=apply)
    ended = None        # the units whose end note is on the ledger, read once at the first item whose check holds
    for iid in todo:
        it, row = w.items[iid], rows[iid]
        eff = row["effect"]

        def put(decision, why, row=row):
            row["decision"], row["why"] = decision, why
        verdict, out = ran.get(eff) or ("unmeasured", "the check was not run")
        row["verdict"] = verdict
        dec = decide({"state": it.state, "effect": eff}, verdict)
        if dec == "work":
            put("work", "the check fails: %s" % _one(out, 200))
            continue
        if dec != "close":
            put("blind", "the check is unmeasured: %s" % _one(out, 200))
            continue
        fp = [eff, len(it.history)]
        s = items_st.setdefault(iid, {})
        ref = s.get("refused") or {}
        if ref.get("fp") == fp:
            put("close_refused", ref.get("why") or "refused")
            if ref.get("close_repair"):
                row["close_repair"] = ref["close_repair"]
            ring_once(iid, s, row, fx, do_need, now)       # a ring that a live run held back
            continue
        try:
            units = fx.get("live_runs", live_runs_on)(iid)
            bundle = None if units else fx.get("bundle_of", live_bundle_of)(iid)
            import model as LM
            import work_bundle as WB
            if (ended is None and not units and not bundle and it.state == "doing"
                    and LM.lease_status(it, now) == "lapsed" and (it.lease or {}).get("role_unit")):
                ended = WB.ended_runs(fx["events"]() if "events" in fx else _events())
            held = run_hold(it, now, ended or set(), units=units, bundle=bundle)
        except Exception as e:  # noqa: BLE001 - could not look whether a run holds it: never "no run", so no close
            put("blind", "the check holds, but the tick could not look whether a run holds the item (%s: %s), so it "
                         "sends no close" % (type(e).__name__, _one(e, 200)))
            continue
        if held:
            put("run_live", "the check holds and %s%s" % (held, HOLD_TAIL))
            continue
        import list_dispatch as LD
        waits = LD.settled_ring_waits(LD.alarm_facts(it))
        if waits:
            put("alarm_clear_wait", waits)
            continue
        if not apply:
            put("would_close", "the check holds: %s" % _one(out, 200))
            continue
        evid = os.path.join(d, "evidence")
        os.makedirs(evid, exist_ok=True)
        epath = os.path.join(evid, "%s-%d.txt" % (iid, int(now)))
        with open(epath, "w", encoding="utf-8") as f:
            f.write("check: %s\nroot: %s\nhead: %s\nat: %s\nverdict: holds\n\n%s\n" % (eff, root, head, pac(now), out))
        text = "outcome check holds at %s: %s | output: %s | evidence %s" % (
            head, eff, _one(out, OUT_IN_EVENT) or "(none)", epath)
        rc, said = do_close(iid, text, "pipeline act (list_effect tick, %s): the item's outcome check holds" % UNIT,
                            publish)
        reads.invalidate()
        ended = None
        row["evidence"] = epath
        if rc in (0, WRITTEN_NOT_LANDED):
            close_handoff(iid, row, now, epath)
            put("closed_by_check", ("closed: %s" % _one(out, 200)) if rc == 0 else
                ("closed; the event is written, not landed yet: %s" % _one(said, 200)))
            for k in ("refused", "ring", "rung"):
                s.pop(k, None)
            continue
        if rc in (LIVE_WAIT, LIVE_BLIND):
            os.unlink(epath)
            row.pop("evidence", None)
            put("blind" if rc == LIVE_BLIND else "close_refused", _one(said, 600))
            continue
        why = _one(said, 600) or "rc %s" % rc
        s["refused"] = {"fp": fp, "why": why, "at": now}
        put("close_refused", why)
        takes = False
        if run_can_repair(why):
            try:
                takes = fx.get("lane_takes", lane_takes)(it)
            except Exception as e:  # noqa: BLE001 - could not look whether the lane works it: it rings, as before
                row["lane_could_not_look"] = "%s: %s" % (type(e).__name__, _one(e, 200))
        if takes:
            import form_fault as FF
            s.pop("ring", None)
            repair_msg = same_run_refusal(iid, why)
            if repair_msg:
                row["close_repair"] = repair_msg
            repair_tail = _one(FF.repair_of(repair_msg), 200) if repair_msg else ""
            row["why"] = ("%s | no ring: the closing run repairs this in the same run%s; list_dispatch starts one cold "
                          "close-fix fallback only if the closing run has already ended without closing, and rings the "
                          "Conductor only if that run ends without it"
                          % (why, " (%s)" % repair_tail if repair_tail else ""))
            s["refused"].update(why=row["why"], close_repair=repair_msg)
            continue
        s["ring"] = {"key": [eff, it.state, refusal_cause(why)], "evidence": epath,
                     "text": "%s: its outcome check holds (%s) but `rimflow close` refused: %s. The list_effect tick sends "
                             "no second close until the item or its check changes, and says this cause once." % (
                                 iid, eff, _one(why, 300))}
        ring_once(iid, s, row, fx, do_need, now)
    counts = {}
    for r in rows.values():
        counts[r["decision"]] = counts.get(r["decision"], 0) + 1
    rd = {"schema": 1, "at": now, "at_pac": pac(now), "root": root, "head": head, "apply": apply, "counts": counts,
          "checks": cstats, "items": rows}
    for iid in list(items_st):
        if not items_st[iid] or (iid in w.items and w.items[iid].state in CLOSED):
            del items_st[iid]
    if apply:
        _write(os.path.join(d, "state.json"), st)
        _write(os.path.join(d, "reading.json"), rd)
        with open(os.path.join(d, "ticks.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps({"at": now, "counts": counts,
                                "closed": [i for i, r in rows.items() if r["decision"] == "closed_by_check"]}) + "\n")
    return rd


STARTED = ("doing", "built", "validated")


def closed_main(ids, started=False):
    """-> exit code: 0 every id is terminal (started: or doing, built, validated), 1 one is not or was never filed, 2 the
    ledger could not be read or no id was given."""
    if not ids:
        print("closed: name at least one item")
        return 2
    try:
        w = _world()
    except Exception as e:  # noqa: BLE001 - could not look is its own exit
        print("UNMEASURED: the ledger could not be read (%s: %s)" % (type(e).__name__, e))
        return 2
    open_ = []
    for i in ids:
        it = w.items.get(i)
        st = "never filed" if it is None else it.state
        print("%-12s %s" % (st, i))
        if it is None or it.state not in CLOSED + (STARTED if started else ()):
            open_.append(i)
    print("%d of %d %s" % (len(ids) - len(open_), len(ids), "started or closed" if started else "closed"))
    return 1 if open_ else 0


def _print(rd):
    for iid, r in sorted(rd["items"].items()):
        print("%-64s %-16s %s" % (iid, r["decision"], _one(r.get("why"), 160)))
    print("list_effect %s at %s: %d item(s) with a check; %s" % (
        "beat" if rd.get("apply") else "dry beat", rd["at_pac"], len(rd["items"]),
        ", ".join("%s %d" % kv for kv in sorted(rd["counts"].items())) or "nothing to do"))


def main(argv=None):
    import ledger_index     # the ledger's reads and folds here are the machine's kept current state, equal to a
    ledger_index.share()    # whole read and fold (design/specs/2026-12-12-ledger-current-state/boundary.md)
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("tick")
    t.add_argument("--apply", action="store_true", help="close and write state; without it, a dry beat")
    sub.add_parser("status")
    c = sub.add_parser("check")
    c.add_argument("text")
    k = sub.add_parser("closed")
    k.add_argument("ids", nargs="*")
    k.add_argument("--started", action="store_true", help="an item taken up (doing, built, validated) also passes")
    o = ap.parse_args(argv)
    if o.cmd == "closed":
        return closed_main(o.ids, o.started)
    if o.cmd == "tick":
        _print(tick(apply=o.apply))
        return 0
    if o.cmd == "status":
        rd = _read(os.path.join(sdir(create=False), "reading.json"), None)
        if not rd:
            print("UNMEASURED: no reading yet at %s" % os.path.join(sdir(create=False), "reading.json"))
            return 2
        _print(rd)
        return 0
    v, out = run(o.text, check_root())
    print(v)
    if out:
        print(out)
    return {"holds": 0, "fails": 1}.get(v, 2)


if __name__ == "__main__":
    sys.exit(main())
