# WreckedMachines redraw capture

Run this after all nineteen redraw sets and their installation patches have landed. The capture is an art review;
the locked 0.1.0 gameplay checks and bars remain the gameplay evidence. ArchBig and ArchSmall are held, so use the
Steve testlane. This preparation did not submit a job, restart a game or take either Archmagi bridge.

The exact tooling tier is `wreckedmachines_art_review`: it derives every member of `wreckedmachines_solo` and adds
only `mandrake.rm.rimdefdump`. All five DLCs, Character Editor, Cherry Picker and advanced zoom remain required.
The proof deploys WreckedMachines, FlowWorks and RimDefDump before resolving/loading the tier; RimDefDump was absent
from Steve's installed-mod scan during preparation. Its deployed tree supplies the missing tooling, without adding
gameplay content. The worker also attests its deployed trees and companion against the job's published SHA.

Before submitting, read the control hook. Substitute the published SHA containing **all** art and this capture route:

```sh
python3 src/RimMandrake/rimflow/control.py hook
python3 src/RimMandrake/Utils/testq/testq.py submit RIMMANDRAKE_REDRAW_WRECKEDMACHINES_LEVELS_SMELTER_IS_PROTOTYPE --for-item RIMMANDRAKE_REDRAW_WRECKEDMACHINES_LEVELS_SMELTER_IS_PROTOTYPE --proofs A1 --profile tier:wreckedmachines_art_review --purpose fix --by BENCH --sha FINAL_PUBLISHED_SHA --lane stevedesktop --deploy WreckedMachines --deploy FlowWorks --deploy RimDefDump
```

The item's `infrastructure/state/live_proofs/…txt` contains the A1 command. The worker runs it with its game lock and
instance-specific paths. It builds the eight original walk stations and nineteen labelled sixteen-machine grids on
a fresh quicktest map. Each requested Thing.Rotation is built explicitly and read back, including static base defs;
these are dev-scene review facings, and do not claim that the player can rotate a nonrotatable building. No image is
rotated by this script. Original/static graphics retain their engine draw behavior, visible in the captures.

The script pauses and reads a stable tick, removes hostile interference, requires clear daytime, dismisses load
modals and clears the UI. It photographs all eight stations, their close detail tiles, all nineteen overview grids,
and every one of the 304 grade/facing machines plus all four single-facing psychic emanator grades at a measured
128 pixels per cell. `play_zoom.shoot` supplies its
existing visibility/calibration checks and stitching. Every crop, full-frame/probe file, camera reply and paused
tick read is retained. `rotation_walk.json` includes all eighty runtime ThingDef graphicData/size/rotatable bindings
and actual `jawa/thing_graphic` material/texture reads, including the psychic emanator and static Original routes.
The public static AutofarmerBaseGraphic/AutofarmerMachineGraphic fields are read separately through the existing
read-only `mod_settings_field` getter; these are actual loaded graphic values, not a guessed def route.
Overrides of Print are reported by that API; the photographs show what finally rendered.

The unique review keeper is verified by `reviewmap.save_keeper` and copied into `keepers/` with its sign sidecar,
before the dump/capture boundary. The staged map and `rotation_walk.json` survive a later transport failure.
These are state comparisons, with no event aftermath, so no owner-facing START/AFTER twin is owed. The original
walk builder's unique `_BASE` save is independently verified as a staging intermediate. It is not the review keeper.

`jawa/rimdefdump_run(mode='all')` proves a newly published full capture. Its actual manifest and def files are copied
under `DefDump/captures/<capture>/`. This is a verification capture of the named tooling tier, not a replacement for
the frozen official design dump. No source-XML fallback is labelled a measured size.
The bridge's 60-second capability waiter can expire while the producer still writes. In that case the script never
reissues the dump: it polls for one newly published full capture, rejecting old, incomplete or ambiguous directories,
and opens a fresh bridge connection after completion. The original timeout reply stays in the audit record. A producer
that publishes nothing is refused after the local hang guard. No global bridge timeout changes.

At completion, `proof_A1.log` prints `ARTIFACT_BUNDLE_WSL <absolute zip path>`. Testq's result JSON contains the
remote proof-log artifact path. Read that log over `mandrake@stevedesktop-wsl`, then return the named ZIP with
`rsync -av --protect-args` to the conductor job's `live/` folder on Archmagi. The ZIP contains actual PNGs, raw
bridge replies, keeper/sidecar, the fresh DefDump and `artifact_manifest.json` hashes. Verify those hashes after
unpacking. Read every station and facing before exposing the review to the owner; capture completion is no art verdict.

