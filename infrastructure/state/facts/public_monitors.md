# Public monitor pages: addresses and how they are made

Order: the user's, 2026-12-18 (item RIMMANDRAKE_PUBLISH_FLEET_SOLO_CODE_MONITORS_TO_PUBLIC_WEB). Boundary page:
`design/specs/2026-12-18-public-monitors/boundary.md`. The inventory of pages is `src/RimMandrake/Utils/pages_index.py`
(`PUBLIC`).

## Addresses (public: anyone, no login)

| page | address | what it answers |
|---|---|---|
| index | https://www.myrandus.com/monitors/index.html | the list of the pages below and whether this pass made each |
| Fleet Now | https://www.myrandus.com/monitors/fleet.html | Augur's FLEET_NOW page as it is on Archmagi |
| Solo Now | https://www.myrandus.com/monitors/solo.html | every HanSolo run of each machine, running and finished, in the MATURATION_NOW look: state, bars, account (small type), spend, each mod's chain of runs |
| Code Status Now | https://www.myrandus.com/monitors/code.html | CODEBASE_NOW's clean/dirty treemap, click to zoom |
| Mods Now | https://www.myrandus.com/monitors/mods.html | each mod's version, stage, status and bars met |
| Ops Now | https://www.myrandus.com/monitors/ops.html | open alarms, flags and readings of the ops watch |

## How they are made

- Program: `src/RimMandrake/Utils/public_monitors.py`, no model. Unit: `rm-public-monitors.{service,timer}` on Archmagi.
  The unit runs the program from Archmagi's `/home/mandrake/rm/dispatch` checkout, 2 min after each pass ends. Install: `python3 src/RimMandrake/Utils/ops_clocks.py
  install rm-public-monitors --apply --enable`.
- Local folder: `D:\ClaudeWork\rimmandrake\public_monitors\site\`. State: `last_push.json` (each pass's upload line)
  and `pushed.json` (written only when a read-back of the public `status.json` shows this pass's stamp).
- Upload: rsync of that folder only to the ssh alias `myrandus`, folder `myrandus.com/monitors/`. Nothing else on the
  site is touched.
- Cadence: every page is remade every 2 min and reloads itself every 2 min, and at once when its tab is shown again with a copy older than 2 min. A page older than 6 min reads STALE.
  Mods Now re-gathers its facts every 10 min. Code Status Now's source census is rebuilt daily at 6 AM.
- Standing check: the deadman promise `unit=rm-public-monitors.timer reading=/mnt/d/ClaudeWork/rimmandrake/public_monitors/pushed.json max_age=15m`.

## Not filtered

The owner's order, 2026-12-18 ~4:30 PM PT: "DO NOT FILTER ANYTHING IN THESE WEB PAGES! Nobody is going to discover
them. NO FILTERING/CHANGES." Each page shows its source as it is. The one rule kept is the global rule that an
untracked project is named nowhere (such a line reads [withheld]).

The Desktop and Laptop read COULD NOT LOOK: no route from Archmagi reaches the work Macs.

## Archmagi's upload access (2026-12-18)

Archmagi uploads with its own key, `~/.ssh/id_ed25519_dreamhost` (comment `archmagi-public-monitors`), through the
`myrandus` alias in its `~/.ssh/config` (`User` set). The key was added to the server's `~/.ssh/authorized_keys` from
the Work Desktop on 2026-12-18 at 12:57 PST, beside the Desktop's and the Laptop's keys (the server kept a copy of the
old file as `authorized_keys.bak-20261218`). Read back: `ssh myrandus` from Archmagi logs in, and an `scp` of a test file
into `myrandus.com/` and back succeeded.
