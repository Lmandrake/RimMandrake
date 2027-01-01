# BOUNDARY: a game with an old JawaBench companion refuses a claim, Design Version 0.2.0

Line: `RIMMANDRAKE_REFUSE_GAME_CLAIM_ON_OLD_BRIDGE_COMPANION`, written 2026-12-16.

The danger: the JawaBench companion (the bridge's tool DLL) is installed on each game by hand, and nothing checked that a
game holds the current one. On 2026-12-14 the tool `jawa/site_census` reached only Steve1, so `site_watch.py` fell back
to the current map on the other games, and a game with more than one map read UNREAD. On 2026-12-16 at 4:40 PM PST
Steve2 and Steve3 still held the build bd5e357253 and lacked the commits a204767ec2 and 1045d84ea3. A run on such a game
gets a missing tool's fallback, a COULD NOT LOOK row or an older tool's reading, and nothing names the cause.

Code: `src/RimMandrake/rimflow/companion_guard.py` (all of it); in `src/RimMandrake/rimflow/game_lock.py` the
`companion` and `despite_companion` arguments of `claim`, `EX_OLD`, and the `--despite-old-companion` flag of `claim`,
`run` and `wait`; in `src/RimMandrake/rimflow/game_wait.py` the same arguments through `attempt`, `claim_any` and `wait`,
the code 4 in `refusal_code`, and `_far_cmd`'s environment file (SteveDesktop's only); in
`src/RimMandrake/Utils/scene_world.py` `lock_take`'s `companion` claim; in `src/RimMandrake/Utils/scene.py` the
`OLD_COMPANION` refusal of `_lock`. Tests: `src/RimMandrake/rimflow/selftest_companion_guard.py`, each `t_` function one
promise by name. The rest of `game_lock.py` keeps `design/specs/2026-11-21-one-game-lock/boundary.md`; the rest of
`game_wait.py` keeps `design/specs/2026-12-14-queued-game-wait/boundary.md`.

Offline simulation: yes. Each promise is a state of files: a planted companion DLL (`companion_identity.write_fixture`
writes the source stamp the way the compiler lays it out), a throwaway git repository with companion sources, and a
throwaway lock. The other machine is a stub that replaces ssh (`RM_FAR_SSH`). Only the live reading below shows the
real five games.

## What "current" means

The current companion source is the companion source folder (`src/RimMandrake/bridgetools/JawaBench.BridgeTools`) in
this clone's `origin/main` (its `HEAD` when it has no `origin/main`). `build.py` stamps each DLL with a hash of the
sources it compiled (`companion_identity.py`, `JawaBenchSrcHash`). So the guard compares sources, never the tip:

- **CURRENT** (equal): the game's stamp is the hash of the current source, or the game holds a clean build of a later
  commit (its stamped build commit descends from the current one and its stamp is that commit's source hash). A commit
  that changes no companion source changes no hash, so it never makes a game read old.
- **OLD**: the game's stamp is another source. When the build commit is unknown in this clone, the guard fetches
  `origin main` once and judges again, so a clone behind origin does not call a newer build old.
- **UNREAD** (could not read the game's stamp): the DLL could not be read, it carries no source stamp (built before
  2026-10-29), the current source could not be hashed, or the other machine did not answer. Each cause is named.
- **NONE** (no companion installed): the game's install is there and its `BridgeTools/JawaBench/JawaBench.BridgeTools.dll`
  is not.

## The doors

    python3 src/RimMandrake/rimflow/game_lock.py claim <Game> --for "<what>" [--despite-old-companion "<why>"]
    python3 src/RimMandrake/rimflow/game_lock.py run   <Game> --for "<what>" [--despite-old-companion "<why>"] -- CMD
    python3 src/RimMandrake/rimflow/game_lock.py claim --any | wait ... [--despite-old-companion "<why>"]
    scene.py's open (scene_world.lock_take)
    python3 src/RimMandrake/rimflow/companion_guard.py status [--json] [--no-fetch]     the read command
    python3 src/RimMandrake/rimflow/companion_guard.py install <Game> [--why W]          the repair of one game of this machine
    python3 src/RimMandrake/rimflow/companion_guard.py facts --json                     this machine's games, raw

A new take of a game that is not CURRENT is refused: exit 4 (`EX_OLD`) for OLD and NONE, exit 2 for UNREAD (could not
look; never free). The refusal line ends with
`REPAIR: python3 src/RimMandrake/bridgetools/build.py --gm --apply --instance <Game>` (with the game stopped;
`build.py` deploys to a free game and needs no claim). `--despite-old-companion "<why>"` passes the guard and the
reason goes to stderr: a run that needs the game for a thing the companion does not touch, or that installs it.
`claim --any` and `wait` go on to the next game; `wait` ends at once when every wanted game refuses OLD, NONE or
UNREAD on its first look (nothing it waits for frees by itself). scene.py refuses `OLD_COMPANION`.

`status` prints one line for each of ArchBig, ArchSmall, Steve1, Steve2 and Steve3: the build commit and stamp the
game holds, the answer, and the repair for each game that is not CURRENT. It fetches `origin main` first (unless
`--no-fetch`) and reads the other machine's games over ssh through that machine's own `companion_guard.py facts`
(`game_wait._far_cmd`: `~/rm/runner` on SteveDesktop, `~/rm/bench` on Archmagi); this machine judges every game against
its own current source. Exit 0 every game CURRENT, 1 any game OLD or NONE, 2 otherwise any game UNREAD.

`install` (0.2.0, 2026-12-31) is the repair as one step, for the program that starts the user's walk: each game runs its
own copy, and his walk map shows the next-station posts only with the current one. It fetches `origin main`, judges the
game, and when the game is not CURRENT and stands still it exports the builder's files of that commit to a temporary
folder on the work disk, runs that `build.py --gm --apply --instance <Game>`, judges again and removes the folder. Exit 0
CURRENT (already or now), 75 the game is up (nothing written), 1 the build or deploy failed (its last lines are
printed), 2 could not look. It starts and stops no game and takes no claim: inside a claim `build.py` knows the
caller's own take, an OWNER take included.

## ACCEPTS (the only inputs this is built for)

- **a-game-name-of-the-list.** `ArchBig`, `ArchSmall`, `Steve1` to `Steve4`, as `game_names.py` reads them.
- **a-companion-built-by-build-py.** A DLL that `build.py` stamped with `JawaBenchSrcHash`.
- **a-clone-with-the-companion-sources-in-git.** The clone that runs the door can read the companion folder's tree.
- **an-ssh-door-to-the-other-machine** for `status` (the far clone has this `companion_guard.py`).

## DOES NOT SURVIVE (not promised)

- **a-clone-whose-origin-main-is-behind-and-matches-the-game.** A claim does not fetch when the stamp equals this clone's
  `origin/main`. When both are behind origin, the claim passes; `status` fetches and reads it OLD.
- **a-game-that-loaded-another-dll-than-its-file.** The guard reads the file on disk. `build.py` refuses to write over a
  running game, so a loaded DLL and its file differ only when someone copied by hand; scene.py's open records the loaded
  companion's own hash (`is_source_at_this_commit`).
- **a-build-of-unpublished-companion-source.** A DLL built from a commit that is not on origin and not this clone's
  descendant of the current source reads OLD.
- **a-test-world.** Under `RIMFLOW_LEDGER` (a test ledger) a game's companion is read only from
  `RM_COMPANION_DLL_<LETTER>`; with none it reads NOT A LIVE GAME and the claim passes, as `game_lock.lock_path` never
  reaches a live lock from a test ledger. A machine with no install of that game reads the same.
- **a-library-claim.** `game_lock.claim(...)` called from code checks the companion only with `companion=True`; the doors
  above pass it. The maturation pipeline's own check (`maturation.companion_current`) stays as it was.

## PROMISES (each one is owed a test of the same name)

- **a-claim-of-a-game-with-an-old-companion-is-refused-with-its-repair.** Exit 4, the line names OLD and the `build.py`
  command for that game; the lock stays free. (`t_a_claim_of_a_game_with_an_old_companion_is_refused_with_its_repair`)
- **a-claim-of-a-game-with-the-current-companion-is-taken.**
- **a-commit-that-changes-no-companion-source-keeps-a-game-current.** And a commit that changes one makes it OLD.
- **a-clean-build-of-a-later-commit-reads-current.**
- **a-clone-behind-origin-fetches-once-on-unknown-build-commit.** A claim from a clone whose origin/main is behind the
  game's build fetches origin main once and reads CURRENT; a build that matches only an older origin/main reads OLD.
  (Test added by the fresh reader of d0e6a6abf0.)
- **the-four-answers-are-told-apart.** CURRENT, OLD, UNREAD (no stamp; unreadable source) and NONE, each by name.
- **run-is-refused-and-runs-nothing.** `run` on an old game exits 4 and CMD never starts.
- **despite-old-companion-passes-the-guard.** The take is made and the reason is said.
- **a-take-already-held-is-not-checked.** A re-entrant claim of a held game passes, whatever its companion.
- **wait-ends-at-once-when-every-wanted-game-is-old.**
- **scene-open-refuses-old-companion.** scene.py's `_lock` turns exit 4 into `OLD_COMPANION` with the line as repair.
- **install-puts-the-current-companion-into-an-old-game.** From an export, never the clone; the export is gone after.
- **install-on-a-current-game-builds-nothing.** Also while that game is up.
- **install-leaves-a-running-game-alone.**
- **an-install-whose-build-fails-says-so-and-cleans-up.**
- **status-prints-one-line-for-each-game.** The other machine's games come through ssh; a far machine that
  does not answer reads UNREAD by name, never CURRENT.
- **the-far-command-sources-steve-env-on-stevedesktop-only.** Measured 2026-12-16: with SteveDesktop's environment file
  sourced on Archmagi, `game_lock.lock_path("a")` read None and ArchBig's install read `/mnt/d/SteamLibrary/...`, so a
  far claim of ArchBig from SteveDesktop read COULD NOT LOOK.

## Live reading

`companion_guard.py status` on 2026-12-16 at about 4:53 PM PST, from SteveDesktop, against origin/main 415cee2a23
(MEASURED, 2.5 s): all five games CURRENT, source 1cc28ce5a41f. ArchBig held build bc53fe8652, ArchSmall fcddfa60b0,
Steve1, Steve2 and Steve3 3d99334e94: three build commits, one source, so none reads old. Archmagi's games were read over
ssh with this file's own text. The claim guard's read of Steve1, Steve2 and Steve3 took 0.2 s each and passed. No real
game was claimed or stopped for the reading.
