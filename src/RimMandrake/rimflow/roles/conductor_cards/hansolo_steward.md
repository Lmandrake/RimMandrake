# HanSolo steward (the Conductor holds it since 2026-12-19)

The user moved HanSolo control from the Work Desktop agent to the Conductor at about 9:55 AM PST on 2026-12-19. Its
handoff is `D:\ClaudeWork\hansolo\steward_handoff.md`. Read this card before you chain a review or a fix pass.

## The chain

- The order is builder run, fresh review run, fix pass in the SAME builder folder, fresh review again. After
  the first review in which every bar passes, at most two more reviews run; then the mod waits for the user's walk with
  its open findings in `outbox/PARKED.md`. Never chain a review straight after a review. Enforced by:
  `~/hansolo/harness/lean.py` (`start` in `start_run.sh`; a reason in `concept/REVIEW_ANYWAY` lifts it).
- A fix pass is one batch. It takes EVERY open finding: every review's findings in the builder's `inbox/` (polish
  too) and everything the builder's own checks show. The builder fixes them all in one session, checks each itself,
  lists each closed in its `FINDINGS.md`, then ends. A fresh review runs only on that closed batch, never after a
  single fix. The user, 2026-12-19: "That's ridiculous! Yes, absolutely, fix ALL fixes in a batch, then end the
  fixer." Enforced by: `~/hansolo/harness/fix_batch.py` (`gate` in `solo_loop.sh` and `window_loop.sh` moves a DONE
  on an open batch aside; `check-review` in `start_run.sh` and `check` in the review scripts refuse a review of an
  open batch).
- Nomad has first call on each fix pass (the user, 2026-12-22: "fix them here on Nomad"). Read
  `steward_scripts/nomad_sweep_progress.md` and write a claim there before any start. Start a fix pass here only when no
  claim of Nomad stands one hour after the review's DONE. Enforcement: none, two machines write one text file.
- Account: pick whichever account wastes no tokens before its reset; one account on Guardian and one on
  Archmagi, or the same on both, as is easiest. `run.env HANSOLO_CLAUDE_CONFIG_DIR` sets it. Model per run is a
  free choice too (the scripts' Opus review and Fable builder are what was done, not a rule).

## How to chain (scripts: `D:\ClaudeWork\hansolo\steward_scripts\`; copy one and edit the names)

- New review (`gr_rev038.sh`, `sws_rev038.sh`, `fw_rev37.sh`): copy the builder's `mod/` and `concept/` into
  `runs/<Mod>ReviewNNN-<stamp>/`, and add these files:
  - `BUILDER_BAR_STATUS.md`, `PREVIOUS_FINDINGS_<n>.md` and `BUILDER_DONE.md`;
  - `KIND` (the word `review`), `CLAUDE.md` (the review brief; findings go to `outbox/findings.md`), `GAMES.md` (two games, or `only: <why>` on the line), and `run.env` with the chosen account;
  - `concept/BUILDER_RUN` (the builder run's folder name), which `start_run.sh` needs to check the batch closed.
  The brief asks the reviewer to give every finding its own `## <ID>.` heading, earlier findings that still hold
  included: the builder closes each finding by its heading. Then run `land_fix.py --check-run`. Pipe the script into `bash -s` on the run's machine, then run
  `HANSOLO_MODEL_VAR=ANTHROPIC_DEFAULT_OPUS_MODEL fleet.py start <machine> <run>`.
- Fix pass (`gr_fix039.sh`, `sws_fix039.sh`): do these steps in order.
  1. Copy the review's `findings.md` and code notes into the builder's `inbox/`.
  2. Move the builder's `DONE` to `outbox/DONE_<ver>_<ts>.md`.
  3. Write `inbox/<ts>_steward_fix_pass_<ver>.md`. List the faults a player would mind first, then the polish: the
     builder fixes all of them in this one batch and keeps each in `FINDINGS.md`. Leave the user's questions alone. Name the version for About.xml AND the csproj, and add "never touch
     his Graffiti walk saves on ArchBig".
  4. Run `fleet.py start <machine> <builder run>` (HANSOLO_MODEL_VAR picks the model; with none, a run goes on with the model it had:
     `~/hansolo/harness/run_model.py`).
- Watch with `fleetwatch.sh` (set W to the run names) or `fleet.py --text`.

Enforced by: `~/hansolo/harness/land_fix.py` (`--check-run`) and `~/hansolo/harness/fix_batch.py` (`check-review`).

## Standing constraints

- Never load over, touch or delete the user's walk saves: `Graffiti_0_3_*` on ArchBig, and
  `FLOWWORKS_0.2.0_WALK_REBUILT_20261214_100343` on Steve3.
- The start guard `land_fix.py --check-run` refuses when the About.xml, csproj and DLL versions disagree.
- A vault account a HanSolo run uses is kept off the machine's live login with `./acct line <acct> 100 --until-reset`.
- The user's open questions are in each builder's `outbox/questions.md`. Put them to him as cards when he has time;
  they block no run.
- The Solo Now page (`public_monitors.py`, https://www.myrandus.com/monitors/solo.html) is tokenless. The user wants
  the walk board first, and nothing on it that informs no decision of his.
