// dig_fill_repair_in_one_place (FlowWorks 0.2.0, offline decider T_DIG_CONTROLS_OFFLINE, prefix DigControls):
// "A player finds the dig, fill and repair orders together in one place, picks any supported depth there, and sees the cut
// and its work before ordering it. Loose ground such as sand or loose snow refuses a dig and says why."
// Census: design/specs/2026-11-13-flowworks-dig-interface-census.md.
//
// THE RANGE (what the game can vary for this bar), written before the code:
//   - Order kinds in the unified control: DigStep (+0.5 m), DigToDepth (1..DesignationCap notches), FillStep (-0.5 m),
//     RestoreGround (fill back to surface 0 m), RepairBreach (dig raider-filled scar back to its pre-breach depth).
//   - Supported depth caps: colonistCap 4..40 notches (2..20 m), machineDigEnabled on/off, machineCap 4..40 notches,
//     digToDepthEnabled on/off. Every depth 1..DesignationCap must be selectable with no gaps.
//   - Cell state on drag/preview: depth 0..10 (plus deep 20 m edge), natural dry pond bed depth (0, 2, 6), breach scar
//     depth (0, 2, 4, 8), existing fill credit (0, 1, 2), edifice/suspension bridge/pawn/fog/bounds/edge-sink/undug water,
//     existing dig or fill designation, and terrain class (soil, rough rock, salt crust/asphalt/gravel rubble, ice,
//     packed snow, dense snow, player floor, water, plus loose ground: sand, soft sand, dry lake bed, mud, dense mud,
//     marsh, quicksand, slime, loose snow / Snow / LooseSnow / PowderSnow / DeepSnow).
//   - Work multipliers & settings: digCostRisesWithDepth on/off, digLabourMultiplier {0.25, 1, 4, 8},
//     digRockWorkMultiplier {1, 4, 10}, sandMudSlidesBackEnabled on/off, digRockGroundEnabled on/off,
//     digSpoilEnabled on/off, iceDigEnabled on/off, fillCostsSpoilEnabled on/off, fillInEnabled on/off,
//     breachRepairEnabled on/off, unifiedDigControlsEnabled on/off.
//   - Cancel-then-fill states: fill designation present vs cancelled, fillCostsSpoilEnabled on/off, creditBefore 0..4,
//     restore tracked vs untracked, depth unchanged vs shallower after cancel.
// THE REGIMES:
//   - Unified Orders control (on: one Designator_RM_DigControls visible with Dig/Fill/Repair, 5 legacy hidden; off: legacy
//     5 visible and working).
//   - Depth picker: colonist-only (1..4 notches = 0.5..2 m), machine-deep (1..40 notches = 0.5..20 m), deepening off (1 notch).
//   - Preview == Jobs: single-cell and multi-cell mixed selections (accepted + refused cells together), work matches exact
//     sum of JobDriver_DigCanal / JobDriver_FillInCanal BaseWorkAmount over every notch executed.
//   - Loose ground refusal: sand, mud, marsh, slime, quicksand, and loose snow terrains refused with an explicit reason;
//     packed/dense snow and ice remain diggable.
//   - Cancel-then-fill: cancelling a fill designation stops the job before tipping and spends zero spoil; restore tracking
//     does not re-add a cancelled fill.
// LEFT OUT, and why: actual RimWorld IMGUI layout, mouse dragging, pixel screenshots, and timed colonist digging in game
//   (those need the running game and are decided by sc_dig_controls / scene_dig_controls in northstar/concept_scenes.py).
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using RimMandrake.FlowWorks;

namespace RimMandrake.FlowWorks.SelfTest
{
    internal static class DigControlsChecks
    {
        private static void Assert(bool ok, string msg)
        {
            if (!ok) throw new Exception(msg);
        }

        private static void Report(string what, int worst, int limit, int count, string first)
        {
            Console.WriteLine("        " + what + ": worst " + worst + ", limit " + limit + ", cases " + count + (first == null ? "" : "; first: " + first));
            Assert(worst <= limit, what + ": worst " + worst + " over limit " + limit + " in " + count + " cases" + (first == null ? "" : "; first: " + first));
        }

        private static string Src(params string[] rel) => RiverSwitchFlipChecks.Src(Path.Combine(rel));

