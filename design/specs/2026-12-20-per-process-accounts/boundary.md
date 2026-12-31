# BOUNDARY: the Claude account is chosen per process, not per machine, Design Version 0.1.0

Code: `src/RimMandrake/Utils/account_route.py` (the route), `src/RimMandrake/Utils/claude_routed.sh` (the launch
glue: claude_bounded.sh sources it, every direct `claude` launcher runs it), `src/RimMandrake/Utils/claude_bounded.sh`
(every seat and detached launch reads it), `src/RimMandrake/rimflow/folder_trust.py` (the window's
folder is trusted on that account), `src/RimMandrake/Utils/account_actuator.py` (the plan's switch writes the route instead of
`claude-account use`), `src/RimMandrake/Utils/account_live.py` (local readers see the route account as `live`),
`src/RimMandrake/Utils/account_plan_machines.py` and `account_plan.push_machines` (another machine: its switch
writes its route, its account reads as its route, its guard runs there).
Line: `RIMMANDRAKE_PER_PROCESS_CLAUDE_ACCOUNTS_SWITCH_ACCOUNTS_PER`, written 2026-12-20.
Each promise has a check of its name in `src/RimMandrake/Utils/selftest_account_route.py`, or in the test that the promise
names.

The user's words (2026-12-20 11:37 PM PST): "Use the accounts. Use mine first. Then Steven's thereafter. Do not lose
work on existing Claude runs especially active solo runs. Be smart about this. You clearly have learned to launch
different accounts on different processes. Time to use that even on these windows rather than switch a whole machine
as before."

## The shape

- **The route** is one small file, `<plan dir>/route.json` (`/mnt/d/ClaudeWork/rimmandrake/switching_plan/route.json`
  on each machine): the account that NEW Claude processes start on. The plan's switch writes it; nothing else does but
  a hand (`account_route.py set`).
- **The machine login** (`~/.claude/.credentials.json`, the `claude-account` live account) no longer moves when the
  plan switches. A process routed to the login account starts with no `CLAUDE_CONFIG_DIR`, exactly as before.
- **A process routed to another account** starts with `CLAUDE_CONFIG_DIR=~/.claude-accounts/<acct>`: the account's
  own vault, where its one grant lives. This is the route HanSolo runs already use (`HANSOLO_CLAUDE_CONFIG_DIR`).
- **Shared state.** Claude Code rewrites `.credentials.json` by tmp file and rename (measured 2026-12-20 on
  SteveDesktop with strace: `rename(".credentials.json.tmp.68cc2ee2", ".credentials.json")`), so the grant cannot be
  linked into another folder: a refresh would split it into two copies, one of them dead. The vault therefore stays the
  config dir, and every OTHER entry of it (sessions, projects, settings.json, CLAUDE.md, skills, hooks, plugins, ...)
  is a symlink to the same entry of `~/.claude`. Then every reader of `~/.claude/sessions` and `~/.claude/projects`
  (seat_restart, wrapup, the doorbell, the censuses: 29 files) sees a routed process as it sees any other.
- **One login, one store** (2026-12-22). A refresh token stands in `~/.claude` or in its account's vault, never in both:
  each store refreshes by itself, the second refresh of one token is refused, and the server then signs both out.
  `claude-account` keeps the rule (MandrakeWorkflows, `skills/claude-remote-control/docs/2026-10-25-account-switching-design.md`
  section 21): its capture writes the backup of the live login to `.backup/<acct>.json`, never into a vault. Two separate
  sign-ins of one account are two logins, and both may stand. `~/.claude` may hold no login at all; then every process
  runs on a vault.
