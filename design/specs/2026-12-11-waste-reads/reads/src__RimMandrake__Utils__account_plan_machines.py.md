# Whole waste read: account_plan_machines.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 131.
Read all 168 lines (10,386 bytes) at origin/main `420d2c34135e6a09ece158dc5d138f7659488e1e` on
2026-12-16, about 08:55 PST, by detached waste worker w1 on the Work Desktop (macOS). Source SHA256:
`33970caea11a633911f94edd4dd65bf4033778f0646a95fe5edec15811f5d6f2`.

## Before the read

`git pull --rebase origin main` succeeded; the source matched origin/main. No `reads/` report covered this file.
The newest clean record is `infrastructure/state/code_review/BENCH.jsonl:5598`, 2026-11-28, before the rule date.
The flag of 2026-12-03 (seat OUTSIDE_REVIEWER) remains debt; this historical waste read neither clears the
flag nor declares the component CLEAN. The source's newest commit is `80dd514f93` (2026-12-14).

## Recurring callers

- `account-plan.timer` (`OnCalendar=*:0/5`, every 5 min) → `account-plan.service` → `account_plan.py pass` →
  `push_machines` (`src/RimMandrake/Utils/account_plan.py:2456`). For each machine of the plan, the pass calls
  `machine_account` and `send_notice` once. It calls `kick_machine` once when the notice refuses nothing and
  `carry` is set. It calls `machine_runs` only when that machine's account is at its end (`machine_switch`). It calls
  `order_machine`, `stop_machine_runs` and `switch_machine` at most once each, gated on the switch state.
- The queue's static chain also names `rm-clone-return.timer` → `detached_helper.py` → `account_plan.py`.
- Run by hand only: `forget_machine` (`./acct machine rm`, `account_plan.py:3733`).

## Measured findings

- **Subprocess starts per act: one each, no waste.** Each act was run 1,000 times against a stub `subprocess.run`
  and started exactly 6.0 ssh processes per set of six acts (send_notice, machine_runs, kick_machine,
  order_machine, stop_machine_runs, switch_machine), so no act starts a second ssh. In an ordinary pass with
  nothing at its end, the count in the source is two ssh starts per machine (account read and notice), plus one for
  the kick. The account read is in `account_live.read` and is outside this file. Local CPU is 16 µs for the six
  acts. Module import is 20 ms (`python3 -X importtime`), 6.6 ms of that is `fulltext`. Not significant.
- **Two ssh round trips that one could answer, listed, not fixed.** On a pass that reaches a switch, the timer path
  makes up to three remote Python starts on the same host (`machine_runs` runs `detached_helper.py status`, then
  `order_machine` or `stop_machine_runs`, then `kick_machine` on a later pass). These calls come in sequence, and
  each one depends on the answer of the call before it in `machine_switch`. They are also gated on state, so in
  ordinary 5-minute passes they occur on few passes. Joining them would change what the decision reads, so this is
  not a small fix. The measured cost of one push is 0.6 s (the file's `SSH_DEADLINE_S` budget line, 2026-11-24).
  No waste is claimed without a count of switch passes per day: COULD NOT LOOK, because this Mac cannot reach
  `stevedesktop-wsl` (the ssh host name does not resolve here) and has no systemd journal of the passes.
- **Dead code, `probe_machine` (lines 128–130) and the `probe` branch of `REMOTE_STEP` (lines 98–102), polish.**
  A `grep -rn probe_machine` over the repo (src, infrastructure, skills, design) finds only the definition and one
  mention on the boundary page `design/specs/2026-11-24-account-plan-one-file/boundary.md:65` ("`probe_machine`
  reads it"). No program, selftest, timer or documented command calls it. The page names `probe_machine` as the
  reader for the DOES NOT SURVIVE entry *a-listed-machine-whose-code-lacks-the-acts*. So this is a documented read
  tool and not plain dead code, but nothing runs it and no test covers it. It is not on a timer path, so it is
  polish and not removed. If it is deleted later, the page line must change in the same commit.

No unbounded growth: the file writes only two small remote files (`notice.json`, `follows.json`) and replaces
them each time; it appends nothing. There is no duplicate decider: the file decides nothing (as its docstring
says), and `machine_runs`'s `running` test reads the remote `detached_helper.py status` output and does not
re-derive liveness. There is no stale requirement: `REMOTE_DIR` is `/mnt/d/...`, the SteveDesktop WSL path, and
that machine is still listed (`skills/using-stevedesktop`).

## Tests

No code changed. Existing selftests were run on unchanged origin/main:
`python3 src/RimMandrake/Utils/selftest_account_plan.py` (rc 0, "0 FAIL", 14 s) and
`python3 src/RimMandrake/rimflow/selftest_account_kill_carry_on.py` (rc 0, "OK: 0 failed", 10 s).
`selftest_control.py` (which runs `REMOTE_STEP`'s stop act) was not run here: it starts `rm-probe-` systemd
units, and this Mac has no systemd.

## NOT READ

- The live cost of each ssh act on SteveDesktop, and how many 5-minute passes reach `machine_runs`, order, stop or
  switch: COULD NOT LOOK, because there is no route to `stevedesktop-wsl` from this Mac and no pass journal.
- `account_live.read` (the cost of `machine_account`) belongs to its own file's read.
- The remote side of `REMOTE_STEP` (`control`, `account_end`, `stop_resume`, `left_open_continue`) belongs to the
  reads of those files.
