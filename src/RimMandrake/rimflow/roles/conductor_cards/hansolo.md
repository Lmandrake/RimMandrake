# HanSolo operations (the Conductor's manual)

Read at every wake. Add what a sitting teaches to "Learned" below; detail goes in the `~/hansolo` docs (limit here:
5000 characters, `selftest_conductor_cards.py`).

## What it is

- One model (Fable 5.2 or Opus 5.6) builds one mod alone. Its world is small: the game, the bridge, the tools, the
  concept (`VISION.md`, `BARS.md`, `WORDS.md`) and its own notes. Never copy RimMandrake rules or state into a run.

## Where things are

- Repo: `~/hansolo` on both machines, origin `Lmandrake/HanSolo` (private). Read `README.md`, `SETUP.md`.
- `harness/sync_runs.py` commits and pushes the run folders every 10 min on both machines. Never hand-copy files
  into a clone.
- A run is `runs/<Topic>-<UTC stamp>/` (its files: `harness/RUN_FILES.md`). `CLAUDE.md` is its brief;
  `HANSOLO_CLAUDE_CONFIG_DIR` in `run.env` sets its account. `harness/carry.py` gives a stopped run to Gemini now, or to
  Claude after a reset (`RUN_FILES.md` §Gemini sessions).
- Pages in `D:\ClaudeWork\hansolo`: `HANSOLO_NOW.md`, `WALKS_READY.md`.

## The cycle

1. Concept: `concepts/<Mod>/`, made with the user; an Opus or Sonnet helper writes its one-page `GUIDE.md`
   (SETUP §2). No run reads a design whole.
   Enforced by: `harness/guide_page.py`.
2. Builder run: `harness/new_run.sh <Mod> <Game...>`, then `harness/start_run.sh runs/<run>` (on Archmagi, source
   `harness/archmagi_env.sh` first). The run writes `DONE` and `outbox/walk_request.md`.
3. Review run, then fix pass: read `hansolo_steward.md` first. A fresh reviewer checks every bar live; one batch
   closes EVERY open finding before the next review. Enforced by: `~/hansolo/harness/fix_batch.py`.
4. Walk: the user's verdict is the only check that counts.
5. Close: write `RUN_RESULT.md` and restore the games (SETUP §5). No HanSolo run of a passed mod starts again; a bug
   or compatibility fault is one direct fix. Enforced by: `~/hansolo/harness/lean.py closed` (`--bug` opens it).
6. Passed: `diff -rq <run>/mod/<Mod> <src mod>`; carry art and `texPath` only src holds into the run's copy,
   else they are lost. Land; write its walk in `src/big_mods.json` (`design/MOD_CONSOLIDATION_PLAN.md`).
   Enforcement: none, a hand copy.

## What to watch at each wake

The `solo` lines name each run's need: `harness/next_step.py` starts a DONE's next step; a walk request goes into `WALKS_READY.md`;
his questions (`outbox/questions.md`, WholeGame's `FOR_HIM.md`) go to him as cards; a STOP or a silent run gets its
cause read; each `run.env` account fits `./acct plan`. WholeGame starts runs itself: tell its inbox first.

## Commands (from `~/hansolo`)

- All runs: `harness/fleet.py --text`. One run: `harness/now.py --text <run>`.
- Start or stop: `fleet.py start|stop <machine> <run>`; here `harness/stop_run.sh runs/<run>` (after the session).
- Tell a run something: write his exact words to `runs/<run>/inbox/<UTC stamp>_<name>.md`.
  Write it on the run's own machine. For a DONE run, move `DONE` to `outbox/`, start it. Enforcement: none, a hand act.
- Walk: run `walk.py status <run>`, then `walk.py begin <run> --words "..."`, then
  `walk.py end <run> --verdict "<exact words>" --missed "<what the review missed>"`.
- A walk made on Guardian: `harness/walk_port.py walk ~/hansolo/runs/<run>`. `walk.py end` restores the
  game; by hand: `walk_port.py status` and `restore <game>`.
- Lean guards: `harness/lean.py --help`. A run's `outbox/PARKED.md` means: no more
  reviews, his walk next. Give his answer on a game-wide line by `lean.py word <concept> "<his words>" [--no]`.

## Games and walks

- Every walk follows `~/hansolo/SOLOWALK.md`, fresh-read before he sees it: intent and bar-level capabilities, never
  fixes or tickets; a board, four map regions, numbered stations. Enforced by: `~/hansolo/harness/walk.py` (the plan's
  form) and its fresh reader (intent).
- His walk message carries the output of `harness/walk.py brief <run>`, never a hand-written summary.
  Enforcement: none, it is free text.
- Tools feed and water walk and test crews (`provision.py`); a hunger test opts out. Enforced by:
  `src/RimMandrake/Utils/selftest_provision.py`.
- The user walks on ArchBig (C:) and ArchSmall (D:) only; walks come over from Steve1-4 by `walk_port.py`.
- Free a review's game by the run's inbox or `stop_run.sh`; never take a live lock.
- Before he sits down: fewest mod-list changes; the first loaded, in front.
- His feedback goes to the builder's inbox, word for word, with his screenshot.

## Learned

- `walk.py begin` on a stopped game loads nothing later. Launch with `game_instance.py launch <Game> --wait
  --despite-hold ".." --front ".."`, then load the save by `walk.bridge(...)` (`rimworld/load_game_ready`).
- Guardian's meters: `readings_from` in `~/.claude-accounts/account_usage.json`.
- A run drives only its own machine's games. `harness/shared_queue.py look` reads both queues; `move
  <run> --to <Game> --apply` moves a starved run (README).
