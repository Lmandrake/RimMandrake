#!/usr/bin/env python3
"""order7_guard.py - keep the WSL kernel able to hand out order-7 blocks (DRVFS_ENOMEM_FIX_ORDER_SEVEN_RUNS_DRY).

The failure: `page allocation failure: order:7` in dmesg, from vmbus_alloc_ring <- hvs_probe (every new hv_sock
channel, which /mnt drvfs and Windows interop open, wants a 512 KiB contiguous ring). MemFree sat at the low
watermark (~100 MB of 28 GB, min_free_kbytes 45056) because the page cache fills everything, so no free pool
existed to build an order-7 block from. Measured 2026-11-06 (D:\\ClaudeWork\\rimmandrake\\DRVFS_ENOMEM_FIX_ORDER_SEVEN_RUNS_DRY):
  compact_memory alone       no change (Normal zone order 7+ stayed 0)
  drop_caches + compact      order 7+ 0 -> 468, but the cache ate 18 GB of free memory again within 6 minutes
  the sysctls in 90-rm-order7.conf   order 7+ between 24 and 1040 every minute for 7 minutes, MemFree ~2.5 GB, 0 failures
So the fix is the watermark sysctls, persisted in /etc/sysctl.d (applied at every boot by systemd-sysctl), and
this script on rm-order7.timer records the reading and re-applies them if something resets them.

    order7_guard.py run [--no-apply]   the timer: read the sysctls (re-apply as root through wsl.exe on drift),
                                       count free order-7+ blocks and new order:7 dmesg failures, write READING
    order7_guard.py status             exit 0 when every sysctl is at its target, else 1; one line each
    order7_guard.py install            as root (wsl.exe -u root): copy the conf to /etc/sysctl.d and apply it

Root comes from `wsl.exe -u root` (no sudo without a password here). RM_ORDER7_PROC and RM_ORDER7_STATE move
/proc and the state dir (tests only).
"""
import json
import os
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONF = HERE / "systemd" / "90-rm-order7.conf"
ETC_CONF = "/etc/sysctl.d/90-rm-order7.conf"
PROC = Path(os.environ.get("RM_ORDER7_PROC", "/proc"))
STATE = Path(os.environ.get("RM_ORDER7_STATE", os.path.expanduser("~/.local/state/rm-order7")))
READING = STATE / "reading.json"
FAIL_RX = re.compile(r"^\[\s*(\d+\.\d+)\].*page allocation failure: order:(\d+)\b")
# The drives. A read, a write or a listing of /mnt/c or /mnt/d is a 9p call that asks one buffer of the mount's msize;
# at the default 65536 that is an order-4 block, which the kernel may refuse at a zone's min watermark, and the call
# then ends in ENOMEM (35 'page allocation failure: order:4' in p9_fcall_init in 2.7 h under a load of 20 to 31,
# 2026-12-13). At 32768 the buffer is an order-3 block, a size the kernel does not refuse. Measured the same day: a
# drvfs mount takes msize=32768; `[automount] options = "msize=32768"` in /etc/wsl.conf mounts every drive so at the
# distro's start (a throwaway distro, WSL 2.7.11); bulk reads ran 113-138 MB/s against 178-220, bulk writes 84-105
# against 110-134, a listing the same. The conf takes effect at the next WSL start only.
MSIZE = 32768
WSL_CONF = Path(os.environ.get("RM_ORDER7_WSLCONF", "/etc/wsl.conf"))


def targets(conf=CONF):
    """{'vm.min_free_kbytes': '1048576', ...} from sysctl.d syntax."""
    out = {}
    for line in Path(conf).read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if not line or "=" not in line:
            continue
        k, v = (s.strip() for s in line.split("=", 1))
        out[k] = v
    if not out:
        raise SystemExit("order7_guard: no sysctl in %s" % conf)
    return out


def current(keys, proc=None):
    proc = proc or PROC
    got = {}
    for k in keys:
        p = proc / "sys" / k.replace(".", "/")
        try:
            got[k] = p.read_text().strip()
        except OSError as e:
            got[k] = "UNREADABLE: %s" % e.__class__.__name__
    return got


def drift(want, have):
    return {k: (have.get(k), v) for k, v in want.items() if have.get(k) != v}


def order7_blocks(proc=None):
    """Free blocks of order >= 7 per zone, from /proc/buddyinfo (columns are orders 0..10)."""
    proc = proc or PROC
    zones = {}
    for line in (proc / "buddyinfo").read_text().splitlines():
        f = line.split()
        if len(f) < 5 or f[2] != "zone":
            continue
        counts = [int(x) for x in f[4:]]
        zones[f[3]] = sum(counts[7:])
    return zones


def uptime(proc=None):
    proc = proc or PROC
    return float((proc / "uptime").read_text().split()[0])


def dmesg_failures(text, after, order=7, *, through=float("inf")):
    """Kernel timestamps of failures of that order in (after, through] seconds of uptime."""
    out = []
    for line in text.splitlines():
        m = FAIL_RX.match(line)
        if m and int(m.group(2)) == order and after < float(m.group(1)) <= through:
            out.append(float(m.group(1)))
    return out


