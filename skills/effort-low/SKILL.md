---
name: effort-low
description: For Fable 5.2 runs only. Invoke it when the hard part is done and routine work goes on in the same turn, after effort-high or effort-medium. It sets this session's effort back to low from this call to the end of the turn. An Opus or Sonnet run never invokes it, because its floor is high.
effort: low
---

# Effort low again, for routine work

Your effort is low again from now to the end of this turn. The owner, 2026-12-03: Fable 5.2 works at low effort for
routine work, raises its effort for a hard problem, and switches back to low after.

- A headless run (`claude -p`) is one long turn: it stays at the raised level until it invokes this skill.
- The rules: `src/RimMandrake/rimflow/roles/conductor.md` §Effort.
