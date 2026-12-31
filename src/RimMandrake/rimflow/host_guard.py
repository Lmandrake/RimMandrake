"""host_guard.py - one driver per game, per MACHINE, for scripts as well as windows (BRIDGE_LOCK_WIDEN_ONE_PER_HOST).

Two machines each run a RimWorld: Archmagi (the interactive lane) and SteveDesktop (the batch test centre). Each
machine's game has exactly one guard: that machine's own process-keyed driver lock (driver_lock.py, the file
`rmpaths scratch/DRIVER_LOCK.json` on THAT machine's data root). `rimflow bridge take` already takes it for a window;
this module lets a SCRIPT take the same lock - the testq worker, the dispatcher's Archmagi backfill, modcheck,
deploy and rw_game.sh - so a window and a script can never both drive one game.

  * The holder of a script take is the script's OWN process (not the nearest `claude` ancestor, which is what a
    window's take uses): the guard is fenced to the process doing the driving and frees the moment it exits.
  * Children inherit the take: a holder exports RM_HOST_GUARD_GEN=<generation> (and adds it to WSLENV so a Windows
    python.exe child sees it); a nested acquire whose generation matches the live lock is a no-op pass-through. So
    `host_guard.py run -- worker` -> rw_game.sh -> modcheck all count as one driver.
  * The driver lock is the one record of who drives a game (game_lock.py, RIMMANDRAKE_BUILD_ONE_GAME_LOCK_CLAIM_FOUR_
    RECORDS_DISAGREE): every window take writes it too, so no second file is consulted.
  * A take made from ANOTHER machine (Archmagi taking SteveDesktop's game for an interactive session) carries that
    machine's identity; driver_lock reads it as "not inspectable" and its heartbeat decides (45 min).

  * 🔴 His OWNER hold lives in this lock too, as `seat: OWNER`, so it binds the clone whose ledger has not seen it:
    neither a take nor --force passes a held OWNER lock (owner, by card 2026-10-30: "45 minutes after my last interaction, or I
    deliberately release it"; 20 min since owner 2026-12-07). This machine cannot measure his interactions, so only a caller that has can pass:
    `rimflow bridge take --host` runs his rule and hands its verdict over as --owner-cleared. A lock with its process
    gone and its heartbeat 45 min old is free here as any other; `rimflow bridge take` still runs his rule on it first
    (HOST_OWNER_HOLD_ENFORCE_ACROSS_CLONES).
  * 🔴 On Archmagi, where his windows, ledger and stamp live, a script take or forced release MEASURES his rule itself
    (owner_interaction.measure, the gatherer `rimflow bridge take` uses) on any OWNER lock, held or past its heartbeat,
    and refuses when it is not takeable or UNMEASURED; --owner-cleared there is not trusted (a free string). Elsewhere
    it stays the only signal, and passing his lock on the heartbeat alone is said on stderr, never silent
    (RIMMANDRAKE_HARDEN_BRIDGE_LOCK_OWNER_HOLES: his chat prompt does not refresh the heartbeat).

CLI (exit 0 ok, 75 held by someone else, 2 usage or lock unusable):
  host_guard.py status [--json]
  host_guard.py take    --seat S --for WHAT [--identity-json J] [--force WHY] [--owner-cleared VERDICT [--owner-heartbeat T]]
  host_guard.py release --seat S [--identity-json J] [--force WHY] [--owner-cleared VERDICT]
  host_guard.py run     --seat S --for WHAT [--force WHY] [--owner-cleared VERDICT] -- CMD [ARGS...]   hold for CMD's life
  host_guard.py remote  HOST status|take|release [same flags]                run it on HOST over ssh
"""
import argparse
import contextlib
import json
import os
import shlex
import socket
import subprocess
import sys

try:                                   # imported as rimflow.host_guard (cli.py) - one copy of model, not two
    from . import driver_lock, owner_interaction
except ImportError:                    # run as a script on the runner or from a shell
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import driver_lock  # noqa: E402
    import owner_interaction  # noqa: E402

ENV_GEN = "RM_HOST_GUARD_GEN"
EX_HELD = 75
# How a host is reached over ssh from the dispatching machine. Only SteveDesktop is remote today.
SSH_TARGETS = {"stevedesktop": os.environ.get("STEVE_WSL", "mandrake@stevedesktop-wsl")}
RUNNER_DIR = os.environ.get("RM_RUNNER_DIR", "~/rm/runner")


def _game_names():
    """Late import of the one map from a game's key to its name (ArchBig, ArchSmall, Steve1, Steve2)."""
    if __package__:
        from . import game_names
    else:
        import game_names
    return game_names


