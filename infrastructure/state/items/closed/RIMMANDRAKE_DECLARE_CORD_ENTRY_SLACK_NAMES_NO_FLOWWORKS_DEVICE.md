## spec

Home: Gimme Some Slack, patch 0.2.1 (0.2.0 passed, tag `mod/GimmeSomeSlack/v0.2.0`). Touches: FlowWorks (its defs only).
Rule: `design/RimMandrake/standing_rulings.md` §A need that crosses two mods (his yes, `OWNER:1795993180778967302`).

His words, 2026-11-29 2:18 PM PST (`OWNER:1795990737436647888`), at his walk of FlowWorks 0.1.0, picture
`design/RimMandrake/validation_holding/flowworks_walk_20261129/pasted_image_10.jpg`: "I've told you this before. The
electric cables need to go into pipe devices like pumps that take pipe connections in all directions from diagonals...
otherwise they look like they come in through a pipe connector and it looks very odd."

The picture shows `RM_LiquidPump` (1x1, a flanged port on each side) with a cord that runs straight up into its south
flange. The cause, measured live on Steve1 on 2026-11-29 (`live_probes/cord_entry_pump_live.py`, run 2 on the first build,
`design/concepts/GimmeSomeSlack/version/evidence/cord_entry_live_20261129/run2_build1_mod_failure.json`): the pump is
PassThroughOnly, so the cord snapshot read its cell as open ground. A conduit run under the pump was then drawn as a plain
cord along the cell's centre line, through two opposite flanges, to a junction under the pump; and a lead from a conduit
beside it could wander over the pump's cell and enter through a side flange. An undeclared PassThroughOnly device (the
vanilla Heater, the scene's control) still draws so; that is the default and not this item's scope.

Parts:
1. The contract, in Gimme Some Slack: `RimMandrake.GimmeSomeSlack.CordEntryExtension` (a DefModExtension), field
   `entry`: `Side` (the default for a def that carries none: today's slide-under rule) or `Corners` (the cord meets the
   device at a cell corner of its footprint, on a 45 degree diagonal, on every path, a conduit run under the device
   included; never at a cell-edge midpoint, where pipe ports sit). A cell under a Corners device is a Device block in
   the cord snapshot (`Core/SnapshotBlock.cs`), walkable or not, so the conduit under it is hidden.
2. FlowWorks declares `Corners` on each powered pipe device in its own def, in a `<li>` with
   `MayRequire="mandrake.rm.gimmesomeslack"`, so the declaration is skipped when Gimme Some Slack is absent.
3. Gimme Some Slack keeps no FlowWorks defName for cord entry: the code reads the declaration only.
4. The census check, owned by Gimme Some Slack: `src/RimMandrake/GimmeSomeSlack/selftest_gss_cord_entry_census.py`.
   It reads the defs of every mod of the joint small list of Gimme Some Slack and FlowWorks that lives in this repo. It is
   red for a def that takes a cord (power, or the conduit-ruin tag) and joins pipes, with no declaration; and for a
   declaration that breaks the contract (an unknown entry, an entry that is not port-clear on a pipe device, a
   declaration in another mod with no MayRequire on Gimme Some Slack).

His look: a Gimme Some Slack station on a joint walk with FlowWorks (§One walk may cover several mods). Opening the 0.2.1
version record and its station is the pipeline's step after this build.

## verify

`python3 src/RimMandrake/GimmeSomeSlack/selftest_gss_cord_entry_census.py` exits 0 (red on the base: no contract, so
every FlowWorks pipe device is undeclared). `python3 src/RimMandrake/Utils/selftest_gimmesomeslack.py --no-export` passes
with the new corner-entry checks in `Source/SelfTest/CordSlideUnderChecks.cs` (red on the parent code: a declared device
takes the 0.18 slide point, and a run under it ends on the face midpoint).

Live check (kind A): `python.exe src/RimMandrake/GimmeSomeSlack/live_probes/cord_entry_pump_live.py [--fresh-map]`, on a
game whose list holds both mods. Run 2 on the first build: MOD FAILURE (an entry 0.08 cell from a port on each pump). Run 3
on the fixed build: SUCCESS (every pump entry 0.13 from a corner, 0.37 from a port; the control Heater 0.06 from a port).

## criteria

- The census is green on the build and was seen red, for each FlowWorks pipe device, before the declarations went in.
- The offline C# checks: every cord into a declared 4-port device, from a conduit beside it or a run under it, meets the
  footprint within 0.2 cell of a cell corner, at least 0.35 cell from every port midpoint, and arrives on a diagonal.
- A device with no declaration lays exactly as before (the existing slide-under checks stay green).
- Gimme Some Slack's source names no FlowWorks defName for cord entry.

## refs

file: src/RimMandrake/GimmeSomeSlack/Source/Core/CordGraph.cs
file: src/RimMandrake/GimmeSomeSlack/Source/CordWorldAdapter.cs
file: src/RimMandrake/FlowWorks/Defs/LiquidTypes/ThingDefs/RM_LiquidPump.xml
def: ThingDef/RM_LiquidPump
