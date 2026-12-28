# Guardian bring-up runbook (2026-10-25)

**Its name:** the machine is Guardian; its old name was SteveDesktop. The old name stays in what programs and people
type or open: the key `stevedesktop`, the ssh names, the folder `C:\SteveDesktop`, the shortcuts and the window titles.
Every tool takes `Guardian` or the old name in any letter case.

**Goal:** by Monday morning Guardian (Windows 10, Home or Pro) runs on its own for a week.
It must come back after reboots, Windows Update and power cuts, stay reachable and controllable
from Archmagi (192.168.86.221), and keep itself up to date (git pull, apt, winget, Claude Code).

**Plan this serves:** `design/RimMandrake/stevedesktop_bringup_plan_2026-10-24.md` (Phase 1 plus
the unattended part of Phase 2). Since 2026-11-24 (owner's order) Guardian also works open non-mod list tickets:
the working route is Guardian's own `detached_helper.py` in `~/rm/bench` (`ssh stevedesktop-wsl`, with `~/.local/bin` on
PATH). From Archmagi, `detached_helper.py launch --host Guardian --item <ID> --brief-file <f> --model <m> --budget-usd <n>`
drives that same route (`run_host.py`): it copies the brief to `~/rm/list_briefs/`, runs the host's own launch, and keeps a record
on Archmagi that names host, unit and item. `./pipe stop <unit>` on Archmagi runs the host's own `./pipe stop`. `list_dispatch.py`
places lane runs there when its own slots are full (`hosts` in `list_dispatch.json`: max_live 6, and only while the live account
there has more than 5% of the week left).
Its run clones are in `~/rmbig/runs/clones`, made from `~/rm/mirror.git`, never in the test lane's clones. The global git
`pushInsteadOf` on that machine sends a RimMandrake push through `github-rimmandrake-write`.
See the runs: `ssh stevedesktop-wsl 'cd ~/rm/bench; python3 src/RimMandrake/rimflow/detached_helper.py status'`.
The hourly clock `rm-clone-return` (`clone_return/`, installed by its `install.sh`) gives back the pool clone of a run
whose return step or finish step never ran, as Archmagi's copy does there.

**Its games:** Guardian runs four games with pictures (and two without, SteveH1 and SteveH2, below), **Steve1** (lock key `stevedesktop`), **Steve2** (lock key
`stevedesktop.b`), **Steve3** (lock key `stevedesktop.c`, since 2026-12-13) and **Steve4** (lock key
`stevedesktop.d`, since 2026-12-22). Name them so in every line you write;
the machine is Guardian. Every tool takes the names in any letter case (`--host Steve2`), and the old keys
still work. On Guardian itself, the letter `a` is Steve1, `b` is Steve2, `c` is Steve3 and `d` is Steve4. The map: `src/RimMandrake/rimflow/game_names.py`.

**Files here:**

| File | Runs on | What it does |
|---|---|---|
| `bootstrap.ps1` | Guardian, once, elevated | Everything on Windows that can be scripted. Logs `C:\SteveDesktop\bootstrap.log`, state `C:\SteveDesktop\status.json` |
| `bootstrap_wsl.sh` | Guardian WSL, as root (called by bootstrap.ps1) | apt, git, gh, node, Claude Code, keys, runner clone, systemd, Tailscale, self-upgrade timer |
| `serve_bootstrap.sh` / `serve_bootstrap.py` | Archmagi | Serves the bootstrap on the LAN, and receives its reports into `D:\ClaudeWork\stevedesktop\serve\reports\` |
| `verify_from_archmagi.sh` | Archmagi WSL | One line per door and health check |

Legend: **YOU** = the owner at Guardian's keyboard. **AGENT** = an agent on Archmagi, remotely.
Times are hands-on minutes; waits are listed separately.

---

## How the script gets onto Guardian (ranked)

1. **Archmagi serves it over HTTP on the LAN (chosen).** One typed line, no media. MEASURED
   2026-10-25 on Archmagi: Windows python serves `/b`, `/archmagi.pub` and `POST /report` on
   192.168.86.221:8767 (`serve_bootstrap.sh --test`). Archmagi's LAN profile is Private, and the
   firewall already has an inbound Allow rule for the Store python3.13.exe on Private and Public.
   A request from another LAN machine is UNMEASURED until step 1. It needs Archmagi awake with
   the server running (AGENT step A0).
2. **USB stick.** AGENT runs `serve_bootstrap.sh --stage` and copies `D:\ClaudeWork\stevedesktop\serve`
   to a stick. On Guardian: Win+R, then
   `powershell -ep bypass -f E:\serve\bootstrap.ps1` (use the stick's drive letter). The
   script stages from the stick rather than the network. Its reports then do not reach Archmagi, so
   read the IP off the screen.
3. **Google Drive for desktop**, if Guardian has it: the same as USB from `G:\My Drive\...`.
   UNMEASURED whether it is installed there.
4. GitHub raw: no. The repo is private and that would need a token on the machine.

---

## Recommended doors (and why)

| # | Door | Needs a Windows logon? | Survives an IP change? | Why it is here |
|---|---|---|---|---|
| 1 | **LAN SSH** into Windows OpenSSH (`ssh <user>@<LAN IP>`) | no (a service) | no (the DHCP reservation covers it) | No third party involved. The first door to open (step 1) |
| 2 | **Tailscale, Windows client** to the same sshd (`ssh <user>@stevedesktop`) | no (`--unattended` service) | **yes** | Works from the phone and off the LAN. The main door for the week |
| 3 | **Tailscale SSH into WSL** (node `stevedesktop-wsl`, like Archmagi's `archmagi-wsl`) | yes (autologon + WSL Keepalive) | yes | Does not depend on Windows sshd. Through `powershell.exe` interop it can repair Windows if door 1/2 breaks |
| 4 | **WSL via Windows SSH** (`ssh <win> "wsl -d Ubuntu -- ..."`) | no (it starts WSL) | as door 1/2 | Reaches WSL even when WSL's own Tailscale is down |
| GUI | **Chrome Remote Desktop** | no (a SYSTEM service; shows the sign-in screen) | yes (relayed by Google) | For dialogs nobody can script: UAC, Steam, BIOS-less recovery, Windows "Restart now" prompts |
| GUI-2 | RDP, **Pro only** (LAN and Tailscale only) | no | via Tailscale | Fallback. It takes over and locks the console session, which can upset a running game |

**Tailscale vs plain LAN SSH:** use both. Plain LAN SSH has no outside dependency and is the
fastest to open. But it breaks if the IP changes, and it is unreachable from the phone. Tailscale
fixes both and costs two logins plus one console setting (steps 3, 4, 6). Tailscale SSH (door 3)
runs only on Linux, so the Windows node uses ordinary OpenSSH over the tailnet.

**Why Chrome Remote Desktop, not RustDesk or RDP:** CRD shares the console session the game
runs in (RDP replaces it). It runs as a service that works at the sign-in screen. Google updates
it and relays it, so it opens no inbound port, and it works from Archmagi's browser and the phone
app. RustDesk is not in the winget catalogue (checked 2026-10-25: only GitHub release 1.5.0).
Its updates are manual, and without a self-hosted relay it depends on public relays. RDP does not
exist on Home.

---

## AGENT step A0: before he walks over (Archmagi, 1 min)

```bash
/home/mandrake/rm/bench/infrastructure/stevedesktop/serve_bootstrap.sh
```
You should see: `serving: http://192.168.86.221:8767/b http=200`. The server exits by itself
after 4 hours (`--stop` ends it sooner). Keep Archmagi awake until step 6 is done.

---

## YOU: at Guardian (12 steps, about 45 min hands-on, about 90 min elapsed)

Log in to Windows with the account you normally use there. It must be an administrator.

### Step 1: open the SSH door (2 min hands-on, 3-6 min wait)
1. Press **Win+R**, type `powershell`, press Enter.
2. Type exactly this and press Enter:
   ```
   irm http://192.168.86.221:8767/b | iex
   ```
3. Click **Yes** on the User Account Control prompt. A second, blue admin window opens and does the work.

**You should see**, within about 6 minutes, a green box in the admin window:
`SSH READY - Archmagi can log in now`, with **IP**, **MAC**, user and edition. Leave the
window open: it carries on by itself (phase B, about 15 min). Tell the agent "step 1 done".
If you see a red `SSH NOT READY` box, read the FAIL line above it. The usual cause is Windows
Update being unreachable, which blocks the OpenSSH download. The script then tries winget. Carry on
with step 2 anyway; the agent fixes it over Chrome Remote Desktop later.

### Step 2: DHCP reservation (3 min, phone)
Google Home app → **Wi-Fi** → **Settings** (gear) → **Advanced networking** → **DHCP IP
reservations** → **+** → pick the device whose MAC matches the green box → keep the IP it
shows (the one in the green box) → **Save**.
**You should see** SteveDesktop listed with that fixed IP.
Checked 2026-10-25: no agent route exists. The router is a Nest Wifi Pro: its local API is a single
read-only endpoint, there are no Wi-Fi settings on home.google.com, there is no HA write integration and no
emulator. Details are in Custos `docs/INTEGRATIONS.md`, "Router: DHCP reservations cannot be automated".
Guardian is wired: Ethernet 3, MAC `D4:5D:64:B5:8D:D1`, reserved at **192.168.86.62** (owner, 2026-11-03).

