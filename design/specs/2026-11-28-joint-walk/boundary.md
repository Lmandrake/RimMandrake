# BOUNDARY: one walk may cover several mods (the joint walk), Design Version 0.1.0

Code: `src/RimMandrake/Utils/modset_builder.py` (`joint_tier_name`, `joint_parts`, the `joint__` branch of `tier_def`),
`src/RimMandrake/Utils/small_list.py` (`joint_tier`, `joint_list`, `check_joint`, the `check-joint` verb),
`src/RimMandrake/Utils/walk_stage.py` (`joint_spec`, `joint_config`, `grid_key`, `grid_key_md`, `joint_offer`, the `joint`
and `joint-offer` verbs) and `src/RimMandrake/rimflow/maturation.py` (`joint_walk`, `joint_build_why`, the `joint` field
of `walk_result`, the `joint-walk` verb). Tests: `src/RimMandrake/rimflow/selftest_joint_walk.py`.

The rule: `design/RimMandrake/standing_rulings.md` §One walk may cover several mods (owner, 2026-11-28, 9:05 AM PST: "You
may use more than one mod at a time to do a human walk."). Item `RIMMANDRAKE_ENACT_WALK_MAY_HOLD_SEVERAL_MODS_AT_ONCE`.

Offline simulation: yes. The selftest runs the real list, grid-key and verdict code on fake installs and a temp tree of two
mods at `his_walk`. The live part (deploy, load, captures) is the code of the one-mod walk (`walk_stage.py`), unchanged.

## ACCEPTS

- **two-or-more-mods.** Each mod has `design/concepts/<Mod>/version/small_list.json`; for `walk_stage.py joint` each mod
  also has `walk_stage.json`. The mods are named in the order of the sitting: their stations, deploys and rebuild steps
  follow that order.
- **a-joint-tier-name.** `joint__<tier>__<tier>...`: each part a `TIERS` key of `modset_builder.py` (no `__` in it). At
  most `MODS_TIER_MAX` characters, because the name rides in a ModsConfig backup file name.
- **a-joint-walk-file.** `maturation.py joint-walk <file.json>`: `{save, walked, by, why, mods: {<Mod>: {verdict:
  passed|not_passed|pending, owner, conductor, to, item, fix, pick, scene, next_version, groups, passes}}}`.

## DOES NOT SURVIVE (not handled)

- **a-rival-zoom-mod.** When one walked mod's list holds Camera+ and another's holds the simple zoom mod, the joint list
  holds Camera+ only (the tier never loads both). `check-joint` does not name that difference: it leaves both zoom mods
  out of its comparison with the plain union, and its judge asks only that one zoom mod is on the list.
- **two-rebuilds-on-one-map.** Each mod's rebuild steps run in the order named. A later mod's step that makes a fresh map
  is refused, and so are stations of two mods that overlap. Rebuild scripts that move things outside their stations are
  not read.
- **station-signs.** The in-game signs are each mod's own (its rebuild steps write them). The joint grid key file is the
  map key; the signs are not rewritten.

## PROMISES (each one is owed a test of the same name)

- **joint-list-is-the-union.** The joint tier of two mods resolves to the union of the two mods' resolved small lists,
  with each mod once, nothing missing and nothing refused.
- **joint-list-passes-the-small-list-check.** `check_joint` judges the joint list against the needs of each walked mod
  with the same judge as `small_list.py check`, and finds no fault where each mod's own list has none.
- **a-list-without-cherry-picker-is-refused.** A list that lacks only Cherry Picker fails `small_list.py check` for
  each mod and `check_joint`, and each line names the repair (owner 2026-12-03: every list loads Cherry Picker).
- **joint-list-names-a-dropped-need.** A joint list that lacks a mod that one walked mod needs fails `check_joint`, and
  the line names that mod.
- **joint-tier-refuses-an-unknown-part.** A `joint__` name with a part that is no tier, or with fewer than two parts, is
  no tier.
- **joint-walk-records-each-verdict.** `joint_walk` applies each mod's verdict by itself: a `not_passed` verdict writes
  that mod's walk result and road back; a `passed` verdict moves that mod to `passed`. Each move's `confirmed.joint_walk`
  names the save and every mod of the sitting.
- **a-fail-of-one-mod-leaves-the-other.** A fail, a refusal or an exception on one mod leaves the stage of the other mod
  unchanged, and that mod's own verdict is still applied.
- **a-pending-verdict-moves-nothing.** A mod with verdict `pending` stays at `his_walk`.
- **each-mod-keeps-its-build-check.** For a `passed` verdict, `joint_build_why` checks the mod's build in the joint
  savegame against its own walk identity. A mismatch does not refuse the owner's pass; it is recorded on that mod's
  pass note (`version/passes/<version>.json`, `unchecked.notes`) through `record_owner_pass`.
- **grid-key-names-each-mod.** The grid key of a joint savegame has one row per station, each row with its mod. The
  stations of one mod stay together, in the order of the mods named.
- **station-numbers-do-not-change.** Each station's number in the joint grid key equals its number in its mod's own
  grid key.
- **joint-config-refuses-overlap.** Two mods' stations that share a cell, a later mod's fresh-map step, a mod named
  twice, or fewer than two mods: refused, with the fault named.
- **joint-walk-is-offered-only-at-two.** `joint_offer` returns the mods at `his_walk` when two or more stand there, and
  nothing otherwise. Nothing else waits on it.
- **a-walk-of-one-mod-is-unchanged.** One mod's small-list check, walk config and walk result behave as before.

## LIMITS

None.
