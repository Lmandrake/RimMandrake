## spec

Home: Gimme Some Slack, patch 0.2.1 (0.2.0 passed, tag `mod/GimmeSomeSlack/v0.2.0`). Touches: FlowWorks (its defs only).
Rule: `design/RimMandrake/standing_rulings.md` §A need that crosses two mods (his yes, `OWNER:1795993180778967302`).

His words, 2026-11-29 2:18 PM PST (`OWNER:1795990737436647888`), at his walk of FlowWorks 0.1.0, picture
`design/RimMandrake/validation_holding/flowworks_walk_20261129/pasted_image_10.jpg`: "I've told you this before. The
electric cables need to go into pipe devices like pumps that take pipe connections in all directions from diagonals...
otherwise they look like they come in through a pipe connector and it looks very odd."

The picture shows `RM_LiquidPump` (1x1, a flanged port on each side) with a cord that runs straight up into its south
flange. The likely cause, read from the code (not seen live): a conduit run that continues UNDER a machine ends at a
device stub on the face midpoint between the open cell and the covered cell (`CordGraph` stub, `NodeType.StubDevice`),
and the slide-under rule of `CORD_PLUG_FIX_FINDS_THE_PIPE_SLOT` never applies on that path. The pump's south flange spans
x 0.40 to 0.60 of the cell (measured from the shipped art); the slide rule's plug point (0.18 from the cell corner) misses
it, so a plain lead from a conduit beside the pump does not explain the picture.

Parts:
1. The contract, in Gimme Some Slack: `RimMandrake.GimmeSomeSlack.CordEntryExtension` (a DefModExtension), field
   `entry`: `Side` (the default for a def that carries none: today's slide-under rule) or `Corners` (the cord meets the
   device at a cell corner of its footprint, on a 45 degree diagonal, on every path, a conduit run under the device
   included; never at a cell-edge midpoint, where pipe ports sit).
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

## criteria

- The census is green on the build and was seen red, for each FlowWorks pipe device, before the declarations went in.
- The offline C# checks: every cord into a declared 4-port device, from a conduit beside it or a run under it, meets the
  footprint near a cell corner, at least 0.4 cell from every port midpoint, and arrives on a diagonal.
- A device with no declaration lays exactly as before (the existing slide-under checks stay green).
- Gimme Some Slack's source names no FlowWorks defName for cord entry.

## refs

file: src/RimMandrake/GimmeSomeSlack/Source/Core/CordGraph.cs
file: src/RimMandrake/GimmeSomeSlack/Source/CordWorldAdapter.cs
file: src/RimMandrake/FlowWorks/Defs/LiquidTypes/ThingDefs/RM_LiquidPump.xml
def: ThingDef/RM_LiquidPump
