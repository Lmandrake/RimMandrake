#!/usr/bin/env python3
"""Selftest for order7_guard.py against a FAKE /proc (no root, no wsl.exe, no real dmesg).

Planted breaks it must catch: a sysctl one off its target (drift), a missing sysctl file, buddyinfo order-7+
summed from the wrong column, a failure line at or before the last reading counted again, a reboot (uptime fell)
that must count from zero, a non-order-7 failure counted, and the shipped conf losing a key; for the drives: a conf
line of another section taken for the drives', an option or a line lost in the merge, a drive with no size read as a
size, a drive that waits for a restart read as a failure, and an order:4 refusal counted as order:7.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import order7_guard as G  # noqa: E402

FAILS = []


def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


BUDDY = ("Node 0, zone    DMA32   1   2   3   4   5   6   7   8   9  10  11 \n"
         "Node 0, zone   Normal  10  20  30  40  50  60  70   0   2   1   0 \n")
DMESG = ("[100.000001] kworker/0:1: page allocation failure: order:7, mode:0xdc0(GFP_KERNEL|__GFP_ZERO)\n"
         "[200.500000] kworker/0:2: page allocation failure: order:7, mode:0xdc0(GFP_KERNEL|__GFP_ZERO)\n"
         "[250.000000] python3: page allocation failure: order:3, mode:0xdc0\n"
         "[300.000000] kworker/0:3: page allocation failure: order:7, mode:0xdc0(GFP_KERNEL|__GFP_ZERO)\n")


def fake_proc(root, vals):
    (root / "sys" / "vm").mkdir(parents=True, exist_ok=True)
    for k, v in vals.items():
        (root / "sys" / k.replace(".", "/")).write_text(v + "\n")
    (root / "buddyinfo").write_text(BUDDY)
    (root / "uptime").write_text("400.12 1000.0\n")


MOUNTS_64 = ("/dev/sdc / ext4 rw,relatime 0 0\n"
             "C:\\134 /mnt/c 9p rw,noatime,aname=drvfs;path=C:\\;uid=1000;gid=1000;symlinkroot=/mnt/,cache=0x5,access=client,msize=65536,trans=fd,rfd=6,wfd=6 0 0\n"
             "D:\\134 /mnt/d 9p rw,noatime,aname=drvfs;path=D:\\;uid=1000;gid=1000;symlinkroot=/mnt/,cache=0x5,access=client,msize=65536,trans=fd,rfd=6,wfd=6 0 0\n"
             "none /mnt/wsl tmpfs rw,relatime 0 0\n")
CONF_NOW = "[boot]\nsystemd=true\n\n[user]\ndefault=mandrake\n"
DMESG4 = ("[100.000001] python3: page allocation failure: order:4, mode:0x40c40(GFP_NOFS|__GFP_COMP)\n"
          "[150.000000] kworker/0:2: page allocation failure: order:7, mode:0xdc0(GFP_KERNEL|__GFP_ZERO)\n"
          "[300.000000] find: page allocation failure: order:4, mode:0x40dc0(GFP_KERNEL|__GFP_ZERO|__GFP_COMP)\n")


def t_the_conf_carries_the_small_buffer():
    new = G.conf_with_msize(CONF_NOW)
    ok(new.startswith(CONF_NOW) and new.endswith('[automount]\noptions = "msize=32768"\n') and G.conf_msize(new) == 32768,
       "a conf with no [automount] gains the section and keeps the rest byte for byte: %r" % new[len(CONF_NOW):])
    ok(G.conf_with_msize(new) == new, "a conf that carries it already is left as it is")
    bare = "[automount]\noptions = msize=32768,metadata  \n"
    ok(G.conf_with_msize(bare) == bare, "a line that carries it in another spelling (no quotes, spaces) is not rewritten")
    ok(G.conf_msize(CONF_NOW) is None, "a conf without it reads as none, not as a number")
    old = '[automount]\nenabled = true\noptions = "metadata,umask=22"\n\n[boot]\nsystemd=true\n'
    new = G.conf_with_msize(old)
    ok(new == '[automount]\nenabled = true\noptions = "metadata,umask=22,msize=32768"\n\n[boot]\nsystemd=true\n',
       "other options of the drive stay, and so does every other line: %r" % new)
    new = G.conf_with_msize('[automount]\noptions = "msize=65536,metadata"\n')
    ok(new == '[automount]\noptions = "msize=32768,metadata"\n', "another size is replaced, not doubled: %r" % new)
    new = G.conf_with_msize("[automount]\nenabled = true\n[boot]\nsystemd=true\n")
    ok(new == '[automount]\nenabled = true\noptions = "msize=32768"\n[boot]\nsystemd=true\n' and "systemd=true" in new,
       "a section without options gains the line inside it: %r" % new)
    ok(G.conf_msize('[boot]\noptions = "msize=32768"\n') is None, "an options line of another section is not the drives'")


def t_a_live_mount_names_its_buffer():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "mounts").write_text(MOUNTS_64)
        ok(G.drive_mounts(proc=root) == {"/mnt/c": 65536, "/mnt/d": 65536}, "the two drives and their size, no other mount: %s" % G.drive_mounts(proc=root))
        (root / "mounts").write_text(MOUNTS_64.replace("msize=65536,trans=fd,rfd=6,wfd=6 0 0\nnone", "trans=fd 0 0\nnone"))
        ok(G.drive_mounts(proc=root) == {"/mnt/c": 65536, "/mnt/d": None}, "a drive line with no size reads as unread, never as a size")
        (root / "mounts").unlink()
        ok(G.drive_mounts(proc=root) is None, "an unreadable mount table is None, not an empty set")


def t_a_pending_restart_is_not_drift():
    ok(G.drive_state(32768, {"/mnt/c": 32768, "/mnt/d": 32768}) == ("OK", 0), "conf set and every drive on it: OK")
    st = G.drive_state(32768, {"/mnt/c": 65536, "/mnt/d": 32768})
    ok(st[0].startswith("PENDING") and "/mnt/c" in st[0] and "/mnt/d" not in st[0] and st[1] == 0,
       "conf set, a drive still on the old size: pending the next WSL start, by name, and not a failure: %s" % (st,))
    st = G.drive_state(None, {"/mnt/c": 65536})
    ok(st[0].startswith("MISSING") and st[1] == 1, "the conf does not carry it: a failure that install repairs: %s" % (st,))
    st = G.drive_state(65536, {"/mnt/c": 65536})
    ok(st[0].startswith("MISSING") and st[1] == 1, "a conf carrying another msize is MISSING, not PENDING: %s" % (st,))
    st = G.drive_state(32768, None)
    ok(st[0].startswith("UNREAD") and st[1] == 0, "a mount table that cannot be read is said so: %s" % (st,))
    script = str(Path(__file__).resolve().with_name("order7_guard.py"))
    with tempfile.TemporaryDirectory() as td:
        root = Path(td) / "proc"
        fake_proc(root, G.targets())
        (root / "mounts").write_text(MOUNTS_64)
        wslconf = Path(td) / "wsl.conf"
        env = dict(os.environ, RM_ORDER7_PROC=str(root), RM_ORDER7_WSLCONF=str(wslconf))
        wslconf.write_text(CONF_NOW)
        r = subprocess.run([sys.executable, script, "status"], env=env, capture_output=True, text=True, timeout=30)
        ok(r.returncode == 1 and "drives MISSING:" in r.stdout,
           "status exits 1 when sysctls are OK but conf lacks msize=32768: rc=%d %r" % (r.returncode, r.stdout))
        wslconf.write_text(G.conf_with_msize(CONF_NOW))
        r = subprocess.run([sys.executable, script, "status"], env=env, capture_output=True, text=True, timeout=30)
        ok(r.returncode == 0 and "drives PENDING:" in r.stdout and "/mnt/c" in r.stdout,
           "status exits 0 when conf carries msize=32768 and drives wait for restart: rc=%d %r" % (r.returncode, r.stdout))
        (root / "mounts").write_text(MOUNTS_64.replace("msize=65536", "msize=32768"))
        r = subprocess.run([sys.executable, script, "status"], env=env, capture_output=True, text=True, timeout=30)
        ok(r.returncode == 0 and "drives OK\n" in r.stdout,
           "status exits 0 with drives OK once every drive is on msize=32768: rc=%d %r" % (r.returncode, r.stdout))


def t_order_four_refusals_are_counted():
    ok(G.dmesg_failures(DMESG4, 0.0, order=4) == [100.000001, 300.0] and G.dmesg_failures(DMESG4, 0.0) == [150.0],
       "order:4 lines are counted apart from order:7")
    want = G.targets()
    r = G.build_reading(want, want, {"Normal": 3}, 400.0, {"uptime_s": 100.000001, "boot_id": "b1"}, DMESG4, None, None, "b1",
                        conf_msize=32768, mounts={"/mnt/c": 65536})
    ok(r["new_order4_failures"] == 1 and r["new_order7_failures"] == 1 and r["drive_msize_conf"] == 32768
       and r["drive_msize_live"] == {"/mnt/c": 65536} and r["drive_state"].startswith("PENDING"),
       "the reading carries the new refusals of each order and the drives' state: %s" % {k: r[k] for k in r if 'order4' in k or 'drive' in k})
    r = G.build_reading(want, want, {"Normal": 3}, 400.0, None, None, "dmesg rc=1", None, conf_msize=None, mounts=None)
    ok(r["new_order4_failures"] is None, "an unreadable kernel log is None, not 0 refusals")


def t_install_writes_a_missing_conf_and_preserves_crlf():
    def fake_root(command):
        if command.startswith("printf "):
            return 0, ""
        result = subprocess.run(["sh", "-c", command], capture_output=True, text=True)
        return result.returncode, result.stderr

    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "wsl.conf"
        backup = path.with_suffix(".conf.rm-before-msize")
        with patch.multiple(G, WSL_CONF=path, STATE=path.parent, as_root=fake_root, cmd_status=lambda: 0):
            rc = G.cmd_install()
            ok(rc == 0 and path.exists() and G.conf_msize(G.read_conf()) == G.MSIZE and not backup.exists(),
               "install creates an absent configuration without a backup")

            original = b'[automount]\r\noptions = "metadata"\r\n\r\n[boot]\r\nsystemd=true\r\n'
            path.write_bytes(original)
            rc = G.cmd_install()
            expected = original.replace(b'"metadata"', b'"metadata,msize=32768"')
            ok(rc == 0 and path.read_bytes() == expected and backup.read_bytes() == original,
               "install preserves CRLF and backs up the original bytes")


def t_timer_counts_refusals_across_the_log_snapshot():
    before_cutoff = "[400.100000] page allocation failure: order:4\n"
    after_cutoff = "[400.300000] page allocation failure: order:4\n"
    readings = []
    samples = []

    def sample_uptime():
        samples.append(None)
        return 400.2 if not readings else 500.0

    def snapshot():
        return (before_cutoff + after_cutoff if samples else ""), None

    want = G.targets()
    with patch.multiple(G, current=lambda _: want, uptime=sample_uptime, read_dmesg=snapshot,
                        read_conf=lambda: "", order7_blocks=dict, drive_mounts=dict, boot_id=lambda: "b1",
                        last_reading=lambda: readings[-1] if readings else None, write_reading=readings.append):
        G.cmd_run(no_apply=True)
        G.cmd_run(no_apply=True)

    counts = [reading["new_order4_failures"] for reading in readings]
    ok(counts == [1, 1], "the timer counts each refusal once across its cutoff: %s" % counts)


def main():
    for t in (t_the_sysctls_are_read_and_drift_is_named, t_the_conf_carries_the_small_buffer, t_a_live_mount_names_its_buffer, t_a_pending_restart_is_not_drift,
              t_order_four_refusals_are_counted, t_install_writes_a_missing_conf_and_preserves_crlf,
              t_timer_counts_refusals_across_the_log_snapshot):
        try:
            t()
        except Exception as e:  # noqa: BLE001 - a case that cannot run is a failure by name
            ok(False, "%s: %s: %s" % (t.__name__, type(e).__name__, e))
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


def t_the_sysctls_are_read_and_drift_is_named():
    want = G.targets()
    ok(set(want) == {"vm.min_free_kbytes", "vm.watermark_scale_factor", "vm.compaction_proactiveness"},
       "shipped conf names the three sysctls: %s" % sorted(want))
    ok(want.get("vm.min_free_kbytes") == "1048576", "min_free_kbytes target is the measured 1 GiB")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td) / "proc"
        fake_proc(root, want)
        have = G.current(want, proc=root)
        ok(G.drift(want, have) == {}, "all at target -> no drift")
        bad = dict(want, **{"vm.watermark_scale_factor": "10"})
        fake_proc(root, bad)
        d = G.drift(want, G.current(want, proc=root))
        ok(list(d) == ["vm.watermark_scale_factor"] and d["vm.watermark_scale_factor"] == ("10", "200"),
           "one key off -> exactly that drift: %s" % d)
        (root / "sys" / "vm" / "compaction_proactiveness").unlink()
        d = G.drift(want, G.current(want, proc=root))
        ok("vm.compaction_proactiveness" in d and str(d["vm.compaction_proactiveness"][0]).startswith("UNREADABLE"),
           "missing sysctl file reads as UNREADABLE drift, never as OK")
        z = G.order7_blocks(proc=root)
        ok(z == {"DMA32": 8 + 9 + 10 + 11, "Normal": 0 + 2 + 1 + 0}, "order 7+ per zone from columns 7..10: %s" % z)
        ok(G.uptime(proc=root) == 400.12, "uptime parsed")
        ok(G.dmesg_failures(DMESG, 0.0) == [100.000001, 200.5, 300.0], "all three order:7 lines, the order:3 one ignored")
        ok(G.dmesg_failures(DMESG, 200.5) == [300.0], "a line at the last reading's uptime is not counted again")
        r = G.build_reading(want, want, z, 400.12, {"uptime_s": 200.5, "boot_id": "b1"}, DMESG, None, None, "b1")
        ok(r["new_order7_failures"] == 1 and r["sysctl_ok"] is True, "same boot: only the new failure counts")
        r = G.build_reading(want, want, z, 350.0, {"uptime_s": 9999.0, "boot_id": "b1"}, DMESG, None, None, "b1")
        ok(r["new_order7_failures"] == 3 and r["counted_after_uptime_s"] == 0.0, "reboot (uptime fell) counts from 0")
        r = G.build_reading(want, want, z, 400.12, {"uptime_s": 200.5, "boot_id": "b0"}, DMESG, None, None, "b1")
        ok(r["new_order7_failures"] == 3, "new boot_id with a larger uptime still counts from 0")
        r = G.build_reading(want, bad, z, 400.0, None, None, "dmesg rc=1", None)
        ok(r["new_order7_failures"] is None and r["sysctl_ok"] is False, "unreadable dmesg is None, not 0; drift is not ok")
        out = Path(td) / "state" / "reading.json"
        G.write_reading(r, out)
        ok(json.loads(out.read_text())["order7_free_total"] == sum(z.values()), "reading written and parseable")
        cmd = G.apply_cmd(want)
        ok(cmd.startswith("sysctl -q -w ") and "vm.min_free_kbytes=1048576" in cmd, "apply command: %s" % cmd)


if __name__ == "__main__":
    sys.exit(main())