### Step 3: Tailscale on Windows (2 min)
When phase B reaches Tailscale, a browser tab opens at `login.tailscale.com`. If none opens,
click the Tailscale tray icon → **Log in**. Sign in with **Google, lukas.mandrake@gmail.com**. That is the
tailnet Archmagi and your phone are on, **not** `lmandrake.github`. Click **Connect**.
**You should see** "Login successful". In the tray, Tailscale shows Connected as `stevedesktop`.

### Step 4: Tailscale console settings (3 min, any browser, including Archmagi's)
At https://login.tailscale.com/admin/machines:
1. On **stevedesktop**: the **...** menu → **Disable key expiry**. Repeat this for **stevedesktop-wsl** after step 6.
2. **Access controls** tab: if the `"ssh"` section says `"action": "check"`, change it to
   `"accept"` for `autogroup:member` → `autogroup:self`. Otherwise every agent SSH into
   `stevedesktop-wsl` stops at a browser re-auth. (Archmagi's own rule is UNMEASURED; the agent
   checks it with `verify_from_archmagi.sh`.)

**You should see** "Expiry disabled" next to the machine.

### Step 5: reboot through the BIOS (10 min)
When the admin window says `PHASE B DONE - a reboot is needed`, press **Enter**. As the
screen goes black, tap **Del** (or **F2**; the board name is in `status.json`, so ask the agent if
unsure) to enter BIOS setup. Set these three; their names vary by vendor:
- **Restore on AC Power Loss** / *AC Back* / *After Power Failure* → **Power On**
- **Wake on LAN** / *Power On by PCI-E* / *Resume by LAN* → **Enabled**
- **ErP** / *EuP* / *Deep Sleep* → **Disabled**. When enabled it cuts power to the NIC, which kills Wake-on-LAN.

Save and exit (usually **F10**). Log in to Windows.
If no yellow reboot box appears (WSL was already switched on), the window goes straight on to
step 6: do this BIOS part during the step 11 reboot instead.
**You should see** a blue admin window open by itself: the bootstrap resuming.
(Guardian on Wi-Fi rather than a cable: Wake-on-LAN will not work. The green box says
`wired: False`. AC power restore still works.)

### Step 6: let it finish WSL; log in the WSL Tailscale node (2 min, 10-25 min wait)
The resumed window installs Ubuntu and runs `bootstrap_wsl.sh` (apt, gh, node, Claude Code,
Tailscale). A second Tailscale login tab opens, for the node `stevedesktop-wsl`: sign in the same way
as step 3. Then disable its key expiry (step 4.1).
**You should see** `BOOTSTRAP COMPLETE - go to RUNBOOK step 7` in green. If it says
`DONE WITH FAILURES: ...` in yellow, carry on with steps 7-10 while the agent repairs them over
SSH. **Do not leave on Monday** until the agent reports those repaired and steps 11-12 have passed.
A failed WSL step keeps a resume task, so the next logon retries it.
If an Ubuntu window ever asks you to "Create a default Unix user account", type `mandrake`
and any password. The script normally creates that user itself (UNMEASURED on this Windows build).

### Step 7: automatic sign-in (2 min)
Win+R → `C:\SteveDesktop\tools\Autologon64.exe` → **Agree** → Username and Domain are
pre-filled → type the Windows password → **Enable**.
- For a Microsoft-account login, type the account email and its password, not the PIN.
- If you sign in with a PIN only and have forgotten the password, stop here and tell the agent:
  autologon cannot work without a password.

**You should see** "Autologon successfully configured. The autologon password is encrypted."
Why: after an update reboot, Windows must log in by itself, or Steam and WSL never start.

### Step 8: Chrome Remote Desktop (3 min)
In a browser on Guardian open https://remotedesktop.google.com/access, sign in with Google.
Under **Set up remote access**, click **Turn on** (the host is already installed). Name it
`SteveDesktop`, choose a PIN of 6 digits or more, and click **Start**. Keep the PIN yourself: agents
never need it.
**You should see** SteveDesktop listed as **Online**. Check it from Archmagi's browser at the
same address before you leave.

### Step 9: Claude Code login in WSL (3 min)
Start menu → **Ubuntu** → type `claude` → pick **Claude account with subscription** → copy
the URL it prints into the browser → **Authorize** → paste the code back → type `/exit`.
**You should see** the Claude prompt with your account name before you exit.
⚠ Do this in **one** window only, and before anything else uses Claude on Guardian. Never
`/login` in one window while other windows hold Remote Control (the claude-remote-control skill:
every machine-wide Remote Control drop on record was a `/login` in some window). This login is on
Guardian's own credentials and does not touch Archmagi's windows. Do **not** turn on Remote
Control on Guardian.

### Step 10: Steam (3 min)
Open Steam. If asked, sign in with the Guardian account and tick **Remember me**.
1. **Steam → Settings → Interface → Run Steam when my computer starts**: on.
2. Library → RimWorld → **DLC**: Royalty, Ideology, Biotech, Anomaly and Odyssey all show **Installed**.
   Tell the agent which are missing. The every-DLC rule needs all five.
3. Launch RimWorld once to the main menu and quit. This clears the first-run dialogs.
4. Leave Steam **online**, not in Offline Mode. Offline Mode needs a recent online login to
   start, and it blocks the updates that keep it in step with Archmagi.

**You should see** the RimWorld main menu, then Steam left in the tray.

### Step 11: reboot test (1 min hands-on, 5 min wait)
Tell the agent "reboot it". AGENT: `ssh <win> "Restart-Computer -Force"`, then
`verify_from_archmagi.sh`.
**You should see** Windows come back to the desktop **without anyone typing**, and Steam open.
The agent then gets PASS on every door.

### Step 12: power-cut and Wake-on-LAN test (3 min)
1. Shut Windows down cleanly first: Start → Power → **Shut down**. Wait until it is off. Only then
   switch off the PSU switch at the back (or pull the plug) for 10 s, and switch it back on. Never
   cut power while Windows runs: that risks the update store and the WSL disk just before the week.
   **You should see** the PC start by itself (step 5 BIOS), then sign in by itself.
2. AGENT: `ssh <win> "Stop-Computer -Force"`, wait 30 s, `verify_from_archmagi.sh --wake`.
   **You should see** the PC power on with nobody touching it (wired only).

---

## AGENT steps (remote, between and after his steps)

- **A1, after step 1.** Read `/mnt/d/ClaudeWork/stevedesktop/serve/reports/latest.json` (IP, MAC,
  user, edition, Steam DLC folders). Add `~/.ssh/config` hosts `stevedesktop-lan`
  (`HostName <ip>`, `User <user>`) and `stevedesktop` (the Tailscale name). Run `ssh stevedesktop-lan hostname`.
  Record the IP and MAC in Machinist `knowledge/remote-access-relayed.md`.
- **A2, after steps 5-6.** `ssh stevedesktop-lan "Get-Content C:\SteveDesktop\status.json"`. Fix
  every `ok: false` step over SSH; the script is idempotent:
  `ssh stevedesktop-lan "powershell -ep bypass -f C:\SteveDesktop\bootstrap.ps1"`. Phase A/B
  re-runs fast, and it will not reboot without someone pressing Enter (the window would hang, so
  prefer fixing single steps by hand). Report DLC folders against the five.
- **A3, deploy key and runner clone.** On Archmagi, with Archmagi's own gh login:
  ```bash
  ssh stevedesktop-lan "wsl -d Ubuntu -- cat /home/mandrake/.ssh/id_ed25519.pub" > /tmp/steve_wsl.pub
  gh repo deploy-key add /tmp/steve_wsl.pub --repo Lmandrake/RimMandrake --title stevedesktop-wsl-runner --allow-write
  ssh stevedesktop-lan "wsl -d Ubuntu -u root -- bash /mnt/c/SteveDesktop/bootstrap_wsl.sh clone"
  ```
  A deploy key reaches one repo only, and no GitHub password is typed on Guardian. `--allow-write` is
  there because the RUNNER publishes results. `gh auth login` on Guardian is not needed for Phase 1.
- **A4, after step 12.** `verify_from_archmagi.sh`: all PASS, with WARN only for self-upgrade stamps
  that have not run yet. Then trigger one self-upgrade to prove it:
  `ssh stevedesktop "wsl -d Ubuntu -u root -- systemctl start runner-selfupgrade.service"` and
  `ssh stevedesktop "Start-ScheduledTask -TaskName 'SteveDesktop SelfUpgrade'"`, and verify again.
- **A5, during the week.** Run `verify_from_archmagi.sh` daily. Reboot it on purpose when
  `reboot_pending` shows. Phase 2 harness work continues under its own items.

