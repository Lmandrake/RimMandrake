// Offline tests of Fire-start mark (Ignition 0.2.0, bar fire_start_mark).
// Bar: "After a large fire the player finds a mark on the map where the fire started and reads what lit it."
// Covers: placement only for large fires (>= LargeFireCells), switch off places no mark, all five cause classes
// (lightning, blast, order, named creature/device, unknown), survival through spread, extinction and save/load
// round-trip, fade with the burn scar, and shipped ThingDef selectability.
using System;
using System.Collections.Generic;
using System.IO;
using System.Xml;

namespace RimMandrake.Ignition.SelfTest
{
    internal static class FireStartMarkTests
    {
        public static string DefsDir;

        public static void Run(TestRunner t)
        {
            t.RunCase("fire_start_mark/large_fire_places_mark_small_fire_does_not", () =>
            {
                var k = new RM_BurnRecordKernel();
                var origin = new Cell2(10, 10);
                k.NoteOrigin(origin, 100, "blast", "unknown");
                for (int dx = 1; dx < RM_BurnRecordKernel.LargeFireCells - 1; dx++)
                    k.NoteSpread(new Cell2(10 + dx - 1, 10), new Cell2(10 + dx, 10), 100 + dx * 20);

                // Still one cell short of LargeFireCells: no mark yet.
                List<RM_FireIncident> before = k.CollectMarksToPlace(true, 200);
                TestRunner.AssertEqual(0, before.Count, "fire under LargeFireCells places no mark");

                // Reaches LargeFireCells: with switch OFF still places no mark.
                k.NoteSpread(new Cell2(10 + RM_BurnRecordKernel.LargeFireCells - 2, 10),
                    new Cell2(10 + RM_BurnRecordKernel.LargeFireCells - 1, 10), 250);
                List<RM_FireIncident> disabled = k.CollectMarksToPlace(false, 260);
                TestRunner.AssertEqual(0, disabled.Count, "fireStartMarkEnabled=false places no mark");

                // Switch ON: places exactly one mark at the exact origin cell, never duplicated on a later tick.
                List<RM_FireIncident> due = k.CollectMarksToPlace(true, 300);
                TestRunner.AssertEqual(1, due.Count, "large fire places one mark");
                TestRunner.AssertEqual(origin, due[0].Origin, "mark placed at the fire's start cell");
                TestRunner.AssertEqual("blast", due[0].Cause, "mark preserves blast cause");
                List<RM_FireIncident> again = k.CollectMarksToPlace(true, 400);
                TestRunner.AssertEqual(0, again.Count, "already-placed mark is never duplicated");
                Console.WriteLine($"  fire_start_mark/large_fire_places_mark_small_fire_does_not: threshold={RM_BurnRecordKernel.LargeFireCells}, origin=({origin.X},{origin.Y})");
            });

            t.RunCase("fire_start_mark/all_five_causes_read_plainly_and_distinctly", () =>
            {
                string lightning = RM_BurnRecordKernel.FormatInspect("lightning", "unknown", 12);
                string blast = RM_BurnRecordKernel.FormatInspect("blast", "unknown", 10);
                string order = RM_BurnRecordKernel.FormatInspect("order", "Ada", 9);
                string creature = RM_BurnRecordKernel.FormatInspect("creature", "Boomrat", 14);
                string device = RM_BurnRecordKernel.FormatInspect("declared_device", "FuelPost", 8);
                string unknown = RM_BurnRecordKernel.FormatInspect("vanilla", "unknown", 7);

                TestRunner.AssertTrue(lightning.ToLowerInvariant().Contains("lightning"), $"lightning text: {lightning}");
                TestRunner.AssertTrue(blast.ToLowerInvariant().Contains("blast"), $"blast text: {blast}");
                TestRunner.AssertTrue(order.ToLowerInvariant().Contains("order") && order.Contains("Ada"), $"order text: {order}");
                TestRunner.AssertTrue(creature.Contains("Lit by creature: Boomrat."), $"creature text: {creature}");
                TestRunner.AssertTrue(device.Contains("Lit by device: FuelPost."), $"device text: {device}");
                TestRunner.AssertTrue(unknown.ToLowerInvariant().Contains("unknown"), $"unknown text: {unknown}");

                var unique = new HashSet<string> { lightning, blast, order, creature, device, unknown };
                TestRunner.AssertEqual(6, unique.Count, "every cause produces distinct inspect text");
                Console.WriteLine("  fire_start_mark/all_five_causes_read_plainly_and_distinctly: 6 distinct cause texts verified");
            });

            t.RunCase("fire_start_mark/every_cause_has_its_own_pane_words_and_no_code_name_gets_in", () =>
            {
                void Words(string cause, string actor, string want, string wantName)
                {
                    string got = RM_BurnRecordKernel.CauseWords(cause, actor, out string name);
                    TestRunner.AssertEqual(want, got, $"words for {cause}/{actor}");
                    TestRunner.AssertEqual(wantName ?? "(none)", name ?? "(none)", $"name for {cause}/{actor}");
                }
                Words("lightning", "unknown", "Lightning", null);
                Words("flashstorm", "Ada", "Lightning", null);
                Words("hot_blast", "unknown", "Blast", null);
                Words("hot_blast", "boomrat", "BlastNamed", "boomrat");
                Words("fire_order", "unknown", "Order", null);
                Words("fire_order", "Ada", "OrderNamed", "Ada");
                Words("declared_device", "unknown", "Device", null);
                Words("declared_device", "Torch lamp", "DeviceNamed", "Torch lamp");
                Words("declared_device", "RM_IgnitionFixture_DeclaredIgniter", "Device", null);
                Words("attached", "", "Creature", null);
                Words("attached", "fire-hawk", "CreatureNamed", "fire-hawk");
                Words("burn_query", "PyrelandsClock", "Incoming", null);
                Words("vanilla", "unknown", "Unknown", null);
                Words(null, null, "Unknown", null);
                Words("othermod_silent_id", "OtherModClock", "Unknown", null);
                Words("othermod_silent_id", "fire-hawk", "UnknownNamed", "fire-hawk");
                TestRunner.AssertTrue(RM_BurnRecordKernel.DeclareCause("othermod_pane_burn", "a wildfire on the wind"), "words declared");
                Words("othermod_pane_burn", "OtherModClock", "Declared", "a wildfire on the wind");
                Console.WriteLine("  fire_start_mark/every_cause_has_its_own_pane_words_and_no_code_name_gets_in: 17 cases");
            });

            t.RunCase("fire_start_mark/label_beside_the_mark_names_the_cause_in_a_few_words", () =>
            {
                // The user's walk of 2026-12-12: nobody found a mark. The words drawn beside the mark are the cause alone.
                string lightning = RM_BurnRecordKernel.FormatCauseLabel("lightning", "unknown");
                string blast = RM_BurnRecordKernel.FormatCauseLabel("blast", "unknown");
                string device = RM_BurnRecordKernel.FormatCauseLabel("declared_device", "Igniter");
                TestRunner.AssertEqual("Lit by lightning", lightning, "lightning label");
                TestRunner.AssertEqual("Lit by a hot blast", blast, "blast label");
                TestRunner.AssertEqual("Lit by device: Igniter", device, "device label names the device");
                TestRunner.AssertTrue(!lightning.EndsWith(".") && lightning.Length < 40, "label has no full stop and stays short");
                Console.WriteLine($"  fire_start_mark/label_beside_the_mark: '{lightning}' | '{blast}' | '{device}'");
            });

            t.RunCase("fire_start_mark/a_caller_cause_id_never_reaches_the_label", () =>
            {
                // Pyrelands 0.3.0 visit 2 (2026-12-12, burn_line_t2_hour_01_ring.jpg): the mark read 'Lit by pyrelands_burn
                // (PyrelandsClock)': a calling mod's internal cause id and type name, passed through raw. The words beside a
                // mark are a player's words: an undeclared caller id never shows, and an actor that is a code name never shows.
                string raw = RM_BurnRecordKernel.FormatCauseLabel("othermod_burn", "OtherModClock");
                string rawNoActor = RM_BurnRecordKernel.FormatCauseLabel("othermod_standing_burn", "unknown");
                string rawPawn = RM_BurnRecordKernel.FormatCauseLabel("othermod_hawk", "fire-hawk");
                TestRunner.AssertEqual("Started from an unknown cause", raw, "undeclared id and a code-name actor: no raw text");
                TestRunner.AssertEqual("Started from an unknown cause", rawNoActor, "undeclared id, no actor: no raw text");
                TestRunner.AssertEqual("Lit by fire-hawk", rawPawn, "undeclared id with a player-word actor names the actor");
                TestRunner.AssertEqual("Fire started here. Started from an unknown cause. Spread across 40 cells.",
                    RM_BurnRecordKernel.FormatInspect("othermod_burn", "OtherModClock", 40),
                    "inspect text gives the unknown cause without the raw id or actor");
                Console.WriteLine($"  fire_start_mark/a_caller_cause_id_never_reaches_the_label: '{raw}' | '{rawNoActor}' | '{rawPawn}'");
            });

            t.RunCase("fire_start_mark/a_caller_declares_the_words_a_player_reads", () =>
            {
                // The contract (Ignition owns it; the calling mod declares against it): DeclareCause(id, words) gives a caller's
                // cause id the words after 'Lit by'. Words that are themselves a code name are refused, and the id stays unknown.
                TestRunner.AssertTrue(RM_BurnRecordKernel.DeclareCause("othermod_wildfire", "a wildfire on the wind"), "plain words accepted");
                TestRunner.AssertEqual("Lit by a wildfire on the wind",
                    RM_BurnRecordKernel.FormatCauseLabel("othermod_wildfire", "OtherModClock"), "declared words, actor code name dropped");
                TestRunner.AssertEqual("Lit by a wildfire on the wind",
                    RM_BurnRecordKernel.FormatCauseLabel(" othermod_wildfire ", "unknown"), "declared id read trimmed");
                TestRunner.AssertTrue(!RM_BurnRecordKernel.DeclareCause("othermod_x", "othermod_x"), "an underscore id as words is refused");
                TestRunner.AssertTrue(!RM_BurnRecordKernel.DeclareCause("othermod_y", "OtherModClock"), "a type name as words is refused");
                TestRunner.AssertTrue(!RM_BurnRecordKernel.DeclareCause("", "a fire"), "an empty id is refused");
                TestRunner.AssertTrue(!RM_BurnRecordKernel.DeclareCause("othermod_z", "  "), "empty words are refused");
                TestRunner.AssertTrue(!RM_BurnRecordKernel.DeclareCause("lightning", "a spark"), "Ignition's own causes cannot be redeclared");
                TestRunner.AssertEqual("Started from an unknown cause",
                    RM_BurnRecordKernel.FormatCauseLabel("othermod_y", "OtherModClock"), "a refused declaration leaves the id unknown");
                TestRunner.AssertEqual("Lit by lightning", RM_BurnRecordKernel.FormatCauseLabel("lightning", "unknown"),
                    "Ignition's own causes keep their words");
                TestRunner.AssertEqual("Lit by creature: fire-hawk", RM_BurnRecordKernel.FormatCauseLabel("creature", "fire-hawk"),
                    "a burning creature keeps its words");
                Console.WriteLine("  fire_start_mark/a_caller_declares_the_words_a_player_reads: declared, refused and own causes verified");
            });

            t.RunCase("fire_start_mark/survives_spread_reload_and_extinction_then_fades_with_scar", () =>
            {
                var k = new RM_BurnRecordKernel();
                var start = new Cell2(4, 8);
                k.NoteOrigin(start, 50, "lightning", "unknown");
                // Spread 3 cells before save, then reload, then spread 3 more cells after reload.
                k.NoteSpread(start, new Cell2(5, 8), 80);
                k.NoteSpread(new Cell2(5, 8), new Cell2(6, 8), 110);
                k.NoteSpread(new Cell2(6, 8), new Cell2(7, 8), 140);

                BurnRecordSnapshot snap = k.SaveState();
                var reloaded = new RM_BurnRecordKernel();
                reloaded.LoadState(snap);

                reloaded.NoteSpread(new Cell2(7, 8), new Cell2(8, 8), 180);
                reloaded.NoteSpread(new Cell2(8, 8), new Cell2(9, 8), 220);

                // Even after the flames go out, the incident keeps its origin and cause and places the mark.
                List<RM_FireIncident> due = reloaded.CollectMarksToPlace(true, 500);
                TestRunner.AssertEqual(1, due.Count, "reloaded fire places its mark once large");
                TestRunner.AssertEqual(start, due[0].Origin, "reloaded mark keeps original start cell");
                TestRunner.AssertEqual("lightning", due[0].Cause, "reloaded mark keeps original cause");
                TestRunner.AssertEqual(6, due[0].BurnedCells, "reloaded mark counts cells across save boundary");

                // Fade with scar: fresh mark stays; aged past MarkFadeTicks or regrown past MinMarkTicksBeforeRegrowthFade fades.
                TestRunner.AssertTrue(!RM_BurnRecordKernel.ShouldFadeMark(500, 10000, false), "fresh mark stays");
                TestRunner.AssertTrue(!RM_BurnRecordKernel.ShouldFadeMark(500, 10000, true), "fresh mark stays even if regrowth is early");
                TestRunner.AssertTrue(RM_BurnRecordKernel.ShouldFadeMark(500, 500 + RM_BurnRecordKernel.MinMarkTicksBeforeRegrowthFade, true),
                    "regrown scar fades mark after grace period");
                TestRunner.AssertTrue(RM_BurnRecordKernel.ShouldFadeMark(500, 500 + RM_BurnRecordKernel.MarkFadeTicks, false),
                    "old mark fades with scar after MarkFadeTicks");
                Console.WriteLine("  fire_start_mark/survives_spread_reload_and_extinction_then_fades_with_scar: reload + fade verified");
            });

            t.RunCase("fire_start_mark/shipped_def_is_selectable_floor_mark", () =>
            {
                string dir = DefsDir;
                if (string.IsNullOrEmpty(dir))
                    dir = Path.GetFullPath(Path.Combine("src", "RimMandrake", "Ignition", "Defs"));
                string xmlPath = Path.Combine(dir, "ThingDefs", "RM_Ignition_FireStartMark.xml");
                TestRunner.AssertTrue(File.Exists(xmlPath), $"RM_Ignition_FireStartMark.xml exists at {xmlPath}");
                var doc = new XmlDocument();
                doc.Load(xmlPath);
                XmlNode def = doc.SelectSingleNode("/Defs/ThingDef[defName='RM_FireStartMark']");
                TestRunner.AssertTrue(def != null, "RM_FireStartMark ThingDef present");
                TestRunner.AssertEqual("true", def.SelectSingleNode("selectable")?.InnerText?.Trim().ToLowerInvariant(), "mark is selectable");
                TestRunner.AssertEqual("Ethereal", def.SelectSingleNode("category")?.InnerText?.Trim(),
                    "mark uses Ethereal category so ThingWithComps causes no config error and never wipes floor buildings");
                TestRunner.AssertEqual("RimMandrake.Ignition.Thing_RM_FireStartMark",
                    def.SelectSingleNode("thingClass")?.InnerText?.Trim(), "mark uses Thing_RM_FireStartMark");
                Console.WriteLine("  fire_start_mark/shipped_def_is_selectable_floor_mark: def verified");
            });

            t.RunCase("fire_start_mark/edge_spread_and_blast_cluster_place_one_mark_and_regrown_repeat_starts_fresh", () =>
            {
                // End-to-end wiring matching Game/Fire.cs: onIgnited calls NoteOrigin BEFORE onSpread calls NoteSpread.
                var map = new FakeMap(30, FuelKind.Dry, 1.0);
                var edge = new RM_FireEdgeKernel();
                var rec = new RM_BurnRecordKernel();
                var start = new Cell2(5, 10);
                WindSample wind = new WindSample(5.0, 0.0);
                var settings = RM_IgnitionSettingsData.ShippedDefaults();

                int curTick = 100;
                edge.Light(map, start, curTick, wind, 0.1, "lightning", "unknown",
                    (c, br) => rec.NoteOrigin(c, curTick, br.Cause, br.ActorId));
                for (curTick = 110; curTick <= 900; curTick += 10)
                {
                    edge.Step(map, curTick, wind, settings,
                        onIgnited: (c, br) => rec.NoteOrigin(c, curTick, br.Cause, br.ActorId),
                        onSpread: (src, tgt) => rec.NoteSpread(src, tgt, curTick, "lightning", "unknown"));
                }
                List<RM_FireIncident> due = rec.CollectMarksToPlace(true, 900);
                TestRunner.AssertEqual(1, due.Count, "direct fire edge spread collapses into one large incident and places one mark");
                TestRunner.AssertEqual(start, due[0].Origin, "mark placed at fire's true origin cell");
                TestRunner.AssertEqual("lightning", due[0].Cause, "mark keeps lightning cause");
                TestRunner.AssertTrue(due[0].BurnedCells >= RM_BurnRecordKernel.LargeFireCells,
                    $"spread incident counted >= {RM_BurnRecordKernel.LargeFireCells} cells (got {due[0].BurnedCells})");

                // Multi-cell blast cluster (matching Game/Blast.cs): all lit cells consolidate into one incident at blast centre.
                var blastRec = new RM_BurnRecordKernel();
                var blastCenter = new Cell2(15, 15);
                for (int dx = -1; dx <= 1; dx++)
                    for (int dy = -1; dy <= 1; dy++)
                    {
                        var c = new Cell2(15 + dx, 15 + dy);
                        blastRec.NoteOrigin(c, 500, "hot_blast", "unknown"); // simulates OnKernelIgnited per lit cell
                        if (!c.Equals(blastCenter))
                            blastRec.NoteSpread(blastCenter, c, 500, "hot_blast", "unknown");
                    }
                List<RM_FireIncident> blastDue = blastRec.CollectMarksToPlace(true, 510);
                TestRunner.AssertEqual(1, blastDue.Count, "9-cell hot blast collapses into one incident at blast centre");
                TestRunner.AssertEqual(blastCenter, blastDue[0].Origin, "blast mark placed at blast centre");
                TestRunner.AssertEqual(9, blastDue[0].BurnedCells, "all 9 blast-lit cells counted");

                // Prune + repeat fire on regrown cells: after IncidentQuietTicks, a second fire on the same cells starts fresh.
                int later = 900 + RM_BurnRecordKernel.IncidentQuietTicks + 100;
                rec.Prune(later);
                rec.NoteOrigin(start, later, "order", "Ada");
                for (int dx = 1; dx < RM_BurnRecordKernel.LargeFireCells; dx++)
                    rec.NoteSpread(new Cell2(start.X + dx - 1, start.Y), new Cell2(start.X + dx, start.Y), later + dx * 10, "order", "Ada");
                List<RM_FireIncident> repeatDue = rec.CollectMarksToPlace(true, later + 200);
                TestRunner.AssertEqual(1, repeatDue.Count, "repeat fire after quiet period places a fresh mark");
                TestRunner.AssertEqual("order", repeatDue[0].Cause, "repeat fire carries its new cause");
                TestRunner.AssertEqual("Ada", repeatDue[0].Actor, "repeat fire carries its new actor");
                Console.WriteLine($"  fire_start_mark/edge_spread_and_blast_cluster_place_one_mark_and_regrown_repeat_starts_fresh: spread={due[0].BurnedCells}, blast={blastDue[0].BurnedCells}, repeat=ok");
            });
        }
    }
}
