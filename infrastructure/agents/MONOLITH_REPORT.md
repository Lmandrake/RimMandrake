# Monolith report: work order stopped, chunks released, asking for cleanup direction

The user, Dec 28 2026 (via Nomad): "stop this activity. We are reconsidering yout assignments." Then: "Please clean up
the work we accidentally just started on you today. We're changing it now. Release those tickets. Then examine what's
left here and tell Conductor about it and ask for direction on how to clean it up. We'll get you clean before you take
up ANY new work, ok?"

## Stopped and released

- `MONOLITH_WORK_ORDER.md`: all seven chunks are **released, none started**. No build, no agent, no commit came from them.
  The seven empty HanSolo clones made for them (`/Users/mandrake/ClaudeWork/rimmandrake/monolith-order-20261228/`)
  are being deleted.
- The three half-done items of `MONOLITH_HANDOFF_202612280803` are **released by Monolith**: `HANSOLO_19_PASSES_LIVE_CHECKS`,
  `HANSOLO_FLOWWORKS_TEXT_DEPLOY`, `HANSOLO_MONOLITH_STALE_RUN_EDITS`. They are handoff bullets, not Lodestar tickets
  (`ticket.py show` knows none of them), so there was no ticket to close; take them back into the Conductor's pool.
- Monolith holds no claim, run, game lock or worker: no `solo_loop` or `claude -p` process runs here [measured].

## What is left on Monolith [measured, Dec 28 ~3 PM PST]

- **`/Users/mandrake/dev/HanSolo`, the main checkout, is the dirty one.** HEAD `11faffe3f1` (Dec 26), 4218 commits
  behind origin/main; its one local commit has the same subject as origin's `7c7d6a8e2e` and `d5d350bbd0` (a rebased
  copy, [guess ~90%]). The work tree has 1213 modified and 485 untracked paths:
  - `harness/` (4 files): identical to origin/main. Safe to drop.
  - `recall/` (5 untracked lesson files of Dec 27-28): all 5 exist on origin, with different text.
  - `runs/` (about 1690 paths in 27 run folders; the most in Faces, Factions, Droidworks, FlowWorks, Bestiary,
    CampaignQuests, TerminalBiomes). This is the "124 files" item and more: run edits that `sync_runs.py` never
    pushed from here, or stale copies that origin has since overwritten. Not compared file by file yet.
  - A plain `git pull --rebase` refuses here because of the dirty tree.
- **`/Users/mandrake/ClaudeWork/rimmandrake/monolith-fix/`, 5.5 GB**: the 19 Dec 24-25 fix passes, all landed on HanSolo
  main by Dec 27 (`REBASE_PROGRESS.md` has each sha). This folder is scratch now, except its notes
  (`REBASE_PROGRESS.md`, `ASSESS_20261227.md`, `REBASE_LAND_BRIEF.md`) and LeaningScrub's rewritten `tools/walk_stage.py`.
- `/Users/mandrake/dev/RimMandrake`: clean and level with origin.
- Two Claude sessions here have sat idle for 6 days (tmux `config-move`, `readonly-store`), and are not RimMandrake work
  [guess ~70%].

## What Monolith asks the Conductor

Monolith proposes the steps below and waits for the Conductor's word before doing them:

1. **Rescue then level the HanSolo checkout:** tar all 1698 dirty paths to `/Users/mandrake/ClaudeWork/backups/`, then,
   for each `runs/` file, compare with origin/main and list those where Monolith's copy holds work that origin lacks
   (rather than an older copy). Send that list here. Then put the tree at origin/main (`git checkout -- .` and moving
   the untracked files out, never a reset of history) and drop the one rebased local commit.
2. **Shrink `monolith-fix`:** keep the three notes and LeaningScrub's `walk_stage.py` in `/Users/mandrake/ClaudeWork/backups/`,
   and delete the rest (5.5 GB).
3. **Leave the two idle sessions** unless the Conductor or the user says to close them.

Question for the Conductor: approve 1-3, change them, or say which files of the `runs/` tree you want kept. Monolith
takes up no new work until you answer and the cleanup is done.
