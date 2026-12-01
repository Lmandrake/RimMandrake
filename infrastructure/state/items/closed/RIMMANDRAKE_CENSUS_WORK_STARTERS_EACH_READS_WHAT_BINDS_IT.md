# RIMMANDRAKE_CENSUS_WORK_STARTERS_EACH_READS_WHAT_BINDS_IT

Build the promise `each-starter-of-work-reads-what-binds-it` of the one control store
(`design/specs/2026-11-29-one-control-store/boundary.md`, §PROMISES). The owner asked on 2026-11-30: "Will SteveDesktop
filler be connected into the 'one authority' system we're building so that our decisions will be honored by such
automated systems?" The store, as designed before this promise, gives each decision one home. Nothing in the design
made a program read a decision. The idle filler of the test queue never read the game work pause, and queued one
Scarlands test 37 times in two days (`RIMMANDRAKE_BIND_FILLER_TO_GAME_PAUSE_SCARLANDS_RAN_ANYWAY`).

## spec

1. Find each starter of work in the code of origin/main: a program that starts a run, a job or a game visit with no
   person at the command. The starters known on 2026-11-30: the ticket lane (`list_dispatch.py`), the Maturation tick
   (`maturation_dispatch.py`), the idle filler and the fault-window rerun of the test queue
   (`src/RimMandrake/Utils/testq/`), the nightly red dispatcher (`red_dispatch.py`), the quiet scan and the role schedule
   (`dispatcher.py`). The census of ticket starters that the run on
   `RIMMANDRAKE_SHARE_ONE_START_CHECK_EACH_LAUNCHER_READS_BLOCKS_ALONE` wrote is a start: a starter of work that has no
   ticket is still a starter.
2. One list in code names each starter and, for each kind of decision that stops work, one of two things: the reader
   through which the starter reads that decision, or "does not apply", with the reason. The kinds: his hold on a mod, a
   pause of work (game work, code review), `pipe off`, the SteveDesktop work switch, the load line, the account line.
3. The census test:
   - red for a starter with neither entry for a kind;
   - red for a program that starts work and is not on the list (find a start by its call: a detached launch, a systemd
     unit start, a test queue submit, a game launch);
   - red when the reader that the list names is not called on the starter's path to the start.
4. Each starter that the census finds blind to a decision that applies to it is a fault of test 1 (a decision of the
   owner is not obeyed). Fix it in the same run when its fix is the shared reader, test first. File the others with the
   evidence that `CLAUDE.md` §Touching code has a cost lists.

This ticket moves no setting. It lands before step 1 of the migration (`RIMMANDRAKE_MOVE_TICKET_LANE_STEERING_INTO_STORE`),
so that each move keeps a list of readers that is complete.

## verify

- Acceptance test: `src/RimMandrake/rimflow/selftest_work_starters_census.py`. Seen red on the base of this ticket for
  the idle filler and the game work pause, on a commit before the filler repair (cfcc983735): the filler is a starter,
  the pause applies, and no reader is called. Record the red run with `rimflow guard`.
- A planted starter that is not on the list makes the census red. A planted list entry that names a reader the starter
  does not call makes the census red.

## criteria

- The promise on the boundary page loses its PLANNED mark, and its test of the same name passes.
- `./publish` prints PUBLISHED. The fresh reader of each fix is filed.
- The result names each starter, and each decision that the starter was blind to before this run.

## refs

file: design/specs/2026-11-29-one-control-store/boundary.md
