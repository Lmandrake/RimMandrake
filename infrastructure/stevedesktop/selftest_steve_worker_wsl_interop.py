#!/usr/bin/env python3
"""selftest_steve_worker_wsl_interop.py - SteveDesktop worker and SSH shell resolve a live WSL interop socket.

Page: design/specs/2026-12-13-steve-worker-wsl-interop/boundary.md
Item: OPS_STEVE_DIAGNOSE_INVALID_MBTX_UFQC

Tests every promise offline with fake /run/WSL sockets, fake /proc dirs, and injected probes; never touches a real
game, live queue, or remote host. Exit 0 all pass, 1 on any failure.
"""
import os
import shutil
import socket
import subprocess
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils", "testq"))

import worker as W  # noqa: E402
import invalid_class as IC  # noqa: E402

FAILS = []


def check(ok, msg):
    print("%s  %s" % ("PASS" if ok else "FAIL", msg))
    if not ok:
        FAILS.append(msg)


def _mk_unix_sock(path):
    """Create a real bound AF_UNIX socket file (so `[ -S path ]` is true in bash too) and return the open socket.

    Binds by basename from the parent directory so long TMPDIR paths (such as list_effect's per-check run_tmp
    directory) never exceed Linux's 108-byte AF_UNIX sun_path limit.
    """
    parent, name = os.path.split(os.path.abspath(path))
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    old_cwd = os.getcwd()
    try:
        os.chdir(parent)
        s.bind(name)
    except Exception:
        s.close()
        raise
    finally:
        os.chdir(old_cwd)
    return s


def _make_fake_wsl(tmp):
    """Create a fake WSL layout: flag file, /run/WSL with 1_interop->2_interop, dead 99, live 597 and 31728."""
    flag = os.path.join(tmp, "WSLInterop")
    open(flag, "w").close()
    wsl = os.path.join(tmp, "wsl")
    proc = os.path.join(tmp, "proc")
    os.makedirs(wsl)
    os.makedirs(proc)
    socks = []
    for pid in (2, 99, 597, 31728):
        socks.append(_mk_unix_sock(os.path.join(wsl, "%d_interop" % pid)))
    os.symlink(os.path.join(wsl, "2_interop"), os.path.join(wsl, "1_interop"))
    for live_pid in (2, 597, 31728):   # 99 is dead (absent from proc)
        os.makedirs(os.path.join(proc, str(live_pid)))
    return flag, wsl, proc, socks


def _close_all(socks):
    for s in socks:
        try:
            s.close()
        except OSError:
            pass


def t_worker_keeps_wsl_interop_in_spawn_env():
    kept = set(W.kept_env_keys({"WSL_INTEROP": "/run/WSL/597_interop", "RM_HOST": "stevedesktop", "OTHER": "x"}))
    check("WSL_INTEROP" in kept and "RM_HOST" in kept and "OTHER" not in kept,
          "worker-keeps-wsl-interop-in-spawn-env: kept_env_keys keeps WSL_INTEROP and drops unrelated keys (%s)"
          % sorted(kept))

    tmp = tempfile.mkdtemp(prefix="steve_interop_spawn_")
    home = os.path.join(tmp, "home")
    d = os.path.join(home, "attempts", "J20261213T080000Z-abcdef.a1")
    os.makedirs(d)
    captured = []

    def fake_run(argv, **kw):
        captured.append(argv)
        return subprocess.CompletedProcess(argv, 0, "", "")

    old_home = W.HOME
    old_outer = dict(W._OUTER)
    old_env = dict(os.environ)
    try:
        W.HOME = home
        W.capture_outer()
        W.contract_models()
        os.environ.pop("WSL_INTEROP", None)
        os.environ.pop("TESTQ_NO_SYSTEMD", None)
        live_fn = getattr(W, "live_wsl_interop", None)
        check(callable(live_fn), "worker-keeps-wsl-interop-in-spawn-env: worker.live_wsl_interop exists")
        if callable(live_fn):
            with patch.object(W.shutil, "which", return_value="/usr/bin/systemd-run"), \
                 patch.object(W, "live_wsl_interop", return_value="/run/WSL/597_interop"), \
                 patch.object(W.subprocess, "run", side_effect=fake_run):
                unit = W.spawn("J20261213T080000Z-abcdef.a1", d)
            argv = captured[0] if captured else []
            check(bool(unit) and "--setenv=WSL_INTEROP=/run/WSL/597_interop" in argv,
                  "worker-keeps-wsl-interop-in-spawn-env: spawn passes resolved WSL_INTEROP to systemd-run (%s)" % argv)
    finally:
        W.HOME = old_home
        W._OUTER.clear()
        W._OUTER.update(old_outer)
        os.environ.clear()
        os.environ.update(old_env)
        shutil.rmtree(tmp, ignore_errors=True)