def drive_mounts(proc=None):
    """{mount point: msize, or None when its line names none} of every drvfs mount; None when the table is unreadable."""
    try:
        lines = ((proc or PROC) / "mounts").read_text().splitlines()
    except OSError:
        return None
    out = {}
    for line in lines:
        f = line.split()
        if len(f) >= 4 and f[2] == "9p" and "aname=drvfs" in f[3]:
            m = re.search(r"(?:^|,)msize=(\d+)", f[3])
            out[f[1]] = int(m.group(1)) if m else None
    return out


_SECTION = re.compile(r"^\s*\[([^\]]+)\]\s*$")
_OPTIONS = re.compile(r"^(\s*options\s*=\s*)(\"?)([^\"\n]*)(\"?)\s*$")


def _automount_options(text):
    """-> (line index of [automount]'s options, its match) or (index of the section's last line, None) or (None, None)."""
    lines, here, last = text.splitlines(), False, None
    for i, line in enumerate(lines):
        sec = _SECTION.match(line)
        if sec:
            if here:
                break
            here = sec.group(1).strip().lower() == "automount"
            last = i if here else last
            continue
        if here:
            m = _OPTIONS.match(line)
            if m:
                return i, m
            if line.strip():
                last = i
    return last, None


def conf_msize(text):
    """The msize that the conf's [automount] options set, or None."""
    _i, m = _automount_options(text)
    got = re.search(r"(?:^|,)\s*msize=(\d+)", m.group(3)) if m else None
    return int(got.group(1)) if got else None


def conf_with_msize(text, msize=MSIZE):
    """The conf with msize=<msize> among [automount]'s options: every other line and option stays byte for byte."""
    if conf_msize(text) == msize:
        return text
    lines = text.splitlines(keepends=True)
    i, m = _automount_options(text)
    newline = next((ending for line in lines if (ending := line[len(line.rstrip("\r\n")):])), "\n")
    if m:
        opts = [o for o in m.group(3).split(",") if o.strip()]
        opts = [("msize=%d" % msize if o.strip().startswith("msize=") else o) for o in opts]
        if not any(o.strip().startswith("msize=") for o in opts):
            opts.append("msize=%d" % msize)
        ending = lines[i][len(lines[i].rstrip("\r\n")):]
        lines[i] = '%s"%s"%s' % (m.group(1), ",".join(opts), ending)
    elif i is not None:
        lines[i] = lines[i] if lines[i].endswith(("\r", "\n")) else lines[i] + newline
        lines.insert(i + 1, 'options = "msize=%d"' % msize + newline)
    else:
        if lines and not lines[-1].endswith(("\r", "\n")):
            lines[-1] += newline
        lines += ([newline] if lines and lines[-1].strip() else [])
        lines += ["[automount]" + newline, 'options = "msize=%d"' % msize + newline]
    return "".join(lines)


def read_conf(path=None):
    try:
        with Path(path or WSL_CONF).open(newline="") as stream:
            return stream.read()
    except FileNotFoundError:
        return ""
    except OSError:
        return None


def drive_state(conf, mounts, msize=MSIZE):
    """-> (one line, exit code). Only a conf that does not carry the size is a failure: `install` repairs it. A drive
    still on its old size waits for the next WSL start, which no command here makes."""
    if conf != msize:
        return "MISSING: /etc/wsl.conf [automount] options carry msize=%s, not %d (order7_guard.py install)" % (conf, msize), 1
    if mounts is None:
        return "UNREAD: the conf carries msize=%d; the mount table could not be read" % msize, 0
    old = sorted(k for k, v in mounts.items() if v != msize)
    if old:
        return "PENDING: the conf carries msize=%d; %s still at %s until the next WSL start" % (
            msize, ", ".join(old), "/".join(sorted({str(mounts[k]) for k in old}))), 0
    return "OK", 0


