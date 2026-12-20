# The Conductor and the machinery for Solo runs (2026-12-20)

Direct line RIMMANDRAKE_RETUNE_CONDUCTOR_AND_MACHINERY_FOR_SOLO_RUNS. The user, 11:13 AM PST 2026-12-20: "evaluate your
own instructions as Conductor to optimize you more for running multiple Solo runs and the WholeGame agent [...]
evaluate remaining Pipeline machinery that is running [...] For instance, you are past your context limit right now,
and I don't know why you aren't resetting." The Maturation Pipeline's code stays; only what spends while it is stopped
is stopped or slimmed.

## Conclusions

- **The restart.** The Conductor window did not restart while he talked because every size line waited for him to be
  away, and a machine notice cancelled the one line that fired today. Now the window restarts at his send once it is
  past 150,000 tokens, and his message is carried whole to the fresh window (cd8b82f98a, 76e97d7d15; control act
  `ct_001253`).
- **The instructions.** The Conductor's wake now prints a `solo` reading: each HanSolo or WholeGame run that is running,
  done, stopped, asking for a walk or holding questions for him. `CONDUCTOR.md` and the `hansolo.md` card say what to do
  with each line (9323ef0137, 7d434aba1a, dadde86627).
- **The timers.** Four Archmagi timers only start work that one of his stops already refuses. They are held until that
  stop is lifted, and they restart by themselves when it is (2c8ff3e3d5, plus four holds). No running timer spends model
  tokens for Maturation: the Operations role's 35 model launches in 48 h (about 6.6M weighted tokens) had no Maturation
  trigger.
- **Not done, proposed.** `rm-maturation-dispatch` keeps the dispatch clone level for every other timer, so it stays
  on. The door-reads refresh costs CPU, not tokens or waiting. The clones hold about 96 GB of idle Pipeline trees, and
  the HanSolo tools snapshot is 1914 commits behind. Each item is in §Proposals, with why it was not done here.

## The restart at his send

**Conclusion.** The Conductor window did not restart because every size line needs him away or the window idle, and
the one line that fired today was cancelled by a machine notice.

- MEASURED (Dispatcher journal, 2026-12-15..20): every size restart of the Conductor fired with him away (idle
  backstop: context over 110,000, 30 min idle, 20 min of his silence). While he talks, neither wait passes.
- MEASURED 2026-12-20 18:34Z: the idle backstop fired at 180,947 tokens; at 18:39Z a "Stop hook feedback" task
  notification cancelled it ("any input cancels a Conductor restart"). He came back, and the window ran on to 205,627
  tokens at 19:16Z.
- MEASURED (quiet_restart_replay.py gaps, 181 of his replies, 41 windows since 12-14): his reply after an ended turn
  comes at a median of 177 s; 52 of 181 come within 60 s. A restart timed by the clock after a reply would cut his
  typing about one time in four; one at 600 s (the quiet line) fires on about one break in five.
- MEASURED: a fresh window is about 85,000 tokens after its wake (median of 22 windows), and his messages cost about
  12,000 tokens each (205,627 - 88,385 over 10 of his messages in the 12-20 window).

**What changed.**
- His send is the natural break: when he sends a message to the window past `backstop_quiet_tokens`, in auto, with no
  live helper and no background command, `conductor_goodbye.py` puts CONTEXT RESTART on his prompt. The window does not
  work on the message; it runs `seat_restart.py request --ticket CONTEXT --fresh --now`, whose cursor sits before his
  message, and the kill is instant as for a goodbye. The fresh window's wake prints his message whole ("Answer these
  FIRST"). No reading and no typing is cut: he has read the reply, and the message he sent is carried.
- A machine notice no longer cancels the idle backstop (it already did not cancel the quiet and hard lines): the kill
  waits for the notice turn's end. His input still cancels it.
- Tests: `selftest_conductor_send_restart.py` (red on the old code with 4 failures, green now); two control asserts
  in `selftest_seat_restart.py` and one in `selftest_conductor_quiet_restart.py` used a notice as the cancelling input
  and now use the Dispatcher's poke or the new rule.
