# Warm runs

Work item: RIMMANDRAKE_RESUME_RUN_ACROSS_ACCOUNT_SWITCH_NO_COLD_RESTART.
Follow [The rails](../plan.md#the-rails). See the Warm runs rows in [the report](../report.md).
Skills: `skills/using-rimflow/SKILL.md`, `skills/clone-landing-commits/SKILL.md`, `skills/BY_WORK.md`.

A run that checkpoints and exits leaves the existing continuation plan. Hold that continuation during
a drain. When the account gate reopens, let the launcher bind the account on this machine and carry the
original Claude session when its transcript and role allow it. Keep the LEFT OPEN note for the fresh path
when the transcript is missing or the context is too large to carry with an available progress record.
Use the same continuation unit and the existing launch and stop gates.

## Acceptance check

Use the real continuation plan, account gate, wait sweep, and detached launch code with a fake systemd runner,
local Claude-format transcripts, and a fake account change. While the old account drains, no successor launches.
On the next account, a 300k session resumes with the original ID and its transcript in the new clone. A missing
session and a session at the limit start fresh with their checkpoint. A blind role with a usable transcript
starts fresh. A replay of the continuation starts no second run. No account changes or Claude calls occur.

## Cold read of the plan

Finding 2 identifies two consumers of the run-end record. The SteveDesktop relay and its live check need the
`DETACHED RUN ENDED` line. The Gates work can suppress the Conductor wake for a proven self-close while
keeping that machine-readable line. This workstream keeps the relay and the wake path available.

Finding 8 identifies the separate work bundle restart policy. A bundle restart can join newly ready tickets
and rebuild its assignment from saved member outcomes. Changing that restart to resume requires a bundle
state decision about whether the assignment still matches the session. Warm runs keeps the restart policy
in `work_bundle.py` and applies the account resume to the ordinary LEFT OPEN continuation.

## Rule text owed

In CLAUDE.md under “Touching code has a cost,” add: “After an account switch, a detached run with work
left resumes its own session when its transcript and context allow it. A fresh blind visit always starts
with a fresh session or a clean prepared judge fork.” CLAUDE.md is held by the crystallize run.
