# Work bundle WB-cause-RIMMANDRAKE-SHOW-DIRECTSUN-REPAIRED-SCENES-BOTH-WAYS-LIVE-20261214-080752

Cause: RIMMANDRAKE_SHOW_DIRECTSUN_REPAIRED_SCENES_BOTH_WAYS_LIVE. Seat BENCH. Run on SteveDesktop; the member's act is on Archmagi.

| item | class | state |
|---|---|---|
| RIMMANDRAKE_END_DRIVE_READ_REFUSALS_SMALLER_NINEP_BUFFER | REFUSED (files-held: a WSL restart on Archmagi ends every run there) | claimed 0cea7c3b9c; shaped 69576e6bcc (check part + restart routed to the Conductor); dated wait to 2026-12-15 |

## Readings, 00:11 PST 2026-12-14 (Archmagi, over ssh)

- `mount`: /mnt/c and /mnt/d are 9p with msize=65536, so the item's outcome check reads RED.
- `/etc/wsl.conf` holds `[automount] options = "msize=32768"`; `order7_guard.py status` reads `drives PENDING: the conf carries msize=32768; /mnt/c, /mnt/d, /mnt/e, /mnt/f still at 65536 until the next WSL start`.
- In flight on Archmagi WSL: the windows CONDUCTOR, HESTIA, EMERGENCY, MESSENGER and the RC server; the detached runs
  rm-detached-bench-rimmandrake-port-wreckedmachines-scenes-1797188418 (holds ArchSmall), ...-drive-directsun-in-game-visi-1797232618,
  ...-fix-stage-six-brief-listing-1797232674; three rm-gemini-job units and the Gemini outside reviewer.
- The item's precondition (ArchSmall's holder ended, no detached run in flight) does not hold. No restart was done.

## What is left

- The Conductor picks the moment for `wsl.exe --shutdown` on Archmagi (it ends the Conductor's own window). After it: `order7_guard.py status` must read `drives OK`, and the item's check goes green; then read `new_order4_failures` in `~/.local/state/rm-order7/reading.json` over a loaded day (before: 35 order-4 refusals in 2.7 h).