def _model():
    """Late import: model pulls the ledger paths, which a bare `status` on the runner does not need."""
    if __package__:
        from . import model
    else:
        import model
    return model


def local_machine():
    """This machine's key (RM_HOST overrides the hostname), or None when it is not a known game host."""
    name = (os.environ.get("RM_HOST") or socket.gethostname()).strip().lower()
    return name if name in _model().BRIDGE_HOSTS else None


def local_host():
    """This process's bridge key: the machine, plus RM_GAME_INSTANCE when that names a second game ('stevedesktop.b')."""
    machine = local_machine()
    inst = (os.environ.get("RM_GAME_INSTANCE") or "").strip().lower()
    return "%s.%s" % (machine, inst) if machine and inst not in ("", "a") else machine


@contextlib.contextmanager
def instance_env(inst):
    """Aim lock_path() at game `inst` (None: today's) for the block; a shell on one game may take another's lock by name.
    The game this process already means changes nothing, so a lock path a selftest pinned stays pinned."""
    have = (os.environ.get("RM_GAME_INSTANCE") or "").strip().lower()
    if (have if have != "a" else "") == (inst or ""):
        yield
        return
    saved = {k: os.environ.get(k) for k in ("RM_GAME_INSTANCE", "RIMFLOW_DRIVER_LOCK")}
    try:
        if inst:
            import game_instance
            os.environ["RM_GAME_INSTANCE"] = inst
            os.environ["RIMFLOW_DRIVER_LOCK"] = game_instance.lock_path(inst)
            os.makedirs(os.path.dirname(os.environ["RIMFLOW_DRIVER_LOCK"]), exist_ok=True)
        else:
            os.environ.pop("RM_GAME_INSTANCE", None)
            os.environ.pop("RIMFLOW_DRIVER_LOCK", None)
        yield
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def lock_path():
    return driver_lock.lock_path()


def self_identity():
    """The identity of THIS process - a script's guard is fenced to the script, not to the window that started it."""
    me = dict(driver_lock.my_identity())
    pid = os.getpid()
    me["pid"] = pid
    me["start"] = driver_lock._win_start(pid) if os.name == "nt" else driver_lock._proc_start(pid)
    return me


def _reentrant(path):
    """The generation this process may drive under without a take of its own, else None: it inherited a take
    (RM_HOST_GUARD_GEN matches the live lock), or the lock is held by its own WINDOW - a window that ran
    `rimflow bridge take` and then starts modcheck from its shell is one driver, not two."""
    if not path:
        return None
    cur, problem = driver_lock._read(path)
    if problem or not cur:
        return None
    gen = os.environ.get(ENV_GEN)
    if gen and str(cur.get("generation")) == gen:
        alive, _how = driver_lock._alive(cur)
        return cur.get("generation") if alive else None
    if driver_lock.same_process(cur.get("identity"), driver_lock.my_identity()):
        return cur.get("generation")
    return None


def crossing(path=None, new_run=False):
    """-> the refusal text when this process would change a game another live driver holds, else None
    (BRIDGE_LOCK_PROBE_PROOF_CROSSED_HOLDER). Reads only, takes nothing; rimbridge_client asks it before every
    mutating call, because a proof or a checker that connects directly never comes near `take`. Errs toward allowing:
    no lock path, an unreadable lock, or a Windows python (its parent chain cannot show the holder's window, and
    acquire() cannot see that either) all pass.
    new_run: the question is "may a NEW run take this game", not "may I drive it". A new run is another process, so a
    hold by this process's own window (or a take it inherited) is a hold too. The Conductor's walk hold on game a read
    as free from the Conductor's own shell, and a hand launch there picked game a (RIMMANDRAKE_SPLIT_SECOND_GAME_MODS_
    FOLDER_SHARED_WITH_FIRST, measured 2026-11-20)."""
    path = path or lock_path()
    if not path:
        return None
    cur, problem = driver_lock._read(path)
    if problem or not cur or (not new_run and _reentrant(path) is not None):
        return None
    alive, how = driver_lock._alive(cur)
    if not alive:
        return None
    if os.name == "nt" and not new_run and _windows_in_holders_clone(cur):
        return None
    return "the driver lock is held by %s for %r (%s); this call would change the game under it%s" % (
        cur.get("seat"), cur.get("purpose"), how, WINDOWS_REPAIR if os.name == "nt" else "")