        private static string ModRoot => Path.GetFullPath(Path.Combine(Path.GetDirectoryName(RiverSwitchFlipChecks.SrcPath("RM_SpanMath.cs")), ".."));

        private static RM_DigControlSettings DefaultSettings() => new RM_DigControlSettings
        {
            UnifiedControlsEnabled = true,
            DigToDepthEnabled = true,
            FillInEnabled = true,
            BreachRepairEnabled = true,
            EdgeSinksEnabled = true,
            SandMudSlidesBackEnabled = true,
            DigRockGroundEnabled = true,
            DigSpoilEnabled = true,
            IceDigEnabled = true,
            FillCostsSpoilEnabled = true,
            CostRisesWithDepth = true,
            MachineDigEnabled = true,
            ColonistCap = RM_DigDepthMath.DefaultMaxDigDepth,
            MachineCap = RM_DigDepthMath.DefaultMachineDigDepth,
            RockWorkMultiplier = 4f,
            LabourMultiplier = RM_DigDepthMath.DefaultLabourMultiplier,
        };

        private static RM_DigCellState SoilCell(int depth = 0) => new RM_DigCellState
        {
            InBounds = true,
            Depth = depth,
            TerrainDefName = "Soil",
            TerrainCategory = "Soil",
            TerrainIsSoil = true,
            TerrainIsDiggable = true,
        };

        /// <summary>Independent oracle mirroring JobDriver_DigCanal.BaseWorkAmount and JobDriver_FillInCanal.BaseWorkAmount
        /// notch by notch, so any drift between preview work and job work is caught immediately.</summary>
        private static long JobOracleWork(RM_DigOrderKind kind, int targetNotches, RM_DigCellState cell, RM_DigControlSettings s, out int oracleNotches)
        {
            oracleNotches = 0;
            bool isHard = false;
            RM_GroundClass cls = RM_GroundClassMath.Classify(cell.TerrainDefName, cell.IsUndugWater, cell.TerrainIsLayerable,
                cell.TerrainIsRock, cell.TerrainIsSoil, cell.TerrainIsDiggable, cell.TerrainCategory);
            if ((s.DigRockGroundEnabled && cell.TerrainIsRock) || (s.DigSpoilEnabled && cls == RM_GroundClass.Rubble) || (s.IceDigEnabled && cls == RM_GroundClass.Ice))
            {
                isHard = true;
            }
            int cap = RM_DigDepthMath.DesignationCap(s.ColonistCap, s.MachineDigEnabled, s.MachineCap);
            if (kind == RM_DigOrderKind.DigStep || kind == RM_DigOrderKind.DigToDepth || kind == RM_DigOrderKind.RepairBreach)
            {
                int from = cell.Depth;
                if (from == 0 && cell.NaturalBedDepth > 0)
                {
                    int first = Math.Min(cell.NaturalBedDepth + 1, cap);
                    if (first > 1) from = first - 1;
                }
                int to;
                if (kind == RM_DigOrderKind.DigStep) to = from + 1;
                else if (kind == RM_DigOrderKind.DigToDepth) to = RM_DigDepthMath.ClampTarget(targetNotches, cap);
                else to = RM_DigDepthMath.ClampTarget(cell.BreachScarDepth, cap);
                if (to <= from) return 0L;
                long total = 0L;
                for (int cur = from; cur < to; cur++)
                {
                    int w = RM_DigDepthMath.WorkToCut(cur + 1, s.CostRisesWithDepth);
                    if (isHard) w = RM_DigDiscoveryMath.RockWork(w, s.RockWorkMultiplier);
                    total += RM_DigDepthMath.LabourWork(w, s.LabourMultiplier);
                    oracleNotches++;
                }
                return total;
            }
            else
            {
                int from = cell.Depth;
                if (from <= 0) return 0L;
                int to = kind == RM_DigOrderKind.FillStep ? from - 1 : 0;
                long total = 0L;
                for (int cur = from; cur > to; cur--)
                {
                    int w = RM_DigDepthMath.WorkToCut(cur, s.CostRisesWithDepth) / 2;
                    total += RM_DigDepthMath.LabourWork(w, s.LabourMultiplier);
                    oracleNotches++;
                }
                return total;
            }
        }

