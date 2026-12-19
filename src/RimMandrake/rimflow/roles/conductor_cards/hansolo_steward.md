# HanSolo steward (the Conductor holds it since 2026-12-19)

The user moved HanSolo control from the Work Desktop agent to the Conductor at about 9:55 AM PST on 2026-12-19. Its
handoff is `D:\ClaudeWork\hansolo\steward_handoff.md`. Read this card before you chain a review or a fix pass.

## The chain

- The order is builder run, fresh review run, fix pass in the SAME builder folder, fresh review again. Repeat
  until a review finds only polish. Then the mod waits for the user's walk. Never chain a review straight after a
  review.
- After a review, a fault a player would mind goes to a fix pass. Polish only goes to the walk.
- Account: pick whichever account wastes no tokens before its reset; one account on SteveDesktop and one on
  Archmagi, or the same on both, as is easiest. `run.env HANSOLO_CLAUDE_CONFIG_DIR` sets it. Model per run is a
  free choice too (the scripts' Opus review and Fable builder are what was done, not a rule).

## How to chain (scripts: `D:\ClaudeWork\hansolo\steward_scripts\`; copy one and edit the names)

- New review (`md_rev24.sh`, `pyre_rev21.sh`, `fw_rev35.sh`): copy the builder's `mod/` and `concept/` into
  `runs/<Mod>ReviewNNN-<stamp>/`, and add these files:
  - `BUILDER_BAR_STATUS.md`, `PREVIOUS_FINDINGS_<n>.md` and `BUILDER_DONE.md`;
  - `CLAUDE.md` (the review brief), `GAMES.md`, and `run.env` with the chosen account.
  Then run `land_fix.py --check-run`. Pipe the script into `bash -s` on the run's machine, then run
  `HANSOLO_MODEL_VAR=ANTHROPIC_DEFAULT_OPUS_MODEL fleet.py start <machine> <run>`.
- Fix pass (`md_fix024.sh`): do these steps in order.
  1. Copy the review's `findings.md` and code notes into the builder's `inbox/`.
  2. Move the builder's `DONE` to `outbox/DONE_<ver>_<ts>.md`.
  3. Write `inbox/<ts>_steward_fix_pass_<ver>.md`. List the faults a player would mind first, then the cheap
     polish. Leave the user's questions alone. Name the version for About.xml AND the csproj, and add "never touch
     his Graffiti walk saves on ArchBig".
  4. Run `fleet.py start <machine> <builder run>` (HANSOLO_MODEL_VAR picks the model; none means the default).
- Watch with `fleetwatch.sh` (set W to the run names) or `fleet.py --text`.

## Standing constraints

- Never load over, touch or delete the user's walk saves: `Graffiti_0_3_*` on ArchBig, and
  `FLOWWORKS_0.2.0_WALK_REBUILT_20261214_100343` on Steve3.
- The start guard `land_fix.py --check-run` refuses when the About.xml, csproj and DLL versions disagree.
- A vault account a HanSolo run uses is kept off the machine's live login with `./acct line <acct> 100 --until-reset`.
- The user's open questions are in each builder's `outbox/questions.md`. Put them to him as cards when he has time;
  they block no run.
- The Solo Now page (`public_monitors.py`, https://www.myrandus.com/monitors/solo.html) is tokenless. The user wants
  the walk board first, and nothing on it that informs no decision of his.