Camera map identities have two supported forms: map_info's numeric unique ID and camera_state's `Map_<id>` load ID.
The capture compares their canonical unique IDs; a different, missing or unknown ID is refused.

The ticket's A2 proof resumes the already saved scene with `--capture-existing <keeper SHA256>`. It checks both the
artifact and actual Saves copy against that hash, verifies the current map/tick and ordered runtime/config list,
and reads back every grid and single-facing machine's identity, position and facing before capturing. It builds,
loads and exports nothing. `resume_identity.json` records those checks. The failed A1 remains unchanged; A2 gets its
own exact command/source SHA and result. Keeper and runtime metadata can return before the image pass, and partial
`captures.json` plus PNGs can return incrementally. A completed dump is required in the staged folder.

For measured sheet sizes, use the existing importer on the returned `DefDump` root:

```sh
python3 src/RimMandrake/Utils/defdump_db_tick.py tick --root RETURNED_DEFDUMP_ROOT
```

`scale_panel.Resolver(db_path=Path(RETURNED_DEFDUMP_ROOT)/'defs.sqlite')` reads that normal imported database directly.
The default resolver instead reads `game_paths.DUMP_ROOT/defs.sqlite`. To isolate the sheet, return the actual worker
instance's `Config/ModsConfig.xml` too. Its userdata directory is the parent of `DefDump` in the endpoint's real
`capturePath`; convert the logged Windows path to WSL form and rsync that exact `Config/ModsConfig.xml` from Steve.
Hash the returned file, and compare its ordered `activeMods` package IDs (case-insensitively) with
`rotation_walk.json`'s `running.packageIds`. A mismatch is a changed load/config, not a usable capture attribution.
This config is a separate returned artifact; the capture ZIP does not promise to contain it.

Place that actual Config directory beside the returned DefDump and set `RM_GAME_USERDATA` to their parent for the
sheet process. `game_paths` then resolves both the dump and ModsConfig inside the isolated snapshot. Run the importer
above and the existing sheet builder in that environment. This preserves Archmagi's current config and frozen
official dump. `scale_panel` uses this database directly, not `game_defs`' full-list index. Cross-check Original and
Refurbished routes against `rotation_walk.json` before building the existing art sheet.

When an Archmagi game is released, copy the review `.rws` into that game's `game_paths.SAVES` and its `.signs.txt`
into `JawaBenchReviewSigns/<save>.txt`, then load it on the same tooling tier. Use the supported game/bridge lock
workflow. Until then, returned screenshots, readbacks and the dump can be inspected offline without touching a held game.

A3 recaptures R9 in place after the original keeper's invalid overlap is normalized by RimWorld's load pass.
The original saved VoidMonolith18489 overlapped a machine. The actual producer log shows
`Map.FinalizeLoading -> GenSpawn.Refund -> Tried to destroy non-destroyable thing VoidMonolith18489`;
after loading, the protected object is absent from the spawned R9 census. A3 builds, removes and moves nothing.
It verifies exactly the existing sixteen machines and one R9 sign book in the rectangle, all387 machine art
bindings/locations, the ordered23mod list, and all27 persisted sign books. A foreign or missing object refuses.

A3's explicit site uses the existing `live_site.py --save` route to load the original exact keeper. A deploy-plan
change such as About.xml drift can restart the lane; an absent site leaves this deploy proof at the menu.
RimWorld1.7.5028 `Verse.Game.LoadGame` (Game.cs:637–644) executes `DoSingleTick` before pausing on load.
The original keeper and tick14001 record remain immutable. An explicit record copy expects exactly14002,
with no accepted tick range. The helper saves a new clean keeper before photographing the17 R9 frames.

It then plain-loads that NEW keeper through the same supported loader and verifies the explicit next tick14003,
all387 machine art/locations, exact R9 objects and27books again. The new log segment must contain no errors or
broken cross-references. The original invalid-on-load keeper,396pictures and every failed setup attempt remain
historical. The final look uses the new clean keeper,379unaffected historical pictures at14001 and17R9pictures
at14002, with the structural identity proof connecting them. All R9 output is separate under
`20261213_R9_scene_repair`; no full restage, export or art change is performed.
