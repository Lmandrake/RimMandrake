# HanSolo operations (the Conductor's manual)

Read at every wake. Since 2026-12-19, HanSolo builds the mods and the Maturation Pipeline is stopped. Its machinery
stays in place, and it does not run (the Temporary Stops are in `./pipe show`). Maturation rules are in
`design/RimMandrake/maturation_context.md`. Add what each HanSolo sitting teaches to "Learned" below.

## What it is

- One model (Fable 5.2 or Opus 5.5) builds one mod alone. Its world is small: the game, the bridge, the tools, the
  concept (`VISION.md`, `BARS.md`, `WORDS.md`) and its own notes. Never copy RimMandrake rules or state into a run.
- A run refines and does not simply finish. It runs until it is told to stop.
- The user, 2026-12-18: "build any newly comissioned work out fully, THEN review for each".

## Where things are

- Repo: `~/hansolo` on both machines (a symlink to `~/rmbig/hansolo-home/hansolo` on SteveDesktop). Origin is
  `Lmandrake/HanSolo`, a private repo. Read its `README.md`, `SETUP.md`, `LESSONS.md` and `harness/RUN_FILES.md`.
- `harness/sync_runs.py` commits and pushes the run folders every 10 min on both machines. Never hand-copy files
  into a clone.
- A run is `runs/<Topic>-<UTC stamp>/`: `LABEL`, `CLAUDE.md` (the brief), `concept/`, `mod/`, `PROGRESS.md`,
  `BAR_STATUS.md`, `inbox/`, `outbox/`, `metrics/`, `run.env` (`HANSOLO_CLAUDE_CONFIG_DIR` sets the account).
- Pages: `D:\ClaudeWork\hansolo\HANSOLO_NOW.md`, `WALKS_READY.md` (the owed walks, in order), and the `fleet.py`
  page.

## The cycle

1. Concept: `concepts/<Mod>/`, made with the user.
2. Builder run: `harness/new_run.sh <Mod> <Game...>`, then `harness/start_run.sh runs/<run>` (on Archmagi, source
   `harness/archmagi_env.sh` first). The run writes `DONE` and `outbox/walk_request.md`.
3. Review run: `runs/<Mod>ReviewNNN-<stamp>/`, made by hand, with `KIND` set to `review`. A fresh Opus or Sonnet
   reviewer checks every bar live and writes `outbox/findings.md`.
4. Fix pass: findings and a fix-pass note go into the builder's `inbox/`. One batch: it fixes EVERY open finding, closes
   each in `FINDINGS.md`, bumps the version and ends. A review runs only on a closed batch (`hansolo_steward.md`).
   Enforced by: `~/hansolo/harness/fix_batch.py`.
5. Walk: the user's verdict is the only check that counts.
   A walk shows the mod's intent and bar-level capabilities, each station a scenario where he sees one happen and
   how it works. No station confirms a fix or ticket (review does that); decide lines ask intent only (SOLOWALK.md).
   Enforcement: none, intent-level is a reading judgement (the walk's fresh reader).
   A walk is a showcase of the dream, not tests.
6. Close: write `RUN_RESULT.md` and restore the games (SETUP §5).

## What to watch at each wake

- The wake screen's `solo` lines: runs writing now, DONE and STOP of the last day, walk requests, his questions.
  They are read from the run folders (both machines' runs, synced every 10 min). The whole fleet: `fleet.py --text`.
- WholeGame (`runs/WholeGame-*`) chooses and starts Solo runs itself. Its `outbox/FOR_HIM.md` is the page he reads;
  a STOP in its folder means it ends after its session. Do not start runs on lines it owns without its inbox knowing.
- The Maturation Pipeline's wake lines (EACH MOD NOW, `./pipe show`) speak of the stopped Pipeline; read them only
  for Maturation work (`design/RimMandrake/maturation_context.md`).

## Commands (from `~/hansolo`)

- All runs: `~/hansolo/harness/fleet.py --text`. One run: `~/hansolo/harness/now.py --text <run>`.
- Start or stop on any machine: `fleet.py start|stop <machine> <run>`. Stop here: `harness/stop_run.sh runs/<run>`
  (it stops after the current session).
- Tell a run something: write the user's words, word for word, to `runs/<run>/inbox/<UTC stamp>_<name>.md`.
- Walk: run `walk.py status <run>`, then `walk.py begin <run> --words "..."`, then
  `walk.py end <run> --verdict "<exact words>"`.
- A walk made on SteveDesktop: `~/hansolo/harness/walk_port.py walk ~/hansolo/runs/<run>`. `walk.py end` restores the
  game; for a manual restore, use `walk_port.py status` and `restore <game>`.
- Locks: `game_lock.py query all` (bench).

## Games and walks

- Every walk follows `~/hansolo/SOLOWALK.md`: in-game board (capabilities ACCEPTED/WORKING/FUTURE, passes, decide,
  issues) and numbered station signs, from the run's `outbox/walk_plan.json`, fresh-read before he sees it.

- The user walks on ArchBig (C:) and ArchSmall (D:) only. Steve1-3 build and review, and their walks come over by
  `walk_port.py`.
- A review holds its game for hours. Free a game by asking the run through its inbox or by `stop_run.sh`; never take
  a live lock.
- Before he sits down: order the walks to need the fewest mod-list changes, and have the first one loaded and in
  front.
- His feedback on a game goes to the builder's inbox, word for word, with his screenshot.

## Learned

- 2026-12-19: one walk ever (Graffiti, 2026-12-17), while reviews ran 020-035. Walks are the bottleneck.
- 2026-12-19: a game held by a review shows the reviewer's scene, which is not a walk. Name each game's holder.
- 2026-12-19: the Conductor is the steward now (it was the Work Desktop agent); read `hansolo_steward.md` before
  a review or fix pass. To let a run finish its phase and start nothing after: `fleet.py stop <machine> <run>`.
- 2026-12-19: `walk.py begin` on a stopped game loads nothing later. Launch with `game_instance.py launch <Game> --wait
  --despite-hold ".." --front ".."`, then load the save by `walk.bridge(...)` (`rimworld/load_game_ready`).
- 2026-12-19: SteveDesktop's meters: `readings_from` in `~/.claude-accounts/account_usage.json`.