# A Windows python.exe cannot see its WSL ancestors, so "under the holder's take" is proved by the generation it
# inherited (game_lock.py run exports it through WSLENV) or, for a window that took the game and runs python.exe from
# its own shell, by running the holder's own clone's code. Until 2026-11-21 crossing() passed every Windows process,
# and a python.exe command from one run could drive game a while another run held it (measured about 4:10 AM PST;
# RIMMANDRAKE_READ_GAME_LOCK_FRESH_WINDOWS_PYTHON_SLIPPED_PAST_ONCE).
WINDOWS_REPAIR = ("; from Windows python, run it under the holder's take: `python3 src/RimMandrake/rimflow/"
                  "game_lock.py run <a|b> --for \"<what>\" -- python.exe ...`")


def _windows_in_holders_clone(cur):
    """A Windows python running code from the clone that took the lock (driver_lock.TAKER_CLONE of each side)."""
    theirs = driver_lock.clone_key(cur.get("clone"))
    return bool(theirs) and theirs == driver_lock.clone_key(driver_lock.TAKER_CLONE)


def _measures_owner():
    """This machine reads his interactions (his windows' transcripts, the ledger, the ./bridge stamp)."""
    return local_machine() == _model().DEFAULT_BRIDGE_HOST


def _ledger():
    """-> the replayed ledger, or None (UNMEASURED: an unreadable ledger is never "he was quiet")."""
    led = os.environ.get("RIMFLOW_LEDGER")       # a redirected test ledger is the ledger, never production's
    try:
        return _model().read(led) if led else _model().read()
    except Exception as e:             # LedgerError, an unreadable shard
        sys.stderr.write("host_guard: ledger unreadable for his rule: %s\n" % e)
        return None


def _owner_measured(holds, evs=False):
    """-> (takeable, text): his rule, measured here. An unreadable ledger is UNMEASURED, which refuses."""
    return owner_interaction.measure(_ledger() if evs is False else evs, holds)


def owner_released(cur, evs):
    """-> why his driver lock `cur` is no longer his, or None: its holder process is gone AND he deliberately released
    his hold after the lock was acquired (owner_interaction.his_release). A live holder stays his whatever was said."""
    if not cur or cur.get("seat") != "OWNER" or evs is None:
        return None
    alive, how = driver_lock._alive(cur)
    if alive:
        return None
    ev = owner_interaction.his_release(evs, cur.get("acquired"), _model().DEFAULT_BRIDGE_HOST)
    if ev is None:
        return None
    words = ev.get("ownerSaid") or ev.get("byCard") or "by his own hand"
    return "he released his hold at %s (%s) and %s" % (ev.get("ts"), words, how)


def _owner_gate(cur, seat, identity, owner_cleared):
    """-> (refusal or None, owner_cleared, owner_heartbeat) for a take or forced release over lock `cur`."""
    if not cur or cur.get("seat") != "OWNER" or seat == "OWNER" or \
            driver_lock.same_process(cur.get("identity"), identity):
        return None, owner_cleared, None
    if _measures_owner():              # his release, like his interactions, is measured on Archmagi only
        evs = _ledger()
        released = owner_released(cur, evs)
        if released:
            return None, released, cur.get("heartbeat")
        ok, text = _owner_measured([("his guard lock's heartbeat", cur.get("heartbeat"))], evs)
        if not ok:
            return "the OWNER holds this lock: %s" % text, None, None
        return None, text, cur.get("heartbeat")
    if not owner_cleared and not driver_lock.owner_held(cur):
        sys.stderr.write("host_guard: the OWNER's lock here is past its 45-min heartbeat and his interactions are "
                         "UNMEASURED on this machine (only %s reads them): passing it on the heartbeat rule\n"
                         % _model().DEFAULT_BRIDGE_HOST)
    return None, owner_cleared, None


def acquire(seat, purpose, force=None, identity=None, path=None, owner_cleared=None, owner_heartbeat=None, for_mod=None,
            his_words=False):
    """-> driver_lock result dict plus `reentrant` and `path`. Fails CLOSED when there is no lock file to take. his_words: the
    take of a sitting with him present (driver_lock.reserved_against)."""
    path = path or lock_path()
    if not path:
        return {"ok": False, "why": "no driver lock path on this machine (data root scratch/ missing, or a "
                "redirected RIMFLOW_LEDGER without RIMFLOW_DRIVER_LOCK) - refusing to drive unguarded", "path": None}
    inherited = _reentrant(path) if identity is None else None
    if inherited is not None:
        return {"ok": True, "reentrant": True, "generation": inherited, "why": "inherited take", "path": path}
    seat = _model().bridge_identity(seat)   # the name its `bridge take` writes into the lock
    identity = identity or self_identity()
    cur, _problem = driver_lock._read(path)
    refusal, owner_cleared, measured_hb = _owner_gate(cur, seat, identity, owner_cleared)
    if refusal:
        return {"ok": False, "holder": cur, "why": refusal, "path": path}
    r = driver_lock.acquire(path, seat, purpose, identity, force=force,
                            spare_owner=not owner_cleared, owner_heartbeat=measured_hb or owner_heartbeat, for_mod=for_mod,
                            his_words=his_words)
    r["reentrant"] = False
    r["path"] = path
    return r