def t_worker_picks_live_session_socket_over_hanging_one_interop():
    live_fn = getattr(W, "live_wsl_interop", None)
    check(callable(live_fn), "worker-picks-live-session-socket-over-hanging-one-interop: live_wsl_interop exists")
    if not callable(live_fn):
        return

    tmp = tempfile.mkdtemp(prefix="steve_interop_pick_")
    flag, wsl, proc, socks = _make_fake_wsl(tmp)
    try:
        s1 = os.path.join(wsl, "1_interop")
        s597 = os.path.join(wsl, "597_interop")
        s31728 = os.path.join(wsl, "31728_interop")

        # 1. Unset WSL_INTEROP: skips dead 99, picks oldest live pid > 2 (597), never touches hanging 1_interop/2_interop
        probed = []
        got = live_fn({}, wsl_dir=wsl, proc_dir=proc, flag=flag,
                      probe=lambda p: (probed.append(p), p in (s597, s31728))[1])
        check(got == s597 and probed == [s597],
              "worker-picks-live-session-socket-over-hanging-one-interop: picks oldest live pid>2 without touching 1_interop (%s, probed=%s)"
              % (got, probed))

        # 2. If 597 fails probe, advances to 31728
        probed.clear()
        got2 = live_fn({}, wsl_dir=wsl, proc_dir=proc, flag=flag,
                       probe=lambda p: (probed.append(p), p == s31728)[1])
        check(got2 == s31728 and probed == [s597, s31728],
              "worker-picks-live-session-socket-over-hanging-one-interop: advances past failed socket to next live pid (%s, probed=%s)"
              % (got2, probed))

        # 3. Inherited live socket is kept untouched
        probed.clear()
        got3 = live_fn({"WSL_INTEROP": s31728}, wsl_dir=wsl, proc_dir=proc, flag=flag,
                       probe=lambda p: (probed.append(p), p == s31728)[1])
        check(got3 == s31728 and probed == [s31728],
              "worker-picks-live-session-socket-over-hanging-one-interop: live inherited socket is kept (%s)" % got3)

        # 4. Inherited hanging 1_interop is replaced by live 597
        probed.clear()
        got4 = live_fn({"WSL_INTEROP": s1}, wsl_dir=wsl, proc_dir=proc, flag=flag,
                       probe=lambda p: (probed.append(p), p == s597)[1])
        check(got4 == s597 and probed == [s1, s597],
              "worker-picks-live-session-socket-over-hanging-one-interop: hanging inherited 1_interop replaced by 597 (%s, probed=%s)"
              % (got4, probed))

        # 5. Fallback to 1_interop when no pid > 2 socket succeeds (WSL 2.7.x behavior)
        probed.clear()
        got5 = live_fn({}, wsl_dir=wsl, proc_dir=proc, flag=flag,
                       probe=lambda p: (probed.append(p), os.path.basename(p) == "1_interop")[1])
        check(got5 == s1 and s1 in probed,
              "worker-picks-live-session-socket-over-hanging-one-interop: falls back to 1_interop when only it answers (%s)"
              % got5)

        # Exercise the default probe when inherited Session 0 hangs.
        def probe_run(argv, *, env, timeout=None, **kwargs):
            if env["WSL_INTEROP"] == s1:
                raise subprocess.TimeoutExpired(argv, timeout)
            return subprocess.CompletedProcess(argv, 0)

        with patch.object(W, "WSL_INTEROP_CMD", flag), \
             patch.object(W.subprocess, "run", side_effect=probe_run) as run:
            got_timeout = live_fn({"WSL_INTEROP": s1}, wsl_dir=wsl, proc_dir=proc, flag=flag)
        calls = [(call.kwargs["env"]["WSL_INTEROP"], call.kwargs.get("timeout")) for call in run.call_args_list]
        check(got_timeout == s597 and calls == [(s1, 5), (s597, 5)],
              "worker-picks-live-session-socket-over-hanging-one-interop: default probe times out and retries (%s, %s)"
              % (got_timeout, calls))

        # 6. Off WSL (flag missing): returns None without probing anything
        probed.clear()
        got6 = live_fn({}, wsl_dir=wsl, proc_dir=proc, flag=os.path.join(tmp, "absent"),
                       probe=lambda p: (probed.append(p), True)[1])
        check(got6 is None and probed == [],
              "worker-picks-live-session-socket-over-hanging-one-interop: off WSL returns None (%s)" % got6)
    finally:
        _close_all(socks)
        shutil.rmtree(tmp, ignore_errors=True)


