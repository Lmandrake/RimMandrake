# Prepared scenario inputs for the eventual landed live plan

This file is not a live-gate plan or a live run. The whole build and offline checks
must finish before the canonical live plan is landed and the live gate opens.
No scenario in this batch has run in a game, and no UNRUN record is asserted: a
closed build/challenge gate differs from all four games being unavailable.

- Dense ecology scenario: `bridge: src/RimMandrake/LeaningScrub/validation.py scene_scent`
  then `bridge: src/RimMandrake/LeaningScrub/validation.py scene_rollbug` on an empty
  disposable home map under the small list after build identity validation.
  PASS reads: eligible wild nonpredators autonomously flee upwind; off, tame,
  predator and valid geometric controls never attribute scent. Rollbug naturally
  collects the exact accessible colony corpse, carries to the saved larder, drops
  safely on interruption, reloads the same links, strips/conserves exact gear and
  progressively consumes the body. FAIL reads: attributed wrong-arm scent;
  excluded corpse collection; changed corpse/gear identities; wrong larder;
  forced/direct collection or consumption; saved-link changes. Missing valid
  opportunities or unreadable trace/recovery are UNMEASURED, never acceptance.
- Deferred exploration sitting: `bridge: src/RimMandrake/LeaningScrub/validation.py scene_ruins`
  and `bridge: src/RimMandrake/LeaningScrub/validation.py scene_camps` read existing
  fixtures and camp count without ticking, staging, spawning or accepting anything.
  Ruins require the separately authorized owner sitting. Observed absence is data;
  a refused/truncated census is UNMEASURED. Neither exploration can certify acceptance.

The offline route instrument command is
`python3 src/RimMandrake/LeaningScrub/validation.py scene_route_observer`.
Its native cast decoder can be used by the later route scenario with independent
cells/IDs and separately recorded permission, growth, damage and reload links.
The current production permission/witness gaps are recorded in build_state.md.
