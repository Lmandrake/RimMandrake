# BOUNDARY: one status reading per scene state request

Code: `src/RimMandrake/Utils/scene.py` (`Session.state`, `Session._begin`).
The whole-file waste read found that `state` asked for status again immediately after `_begin` read it.
The live smoke scene calls `s.state` three times per visit; one reply serves each request.

## ACCEPTS

- An open session whose process and driver identity match, with a readable bridge status.
- A paused or running game; each request observes its own instant.

## DOES NOT SURVIVE

- A state change after the request's observation; a later request reads a new observation.

## PROMISES

- **scene-state-reads-status-once.** One state request shares the status observation made by its own `_begin`,
  preserving the returned state and receipt ticks while reducing status calls from two to one.
- **scene-state-is-fresh-on-each-request.** A later request reads the game's current pause and tick values;
  no observation is kept across requests.

Enforced by: `src/RimMandrake/Utils/selftest_scene_state_reads.py`.

Offline simulation: yes; the existing fake game replays recorded bridge replies, with status changes between requests.

## LIMITS

No new limit, cache or persistent state.