- The line: `backstop_quiet_tokens` 250,000 -> 150,000 (control store). At 150,000 a fresh window takes about five of
  his messages before the next restart; at 110,000 it would restart after about two, each costing him one slower
  answer (the fresh window's wake). `backstop_quiet_idle_s` stays 600 s: he kept it by card on 2026-12-07.

## The timers

**Conclusion.** What still runs for Maturation costs processor time, not tokens, and most of it was already refusing
to start work. MEASURED: 24 h of `systemd` accounting on each machine (`timer_census` scratch of this run).

| unit (Archmagi unless named) | CPU s per day | what it serves | action |
|---|---|---|---|
| `rm-door-reads-refresh`, SteveDesktop | 82,437 | the publish door's test reads | kept; proposal below |
| `rm-door-reads-refresh` | 43,978 | the same | kept; proposal below |
| `rm-tip-check` | 29,265 | origin/main's tip; every publish | kept |
| `rm-maturation-dispatch` (60 s) | 11,111 | Maturation starts (0 launches), and `seat_sync` of `~/rm/dispatch` | kept; proposal below |
| `rm-public-monitors` | 9,786 | public exports | kept |
| `rm-maturation-page` | 4,841 | the Maturation page | **held** until `stop:family:cert_rerun` |
| `rm-list-dispatch` | 1,453 | the Workshop list | kept |
| `rm-quiet-scan` | 947 | the quiet-file scan | **held** until `stop:family:quiet_scan` |
| `rm-outside-review-land` | 602 | lands the Gemini reviewer's work (192 of 192 ticks: nothing to land) | **held** until `stop:family:outside_reviewer_keep` |
| `rm-outside-reviewer-keep` | 11 | starts the Gemini reviewer | **held** until `stop:family:outside_reviewer_keep` |

**What changed.**
- `timers_guard.py hold --until stop:<family|mod|role|item>:<name>` (2c8ff3e3d5): a hold may wait on a control-store
  stop. `timers_guard.py run` starts the timer again when the stop is lifted, and deadman reads the hold as paused, not
  broken. Test: `stop_condition()` in `selftest_timers_guard.py` (red on the old code, green now).
- Four holds on Archmagi, with `--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS` and a `--why` that
  quotes his words of 11:13 AM PST. MEASURED after: `timers_guard.py run` printed "no watched timer stopped without a
  pending restart or hold; held: rm-maturation-page.timer, rm-outside-review-land.timer, rm-outside-reviewer-keep.timer,
  rm-quiet-scan.timer"; `deadman_check.py run` printed "423 promises, 415 kept, 0 broken, 8 paused".
- Undo, for each timer: lift its stop (`./pipe on family:<name>`), and the next `timers_guard.py run` starts it again; or
  `systemctl --user start <timer>`.
- Saved: about 6,400 CPU s per day on Archmagi, and no model tokens (none of the four started a model).

## The instructions and the wake

**Conclusion.** The Conductor's instructions spoke of the Maturation Pipeline as the way mods are built. They gave it
no reading of the HanSolo runs, so the Conductor had to run `fleet.py` by hand (about 38 s each time) or learned a run's needs
only when he asked.

**What changed.**
- `wake_screen.py` prints a `solo` reading in every wake (9323ef0137). It reads `~/hansolo/runs/<Run>-<stamp>/`. For
  each run it gives one line: running (written in the last 15 min), DONE or STOP in the last day, a walk request, or
  questions for him (`outbox/questions.md` or `outbox/FOR_HIM.md` not empty). It says so
  by name when the runs folder is missing. Test: `t_solo_reads_the_runs_needs` in `selftest_wake_screen.py` (red on the
  old code, green now).
- `CONDUCTOR.md` §Your work item 3: HanSolo and WholeGame build the mods, and the Conductor acts on the wake's `solo` lines.
  The Designer clause, the `maturation_context` card line, and "Walks, art reviews and design talks precede the
  pipeline" were removed (7d434aba1a, dadde86627).
- `hansolo.md` card, new §What to watch at each wake: DONE leads to the run's next step; a walk request goes to
  `WALKS_READY.md`; questions become cards; a STOP or silent run needs its cause; the run's `run.env` account must fit
  `./acct plan`; and WholeGame starts runs itself, so its inbox hears a change first.

**Measured, not changed: the wake carries 99,568 bytes of his unrecorded messages.** `seat_restart.py words --seat
CONDUCTOR` prints 108,180 bytes. Of that, "HIS TYPED MESSAGES WITH NO HOME" is 191 messages from 12-14 to 12-20,
printed again at every wake until each is recorded or released. `wake_words.py` states "No text cut and no count cap
anywhere", so the code stays. Proposal: the Conductor triages them once (`release-words <key> --why` or
`rimflow note`). That would cut about 25,000 tokens (99,568 bytes at about 4 bytes per token) from every wake.