- **Kept per account**: `.credentials.json`, `.claude.json` (the account's own login record), `backups` (its
  `.claude.json` backups), `capture.json` (claude-account's).

## ACCEPTS

- **a-route-file.** `route.json` = `{"account": <name>, "at": <iso>, "why": <text>}`; missing or unreadable reads as
  no route (the login account).
- **the-registry.** `~/.claude-accounts/accounts.tsv` (name, email) and each vault's `.credentials.json` and
  `.claude.json`.
- **the-machine-login.** The email in `~/.claude.json` (`oauthAccount.emailAddress`), matched to the registry.
- **seams.** `RM_ACCOUNT_ROUTE_FILE` (the route file), `RM_ACCOUNTS_DIR` (the vaults), `RM_CLAUDE_HOME` (`~/.claude`),
  `RM_CLAUDE_JSON` (`~/.claude.json`), `RM_SWITCH_PLAN_DIR` (the plan dir: a test's plan dir holds a test route).

## DOES NOT SURVIVE

- **a-hand-claude-account-use.** `claude-account use <acct>` by hand still moves that account's grant out of its vault
  and stops every Claude process. It refuses while a process runs on that vault. The plan never calls it while the
  route works. The move of another machine's Fleet windows (`account_plan_machines.fleet_machine`) calls it, so that move
  waits while runs there use the vault of the target account.
- **a-state-dir-written-while-merged.** The merge of a vault's own state into `~/.claude` runs only when no Claude
  process uses that vault (read from `/proc/<pid>/environ`); a process that starts on the vault by another door
  (HanSolo) during the merge of the same second may write one file into the old folder.
- **a-file-rewritten-through-a-link.** Claude Code rewrites some top-level files by rename (measured 2026-12-20:
  `mcp-needs-auth-cache.json`), which turns the vault's link into the vault's own file. It stays the vault's own until
  the next merge with no process on the vault, where the newer of the two copies wins.
- **a-plain-terminal-claude.** A `claude` typed in a terminal (no launcher) still starts on the machine login. Augur's
  LIVE HERE tile names the route's account and draws the login apart with an alert while the two differ
  (MandrakeWorkflows augur, config `account_route_cmd`).
- **a-remote-reader.** A reader on another machine (`account_live.read(target=...)`) sees that machine's login, not
  its route.

## PROMISES (each one is owed a check of the same name)

- **a-new-process-gets-the-route-account.** With the route on account A that is not the login, `account_route.py dir`
  prints A's vault; `claude_bounded.sh` exports it as `CLAUDE_CONFIG_DIR` before it runs claude.
- **a-direct-launch-gets-the-route-account.** A launcher that runs claude itself rather than through
  `claude_bounded.sh` (the judges, calibrations, the test-queue steward's wake, the fresh reader, judge_beside, whose
  env carries no `CLAUDE_CONFIG_DIR`) runs `claude_routed.sh`, which exports the route's vault the same way, also from a
  bare env; `claude auth` and `--version` read the login. 2026-12-21 on Archmagi [measured]: route lukas (48% left),
  login system (1% left), 21 such launch lines ran on system from timers. `every-direct-launcher-routes`
  in `src/RimMandrake/Utils/selftest_claude_routed.py` finds a launch line that bypasses it.
- **a-run-named-for-an-account-starts-there.** With `RM_RUN_ACCOUNT=A` in the environment, `account_route.py dir` prints
  A's vault (nothing when A is the login), so that process alone starts on A and the route is not moved. `detached_helper`
  sets it for a run of a model whose own weekly meter is empty on the live account (Fable). An account that cannot carry
  a process is left for the route.
- **the-login-account-gets-no-config-dir.** With the route on the login account, or no route, `dir` prints nothing and
  the launch is the old launch.
- **a-caller-config-dir-is-kept.** A launch that already has `CLAUDE_CONFIG_DIR` (HanSolo, a test) is never rerouted.
- **an-unusable-vault-falls-back-to-the-login.** A route to an account whose vault has no credential, an expired
  refresh, or another email reads the login account, with the cause on stderr; a launch never fails for the route.
- **a-vault-shares-the-state.** After `share(A)`, every entry of `~/.claude` but the kept ones is a symlink in A's
  vault, and every entry the vault had of its own is merged into `~/.claude` with nothing lost (a clash keeps both).
- **the-user-mcp-servers-follow.** The `mcpServers` of `~/.claude.json` (user-level MCP servers; Archmagi has
  `chrome-mine`) are copied into the vault's own `.claude.json`, its login record kept, only while no process uses
  the vault.
- **a-vault-keeps-the-onboarding-state.** `share(A)` on an idle vault copies each first-run key of `~/.claude.json`
  (`hasCompletedOnboarding`, `lastOnboardingVersion`, `theme`, `bypassPermissionsModeAccepted`) that the vault's
  `.claude.json` lacks, keeping the vault's own values; `account_route.py check` exits 1 naming a vault that lacks one
  (2026-12-21 09:13 PST on Archmagi [measured]: every routed window opened on the "Welcome to Claude Code" screen).
- **a-seat-window-starts-in-a-trusted-folder.** Each vault keeps its own `projects.<folder>.hasTrustDialogAccepted`.
  Before `claude_bounded.sh` starts a window (`--remote-control`), and after the account is chosen,
  `src/RimMandrake/rimflow/folder_trust.py window` marks the window's working folder trusted in the config that the
  window starts on. It marks only the folder of a seat's clone or the Messenger's home. An answer that is not a mark
  (COULD NOT LOOK, FAILED) leaves the config as it was, is one NEEDS CONDUCTOR line in the Conductor log, and never
  stops the window. 2026-12-22 8:59 PM PST on Archmagi [measured]: the Conductor's restart from lukas to system waited at
  "Do you trust this folder?", because the system vault had no entry for `/home/mandrake/rm/bench`.
- **a-lock-or-a-half-written-file-is-never-shared.** A name that stands for a moment (`*.lock`, `*.lock.*`, `*.tmp`,
  `*.tmp.*`: `PASSING_RX`) is never linked into a vault and never merged into `~/.claude`, and `share(A)` takes away a
  link to one that an earlier share left, also while a process runs with A's vault. 2026-12-31 on Guardian [measured]: a
  start at 6:49:33 AM PST ran `share` while `~/.claude` refreshed its login, and linked `.oauth_refresh.lock` into the
  vault of system. The lock went, the link led nowhere, and no process there could take the refresh lock. When the access
  token ran out at 12:30 PM PST every run on system ended on "401 OAuth access token has expired". `claude-account warm
  system` read `failed-auth` with the link and `renewed` one second after the link was gone: no new sign-in was needed.
- **a-route-never-stays-on-a-dead-login.** `login_answers(A)` says whether the login in A's vault still works. A valid
  access token is True with no test. When it has run out, the switcher's own `claude-account warm A` uses it once (one
  short model call, which renews a good login). Dead is `failed-auth`, or a vault that the test left blank: Claude Code
  blanks a login whose refresh token the server refuses. A network or rate-limit fault or a Cloudflare page is no
  reading. A route to a vault that is blank, expired or not enrolled is dead with no test. Each start (`start()`, behind `account_route.py dir`) and each pass of the account plan (`mend()`) tests the
  account of the route. A dead one loses the route (`by: dead-login`) to the machine login, or, with none, to the next
  account in the plan's order that has room and a login that works. Under the plan's HOLD, or when no account can take
  over, the route stays and the note says that new runs fail. `account_route.py set` and the plan's switch refuse a dead
  account, and that refusal never falls to the machine-wide `claude-account use`.
- **a-dead-login-is-told-from-each-machine.** A dead login is kept in `dead_logins.json` beside `route.json` until its
  credential changes (a refresh or a new sign-in). The pass on Archmagi writes one `NEEDS CONDUCTOR` line in the Conductor
  log for each, for its own and, by the guard step of the same pass, for each other machine; a line that could not be
  written is tried at the next pass. `./acct status` and `account_route.py show` print it while it stands. Guardian has no
  Dispatcher and nobody reads a log there: on 2026-12-31 four launches were lost in 33 minutes and nothing said why.
- **no-merge-under-a-live-process.** While a Claude process runs with A's vault, `share(A)` merges none of the vault's
  own entries but `sessions`, `projects` and `skills`; the route then still points new processes at the vault and says so.
- **a-vault-in-use-shares-sessions-and-transcripts.** While a process runs with A's vault, `share(A)` still turns the
  vault's `sessions` and `projects` into links to `~/.claude`: it hard-links every file there, swaps the folder for the
  link, then takes what was written between the two. A transcript a process holds or appends by path stays one file;
  a clash keeps both. Readers of `~/.claude` then see the window (2026-12-23 on Archmagi [measured]: the plan routed
  to steven while HanSolo runs used that vault, the restarted Conductor window started in the vault's own `sessions`,
  and the Dispatcher failed the restart, incident seats-20261223143654).
- **a-real-skills-folder-in-a-vault-becomes-the-link.** Claude Code makes `skills/` (its own `synced/` and `.trash/`) in
  a vault that has none. `share(A)` turns that folder into the link to `~/.claude/skills`, also while a process runs with
  A's vault, and keeps in `~/.claude/skills` what only the vault held. A skill that both hold stays the one of
  `~/.claude`; the vault's copy goes to `~/.claude/skills.from-A`, never into the repo that the link of
  `~/.claude/skills` leads to. 2026-12-23 on Archmagi [measured]: a vault in use kept its real folder, so each window
  routed there listed 50 skills of 74, and `question-card` answered "Unknown skill".
- **a-resume-starts-on-its-sessions-account.** `resume_env()` puts a `claude -p --resume` on the account the session's
  transcript names (the login with no `CLAUDE_CONFIG_DIR` and no reroute, else that account's vault). It gives None when
  the account cannot be told or cannot carry a process, and the caller starts fresh. The Claude fresh reader's repair
  uses it.
  2026-12-23 on Archmagi [measured]: Claude Code 2.1.352 refused the repair of a read made on lukas once the route was
  steven ("This session was started with another account").
- **a-resume-on-another-account-starts-fresh.** Before each other resume, `resume_elsewhere()` compares the account that
  the session's transcript names with the account that the new run starts on. When they differ, the run starts FRESH
  and its record or answer says `FRESH instead of --resume <session>: the session began on account X, this run is on Y`.
  An account that cannot be read counts as another one. No program passes `--allow-account-switch`: no session's history
  goes to another account on a program's own choice.
  - A detached launch decides at one door, `detached_helper.fresh_for_account`, for each caller: the left-open
    continuation, `stop_resume`, the result form repair and `launch --resume` (`--planned-resume` too). The fresh brief
    holds the LEFT OPEN note, the progress record and the first brief. A form repair's holds the ended run's last
    message whole. A blind role gets its assignment and no note.
  - A resumed run is held to the account of the check (`RM_RUN_ACCOUNT`), so a switch in the seconds before the unit
    starts does not part it from its session.
  - A role run (`role_launch.fresh_for_account`) gets its first run's task. A dead seat window (`dispatcher.recover`)
    starts with no session and reads its seat's newest handoff. The art judge's second ask
    (`art_calibration._other_account`) carries the task and the first answer.
  - A test world with no route of its own is not asked.
  2026-12-29 on Archmagi [measured]: the plan moved new runs from lukas to steven at 3:33 PM PST, and
  `rm-detached-bench-rimmandrake-snap-one-typical-picture-of-1798587478` died at once with no work done.
  Test: `src/RimMandrake/rimflow/selftest_resume_other_account.py`, where each caller's command line meets Claude
  Code's own rule.
- **the-plan-switch-writes-the-route-not-use.** The actuator's switch writes the route and calls no
  `claude-account use` and no `fleet-stop` when the target vault is usable; the selftest goes red on the old
  machine-wide `use`.
- **a-route-switch-from-a-stopped-fleet-starts-it.** A route switch made while the plan's stop record stands runs
  `claude-account fleet-start` (the old `use` relaunched; the route alone starts nothing), and a switch under a running
  fleet starts nothing (2026-12-21 on Archmagi [measured]: stopped 08:00:48 PST, routed 08:10:15, no window came back).
- **the-old-switch-stays-the-fallback.** When the target vault is not usable (not enrolled, expired), the actuator
  calls `claude-account use` as before.
- **local-readers-see-the-route.** `account_live.read()` on this machine names the route account as `live` and keeps
  the login as `login`; a test world (`RM_CLAUDE_ACCOUNT` with no plan dir of its own) reads no live route.
- **a-blank-login-is-no-login.** While `~/.claude` holds no refresh token, `login()` names nobody (its `.claude.json`
  still names the last account), a route to that account goes to its vault, `account_live.read()` names the route's
  account with `login` None, and `account_usage` reads the meter from the vault. 2026-12-22 on Archmagi: `~/.claude` was
  blank and still named system, so system read "COULD NOT LOOK (live on archmagi: auth status failed)".
- **the-stores-in-use-are-named.** `stores()` lists the login a new process starts on, then each other login that a live
  Claude process runs on. `rimflow/login_watch.py` probes exactly those. The route's login, dead, holds the rings and the
  role runs. Another one, dead, alarms by its name and holds nothing. The way back it names moves no login
  (`account_route.py set`, then `claude-account enroll`). Checks: `rimflow/selftest_login_watch.py`
  (`test_other_logins`, `test_the_dispatcher_probes_the_route_login`).
- **a-process-is-counted-by-its-account.** `census()` puts each Claude process on the account of its
  `CLAUDE_CONFIG_DIR` vault, or on the login account when it has none.
- **an-ending-account-stops-only-its-own.** At an account's emergency level, the pass stops only the detached runs on
  that account (a `route-stop` stop event that `stop_resume` carries on the route account), never a process of
  another account, never a seat window, never a process with no detached unit (HanSolo, a hand session).
- **one-seat-moves-at-a-time.** A seat window on an account that is not the route account is set to `ready`
  (seat_restart's reset switch, keyed by its session: the restart waits for its next ended turn), one seat at a time:
  the next seat waits while a seat set before is still on its old window. A non-Conductor seat reads only `ready`
  from the switch; the Conductor reads all three modes as before.

- **another-machine-switches-per-process.** The plan's switch of another machine (SteveDesktop,
  `account_plan_machines.switch_machine`) writes the route there through the remote step and runs no
  `claude-account use`; only a machine that refuses the route (no usable vault, or code with no route step) gets the
  old `use`. The plan reads that machine's account as its route account when the route there can carry a process, else
  as its login. Each pass also runs the route guard there (`guard_machine`); its switch is recorded from a read-back
  (design/specs/2026-11-24-account-plan-one-file/boundary.md, a_switch_is_recorded_only_after_its_login_is_read_back).
  A route-only switch that leaves the login on an account at its end line also moves the Fleet windows there
  (the same page, the_fleet_windows_leave_an_account_at_its_end_line).

## LIMITS

- The route read is a file read (no timeout needed); `claude-account` calls keep the actuator's 600 s.
- `WARM_DEADLINE_S` = 600 s on the test of a login. Danger: a hung switcher holds a launch for ever. A cut test is no
  reading, and the launch goes on. Longest measured: 33 s (a dead login), 10 s (a renewed one), Guardian, 2026-12-31.
- `DEAD_REUSE_S` = 600 s: a dead verdict is used again for ten minutes. Danger: each start and each pass waits 33 s for
  an answer that is known. A changed credential ends the verdict at once.
- A login that the server revokes while its access token is still valid is not seen by the test. Its runs end on a 401
  until that token runs out (at most 8 h).
