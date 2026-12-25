#!/usr/bin/env python3
"""status_mirror.py: copy the status pages to the user's Google Drive folder, so his laptop (which syncs that Drive) reads them.

No model, no network. Item RIMMANDRAKE_MIRROR_STATUS_PAGES_TO_DRIVE_FOR_HIS_LAPTOP. Run every minute by rm-status-mirror.timer
(Utils/systemd/rm-status-mirror.{service,timer}), on Archmagi, where the pages are written and the Drive is mounted.

    python3 src/RimMandrake/Utils/status_mirror.py

Config (environment, set in the service unit; an unset one fails by its name with exit 2, never a fallback path):
    RM_STATUS_MIRROR_SOURCES   the pages to copy: absolute paths, colon-separated (WSL paths)
    RM_STATUS_MIRROR_TARGET    the folder to copy them into. A Windows path (X:\\...) is reached through PowerShell (the Drive
                               G:\\ is not mounted in WSL); any other path is a plain folder. Its PARENT folder must already
                               exist (the Drive is mounted and holds it); the folder itself is made when absent.
    RM_STATUS_MIRROR_POWERSHELL  optional: the powershell.exe to use (default: the one Windows puts under /mnt/c)

One line per page, four different answers:
    copied <name>                      the target lacked the page, or held other content (compared by SHA-256)
    unchanged <name>                   the target holds the same content; nothing was written
    source missing <name> (<path>)     the source page is absent: exit 1, the other pages still copy
    drive not reachable: <target>      the target's parent folder is absent or PowerShell failed: exit 3, nothing copied
A PowerShell call that exits non-zero is run once more: WSL interop drops a call now and then (accept4 failed 110).
Exit 0 when every page is copied or unchanged; 1 when a source is missing or a copy failed; 2 for config; 3 for the Drive.
"""
import hashlib
import os
import subprocess
import sys
import time

DEFAULT_PS = "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
# danger: a hung PowerShell call stops this timer for good (a oneshot that never ends never fires again).
PS_TIMEOUT_S = 300
# danger: one dropped WSL interop call fails the unit, and three such in 24 h opens an incident and starts an Operations run
# (timers-20261225140143). Both calls (hash read, Copy-Item -Force) are safe to repeat. A timeout is not repeated.
PS_TRIES = 2
PS_RETRY_WAIT_S = 2


class DriveNotReachable(Exception):
    pass


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class LocalTarget:
    """A plain folder. Its parent must exist; it makes the folder itself."""

    def __init__(self, folder):
        self.folder = folder
        self.label = folder

    def read(self, names=()):
        if not os.path.isdir(os.path.dirname(os.path.abspath(self.folder))):
            raise DriveNotReachable(self.folder)
        os.makedirs(self.folder, exist_ok=True)
        return {n: (sha(os.path.join(self.folder, n)) if os.path.isfile(os.path.join(self.folder, n)) else None) for n in names}

    def put(self, pairs):
        import shutil
        for name, src in pairs:
            shutil.copyfile(src, os.path.join(self.folder, name))


def _detail(r):
    return " ".join((r.stderr or r.stdout or "").split())


def _q(s):
    return "'" + s.replace("'", "''") + "'"


