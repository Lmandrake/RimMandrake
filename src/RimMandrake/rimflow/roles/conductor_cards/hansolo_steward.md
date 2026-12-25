# HanSolo steward (the Conductor holds it since 2026-12-19)

The user moved HanSolo control from the Work Desktop agent to the Conductor at about 9:55 AM PST on 2026-12-19. Its
handoff is `D:\ClaudeWork\hansolo\steward_handoff.md`. Read this card before you chain a review or a fix pass.

## The chain

- The order is builder run, fresh review run, fix pass in the SAME builder folder, fresh review again. After
  the first review in which every bar passes, at most two more reviews run; then the mod waits for the user's walk with
  its open findings in `outbox/PARKED.md`. When the last review has a failing bar, or says that the walk cannot be
  walked, its fix pass comes before the walk, and `PARKED.md` says that no review has seen the fix
  (`ANYWAY="<reason>"` of `mk_review.sh` orders one). Never chain a review straight after a review. Enforced by:
  `~/hansolo/harness/lean.py` (`start` in `start_run.sh`; a reason in `concept/REVIEW_ANYWAY` lifts it).
- A fix pass is one batch. It takes EVERY open finding: every review's findings in the builder's `inbox/` (polish
  too) and everything the builder's own checks show. The builder fixes them all in one session, checks each itself,
  lists each closed in its `FINDINGS.md`, then ends. A fresh review runs only on that closed batch, never after a
  single fix. The user, 2026-12-19: "That's ridiculous! Yes, absolutely, fix ALL fixes in a batch, then end the
  fixer." Enforced by: `~/hansolo/harness/fix_batch.py` (`gate` in `solo_loop.sh` and `window_loop.sh` moves a DONE
  on an open batch aside; `check-review` in `start_run.sh` and `check` in the review scripts refuse a review of an
  open batch).
- A program takes each due step: `~/hansolo/harness/next_step.py`, on Archmagi, by `hansolo-next-step.timer` (every
  5 minutes). It makes and starts the fresh review of a DONE, and the fix pass of a finished review with the findings copied
  whole. It calls no model, and each start goes through `start_run.sh` and its gates. Do not make these starts by hand.
  A review runs on the machine whose game holds the walk save, also when the builder ran on the other machine.
- Nomad has first call on each fix pass (the user, 2026-12-22: "fix them here on Nomad"): the program waits one hour from the
  review's DONE. Claim a step with the command below before a person or a helper works on it; two hands cannot both get it.
  Enforced by: `~/hansolo/harness/next_step.py` (`claim`; a claim written in `steward_scripts/nomad_sweep_progress.md` counts too).
- Account: the program asks `account_watch.py --pick`. `run.env HANSOLO_CLAUDE_CONFIG_DIR` sets it for a run started by hand.

## The program's commands (on Archmagi, with python3: `~/hansolo/harness/next_step.py <verb>`)

- `look`: each mod's due step, reason and time; changes nothing. `step` does one tick now.
- `claim <Mod> fix|review --by <who> --why "..."` and `release <Mod> --by <who>`.
- `leave <Mod> --by <who> --why "..."`: no review of this DONE (the mod waits for his walk, or you decided that none is owed).
- `active <Mod>... --until <time> --by <who> --why "..."`: only these mods get a step (`active` prints, `active --all` ends).
- `off --why "..."` stops every start; `on` starts them again. Switch it on only on Archmagi.
- Its line is first under `solo` on the wake screen, and in `fleet.py --text`. Act on these words:
  - NOT TAKEN: the step needs a person; the cause is beside it (a run ended with no DONE, a walk save on a game of no known machine, a walk verdict).
  - REFUSED: a gate or an account said no; the line says when it tries again. Act when the same cause stands for an hour.
  - CLAIMED FOR OVER A DAY: ask the holder, then `release <Mod> --by <you> --anyway`.
  - FAILED, COULD NOT LOOK, NO TICK: repair the cause. None of them means "nothing due".
- It never starts a new concept or a run of kind helper (WholeGame, FirstLanding, Arms, Balance, DroidVoices, GeminiAudio).

A review that you must make by hand: `~/hansolo/harness/mk_review.sh` (usage at its top), then
`HANSOLO_MODEL_VAR=ANTHROPIC_DEFAULT_OPUS_MODEL fleet.py start <machine> <run>`. Watch with `fleet.py --text`.

## Standing constraints

- Never load over, touch or delete the user's walk saves: `Graffiti_0_3_*` on ArchBig, and
  `FLOWWORKS_0.2.0_WALK_REBUILT_20261214_100343` on Steve3.
- The start guard `land_fix.py --check-run` refuses when the About.xml, csproj and DLL versions disagree.
- A vault account a HanSolo run uses is kept off the machine's live login with `./acct line <acct> 100 --until-reset`.
- The user's open questions are in each builder's `outbox/questions.md`. Put them to him as cards when he has time;
  they block no run.
- The Solo Now page (`public_monitors.py`, https://www.myrandus.com/monitors/solo.html) is tokenless. The user wants
  the walk board first, and nothing on it that informs no decision of his.
