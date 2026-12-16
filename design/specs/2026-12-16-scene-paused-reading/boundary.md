# BOUNDARY: paused scene operations share their begin reading

Code: `src/RimMandrake/Utils/scene_names.py` (`_paused`, `stage`, `_send`, `shot`).
Every live visit pays for these bridge calls. Each operation checked pause immediately after `_begin` had already read it.

## ACCEPTS

- Open scene sessions using stage, act or shot; `_begin` supplies the status reading for each request.

## DOES NOT SURVIVE

- Another driver unpausing the game after the request's pause check; no read can prevent a later external write.

## PROMISES

- **paused-operations-share-begin-status.** Stage, act and shot share the pause reading made by their own `_begin`.
  Staged terrain, accepted acts and fresh shots stay the same. Act and shot keep their separate post-write status reads.
- **next-operation-still-refuses-an-unpaused-game.** A later operation reads its own current status and refuses
  GAME_RUNNING before staging when the game has become unpaused.

Enforced by: `src/RimMandrake/Utils/selftest_scene_paused_reads.py`.

Offline simulation: yes; the existing fake game replays bridge replies and keeps staging, acts, captures and receipts in memory.

## LIMITS

No new limit, cache or persistent state.
