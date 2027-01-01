# BOUNDARY: ssh between the two Linux sides takes the home network, Design Version 0.1.0

Code: `src/RimMandrake/Utils/home_path.py`, `infrastructure/stevedesktop/ssh_ready/hold_files.py`,
`infrastructure/stevedesktop/ssh_ready/install.sh`, and in `src/RimMandrake/Utils/deadman_check.py` the call of `home_path.arm()`
and the arm list `QUIET_ARMS`. Item: `RIMMANDRAKE_ROUTE_GUARDIAN_SSH_OFF_THE_SLOW_RELAY`. Tests:
`src/RimMandrake/Utils/selftest_home_path.py`.

The danger guarded: ssh from Archmagi's Linux to Guardian's Linux (and back) goes through Tailscale's relay in Los Angeles.
10 MB took 94 s there on 2026-12-30, and nine timer runs failed in 24 hours because ssh timed out.

Why the relay: each Linux sits behind the address translation of its own Windows, so Tailscale cannot join the two Linux sides
directly. Each Windows does reach the far Linux directly on the home network. The home way is therefore `tailscale.exe nc`
of this machine's own Windows, started by ssh's `ProxyCommand`. The home way has no listener, no open port and no new key. Tailscale SSH
at the far end admits the connection by the Tailscale identity of this machine's Windows, and the traffic stays encrypted.

A second cause stood behind the same timeouts. Guardian's Linux keeps its programs and its swap on the hard disk. Under memory
pressure it dropped the files of `tailscaled` and `bash`, and a login waited for the disk: 34 s by the home way on 2026-12-31, when the
disk pressure read 85%. `ssh_ready/` keeps both in memory.

## ACCEPTS

- **the-two-names.** `stevedesktop-wsl` on Archmagi and `archmagi-wsl` on Guardian, or the Tailscale address of that Linux.
- **any-ssh-program.** Whatever reads `~/.ssh/config`: ssh, scp, rsync, git.
- **the-switches.** `RM_HOME_PATH=off` in the environment of one ssh keeps that one connection off the home way.
  `RM_HOME_PATH_SAY=1` prints the way that the connection took; `=path` also reads whether
  Windows itself goes directly.

## DOES NOT SURVIVE

- **a-program-that-is-not-ssh.** A program that opens a Tailscale address itself goes by the relay, as before.
- **a-caller-with-its-own-proxycommand.** Its `-o ProxyCommand` stands in the place of this one.
- **a-connection-whose-way-dies.** ssh does not move a live connection. Windows' Tailscale does: when the home network fails
  under it, the connection goes on by the relay.

## PROMISES (each one has a test of the same name)

- **home-answers-first.** With both ways open, the connection is the home way's.
- **a-lost-start-is-tried-again.** WSL sometimes loses the start of a Windows program for 10 s. A second try starts before the
  relay does, and the first one is ended.
- **a-killed-ssh-leaves-no-process.** One small watcher for each connection ends the Windows process when ssh is gone, and itself
  when that process ends. The watcher holds none of the caller's output open.
- **a-silent-home-falls-back.** When the home way gives no answer in its head start, the relay starts beside it and the first
  greeting wins. The losing Windows process is ended.
- **a-broken-home-falls-back-at-once.** With no `tailscale.exe`, or one that exits, the relay starts with no wait.
- **off-is-for-one-connection.** `RM_HOME_PATH=off` starts no Windows process.
- **neither-way-says-so.** With both ways dead `rm-home-path` ends inside the caller's `ConnectTimeout`, with words that
  `machine_route.check_route` reads as a machine that cannot be reached.
- **the-config-keeps-every-other-line.** The block is written once, last. Taking it out gives the old text back. With
  `~/.local/bin/rm-home-path` gone, ssh reads the old settings.
- **a-failed-trial-changes-no-config.** `install` makes a second connection with the new config first. When that fails, the old
  config stands.
- **an-hour-by-the-relay-is-red.** A direction that read `relay` for more than an hour is a fault that names it. A config that
  lost the block reads `relay`. A reading of `home` ends the span, and an unread pass does not.
- **an-unread-way-is-neither.** With a direction unread, or by the relay inside the hour, the arm is left out of the pass: no open
  ticket is closed and none is filed.
- **an-old-copy-is-named.** An installed copy that differs from the repo's file is a fault.
- **login-files-stay-held.** `rm-ssh-ready.service` on Guardian holds the files of a login locked in memory, and holds the new file
  after an upgrade. The check names the service when it does not run.
- **no-address-in-the-repo.** The code and this page hold no network address.
