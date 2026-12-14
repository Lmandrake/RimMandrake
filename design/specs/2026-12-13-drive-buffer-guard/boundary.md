# BOUNDARY: the host guard of Archmagi's kernel memory for the Windows drives (order7_guard.py), Design Version 0.2.0

Code: `src/RimMandrake/Utils/order7_guard.py`. Its settings are `src/RimMandrake/Utils/systemd/90-rm-order7.conf` and
one line of `/etc/wsl.conf`; `rm-order7.timer` runs it. Each promise has a test of its name in
`src/RimMandrake/Utils/selftest_order7_guard.py`.

Version 0.1.0 (2026-11-06) kept the kernel able to hand out order-7 blocks, which every new hv_sock channel asks
(`DRVFS_ENOMEM_FIX_ORDER_SEVEN_RUNS_DRY`). Version 0.2.0 (2026-12-13) adds the drives' own buffer. A read, a write or a
listing of `/mnt/c` or `/mnt/d` is a 9p call that asks one buffer of the mount's `msize`. At the default 65536 that is an
order-4 block, which the kernel may refuse at a zone's min watermark, and the call then ends in a bare ENOMEM.

Measured 2026-12-13 on Archmagi (item `RIMMANDRAKE_SHOW_DIRECTSUN_REPAIRED_SCENES_BOTH_WAYS_LIVE`):

- 35 `page allocation failure: order:4` in `p9_fcall_init` in 2.7 h under a host load of 20 to 31, 22 of them in python;
  a DirectSun range visit and a rehearsal each lost a check to one.
- At a failure the Normal zone stood at its min watermark with 3978 free 64 kB blocks: the watermark, not fragmentation.
- A drvfs mount takes `msize=32768` (an order-3 block, a size the kernel does not refuse).
- `[automount] options = "msize=32768"` in `/etc/wsl.conf` mounts every drive so at a distro's start, with every other
  option as before (a throwaway distro on the same WSL 2.7.11, with the conf's three sections).
- The cost, same 400 MB file through both mounts under a load of 16: reads 113-138 MB/s against 178-220, writes 84-105
  against 110-134, a listing of 801 entries the same.

Not measured: that the refusals end on the real mounts. The reading's `new_order4_failures` counts them on each timer run,
before and after the next WSL start.

Offline simulation: yes. The guard's decisions (the conf's text, a mount table's reading, the state of the drives, the
count of refusals) are pure functions of text, and the selftest runs them on a fake `/proc` and on conf texts. The write
of `/etc/wsl.conf` as root and the WSL start that applies it are not simulated: `install` reads the file back, and
`status` reads the live mounts.

## ACCEPTS (the only inputs it is built for)

- **one-distro-with-interop.** Root comes from `wsl.exe -u root` in the default distro.
- **an-ini-conf.** `/etc/wsl.conf` in the form WSL reads: `[section]` lines and `key = value` lines.

## DOES NOT SURVIVE (not promised)

- **a-restart.** No command here restarts WSL. A drive stays on its old size until the next WSL start, and the state reads
  PENDING until then.
- **a-drive-mounted-by-hand-or-fstab.** Only the automount's option is written. A drive that `/etc/fstab` mounts keeps
  the options of its own line.

## PROMISES (each one is owed a test of the same name)

- **the-sysctls-are-read-and-drift-is-named.** Each sysctl of the shipped conf is read from `/proc/sys`; one off its
  target, or unreadable, is drift by name. Free blocks of order 7 and above are summed per zone. A kernel failure line
  counts once: only after the last reading of the same boot, and from zero after a reboot. An unreadable kernel log is
  None, never 0.
- **the-conf-carries-the-small-buffer.** `conf_with_msize` puts `msize=32768` among `[automount]`'s options and leaves
  every other line and every other option byte for byte: a conf with no such section gains it at the end, a section
  with no options line gains the line, another size is replaced. A conf that carries it already is left as it is.
- **a-live-mount-names-its-buffer.** `drive_mounts` reads the `msize` of each drvfs mount from the mount table. A line
  with no size reads as unread, and an unreadable table as None, never as a size or an empty set.
- **a-pending-restart-is-not-drift.** The drives read OK when the conf carries the size and every drive is on it,
  PENDING (exit 0) when a drive is still on its old size, by name, and MISSING (exit 1) only when the conf does not
  carry it, which `install` repairs.
- **order-four-refusals-are-counted.** The reading counts the new `order:4` failures apart from the `order:7` ones, by
  the same rule, and carries the conf's size, each drive's size and the drives' state.
