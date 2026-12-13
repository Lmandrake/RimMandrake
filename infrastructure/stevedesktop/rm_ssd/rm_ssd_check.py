#!/usr/bin/env python3
"""rm_ssd_check.py - are SteveDesktop's ~/rm and ~/rmbig on the NVMe? (RIMMANDRAKE_MOVE_STEVEDESKTOP_CLONES_TO_SSD_LINUX_DRIVE_SITS_ON_HARD_DISK;
~/rmbig since RIMMANDRAKE_RECONFIGURE_STEVEDESKTOP_DISKS_TO_STUDY_PICK_A, 2026-12-13)

Run by rm-ssd-check.timer (systemd --user, every 10 min). Installed outside ~/rm (~/.local/bin), because it must
answer when ~/rm is not mounted. Writes ~/.local/state/rm-ssd/last.json on every run, with one verdict:
    ON_NVME        ~/rm and ~/rmbig are each their own disk's ext4 (its UUID) and C:, which holds both vhdx files, is on an NVMe bus
    NOT_MOUNTED    ~/rm is not a mount point
    WRONG_DISK     ~/rm is mounted from another filesystem
    BIG_NOT_MOUNTED  ~/rmbig is not a mount point (a plain folder on the hard disk: every clone put there would be slow)
    BIG_WRONG_DISK   ~/rmbig is mounted from another filesystem
    NOT_NVME       C: reads a bus other than NVMe
    COULD_NOT_LOOK the Windows side could not be read (the cause is in `why`)
and writes reading.json ONLY on ON_NVME, so the live promise
`unit=rm-ssd-check.timer reading=/home/mandrake/.local/state/rm-ssd/reading.json max_age=1h host=stevedesktop`
goes stale, and breaks, as soon as ~/rm or ~/rmbig leaves the NVMe. Exit 0 ON_NVME, 1 a wrong place, 5 could not look.
"""
import json
import os
import subprocess
import sys
import time

UUID = "3bfbfd35-f6eb-41fe-a94d-10faf48fa360"
MP = "/home/mandrake/rm"
VHD = r"C:\WSL\rmssd\rm.vhdx"
BIG_UUID = "a15751f7-5aa0-460f-af50-608afe31b1a0"  # label rmbig, made 2026-12-12 11:10 PM PST (item ..._PICK_A row 2.2)
BIG_MP = "/home/mandrake/rmbig"
BIG_VHD = r"C:\WSL\rmssd\rmbig.vhdx"
STATE = os.path.expanduser("~/.local/state/rm-ssd")
PS = "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
PS_TIMEOUT_S = 60  # budget: danger=a powershell.exe that never returns holds the timer's oneshot unit active, so no later run fires; evidence=Windows calls from SteveDesktop have hung (RUNBOOK: scp past 120 s); longest=1.6s (three measured runs of the whole check, 2026-11-25)

WSL_DIR = "/run/WSL"
CMD = "/mnt/c/Windows/System32/cmd.exe"
PROBE_TIMEOUT_S = 5  # budget: danger=a dead /run/WSL socket that hangs holds the oneshot unit active, so no later run fires; evidence=/run/WSL/1_interop hung on SteveDesktop (WSL 3.0.5.0, 2026-12-13, worker.py); longest=0.066s (cmd.exe /c exit 0 there, same day)


def _probe(sock):
    try:
        r = subprocess.run([CMD, "/c", "exit", "0"], env=dict(os.environ, WSL_INTEROP=sock), stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=PROBE_TIMEOUT_S)
        return r.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def interop_env(environ=None, wsl_dir=WSL_DIR, probe=_probe):
    """-> the environment to start a Windows program with: WSL_INTEROP set to the first socket that answers. A systemd
    --user unit has no WSL_INTEROP, and after the WSL restart of 2026-12-12 11:40 PM PST every run of this check got
    'powershell.exe: Invalid argument' (21 in a row, COULD_NOT_LOOK) while an ssh shell's socket answered. The order is
    worker.live_wsl_interop's (the rule's home; this file is installed outside ~/rm and cannot import it): a live
    inherited socket, then the session sockets (pid > 2) from the smallest, then the boot ones. None answers: the
    environment is returned unchanged, so the failure names itself."""
    env = dict(os.environ if environ is None else environ)
    try:
        names = [n for n in os.listdir(wsl_dir) if n.endswith("_interop") and n[:-8].isdigit()]
    except OSError:
        return env
    names.sort(key=lambda n: (int(n[:-8]) <= 2, int(n[:-8])))
    cands = [os.path.join(wsl_dir, n) for n in names]
    cur = env.get("WSL_INTEROP")
    if cur:
        cands = [cur] + [c for c in cands if c != cur]
    for sock in cands:
        if os.path.exists(sock) and probe(sock):
            env["WSL_INTEROP"] = sock
            return env
    return env


