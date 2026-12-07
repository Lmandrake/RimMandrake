---
name: effort-medium
description: For Fable 5.2 runs only (the Conductor window and Fable helpers, which start at low effort). Invoke it for a problem that needs more thought than routine work but not deep thought. It sets this session's effort to medium from this call to the end of the turn. Go back with effort-low when that part is done. An Opus or Sonnet run already runs at high; it never invokes the effort skills.
effort: medium
---

# Effort medium, for a part that needs some thought

Your effort is medium from now to the end of this turn.

- When that part is done and you go on with routine work in this same turn, invoke `effort-low`.
- For a hard problem, invoke `effort-high` instead.
- The next turn starts at your session's own level again: low for a Fable 5.2 helper, medium for the Conductor
  window (`WINDOWS` in `src/RimMandrake/rimflow/effort.py`).
- The rules: `infrastructure/agents/CONDUCTOR.md` §Effort.
