#!/usr/bin/env python3
"""pinned_py.py - the ONE name of the Python interpreter RimMandrake's units and child processes run, on every host.

Owner, 2026-12-19: "I would like all of our Python to be upgraded to the latest version please across all Lodestar
(and all our repo's actually)." Archmagi's pinned interpreter is uv CPython 3.14.7, reached through the `py` shim
below; the system `/usr/bin/python3` is older. Systemd units under Utils/systemd/ spell the same path literally
(a unit file cannot import this); selftest_timer_cost and selftest_units_one_folder check the two agree.
Not for provision_checkbox_venv.py, which builds a --system-site-packages venv over the SYSTEM Python on purpose.

The path is the same on every host that runs RimMandrake units, and `ensure` makes it there
(RIMMANDRAKE_PROVISION_PINNED_PY_ON_EVERY_HOST_AND_REFUSE_ABSENT): commit 5b660aa9a5 pinned the path when only Archmagi
had it, and on SteveDesktop every unit that named it failed at EXEC (status 203) for 4.5 hours on 2026-12-19, one
detached run among them reported 6904 s later as "killed: unknown". `ensure` links the path to the first candidate that
runs at PINNED_MINOR or newer: uv's minor directory (Archmagi's link), else the system python3 (SteveDesktop: Ubuntu's
3.14, which carries the apt numpy and PIL its units import). A present path is never re-pointed. Callers:
infrastructure/stevedesktop/bootstrap_wsl.sh (its passes and the daily self-upgrade), control.launch_unit (repairs before
it refuses a launch), ops_clocks.install (before it writes a unit that names the path).

    python3 pinned_py.py ensure     make the path if it is absent or dangling; exit 1 naming each candidate if none fits
    python3 pinned_py.py check      exit 0 and one line when the path runs at PINNED_MINOR or newer, else exit 1
"""
import os
import socket
import subprocess
import sys

PINNED_PY = "/home/mandrake/ClaudeWork/python/py"
PINNED_MINOR = (3, 14)
# uv's minor directory moves with each patch install (cpython-3.14 -> cpython-3.14.7); a link to it survives the upgrade
UV_MINOR = os.path.expanduser("~/.local/share/uv/python/cpython-%d.%d-linux-x86_64-gnu/bin/python3" % PINNED_MINOR)
CANDIDATES = (UV_MINOR, "/usr/bin/python3")
ENSURE_CMD = "python3 src/RimMandrake/rimflow/pinned_py.py ensure"
_VERSION = "import sys; print('%d.%d.%d' % sys.version_info[:3])"


def interpreter():
    """-> PINNED_PY when it exists on this machine, else the running interpreter (a Mac or a test box has no pin)."""
    return PINNED_PY if os.path.exists(PINNED_PY) else sys.executable


def present(path=None):
    """-> True when the path is an executable file here (a dangling link is absent: systemd fails it at EXEC too)."""
    path = path or PINNED_PY
    return os.path.isfile(path) and os.access(path, os.X_OK)


def absent_why(path=None):
    """-> None when the path is present, else one line naming it, this host, and the command that provisions it."""
    path = path or PINNED_PY
    if present(path):
        return None
    how = "a dangling link to %s" % os.readlink(path) if os.path.islink(path) else "no such file"
    return ("the pinned interpreter %s is absent on %s (%s), so systemd fails every unit that runs it at EXEC "
            "(status 203); provision it: %s" % (path, socket.gethostname(), how, ENSURE_CMD))


def version_of(path, runner=subprocess.run):
    """-> (major, minor, micro) the interpreter prints, or None when it does not run."""
    try:
        # budget: danger=a hung interpreter holds a launch or a bootstrap pass; longest=0.03s (python3 -c on SteveDesktop,
        # budget: 2026-12-19)
        r = runner([path, "-c", _VERSION], capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL)
        return tuple(int(x) for x in r.stdout.strip().split(".")[:3]) if r.returncode == 0 else None
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def _v(t):
    return ".".join(str(x) for x in t) if t else "does not run"


def check(path=None, runner=subprocess.run):
    """-> (exit code, line): 0 when the path runs at PINNED_MINOR or newer."""
    path = path or PINNED_PY
    why = absent_why(path)
    if why:
        return 1, "ABSENT: " + why
    v = version_of(path, runner)
    if not v or v[:2] < PINNED_MINOR:
        return 1, "BELOW: %s -> %s runs %s, below %d.%d" % (path, os.path.realpath(path), _v(v), *PINNED_MINOR)
    return 0, "ok: %s -> %s (%s)" % (path, os.path.realpath(path), _v(v))


def _replace_dangling(directory, path, candidate):
    """Serialize repairs on the pin directory. A competing publisher may already have fixed the link."""
    import fcntl
    import tempfile  # here, not at the top: game_lock query imports this module (selftest_game_lock query work)

    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        with tempfile.TemporaryDirectory(dir=directory) as staging:
            link = os.path.join(staging, "py")
            os.symlink(candidate, link)
            if not os.path.islink(path):
                return False
            try:
                os.stat(path)
            except FileNotFoundError:
                os.replace(link, path)
                return True
            return False
    finally:
        os.close(fd)


def ensure(path=None, candidates=None, runner=subprocess.run):
    """Make the path when it is absent or dangling: a link to the first candidate at PINNED_MINOR or newer.
    -> (exit code, line). A present path is checked, never re-pointed (someone made it on purpose)."""
    path = path or PINNED_PY
    if present(path):
        return check(path, runner)
    tried = []
    for c in (CANDIDATES if candidates is None else candidates):
        v = version_of(c, runner) if present(c) else None
        tried.append("%s (%s)" % (c, _v(v) if present(c) else "absent"))
        if v and v[:2] >= PINNED_MINOR:
            directory = os.path.dirname(path) or "."
            os.makedirs(directory, exist_ok=True)
            try:
                os.symlink(c, path)
            except FileExistsError:
                if present(path) or not _replace_dangling(directory, path, c):
                    return check(path, runner)
            return 0, "made: %s -> %s (%s)" % (path, c, _v(v))
    return 1, "FAILED: no candidate for %s runs Python %d.%d or newer: %s" % (path, *PINNED_MINOR, "; ".join(tried) or "none")


def main(argv):
    verb = argv[1] if len(argv) > 1 else ""
    if verb not in ("ensure", "check"):
        print(__doc__.strip().splitlines()[-2].strip() + "\n" + __doc__.strip().splitlines()[-1].strip())
        return 2
    rc, line = (ensure if verb == "ensure" else check)()
    print(line)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv))
