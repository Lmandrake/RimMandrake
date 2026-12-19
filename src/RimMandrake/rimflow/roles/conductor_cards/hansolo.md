# HanSolo operations (the Conductor's manual)

Read at every wake. Since 2026-12-19, HanSolo builds the mods and the Maturation Pipeline is stopped. Its machinery
stays in place, and it does not run. The Temporary Stops are in `./pipe show`, under "HanSolo replaces the Maturation
Pipeline". Maturation rules are in `design/RimMandrake/maturation_context.md`; read them only for Maturation work.
Grow this card: add each thing a HanSolo sitting teaches to "Learned in operation" below, in the same sitting.

## What HanSolo is

- One strong model (Fable 5.2 or Opus 5.5) builds one mod alone. Its world is small: the game, the bridge, build
  and deploy tools, the concept (`VISION.md`, `BARS.md`, `WORDS.md`) and its own notes. It gets no RimMandrake rules,
  ledger or role texts. Never copy them into a run (HanSolo `CLAUDE.md` §Keep the solo agent's world small).
- A run refines and does not simply finish. After DONE it waits for a review, a fix pass or a walk. It keeps going
  until it is told to stop.
- The user's pattern, quoted 2026-12-18: "build any newly comissioned work out fully, THEN review for each".

## Where things are

- Repo: `~/hansolo` on both machines. On Archmagi it is `/home/mandrake/hansolo`. On SteveDesktop it is a symlink to
  `~/rmbig/hansolo-home/hansolo`. Origin is `git@github.com:Lmandrake/HanSolo.git`, a private repo. Read it first:
  `README.md`, `SETUP.md`, `LESSONS.md`, `harness/RUN_FILES.md`. The repo is not RimMandrake, and it may move.
- Sync: `harness/sync_runs.py` (hansolo-sync.timer, every 10 min on both machines) commits each run folder and
  pushes `machine/<host>`. Archmagi merges the machine branches into main. State is in
  `~/.local/state/hansolo/sync.json`. Never hand-copy files into a clone (LESSONS §Steward traps).
- One run is one folder: `runs/<Topic>-<UTC stamp>/`. It holds `LABEL` ("SOLO: <mod or topic> <review|helper>"),
  `CLAUDE.md` (the brief), `concept/`, `mod/`, `PROGRESS.md`, `BAR_STATUS.md`, `inbox/`, `outbox/`, `metrics/`, and
  `run.env` (`HANSOLO_CLAUDE_CONFIG_DIR=~/.claude-accounts/<acct>` picks the account;
  `HANSOLO_CONTEXT_SOFT_TOKENS` sets the goodbye line).
- Pages, with no tokens spent: `D:\ClaudeWork\hansolo\HANSOLO_NOW.md` (one run, `now.py --out`),
  `D:\ClaudeWork\hansolo\WALKS_READY.md` (the owed walks, in order), and `HANSOLO_FLEET.md` (`fleet.py`). Another
  agent is building `solo.html`, the user's dashboard.

## The cycle of a mod

1. The concept: `concepts/<Mod>/` (VISION, BARS, WORDS), defined with the user (`claude --agent concept-definer`).
2. The builder run: `harness/new_run.sh <Mod> <Game...>`, then `harness/start_run.sh runs/<run>`. Archmagi runs need
   `source harness/archmagi_env.sh` first. The run builds until it writes `DONE` and `outbox/walk_request.md`.
3. The review run: a fresh Opus or Sonnet reviewer in a run folder `runs/<Mod>ReviewNNN-<stamp>/` with `KIND` set
   to `review`. A steward makes this folder by hand, with a brief that names the build and the previous findings. The
   reviewer checks every bar live and writes `outbox/findings.md` and `code_review_NNN.md`.
4. The fix pass: the steward puts `inbox/<stamp>_findings_review_NNN.md` and `<stamp>_steward_fix_pass_NNN+1.md`
   into the builder's inbox. The builder fixes, bumps the version, updates its walk request, and writes DONE.
5. Rule: fix a review's findings before any further review. Never start a review automatically after another review.
6. The walk: the user walks the build and gives a verdict (below). His verdict is the only check that counts in the
   end.
7. Close: when he accepts the build or orders the run closed, write `RUN_RESULT.md` and restore the games (SETUP §5).

## Commands (run from `~/hansolo`)

| need | command |
|---|---|
| every run on both machines | `python3 harness/fleet.py --text` (the `--watch 30` and `--json` options also work) |
| one run's state | `python3 harness/now.py --text <run>` (with `--out`, it writes HANSOLO_NOW.md, .html and .png) |
| start or stop on any machine | `python3 harness/fleet.py start\|stop <machine> <run>`; `tail <machine> <run> -f` |
| start or stop here | `harness/start_run.sh runs/<run>`; `harness/stop_run.sh runs/<run>` (it stops after the current session); a `STOP` file does the same |
| tell a run something | write the user's words, word for word, to `runs/<run>/inbox/<UTC stamp>_<short name>.md`; the run reads it at its next turn or session |
| a walk needed or ready? | `harness/walk.py status <run>` |
| a walk made on Archmagi | `harness/walk.py begin <run> --words "<his words>"`, then `harness/walk.py end <run> --verdict "<his words, exact>"` |
| a walk made on SteveDesktop, walked on Archmagi | `python3 harness/walk_port.py walk ~/hansolo/runs/<run>` (it copies the build, saves and mod list and starts the game); `walk.py end` restores the game; `walk_port.py status` or `restore <game>` if needed |
| the game locks | `python3 src/RimMandrake/rimflow/game_lock.py query all` (in bench); HanSolo claims through `harness/hs_game_lock.py` |

## Games and walks

- The Archmagi games are ArchBig (on C:) and ArchSmall (on D:); the SteveDesktop games are Steve1, Steve2 and Steve3.
  The user walks only on Archmagi. A run made on SteveDesktop is walked on Archmagi through `walk_port.py`.
- A review holds its game for hours. To free a game for a walk, ask the run through its inbox, or stop it with
  `stop_run.sh`. Never take a lock from a live holder.
- Before he arrives: read `WALKS_READY.md` and `walk.py status` for each run. Order the walks to need the fewest
  mod-list changes, and have the first walk loaded and in front when he sits down.
- His feedback on a game he is looking at goes to the builder's inbox, word for word, with his screenshot, not to the
  reviewer. If he gives a verdict during a held walk, run `walk.py end`; a plain inbox note does not end the hold.

## Learned in operation

- 2026-12-19: only one walk had ever been taken (Graffiti, 2026-12-17). The reviews of SharedWorkSpots, Graffiti,
  FlowWorks, Pyrelands and Moving Dunes ran 020-035 while the walks waited. Walks are now the bottleneck.
- 2026-12-19: a review run's game shows the reviewer's staged scene, which is not a walk. Name which run holds each
  game when he asks what he is looking at.