def findmnt(field, mp=MP):
    r = subprocess.run(["findmnt", "-n", "-o", field, "--mountpoint", mp], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def mount_info(mp):
    """-> {"mounted": False} when mp is not a mount point, else its source, uuid and free GB."""
    if subprocess.run(["mountpoint", "-q", mp]).returncode != 0:
        return {"mounted": False}
    st = os.statvfs(mp)
    return {"mounted": True, "source": findmnt("SOURCE", mp), "uuid": findmnt("UUID", mp),
            "free_gb": round(st.f_bavail * st.f_frsize / 1e9, 1)}


def windows_bus():
    """-> (bus, why): C:'s bus type, after checking the vhdx is there; bus None when it could not be read."""
    cmd = ("Get-Item '%s','%s' -ErrorAction Stop | Out-Null; (Get-Partition -DriveLetter C | Get-Disk).BusType"
           % (VHD, BIG_VHD))
    try:
        r = subprocess.run([PS, "-NoProfile", "-NonInteractive", "-Command", cmd], capture_output=True, text=True,
                           timeout=PS_TIMEOUT_S, stdin=subprocess.DEVNULL, env=interop_env())
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, "powershell.exe: %s: %s" % (type(e).__name__, e)
    lines = [x.strip() for x in r.stdout.replace("\r", "").splitlines() if x.strip()]
    if r.returncode != 0 or not lines:
        return None, "powershell.exe rc=%d: %s" % (r.returncode, (r.stderr or r.stdout).strip()[-200:])
    return lines[-1], ""


def measure():
    rec = {"schema": "steve.rm_ssd/1", "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "mount": MP,
           "uuid_want": UUID, "vhd": VHD, "big_mount": BIG_MP, "big_uuid_want": BIG_UUID, "big_vhd": BIG_VHD}
    rm = mount_info(MP)
    if not rm["mounted"]:
        return dict(rec, verdict="NOT_MOUNTED", why="%s is not a mount point: the SSD disk is not mounted" % MP)
    rec.update(source=rm["source"], uuid=rm["uuid"], free_gb=rm["free_gb"])
    if rec["uuid"] != UUID:
        return dict(rec, verdict="WRONG_DISK", why="%s is mounted from %s (uuid %s), not the SSD disk's fs" %
                    (MP, rec["source"], rec["uuid"]))
    big = mount_info(BIG_MP)
    if not big["mounted"]:
        return dict(rec, verdict="BIG_NOT_MOUNTED",
                    why="%s is not a mount point: the big SSD disk is not mounted, so it is a plain folder on the hard disk" % BIG_MP)
    rec.update(big_source=big["source"], big_uuid=big["uuid"], big_free_gb=big["free_gb"])
    if big["uuid"] != BIG_UUID:
        return dict(rec, verdict="BIG_WRONG_DISK", why="%s is mounted from %s (uuid %s), not the big SSD disk's fs" %
                    (BIG_MP, big["source"], big["uuid"]))
    bus, why = windows_bus()
    rec["bus"] = bus
    if bus is None:
        return dict(rec, verdict="COULD_NOT_LOOK", why=why)
    if bus != "NVMe":
        return dict(rec, verdict="NOT_NVME", why="C:, which holds %s and %s, is on bus %s" % (VHD, BIG_VHD, bus))
    return dict(rec, verdict="ON_NVME", why="%s and %s are the SSD disks' file systems, %s and %s on C:, bus NVMe"
                % (MP, BIG_MP, VHD, BIG_VHD))


def write(name, rec):
    os.makedirs(STATE, exist_ok=True)
    p = os.path.join(STATE, name)
    with open(p + ".tmp", "w") as f:
        f.write(json.dumps(rec) + "\n")
    os.replace(p + ".tmp", p)


def main():
    rec = measure()
    write("last.json", rec)
    if rec["verdict"] == "ON_NVME":
        write("reading.json", rec)
    print(json.dumps(rec))
    return {"ON_NVME": 0, "COULD_NOT_LOOK": 5}.get(rec["verdict"], 1)


if __name__ == "__main__":
    sys.exit(main())