- **A6, switching Claude accounts** (owner rulings 2026-10-25: whole machine, close every Claude window,
  relaunch the Fleet). Built in `claude-remote-control` (`accounts/`, `scripts/claude_account*.py`);
  design and owner steps: `D:\Luke\dev\claude-remote-control\docs\2026-10-25-account-switching-design.md`
  sections 15-19. Guardian was migrated off the old `~/.claude-active` / `CLAUDE_CONFIG_DIR` layout:
  the live login is `~/.claude` + `~/.claude.json` (lukas), dormant logins sit in `~/.claude-accounts/<acct>/`.
  - **See:** `ssh stevedesktop-wsl claude-account status`, or `http://stevedesktop-wsl:8765/` on the tailnet.
  - **Switch:** `ssh -t stevedesktop-wsl claude-account-switch stevedesktop <lukas|steven|system>` (asks for the
    machine name), the page, or Archmagi's desktop folder `Claude accounts`. Closes every Claude window here,
    never the game.
  - **Add a login:** the page's *Log in* button, or `claude-account enroll <acct>` then
    `claude-account code <acct> --op <id>` (code at a hidden prompt, never in argv).
  - **Fleet** (delegated call): `C:\SteveDesktop\claude_fleet.ps1` opens "Claude Server (SteveDesktop)"
    (`claude remote-control`) and "Claude Runner (SteveDesktop)" in `~/rm/runner`. This supersedes step 9's
    "do not turn on Remote Control" now that the owner wants Guardian controllable from his phone.
  - **Fleet after a reboot:** the logon task `\Claude Fleet` runs it with `-Logon` (log `C:\SteveDesktop\fleet.log`).
    **After a WSL-only stop** (`wsl --export`, `--terminate`, `--shutdown`) no logon fires: `\Steve Seats Watch` (every 5 min,
    log `C:\SteveDesktop\seats_watch.log`, actions only) starts `\WSL Keepalive`, then `\Claude Fleet`. It stands aside for
    the first 5 min of a boot, a running Fleet, and a `wsl.exe` export, import or unregister.
    Each seat is a tmux session, `seat-server` in `~/seat-server` and `seat-runner` in `~/rm/runner`; a Windows
    Terminal tile only views it. From anywhere: `ssh stevedesktop-wsl tmux capture-pane -p -t seat-runner`, and
    `tmux send-keys` to answer it. The Server must never run in `~`: Claude does not save trust for a home directory,
    so it stops at a `[y/N]` prompt on every launch, alive and unconnected. `ops_watch` alarms
    (`steve.seats_absent_min` > 10, ledger item `OPS_STEVE_SEATS_RESTORE_*` and the Conductor log).
    Steve's test queue lives on Archmagi: `testq.py pause` from a bench clone, never from Steve's runner clone.
    Measured 2026-10-31, three `Restart-Computer` runs: both seats connected at 101 to 120 s from the command, the
    Runner answering a prompt at 107 to 125 s. A power cut is not measured: nothing here can cut Steve's power remotely.
    After power returns the path is the same only if the BIOS restores on AC, which is also unmeasured.
  - **Reinstall:** copy the repo to `~/src/claude-account` and run `bash accounts/install.sh stevedesktop`.
  - The `sjlewis` user's `~/.claude/.credentials.json` is a superseded copy of the lukas grant (the token has
    rotated since); do not use or copy it.

---

## Maintenance kit (installed 2026-10-25 over SSH, for the owner logging in)

