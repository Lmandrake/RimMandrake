# HanSolo operations (the Conductor's manual)

Read at every wake. HanSolo builds the mods; the Maturation Pipeline is stopped (`./pipe show`). Add what a sitting
teaches to "Learned" below.

## What it is

- One model (Fable 5.2 or Opus 5.6) builds one mod alone. Its world is small: the game, the bridge, the tools, the
  concept (`VISION.md`, `BARS.md`, `WORDS.md`) and its own notes. Never copy RimMandrake rules or state into a run.
- Build new work out fully, then review it.

## Where things are

- Repo: `~/hansolo` on both machines (on Guardian a symlink to `~/rmbig/hansolo-home/hansolo`), origin
  `Lmandrake/HanSolo` (private). Read its `README.md`, `SETUP.md`, `harness/RUN_FILES.md`.
- `harness/sync_runs.py` commits and pushes the run folders every 10 min on both machines. Never hand-copy files
  into a clone.
- A run is `runs/<Topic>-<UTC stamp>/`: `LABEL`, `CLAUDE.md` (the brief), `concept/`, `mod/`, `PROGRESS.md`,
  `BAR_STATUS.md`, `inbox/`, `outbox/`, `metrics/`, `run.env` (`HANSOLO_CLAUDE_CONFIG_DIR` sets the account).
- Pages: `D:\ClaudeWork\hansolo\HANSOLO_NOW.md`, `WALKS_READY.md` (the owed walks, in order).

## The cycle

1. Concept: `concepts/<Mod>/`, made with the user; an Opus or Sonnet helper writes its one-page `GUIDE.md`
   (SETUP §2). Never tell a run to read a design whole.
   Enforced by: `~/hansolo/harness/guide_page.py`.
2. Builder run: `harness/new_run.sh <Mod> <Game...>`, then `harness/start_run.sh runs/<run>` (on Archmagi, source
   `harness/archmagi_env.sh` first). The run writes `DONE` and `outbox/walk_request.md`.
3. Review run: `runs/<Mod>ReviewNNN-<stamp>/`, made by hand, with `KIND` set to `review`. A fresh
   reviewer checks every bar live and writes `outbox/findings.md`.
4. Fix pass: findings and a fix-pass note go into the builder's `inbox/`. One batch closes
   EVERY open finding before the next review (`hansolo_steward.md`).
   Enforced by: `~/hansolo/harness/fix_batch.py`.
5. Walk: the user's verdict is the only check that counts.
   A walk shows the mod's intent and bar-level capabilities, one scenario a station; no station confirms a fix or
   ticket; decide lines ask intent only (SOLOWALK.md).
   Enforcement: none, intent-level is a reading judgement (the walk's fresh reader).
6. Close: write `RUN_RESULT.md` and restore the games (SETUP §5).

## What to watch at each wake

The wake's `solo` lines name each run's need: a DONE gets its next step; a walk request goes into `WALKS_READY.md`;
his questions (`outbox/questions.md`, WholeGame's `FOR_HIM.md`) go to him as cards; a STOP or a silent run gets its
cause read; each `run.env` account fits `./acct plan`. WholeGame starts runs itself: tell its inbox first.

## Commands (from `~/hansolo`)

- All runs: `~/hansolo/harness/fleet.py --text`. One run: `~/hansolo/harness/now.py --text <run>`.
- Start or stop: `fleet.py start|stop <machine> <run>`; here `harness/stop_run.sh runs/<run>` (after the session).
- Tell a run something: write the user's words, word for word, to `runs/<run>/inbox/<UTC stamp>_<name>.md`.
  Write it on the run's own machine (`fleet.py --text`). For a DONE run, move `DONE` to `outbox/`
  and start it. Enforcement: none, any hand can write an inbox.
- Walk: run `walk.py status <run>`, then `walk.py begin <run> --words "..."`, then
  `walk.py end <run> --verdict "<exact words>" --missed "<what the review missed>"`.
- A walk made on Guardian: `~/hansolo/harness/walk_port.py walk ~/hansolo/runs/<run>`. `walk.py end` restores the
  game; for a manual restore, use `walk_port.py status` and `restore <game>`.
- Locks: `game_lock.py query all` (bench).
- Six lean guards (his card, 2026-12-21), `~/hansolo/harness/lean.py --help`. A run's `outbox/PARKED.md` means: no more
  reviews, his walk next. Give his answer on a game-wide line by `lean.py word <concept> "<his words>" [--no]`.

## Games and walks

- Every walk follows `~/hansolo/SOLOWALK.md` (board, station signs, `outbox/walk_plan.json`), fresh-read before he
  sees it.
- A walk map has four regions (variations, builds, edge cases, nominal), and its stations are numbered region by
  region from the upper left. Enforced by: `~/hansolo/harness/walk.py signs --check` (solowalk_v2).
- His walk message carries `~/hansolo/harness/walk.py brief <run>` as it prints (what he decides, which stations to
  look at), never a hand-written summary of the board. Enforcement: none, the message is the Conductor's own text;
  the brief verb makes the right message one command.
- Tools feed and water walk and test crews (`provision.py`); a hunger test opts out. Enforced by:
  `src/RimMandrake/Utils/selftest_provision.py`.
- The user walks on ArchBig (C:) and ArchSmall (D:) only; walks come over from Steve1-3 by `walk_port.py`.
- A review holds its game for hours. Free it through the run's inbox or `stop_run.sh`; never take a live lock.
- Before he sits down: order walks for the fewest mod-list changes; the first is loaded and in front.
- His feedback on a game goes to the builder's inbox, word for word, with his screenshot.

## Learned

- Read `hansolo_steward.md` before a review or fix pass. To end a run after its phase:
  `fleet.py stop <machine> <run>`.
- 2026-12-19: `walk.py begin` on a stopped game loads nothing later. Launch with `game_instance.py launch <Game> --wait
  --despite-hold ".." --front ".."`, then load the save by `walk.bridge(...)` (`rimworld/load_game_ready`).
- Guardian's meters: `readings_from` in `~/.claude-accounts/account_usage.json`.
