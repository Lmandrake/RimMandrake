# BOUNDARY: modcheck resolves folded packageIds to their composed target and strips coexisting folded members, Design Version 0.1.0

Code: `src/RimMandrake/Utils/modcheck/runner.py` (`folded_id_map`, `with_own_dependencies`, `composed_ids`, `test_list_ids`, `compose_test_list`).
Item: `HARNESS_REPAIR_CAUSE_42EFEB57`, written 2026-12-25. Each promise has a test of its name in `src/RimMandrake/Utils/modcheck/selftest_folded_deps_composed.py`. This page covers only these parts of `src/RimMandrake/Utils/modcheck/runner.py`; the rest of the file has its own pages or none.

The fault: on 2026-12-25, `testq` job `J20261225T152146Z-4794d6.a1` (`LeaningScrub`, chains `edge_fixes,patches`) ran on `stevedesktop.c` (Steve3). `worker.py` deployed `RimMandrake.Biomes` via `--compose biomes --prune --apply`, putting the current 567,808-byte `RimMandrake.CreatureBehaviors.dll` inside `Mods/RimMandrake.Biomes/Biomes/_Kits/CreatureBehaviors/Assemblies/`. However, `modcheck/runner.py` (`test_list_ids`, `composed_ids`, `with_own_dependencies`) passed `LeaningScrub/About/About.xml`'s `<modDependencies>` (`mandrake.rm.environmentalhazards`, `mandrake.rm.creaturebehaviors`) straight into `ModsConfig.xml` ahead of `mandrake.rm.biomes` without rewriting folded packageIds via `biomes_compose.folded_ids`. Because Steve3 also had a standalone `Mods/CreatureBehaviors/` folder on disk holding an older 410,112-byte `RimMandrake.CreatureBehaviors.dll` (from 2026-12-24 23:34 PST, predating `RM_GaitExtension`), RimWorld loaded the stale standalone assembly first, shadowing the composed assembly inside `RimMandrake.Biomes`. RimWorld logged 27 `Could not find type named RimMandrake.CreatureBehaviors.RM_GaitExtension` errors (plus `MissingFieldException` in `RM_BoneGround`), and `modcheck` refused to start a map (`LaunchGateRefused`, exit 1, no sheet JSON). The same bug emitted folded standalone packageIds for 25 mods in `src/`, including `PyrelandsMechanics` (a standalone mod hard-depending on folded `mandrake.rm.pyrelands`), whose list lacked `mandrake.rm.biomes` and `RimMandrake.Biomes`'s hard dependencies.

## Offline simulation

Offline simulation: no, and why — `folded_id_map`, `with_own_dependencies`, `composed_ids`, `test_list_ids`, and `compose_test_list` are deterministic XML and manifest operations tested directly against the real `src/` tree and temporary `ModsConfig.xml` files. One live `testq` re-run of `LeaningScrub` (`edge_fixes,patches`) on SteveDesktop verifies the end-to-end game load and `retest.py passed`.

## ACCEPTS (the only inputs this is built for)

- **src-mod-tree.** Any mod under `src/RimMandrake/`, `src/RimStarWars/`, or `src/RimUtinni/` whose `About/About.xml` declares `<modDependencies>`, with joined manifests read by `biomes_compose.folded_ids`.
- **test-modsconfig-xml.** A RimWorld `ModsConfig.xml` with an `<activeMods>` block passed to `compose_test_list`, either containing a composed target (such as `mandrake.rm.biomes`) or running standalone without any composed target.

## DOES NOT SURVIVE (not promised)

- **standalone-lists-without-composed-target.** When a `ModsConfig.xml` passed to `compose_test_list` does not include a composed target (such as a standalone HanSolo or unit-test list naming `mandrake.rm.greentide` without `mandrake.rm.biomes`), `compose_test_list` leaves that standalone id untouched.
- **external-modsconfig-writers.** Tools outside `modcheck/runner.py` that write `ModsConfig.xml` directly (such as HanSolo standalone harnesses) control their own lists.

## PROMISES (each one is owed a test of the same name)

- **folded-deps-mapped-to-composed-target.** `with_own_dependencies`, `composed_ids`, and `test_list_ids` rewrite every folded packageId from `biomes_compose.folded_ids` to its composed target packageId and expand the composed target's hard dependencies ahead of it. For `LeaningScrub` and every mod under `src/`, neither `composed_ids` nor `test_list_ids(deploy=False)` contains any folded standalone packageId, and `LeaningScrub` composes `mandrake.rm.biomes` after `RimMandrake.Biomes`'s hard dependencies and before its tier closure.
- **standalone-mod-depending-on-folded-mod-composes-target.** An ordinary (non-folded) mod whose `About.xml` hard-depends on a folded packageId (such as `PyrelandsMechanics` depending on `mandrake.rm.pyrelands`) composes the composed target (`mandrake.rm.biomes`) with all of the composed target's hard dependencies ahead of the ordinary mod, and `deploy_args_for` deploys `--compose biomes` plus those hard dependencies and the ordinary mod. An ordinary mod with no folded dependency (such as `FlowWorks`) keeps its exact standalone list unchanged.
- **compose-test-list-drops-folded-members-beside-target.** When `compose_test_list` writes a `ModsConfig.xml` whose active list holds a composed target (such as `mandrake.rm.biomes`), any folded member of that target already in `<activeMods>` or passed in `package_ids` is removed/omitted so a stale standalone folder never loads beside the composed mod. When the composed target is absent from the list, a standalone mod id is left untouched.
