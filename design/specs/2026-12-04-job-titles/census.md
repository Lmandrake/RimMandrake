# Census of the model jobs this repo starts, and their titles (2026-12-04)

Item: `RIMMANDRAKE_NAME_EVERY_MODEL_JOB_BY_INTENTION_NO_GARBAGE_TITLES`. Rule and measure: `boundary.md` beside this file.

How it was read:

- The Claude starts: the launch reader of `launch_permissions.py` over the tree (`launch_permissions.py titles --all`).
  Before the fix it read 33 UNTITLED, 5 WINDOW and 3 EXCEPTION. After the fix it reads 33 TITLED, 5 WINDOW and 3
  EXCEPTION.
- The real examples: the Claude session records on Archmagi (`~/.claude/projects/*/*.jsonl`, the field `customTitle`)
  for the 7 days to 2026-12-04, and the running processes' arguments (`/proc/*/cmdline`) at 2026-12-04 05:40 AM PST.
  A job with no title shows its folder, and the record's folder name is that folder.
- A job with `--no-session-persistence` leaves no record. For those jobs, the "before" column gives the folder from the
  code.

## Claude starts (in his list of sessions)

| start | what the job does | title before (real example) | passed before | title now |
|---|---|---|---|---|
| `Utils/guiding_prose.py` `ask_model` | reads changed rule text for unresolved terms | none; folder `rm-gprose-<random>` (his report: `rm-gprose-fa2hzck-82`) | no | `Prose check: debug_process.md at the publish door` |
| `Utils/account_usage.py` `probe_local` | reads `/usage` of one login | none; folder `acct-usage-<random>` (635 session folders in 7 days) | no | `Account usage reading: the login of <config dir>` |
| `Utils/account_usage.py` `probe_remote` (ssh text; the reader does not see it) | the same on SteveDesktop | none; folder from `mktemp -d` | no | `Account usage reading: the login of <host>` |
| `FlowWorks/northstar/blind_reader.py` `claude_reader` | blind picture reader | none; folder `blind-tar-refinery-facings-r1-<random>` | no | `Blind picture reader: <pictures folder>` |
| `rimflow/judge_beside.py` `prepare_argv` | prepares a judge session | none; folder `look-calibration-<random>-room-<random>` | no | `Judge preparation: <mod> <kind>` |
| `rimflow/judge_beside.py` `judge_launch_spec` | the judge beside the game | none; folder `judge-looks-Ignition-blind-ro...` | no | `Judge beside the game: <room>, <kind>` |
| `rimflow/judge_beside.py` `fixer_launch_spec` | the judge's fix | none | no | `Judge's fix: <room>` |
| `Utils/art_eval/runner.py` `call_claude` | art judge | none; folder `art-eval-runs-xart-20261127-r0-RM_Niim...` | no | `Art judge: <run folder>` |
| `Utils/art_eval/auto_judge.py` `probe` | one-word quota probe | none | no | `Art judge quota probe: one word on <model>` |
| `Utils/artpipe/facing_set_audit.py` | facing viewpoint check | none | no | `Facing viewpoint check: <picture>` |
| `Utils/modcheck/judge.py` `_run_claude` | modcheck judge | none | no | `Modcheck judge: <folder>` |
| `Utils/northstar_driver/judge_cli.py` | north-star picture judge | none; folder `nsjudge_<random>` | no | `North-star picture judge: <picture>` |
| `Utils/testq/steward.py` (command text) | test queue steward wake | none | no | `Test queue steward: <brief name>` |
| `Utils/findings_judge.sh` | daily findings judge | `FINDINGS JUDGE 2026-12-04T13:00:00Z` (a prefix and a clock number) | no | `Findings judge: daily findings of 2026-12-04` |
| `.claude/hooks/block_delegated_cards.py` | card gate | none | no | `Card gate: is this card question the owner's to decide` |
| `rimflow/art_calibration.py` | art calibration case | `ART CALIBRATION <case id>` (literal, not through a door) | yes | `Art calibration: case <id>` |
| `rimflow/coverage_calibration.py` (2 starts) | coverage calibration case | `COVERAGE CALIBRATION <case>` | yes | `Coverage calibration: case <case>` |
| `rimflow/coverage_judge.py` (5 starts, `judge_tail`) | coverage judge and second reader | `COVERAGE JUDGE rm-coverage-judge-<n>` | yes | the same words, through the door |
| `rimflow/control_agent_drill.py` | control stop drill | none | no | `Control stop drill: <mode>, hooked` |
| `rimflow/designer_cleanse.py` | designer cleanse step | none | no | `Designer cleanse: <step>` |
| `rimflow/designer_stage.py` (a brief's command text) | Designer exam helper that a Codex Designer starts | none | no | `Designer exam helper: <its role> for <the mod>` |
| `rimflow/detached_helper.py` | a detached helper run | `DETACHED BENCH RIMMANDRAKE_NAME_EVERY_MODEL_JOB_BY_INTENTION_NO_GARBAGE_TITLES` | yes | the same, through the door |
| `rimflow/role_launch.py` | a role run | `ROLE Conductor rm-role-conductor-1796388936` | yes | the same, through the door |
| `rimflow/modledger_reader.py` | mod ledger reading | none; folder `/tmp` | no | `Mod ledger reading: one batch of ticket records` |
| `rimflow/raise_ladder.py` | model reach check | none; folder `raise-gate-<random>` | no | `Model reach check: one word on <model>` |
| `rimflow/refusal_contract.py` | criteria fixer | `CRITERIA FIXER` (two words) | no | `Criteria fixer: rewrite refused criteria to the contract` |
| `rimflow/set_down_judge.py` | set-down judge | none; folder `rm-setdown-judge-<random>` | no | `Set-down judge: may <unit> set its work down` |
| `rimflow/stop_rule_calibration.py` | stop rule calibration | none; folder `rm-stoprule-<random>` | no | `Stop rule calibration: one case on <model>` |
| `rimflow/work_bundle_monitor.py` (2 callers) | work bundle judge and report | `WBM JUDGE <id>`, `WBM REPORT <date>` | judge yes, report no | `Work bundle judge: <id>`, `Work bundle report: the day of <date>` |

Not counted by the reader, with the reason (boundary page, DOES NOT SURVIVE):

- Seat windows, which carry `--remote-control`: `install_wt_seat_profiles.py` (2), `seat_restart.py`, `dispatcher.py`
  `DEFAULT_RECOVER`, `infrastructure/stevedesktop/claude_session.sh`. Live titles: `CONDUCTOR`, `MESSENGER`, `HESTIA`,
  `EMERGENCY`, `Server`. Each title is the seat's name.
- `Oracle/Source/Kernel/OracleKernel.cs`: the shipped game's call on a player's machine.
- `Utils/claude_bounded.sh`: it passes its caller's arguments through.

## Codex and agy starts (not in his list of Claude sessions)

`codex exec` and `agy` take no title flag (their `--help`, 2026-12-04). Their jobs do not show in his list of Claude
sessions. The starts: `Utils/gpt_consult.py`, `Utils/agent_runner.py`, `rimflow/tweak.py` (codex and agy),
`rimflow/fresh_read_beside.py`, `rimflow/run_codex_job.py`, `rimflow/gemini_lane.py`, `rimflow/run_gemini_job.py`,
`rimflow/gemini_worker.py`. FLEET_NOW shows a Codex job by its session id (for example
`01a24142-08e3-79d1-a519-aa7906521960`, "Codex · other · via fresh_reader.py · pid 650861").

## The two status pages

- `D:\ClaudeWork\rimmandrake\conductor\MATURATION_NOW.md` (`maturation_now.py`): one line showed two live runs only by
  their unit names ("waits on: waiting: rm-detached-bench-rimmandrake-build-ignition-first-version-1796388077,
  rm-detached-bench-rimmandrake-fix-readiness-reader-misses-1796390973 is live on it (in-game visit 1); share: ...").
  Fixed: `plain_wait` now reads "2 runs are on it now: build ignition first version; fix readiness reader misses
  (in-game visit 1); share: ...".
- `D:\ClaudeWork\augur\dashboard\FLEET_NOW.md` (Augur; listed only, no Augur code changed): the Codex rows show only a
  session id (9 rows on 2026-12-04); the detached rows read "Claude · detached run · via seat BENCH ·
  rm-detached-bench-<item slug>-<epoch>.service" and lead with the kind, not the job's title; the unit list shows
  `rm-detached-...service`, `augur.service`, `rm-old-trees-remove.service` and `ssh-agent.service` by unit name only.