_EXPECT_CURRENT = object()


def release(seat, force=None, identity=None, path=None, owner_cleared=None, expect=_EXPECT_CURRENT):
    path = path or lock_path()
    if not path:
        return {"ok": False, "why": "no driver lock path on this machine"}
    identity = identity or self_identity()
    if not force:                      # without force only the holder's own identity releases: nothing to measure
        return driver_lock.release(path, seat, identity)
    cur, _problem = driver_lock._read(path)
    if expect is not _EXPECT_CURRENT and cur != expect:
        return {"ok": False, "why": "driver lock changed before release, nothing released"}
    refusal, owner_cleared, measured_hb = _owner_gate(cur, seat, identity, owner_cleared)
    if refusal:
        return {"ok": False, "why": refusal + "; --force does not cut it"}
    # judged again inside the fence, on the lock about to go: a newer OWNER hold is never deleted by this check
    return driver_lock.release(path, seat, identity, force=force, spare_owner=not owner_cleared,
                               owner_heartbeat=measured_hb, expect=cur)


def export_take(gen):
    """Make children of this process inherit the take (WSLENV so a Windows python.exe child sees it too)."""
    os.environ[ENV_GEN] = str(gen)
    wslenv = os.environ.get("WSLENV", "")
    if ENV_GEN not in wslenv.split(":"):
        os.environ["WSLENV"] = (wslenv + ":" if wslenv else "") + ENV_GEN


class Refused(RuntimeError):
    """The guard is held by someone else (or unusable). str() is the reason."""


@contextlib.contextmanager
def held(seat, purpose, force=None, owner_cleared=None, for_mod=None):
    """Hold this machine's game guard for the block. Raises Refused when another driver holds it, or when a deploy kept
    the game for another mod's visit than for_mod (driver_lock.reserved_against)."""
    r = acquire(seat, purpose, force=force, owner_cleared=owner_cleared, for_mod=for_mod)
    if not r["ok"]:
        raise Refused(r["why"])
    prev = os.environ.get(ENV_GEN)
    export_take(r["generation"])
    try:
        yield r
    finally:
        if prev is None:
            os.environ.pop(ENV_GEN, None)
        else:
            os.environ[ENV_GEN] = prev
        if not r.get("reentrant"):
            release(seat)


def status(path=None):
    path = path or lock_path()
    st = driver_lock.status(path) if path else {"state": "NO_LOCK_PATH"}
    st["host"] = local_host()
    st["path"] = path
    return st


def remote_argv(host, args):
    """The ssh argv that runs `host_guard.py <args>` in the runner clone on HOST (a key like stevedesktop.b: that game's
    lock there)."""
    machine, inst = _model().split_bridge_host(host)
    target = SSH_TARGETS.get(machine)
    if not target:
        raise SystemExit("host_guard: %s is not a remote host from here (known: %s)" % (host, ", ".join(SSH_TARGETS)))
    # a far clone older than game_instance.py would ignore the name and take game a's lock on b's behalf
    older = ('test -f src/RimMandrake/Utils/game_instance.py || { echo "%s on %s has no game_instance.py: update it"; exit 2; }; '
             % (RUNNER_DIR, machine)) if inst else ""
    # RIMMASTER_FIX_REMOTE_TAKE_HOLDS_LOCK_NOBODY_READS: the command ran with whatever the login shell gave it, from
    # ~/rm/runner's env file, older than ~/rm/gameb's code: b's take landed under <RM_DATA_ROOT>/instances while the
    # game's tools read RM_INSTANCES_ROOT (11-07: take printed gen 1, status read FREE). The far clone's own env file
    # now sets the environment, so the take, a status and that clone's rw_game.sh name one lock file.
    env = "infrastructure/stevedesktop/testcentre_env.sh"
    if inst:
        sourced = ('test -f %s || { echo "%s on %s has no %s: update it"; exit 2; }; . %s; '
                   'test -n "${RM_INSTANCES_ROOT:-}" || { echo "%s on %s: %s sets no RM_INSTANCES_ROOT, so %s\'s '
                   'lock cannot be found: update it"; exit 2; }; ' % (env, RUNNER_DIR, machine, env, env, RUNNER_DIR,
                                                                  machine, env, _game_names().show(inst, machine)))
    else:
        sourced = "if test -f %s; then . %s; fi; " % (env, env)
    cmd = "cd %s && unset RM_INSTANCES_ROOT; %s%s%spython3 src/RimMandrake/rimflow/host_guard.py %s" % (
        RUNNER_DIR, older, sourced, "RM_GAME_INSTANCE=%s " % inst if inst else "", " ".join(shlex.quote(a) for a in args))
    return ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", "-o", "LogLevel=ERROR", target, cmd]


