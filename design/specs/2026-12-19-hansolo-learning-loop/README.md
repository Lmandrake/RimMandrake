# The HanSolo learning loop: built 2026-12-20, its page now lives in HanSolo

- `assessment.md` (this folder) is the evidence: the WholeGame HanSolo run of 2026-12-19 made four wrong decisions that
  were already written down as prose, and no program stopped any of them.
- The design was drafted here as `boundary_draft.md`. As the draft said, it moved to the HanSolo repo when it was built:
  `~/hansolo/design/specs/2026-12-19-hansolo-learning-loop/boundary.md` (`git@github.com:Lmandrake/HanSolo.git`, commits
  `e74f3f63`, the build, and `5081276e`, the twelve findings of a fresh Opus reader fixed with a test each). That page is the one boundary page; its tests are `harness/selftest_recall.py` in HanSolo, so
  `src/RimMandrake/Utils/boundary_check.py` does not read it.
- Line: `RIMMANDRAKE_BUILD_HANSOLO_LEARNING_LOOP_POINTER_NOT_READ`.

## What was built (Design Version 0.1.0)

- **The recall store**, `~/hansolo/recall/`, one file per lesson, written through `harness/recall.py add` (evidence
  required; a checker or the reason for none; twin refusal by this repo's `src/RimMandrake/Utils/lessons.py`, loaded
  from HanSolo's frozen tools snapshot; nothing in RimMandrake changed).
- **The DONE gate** for unfiled `LESSON` lines in a run's `NOTES.md` (`recall.py gate`, beside `fix_batch.py gate`).
- **The five checkers**: lock-history (`hs_game_lock.py` writes `state/locks.jsonl`), wait-while-free and
  expensive-idle-wake (`harness/watch_rules.py`, read in `fleet.py`'s probe, notes to the orchestrator), no-drive-without-
  the-lock (`harness/hooks/lock_guard.py`, a PreToolUse hook every new run carries), ready-walk-needs-a-review
  (`harness/for_him_check.py`). The harness waiter `harness/wait_lock.sh` ends within 55 minutes, inside the 1-hour
  prompt cache.

## What changed from the draft

- The owner's card answer, 12:35 AM PST 2026-12-20: "Build all of it now but don't force a new agent to read all the
  lessons. Instead they just get the pointer to the lessons as a resource." The draft wrote every matching lesson into
  each new run's `CLAUDE.md`; the build gives a new run one line that points at the store and at `recall.py find`.
  Nothing makes a run read the lessons whole.
- The two checkers that could stop a live run (the DONE gate and the lock guard) only report until the Conductor
  switches them on (`python3 ~/hansolo/harness/switches.py on lesson_gate|lock_guard --why "<reason>"`), as the
  Conductor's brief ordered. They ship at `report`.
- Not seen by the build (the page's DOES NOT SURVIVE): a wait or claim that bypasses HanSolo's lock door (a run's own
  ssh loop to a SteveDesktop game), and the other machine's lock from the hook.

## Next

- `NEXT:` The Conductor decides when to switch `lesson_gate` and `lock_guard` to enforce.
