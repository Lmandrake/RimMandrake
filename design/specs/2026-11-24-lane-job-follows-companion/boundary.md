# Boundary for a lane job whose companion left origin/main

Code: `follow_main`, the part of `admit` that calls it, and the `companion` verdict of `fill_plan` in `src/RimMandrake/Utils/testq/testq.py`; `hold_since`, `build` and `compile_game` in `src/RimMandrake/Utils/testq/companion_stage.py`. Tests:
`src/RimMandrake/Utils/testq/selftest_companion_stage.py`.

## ACCEPTS

A pending testq job. Its `source_sha` is a commit that the run must include (`submit --sha`).

## DOES NOT SURVIVE

- A companion source commit that lands after the job is admitted. The worker then judges the job at its own sha.

## PROMISES

- **A chains job follows origin main.** Its companion left origin/main while it waited, and its sha is on origin/main: it
  runs at origin/main. It does not die INVALID DEPLOY for the wait that the lane gave it.
- **A follower waits for its companion.** While origin/main's companion is not staged, the job stays pending with its
  reason. It runs once the stager has staged that companion.
- **A build tied job keeps its sha.** A visit's job, a proof build, a checks job, a proofs job and a job at an unpublished
  sha never run at another sha. When the job's own companion is on Steve1, the job runs. On Steve2 the job is admitted
  as before, and the worker judges it, because the probe reads only Steve1's copies.
- **A build tied job whose companion left origin/main is cancelled unspent.** On Steve1, when the job's companion is not
  on SteveDesktop and differs from origin/main's companion, the job is cancelled at admission. The cancel record names
  the reason. The stager stages only origin/main's companion, so the worker could only refuse the job at deploy.

- **A companion hold ages from the stager's last pass.** When origin/main's companion sources hash to what the stager
  has not seen, `fill_plan`'s `companion` verdict gives `since` = the stager's last pass (`epoch` of
  `companion_stage.json`), because the sources changed after that pass. A hold that the stager has seen (it failed or is
  behind on those sources) keeps the record's `since`. The steward's `COMPANION_GRACE_S` runs from that `since`.
  Tested in `selftest_companion_stage.py`.

- **The stage builds against a game of the companion's version.** A pass that builds runs `bridgetools/build.py --gm
  --instance <game>` for the first game of this machine (`game_instance.instances()`, in order) whose install reads the
  project's RimWorld `major.minor` (`game_version.games_reading`). The csproj's default folder never decides: on
  2026-12-03 Steam made ArchBig RimWorld 1.7, and every pass failed for a day on Steam's folder
  (RIMMANDRAKE_FIX_COMPANION_BUILD_FAILS_ON_ARCHBIG_ONE_SEVEN). When no game reads that version, or no version can be
  read, the pass records `failed` with a reason that names each game and the version it reads, and runs no build.

## LIMITS

- The 60 second timeout on the local `git rev-parse` is a hang guard.