def remote(host, args, timeout=60):
    """-> (exit code, combined output). 255 is ssh's own failure (host unreachable)."""
    try:
        p = subprocess.run(remote_argv(host, args), capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 255, "ssh to %s timed out after %d s" % (host, timeout)
    return p.returncode, (p.stdout + p.stderr).strip()


def _print(r, as_json):
    if as_json:
        print(json.dumps(r, indent=1, default=str))
    else:
        gen = (" gen %s  (children: RM_HOST_GUARD_GEN=%s)" % (r["generation"], r["generation"])
               if r.get("ok") and r.get("generation") else "")
        print(("ok   " if r.get("ok", True) else "REFUSED ") + str(r.get("why") or r.get("state")) + gen)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="host_guard.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("status")
    s.add_argument("--json", action="store_true")
    for name in ("take", "release", "run"):
        s = sub.add_parser(name)
        s.add_argument("--seat", required=True)
        s.add_argument("--force", default=None, help="break a live holder; the reason is recorded on the lock")
        s.add_argument("--owner-cleared", default=None,
                       help="the verdict of a caller that measured his last interaction: --force may cut his hold")
        s.add_argument("--owner-heartbeat", default=None,
                       help="the heartbeat of the lock of his that verdict measured: a newer lock is refused")
        s.add_argument("--json", action="store_true")
        if name != "release":
            s.add_argument("--for", dest="purpose", required=True)
        if name != "run":
            s.add_argument("--identity-json", default=None,
                           help="hold for this identity (a window on another machine) instead of this process")
        if name == "run":
            s.add_argument("command", nargs=argparse.REMAINDER)
    s = sub.add_parser("remote")
    s.add_argument("host")
    s.add_argument("rest", nargs=argparse.REMAINDER)
    a = ap.parse_args(argv)

    if a.cmd == "remote":
        rc, out = remote(a.host.lower(), a.rest)
        print(out)
        return rc
    if a.cmd == "status":
        st = status()
        if a.json:
            print(json.dumps(st, indent=1, default=str))
        else:
            print("%s %s%s" % (st.get("host"), st.get("state"), "" if st.get("state") in ("FREE", "NO_LOCK_PATH")
                               else "  %s gen %s for: %s (%s)" % (st.get("seat"), st.get("generation"),
                                                                  st.get("purpose"), st.get("how"))))
        return 0
    ident = json.loads(a.identity_json) if getattr(a, "identity_json", None) else None
    if a.cmd == "take":
        if ident is None:
            ident = driver_lock.my_identity()      # a CLI take outlives this process: hold for the calling window
        r = acquire(a.seat, a.purpose, force=a.force, identity=ident, owner_cleared=a.owner_cleared,
                    owner_heartbeat=a.owner_heartbeat)
        _print(r, a.json)
        return 0 if r["ok"] else (EX_HELD if r.get("path") else 2)
    if a.cmd == "release":
        r = release(a.seat, force=a.force, identity=ident or driver_lock.my_identity(),
                    owner_cleared=a.owner_cleared)
        _print(r, a.json)
        return 0 if r["ok"] else EX_HELD
    # run
    cmd = a.command[1:] if a.command[:1] == ["--"] else a.command
    if not cmd:
        ap.error("run needs a command after --")
    try:
        with held(a.seat, a.purpose, force=a.force, owner_cleared=a.owner_cleared) as r:
            if not a.json:
                sys.stderr.write("host_guard: %s holds %s gen %s%s\n" % (
                    a.seat, local_host(), r["generation"], " (inherited)" if r.get("reentrant") else ""))
            return subprocess.call(cmd)
    except Refused as e:
        sys.stderr.write("host_guard: REFUSED %s\n" % e)
        return EX_HELD


if __name__ == "__main__":
    sys.exit(main())