def read_dmesg():
    try:
        r = subprocess.run(["dmesg"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, "dmesg: %s" % e.__class__.__name__
    if r.returncode != 0:
        return None, "dmesg rc=%d %s" % (r.returncode, r.stderr.strip())
    return r.stdout, None


def as_root(cmd):
    """Run a shell command as root through wsl.exe (interop); returns (rc, text)."""
    try:
        # stdin off the terminal: from a terminal that nobody answers this call hangs and leaves a spinning console host
        r = subprocess.run(["wsl.exe", "-u", "root", "--", "sh", "-c", cmd], stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        return 99, "wsl.exe: %s" % e.__class__.__name__
    return r.returncode, (r.stdout + r.stderr).strip()


def apply_cmd(want):
    return "sysctl -q -w " + " ".join("%s=%s" % (k, v) for k, v in sorted(want.items()))


def boot_id(proc=None):
    proc = proc or PROC
    try:
        return (proc / "sys" / "kernel" / "random" / "boot_id").read_text().strip()
    except OSError:
        return None


def last_reading(path=None):
    path = path or READING
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None


def build_reading(want, have, zones, up, prev, dmesg_text, dmesg_err, applied, boot=None, conf_msize=None, mounts=None):
    since = 0.0
    same_boot = bool(prev) and prev.get("boot_id") == boot and boot is not None
    if same_boot and isinstance(prev.get("uptime_s"), (int, float)) and prev["uptime_s"] <= up:
        since = float(prev["uptime_s"])    # same boot: count only what is new; a reboot counts from 0
    fails = None if dmesg_text is None else dmesg_failures(dmesg_text, since, through=up)
    fails4 = None if dmesg_text is None else dmesg_failures(dmesg_text, since, order=4, through=up)
    return {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "uptime_s": up,
        "boot_id": boot,
        "sysctl_target": want,
        "sysctl_live": have,
        "sysctl_ok": not drift(want, have),
        "reapplied": applied,
        "order7_free_blocks": zones,
        "order7_free_total": sum(zones.values()),
        "new_order7_failures": None if fails is None else len(fails),
        "new_order4_failures": None if fails4 is None else len(fails4),
        "drive_msize_conf": conf_msize,
        "drive_msize_live": mounts,
        "drive_state": drive_state(conf_msize, mounts)[0],
        "dmesg_error": dmesg_err,
        "counted_after_uptime_s": since,
    }


def write_reading(reading, path=None):
    path = Path(path or READING)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(reading, indent=1, sort_keys=True) + "\n")
    os.replace(tmp, path)


def cmd_run(no_apply):
    want = targets()
    have = current(want)
    applied = None
    d = drift(want, have)
    if d and not no_apply:
        rc, text = as_root(apply_cmd(want))
        applied = {"rc": rc, "drift": d, "out": text}
        have = current(want)
    # Snapshot after the cutoff so newer messages can be counted on the next run.
    up = uptime()
    text, err = read_dmesg()
    conf = read_conf()
    reading = build_reading(want, have, order7_blocks(), up, last_reading(), text, err, applied,
                            boot_id(), conf_msize=None if conf is None else conf_msize(conf), mounts=drive_mounts())
    write_reading(reading)
    print("order7_guard: sysctl_ok=%s order7_free=%d new_failures=%s new_order4=%s drives=%s%s" % (
        reading["sysctl_ok"], reading["order7_free_total"], reading["new_order7_failures"],
        reading["new_order4_failures"], reading["drive_state"].split(":")[0],
        " reapplied rc=%s" % applied["rc"] if applied else ""))
    return 0 if reading["sysctl_ok"] else 1


def cmd_status():
    want = targets()
    have = current(want)
    bad = drift(want, have)
    for k, v in sorted(want.items()):
        print("%s %s live=%s target=%s" % ("OK  " if k not in bad else "DRIFT", k, have.get(k), v))
    try:
        print("order7_free_blocks %s" % order7_blocks())
    except OSError as e:
        print("order7_free_blocks UNMEASURED: %s" % e.__class__.__name__)
    conf = read_conf()
    line, rc = drive_state(None if conf is None else conf_msize(conf), drive_mounts())
    print("drives %s" % line)
    return 1 if bad or rc else 0


def cmd_install():
    want = targets()
    body = CONF.read_text()
    # the conf is passed on stdin-free argv: printf with the literal text (no quote characters allowed in it)
    if "'" in body:
        raise SystemExit("order7_guard: conf may not hold a single quote")
    rc, text = as_root("printf '%%s' '%s' > %s && sysctl -q -p %s" % (body, ETC_CONF, ETC_CONF))
    print("install rc=%d %s" % (rc, text))
    if rc != 0:
        return 1
    conf = read_conf()
    if conf is None:
        print("install: %s could not be read; the drives' msize is not written" % WSL_CONF)
        return 1
    new = conf_with_msize(conf)
    if new != conf:
        # the new text goes through a file of this user; root keeps the old conf beside the new one
        STATE.mkdir(parents=True, exist_ok=True)
        tmp = STATE / "wsl.conf.new"
        tmp.write_text(new)
        conf_path = shlex.quote(str(WSL_CONF))
        backup_path = shlex.quote(str(WSL_CONF) + ".rm-before-msize")
        new_path = shlex.quote(str(tmp))
        rc, text = as_root(f'{{ [ ! -e {conf_path} ] || cp -p {conf_path} {backup_path}; }}'
                           f' && cp {new_path} {conf_path} && chmod 644 {conf_path}')
        print("install wsl.conf rc=%d %s" % (rc, text))
        if rc != 0 or read_conf() != new:
            print("install: %s does not hold the new text" % WSL_CONF)
            return 1
    return cmd_status()


def main(argv):
    if not argv or argv[0] not in ("run", "status", "install"):
        print(__doc__)
        return 2
    if argv[0] == "run":
        return cmd_run("--no-apply" in argv[1:])
    if argv[0] == "status":
        return cmd_status()
    return cmd_install()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
