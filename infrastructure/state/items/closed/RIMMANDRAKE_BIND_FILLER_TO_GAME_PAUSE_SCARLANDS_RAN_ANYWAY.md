# RIMMANDRAKE_BIND_FILLER_TO_GAME_PAUSE_SCARLANDS_RAN_ANYWAY

The idle filler of the test queue (`src/RimMandrake/Utils/testq/testq.py fill`, run by the testq tick on Archmagi) puts
scripted in-game test jobs on the SteveDesktop games when they are idle. It does not read the owner's game work pause,
and it runs one selection again and again with the same result.

The owner saw it twice: about 4:15 PM PST 2026-11-29 ("I see Steve Workshop is working a Scarlands ticket. Why? This
just seems broken. We clearly can't seem to control which tickets get worked when.") and at about 6:47 AM PST
2026-11-30 ("Yet again I see SteveDesktop is running Scarlands guard; chains chotrix. WHY?!").

## spec

The failure that happened, measured at 6:48 AM PST 2026-11-30 with `testq.py list`:

- Job `J20261130T144140Z-defd01`: Scarlands, purpose guard, `chains=chotrix`, by `BENCH.filler`, running on SteveDesktop.
- In the jobs of 2026-11-29 and 2026-11-30 the filler queued `Scarlands guard chains=chotrix` 37 times. Each of the
  six finished ones read on 2026-11-30 ended `DONE {'PASS': 1, 'UNMEASURED': 2}`: the same result each time.
- In the same two days the filler also queued guard jobs of TerminalBiomes (16), FlowWorks `toggle_river_steam` (14),
  EnvironmentalHazards (14), Greentide (10), TheForge (10) and seven more mods.
- The game work pause was on the whole time (`list_dispatch.py status`: "game work is paused ... advancing: Pyrelands,
  FlowWorks"). Scarlands is not in the Maturation Pipeline at all.

Why it happens:

- The only rule that keeps a test job of a mod that is not live off SteveDesktop is `pipeline_admit.switch_refusal`,
  and it acts only while the SteveDesktop work switch is set. He lifted that switch on 2026-11-29 ("SteveDesktop is
  released from any restrictions on work items. It resumes the same work as Archmagi ..."). Do not set the switch
  again: it is his.
- "The same work as Archmagi" is work under the game work pause. The ticket lane reads the pause
  (`list_dispatch.game_work`). The filler does not.
- `repeat_guard.py` holds a selection only when its last job was INVALID. A job that ends DONE with rows that are not
  PASS is queued again as a gap, with nothing changed.

Wanted:

1. While the game work pause is on, the idle filler and the fault-window rerun queue a job only for a mod that the
   pause lets advance. They read the pause through the one reader that the ticket lane uses, loaded by path. The rule
   holds on every lane, with or without the SteveDesktop switch. A job that a pipeline run or a person submits for an
   advancing mod still passes.
   - A pause that cannot be read admits nothing, and the reason says "could not look" with the cause.
   - A filler that admits nothing because of the pause is a settled state for the steward (as SWITCHED is), never a
     lane fault: it raises no IDLE_EMPTY incident and starts no run.
2. The filler does not queue a selection again when its last job ended DONE with the same rows not PASS, and nothing
   that the selection reads changed since (the mod's source, the harness paths of `repeat_guard.HARNESS`). The reason
   names what lets it run again. This is `CLAUDE.md` §After a change, only the checks that the change touches run again.
3. Do part 1 first and land it alone, so that the live filler stops queuing held work soon. Then part 2.

Not here: the two UNMEASURED rows of the Scarlands `chotrix` chain (Scarlands does not advance; write one line in your
last message). The SteveDesktop work switch. The account or the model of any run.

## verify

- Acceptance test, written first and seen red on the base (record the red run with `rimflow guard`):
  `src/RimMandrake/Utils/testq/selftest_fill_game_work_pause.py`.
  - Pause on, advancing Pyrelands and FlowWorks: a fill plan for Scarlands is refused with the pause as its reason; a
    fill plan for FlowWorks passes; a submitted job for Pyrelands passes.
  - Pause off: the fill plan for Scarlands passes as today.
  - Pause unreadable: nothing is admitted, and the reason says could not look.
  - The steward reads "everything refused by the pause" as settled, not as IDLE_EMPTY.
  - A selection whose last job ended DONE with two rows UNMEASURED, source and harness unchanged: not queued again; after
    a change in the mod's source: queued.
- The existing testq selftests that the change touches pass (`run_selftests.py --only ...`).
- Live reading on Archmagi after `./publish` and after the dispatch clone has the fix: the next two fills of the testq
  tick queue no job of a mod outside the pause's advancing list (`testq.py list`, and the tick's journal), and no lane
  incident opens.

## criteria

- The boundary page of the testq filler names both promises, each with its test of the same name. If the filler has
  no page, write the page for these two promises only.
- `./publish` prints PUBLISHED for part 1, then for part 2. The fresh reader of each fix is filed
  (`fresh_reader.py file --fix <sha> <path>...`).
- Close with `rimflow close <ID> --sha <sha> --live "unit=testq-tick.timer reading=<path> max_age=<age>"` or the form
  that fits the unit you find; the live reading above is the evidence.

## refs

file: src/RimMandrake/Utils/testq/testq.py
file: src/RimMandrake/Utils/testq/pipeline_admit.py
file: src/RimMandrake/Utils/testq/repeat_guard.py
file: infrastructure/stevedesktop/RUNBOOK.md