## The clones

**Conclusion.** The clones are built for Pipeline runs, but HanSolo runs do not use them: HanSolo runs from its own
tools snapshot, and that snapshot is stale. Nothing was changed here. Deleting or rebuilding a tree that another run may
hold is not a call this run can check safely.

- MEASURED: the HanSolo tools snapshot `rm-167c4d363f-20261216-hsraid` (Archmagi `archmagi_env.sh` line 14) is 1914
  commits behind origin/main. `save_peek`, `log_since` and `capture_overlay` are not in it, yet `reviewer_tools.md`
  calls them landed. SteveDesktop has no current snapshot. No program refreshes the snapshots.
- MEASURED: about 55 GB of idle Pipeline `.det` clones on Archmagi (`~/rm/runs/clones`): RERUN_IGNITION_CERTIFICATE
  21 GB; RERUN_FLOWWORKS_CERTIFICATE 8.9 GB, with 5 uncommitted files; RERUN_GIMMESOMESLACK 8.7 GB;
  CALIBRATE_LOOK_JUDGE_BRIEFS 8.3 GB; DEPLOY_GAME_BUILD_TO_ARCHSMALL 7.9 GB. On SteveDesktop, about 41 GB: the WZOJ
  half-made checkout (14 GB) and its `.det` (2.1 GB), `hansolo_walk_signs` (27 GB, owner unknown), and
  `GRAFFITI_RANGE_REHEARSE.scratch` (7.4 GB).
- MEASURED: a helper launch spends a median of about 9 s on its clone, and 14–20 s more on ledger and pipeline steps
  (origin gate, card repair, router claim, preflight). HanSolo runs start with `--setting-sources project,local`, so
  the repo's 16 PreToolUse hooks (23–35 ms each) never run in them; helper clones run all 16.

## Proposals, and why each was not done here

- **A lean `rm-maturation-dispatch` tick, or a 5-minute interval** (saves up to about 11,000 CPU s per day). Not done:
  its tick also runs `seat_sync` on `~/rm/dispatch`, the clone every timer runs from, and ops_watch reads its lines.
  Stopping it would leave every timer on stale code. The fix is to move `seat_sync` to its own small timer first.
- **Slim `rm-door-reads-refresh`** (5 min -> 30 min, or skip Maturation-only tests; together about 126,000 CPU s per
  day). Not done: it runs at nice 15 with idle IO inside a 400% CPU quota, so it costs electricity, not tokens or
  waiting. Maturation-ish tests are about 17–25% of the selected-test seconds at publish (220 publishes in 48 h on
  SteveDesktop, median 24 s; 490 on Archmagi, median 13 s).
- **Operations incident runs on Sonnet, not Opus.** Not done: the model ladder is held only in `Agent_Policy.md`, and
  no reading shows that Sonnet answers a disk or timer incident as well.
- **Triage of his 191 unrecorded messages** (above): a Conductor act, not code.
- **Refresh the HanSolo tools snapshot, and add a make-snapshot script.** Not done: it changes the HanSolo repo and the
  tools that live runs read.
- **Delete the idle clones** (about 96 GB). Not done: first bundle FlowWorks' 5 uncommitted files, and learn who owns
  `hansolo_walk_signs`.
- **A `--solo` launch mode** for helpers that skips the pipeline steps (14–20 s) and the Pipeline-only hooks. Not done:
  it needs a boundary page first.
- **`selftest_detached_end_record.py` leaks real `rm-detached-rimmandrake-fake-end-formfault-*` units.** It is a test
  fault with a known fix, but it is outside this line's files.
- **`rm-pool-room`** (hourly, about 90 CPU s, `TARGET_RUNS=10`): ten warm runs suit Pipeline bursts; HanSolo needs fewer.
- **The `rm-probe-claim4-*` transient timers fail**: left for their owner.

## Spend

- This line started no model run, except two audit agents (the timer census and the clone audit) inside this run.
- The Operations role: 35 model launches in 48 h, about 56M raw and 6.6M weighted tokens (`weighted_v2`). Triggers:
  disk 8, timers 6, accounts 5, tip 3, others 13; none was Maturation, so none is cut.
- The restart at his send: a fresh window is about 85,000 tokens after its wake. Each of his messages past 150,000
  tokens now goes to a fresh window instead of growing one past 200,000 tokens.
