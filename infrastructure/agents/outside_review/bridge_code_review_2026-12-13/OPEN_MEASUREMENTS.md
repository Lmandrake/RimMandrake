# Bridge scan: open measurements, grouped by where they can run

From `MERGED_FINDINGS_v3.json` (2026-12-13, 16:08 PST; origin/main `2f6fbda88c`). Each line is one unverified Problem, with the one measurement that settles it. The finding name is the key in the JSON; `x_measure_where` holds the group. v2's list is kept at `merge/v2/OPEN_MEASUREMENTS_v2.md`.

None of these can run on this Mac. There is no live game here, no RimBridgeServer.Sdk source, no vendored mod source and no decompiled RimWorld source. Each group can run in one sitting at the place its heading names.

33 open Problems: SDK source 1, Archmagi 10, live game 22. v2 had 26 open Problems plus 6 member sites inside verified families. The code-path split (ruling 2) turned 4 of those 6 sites into causes of their own. The other 2 were already causes, or moved into a verified cause.

## SDK source (RimBridgeServer.Sdk): 1

- `family-invokeasync-omits-cancellation-token` (16 units, 371 sites in 95 files). Read `IMainThread.InvokeAsync`: does a queued body that got no token still run after the client cancels? That read settles the finding on its own.
  - Fallback on a live game: stall frames, let one mutating call time out, and see whether its body runs when frames resume.
  - The owner ruled this family one cause. It is kept as one cause, flagged `exception`, to be confirmed.

## Archmagi (decompiled RimWorld via RimSage, vendored mod sources, Windows data root): 10

- `kcsg-sizes-guard-fails-open` (cs03). Read StructureLayoutDef in the vendored VEF source: is there a public `Sizes`, and when is it set?
- `lineage-fate-misreads-nested-destroy` (cs10). Read `Thing.Ingested` and `Thing.TryAbsorbStack`: does Destroy run before the ingest or absorb event is recorded?
- `thing-screen-rects-drops-multicell-things` (cs14). Read the CellRect enumerator and `GenAdj.OccupiedRect`: is the first cell met for an odd footprint ever not its Position?
- `profile-instant-flip-reads-fail` (py01). Read `flipS` in the recorded b_PROFILE.log bundle runs (WB-pipeline-bridge-20261125-192133), and count the 0.0 s flips.
- `biome-quicktest-reads-retired-player-log` (py02). **New as a cause in v3** (it was a member site in v2). Stat the base Player.log on ArchBig against `Logs\Player.log`.
- `read-only-raid-preview-advances-verse-rand` (cs06, description mismatch). **New in v3.** Read `GenCollection.RandomElementWithFallback`: does it draw from Verse.Rand? The call sits outside any `Rand.PushState`. Its sibling, manhunter_preview, pushes state.
- `reimplant-success-true-if-already-same` (cs07, false success). Read `ReimplantXenogerm` for any silent return other than the Biotech check the tool already refuses on.
- `pawn-portrait-stale-file-passes-read-back` (cs14, false success). Read `TextureAtlasHelper.WriteDebugPNG` for a path that returns without writing.
- `pawn-portrait-forcedirty-swallowed` (cs14, false success). Read `PortraitsCache.SetDirty` for a throw path.
- `anomaly-knowledge-nowhere-to-go-message-incomplete` (cs17, false success). Read `ResearchManager.ApplyKnowledge` for two paths: overflow with no project, and a project already finished.

## Live game (a test-profile save on a game box, never a canonical save): 22

### Stall or freeze tests

These share one set-up: hold frames with a long event.

- `tick-timing-cleanup-through-main-thread` (cs04). Freeze frames during `jawa/thing_tick_timing`. Does the call return, and does Busy reset?
- `mapcomp-cleanup-via-main-thread` (cs09). Run the same test with `jawa/map_comp_timing`.
- `tick-wait-timeout-blind-during-stall` (cs08). Stall the main thread during a tick wait, and time the call against timeoutSeconds.
- `scene-slice-wait-is-the-run-budget` (cs16). Stall frames during `jawa/run_scenes`, and time how long the agent is held.

### Tool calls on a test map

- `destroy-batch-pawn-guard-covers-spawned-pawns-only` (cs01). Run destroy_batch over a cell that holds a corpse and a cryptosleep casket with a pawn in it. List what survives.
- `terrain-capture-top-reads-overlay` (cs01). Capture layer=top on a flooded cell, replay it, and read the top grid.
- `get-defs-list-cap-cuts-silently` (cs01). On the full mod list, count ThingDef Human's recipes. Are there more than 64?
- `send-letter-no-read-back` (cs01, false success). Send a letter whose LetterDef a loaded mod suppresses. Compare Find.LetterStack before and after.
- `spawn-batch-stuffless-op-logs-red-error` (cs01, false success). **Its own cause in v3.** Run `ops='Wall:10,20'`, then drain_log for MakeThing.
- `droid-format-tier-set-unchecked` (cs04, false success). **Its own cause in v3.** Call set on a non-droid and on a dead droid, and compare the tier.
- `gene-set-apply-not-read-back` (cs07, false success). **Its own cause in v3.** Apply a gene set with a conflicting gene, and compare the counts.
- `select-things-success-not-read-back` (cs16, false success). **Its own cause in v3.** Select on two maps in one call.
- `objects-remove-no-map-guard` (cs02). Call `jawa/world_objects_remove` on a MapParent whose map is still attached (after a failed map_drop). Read the map list.
- `drive-deepen-levels-has-no-default` (cs12). Call the drive tool with deepenLevels omitted, as under_liquid_pit does, and read the binder's reply. This is also a caller-error case under ruling 3.
- `flowworks-pulse-abandons-a-pulse-in-flight` (cs17). On a paused map with a pulse scheduled in slices, read PulseInFlight at call time.
- `deviation-undo-deletes-prior-journal` (cs18). Run the sequence: A is killed, B sets and reverts, C reads. Read C's priorJournal.
- `alloc-landings-cap-reads-none` (cs18). On the full mod list, read the `landings` count of a 60-min alloc_probe window at speed 3. Can it pass 400?
- `tps-explained-open-scope-double-counts` (cs11). Take a sampler trace of a load with an async long event. Is a waiting frame stored inside an open scope?
- `deepfire-binds-first-type-copy` (cs11) and `mod-hooks-prepatcher-twin-takes-plain-name` (cs16). These are two causes after the split, with one set-up. On a Prepatcher list, count the AppDomain copies of RimMandrakeLuminousPigment and of each mod-hooks assembly, and see which copy each lookup binds.

### Script runs with a save loaded

- `no-throwaway-guard-before-destroying` (py03). Run the three scripts with a CAMPAIGN-profile save loaded. Does a guard refuse?
- `cache-audit-repaints-a-loaded-save` (py05). Run it with a save loaded, then read the hilliness of tiles 100-104.

## Could run on this Mac, not run (done = report)

- `stall-probe-gated-as-mutation` (py08). It is a site of `read-tools-refused-as-mutations`, whose cause is verified. Run `prove_load_stall_probe.py` against a fake bridge with a held driver lock.
