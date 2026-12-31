# HanSolo steward (the Conductor holds it since 2026-12-19)

Its first handoff: `D:\ClaudeWork\hansolo\steward_handoff.md`. Read this card before you chain a review or a fix pass.

## The chain

- The order is builder run, fresh review run, fix pass in the SAME builder folder, fresh review again. After
  the first review in which every bar passes, at most two more reviews run; then the mod waits for the user's walk with
  its open findings in `outbox/PARKED.md`. A last review with a failing bar, or a walk that cannot be walked, gets its fix
  pass first (`ANYWAY="<reason>"` of `mk_review.sh` orders one more review). Never chain a review straight after a review. Enforced by:
  `~/hansolo/harness/lean.py` (`start` in `start_run.sh`; a reason in `concept/REVIEW_ANYWAY` lifts it).
- A fix pass is one batch. It takes EVERY open finding: every review's findings in the builder's `inbox/` (polish
  too) and what the builder's own checks show. The builder fixes and checks them all in one session and lists each closed in
  its `FINDINGS.md`. A fresh review runs only on that closed batch. Enforced by: `~/hansolo/harness/fix_batch.py` (`gate`
  moves a DONE on an open batch aside; `check-review` in `start_run.sh` refuses its review).
- A program takes each due step: `~/hansolo/harness/next_step.py`, on Archmagi, by `hansolo-next-step.timer` (every
  5 minutes): the fresh review of a DONE, and the fix pass of a finished review. Do not make these starts by hand.
  A review runs on the machine whose game holds the walk save.
- An order of the user to several builders: `harness/build_queue.py add` (usage at its top), the most wanted first; the same
  tick starts each when a machine has room, and `look` says what waits. Enforced by: `build_queue.py`.
- Nomad has first call on each fix pass (the user, 2026-12-22: "fix them here on Nomad"): the program waits one hour from the
  review's DONE. Claim a step with the command below before a person or a helper works on it.
  Enforced by: `next_step.py` (`claim`; a claim written in `steward_scripts/nomad_sweep_progress.md` counts too).
- A claim with no sign of work for a day is released; a HANSOLO NEXT STEP line in your log names it. A sign: a commit of the
  run's own pages (`FINDINGS.md`, `NOTES.md`), the same `claim` again, or the holder's line in the claim file.
- The active list says who goes first. A machine with room that no active mod can use (load line, a free game) takes the due step
  that waits longest. To keep a mod out, use `leave` or a claim. Enforced by: `next_step.py` (`spare`).
- A machine, game or account idle for an hour beside a due step gives one NEEDS CONDUCTOR (next_step.py) line: act on it.
  `rm-idle-assets.timer` stays off (his order, 2026-12-19).
- Account: the program asks `account_watch.py --pick`. `run.env HANSOLO_CLAUDE_CONFIG_DIR` sets it for a run started by hand.

## The program's commands (on Archmagi, with python3: `~/hansolo/harness/next_step.py <verb>`)

- `look`: each mod's due step, reason and time; changes nothing. `step` does one tick now.
- `claim <Mod> fix|review --by <who> --why "..."` and `release <Mod> --by <who>`.
- `leave <Mod> --by <who> --why "..."`: no review of this DONE (the mod waits for his walk, or you decided that none is owed).
- `active <Mod>... --until <time> --by <who> --why "..."`: these mods go first (`active` prints, `active --all` ends).
- `off --why "..."` stops every start; `on` starts them again. Switch it on only on Archmagi.
- Its line is first under `solo` on the wake screen:
  - NOT TAKEN: the step needs a person; the cause is beside it (no DONE, a walk save on an unknown game, a walk verdict).
  - REFUSED: a gate or an account said no; the line says when it tries again. Act when the same cause stands for an hour.
  - CLAIMED FOR OVER A DAY: its holder still shows work. `release <Mod> --by <you> --anyway` ends it.
  - FAILED, COULD NOT LOOK, NO TICK: repair the cause. None of them means "nothing due".
- It never starts a new concept or a run of kind helper (WholeGame, FirstLanding, Arms, Balance, DroidVoices, GeminiAudio).

A review that you must make by hand: `~/hansolo/harness/mk_review.sh` (usage at its top), then
`HANSOLO_MODEL_VAR=ANTHROPIC_DEFAULT_OPUS_MODEL fleet.py start <machine> <run>`. Watch with `fleet.py --text`.

## Standing constraints

- Never load over, touch or delete the user's walk saves: `Graffiti_0_3_*` on ArchBig, and
  `FLOWWORKS_0.2.0_WALK_REBUILT_20261214_100343` on Steve3.
- The start guard `land_fix.py --check-run` refuses when the About.xml, csproj and DLL versions disagree.
- A vault account a HanSolo run uses is kept off the machine's live login with `./acct line <acct> 100 --until-reset`.
- The user's open questions (each builder's `outbox/questions.md`) go to him as cards; they block no run.
- The Solo Now page (`public_monitors.py`, https://www.myrandus.com/monitors/solo.html) is tokenless. The user wants
  the walk board first, and only what informs his decisions.