def t_worker_attempt_heals_missing_wsl_interop():
    tmp = tempfile.mkdtemp(prefix="steve_interop_sh_")
    a = W.Attempt.__new__(W.Attempt)
    a.d = tmp
    a.aid = "J20261213T080000Z-abcdef.a1"
    a.child = None
    a.say = lambda msg: None

    seen_envs = []

    class FakeProc:
        def __init__(self, argv, **kw):
            seen_envs.append(dict(kw.get("env") or {}))
            self.pid = 1

        def wait(self, timeout=None):
            return 0

        def poll(self):
            return 0

    live_fn = getattr(W, "live_wsl_interop", None)
    check(callable(live_fn), "worker-attempt-heals-missing-wsl-interop: live_wsl_interop exists")
    if not callable(live_fn):
        return

    old_env = dict(os.environ)
    try:
        # Case A: WSL_INTEROP unset (attempt spawned by an older worker.py before pull)
        os.environ.pop("WSL_INTEROP", None)
        with patch.object(W, "live_wsl_interop", return_value="/run/WSL/597_interop") as m_live, \
             patch.object(W.subprocess, "Popen", side_effect=FakeProc):
            rc, _ = a.sh("true")
        check(rc == 0 and seen_envs[-1].get("WSL_INTEROP") == "/run/WSL/597_interop" and m_live.called,
              "worker-attempt-heals-missing-wsl-interop: unset WSL_INTEROP resolved before child launch (%s)"
              % seen_envs[-1].get("WSL_INTEROP"))

        # Case B: WSL_INTEROP points to a vanished socket file
        os.environ["WSL_INTEROP"] = os.path.join(tmp, "vanished_interop")
        with patch.object(W, "live_wsl_interop", return_value="/run/WSL/1952_interop") as m_live2, \
             patch.object(W.subprocess, "Popen", side_effect=FakeProc):
            rc2, _ = a.sh("true")
        check(rc2 == 0 and seen_envs[-1].get("WSL_INTEROP") == "/run/WSL/1952_interop" and m_live2.called,
              "worker-attempt-heals-missing-wsl-interop: vanished WSL_INTEROP socket healed before child launch (%s)"
              % seen_envs[-1].get("WSL_INTEROP"))
    finally:
        os.environ.clear()
        os.environ.update(old_env)
        shutil.rmtree(tmp, ignore_errors=True)


def t_testcentre_env_exports_live_wsl_interop_when_unset():
    tmp = tempfile.mkdtemp(prefix="steve_interop_env_")
    flag, wsl, proc, socks = _make_fake_wsl(tmp)
    # Symlink with pid > 2 and live /proc/<pid> must be skipped in favor of non-symlink 597_interop
    os.symlink(os.path.join(wsl, "2_interop"), os.path.join(wsl, "100_interop"))
    os.makedirs(os.path.join(proc, "100"))
    script = os.path.join(REPO, "infrastructure", "stevedesktop", "testcentre_env.sh")
    try:
        base_env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": tmp,
            "RM_WSL_INTEROP_FLAG": flag,
            "RM_WSL_DIR": wsl,
            "RM_PROC_DIR": proc,
        }

        def run_env(extra):
            env = dict(base_env)
            env.update(extra)
            r = subprocess.run(["bash", "-c", '. "%s"; bash -c \'printf "%%s" "${WSL_INTEROP:-}"\'' % script],
                               env=env, capture_output=True, text=True, check=False)
            return r.returncode, r.stdout

        rc, got = run_env({})
        want_597 = os.path.join(wsl, "597_interop")
        check(rc == 0 and got == want_597,
              "testcentre-env-exports-live-wsl-interop-when-unset: exports oldest live pid>2 socket when unset (rc=%s got=%r want=%r)"
              % (rc, got, want_597))

        # Stays green: already-set live socket is kept untouched
        want_31728 = os.path.join(wsl, "31728_interop")
        rc2, got2 = run_env({"WSL_INTEROP": want_31728})
        check(rc2 == 0 and got2 == want_31728,
              "testcentre-env-exports-live-wsl-interop-when-unset: keeps already-live WSL_INTEROP untouched (got=%r)"
              % got2)

        # Dead WSL_INTEROP path is replaced by live 597_interop
        rc3, got3 = run_env({"WSL_INTEROP": os.path.join(tmp, "gone_interop")})
        check(rc3 == 0 and got3 == want_597,
              "testcentre-env-exports-live-wsl-interop-when-unset: replaces dead WSL_INTEROP path (got=%r)" % got3)

        # A dead session can leave its socket file behind.
        rc_dead, got_dead = run_env({"WSL_INTEROP": os.path.join(wsl, "99_interop")})
        check(rc_dead == 0 and got_dead == want_597,
              "testcentre-env-exports-live-wsl-interop-when-unset: replaces socket left by dead PID (got=%r)" % got_dead)

        # Fallback: when only 1_interop exists, falls back to 1_interop
        only1 = os.path.join(tmp, "wsl_only1")
        os.makedirs(only1)
        s_only = _mk_unix_sock(os.path.join(only1, "1_interop"))
        socks.append(s_only)
        rc4, got4 = run_env({"RM_WSL_DIR": only1})
        check(rc4 == 0 and got4 == os.path.join(only1, "1_interop"),
              "testcentre-env-exports-live-wsl-interop-when-unset: falls back to 1_interop when no pid>2 exists (got=%r)"
              % got4)

        # Long TMPDIR / deep directory (>108-byte AF_UNIX sun_path limit, as under list_effect run_tmp)
        deep = os.path.join(tmp, "a" * 55, "b" * 55)
        os.makedirs(deep)
        deep_597 = os.path.join(deep, "597_interop")
        socks.append(_mk_unix_sock(deep_597))
        rc6, got6 = run_env({"RM_WSL_DIR": deep})
        check(rc6 == 0 and got6 == deep_597 and len(deep_597) > 108,
              "testcentre-env-exports-live-wsl-interop-when-unset: works with socket path longer than 108 bytes (len=%d rc=%s got=%r)"
              % (len(deep_597), rc6, got6))

        # Off WSL: leaves WSL_INTEROP unset
        rc5, got5 = run_env({"RM_WSL_INTEROP_FLAG": os.path.join(tmp, "absent")})
        check(rc5 == 0 and got5 == "",
              "testcentre-env-exports-live-wsl-interop-when-unset: off WSL leaves WSL_INTEROP unset (got=%r)" % got5)
    finally:
        _close_all(socks)
        shutil.rmtree(tmp, ignore_errors=True)


