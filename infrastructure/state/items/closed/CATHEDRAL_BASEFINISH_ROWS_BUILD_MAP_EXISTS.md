## spec
Re-filed from UNPROVEN_LIVE_LEGS_TRIAGE_1 (triage of RUSTCATHEDRAL_BASE_FINISH_BUILD_1 A5-A9, verdict NEEDS A TOOL;
the map is NOT the blocker any more).
The item that filed the triage assumed A5-A9 needed a generated Cathedral map that could not exist until the repaint.
It can exist today: `python.exe src/RimMandrake/Utils/live_site.py --biome RM_RustCathedral` sets the current
quicktest tile's biome, commits, and runs `Actions\Regenerate Current Map` (which honours the tile's biome), the
recipe proven live 2026-10-01 for Stillsand. A live_proofs line `live-site A<n>: <that command>` makes the supervisor
stage it before the proof.

The rows are built: `src/RimMandrake/RustCathedral/validation.py`, chain `base_finish`. The chain regenerates the map three
times, so it runs only where the current map is already `RM_RustCathedral`; elsewhere every row reads UNMEASURED and names
the `live_site.py` command.
- A5 line-cycle: a roll lowers bands 1 to 3 by one and leaves the worst band; the off arm; switched off mid-roll.
- A6 hum reading: GONE. The user switched the hum reader trait, its primer book and the readout off on 2026-12-22
  (`design/RimMandrake/biome_switch_off_2026-12-22.md`; code removed in ec181bb782). There is nothing to prove.
- A7 eels: living eels on a fresh map, every eel on water at each of ten looks over 5000 ticks.
- A8 strays: dried-out corpses within 8 cells of the edge, none alive.
- A9: the off arm of each of the three toggles.

## criteria
A1 L0 (met): `python3 src/RimMandrake/RustCathedral/selftest_rustcathedral_basefinish_rows.py` (a fake game: the faithful one
passes every row, and each of eleven planted faults turns its own row red), `validation.py` STATIC and the basefinish selftest.
A2 L2 (open): live, the eight `base_finish` rows read PASS on a Cathedral map, proving RUSTCATHEDRAL_BASE_FINISH_BUILD_1 A5, A7,
A8 and A9. The two eel rows need a tile whose map has water (a river or a coast); on a dry map they read UNMEASURED.
    python.exe src/RimMandrake/Utils/live_site.py --biome RM_RustCathedral      then
    python.exe src/RimMandrake/Utils/modcheck/cli.py run RustCathedral --chains base_finish
