# WreckedMachines redraw: the look

Pick sheet: [Open the machine review](http://localhost:41759/?t=3Lti2kh8qKn5HdatdSj2Ig)

The sheet offers the 19 newly redrawn machines, one row per grade. Each selection starts as an agent suggestion. Smelter remains the approved prototype and appears as reference context.

The four grades read left to right on the map: **Wrecked**, **Kludged**, **Refurbished**, **Original**. Refurbished is a competent repair with the wrong technology; Original is a separate new redraw. All comparison art is cold and unlit.

## Saved map

Keeper: `WRECKEDMACHINES_REDRAW_20261213_R9_FIXED`.

Returned save: `/home/mandrake/rm/runs/conductor_jobs/05cc117a8c824be591046a134002e6f7/live/J20261214T034730Z-86b1bb/capture/keepers/WRECKEDMACHINES_REDRAW_20261213_R9_FIXED.rws`.

The 250×250 comparison map retains the eight original walk stations in the middle. The 19 labelled perimeter grids show 16 machines each. Facing rows run south, east, north, west from the bottom of each grid to its top. Static originals are turned explicitly for this comparison. The single-facing Psychic Emanator has its four grades in the original walk and needs no rotation grid. The Ancient Component is an item, outside the machine redraw.

| Grid | Machine | Grid rectangle x,z,width,height |
|---|---|---|
| R1 | Automated alloy forge | 12,8,32,32 |
| R2 | Automated ammunition press | 48,8,32,32 |
| R3 | Automated assembler | 84,8,32,32 |
| R4 | Autofarmer | 120,8,32,32 |
| R5 | Autoloom | 156,8,32,32 |
| R6 | Automated biofuel refinery | 192,8,32,32 |
| R7 | Automated cannery | 12,44,32,32 |
| R8 | Conveyor oven | 48,44,32,32 |
| R9 | Conveyor crematorium | 84,44,32,32 |
| R10 | Automated distillery | 120,44,32,32 |
| R11 | Automated drill platform | 156,44,32,32 |
| R12 | Automated fishfarm | 192,44,32,32 |
| R13 | Medicine granulator | 12,180,32,32 |
| R14 | Automated machining bay | 48,180,32,32 |
| R15 | Automated masonry saw | 84,180,32,32 |
| R16 | Automated mincer | 120,180,32,32 |
| R17 | Neutroamine synthesizer | 156,180,32,32 |
| R18 | Vanometric power cell | 192,180,32,32 |
| R19 | Automated smelter | 12,216,32,32 |

## Evidence

`Evidence/native_proof_index.json` records the 20 lines and 312 installed texture slots: 292 new grade/facing pictures, four shared Autofarmer foundations, and 16 retained Smelter prototype pictures. Each new picture has an independent art report. Autofarmer references show its complete shared foundation and moving upper together.

`Evidence/OUTSIDE_OUTPUTS.md` cites the outside output files by absolute path, with hashes in the companion inventory. `RUN_CAPTURE.md` records the exact small-list profile and capture/reload procedure. Final assembled-image and sheet receipts: `Evidence/combined_evidence_summary.json`.

Psychic Emanator details are judged from the enlarged human panels and actual 128 px/cell close views. Its small 32 px/cell overview alone carries a transient power-status icon over some details. The focused detail read is recorded in the evidence.
