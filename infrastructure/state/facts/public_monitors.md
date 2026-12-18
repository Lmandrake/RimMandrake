# Public monitor pages: addresses and how they are made

Order: the user's, 2026-12-18 (item RIMMANDRAKE_PUBLISH_FLEET_SOLO_CODE_MONITORS_TO_PUBLIC_WEB). Boundary page:
`design/specs/2026-12-18-public-monitors/boundary.md`. The inventory of pages is `src/RimMandrake/Utils/pages_index.py`
(`PUBLIC`).

## Addresses (public: anyone, no login)

| page | address | what it answers |
|---|---|---|
| index | https://www.myrandus.com/monitors/index.html | the list of the pages below and whether this pass made each |
| Fleet Now | https://www.myrandus.com/monitors/fleet.html | machines, sessions, games, model pools (no account names) |
| Solo Now | https://www.myrandus.com/monitors/solo.html | the newest HanSolo run on each machine: state, sessions, bars, walk |
| Code Status Now | https://www.myrandus.com/monitors/code.html | how much of the RimMandrake code is read clean (the CODEBASE_NOW census) |
| Mods Now | https://www.myrandus.com/monitors/mods.html | each mod's version, stage, status and bars met |
| Ops Now | https://www.myrandus.com/monitors/ops.html | open alarms, flags and readings of the ops watch (no per-account rows) |

## How they are made

- Program: `src/RimMandrake/Utils/public_monitors.py`, no model. Unit: `rm-public-monitors.{service,timer}` on Archmagi.
  The unit runs the program from Archmagi's `/home/mandrake/rm/dispatch` checkout, 2 min after each pass ends. Install: `python3 src/RimMandrake/Utils/ops_clocks.py
  install rm-public-monitors --apply --enable`.
- Local folder: `D:\ClaudeWork\rimmandrake\public_monitors\site\`. State: `last_push.json` (each pass's upload line)
  and `pushed.json` (written only when a read-back of the public `status.json` shows this pass's stamp).
- Upload: rsync of that folder only to the ssh alias `myrandus`, folder `myrandus.com/monitors/`. Nothing else on the
  site is touched.
- Cadence: every page is remade every 2 min and reloads itself every 2 min. A page older than 6 min reads STALE.
  Mods Now re-gathers its facts every 10 min. Code Status Now's source census is rebuilt daily at 6 AM.
- Standing check: the deadman promise `unit=rm-public-monitors.timer reading=/mnt/d/ClaudeWork/rimmandrake/public_monitors/pushed.json max_age=15m`.

## Left off the pages on purpose

- Accounts: account names, per-account quota, alarms and flags about one account, and the Codex plan.
- Projects: every project name other than RimMandrake and HanSolo.
- Text that people or agents wrote: HanSolo's progress and activity text, the owner's inbox and words, commit subjects.
- Spend and plumbing: token and spend figures, pids, session ids, commands, hostnames, ports and file paths.

The Desktop and Laptop read COULD NOT LOOK: no route from Archmagi reaches the work Macs.

## The upload's one missing step (2026-12-18)

Archmagi has its own key, `~/.ssh/id_ed25519_dreamhost`, and a `myrandus` alias without a user name. The server
does not know the key yet. The stored DreamHost passwords in Hestia's store (`dreamhost_ftp_account`, `dreamhost`)
are refused over SSH and FTP, so no agent can add the key itself. From a Mac whose `myrandus` alias works, this one
line adds the key and prints the SFTP user name:

    echo 'ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIPK3pGLkgUBHypYHd2VHCJrt2qCiaMDaGJd9LEr90h1S archmagi-public-monitors' | ssh myrandus 'mkdir -p ~/.ssh && chmod 700 ~/.ssh && cat >> ~/.ssh/authorized_keys' && ssh -G myrandus | grep '^user '

Then add `User <that name>` under `Host myrandus` in Archmagi's `~/.ssh/config`. The next pass of the timer uploads,
reads back and writes `pushed.json`; nothing else needs to change.