class PowershellTarget:
    """A Windows folder reached through powershell.exe, one call to read it and one to copy."""

    def __init__(self, winfolder, ps=None):
        self.folder = winfolder.rstrip("\\")
        self.label = self.folder
        self.ps = ps or os.environ.get("RM_STATUS_MIRROR_POWERSHELL") or DEFAULT_PS

    def _run(self, script):
        for attempt in range(1, PS_TRIES + 1):
            try:
                r = subprocess.run([self.ps, "-NoProfile", "-NonInteractive", "-Command", script],
                                   capture_output=True, text=True, timeout=PS_TIMEOUT_S, stdin=subprocess.DEVNULL)
            except (OSError, subprocess.TimeoutExpired) as e:
                raise DriveNotReachable("%s (%s)" % (self.folder, e))
            if r.returncode == 0 or attempt == PS_TRIES:
                return r
            print("powershell call failed, running it again (exit %s): %s" % (r.returncode, _detail(r)))
            time.sleep(PS_RETRY_WAIT_S)

    def read(self, names=()):
        parts = ["$ErrorActionPreference='Stop'", "$t=%s" % _q(self.folder),
                 "if(-not (Test-Path -LiteralPath (Split-Path -Parent $t))){ 'UNREACHABLE'; exit 0 }",
                 "if(-not (Test-Path -LiteralPath $t)){ New-Item -ItemType Directory -Path $t | Out-Null }", "'REACHABLE'"]
        for n in names:
            parts.append("$f=Join-Path $t %s; if(Test-Path -LiteralPath $f){ 'HASH %s '+(Get-FileHash -LiteralPath $f -Algorithm SHA256).Hash } else { 'ABSENT %s' }"
                         % (_q(n), n.replace("'", ""), n.replace("'", "")))
        r = self._run("; ".join(parts))
        lines = [ln.strip() for ln in r.stdout.splitlines() if ln.strip()]
        if r.returncode != 0 or "REACHABLE" not in lines:
            raise DriveNotReachable("%s (powershell exit %s: %s)" % (self.folder, r.returncode, _detail(r)))
        out = {}
        for ln in lines:
            w = ln.split()
            if w[0] == "HASH" and len(w) == 3:
                out[w[1]] = w[2].lower()
            elif w[0] == "ABSENT" and len(w) == 2:
                out[w[1]] = None
        return out

    def put(self, pairs):
        parts = ["$ErrorActionPreference='Stop'", "$t=%s" % _q(self.folder)]
        for name, src in pairs:
            try:
                wr = subprocess.run(["wslpath", "-w", src], capture_output=True, text=True,
                                    timeout=30, stdin=subprocess.DEVNULL)  # budget: danger=a hung wslpath holds the one-minute mirror unit
            except subprocess.TimeoutExpired as e:
                raise OSError("wslpath timed out: %s" % e)
            w = (wr.stdout or "").strip()
            if wr.returncode != 0 or not w:
                detail = " ".join((wr.stderr or wr.stdout or "").split())
                raise OSError("wslpath failed (exit %s): %s" % (wr.returncode, detail or src))
            parts.append("Copy-Item -LiteralPath %s -Destination (Join-Path $t %s) -Force" % (_q(w), _q(name)))
        r = self._run("; ".join(parts))
        if r.returncode != 0:
            raise OSError("powershell copy failed: " + _detail(r))


def make_target(path):
    if len(path) > 2 and path[1] == ":" and path[2] in "\\/":
        return PowershellTarget(path)
    return LocalTarget(path)


def main():
    miss = [k for k in ("RM_STATUS_MIRROR_SOURCES", "RM_STATUS_MIRROR_TARGET") if not os.environ.get(k)]
    if miss:
        print("config missing: %s is not set (the service unit sets it)" % ", ".join(miss), file=sys.stderr)
        return 2
    sources = [s for s in os.environ["RM_STATUS_MIRROR_SOURCES"].split(":") if s]
    target = make_target(os.environ["RM_STATUS_MIRROR_TARGET"])
    rc = 0
    present = []
    for s in sources:
        if os.path.isfile(s):
            present.append(s)
        else:
            print("source missing %s (%s)" % (os.path.basename(s), s))
            rc = 1
    try:
        have = target.read([os.path.basename(s) for s in present])
        todo = [(os.path.basename(s), s) for s in present if have.get(os.path.basename(s)) != sha(s)]
        if todo:
            target.put(todo)
    except DriveNotReachable as e:
        print("drive not reachable: %s" % e)
        return 3
    except OSError as e:
        print("copy failed: %s" % e)
        return 1
    copied = {n for n, _ in todo}
    for s in present:
        n = os.path.basename(s)
        print(("copied " if n in copied else "unchanged ") + n)
    return rc


if __name__ == "__main__":
    sys.exit(main())