        public static void Run(Action<string, Action> Case)
        {
            Case("DigControls_dig_fill_repair_in_one_place", () =>
            {
                // 16 combinations of (unifiedOn, digToDepthOn, fillInOn, breachRepairOn)
                int bad = 0, n = 0;
                string first = null;
                foreach (bool unified in new[] { true, false })
                foreach (bool digTo in new[] { true, false })
                foreach (bool fillOn in new[] { true, false })
                foreach (bool repairOn in new[] { true, false })
                {
                    n++;
                    List<RM_DigOrderKind> orders = RM_DigControlsMath.AvailableOrders(unified, digTo, fillOn, repairOn);
                    if (!unified)
                    {
                        if (orders.Count != 0) { bad++; first = first ?? "unified off still listed orders"; }
                        continue;
                    }
                    bool hasDig = orders.Contains(RM_DigOrderKind.DigStep) && (!digTo || orders.Contains(RM_DigOrderKind.DigToDepth));
                    bool hasFill = fillOn ? (orders.Contains(RM_DigOrderKind.FillStep) && orders.Contains(RM_DigOrderKind.RestoreGround))
                        : (!orders.Contains(RM_DigOrderKind.FillStep) && !orders.Contains(RM_DigOrderKind.RestoreGround));
                    bool hasRepair = repairOn ? orders.Contains(RM_DigOrderKind.RepairBreach) : !orders.Contains(RM_DigOrderKind.RepairBreach);
                    bool groupsOk = RM_DigControlsMath.GroupOf(RM_DigOrderKind.DigStep) == RM_DigControlGroup.Dig
                        && RM_DigControlsMath.GroupOf(RM_DigOrderKind.DigToDepth) == RM_DigControlGroup.Dig
                        && RM_DigControlsMath.GroupOf(RM_DigOrderKind.FillStep) == RM_DigControlGroup.Fill
                        && RM_DigControlsMath.GroupOf(RM_DigOrderKind.RestoreGround) == RM_DigControlGroup.Fill
                        && RM_DigControlsMath.GroupOf(RM_DigOrderKind.RepairBreach) == RM_DigControlGroup.Repair;
                    if (!hasDig || !hasFill || !hasRepair || !groupsOk)
                    {
                        bad++;
                        first = first ?? $"unified={unified} digTo={digTo} fill={fillOn} repair={repairOn}: orders=[{string.Join(",", orders)}]";
                    }
                }
                Report("setting combinations where Dig, Fill and Repair are not offered together in one control", bad, 0, n, first);

                // production wiring: one unified designator registered in Orders patch, hiding the 5 legacy separate buttons when on
                string ordersXml = File.ReadAllText(Path.Combine(ModRoot, "Patches", "FlowWorks_OrdersPatch.xml"));
                Assert(ordersXml.Contains("<li>RimMandrake.FlowWorks.Designator_RM_DigControls</li>"),
                    "Patches/FlowWorks_OrdersPatch.xml must add Designator_RM_DigControls");
                string unifiedPath = Path.Combine(ModRoot, "Source", "Designator_RM_DigControls.cs");
                Assert(File.Exists(unifiedPath), "Designator_RM_DigControls.cs must exist");
                string unifiedSrc = File.ReadAllText(unifiedPath);
                Assert(unifiedSrc.Contains("class Designator_RM_DigControls") && unifiedSrc.Contains("DoExtraGuiControls")
                    && unifiedSrc.Contains("RM_DigOrderKind.DigStep") && unifiedSrc.Contains("RM_DigOrderKind.FillStep")
                    && unifiedSrc.Contains("RM_DigOrderKind.RepairBreach"),
                    "Designator_RM_DigControls must expose Dig, Fill and Repair in one control panel");
                Assert(Src("Designator_DigCanal.cs").Contains("unifiedDigControlsEnabled"),
                    "Designator_DigCanal hides when unifiedDigControlsEnabled is on");
                Assert(Src("Designator_FillInCanal.cs").Contains("unifiedDigControlsEnabled"),
                    "Designator_FillInCanal hides when unifiedDigControlsEnabled is on");
                Assert(Src("Superdeep", "RM_LadderParity.cs").Contains("unifiedDigControlsEnabled"),
                    "Designator_RM_RepairBreach hides when unifiedDigControlsEnabled is on");
            });

            Case("DigControls_button_always_reads_dig_fill", () =>
            {
                // Walk 2026-12-12 station 86: the Orders button took the name of its last mode ("Dig to 2 m"), so the
                // player looking for "Dig / Fill" did not find it. The button label never depends on the active order;
                // the mouse line still names the mode.
                int bad = 0, n = 0;
                string first = null;
                foreach (RM_DigOrderKind kind in new[] { RM_DigOrderKind.DigStep, RM_DigOrderKind.DigToDepth,
                    RM_DigOrderKind.FillStep, RM_DigOrderKind.RestoreGround, RM_DigOrderKind.RepairBreach })
                {
                    n++;
                    string button = RM_DigControlsMath.ButtonLabel(kind);
                    string mode = RM_DigControlsMath.ModeName(kind, 4);
                    if (button != "Dig / Fill") { bad++; first = first ?? kind + ": button reads \"" + button + "\""; }
                    if (string.IsNullOrEmpty(mode) || mode == button) { bad++; first = first ?? kind + ": mode name is \"" + mode + "\""; }
                }
                Report("order kinds whose Orders button does not read \"Dig / Fill\" or whose mode has no own name", bad, 0, n, first);
                Assert(RM_DigControlsMath.ModeName(RM_DigOrderKind.DigStep, 4) == "Dig +0.5 m", "DigStep mode name");
                Assert(RM_DigControlsMath.ModeName(RM_DigOrderKind.DigToDepth, 4) == "Dig to 2 m", "DigToDepth mode name names the depth");
                Assert(RM_DigControlsMath.ModeName(RM_DigOrderKind.FillStep, 4) == "Fill in 0.5 m", "FillStep mode name");
                Assert(RM_DigControlsMath.ModeName(RM_DigOrderKind.RestoreGround, 4) == "Restore ground", "RestoreGround mode name");
                Assert(RM_DigControlsMath.ModeName(RM_DigOrderKind.RepairBreach, 4) == "Repair breach", "RepairBreach mode name");
                // production wiring: the designator's Label is the button label, and the mouse line uses the mode name
                string src = File.ReadAllText(Path.Combine(ModRoot, "Source", "Designator_RM_DigControls.cs"));
                Assert(Regex.IsMatch(src, @"(?m)^\s*public override string Label\s*=>\s*RM_DigControlsMath\.ButtonLabel\(activeOrder\);[ \t\r]*$"),
                    "Designator Label must return ButtonLabel directly for every active order");
                Assert(src.Contains("line = ModeName + \": \""), "mouse line must name the active mode, not the button");
            });

            Case("DigControls_refreshes_stationary_fill_preview", () =>
            {
                // A pawn can enter a hovered excavation between frames without changing the selection.
                // Both draw callbacks may share a read only within the current frame.
                string src = Src("Designator_RM_DigControls.cs");
                string refresh = src.Substring(src.IndexOf("private void RefreshPreview(", StringComparison.Ordinal));
                refresh = refresh.Substring(0, refresh.IndexOf("public override void SelectedUpdate()", StringComparison.Ordinal));
                Assert(Regex.Matches(refresh, @"\breturn\s*;").Count == 1
                    && Regex.IsMatch(refresh, @"if \(lastPreviewFrame == Time\.frameCount\) return;\s*lastPreviewFrame = Time\.frameCount;")
                    && refresh.Contains("ReadCellState(map, mouse)"),
                    "A stationary fill preview must reread the hovered cell on a new frame");
            });

            Case("DigControls_every_supported_depth_offered", () =>
            {
                // Sweep colonistCap (4..40 step 2) x machineDigOn (false/true) x machineCap (4..40 step 4) x digToDepthOn (false/true)
                int bad = 0, n = 0;
                string first = null;
                for (int cCap = RM_DigDepthMath.MinMaxDigDepth; cCap <= RM_DigDepthMath.MaxDigCeiling; cCap += 2)
                foreach (bool machOn in new[] { false, true })
                for (int mCap = RM_DigDepthMath.MinMaxDigDepth; mCap <= RM_DigDepthMath.MaxDigCeiling; mCap += 4)
                foreach (bool digToOn in new[] { false, true })
                {
                    n++;
                    int wantCap = digToOn ? RM_DigDepthMath.DesignationCap(cCap, machOn, mCap) : 1;
                    int[] got = RM_DigControlsMath.SupportedDepths(cCap, machOn, mCap, digToOn);
                    bool exact = got != null && got.Length == wantCap;
                    if (exact)
                    {
                        for (int i = 0; i < wantCap; i++)
                        {
                            if (got[i] != i + 1 || RM_DigControlsMath.ClampSelectedDepth(i + 1, cCap, machOn, mCap, digToOn) != i + 1)
                            {
                                exact = false;
                                break;
                            }
                        }
                    }
                    int[] presets = RM_DigControlsMath.QuickDepthPresets(cCap, machOn, mCap, digToOn);
                    bool presetsOk = presets != null && presets.Length >= 1 && presets[0] == 1 && presets[presets.Length - 1] == wantCap;
                    for (int i = 1; presetsOk && i < presets.Length; i++)
                    {
                        if (presets[i] <= presets[i - 1] || presets[i] > wantCap) presetsOk = false;
                    }
                    if (!exact || !presetsOk)
                    {
                        bad++;
                        first = first ?? $"cCap={cCap} machOn={machOn} mCap={mCap} digTo={digToOn}: want 1..{wantCap}, got len={got?.Length ?? -1}";
                    }
                }
                Report("depth-cap regimes missing a supported depth or invalid presets", bad, 0, n, first);
            });

            Case("DigControls_preview_cells_and_work_equal_jobs", () =>
            {
                // Sweep order kinds x depths x grounds x pond beds x scars x multipliers x cost curve
                int bad = 0, n = 0;
                long worstWorkDiff = 0;
                string first = null;
                var grounds = new (string name, string cat, bool soil, bool rock, bool layer, bool dig)[]
                {
                    ("Soil", "Soil", true, false, false, true),
                    ("Granite_Rough", "Stone", false, true, false, false),
                    ("RUT_Jawa_SaltCrust", "Sand", false, false, false, true),
                    ("Ice", "Misc", false, false, false, false),
                    ("RM_PackedSnow", "Misc", false, false, false, false),
                    ("Sand", "Sand", true, false, false, true),
                    ("Snow", "Misc", false, false, false, false),
                    ("WoodPlankFloor", "Misc", false, false, true, false),
                };
                RM_DigOrderKind[] kinds = { RM_DigOrderKind.DigStep, RM_DigOrderKind.DigToDepth, RM_DigOrderKind.FillStep, RM_DigOrderKind.RestoreGround, RM_DigOrderKind.RepairBreach };
                int[] targets = { 1, 4, 8, 40 };
                int[] depths = { 0, 1, 2, 4, 10 };
                float[] labours = { 0.25f, 1f, 4f, 8f };
                float[] rocks = { 1f, 4f, 10f };

                foreach (bool rises in new[] { true, false })
                foreach (float lab in labours)
                foreach (float rockM in rocks)
                {
                    RM_DigControlSettings s = DefaultSettings();
                    s.CostRisesWithDepth = rises;
                    s.LabourMultiplier = lab;
                    s.RockWorkMultiplier = rockM;
                    foreach (RM_DigOrderKind kind in kinds)
                    foreach (int target in targets)
                    {
                        if (kind != RM_DigOrderKind.DigToDepth && target != 4) continue;
                        var batch = new List<RM_DigCellState>();
                        long expectedBatchWork = 0;
                        int expectedBatchAccepted = 0;
                        int expectedBatchNotches = 0;
                        foreach (var g in grounds)
                        foreach (int d in depths)
                        {
                            n++;
                            var cell = new RM_DigCellState
                            {
                                InBounds = true,
                                Depth = d,
                                BreachScarDepth = (d < 4 && g.soil) ? 6 : 0,
                                TerrainDefName = g.name,
                                TerrainCategory = g.cat,
                                TerrainIsSoil = g.soil,
                                TerrainIsRock = g.rock,
                                TerrainIsLayerable = g.layer,
                                TerrainIsDiggable = g.dig,
                            };
                            batch.Add(cell);
                            RM_DigCellPreview pv = RM_DigControlsMath.PreviewCell(kind, target, cell, s);
                            RM_GroundClass gcls = RM_GroundClassMath.Classify(g.name, false, g.layer, g.rock, g.soil, g.dig, g.cat);
                            int cap = RM_DigDepthMath.DesignationCap(s.ColonistCap, s.MachineDigEnabled, s.MachineCap);
                            bool oracleAccept;
                            if (kind == RM_DigOrderKind.FillStep || kind == RM_DigOrderKind.RestoreGround)
                                oracleAccept = d > 0;
                            else if (kind == RM_DigOrderKind.RepairBreach)
                                oracleAccept = cell.BreachScarDepth > d && gcls != RM_GroundClass.Slumps && (d > 0 || g.soil || g.rock || gcls == RM_GroundClass.Rubble || gcls == RM_GroundClass.Ice);
                            else if (kind == RM_DigOrderKind.DigToDepth)
                                oracleAccept = d < Math.Min(target, cap) && gcls != RM_GroundClass.Slumps && (d > 0 || g.soil || g.rock || gcls == RM_GroundClass.Rubble || gcls == RM_GroundClass.Ice);
                            else
                                oracleAccept = d < cap && gcls != RM_GroundClass.Slumps && (d > 0 || g.soil || g.rock || gcls == RM_GroundClass.Rubble || gcls == RM_GroundClass.Ice);

                            if (pv.Accepted != oracleAccept)
                            {
                                bad++;
                                first = first ?? $"{kind} t={target} d={d} {g.name}: accepted={pv.Accepted} != oracle={oracleAccept} (refusal='{pv.Refusal}')";
                            }
                            else if (pv.Accepted)
                            {
                                long wantWork = JobOracleWork(kind, target, cell, s, out int wantNotches);
                                long diff = Math.Abs(pv.Work - wantWork);
                                if (diff > worstWorkDiff) worstWorkDiff = diff;
                                if (diff != 0 || pv.Notches != wantNotches || pv.Notches <= 0 || pv.Work <= 0)
                                {
                                    bad++;
                                    first = first ?? $"{kind} t={target} d={d} {g.name} lab={lab} rock={rockM} rises={rises}: preview {pv.Work} ({pv.Notches}n) != job {wantWork} ({wantNotches}n)";
                                }
                                expectedBatchWork += wantWork;
                                expectedBatchAccepted++;
                                expectedBatchNotches += wantNotches;
                            }
                            else
                            {
                                if (pv.Work != 0 || pv.Notches != 0 || string.IsNullOrEmpty(pv.Refusal))
                                {
                                    bad++;
                                    first = first ?? $"refused cell had work={pv.Work} notches={pv.Notches} reason='{pv.Refusal}'";
                                }
                            }
                        }
                        // Multi-cell mixed selection sum must equal sum of accepted jobs
                        RM_DigSelectionPreview sel = RM_DigControlsMath.PreviewSelection(kind, target, batch, s);
                        long selDiff = Math.Abs(sel.TotalWork - expectedBatchWork);
                        if (selDiff > worstWorkDiff) worstWorkDiff = selDiff;
                        if (sel.AcceptedCount != expectedBatchAccepted || sel.TotalNotches != expectedBatchNotches || selDiff != 0)
                        {
                            bad++;
                            first = first ?? $"selection {kind} t={target}: acc {sel.AcceptedCount}/{expectedBatchAccepted}, work {sel.TotalWork}/{expectedBatchWork}";
                        }
                        double wantHours = RM_DigDepthMath.HoursOfWork(expectedBatchWork);
                        if (Math.Abs(sel.DiggerHours - wantHours) > 1e-6)
                        {
                            bad++;
                            first = first ?? $"hours mismatch {sel.DiggerHours} != {wantHours}";
                        }
                    }
                }
                Report("preview vs job work/cell mismatches (worst work diff " + worstWorkDiff + ")", bad, 0, n, first);

                // Verify production callers share RM_DigControlsMath
                string digJob = Src("JobDriver_DigCanal.cs");
                string fillJob = Src("JobDriver_FillInCanal.cs");
                string ctrl = File.ReadAllText(Path.Combine(ModRoot, "Source", "Designator_RM_DigControls.cs"));
                Assert(digJob.Contains("RM_DigControlsMath.CutNotchBaseWork(") && digJob.Contains("RM_DigDepthMath.LabourWork("), "JobDriver_DigCanal must compute BaseWorkAmount via RM_DigControlsMath.CutNotchBaseWork + RM_DigDepthMath.LabourWork");
                Assert(fillJob.Contains("RM_DigControlsMath.FillNotchWork("), "JobDriver_FillInCanal must compute BaseWorkAmount via RM_DigControlsMath.FillNotchWork");
                Assert(ctrl.Contains("RM_DigControlsMath.PreviewSelection("), "Designator_RM_DigControls must preview through RM_DigControlsMath.PreviewSelection");
            });

            Case("DigControls_loose_ground_refused_with_reason", () =>
            {
                var loose = new (string name, string cat, bool soil, bool dig)[]
                {
                    ("Sand", "Sand", true, true),
                    ("SoftSand", "Sand", false, true),
                    ("DryLakeBed", "Sand", false, true),
                    ("Mud", "Soil", true, true),
                    ("RM_DenseMud", "Misc", false, true),
                    ("MarshyTerrain", "Soil", true, true),
                    ("RM_Slime", "Misc", false, false),
                    ("Quicksand", "Misc", false, false),
                    ("Snow", "Misc", false, true),
                    ("LooseSnow", "Misc", false, true),
                    ("SoftSnow", "Misc", false, true),
                    ("PowderSnow", "Misc", false, true),
                    ("DeepSnow", "Misc", false, true),
                };
                var firm = new (string name, string cat, bool soil, bool rock, bool dig)[]
                {
                    ("Soil", "Soil", true, false, true),
                    ("SoilRich", "Soil", true, false, true),
                    ("Granite_Rough", "Stone", false, true, false),
                    ("RUT_Jawa_SaltCrust", "Sand", false, false, true),
                    ("Gravel", "Misc", true, false, true),
                    ("Ice", "Misc", false, false, false),
                    ("RM_PackedSnow", "Misc", false, false, false),
                    ("VEE_DenseSnow_Rough", "Misc", false, false, false),
                };
                int bad = 0, n = 0;
                string first = null;
                RM_DigControlSettings s = DefaultSettings();
                foreach (var t in loose)
                foreach (int d in new[] { 0, 2 })
                {
                    n++;
                    RM_GroundClass cls = RM_GroundClassMath.Classify(t.name, false, false, false, t.soil, t.dig, t.cat);
                    string why = RM_DigControlsMath.LooseGroundRefusal(t.name, t.cat, false, false, false, t.soil, t.dig, true);
                    var cell = new RM_DigCellState
                    {
                        InBounds = true, Depth = d, TerrainDefName = t.name, TerrainCategory = t.cat,
                        TerrainIsSoil = t.soil, TerrainIsDiggable = t.dig,
                    };
                    RM_DigCellPreview pv = RM_DigControlsMath.PreviewCell(RM_DigOrderKind.DigStep, 1, cell, s);
                    if (cls != RM_GroundClass.Slumps || string.IsNullOrEmpty(why) || !why.Contains("slide") || pv.Accepted || string.IsNullOrEmpty(pv.Refusal))
                    {
                        bad++;
                        first = first ?? $"loose {t.name} d={d}: cls={cls} why='{why}' accepted={pv.Accepted} refusal='{pv.Refusal}'";
                    }
                }
                foreach (var t in firm)
                foreach (int d in new[] { 0, 2 })
                {
                    n++;
                    string why = RM_DigControlsMath.LooseGroundRefusal(t.name, t.cat, false, false, t.rock, t.soil, t.dig, true);
                    var cell = new RM_DigCellState
                    {
                        InBounds = true, Depth = d, TerrainDefName = t.name, TerrainCategory = t.cat,
                        TerrainIsSoil = t.soil, TerrainIsRock = t.rock, TerrainIsDiggable = t.dig,
                    };
                    RM_DigCellPreview pv = RM_DigControlsMath.PreviewCell(RM_DigOrderKind.DigStep, 1, cell, s);
                    if (why != null || !pv.Accepted)
                    {
                        bad++;
                        first = first ?? $"firm {t.name} d={d} refused: why='{why}' preview='{pv.Refusal}'";
                    }
                }
                Report("loose or firm terrain verdicts wrong", bad, 0, n, first);

                string spoil = Src("RM_DigSpoil.cs");
                Assert(spoil.Contains("IsLooseSnow") && spoil.Contains("LooseSnowSlidesBackReason"),
                    "RM_DigSpoil must distinguish loose snow with its own refusal reason");
            });

            Case("DigControls_cancel_then_fill_stops_spending_spoil", () =>
            {
                int bad = 0, n = 0;
                string first = null;
                foreach (bool hasDes in new[] { false, true })
                foreach (bool costs in new[] { false, true })
                for (int credit = 0; credit <= 4; credit++)
                for (int depthNow = 0; depthNow <= 4; depthNow++)
                for (int depthTracked = 1; depthTracked <= 4; depthTracked++)
                {
                    n++;
                    bool cont = RM_DigControlsMath.FillShouldContinue(hasDes);
                    int cShort = RM_GroundClassMath.CreditShort(credit);
                    bool spend = RM_DigControlsMath.FillMaySpendSpoil(hasDes, costs, cShort);
                    bool wantSpend = hasDes && costs && cShort > 0;
                    if (cont != hasDes || spend != wantSpend)
                    {
                        bad++;
                        first = first ?? $"hasDes={hasDes} costs={costs} credit={credit}: cont={cont} spend={spend} wantSpend={wantSpend}";
                    }
                    bool renew = RM_DigControlsMath.RestoreShouldRenew(hasDes, depthNow, depthTracked, depthNow > 0);
                    bool wantRenew = !hasDes && depthNow > 0 && depthNow < depthTracked;
                    if (renew != wantRenew)
                    {
                        bad++;
                        first = first ?? $"restore hasDes={hasDes} dNow={depthNow} dTr={depthTracked}: renew={renew} want={wantRenew}";
                    }
                }
                Report("cancel-then-fill spoil or restore mistakes", bad, 0, n, first);

                // production wiring: JobDriver_FillInCanal aborts before tipping spoil when RM_FillInCanal designation is gone
                string fillJob = Src("JobDriver_FillInCanal.cs");
                Assert(fillJob.Contains("RM_DigControlsMath.FillShouldContinue(") && fillJob.Contains("RM_DigControlsMath.FillMaySpendSpoil("),
                    "JobDriver_FillInCanal must gate haul and tip on RM_DigControlsMath.FillShouldContinue and FillMaySpendSpoil");
                int tipCheck = fillJob.IndexOf("RM_DigControlsMath.FillMaySpendSpoil(", StringComparison.Ordinal);
                int destroy = fillJob.IndexOf("carried.Destroy()", StringComparison.Ordinal);
                Assert(tipCheck > 0 && destroy > tipCheck,
                    "FillMaySpendSpoil guard must run before carried.Destroy() so cancelling stops spending spoil");
                // RestoreGround drops tracking when replaced or forgotten
                string restore = Src("Designator_RestoreGround.cs");
                Assert(restore.Contains("public void Forget(IntVec3 c)"),
                    "RM_MapComponent_GroundRestore exposes Forget(c) so a dig order drops stale restore tracking");
            });

            Case("DigControls_switch_default_on_off_restores_legacy", () =>
            {
                string mod = Src("RimMandrakeFlowWorksMod.cs");
                Assert(mod.Contains("public static bool unifiedDigControlsEnabled = true;")
                    && mod.Contains("Scribe_Values.Look(ref unifiedDigControlsEnabled, \"unifiedDigControlsEnabled\", true);")
                    && mod.Contains("ref unifiedDigControlsEnabled,"),
                    "unifiedDigControlsEnabled: default on, scribed, checkbox in Mod Settings");
                string ctrl = File.ReadAllText(Path.Combine(ModRoot, "Source", "Designator_RM_DigControls.cs"));
                Assert(ctrl.Contains("public override bool Visible => RimMandrakeFlowWorksSettings.unifiedDigControlsEnabled && base.Visible;"),
                    "Designator_RM_DigControls hides when unifiedDigControlsEnabled is off");
                Report("switch wiring checks failed", 0, 0, 4, null);
            });
        }
    }
}
