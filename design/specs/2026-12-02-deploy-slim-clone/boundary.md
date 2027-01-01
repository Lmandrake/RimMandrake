# Deploy from a slim clone: boundary page

Code: `widen_slim_clone` and its call in `main()` of `src/RimMandrake/Utils/deploy_custom_mods.py`. Tests:
`src/RimMandrake/Utils/selftest_deploy_slim_clone.py` (offline; each `t_` function is one promise below, by name).
Items: RIMMANDRAKE_LOAD_FLOWWORKS_WALK_SAVE_ON_ARCHBIG_HE_WAITS (the repair),
RIMMANDRAKE_TRIM_STEVEDESKTOP_WORK_DISK_NINE_RUNS_FILL_IT (its scope).

Why: a slim clone (`scratch_clone.py --slim`: no media on disk) made every deployed texture look like a file the repo
does not ship, and the plan offered `--prune` (2026-11-29). So `main()` makes a slim clone full before it plans and restores its slim shape when the command ends. But
`main()` widened the clone of the script itself even when a selftest had pointed `SRC_ROOT` at a temporary repo. So
`selftest_deploy_hold.py` and the other selftests that call `main()` turned the clone that ran them from slim
(about 1.8 GB) to full (about 5.8 GB). Measured 2026-12-02: a Codex job clone on SteveDesktop became full at
9:44:16 PM PST, during its `./publish`, on a disk with no room for it; `selftest_deploy_hold.py` alone flips a slim
clone, and so does the parse-only probe of `selftest_modcheck_deploy_closure.py` (a loop over 71 selftests on
Archmagi).

## ACCEPTS

- **a-repo-clone.** `ROOT` is the git clone that holds this script; `SRC_ROOT` is `ROOT/src` (the default) or a
  folder a test names.

## DOES NOT SURVIVE (not promised)

- **a-clone-made-slim-by-hand.** A sparse checkout that is not `scratch_clone.shape`'s slim pattern is not seen as
  slim (`scratch_clone.is_slim`) and is not widened.

## PROMISES (each one is owed a test of the same name)

- **a-slim-clone-is-made-full-before-the-plan.** When the run needs the caller's media, `SRC_ROOT` lies inside `ROOT`,
  `ROOT` is a slim clone and the run is not a `--gate`
  plan, `main()` makes `ROOT` full (`scratch_clone.shape`) before any plan, `--pull` or `--apply`, and prints one line that says so. A
  full clone is left alone, with no line.
- **a-run-that-stops-before-the-plan-never-widens.** The repair runs after the argument checks and after the game's
  Mods folder and ModsConfig.xml are found, just before the first read of the repo's mods. A run that stops before
  that point (a refused flag combination, a missing game folder, the parse-only probe of
  `selftest_modcheck_deploy_closure.py`) leaves the clone as it is. Measured 2026-12-02: that probe flipped a slim clone.
- **a-gate-plan-never-widens.** A `--gate` plan compares `*.dll` alone and reads no media, so it leaves a slim
  clone slim. Measured 2026-12-02: the `--gate` plans of `selftest_game_hold_split_install.py` flipped a slim clone.
- **a-source-outside-the-clone-never-widens-it.** When `SRC_ROOT` does not lie inside `ROOT` (a selftest's temporary
  repo), `main()` leaves `ROOT` as it is: a slim clone stays slim.
- **a-compose-run-widens-for-media-and-restores-slim.** A `--compose biomes --gate` plan reads DLLs only and neither
  inspects nor changes the caller's sparse shape. A non-gate `--compose biomes` plan or `--apply` widens a slim clone
  before `biomes_compose.build` reads member media from disk. It restores the slim shape when the command ends, with
  or without `--with`. The initial shape is captured only at the branch that can widen the caller.

- **a-deploy-command-returns-its-clone-slim.** A plan, apply, pull, refused target or exception restores a clone that started slim after all media reads end. A clone that started full stays full. Modified and untracked media survive restoration, including media imported by `--pull`. The December 10 quiet-map Codex job stayed about 5.8 GB after an Ignition plan; full media are needed during deployment, not throughout the remaining job.

- **a-cut-widen-is-repaired.** A command that is killed while git writes the media (`timeout 60 deploy_custom_mods.py`)
  leaves files that the index has no stat for, and a half-written one. The next `scratch_clone.shape` on that clone,
  full or slim, writes each half-written media file again (`mend_cut_media`: a shorter start of its own blob), and a
  restore to slim takes every unchanged media file away. An edited media file is not touched, and the line of the
  restore counts the media that stay. Measured 2027-01-01 on Guardian: 28,153 pictures (6 GB) stayed through two
  deploys that said "restored to slim", and one texture was 0 bytes.

Offline simulation: yes. Small Git repositories with real sparse checkouts and throwaway game folders decide media visibility, copying, preservation and restoration; no game or provider is needed.
