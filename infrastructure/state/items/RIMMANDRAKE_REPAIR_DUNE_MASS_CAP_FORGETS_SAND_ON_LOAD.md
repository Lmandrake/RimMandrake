## spec
Vanilla 1.6 `SandGrid.ExposeData` restores the depth grid but never `totalDepth` (RimSage, Verse/SandGrid.cs), so
`map.sandGrid.TotalDepth` reads about 0 after every save load. MovingDunes' influx mass cap reads it
(`MapDuneField.TotalDepth` -> `RM_DuneKernel.RunInflux`: `f.TotalDepth >= cap`), so after each load the cap counts only the
sand added since that load. Restore the total after load, e.g. a postfix on `SandGrid.ExposeData` (Scribe loading) that sums
the grid, beside `Patch_SandGrid_CanHaveSand`. This also mends Stillsand's and any other reader.

## verify
On a loaded save with sand, `sandGrid.TotalDepth` equals the sum of the cell depths within 1e-2. Red on main
(2026-11-29: -0.0127 after one write on the loaded Pyrelands walk save, whose ash covers much of the map).

## criteria
TotalDepth matches the grid sum after a load; the influx cap binds on a loaded save as on a fresh one.

## refs
file: src/RimMandrake/MovingDunes/Source/MapDuneField.cs
file: src/RimMandrake/MovingDunes/Source/Kernel/RM_DuneKernel.cs
