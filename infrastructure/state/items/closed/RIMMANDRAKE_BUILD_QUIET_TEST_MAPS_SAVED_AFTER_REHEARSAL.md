## spec

Design: `design/specs/2026-12-10-lean-live-visits/design.md`, Parts A and B. Read the whole page first; the user's words are on this item and on the items that the page's last
section names. Write the boundary page before the code (`CLAUDE.md` §Code is clean when its promises are tested).
Build on what exists: `python3 src/RimMandrake/Utils/scene.py help`, `design/specs/2026-11-23-scene-library/boundary.md`.
A defect with a known fix that you meet is fixed in your run. Switch the built thing on; do not ship it disabled.

Build the quiet test range (bays, what each scene disturbs, the quiet settings, the null run, the interferer list, the fingerprint with a rebuild when stale) in the scene library, and the rehearsal step (a program that stages each scene of a mod's live plan in its bay on any free game, records a reading for each bar and the wall time, and saves the range). Make `report_cards.py live-gate` read the rehearsal records. Prove it on Utility Creatures (7 checks, no scene on the library yet) and on one fire mod (Pyrelands or Ignition): a range, a null run, a rehearsal record for each scene. Skills: `skills/rimbridge/SKILL.md`, `skills/rimworld-live-review/SKILL.md`, `.claude/skills/live-debugging-proof-harness/SKILL.md`, `skills/rimworld-load-round/SKILL.md`.

## verify

Acceptance test: offline: a selftest where (1) a range with a planted fire, a planted hostile and a planted weather change each fails the null run with the interferer named, and the clean range passes; (2) a planted def change makes the fingerprint read stale; (3) the bay layout puts a `fire` bay apart with a firebreak. Live: the Pyrelands site fault of 2026-12-10 (the settle lit the opening front) replayed as a plant fails the null run; Utility Creatures' scenes rehearse on a saved range, or UNRUN with the command.
