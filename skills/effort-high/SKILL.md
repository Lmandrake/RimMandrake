---
name: effort-high
description: For Fable 5.2 runs only (the Conductor window and Fable helpers, which start at low effort). Invoke it at the start of a hard problem that needs deep thought, before you think about it. It sets this session's effort to high from this call to the end of the turn. Go back with effort-low when the hard part is done. An Opus or Sonnet run already runs at high; it never invokes the effort skills.
effort: high
---

# Effort high, for the hard part

Your effort is high from now to the end of this turn. Do the hard part now.

- When the hard part is done and you go on with routine work in this same turn, invoke `effort-low`.
- The next turn starts at your session's own level again: low for a Fable 5.2 helper, medium for the Conductor
  window (`WINDOWS` in `src/RimMandrake/rimflow/effort.py`).
- A hard problem: a fault whose cause you do not know after a first look; a design choice with real cost either way;
  a fix to a check or a gate that many runs read; a report whose figures you must reconcile across sources.
- Routine work: a status reading, a launch from a written brief, a ledger note, a file move, a known one-line fix.
- The rules: `infrastructure/agents/CONDUCTOR.md` §Effort; the page
  `design/specs/2026-11-25-effort-ladder/boundary.md`.
