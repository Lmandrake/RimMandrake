# HanSolo operations (the Conductor's manual)

Read at every wake. HanSolo builds the mods. Add what a sitting
teaches to "Learned" below. Detail goes in the `~/hansolo` docs, its pointer here (limit: 5000 characters,
`src/RimMandrake/rimflow/selftest_conductor_cards.py`).

## What it is

- One model (Fable 5.2 or Opus 5.6) builds one mod alone. Its world is small: the game, the bridge, the tools, the
  concept (`VISION.md`, `BARS.md`, `WORDS.md`) and its own notes. Never copy RimMandrake rules or state into a run.
- Build new work fully, then review it.

## Where things are

- Repo: `~/hansolo` on both machines, origin `Lmandrake/HanSolo` (private). Read `README.md`, `SETUP.md`.
- `harness/sync_runs.py` commits and pushes the run folders every 10 min on both machines. Never hand-copy files
  into a clone.
- A run is `runs/<Topic>-<UTC stamp>/` (its files: `harness/RUN_FILES.md`). `CLAUDE.md` is its brief;
  `HANSOLO_CLAUDE_CONFIG_DIR` in `run.env` sets its account. `harness/carry.py` gives a stopped run to Gemini now, or to
  Claude after a reset (`RUN_FILES.md` §Gemini sessions).
- Pages: `D:\ClaudeWork\hansolo\HANSOLO_NOW.md`, `WALKS_READY.md`.

## The cycle

1. Concept: `concepts/<Mod>/`, made with the user; an Opus or Sonnet helper writes its one-page `GUIDE.md`
   (SETUP §2). Never tell a run to read a design whole.
   Enforced by: `~/hansolo/harness/guide_page.py`.
2. Builder run: `harness/new_run.sh <Mod> <Game...>`, then `harness/start_run.sh runs/<run>` (on Archmagi, source
   `harness/archmagi_env.sh` first). The run writes `DONE` and `outbox/walk_request.md`.
3. Review run, then fix pass: read `hansolo_steward.md` first. A fresh reviewer checks every bar live; one batch
   closes EVERY open finding before the next review. Enforced by: `~/hansolo/harness/fix_batch.py`.
4. Walk: the user's verdict is the only check that counts.
5. Close: write `RUN_RESULT.md` and restore the games (SETUP §5).
6. Passed: run `diff -rq <run>/mod/<Mod> <the mod in src>`; carry each picture and `texPath` that only `src` holds
   into the run's copy, else the landing deletes it. Then land the build; write its walk in `src/big_mods.json`
   (`design/MOD_CONSOLIDATION_PLAN.md`). Enforcement: none, a landing is a copy made by hand.

## What to watch at each wake

The `solo` lines name each run's need: `harness/next_step.py` starts a DONE's next step; a walk request goes into `WALKS_READY.md`;
his questions (`outbox/questions.md`, WholeGame's `FOR_HIM.md`) go to him as cards; a STOP or a silent run gets its
cause read; each `run.env` account fits `./acct plan`. WholeGame starts runs itself: tell its inbox first.

## Commands (from `~/hansolo`)

- All runs: `harness/fleet.py --text`. One run: `harness/now.py --text <run>`.
- Start or stop: `fleet.py start|stop <machine> <run>`; here `harness/stop_run.sh runs/<run>` (after the session).
- Tell a run something: write the user's exact words to `runs/<run>/inbox/<UTC stamp>_<name>.md`.
  Write it on the run's own machine (`fleet.py --text`). For a DONE run, move `DONE` to `outbox/`
  and start it. Enforcement: none, any hand can write an inbox.
- Walk: run `walk.py status <run>`, then `walk.py begin <run> --words "..."`, then
  `walk.py end <run> --verdict "<exact words>" --missed "<what the review missed>"`.
- A walk made on Guardian: `harness/walk_port.py walk ~/hansolo/runs/<run>`. `walk.py end` restores the
  game; by hand: `walk_port.py status` and `restore <game>`.
- Locks: `game_lock.py query all`.
- Six lean guards (his card, 2026-12-21), `harness/lean.py --help`. A run's `outbox/PARKED.md` means: no more
  reviews, his walk next. Give his answer on a game-wide line by `lean.py word <concept> "<his words>" [--no]`.

## Games and walks

- Every walk follows `~/hansolo/SOLOWALK.md`, fresh-read before he sees it: intent and bar-level capabilities, never
  fixes or tickets; a board, four map regions, numbered stations. Enforced by: `~/hansolo/harness/walk.py` (the plan's
  form) and the walk's fresh reader (intent).
- His walk message carries the output of `harness/walk.py brief <run>`, never a hand-written summary.
  Enforcement: none, the message is the Conductor's own text.
- Tools feed and water walk and test crews (`provision.py`); a hunger test opts out. Enforced by:
  `src/RimMandrake/Utils/selftest_provision.py`.
- The user walks on ArchBig (C:) and ArchSmall (D:) only; walks come over from Steve1-4 by `walk_port.py`.
- A review holds its game for hours. Free it by the run's inbox or `stop_run.sh`; never take a live lock.
- Before he sits down: order walks for the fewest mod-list changes; the first is loaded and in front.
- His feedback on a game goes to the builder's inbox, word for word, with his screenshot.

## Learned

- `walk.py begin` on a stopped game loads nothing later. Launch with `game_instance.py launch <Game> --wait
  --despite-hold ".." --front ".."`, then load the save by `walk.bridge(...)` (`rimworld/load_game_ready`).
- Guardian's meters: `readings_from` in `~/.claude-accounts/account_usage.json`.
- A run drives only its own machine's games. `harness/shared_queue.py look` reads both queues; `move
  <run> --to <Game> --apply` moves a starved run (README).