def t_invalid_class_recognizes_wsl_interop_invalid_arg():
    deploy_res = {
        "outcome": "INVALID",
        "cause": "DEPLOY",
        "note": ("s > /mnt/d/RimTest/testq.b/attempts/J20261213T052009Z-1c6e5b.a1/deploy_plan.txt 2>&1\n"
                 "BLIND: the process list did not answer (exit 1): "
                 "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe: Invalid argument\n"
                 "REFUSED: the game list could not be read; nothing stopped"),
        "rows": [],
    }
    load_res = {
        "outcome": "INVALID",
        "cause": "LOAD",
        "note": "exit 1): /mnt/c/Program Files/Python313/python.exe: Invalid argument): whole-list swap",
        "rows": [],
    }
    done_res = {"outcome": "DONE", "cause": None, "note": "", "rows": []}
    opaque_res = {"outcome": "INVALID", "cause": "HARNESS", "note": "modcheck exit 1 and no sheet JSON: mystery", "rows": []}

    c1 = IC.classify(deploy_res)
    c2 = IC.classify(load_res)
    c3 = IC.classify(done_res)
    c4 = IC.classify(opaque_res)
    check(c1 == ("DELIVERY", "wsl_interop_invalid_arg"),
          "invalid-class-recognizes-wsl-interop-invalid-arg: powershell.exe Invalid argument -> DELIVERY (%s)" % (c1,))
    check(c2 == ("DELIVERY", "wsl_interop_invalid_arg"),
          "invalid-class-recognizes-wsl-interop-invalid-arg: python.exe Invalid argument -> DELIVERY (%s)" % (c2,))
    check(c3 == (None, None),
          "invalid-class-recognizes-wsl-interop-invalid-arg: DONE result stays (None, None) (%s)" % (c3,))
    check(c4 == ("UNKNOWN", None),
          "invalid-class-recognizes-wsl-interop-invalid-arg: opaque INVALID stays UNKNOWN (%s)" % (c4,))

    mixed_res = dict(deploy_res, note="runner clone is dirty\npowershell.exe: Invalid argument")
    mixed = IC.classify(mixed_res)
    check(mixed == ("DELIVERY", "wsl_interop_invalid_arg"),
          "invalid-class-recognizes-wsl-interop-invalid-arg: interop error wins over dirty clone (%s)" % (mixed,))


def main():
    t_worker_keeps_wsl_interop_in_spawn_env()
    t_worker_picks_live_session_socket_over_hanging_one_interop()
    t_worker_attempt_heals_missing_wsl_interop()
    t_testcentre_env_exports_live_wsl_interop_when_unset()
    t_invalid_class_recognizes_wsl_interop_invalid_arg()
    print("%d check(s) failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
