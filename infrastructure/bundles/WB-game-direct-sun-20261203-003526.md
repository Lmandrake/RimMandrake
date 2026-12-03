# WB-game-direct-sun-20261203-003526

System: game:direct-sun. Seat BENCH. Run 2026-12-02 (PST).

## Members

- `RIMMANDRAKE_STRIP_HELD_BIOMES_LEGACY_SUN_FIELDS_AT_LIFT`: REFUSED (owner hold). Stillsand, FeverWood and
  Contagion are HELD BY OWNER 2026-11-16 (`mod_owner_hold.py show`, read this run). Every part is a def or DLL build
  on those mods. The acceptance check (`selftest_direct_sun.py --only every_biome,air_heat,settings --no-mutate
  --held-is-fail`) is red on the 5 HELD lines only; every other row PASS. Homed `game:direct-sun`, shaped (owner
  route + outcome check), parked with `rimflow block --kind owner`. No code changed.

## State

Done. Nothing open in this bundle beyond the owner's lift.
