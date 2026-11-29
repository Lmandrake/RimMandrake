# RIMMANDRAKE_MEASURE_FLOWWORKS_ONE_NETWORK_LITRES_LIVE — sc_one_network measures litres

The live row `sc_one_network` (`design/concepts/FlowWorks/version/test_table.json`) read only a tank's inspect text
(extensions.py `machinery_pipes`). So the bars `one_liquid_network` and `no_impossible_plumbing` had no live decider that
measures litres. This item builds that scene.

## spec

A scene `scene_one_network` in `src/RimMandrake/FlowWorks/northstar/concept_scenes.py`, on one calm site:

- Pipe leg: a powered pump on a 3-square water channel feeds tank A through 5 universal-pipe squares. The sum of the
  pump's per-cycle moved units (HoseProbe `pump:` lastMovedUnits, one per `moved` step) equals tank A's gain, in dL.
- Hose leg: the pump flicked off, tank A set to Job Empty, a hose laid from a reel on tank A to tank B. Tank A's loss
  equals tank B's gain plus the units that the hose holds (CompHoseReel.heldUnits), in dL.
- Dropped hose: the hose staged dropped (`settrail ... =dropped`). Both tanks stay unchanged for 520 ticks.
- Red: the `scene_plants` plant `one_network_hose_laid` leaves the hose laid where the scene drops it; the dropped-hose
  row must read FAIL. PASS on the build.

## verify

- Offline: `python3 src/RimMandrake/FlowWorks/northstar/selftest_one_network_scene.py` (a fake game: PASS unplanted;
  FAIL on the plant; FAIL on a fake that loses litres).
- Live: `python.exe src/RimMandrake/FlowWorks/northstar/concept_scenes.py --scene scene_one_network --out <json>` on a free
  game with the FlowWorks small list; recorded with `maturation.py live-row`, the red with `maturation.py red-seen`.

## criteria

- The row `sc_one_network` names `concept_scenes.py` `scene_one_network` and its command.
- The offline selftest passes.
- One live run PASS on the build and one FAIL on the plant, on the same build.

## refs
file: src/RimMandrake/FlowWorks/northstar/concept_scenes.py
file: src/RimMandrake/FlowWorks/northstar/scene_plants.py
file: design/concepts/FlowWorks/version/test_table.json