Everything free, nothing signed in. Files: `kit/wt_settings.json` (Terminal settings) and `kit/status.ps1`, both copied to `C:\SteveDesktop\`.

| Item | How | Notes |
|---|---|---|
| Windows Terminal 1.25 | `winget install -e --id Microsoft.WindowsTerminal` | Win10 19045 supports it. Settings from `kit/wt_settings.json` (old file kept as `settings.json.bak-kit`): Cascadia Code 11, 32000 lines scrollback, copy-on-select, Ctrl+Shift+C/V. Win10 has no OS-level "default terminal" switch, so the desktop shortcuts are the way in |
| Terminal profiles | in `settings.json` | **Ubuntu (mandrake)** is the default, then Ubuntu (sjlewis), PowerShell 7, Windows PowerShell, cmd, **SSH Archmagi (WSL)** (`ssh mandrake@archmagi-wsl`, tested from Guardian, Tailscale SSH, no password), SSH SteveDesktop WSL |
| PowerShell 7.6 | `winget install -e --id Microsoft.PowerShell` | |
| VS Code + extensions | `winget install -e --id Microsoft.VisualStudioCode`; `code --install-extension` ms-vscode-remote.remote-wsl, remote-ssh, ms-vscode.powershell | per-user (sjlewis); no Settings Sync sign-in |
| GitHub CLI (Windows) | `winget install -e --id GitHub.cli` | not logged in |
| Sysinternals | winget `Microsoft.Sysinternals.ProcessExplorer`, `.ProcessMonitor`, `.TCPView` | |
| JetBrainsMono Nerd Font | winget `DEVCOM.JetBrainsMonoNerdFont` | installed; pick it per profile if wanted |
| Already present | Git for Windows, 7-Zip, Tailscale, Chrome Remote Desktop, WSL git/gh/tmux/htop/jq/curl/rsync/python3/node | verified, not reinstalled |
| WSL extras | `apt-get install ripgrep tree ncdu pipx fd-find bat` as root | |
| testq contract deps | `cd ~/rm/runner && python3 -m pip install --target ~/rm/pydeps -r src/RimMandrake/contracts/requirements.lock` (pydantic for `worker.py`'s `TestqResult` check; WSL python is PEP 668 managed; the daily self-upgrade reinstalls when the lock moves) | installed 2026-11-04 (2.13.5) |
| Windows python live-proof deps | `python.exe -m pip install --user numpy lxml` from the WSL (Pillow was already there; lxml 6.1.3 added 2026-11-23). Live proofs run under Windows python, because the bridge binds Windows loopback; the HugeThings mask module needs both | installed 2026-11-23 (numpy 2.5.5, Pillow 13.0.0) for user sjlewis |
| Desktop shortcuts (all users) | `Terminal - Ubuntu`, `Terminal - SteveDesktop status` (runs `status.ps1`: uptime, disks, IPs, services, Steam, Tailscale, WSL), `Terminal - Archmagi (SSH)` | `kit/shortcuts.ps1`; recreated 2026-11-03 after Defender removed them |
| Desktop: `Claude - SteveDesktop test centre` | all-users desktop; `kit/shortcuts.ps1` | Terminal -> WSL -> `claude_session.sh centre`: `~/rm/runner`, bounded claude, `--name`, `--remote-control "SteveDesktop-Owner"`, opening prompt (read this RUNBOOK + the orchestration design) |
| Desktop: `Claude - Lodestar` | same script | `claude_session.sh lodestar`: `~/dev/Lodestar`, remote-control `SteveDesktop-Lodestar`, for machine-maintenance work |
| Archmagi desktop: `Claude on SteveDesktop` | `kit/archmagi_shortcut.ps1` (Archmagi's OneDrive Desktop) | Terminal -> ssh `mandrake@stevedesktop-wsl` -> `tmux new-session -A -s claude-centre` running the test-centre session (survives closing the window; re-attaches) |

**Trap learned:** `winget install` of MSI and MSIX packages (PowerShell, Terminal) fails over SSH with
`0x80070520 logon session does not exist`. Run it as a scheduled task with an Interactive principal for the
logged-on user (`Register-ScheduledTask ... -LogonType Interactive`, then `Start-ScheduledTask`); EXE/zip
packages (VS Code, gh, Sysinternals) install fine straight over SSH. `winget source update` reports
"Failed ... winget" but installs still work.

`verify_from_archmagi.sh` has a `kit_*` check for all of the above.

**Push access (owner card 2026-10-25: "Push to RimMandrake only"):** the runner's `origin` pushurl is the ssh alias `github-rimmandrake-write` (`~/.ssh/deploy_rimmandrake_write`, passphrase-less, write deploy key on RimMandrake only; the fetch key stays read-only); identity is the public-repo noreply. `verify_from_archmagi.sh` check `push_dryrun`.

---
- **Identify Guardian by MAC or a bootstrap report, never by NetBIOS name.** It once answered NetBIOS as `SLEWI147465` before its computer name read `STEVEDESKTOP`. It is 192.168.86.62 (wired, MAC D4:5D:64:B5:8D:D1, step 2); the ssh hosts `stevedesktop` (Windows) and `stevedesktop-wsl` are the one home of its address; Tailscale `stevedesktop` 100.118.241.96, `stevedesktop-wsl` 100.115.10.14.
- **SSH to Guardian lands in cmd.exe/PowerShell, not bash.** cmd mangles quotes, `$`, `|` and `;` in an inline `powershell -Command`: send scripts as `-EncodedCommand` (UTF-16LE base64), as `sps.sh` does; over cmd's 8191-char line cap it dies with exit 2 and empty output, which is why `sps.sh` scps long scripts and runs `-File`. A bash snippet in `wsl.exe -- bash -c "..."` inside a PowerShell double-quoted string loses every `$var`: send it base64 and `base64 -d | bash`. Processes started from OpenSSH run in session 0 with no desktop (a Unity game started there never shows). `ssh stevedesktop true` exits nonzero when the machine is up (it lands in PowerShell), so a wait loop on it never fires: use `ssh stevedesktop hostname`. One GitHub deploy key per repo: give each clone its own key via `core.sshCommand -i ... -o IdentitiesOnly=yes`, keeping the canonical origin URL.
- **Scripting Windows on Guardian over ssh has three more traps.** `scp` can hang past 120 s and a PowerShell `-Command` reading `$input` from ssh stdin writes nothing: put a script there with `ssh 'powershell -EncodedCommand <b64>'` doing `[IO.File]::WriteAllBytes` from base64, and run long jobs as a SYSTEM scheduled task (`Start-Process` from ssh dies with the session). `Get-ChildItem -Recurse` under `C:\Users` loops through `Application Data` junctions: walk with .NET and skip `ReparsePoint`. In PowerShell 5, `ConvertFrom-Json` on a file holding an array, piped to `ForEach-Object`, hands over the whole array as one object: use `-Raw` and `foreach($x in @($a))`. `Get-WinEvent -FilterHashtable` reads a UTC DateTime's digits as local time, so on a west-of-Greenwich machine a recent UTC StartTime asks for the future and returns 'no events' with no error: pass local time and print a probe count beside any empty event section.
- **Guardian gets no Lodestar, Dispatch or MandrakeWorkflows update by itself:** it has no sweep. Each of those clones has `origin` on its `-dev` repo (`git@github.com:Lmandrake/<repo>-dev.git`, the remote in Lodestar `sync/registry.md`), and its read-only deploy key reads that repo. The repos with the bare names are one-commit public release exports. They hold no GPT door (`providers/chatgpt/bin/gpt_door.py`), and a clone that tracks one cannot fast-forward. To deliver a rule change, run `git -C ~/dev/<repo> pull --ff-only` on Guardian.

## What work Guardian takes: the host work switch

- One switch can say that Guardian's Claude work is pipeline improvements only: `src/RimMandrake/rimflow/host_work_switch.json`.
  With no switch set, Guardian takes the same work as Archmagi, as far as its hardware and config allow. While
  the switch is set, a scripted in-game test job (no model call) of a live mod still runs on Steve1 and Steve2 (owner, by card 2026-11-25
  11:02 PM PST: "(1) as well as pipeline updates/upgrades.").
  - Show it with `python3 src/RimMandrake/rimflow/host_work_switch.py show`.
  - Set it with `... set Guardian --said "<his words>" --publish`.
  - Lift it with `... lift Guardian --said "<his words>" --publish`. The Conductor window can also lift it, with
    `--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "..."`.
- A live mod is a mod that `./pipe show` reads ON and that is in the pipeline's advancing list, and not on the owner's hold.
  `pipeline_admit.live_mod` is the one reader.
- While the switch is set, these refuse work:
  - Claude work that builds or fixes a mod: mod bundles and the list launcher's host room, a `game:` home included.
  - A test job of a mod that is not live (held, OFF, not in the pipeline, or a state that could not be read): testq
    submit, the idle filler and the fault-window rerun. A job of a live mod passes, whatever its purpose (commission,
    fix, guard, stage-6 checks).
  - Each refusal names its repair: the Archmagi lane, or `--proofs`.
  - The steward reads the switch as SWITCHED only when every mod of the filler's list is refused. SWITCHED is settled
    and never a fault.
- The switch has no expiry. Do not stop the filler with `testq/fill.stop` to carry an order of the owner. That file
  aged into a fault, got an expiry and was removed on 2026-11-25.

## Test centre: running a modcheck there (proved 2026-10-25)

**The game is ours (owner, 2026-10-25, verbatim):** "Steve no longer plays Rimworld, so you never
have to worry about 'disrupting his modlist' or 'harming his save games.' No such concerns, this
game is ours to play with." The runner owns RimWorld's ModsConfig, Prefs and Saves on this
machine; nothing here protects another player's state.

**A crashed load resets the list.** `Prefs.template.xml` keeps `resetModsConfigOnCrash` True, so RimWorld writes Core+DLC
over ModsConfig. The worker runs `modset_builder.py --repair-reset` before each job and after each attempt that is not
DONE: with a swap on record, the before-copy goes back and the job's result note says `REPAIRED`. A note reading
`REFUSING --repair-reset` means the before-copy is gone or changed, and that one still needs a hand restore.

First remote run GREEN: `JawaIonWeapons --chains def_wiring`, driven from Archmagi
(STEVEDESKTOP_MODCHECK_PROVE_FIRST_REMOTE_RUN). First measured run, 2026-10-25 23:28Z:
`--sync FlowWorks` then `--chains flow_doors,canal_spikes`, 9/9 PASS; sync 39 s, cold load 54 s
(MINIMAL list, 26 mods), run 34 s. The pieces, all in this folder:

- `testcentre_env.sh`: sourced from line 2 of `~/.bashrc` in the WSL. Points game_paths at
  `D:\SteamLibrary` and at the game's normal userdata folder (`sjlewis`'s LocalLow).
- `rw_game.sh status|up [--wait]|down|init`: `up` starts Steam if it is not running (`-silent`),
  then the game, in session 1 (the desktop), with no special arguments. `init` renews the test
  companion profile and sets Prefs runInBackground.
- `sync_test_mods.py [--apply]`: from Archmagi, copies the MINIMAL list's Workshop mods and the
  JawaBench companion. Copying, not subscribing, because a Workshop subscription needs the Steam UI.
  The companion is this clone's own build (`python3 src/RimMandrake/bridgetools/build.py --gm` first),
  sent only when FRESH, into the worker inbox `/mnt/d/RimTest/testq/companion/`. Each testq job's
  deploy phase compares the game's companion with the job's sources (the source hash build.py embeds,
  `bridgetools/companion_identity.py`). A FRESH copy in the inbox is installed with the game down.
  With no FRESH copy, the job ends INVALID/DEPLOY and the note names the DLL, so rows never run on a
  stale companion. Nobody does this by hand any more: `src/RimMandrake/Utils/testq/companion_stage.py run`,
  in testq-tick.service before `tick` and `fill`, builds in the dispatch clone and stages at every change
  to the companion's sources; its reading is `QHOME/companion_stage.json`, and the filler holds while it
  is not `staged`. `companion_stage.py status` gives the live answer.
- `remote_modcheck.sh [--sync] [--deploy M1,M2] [--no-run] <Mod> [modcheck args]`: from Archmagi.
  **The one command for code updates is `--sync`:** the runner pulls origin/main, plans a deploy of
  `<Mod>` and every `--deploy` mod, and only if anything drifted stops the game and applies it.
  Then init, `up --wait`, the run, and the sheet is copied back. Prints `PHASE sync|load|run N s`.
- `sps.sh`: PowerShell over Windows OpenSSH. Short scripts go as `-EncodedCommand`. Scripts over
  8000 encoded characters (cmd.exe caps a command line at 8191) are copied over scp and run with
  `-File`; the script deletes itself.
- `kit/automation.ps1`: the idempotent "nobody at the keyboard" fixes, run elevated over SSH
  (see the audit below).

**A game no job uses is stopped; a job composes its list first (since 2026-11-25).** The testq tick sends a game's own
`rw_game.sh down` after 30 min with no running or pending job (`src/RimMandrake/Utils/testq/idle_stop.py`; `down` refuses
while a holder drives the game), and the next job's load starts it again. Before each modcheck job the worker runs
`modcheck compose <Mod>`, so the game starts on the job's list instead of restarting after a stale load.

**Steve2 takes lane jobs beside Steve1 (since 2026-11-23).** The testq tick drives Steve2 while
`D:\ClaudeWork\rimmandrake\testq\steve2.on` exists and `steve2.stop` does not (create `steve2.stop` to stop new jobs on
Steve2; its running job still finishes). On RimWorld 1.7 both games write sjlewis's one `Logs` folder, and a second
game's start truncates the first game's live log (measured 2026-12-04,
`design/specs/2026-12-03-rimworld-1-7-move/probes/jbt17/README.md`). So `Logs` is a junction: each start points it at
the starting game's own folder (`...\RimWorld by Ludeon Studios\Logs.a` for Steve1, `instances\b\Logs` for Steve2)
until its log opens, then back at `Logs.a` (`src/RimMandrake/Utils/log_route.py status`;
`design/specs/2026-12-04-one-log-per-game/boundary.md`). Read Steve1's log in `Logs.a`, never through the junction.
Steve2 has its own install (`D:\ClaudeWork\rimmandrake\instances\b\game`, from
`game_instance.py install b`), its own runner clone `~/rm/runner_b` and its own worker home `/mnt/d/RimTest/testq.b`; it
reads its staged companion from Steve1's inbox. The machine's pause (`paused.json`) and fault windows cover both games;
Steve2's own red canary pauses Steve2 only (`testq.py resume --lane stevedesktop.b`). Reading: `steve_games.json` (each
tick; `free_beside_work` names a game that sits idle while a ready job waits), `steve_both_busy.json` (written
only while both games run a job) and `steve_no_free_game_beside_work.json` (written by each tick with no free game
beside a waiting job: its age is the item's live promise; a dry queue, `fill.stop` or a pause does not age it). Page:
`design/specs/2026-11-23-steve-two-games-lane/boundary.md`. `sync_test_mods.py` (Workshop mods) writes Steve1's folders
only: run `game_instance.py install b --refresh` in `~/rm/runner_b` after a third-party mod update.

**Steve3 takes lane jobs the same way (since 2026-12-13).** Its switch is `testq\steve3.on` (and `steve3.stop`), its
install `D:\ClaudeWork\rimmandrake\instances\c\game` (`game_instance.py prepare c`), its runner clone `~/rmbig/runner_c`,
its worker home `/mnt/d/RimTest/testq.c`, its bridge port 5176, its log `instances\c\Logs`. After a third-party mod update run `game_instance.py install c --refresh` in
`~/rmbig/runner_c` too.

**Steve4 takes lane jobs the same way (since 2026-12-22).** Its switch is `testq\steve4.on` (and `steve4.stop`), its
install `D:\ClaudeWork\rimmandrake\instances\d\game` (`game_instance.py prepare d`), its runner clone `~/rmbig/runner_d`,
its worker home `/mnt/d/RimTest/testq.d`, its bridge port 5177, its log `instances\d\Logs`. The readings that gave it
room: `design/RimMandrake/stevedesktop_fourth_game_2026-12-14.md`. After a third-party mod update run
`game_instance.py install d --refresh` in `~/rmbig/runner_d` too.

**SteveH1 and SteveH2 draw no pictures (since 2026-12-23).** They are RimWorld 1.7 started with the engine's own switch
`-Headless`: no window, no graphics device, no sound; the game, its saves, its log and its bridge work. Installs
`instances\h\game` and `instances\i\game` (`game_instance.py prepare SteveH1`, about 8 minutes of the hard disk), ports 5181 and
5182, logs `instances\h\Logs` and `instances\i\Logs`. They take no lane job and no plain `--any` claim (`wait --any --list headless` offers them): a run names them
(`game_lock.py claim SteveH1 --for "..."`, then `RM_GAME_INSTANCE=h rw_game.sh up --wait`). `game_names.HEADLESS` holds
them, apart from `GAMES`. The companion must be a build of 2026-12-23 or later, which gives a screen size to the game
(without it FlowWorks floods the log) and paces an idle game: `bridgetools/build.py --gm --apply --instance SteveH1`.
Page: `design/specs/2026-12-23-more-test-games/boundary.md`; readings: `README.md` beside it.

**The next game is one line of `game_names.GAMES`.** Every reader takes the games, the lane's switch file, runner clone,
worker home and log from that list (`src/RimMandrake/rimflow/selftest_one_game_list.py` checks each reader). What the list
cannot do is the setup on Guardian: `game_instance.py prepare <letter>` in a clone that has the line, the runner clone, the
unit of `family_clean/` (`install.sh`), and last `testq\steve<n>.on`. HanSolo's frozen toolbox snapshots
(`~/hansolo_tools/rm-*`) hold their own copy of the list. The install copy reads and writes `D:`, the disk the other
games load from: measure a running game's load before you copy at normal disk priority.

**A game that grows past 16 GB is reported, and ended only when nobody holds it (since 2026-12-22).** The testq tick asks
`game_instance.py sizes --over 16 --stop-free` every 5 minutes and writes `testq\steve_game_sizes.json`; a held game over the
size raises the alarm `OPS_STEVE_GAME_SWOLLEN_RESTART`, and its holder restarts it between two jobs. Page:
`design/specs/2026-11-25-steve-idle-game-stop/boundary.md`.

Switch lists with `modlist_swap.py --minimal|--restore --apply` on the runner (game down).
The runner is not a seat, so record the printed `rimflow verify` line from a seat clone.
- **WSL interop reached over Tailscale SSH starts Windows processes in session 1, the logged-in desktop,** so the game is launched from there (`rw_game.sh`). That SSH session has no Windows dirs on PATH: call `powershell.exe`/`taskkill.exe` by full `/mnt/c` path or source `testcentre_env.sh`.
- **Recovering a dead test colony means re-queuing its work in the same step.** After all pawns die, a Guardian lane sat unnoticed for hours and its four FlowWorks tests were not re-run for 10-15 h. A canary RED 'no live colonist' means the long-running colony died on a still-Playing map and `runner.py` will not start a new quicktest: run `rw_game.sh down` on the runner first, then `testq.py resume`; resuming without stopping the game reloads the same dead colony and re-pauses.
- **A composed ModsConfig may name only mods whose folder is on THAT host.** RimWorld drops a folderless id silently and the runner's exact load check then calls the run `stale_load` (`compose_test_list` once added `ray1203.simplecamerasetting` unconditionally and Guardian lacked it). Probe the host (`zoom_guard.zoom_installed`) before naming a donor.
- **A deploy closure that adds a tier member must also add that member's own hard `modDependencies`.** RimWorld still loads a mod whose dependency folder is absent, so defs referencing the missing mod's types fail to load and the launch gate refuses every job on the kept game (UtinniPatches without WeatherSuite).
- **Guardian holds only 100 mods, 56 of them on the 316-mod full list,** so an exact-tier job there can never approach the full list: a tier that resolves on Archmagi at 61 mods resolves there at 23 with 33 missing. Read `resolve_tier` on Steve before planning a tier bisect.
- **A test-site save missing on a machine makes `rimworld/load_game` do nothing and `proof_all` poll its 420 s budget with no error.** The testq tick copies every save that `test_site_saves.json` registers to Guardian when the registry changes (`testq.site_stage_step`, reading `D:\ClaudeWork\rimmandrake\testq\site_saves_stage.json`; by hand: `sync_test_mods.py --sites --apply`). A site save that is not registered is not copied.
- **On a two-RimWorld machine, `-screen-fullscreen 0` does not hold unless the instance's `Prefs.xml` has `screenWidth` and `screenHeight`** (B ran fullscreen at 3840x1600 without them). PowerShell `Set-Content` wrote no file in that instance folder and raised no error: use `[IO.File]::WriteAllText` and confirm the file exists. A working bridge is no proof of Steam on Guardian, since the bridge has a local copy in Mods: count SteamWorkshop sources from `rimworld/list_mods`.

## Full-automation audit (2026-10-25)

Owner, 2026-10-25, verbatim: "everything on SteveDesktop must be fully automated. I won't have
physical access to it, so you need to be able to do anything needed for testing."

| Area | State (measured over SSH) | Action |
|---|---|---|
| Remote admin | Windows OpenSSH sessions are elevated (admin); UAC left as shipped | none needed |
| Sign-in | Autologon (`sjlewis`) | none needed |
| Game launch | needs the desktop session: WSL interop lands in session 1; OpenSSH is session 0 | `rw_game.sh` launches through WSL interop |
| Steam | AutoLoginUser + RememberPassword; Run key `steam.exe -silent` | `rw_game.sh up` starts it if absent |
| Code update + deploy | was manual on the runner | `remote_modcheck.sh --sync` |
| Crash dialogs | WER UI would block on a crash | `DontShowUI=1` (machine + user), `automation.ps1` |
| Screensaver | Ribbons after 60 min | off (registry + applied live) |
| Post-update "finish setting up" screen | possible after a feature update | `ScoobeSystemSettingEnabled=0`, suggestion content off |
| Driver updates | could swap the GPU driver | `ExcludeWUDriversInQualityUpdate=1` |
| Sleep / hibernate | standby on AC never | standby + hibernate never on AC, hibernate off |
| Windows Update reboot | AUOptions=4, no auto reboot while signed in, active hours 7-1 | none needed |
| WSL alive | `\WSL Keepalive` at logon; `\Steve Seats Watch` every 5 min returns it, and both seats, after a WSL-only stop | none needed |

**Still needs a human (no remote route):** a Steam Guard code or re-login after a password change
or token expiry (Steam UI plus the account's phone); anything before Windows starts (BIOS,
BitLocker recovery, disk check), because every door runs inside Windows; the browser half of a
Claude `/login` (phone). An RDP connection would take the console session that the game needs;
`tscon <id> /dest:console` should hand it back (not measured), so use CRD, not RDP.
- **Read 'UNREACHABLE' or 'no route' on Guardian by pinging the Windows node `stevedesktop` first.** Windows up with WSL down means WSL stopped (`wsl --export`/`--terminate`/`--shutdown` take down the distro and the lane's ssh door, `100.115.10.14`, the WSL Tailscale node; the Keepalive sleep dies with it): `\Steve Seats Watch` returns keepalive, door and both seats within about 6 min, or `Start-ScheduledTask 'WSL Keepalive'` does it at once. An offline Steve is not evidence of drive failure either: it may be a deliberate reboot, so read the Windows event log (1074, 41, 6008) and the controller's journal before theorising.

## Claude support kit (WSL, 2026-10-25)

- `~/dev`: Lodestar, Machinist, Dispatch, claude-remote-control, MandrakeWorkflows,
  MandrakeVisualize. Each clone uses its own **read-only deploy key** `~/.ssh/deploy_<repo>`
  (set as the clone's `core.sshCommand`; added from Archmagi with
  `gh repo deploy-key add ... --title stevedesktop-wsl-readonly`). They pull, they cannot push.
  `gh` stays logged out: no personal token on this machine. Household and private repos are not cloned.
- `~/.claude/CLAUDE.md` is rendered by `~/dev/Lodestar/bin/claudeconf.py render` from machine key
  `stevedesktop` (Lodestar `machines.md` row and `claude/global/machines/stevedesktop.md`);
  `claudeconf.py skills --apply` links the skills whose repos are present.
- Git identity: `sh ~/dev/Machinist/tools/install-git-identity.sh`.
- Claude logins belong to the claude-remote-control account switcher; never edit them by hand.
- **A full WSL disk on Guardian (ENOSPC on the volume holding `/tmp/claude-1001`) silently stops every Claude Bash call and subagent there; nothing runs, not even `df`.** When agents on that machine seem dead, check `df -h / /tmp` first.
- **A live process is not a live seat.** Steve's Server ran alive at a `[y/N]` trust prompt, unconnected, and `pgrep` also matched a leftover tmux client: test the seat's own screen (`tmux capture-pane`). `testq pause` must run where the queue lives (Archmagi); run on Steve it paused a phantom queue and reported success.

## Mutation testing (agents, 2026-10-28; owner: "Authorized get those new tests running now at the same time.")

Agents run mutmut on idle CPU here; nothing for you to click. Its own clone `~/mutation/RimMandrake` and pinned
venv `~/mutation/venv` (`infrastructure/stevedesktop/mutation_requirements.txt`); never `~/rm/runner`. Workers are
`systemd-run --user` units in `mutation.slice` (Nice 19, idle I/O, CPU cap: 600% = 6 of 18 cores by default).
Setup: `bash infrastructure/stevedesktop/mutation/install_mutation.sh`. Driver:
`~/mutation/venv/bin/python ~/mutation/RimMandrake/src/RimMandrake/Utils/mutation/run_mutation.py
launch|status|collect|nightly` (docstring). Stop everything: `systemctl --user stop 'mutation-*'`.
The nightly timer is installed **disabled**; enable with
`systemctl --user enable --now mutation-nightly.timer` (02:30 local; it skips while a run is still going and
mutates only targets changed since their own last complete run). Results land in `~/mutation/results/<run>/`;
Archmagi copies them back with
`rsync -a stevedesktop-wsl:mutation/results/ /mnt/d/ClaudeWork/rimmandrake/mutation/steve/`.

## Before you leave Monday: checklist

- [ ] Step 1: green SSH READY box seen; the agent confirmed `lan_ssh PASS`
- [x] Step 2: DHCP reservation saved for Guardian's wired MAC `D4:5D:64:B5:8D:D1` → 192.168.86.62 (owner, phone app, 2026-11-03; agents cannot read it back)
- [ ] Step 3/6: Tailscale connected, both `stevedesktop` and `stevedesktop-wsl`
- [ ] Step 4: key expiry disabled on **both** nodes; SSH rule is `accept`
- [ ] Step 5: BIOS AC-restore = Power On, WoL on, ErP off
- [ ] Step 7: Autologon enabled
- [ ] Step 8: Chrome Remote Desktop shows SteveDesktop **Online**, and you opened it once from Archmagi
- [ ] Step 9: Claude Code logged in inside Ubuntu
- [ ] Step 10: Steam remembers you, starts at login (rw_game.sh also starts it); all five DLCs installed (or the missing ones named)
- [ ] Step 11: rebooted remotely, came back to the desktop alone
- [ ] Step 12: power-cut restart worked; the WoL wake worked (wired only)
- [ ] The agent's `verify_from_archmagi.sh` shows no FAIL
- [ ] The PC is on a cable rather than Wi-Fi if possible, the monitor can stay off, and nothing sits on the keyboard

---

## Survives the week

| Failure | Mitigation in place | Residual risk |
|---|---|---|
| **Windows Update reboot** | Updates still install (`AUOptions=4`, daily 03:00). On **Pro**, restart is held while a user is logged on (`NoAutoRebootWithLoggedOnUsers`, honoured only with `AUOptions=4`), active hours 07:00-01:00. When it does reboot: autologon + Steam at login + `\WSL Keepalive` bring everything back. sshd, Windows Tailscale and CRD are services and come up before logon. Agents reboot on purpose when `reboot_pending` shows | On **Home** Group Policy keys are not honoured, so a reboot can land mid-run; the recovery path is the same. A feature update can sit at a "Let's finish setting up" (OOBE-style) screen after its reboot: CRD reaches it |
| **Power cut** | BIOS restore-on-AC = Power On. Autologon. All services automatic. Hibernate and Fast Startup off | A BIOS that ignores the setting after a long outage; a router that comes up after the PC (sshd and Tailscale retry by themselves). Anything before Windows starts (boot repair, a disk check prompt, a BitLocker recovery-key screen) needs a person: CRD, SSH and Tailscale all run inside Windows |
| **IP change** | DHCP reservation (step 2). Tailscale doors do not use the LAN IP. A new IP shows in `tailscale status` and in a fresh report | Reservation lost on a router reset: Tailscale and CRD still work |
| **Tailscale key expiry** | Expiry disabled on both nodes (step 4) | Forgetting the WSL node (the checklist covers it); verify warns via `ts_expiry_*` |
| **Claude login expiry** | The native installer self-updates; OAuth refreshes itself. If `/login` is ever needed, an agent opens `claude` in tmux over SSH and you open the printed URL on your phone | Needs your phone for the browser half. The runner is token-free by design, so a dead login does not stop runs |
| **WSL not starting without a logon** | Autologon + `\WSL Keepalive` (a copy of Archmagi's logon task). Door 4 (`ssh <win> wsl ...`) starts WSL from an SSH session even with nobody logged on | If autologon fails (password changed), door 3 is down until someone logs in through CRD. Doors 1, 2 and 4 still work |
| **Disk full** | Storage Sense weekly. apt clean + autoremove weekly, journald capped at 200 MB, self-upgrade log rotates at 5 MB. `verify` FAILs below 20 GB free on C: | The WSL ext4.vhdx only grows; a runaway run log can still fill it; cleaning is manual over SSH |
| **Steam updates** | Steam stays online and updates RimWorld as Archmagi's does. Every run result carries the game version (plan Phase 3) | A game update mid-week can make the two machines differ until both update; a Steam re-login prompt (password change, Guard) needs CRD and your phone |
| **A self-upgrade breaks something** | Daily `git pull --ff-only` never forces. apt runs `--force-confold`. Everything logs (`/var/log/runner-selfupgrade.log`, `C:\SteveDesktop\selfupgrade.log`) | `winget upgrade --all` may restart Tailscale or CRD for a few seconds. A bad Claude Code release: rerun `claude update` or pin it over SSH |

| **No more security updates** | Bootstrap records `display_version` and `build` in the report. Agents keep the machine off untrusted inbound paths: SSH from LAN + Tailscale only, CRD dials out | Windows 10 left support on 2025-10-14. Consumer Extended Security Updates were published to run to 2026-10-13, which is before this week. So unless the machine is on a paid commercial ESU, Windows Update brings little or nothing now (Microsoft's published dates; not measured on this machine). That means fewer surprise reboots but no new patches. The machine must be on 22H2 (`display_version` 22H2, build 19045) for WSL to update |
- **A power-loss reboot can leave the runner clone `~/rm/runner` with empty git objects and zero-length tracked files,** so every testq job is REFUSED SYNC and the lane pauses. Fix: `find .git/objects -type f -empty -delete`, `git fetch`, fsck, restore dirty files path-wise (`git diff --name-only -z | xargs -0 git checkout --`; the house hook refuses `reset --hard` even over ssh), `git pull --ff-only`, then `testq.py resume`. Rerun `findings_fold.py run` before `flow.untriaged_findings` drops.

## ~/rm and ~/rmbig live on their own disks on the NVMe (2026-11-25; ~/rmbig 2026-12-12)

**Do not reconfigure Guardian's disks again** (the user's order of 2026-12-12). Read
`design/specs/2026-12-12-machine-disk-layout/study.md` first; the simple note of what is where is
`design/specs/2026-12-12-machine-disk-layout/steve_desktop_new_configuration_note.md`.

`~/rmbig` is the second fixed disk on the NVMe: `C:\WSL\rmssd\rmbig.vhdx`, 300 GiB, label `rmbig`, UUID
`a15751f7-5aa0-460f-af50-608afe31b1a0`, mounted by `rm-ssd-mount-big.service`. It holds the run clones of kinds `scratch`,
`helper` and `mod`, the kept check trees, the checks' temp folder and the seat temp folder. The old `~/rmbig` and
`~/rm-trees` folders on the hard disk are deleted (2026-12-13). Where the next lines say the hard disk, they describe the
state before 2026-12-12 unless they say otherwise.

The WSL volume (`D:\WSL\Ubuntu\ext4.vhdx`) is on the 14 TB SATA hard disk. `~/rm` (every clone, the pool, `store.git`,
`mirror.git`) is a separate ext4 disk on the NVMe `C:`: `C:\WSL\rmssd\rm.vhdx`, 80 GiB, fixed size (it cannot grow
into `C:`), label `rmssd`, UUID `3bfbfd35-f6eb-41fe-a94d-10faf48fa360`. Item
RIMMANDRAKE_MOVE_STEVEDESKTOP_CLONES_TO_SSD_LINUX_DRIVE_SITS_ON_HARD_DISK holds the before and after readings
(a 4.7 GB tree write: 121 s on the HDD, 24 s on the NVMe). Kit: `infrastructure/stevedesktop/rm_ssd/` (`install.sh`).

- **Rule: the clones stay on the NVMe disks (`~/rm`, `~/rmbig`).** The run-clone pool (`~/rmbig/runs/clones` since 2026-12-12;
  `~/rm/runs/clones` before), the seat and lane clones,
  `store.git` and (before 2026-12-12) the kept check trees (`~/rm/treecheck-kept`) stay on the NVMe disk, by the owner's order of
  2026-11-25 ("It is Uselessly Slow otherwise"). A shortage of room on this disk is solved on this disk (fewer kept
  check trees, a prune of `store.git`, slimmer clones), or goes to the Conductor. Nothing moves a clone to the hard
  disk (`/` or `D:`), and nothing mounts or binds a folder of the hard disk under `~/rm`. Check:
  `findmnt -T ~/rm/runs/clones` names the `rmssd` disk (UUID above), the same source as `findmnt -T ~/rm`. Item
  RIMMANDRAKE_RETURN_STEVEDESKTOP_POOL_TO_NVME_HE_MOVED_IT_THERE.
- **The run clones live on the second NVMe disk, `~/rmbig` (2026-12-12; first opened 2026-12-11).** `work_disk.py` decides
  by job kind; `RM_BIG_ROOT` (`/home/mandrake/rmbig`, its own fixed disk on `C:`) and `RM_BIG_KINDS=scratch,helper,mod` in
  `testcentre_env.sh` name the volume and the kinds. Every run clone, the kept check trees (`RM_TREECHECK_KEPT_ROOT`), the
  checks' temp files (`RM_CHECK_TMPDIR`) and a launched seat's temp folder (`SEAT_TMP_ROOT`) are there. `store.git`, the
  seat clones and the test lane's runners stay on `~/rm`. A publish makes its selection and style trees in RAM
  (`RM_PUBLISH_TREE_DIR=/dev/shm/rm-publish`). Only an empty `<clone>.lock` of each clone name stays under
  `~/rm/runs/clones`, whichever disk holds the clone (`detached_helper.clone_lock_path`); it is not a clone. Readings:
  `design/specs/2026-12-11-stevedesktop-two-disks/measurements.md` and the study above. Lines
  RIMMANDRAKE_STEVEDESKTOP_TWO_DISKS_MEASURE_THEN_PLACE and RIMMANDRAKE_RECONFIGURE_STEVEDESKTOP_DISKS_TO_STUDY_PICK_A.

- **Attach (Windows, needs administrator):** task `\RM SSD Attach` (sjlewis, highest, at logon and every 2 min) runs
  `rm_ssd_attach.ps1` through a `.vbs` with no window. It runs `wsl --mount --vhd C:\WSL\rmssd\rm.vhdx --bare` only
  while Ubuntu runs and no export, import, shutdown or terminate is under way. It never starts WSL. Log:
  `C:\SteveDesktop\rm_ssd_attach.log` (actions and failures only).
- **Mount (WSL):** `rm-ssd-mount.service` (root, enabled) waits for the UUID, asks Windows to run the task at once
  (`schtasks.exe /run`), and mounts it at `/home/mandrake/rm`. Measured after a `wsl --shutdown`: the disk was mounted
  11 s after systemd started.
- **The empty `/home/mandrake/rm` under the mount is immutable** (`chattr +i`). Anything that runs before the mount
  fails there and never writes the hard disk. Seat Fleet tiles that start before the mount fail, and `\Steve Seats
  Watch` starts them again on its next beat.
- **Check:** `rm-ssd-check.timer` (systemd --user, every 10 min) runs `~/.local/bin/rm_ssd_check.py`. It writes
  `~/.local/state/rm-ssd/last.json` (ON_NVME, NOT_MOUNTED, WRONG_DISK, BIG_NOT_MOUNTED, BIG_WRONG_DISK, NOT_NVME or
  COULD_NOT_LOOK) every run. It reads `~/rm` and `~/rmbig`, and the NVMe bus of `C:` that holds both disk files. It writes
  `reading.json` only on ON_NVME, so the live promise on the item goes stale as soon as `~/rm` or `~/rmbig` leaves its
  disk. After a change to the script, rerun `rm_ssd/install.sh` (it copies the script to `~/.local/bin`).
- **Mount of `~/rmbig`:** `rm-ssd-mount-big.service` (root, enabled; `/usr/local/sbin/rm-ssd-mount-big.sh`) waits for the label
  `rmbig`, asks the task to attach the disk if it is absent, and mounts it at `/home/mandrake/rmbig` (`noatime`). The empty
  mount point is immutable (`chattr +i`), so work started before the mount fails and never writes the hard disk.
- **Space:** the disk is 79 GB. About 28 GB is fixed: `bench` 5.8, `store.git` 11, `runner` 5.6, `runner_b` 5.2
  (2026-11-25). `runner`, `runner_b`, `mirror.git` and every pool clone borrow `store.git`'s objects
  (`objects/info/alternates`; `store.git` never prunes, `scratch_clone.py` STORE config). So never delete or re-seed
  `store.git` here without first `git repack -a -d` in each borrower. The kept check trees are in
  `RM_TREECHECK_KEPT_ROOT` (`~/rmbig/treecheck-kept`; `~/rm/treecheck-kept` before 2026-12-12), 8.2 GB each on 2026-12-28:
  `rm-treecheck-text` (every `./publish` uses it while the door budget is on, code included, and none waits for a slot:
  `publish.py door_checks`), `rm-treecheck-kept-<n>` (the wide slots, `RM_TREECHECK_SLOTS=2` in `testcentre_env.sh`;
  used when the budget is off) and `rm-treecheck-refresh` (the door-reads refresh). None of them is a fault.
  A detached run gets the machine's settings from its launcher (`detached_helper.py MACHINE_ENV`),
  because its Bash tool's shell snapshot carries `PATH` only. Repack `store.git` with `git -C ~/rm/store.git repack -a -d --keep-unreachable` (it keeps
  every object a borrower may need). A helper's pool clone is slim, about 1.5 GB, with no media
  files, unless it is a mod run (`detached_helper.clone_full`). `testcentre_env.sh` sets `RM_POOL_FLOOR_GB=12` for the
  pool, because the global floor (210 GB) is larger than this whole disk; its danger is written beside it.
- **Room check:** `rm-pool-room.timer` (systemd --user, hourly) runs the runner's
  `~/rm/runner/infrastructure/stevedesktop/rm_ssd/rm_pool_room.py`. It writes
  `~/.local/state/rm-ssd/pool_room.json` (ROOM, SHORT or COULD_NOT_LOOK: free space, floor, each clone's size, how many
  more clones the pool admits) every run, and `pool_room_ok.json` only on ROOM: 10 runs fit. It sizes a new clone by
  the smallest slim clone there, else by a slim checkout of `store.git`'s HEAD; a parked full warm spare never sizes it.
  It reads the pool where the machine puts its run clones (`work_disk`: `~/rmbig/runs/clones`) and the kept check trees
  where `RM_TREECHECK_KEPT_ROOT` puts them (`~/rmbig/treecheck-kept`), on that disk's room. After a change to the unit file, rerun `rm_ssd/install.sh`.
- **Scratch expiry:** `rm-scratch-reap.timer` runs hourly with up to five minutes of jitter. The WSL bootstrap
  installs it from the runner checkout. To reinstall with the user manager running, use
  `python3 ~/rm/runner/src/RimMandrake/Utils/ops_clocks.py install rm-scratch-reap --apply --enable`.
  The service judges `~/rm/scratch` and holds live clones. Before it deletes an old clone with unlanded work, it bundles
  that work into `/mnt/d/ClaudeWork/backups/leftovers`, and it writes its receipts there.
  `~/.local/state/rm-scratch-reap/last_ok_run.json` records the work disk's free GB before and after a successful apply
  run. Archmagi's `rm-deadman.timer` checks that reading with a three-hour freshness limit.
- **The last-verified pointer:** `rm-verified-pointer.timer` (systemd --user, five minutes after the last run ends)
  runs `pointer_pull.py run --from archmagi-wsl --runner ~/rm/dispatch`. It copies the one tip check's pointer files
  from Archmagi's `~/rm/tip-check/` into Guardian's (never `runners.json`), then syncs the marked runner clone
  `~/rm/dispatch` to the pointer's code (`verified_pointer.py sync`). Guardian has no tip check of its own. The
  door's 120 s budget is on here only while the copy and the sync are both under an hour old:
  `python3 src/RimMandrake/Utils/test_budget.py show` then reads `budget now: ON`. Otherwise the door runs its full
  checks. Readings: `~/rm/tip-check/pulled.json` (the last good copy), `~/rm/tip-check/runners.json` (the last sync).
  Install: `python3 ~/rm/dispatch/src/RimMandrake/Utils/ops_clocks.py install rm-verified-pointer --apply --enable`,
  then once `python3 ~/rm/dispatch/src/RimMandrake/Utils/verified_pointer.py mark ~/rm/dispatch`. Page:
  `design/specs/2026-12-04-test-time-budgets/boundary.md`.
- **Screenshots cleaner:** the lane's games write screenshots that nothing pruned (Steve1's
  `C:\Users\sjlewis\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Screenshots` held 15.4 GB on
  2026-11-25; the lane wrote up to 4.6 GB in one day). `rm-family-clean.timer` (systemd --user, every 6 h) runs
  `family_clean.py --apply` from `~/rm/runner` on that folder and on Steve2's `D:\ClaudeWork\rimmandrake\instances\b\Screenshots`.
  A shot that a lane result or a tracked file names stays; the rule is in the docstring of
  `src/RimMandrake/Utils/family_clean.py`. Reading: `~/.local/state/rm-family-clean/check_ok.txt`, written only when
  `family_clean.py check` holds. Install: `bash infrastructure/stevedesktop/family_clean/install.sh`.
- **`C:` cannot give the disk much more room.** Measured 2026-11-25: 977 GB used, 22.6 GB free. Steve's own files fill
  it (`C:\Users\sjlewis\OneDrive` 607 GB, his RimWorld save copies of 2020-2024 and `Ludeon Studios old` 27 GB);
  Windows, programs and `rm.vhdx` (86 GB) hold the rest. None of that is ours to delete.
- **Back out of `~/rmbig` is not offered** (do not reconfigure the disks again; the study's undo line is for the user to order).
- **Back out:** `sudo systemctl disable --now rm-ssd-mount.service`, `sudo umount ~/rm`, `sudo chattr -i ~/rm`,
  `rmdir ~/rm`, then put a copy of `~/rm` back on the WSL volume, and disable `\RM SSD Attach`.

## Guardian's Linux is silent, and Windows answers (2026-12-22)

The Conductor log gets a `GUARDIAN` line from `steve_reading.py` on Archmagi after about 6 minutes of silence.

- **What it was on 2026-12-22.** The run TheRot rewrote its `mod/TheRot/validation.py` at 15:03:38 PST. The file ran every
  selftest when it was imported, and two of those selftests import it. By 15:07 there were 1036 `dotnet run` lines and a load of
  2280. The kernel log shows the memory of the processes: 5 GB at 13:32, 24 GB at 15:05:15, 57 GB at 15:10. At 15:21 no swap was
  left. The kernel never ended a process to free memory. Only `wsl --shutdown` brought Linux back.
- **What stops a repeat.** Each tmux run may take 10 GB and 4000 tasks (`src/RimMandrake/Utils/systemd/tmux-spawn-.scope.d`, both
  machines). All units of `mandrake` together may take 24 GB (`infrastructure/stevedesktop/user_bound/install.sh`), so an ssh
  login still has memory. A run past its bound loses one process and goes on.
- **Read first.** `ssh stevedesktop 'Get-Process vmmem*'` for the memory and processors that Linux holds. When ssh to Linux
  still answers: `systemd-cgtop --user -m`. The memory of each run, minute by minute: `~/.local/state/rm-memwatch/samples.jsonl`.
- **After a restart.** `sudo journalctl -k -b -1` is the kernel log of the dead boot. Without `sudo` the journal
  hides the kernel's lines and looks clean.

## The ASUS Sonic Studio audio driver is OFF for good (2026-11-21)

- **What was turned off:** the kernel audio driver `AVoluteSS3Vad` (`AVoluteSS3Vad.sys`, PnP "Sonic Studio Virtual Mixer", part of
  ASUS Sonic Studio). Its registry `Start` is 4 (Disabled); the original was 3 (Manual). Nothing was uninstalled. No audio default was
  changed. With the driver off, the only working audio endpoint is "Realtek Digital Output" (S/PDIF), so analog speakers and the
  microphone may be silent.
- **Why:** Guardian's register fault (the upper halves of the AVX registers are lost, `infrastructure/state/facts/steve_fault_diagnosis.md`)
  needs this driver. The owner said on 2026-11-21 that Guardian is otherwise unused, so its sound is unused.
- **How a silent return is seen:** Windows Update or ASUS Armoury Crate may put the driver back. The lane's preflight
  (`preflight.py`, check `audio_driver`) refuses every job while the driver is loaded or re-enabled, and the refusal names the cure. The
  fault monitor (`rm-steve-fault.timer`, every 2 min) writes `D:\ClaudeWork\rimmandrake\testq\steve_audio_driver.json` (OFF, LOADED,
  ENABLED or UNMEASURED), and `fault_monitor.py check` fails on LOADED or ENABLED.
- **To turn it off again** (admin PowerShell on Steve, `ssh stevedesktop`):
  `reg add HKLM\SYSTEM\CurrentControlSet\Services\AVoluteSS3Vad /v Start /t REG_DWORD /d 4 /f`, then reboot.
- **To turn it back on** (the one command, then a reboot):
  `reg add HKLM\SYSTEM\CurrentControlSet\Services\AVoluteSS3Vad /v Start /t REG_DWORD /d 3 /f`.
  The register fault then returns. Also add `export TESTQ_PREFLIGHT_AUDIO_DRIVER=0` to `testcentre_env.sh`, or the lane refuses every job.

## The RimWorld source search (rimsage16, rimsage17)

`.mcp.json` starts both with `~/.bun/bin/bun` from `~/checkout/RimSage16` and `~/checkout/RimSage17`; a server also needs
`rg`. On Guardian the files are on the NVMe (`~/rmbig/bun/bin`, `~/rmbig/checkout/RimSage1{6,7}`), with links at the two
home paths. To refresh, copy from Archmagi with rsync (no build on Guardian):
`rsync -rltz mandrake@archmagi-wsl:/mnt/d/Luke/checkout/RimSage17/ ~/rmbig/checkout/RimSage17/`.
Check both machines: `python3 src/RimMandrake/Utils/mcp_start_check.py` (rm-deadman arm `mcp_servers`).

## Gemini (agy) in WSL

- `agy` (Gemini, and its own Claude models) is `~/.local/bin/agy`, a copy of Archmagi's file. Its login and its
  conversations are in `~/.gemini`, on the WSL root volume, as `~/.codex` is.
- The login is Archmagi's own, copied on 2026-12-23. Each machine renews its access token by itself, so one login serves
  both. Both draw on one quota: count Gemini's room once.
- Read the sign-in and the quota: `~/.local/bin/agy -p /usage </dev/null`. When agy is signed out, copy
  `~/.gemini/antigravity-cli/antigravity-oauth-token` from Archmagi (mode 600), and never print it. When Archmagi is signed
  out too, run `~/dev/Machinist/tools/agy-login` there first.
- The most Gemini jobs at once here: `./pipe settings ticket_lane.gemini_guardian_max_live`.

## Lockout safety (what the bootstrap never does)

- It never edits `sshd_config`, so password logins on the LAN stay as Windows ships them.
- It deletes no firewall rule. It only narrows the OpenSSH (and, on Pro, RDP) rules to LAN + Tailscale ranges.
- It changes no account, password or UAC setting. The only security-relevant change is turning off the
  "Windows Hello sign-in only" flag, which Autologon needs.
- Network-adapter changes (Wake-on-LAN) use `-NoRestart` and run only when a value differs, so a
  rerun over SSH never bounces the NIC under its own session. WSL is restarted (Ubuntu only,
  never `wsl --shutdown`) only when systemd is not yet PID 1.
- It reboots at most twice by itself, and only after you press Enter. After that it stops and reports.
- Each step is logged and failure-isolated. Re-running it is safe.
- **A rerunnable remote bootstrap needs three more guards.** A `-Resume` path must not skip the reboot gate, and the resume task must not be removed while WSL steps failed, or nothing retries. `NoAutoRebootWithLoggedOnUsers` is honoured only with `AUOptions=4`, and Windows Home ignores these policy keys. `-AllowComputerToTurnOffDevice` is not a `Set-NetAdapterPowerManagement` parameter (an empty `catch` once hid that), so never swallow errors silently.

## Open questions only you can answer

- Is Guardian wired or on Wi-Fi? (Wake-on-LAN needs a cable.) The green box will say.
- Is it on Windows 10 22H2 (build 19045)? The report shows it. If it is older, Windows Update must
  bring it to 22H2 before WSL can install, which adds about an hour.
- Does its Steam account own all five DLCs? (Step 10.)
- The Windows account's password, for Autologon. Does it log in with a PIN only?
- Deploy key with write access to `Lmandrake/RimMandrake` (A3): fine, or would you rather it used your own GitHub account?
