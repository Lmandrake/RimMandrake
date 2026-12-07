// Blind lane 1, UtilityCreatures 0.1.0, cycle 1: the judge's own tests of the four Verse-free kernel files
// (RM_UtilityTypes.cs, RM_OrderKernel.cs, RM_NatureKernel.cs, RM_GizmoRuleKernel.cs), written from the bars (tree.json,
// sheet.md, plan.md, record.json inventory), the shipped settings (UtilityCreaturesMod.cs, passed in UC_* variables) and
// the defs (checked in run_lane1.py). Written before any builder test, journal or evidence was opened.
// One JSON row per line on stdout.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using RimMandrake.UtilityCreatures;

static class BlindLane1
{
    static int fails;

    static string Esc(string s) { return (s ?? "").Replace("\\", "\\\\").Replace("\"", "\\\"").Replace("\n", " "); }

    static void Row(string id, string[] bars, string kind, string verdict, int cases, string detail)
    {
        if (verdict == "FAIL") fails++;
        Console.WriteLine("{\"id\":\"" + id + "\",\"bars\":[" + string.Join(",", bars.Select(b => "\"" + b + "\"")) + "],\"kind\":\"" + kind +
            "\",\"verdict\":\"" + verdict + "\",\"cases\":" + cases + ",\"detail\":\"" + Esc(detail) + "\"}");
    }

    static string[] B(params string[] b) { return b; }
    static string F(double f) { return f.ToString("0.#####", CultureInfo.InvariantCulture); }
    static string Env(string k, string d) { string v = Environment.GetEnvironmentVariable(k); return string.IsNullOrEmpty(v) ? d : v; }

    // ------------------------------------------------------------------ helpers

    static RM_OrderPawnState GoodPawn(RM_UtilitySpeciesRole role)
    {
        return new RM_OrderPawnState { Role = role, IsPlayerFaction = true, IsSpawned = true, IsDead = false, IsDowned = false, IsAsleep = false, InMentalState = false, HasLearnedSpeciesTrainable = true };
    }

    static RM_OrderCellInfo Soil(int x, int z, int depth = 0, int cap = 4)
    {
        return new RM_OrderCellInfo { Pos = new RM_CellPos(x, z), InBounds = true, Fogged = false, HasTree = false, CanDigGround = true, CurrentDepth = depth, ColonistCap = cap, ReachableByAnimal = true };
    }

    static RM_OrderCellInfo Tree(int x, int z)
    {
        return new RM_OrderCellInfo { Pos = new RM_CellPos(x, z), InBounds = true, Fogged = false, HasTree = true, CanDigGround = true, CurrentDepth = 0, ColonistCap = 4, ReachableByAnimal = true };
    }

    static List<RM_OrderCellInfo> Rect(int x0, int z0, int w, int h, Func<int, int, RM_OrderCellInfo> mk)
    {
        var l = new List<RM_OrderCellInfo>();
        for (int x = x0; x < x0 + w; x++) for (int z = z0; z < z0 + h; z++) l.Add(mk(x, z));
        return l;
    }

    static bool RefusedClean(RM_OrderValidationResult r)
    {
        return !r.Accepted && !string.IsNullOrWhiteSpace(r.Message) && r.AcceptedCells.Count == 0 && r.Reason != RM_RefusalReason.None;
    }

    // ------------------------------------------------------------------ refusal at the drag

    static void Refusals()
    {
        var S = RM_UtilitySettingsSnapshot.Defaults();
        var failures = new List<string>();
        int n = 0;
        // pawn-state refusals, each alone, for both roles, over a valid area of the right kind
        foreach (var role in new[] { RM_UtilitySpeciesRole.Digger, RM_UtilitySpeciesRole.Feller })
        {
            var area = role == RM_UtilitySpeciesRole.Feller ? Rect(0, 0, 3, 3, Tree) : Rect(0, 0, 3, 3, (x, z) => Soil(x, z));
            var ok = RM_OrderValidator.ValidateDrag(GoodPawn(role), S, area); n++;
            if (!ok.Accepted) failures.Add(role + " control drag refused: " + ok.Reason);
            var cases = new List<Tuple<string, RM_OrderPawnState, RM_UtilitySettingsSnapshot, RM_RefusalReason>>();
            var p = GoodPawn(role);
            var off = S; off.CommandsEnabled = false;
            cases.Add(Tuple.Create("commands off", p, off, RM_RefusalReason.CommandsDisabled));
            p = GoodPawn(role); p.IsPlayerFaction = false; cases.Add(Tuple.Create("another faction's", p, S, RM_RefusalReason.NotPlayerFaction));
            p = GoodPawn(role); p.IsDowned = true; cases.Add(Tuple.Create("downed", p, S, RM_RefusalReason.AnimalDowned));
            p = GoodPawn(role); p.IsAsleep = true; cases.Add(Tuple.Create("asleep", p, S, RM_RefusalReason.AnimalAsleep));
            p = GoodPawn(role); p.InMentalState = true; cases.Add(Tuple.Create("mental state", p, S, RM_RefusalReason.AnimalMentalState));
            p = GoodPawn(role); p.HasLearnedSpeciesTrainable = false; cases.Add(Tuple.Create("untrained", p, S, RM_RefusalReason.NotTrained));
            p = GoodPawn(role); p.IsDead = true; cases.Add(Tuple.Create("dead", p, S, RM_RefusalReason.AnimalDeadOrUnspawned));
            p = GoodPawn(role); p.IsSpawned = false; cases.Add(Tuple.Create("unspawned", p, S, RM_RefusalReason.AnimalDeadOrUnspawned));
            foreach (var c in cases)
            {
                n++;
                var r = RM_OrderValidator.ValidateDrag(c.Item2, c.Item3, area);
                if (!RefusedClean(r) || r.Reason != c.Item4) failures.Add(role + " " + c.Item1 + ": accepted=" + r.Accepted + " reason=" + r.Reason + " msg='" + r.Message + "' cells=" + r.AcceptedCells.Count);
            }
            // empty and null area
            n += 2;
            var e1 = RM_OrderValidator.ValidateDrag(GoodPawn(role), S, new List<RM_OrderCellInfo>());
            var e2 = RM_OrderValidator.ValidateDrag(GoodPawn(role), S, null);
            if (!RefusedClean(e1) || !RefusedClean(e2)) failures.Add(role + " empty area not refused cleanly");
        }
        Row("refuse_each_animal_state", B("refused_at_drag", "inv_refuse_at_click"), "fixed", failures.Count == 0 ? "PASS" : "FAIL", n,
            failures.Count == 0 ? "both roles: commands off, another faction's, downed, asleep, mental state, untrained, dead, unspawned, empty and null area each refused with its own reason, a message and no stored cell; the same drag with a fit animal is accepted (control)" : string.Join("; ", failures));

        // ground refusals
        failures.Clear(); n = 0;
        var F = GoodPawn(RM_UtilitySpeciesRole.Feller);
        var D = GoodPawn(RM_UtilitySpeciesRole.Digger);
        // no tree: bare ground, rock, a wall
        var bare = Rect(0, 0, 4, 4, (x, z) => Soil(x, z));
        var r1 = RM_OrderValidator.ValidateDrag(F, S, bare); n++;
        if (!RefusedClean(r1) || r1.Reason != RM_RefusalReason.NoTreesInArea || !r1.Message.ToLowerInvariant().Contains("tree")) failures.Add("no-tree drag: " + r1.Reason + " '" + r1.Message + "'");
        // trees present but none reachable
        var unreach = Rect(0, 0, 3, 3, (x, z) => { var t = Tree(x, z); t.ReachableByAnimal = false; return t; });
        var r2 = RM_OrderValidator.ValidateDrag(F, S, unreach); n++;
        if (!RefusedClean(r2) || r2.Reason != RM_RefusalReason.AreaUnreachable) failures.Add("unreachable stand: " + r2.Reason);
        // pit across rock: refused whole, message names the ground
        var rock = Rect(0, 0, 4, 4, (x, z) => Soil(x, z));
        var rc = rock[5]; rc.CanDigGround = false; rc.DigGroundRefusal = "natural rock"; rock[5] = rc;
        var r3 = RM_OrderValidator.ValidateDrag(D, S, rock); n++;
        if (!RefusedClean(r3) || r3.Reason != RM_RefusalReason.CellCannotBeDug || !r3.Message.Contains("natural rock")) failures.Add("pit over rock: " + r3.Reason + " '" + r3.Message + "' cells " + r3.AcceptedCells.Count);
        // pit across a built floor (last cell)
        var floor = Rect(0, 0, 4, 4, (x, z) => Soil(x, z));
        var fc = floor[15]; fc.CanDigGround = false; fc.DigGroundRefusal = "built floor"; floor[15] = fc;
        var r4 = RM_OrderValidator.ValidateDrag(D, S, floor); n++;
        if (!RefusedClean(r4) || !r4.Message.Contains("built floor")) failures.Add("pit over floor: '" + r4.Message + "' cells " + r4.AcceptedCells.Count);
        // pit with blank refusal text still has a reason
        var blank = Rect(0, 0, 2, 2, (x, z) => Soil(x, z));
        var bc = blank[0]; bc.CanDigGround = false; bc.DigGroundRefusal = "  "; blank[0] = bc;
        var r5 = RM_OrderValidator.ValidateDrag(D, S, blank); n++;
        if (!RefusedClean(r5)) failures.Add("pit with blank ground reason: '" + r5.Message + "'");
        // pit unreachable cell
        var pu = Rect(0, 0, 3, 3, (x, z) => Soil(x, z));
        var pc = pu[8]; pc.ReachableByAnimal = false; pu[8] = pc;
        var r6 = RM_OrderValidator.ValidateDrag(D, S, pu); n++;
        if (!RefusedClean(r6) || r6.Reason != RM_RefusalReason.AreaUnreachable) failures.Add("pit with unreachable cell: " + r6.Reason);
        // pit with fogged / out of bounds cell
        var po = Rect(0, 0, 3, 3, (x, z) => Soil(x, z));
        var oc = po[4]; oc.InBounds = false; po[4] = oc;
        var r7 = RM_OrderValidator.ValidateDrag(D, S, po); n++;
        if (!RefusedClean(r7)) failures.Add("pit with out-of-bounds cell accepted");
        // non-utility species (a megavole, a droid): role None
        var r8 = RM_OrderValidator.ValidateDrag(GoodPawn(RM_UtilitySpeciesRole.None), S, bare); n++;
        if (!RefusedClean(r8) || r8.Reason != RM_RefusalReason.NotUtilitySpecies) failures.Add("role None: " + r8.Reason);
        Row("refuse_ground_and_reach", B("refused_at_drag", "inv_refuse_at_click"), "fixed", failures.Count == 0 ? "PASS" : "FAIL", n,
            failures.Count == 0 ? "no tree in the area, a stand all out of reach, a pit footprint crossing natural rock or a built floor (refused whole, the message names that ground), a blank ground reason, an unreachable or out-of-bounds pit cell, and a non-utility species: each refused with a reason and no stored cell" : string.Join("; ", failures));
    }

    // ------------------------------------------------------------------ random drags: the validator as a law

    static void RandomDrags()
    {
        int seed = int.Parse(Env("UC_SEED", "6121"), CultureInfo.InvariantCulture);
        var rnd = new Random(seed);
        var S = RM_UtilitySettingsSnapshot.Defaults();
        string bad = null; int n = 0; int acceptedPit = 0, acceptedTree = 0, shrinkFrom = 0;
        List<RM_OrderCellInfo> badCase = null; RM_UtilitySpeciesRole badRole = RM_UtilitySpeciesRole.None;
        for (int i = 0; i < 20000 && bad == null; i++)
        {
            var role = rnd.Next(2) == 0 ? RM_UtilitySpeciesRole.Digger : RM_UtilitySpeciesRole.Feller;
            int w = rnd.Next(1, 7), h = rnd.Next(1, 7);
            var cells = Rect(rnd.Next(-2, 3), rnd.Next(-2, 3), w, h, (x, z) => new RM_OrderCellInfo
            {
                Pos = new RM_CellPos(x, z), InBounds = rnd.NextDouble() > 0.03, Fogged = rnd.NextDouble() < 0.03, HasTree = rnd.NextDouble() < 0.4,
                CanDigGround = rnd.NextDouble() > 0.08, DigGroundRefusal = "rock", CurrentDepth = rnd.Next(0, 6), ColonistCap = rnd.Next(0, 6),
                ReachableByAnimal = rnd.NextDouble() > 0.06, InHomeArea = rnd.NextDouble() < 0.5, InAnimalPen = rnd.NextDouble() < 0.3,
            });
            if (rnd.NextDouble() < 0.2) cells.Add(cells[rnd.Next(cells.Count)]); // a repeated cell
            n++;
            string why = Law(role, S, cells);
            if (why != null) { bad = why; badCase = cells; badRole = role; shrinkFrom = cells.Count; }
            var res = RM_OrderValidator.ValidateDrag(GoodPawn(role), S, cells);
            if (res.Accepted) { if (role == RM_UtilitySpeciesRole.Digger) acceptedPit++; else acceptedTree++; }
        }
        if (bad != null)
        {
            // shrink: drop cells one at a time while the law still fails
            bool changed = true;
            while (changed)
            {
                changed = false;
                for (int k = 0; k < badCase.Count; k++)
                {
                    var t = new List<RM_OrderCellInfo>(badCase); t.RemoveAt(k);
                    string w2 = Law(badRole, S, t);
                    if (w2 != null) { badCase = t; bad = w2; changed = true; break; }
                }
            }
            bad = "seed " + seed + " shrunk from " + shrinkFrom + " to " + badCase.Count + " cells, role " + badRole + ": " + bad + " cells=[" +
                string.Join(" ", badCase.Select(c => c.Pos + (c.HasTree ? "T" : "") + (c.CanDigGround ? "" : "R") + "d" + c.CurrentDepth + "/" + c.ColonistCap + (c.ReachableByAnimal ? "" : "U") + (c.InBounds ? "" : "O") + (c.Fogged ? "F" : ""))) + "]";
        }
        Row("random_drags_obey_the_law", B("refused_at_drag", "clear_trees", "dig_pit", "inv_drag_command_one_area", "inv_cutter_ordered_cut", "inv_digger_ordered_pit"), "random",
            bad == null ? "PASS" : "FAIL", n,
            bad ?? ("seed " + seed + ": 20000 random drags (1..6 x 1..6, trees, rock, depth, caps, reach, fog, bounds, home area, pen, repeated cells); a pit is accepted exactly when every distinct cell is in bounds, unfogged, diggable, under its cap and reachable, and then holds every distinct cell once, target depth the least cap; a clearing is accepted exactly when a reachable tree is in it, and then holds exactly the reachable tree cells, each once, never a cell without a tree; a refusal stores nothing and carries a message; home area and pen flags change nothing (flipped and compared). Accepted pits " + acceptedPit + ", clearings " + acceptedTree));
    }

    // Returns null when the validator obeys the bars on this drag, else why not.
    static string Law(RM_UtilitySpeciesRole role, RM_UtilitySettingsSnapshot S, List<RM_OrderCellInfo> cells)
    {
        var r = RM_OrderValidator.ValidateDrag(GoodPawn(role), S, cells);
        if (!r.Accepted && (string.IsNullOrWhiteSpace(r.Message) || r.AcceptedCells.Count != 0)) return "refusal without message or with stored cells";
        if (r.Accepted && r.AcceptedCells.Count == 0) return "accepted with no cell";
        if (r.Accepted && r.AcceptedCells.Distinct().Count() != r.AcceptedCells.Count) return "accepted a cell twice";
        // flipping home area and pen must change nothing (ordered commands ignore both: dig_pit, R_COMMAND_LEAVES_PEN)
        var flipped = cells.Select(c => { var d = c; d.InHomeArea = !d.InHomeArea; d.InAnimalPen = !d.InAnimalPen; return d; }).ToList();
        var r2 = RM_OrderValidator.ValidateDrag(GoodPawn(role), S, flipped);
        if (r2.Accepted != r.Accepted || r2.Reason != r.Reason || !r2.AcceptedCells.SequenceEqual(r.AcceptedCells)) return "home area or pen flag changed the result";
        var distinct = new Dictionary<RM_CellPos, RM_OrderCellInfo>();
        foreach (var c in cells) if (!distinct.ContainsKey(c.Pos)) distinct[c.Pos] = c;
        if (role == RM_UtilitySpeciesRole.Digger)
        {
            bool all = distinct.Values.All(c => c.InBounds && !c.Fogged && c.CanDigGround && c.ReachableByAnimal && c.CurrentDepth < (c.ColonistCap > 0 ? c.ColonistCap : 4));
            if (all != r.Accepted) return "pit accepted=" + r.Accepted + " but every-cell-diggable=" + all + " reason=" + r.Reason;
            if (r.Accepted)
            {
                if (r.Kind != RM_CommandKind.DigPit) return "pit kind " + r.Kind;
                if (!new HashSet<RM_CellPos>(r.AcceptedCells).SetEquals(distinct.Keys)) return "pit cells differ from the footprint";
                int least = distinct.Values.Min(c => c.ColonistCap > 0 ? c.ColonistCap : 4);
                if (r.TargetDepth != least) return "target depth " + r.TargetDepth + " not the least cap " + least;
            }
        }
        else
        {
            var reachTrees = distinct.Values.Where(c => c.InBounds && !c.Fogged && c.HasTree && c.ReachableByAnimal).Select(c => c.Pos).ToList();
            bool any = reachTrees.Count > 0;
            if (any != r.Accepted) return "clearing accepted=" + r.Accepted + " but reachable-tree=" + any + " reason=" + r.Reason;
            if (r.Accepted)
            {
                if (r.Kind != RM_CommandKind.ClearTrees) return "clear kind " + r.Kind;
                if (!new HashSet<RM_CellPos>(r.AcceptedCells).SetEquals(reachTrees)) return "clearing cells are not exactly the reachable trees";
            }
        }
        return null;
    }

    // ------------------------------------------------------------------ the ordered pit keeps the home area out of it; trees only

    static void OrderedScope()
    {
        var S = RM_UtilitySettingsSnapshot.Defaults();
        var failures = new List<string>(); int n = 0;
        // a footprint across a home area cell and an outside cell (dig_pit accept 2)
        var fp = Rect(0, 0, 4, 2, (x, z) => { var c = Soil(x, z); c.InHomeArea = x < 2; return c; });
        var r = RM_OrderValidator.ValidateDrag(GoodPawn(RM_UtilitySpeciesRole.Digger), S, fp); n++;
        if (!r.Accepted || r.AcceptedCells.Count != 8) failures.Add("home-area-straddling pit: accepted " + r.Accepted + " cells " + r.AcceptedCells.Count);
        // a drag taking in trees, rocks and a wall: only trees (clear_trees accept 2)
        var mix = new List<RM_OrderCellInfo> { Tree(0, 0), Tree(1, 0), Soil(2, 0), Tree(3, 0) };
        var rk = Soil(4, 0); rk.CanDigGround = false; mix.Add(rk);
        var r2 = RM_OrderValidator.ValidateDrag(GoodPawn(RM_UtilitySpeciesRole.Feller), S, mix); n++;
        if (!r2.Accepted || r2.AcceptedCells.Count != 3) failures.Add("mixed stand: accepted " + r2.Accepted + " cells " + r2.AcceptedCells.Count);
        // a penned digger's command reaches outside its pen
        var pen = Rect(0, 0, 3, 3, (x, z) => { var c = Soil(x, z); c.InAnimalPen = false; return c; });
        var r3 = RM_OrderValidator.ValidateDrag(GoodPawn(RM_UtilitySpeciesRole.Digger), S, pen); n++;
        if (!r3.Accepted) failures.Add("pit outside the pen refused");
        // the depth is the colonist dig depth (cap) from the FlowWorks setting
        foreach (int cap in new[] { 1, 2, 3, 4, 6, 10 })
        {
            var f2 = Rect(0, 0, 2, 2, (x, z) => Soil(x, z, 0, cap));
            var r4 = RM_OrderValidator.ValidateDrag(GoodPawn(RM_UtilitySpeciesRole.Digger), S, f2); n++;
            if (!r4.Accepted || r4.TargetDepth != cap) failures.Add("cap " + cap + " target " + r4.TargetDepth);
        }
        Row("ordered_scope_home_pen_trees_depth", B("dig_pit", "clear_trees", "inv_digger_ordered_pit", "inv_cutter_ordered_cut"), "fixed", failures.Count == 0 ? "PASS" : "FAIL", n,
            failures.Count == 0 ? "an ordered pit straddling the home area is accepted whole; a drag over trees, bare soil and rock holds the 3 trees only; a pit outside the animal's pen is accepted; the pit's target depth equals the colonist cap for caps 1,2,3,4,6,10" : string.Join("; ", failures));
    }

    // ------------------------------------------------------------------ dragging again after a give-up

    static void RedragAfterGiveUp()
    {
        // given_up: "finishes the rest by dragging again"; whole_utility: "A command given up ... is dragged again after the reload and finishes."
        var S = RM_UtilitySettingsSnapshot.Defaults();
        // Trees: a 4x4 stand, half felled, then the same area dragged again.
        var stand = Rect(0, 0, 4, 4, Tree);
        var acc = RM_OrderValidator.ValidateDrag(GoodPawn(RM_UtilitySpeciesRole.Feller), S, stand);
        var rec = new RM_CommandRecord(); rec.Accept(acc.Kind, acc.AcceptedCells, acc.TargetDepth, 0);
        var pos = new RM_CellPos(0, 0);
        var felled = new HashSet<RM_CellPos>();
        for (int i = 0; i < 8; i++) { rec.TryPickNextCell(pos, out var c); rec.MarkCellDone(c); felled.Add(c); pos = c; }
        rec.Interrupt(RM_GiveUpReason.Sleep, 100, out _, out _);
        var again = stand.Select(c => { var d = c; d.HasTree = !felled.Contains(c.Pos); return d; }).ToList();
        var rt = RM_OrderValidator.ValidateDrag(GoodPawn(RM_UtilitySpeciesRole.Feller), S, again);
        bool treesOk = rt.Accepted && rt.AcceptedCells.Count == 8 && !rt.AcceptedCells.Any(felled.Contains);
        Row("redrag_stand_after_give_up", B("given_up", "whole_utility"), "fixed", treesOk ? "PASS" : "FAIL", 1,
            treesOk ? "a 4x4 stand given up after 8 fells, dragged again whole: accepted, the 8 standing trees only" : "redrag of the half-felled stand: accepted " + rt.Accepted + " reason " + rt.Reason + " cells " + rt.AcceptedCells.Count);

        // Pit: a 4x4 footprint, cap 4; the digger finishes 8 cells to depth 4, gives up for food mid-way, the player drags the same footprint again.
        var fp = Rect(0, 0, 4, 4, (x, z) => Soil(x, z));
        var a2 = RM_OrderValidator.ValidateDrag(GoodPawn(RM_UtilitySpeciesRole.Digger), S, fp);
        var rec2 = new RM_CommandRecord(); rec2.Accept(a2.Kind, a2.AcceptedCells, a2.TargetDepth, 0);
        pos = new RM_CellPos(0, 0);
        var dug = new HashSet<RM_CellPos>();
        for (int i = 0; i < 8; i++) { rec2.TryPickNextCell(pos, out var c); rec2.MarkCellDone(c); dug.Add(c); pos = c; }
        rec2.Interrupt(RM_GiveUpReason.Hunger, 100, out _, out _);
        var fp2 = fp.Select(c => { var d = c; d.CurrentDepth = dug.Contains(c.Pos) ? 4 : 0; return d; }).ToList();
        var rp = RM_OrderValidator.ValidateDrag(GoodPawn(RM_UtilitySpeciesRole.Digger), S, fp2);
        bool pitOk = rp.Accepted && rp.AcceptedCells.Count == 8 && !rp.AcceptedCells.Any(dug.Contains);
        // the smallest form: a 2-cell footprint, one cell already at the colonist depth
        var tiny = new List<RM_OrderCellInfo> { Soil(0, 0, 4, 4), Soil(1, 0, 0, 4) };
        var rtiny = RM_OrderValidator.ValidateDrag(GoodPawn(RM_UtilitySpeciesRole.Digger), S, tiny);
        Row("redrag_pit_after_give_up", B("given_up", "whole_utility"), "fixed", pitOk ? "PASS" : "FAIL", 2,
            pitOk ? "a 4x4 pit given up after 8 cells reached the colonist depth, dragged again whole: accepted, the 8 undug cells only"
                  : "the player drags the same 4x4 footprint again after the give-up (8 cells already at the colonist depth 4, 8 at 0): refused whole, reason " + rp.Reason + " '" + rp.Message + "'. Shrunk form: footprint [(0,0) depth 4/4, (1,0) depth 0/4] -> accepted " + rtiny.Accepted + " '" + rtiny.Message + "'. The finished cells are the same pit, not ground that cannot be dug; to finish the rest the player must drag around every finished cell. Would pass: a footprint cell already at the target depth is skipped (as the clearing skips felled trees), and the drag is refused only when no cell is left to dig.");
    }

    // ------------------------------------------------------------------ the command record: one command, dropped on a break, kept over a save

    static readonly RM_GiveUpReason[] Breaks = { RM_GiveUpReason.Hunger, RM_GiveUpReason.Sleep, RM_GiveUpReason.FleeingDanger, RM_GiveUpReason.Downed, RM_GiveUpReason.MentalState, RM_GiveUpReason.OtherJob };

    static string Obs(RM_CommandRecord r, int now)
    {
        return r.Kind + "|" + r.Active + "|" + r.TargetDepth + "|" + r.IssuedTick + "|" + string.Join(";", r.RemainingCells) + "|" + r.LastGiveUpReason + "|" + r.LastGiveUpTick + "|" + r.LastGiveUpText + "|" + r.InspectSummary(now);
    }

    static void CommandRecord()
    {
        var failures = new List<string>(); int n = 0;
        // run to completion: every cell once, then free (conservation: nothing created or lost)
        var cells = new List<RM_CellPos>(); for (int x = 0; x < 5; x++) for (int z = 0; z < 3; z++) cells.Add(new RM_CellPos(x, z));
        var r = new RM_CommandRecord(); r.Accept(RM_CommandKind.ClearTrees, cells.Concat(new[] { cells[0] }).ToList(), 0, 10);
        var visited = new List<RM_CellPos>(); var pos = new RM_CellPos(9, 9);
        while (r.TryPickNextCell(pos, out var c)) { visited.Add(c); if (!r.MarkCellDone(c)) { failures.Add("MarkCellDone false on picked " + c); break; } pos = c; if (visited.Count > 100) break; }
        n++;
        if (visited.Count != cells.Count || !new HashSet<RM_CellPos>(visited).SetEquals(cells)) failures.Add("visited " + visited.Count + " of " + cells.Count);
        if (r.Active || r.Kind != RM_CommandKind.None) failures.Add("not free after the last cell");
        if (r.LastGiveUpReason != RM_GiveUpReason.None) failures.Add("completion recorded as a give-up " + r.LastGiveUpReason);

        // each break drops it whole, with a readable reason; nothing resumes
        foreach (var kind in new[] { RM_CommandKind.DigPit, RM_CommandKind.ClearTrees })
            foreach (var why in Breaks)
            {
                n++;
                var q = new RM_CommandRecord(); q.Accept(kind, cells, 4, 0);
                q.MarkCellDone(cells[0]);
                bool dropped = q.Interrupt(why, 500, out string ft, out string il);
                if (!dropped || q.Active || q.RemainingCells.Count != 0 || q.TryPickNextCell(pos, out _)) failures.Add(kind + "/" + why + " not dropped whole");
                if (string.IsNullOrWhiteSpace(ft) || string.IsNullOrWhiteSpace(il) || q.LastGiveUpReason != why) failures.Add(kind + "/" + why + " no readable reason");
                string sum = q.InspectSummary(600) ?? "";
                if (!sum.Contains(ft ?? "\u0000")) failures.Add(kind + "/" + why + " inspect line does not carry the reason: '" + sum + "'");
                string word = why == RM_GiveUpReason.Hunger ? "hungry" : why == RM_GiveUpReason.Sleep ? "sleep" : why == RM_GiveUpReason.FleeingDanger ? "flee" : why == RM_GiveUpReason.Downed ? "downed" : why == RM_GiveUpReason.MentalState ? "mental" : "interrupt";
                if (!(ft ?? "").ToLowerInvariant().Contains(word)) failures.Add(kind + "/" + why + " text '" + ft + "' does not name the cause");
                if (!(ft ?? "").ToLowerInvariant().Contains(kind == RM_CommandKind.DigPit ? "dig" : "tree")) failures.Add(kind + "/" + why + " text '" + ft + "' does not name the command");
            }
        // None and Completed are not breaks
        var k2 = new RM_CommandRecord(); k2.Accept(RM_CommandKind.DigPit, cells, 4, 0); n += 2;
        if (k2.Interrupt(RM_GiveUpReason.None, 1, out _, out _) || k2.Interrupt(RM_GiveUpReason.Completed, 1, out _, out _) || !k2.Active) failures.Add("None/Completed dropped the command");
        // a new command replaces, never queues
        var k3 = new RM_CommandRecord(); k3.Accept(RM_CommandKind.DigPit, cells.Take(5).ToList(), 4, 0);
        var other = new List<RM_CellPos> { new RM_CellPos(50, 50), new RM_CellPos(51, 50) };
        k3.Accept(RM_CommandKind.DigPit, other, 4, 7); n++;
        if (!k3.RemainingCells.SequenceEqual(other) || k3.LastGiveUpReason != RM_GiveUpReason.ReplacedByNewCommand) failures.Add("a second command queued or kept the first's cells");
        // the give-up line fades after the window
        var k4 = new RM_CommandRecord(); k4.Accept(RM_CommandKind.ClearTrees, cells, 0, 0); k4.Interrupt(RM_GiveUpReason.Hunger, 100, out _, out _); n++;
        if (k4.InspectSummary(100 + 60000) == null || k4.InspectSummary(100 + 60001) != null) failures.Add("give-up line window wrong");
        Row("command_record_fixed", B("given_up", "inv_interrupted_dropped", "inv_standing_area_or_queue", "inv_drag_command_one_area"), "fixed", failures.Count == 0 ? "PASS" : "FAIL", n,
            failures.Count == 0 ? "a 15-cell command (one cell repeated) visits each cell once then frees the animal with no give-up; each of 6 breaks x 2 kinds drops it whole, names cause and command in the over-head text and the inspect line, and nothing resumes; None/Completed drop nothing; a second drag replaces the first (no queue); the give-up line shows for one day" : string.Join("; ", failures));
    }

    static void CommandRecordRandom()
    {
        int seed = int.Parse(Env("UC_SEED2", "7340"), CultureInfo.InvariantCulture);
        var rnd = new Random(seed);
        string bad = null; int n = 0; string trace = "";
        for (int run = 0; run < 3000 && bad == null; run++)
        {
            var r = new RM_CommandRecord(); trace = "";
            int now = 0;
            var model = new List<RM_CellPos>(); // the model of the one live command's remaining cells
            for (int step = 0; step < 40 && bad == null; step++)
            {
                n++; now += rnd.Next(1, 3000);
                int op = rnd.Next(6);
                if (op == 0)
                {
                    var cs = new List<RM_CellPos>(); int k = rnd.Next(0, 6);
                    for (int i = 0; i < k; i++) cs.Add(new RM_CellPos(rnd.Next(0, 6), rnd.Next(0, 6)));
                    var kind = (RM_CommandKind)rnd.Next(0, 3);
                    r.Accept(kind, cs, rnd.Next(-1, 6), now); trace += "A" + kind + cs.Count + " ";
                    model = (kind == RM_CommandKind.None || cs.Count == 0) ? new List<RM_CellPos>() : cs.Distinct().ToList();
                }
                else if (op == 1 || op == 2)
                {
                    if (r.TryPickNextCell(new RM_CellPos(rnd.Next(0, 6), rnd.Next(0, 6)), out var c)) { if (!model.Contains(c)) bad = "picked a cell not in the command " + c; r.MarkCellDone(c); model.Remove(c); trace += "D "; }
                }
                else if (op == 3)
                {
                    var why = Breaks[rnd.Next(Breaks.Length)]; bool was = r.Active;
                    bool d = r.Interrupt(why, now, out _, out _); trace += "I" + why + " ";
                    if (d != was) bad = "interrupt returned " + d + " on active=" + was;
                    model.Clear();
                }
                else
                {
                    string s = r.SerializeState(); var back = RM_CommandRecord.DeserializeState(s); trace += "S ";
                    if (Obs(back, now) != Obs(r, now)) bad = "save round trip changed the record: before " + Obs(r, now) + " after " + Obs(back, now);
                    r = back;
                }
                if (bad == null && (r.Active != (model.Count > 0) || !new HashSet<RM_CellPos>(r.RemainingCells).SetEquals(model) || r.RemainingCells.Count != model.Count))
                    bad = "record and model differ: active " + r.Active + " cells " + r.RemainingCells.Count + " model " + model.Count;
            }
        }
        Row("command_record_random", B("given_up", "inv_interrupted_dropped", "inv_standing_area_or_queue"), "random", bad == null ? "PASS" : "FAIL", n,
            bad == null ? "seed " + seed + ": 3000 runs x 40 random steps (accept incl. empty and None, pick+done, each break, save round trip): the record always equals one live command's remaining cells (never two, never a queue), a break leaves nothing to resume, and a save round trip at every state changes nothing observable"
                        : "seed " + seed + ": " + bad + "; trace " + trace);
    }

    static void ClassifyBreaks()
    {
        var failures = new List<string>(); int n = 0;
        var want = new Dictionary<string, RM_GiveUpReason> {
            { "Ingest", RM_GiveUpReason.Hunger }, { "LayDown", RM_GiveUpReason.Sleep }, { "Flee", RM_GiveUpReason.FleeingDanger },
            { "FleeAndCower", RM_GiveUpReason.FleeingDanger }, { "Wait_Downed", RM_GiveUpReason.Downed }, { "GotoWander", RM_GiveUpReason.OtherJob }, { "Nuzzle", RM_GiveUpReason.OtherJob } };
        foreach (var kv in want) { n++; var g = RM_CommandRecord.ClassifyInterruption(kv.Key, false, false, false); if (g != kv.Value) failures.Add(kv.Key + "->" + g); }
        n += 4;
        if (RM_CommandRecord.ClassifyInterruption("Ingest", true, false, false) != RM_GiveUpReason.Downed) failures.Add("downed not first");
        if (RM_CommandRecord.ClassifyInterruption("GotoWander", false, true, false) != RM_GiveUpReason.MentalState) failures.Add("mental state");
        if (RM_CommandRecord.ClassifyInterruption("RM_DigPitAnimal", true, true, true) != RM_GiveUpReason.None) failures.Add("our own job read as a break");
        if (RM_CommandRecord.ClassifyInterruption(null, false, false, false) == RM_GiveUpReason.None) failures.Add("null job read as no break");
        Row("classify_breaks", B("given_up", "inv_interrupted_dropped"), "fixed", failures.Count == 0 ? "PASS" : "FAIL", n,
            failures.Count == 0 ? "eating, sleeping, fleeing, downed, mental state map to their own reason; any other job is a break; our own command job is not" : string.Join("; ", failures));
    }

    // ------------------------------------------------------------------ the button follows the trainable

    static void Gizmo()
    {
        var failures = new List<string>(); int n = 0;
        foreach (RM_UtilitySpeciesRole role in Enum.GetValues(typeof(RM_UtilitySpeciesRole)))
            for (int m = 0; m < 64; m++)
            {
                var g = new RM_GizmoInput { Role = role, IsPlayerFaction = (m & 1) != 0, IsDead = (m & 2) != 0, HasLearnedObedience = (m & 4) != 0, HasLearnedSpeciesTrainable = (m & 8) != 0, HasLearnedVanillaDig = (m & 16) != 0, CommandsEnabled = (m & 32) != 0 };
                var d = RM_GizmoRuleKernel.Evaluate(g); n++;
                bool want = g.CommandsEnabled && !g.IsDead && g.IsPlayerFaction && role != RM_UtilitySpeciesRole.None && g.HasLearnedSpeciesTrainable;
                if (d.ShowCommandGizmo != want) failures.Add(role + " mask " + m + " show " + d.ShowCommandGizmo + " want " + want);
                if (want && d.CommandKind != (role == RM_UtilitySpeciesRole.Digger ? RM_CommandKind.DigPit : RM_CommandKind.ClearTrees)) failures.Add(role + " kind " + d.CommandKind);
                if (!want && d.CommandKind != RM_CommandKind.None) failures.Add(role + " hidden but kind " + d.CommandKind);
            }
        Row("button_follows_trainable", B("trained_command", "inv_training_directs", "settings", "inv_droid_orders"), "sweep", failures.Count == 0 ? "PASS" : "FAIL", n,
            failures.Count == 0 ? "3 roles x 64 flag sets: the button shows exactly for a living colony animal of a utility role that learned its own trainable with commands on; Obedience alone, Odyssey's Dig, taming or species alone never show it; a non-utility pawn (a droid, a megavole: role None) never does; the kind follows the role" : string.Join("; ", failures.Take(6)));
    }

    // ------------------------------------------------------------------ natures

    static RM_NatureDiggerCell RandDig(Random rnd, int x, int z)
    {
        int depth = rnd.Next(0, 6);
        return new RM_NatureDiggerCell { Pos = new RM_CellPos(x, z), WithinPenReach = rnd.NextDouble() < 0.7, InHomeArea = rnd.NextDouble() < 0.4, CanDigSoil = rnd.NextDouble() < 0.5,
            CurrentDepth = depth, HasNaturalRock = rnd.NextDouble() < 0.15, CanRefillPit = depth > 0 && rnd.NextDouble() < 0.7, HasSpoilInReach = rnd.NextDouble() < 0.4, SpoilPos = new RM_CellPos(x + 1, z) };
    }

    static void DiggerNature()
    {
        int seed = int.Parse(Env("UC_SEED3", "9182"), CultureInfo.InvariantCulture);
        var rnd = new Random(seed);
        var on = RM_UtilitySettingsSnapshot.Defaults(); var off = on; off.DiggerNatureEnabled = false;
        string bad = null; int n = 0; var seen = new Dictionary<RM_NatureActKind, int>();
        for (int i = 0; i < 20000 && bad == null; i++)
        {
            int cap = rnd.Next(0, 6);
            var cells = new List<RM_NatureDiggerCell>(); int k = rnd.Next(0, 12);
            for (int j = 0; j < k; j++) cells.Add(RandDig(rnd, j, i % 7));
            double rk = rnd.NextDouble(); int ri = rnd.Next(-1000, 1000);
            var d = RM_NatureKernel.PickDiggerAct(on, false, cap, cells, rk, ri); n++;
            var dOff = RM_NatureKernel.PickDiggerAct(off, false, cap, cells, rk, ri);
            var dBusy = RM_NatureKernel.PickDiggerAct(on, true, cap, cells, rk, ri);
            if (dOff.Act != RM_NatureActKind.None) { bad = "acted with the digger nature off: " + dOff.Act; break; }
            if (dBusy.Act != RM_NatureActKind.None) { bad = "acted while busy: " + dBusy.Act; break; }
            int ecap = cap > 0 ? cap : 4;
            bool anyPit = cells.Any(c => c.WithinPenReach && !c.InHomeArea && c.CanDigSoil && c.CurrentDepth < ecap);
            bool anyRock = cells.Any(c => c.WithinPenReach && c.HasNaturalRock);
            bool anyFill = cells.Any(c => c.WithinPenReach && c.CanRefillPit && c.HasSpoilInReach && c.CurrentDepth > 0);
            if ((d.Act == RM_NatureActKind.None) != !(anyPit || anyRock || anyFill)) { bad = "act " + d.Act + " but candidates pit/rock/fill " + anyPit + "/" + anyRock + "/" + anyFill; break; }
            if (d.Act == RM_NatureActKind.None) continue;
            seen[d.Act] = seen.TryGetValue(d.Act, out var q) ? q + 1 : 1;
            var tc = cells.Where(c => c.Pos == d.TargetCell).ToList();
            if (tc.Count == 0) { bad = "target not among the cells (created)"; break; }
            var t = tc[0];
            if (!t.WithinPenReach) { bad = d.Act + " outside pen reach " + t.Pos; break; }
            if (d.Act == RM_NatureActKind.DiggerPit && (t.InHomeArea || !t.CanDigSoil || t.CurrentDepth >= ecap)) { bad = "own pit at home=" + t.InHomeArea + " soil=" + t.CanDigSoil + " depth " + t.CurrentDepth + "/" + ecap; break; }
            if (d.Act == RM_NatureActKind.DiggerMineRock && !t.HasNaturalRock) { bad = "mined a cell with no natural rock"; break; }
            if (d.Act == RM_NatureActKind.DiggerRefillPit && (!t.CanRefillPit || !t.HasSpoilInReach || t.CurrentDepth <= 0 || d.SpoilCell != t.SpoilPos)) { bad = "refill without a pit or spoil, or the wrong spoil cell"; break; }
        }
        Row("digger_nature_picker_random", B("digger_nature", "inv_digger_own_digging", "inv_digger_backfills", "pen_holds", "inv_pen_contains_habit", "settings"), "random",
            bad == null ? "PASS" : "FAIL", n,
            bad == null ? "seed " + seed + ": 20000 random neighbourhoods (0..11 cells, caps 0..5): the digger acts exactly when a candidate exists; every act is on a cell in its pen reach; its own pit never on a home area cell, only on diggable soil under the colonist depth; mining only natural rock; refill only a pit cell with spoil in reach, naming that spoil; nothing with the nature off or the animal busy; no target outside the given cells. Acts seen: " + string.Join(", ", seen.Select(kv => kv.Key + " " + kv.Value))
                        : "seed " + seed + " case " + n + ": " + bad);

        // every available kind and every candidate can be chosen (no kind starved)
        var cells2 = new List<RM_NatureDiggerCell> {
            new RM_NatureDiggerCell { Pos = new RM_CellPos(0,0), WithinPenReach = true, CanDigSoil = true },
            new RM_NatureDiggerCell { Pos = new RM_CellPos(1,0), WithinPenReach = true, HasNaturalRock = true },
            new RM_NatureDiggerCell { Pos = new RM_CellPos(2,0), WithinPenReach = true, CanDigSoil = true, CurrentDepth = 2, CanRefillPit = true, HasSpoilInReach = true, SpoilPos = new RM_CellPos(3,0) } };
        var kinds = new HashSet<RM_NatureActKind>(); var targets = new HashSet<RM_CellPos>();
        for (int s = 0; s < 100; s++) for (int ix = 0; ix < 5; ix++) { var d = RM_NatureKernel.PickDiggerAct(on, false, 4, cells2, s / 100.0, ix); kinds.Add(d.Act); targets.Add(d.TargetCell); }
        bool allK = kinds.SetEquals(new[] { RM_NatureActKind.DiggerPit, RM_NatureActKind.DiggerMineRock, RM_NatureActKind.DiggerRefillPit });
        Row("digger_nature_both_ways_reachable", B("digger_nature", "inv_digger_backfills", "inv_digger_own_digging"), "fixed", allK ? "PASS" : "FAIL", 500,
            allK ? "with a soil cell, a rock cell and a pit with spoil in reach, the rolls reach all three acts (dig, mine, refill): the nature runs both ways" : "kinds reached: " + string.Join(",", kinds));

        // pens: built floor and walls give nothing; wild ground gives acts; a pen of nothing but home-area soil gives no pit
        var floorPen = Enumerable.Range(0, 9).Select(i => new RM_NatureDiggerCell { Pos = new RM_CellPos(i, 0), WithinPenReach = true }).ToList();
        var outside = Enumerable.Range(0, 9).Select(i => new RM_NatureDiggerCell { Pos = new RM_CellPos(i, 5), WithinPenReach = false, CanDigSoil = true, HasNaturalRock = i % 3 == 0 }).ToList();
        int acts = 0;
        for (int s = 0; s < 200; s++) if (RM_NatureKernel.PickDiggerAct(on, false, 4, floorPen.Concat(outside).ToList(), s / 200.0, s).Act != RM_NatureActKind.None) acts++;
        var wild = Enumerable.Range(0, 9).Select(i => new RM_NatureDiggerCell { Pos = new RM_CellPos(i, 0), WithinPenReach = true, CanDigSoil = true }).ToList();
        int wildActs = 0;
        for (int s = 0; s < 200; s++) if (RM_NatureKernel.PickDiggerAct(on, false, 4, wild, s / 200.0, s).Act != RM_NatureActKind.None) wildActs++;
        Row("digger_pen_holds", B("pen_holds", "inv_pen_contains_habit"), "fixed", acts == 0 && wildActs == 200 ? "PASS" : "FAIL", 400,
            "a digger penned on built floor with built walls, soil and rock just outside the fence: " + acts + " acts of 200 rolls (want 0); penned on wild soil: " + wildActs + " of 200 (want 200). The pen reach itself is the game's (WithinPenReach is an input), see the not_kernel row");
    }

    static void FellerNature()
    {
        int seed = int.Parse(Env("UC_SEED4", "4417"), CultureInfo.InvariantCulture);
        var rnd = new Random(seed);
        var on = RM_UtilitySettingsSnapshot.Defaults(); var off = on; off.FellerNatureEnabled = false;
        string[] kinds = { "Plant_TreeOak", "Plant_TreePoplar", "Plant_TreePine", "Plant_TreeBirch" };
        string bad = null; int n = 0; var seen = new Dictionary<RM_NatureActKind, int>();
        for (int i = 0; i < 20000 && bad == null; i++)
        {
            var mem = new List<string>(); int mk = rnd.Next(0, 4);
            for (int j = 0; j < mk; j++) mem.Add(kinds[rnd.Next(kinds.Length)]);
            if (rnd.NextDouble() < 0.05) mem.Add("  ");
            var cells = new List<RM_NatureFellerCell>(); int k = rnd.Next(0, 10);
            for (int j = 0; j < k; j++)
            {
                bool tree = rnd.NextDouble() < 0.35;
                var grow = new List<string>(); foreach (var kd in kinds) if (rnd.NextDouble() < 0.3) grow.Add(kd);
                cells.Add(new RM_NatureFellerCell { Pos = new RM_CellPos(j, 0), WithinPenReach = rnd.NextDouble() < 0.7, InHomeArea = rnd.NextDouble() < 0.5, HasTree = tree, TreeDefName = tree ? kinds[rnd.Next(kinds.Length)] : null, GrowableTreeDefsHere = rnd.NextDouble() < 0.1 ? null : grow });
            }
            double rk = rnd.NextDouble(); int ri = rnd.Next(-1000, 1000);
            var d = RM_NatureKernel.PickFellerAct(on, false, mem, cells, rk, ri); n++;
            if (RM_NatureKernel.PickFellerAct(off, false, mem, cells, rk, ri).Act != RM_NatureActKind.None) { bad = "acted with the feller nature off"; break; }
            if (RM_NatureKernel.PickFellerAct(on, true, mem, cells, rk, ri).Act != RM_NatureActKind.None) { bad = "acted while busy"; break; }
            var memSet = new HashSet<string>(mem.Where(s => !string.IsNullOrWhiteSpace(s)));
            bool anyCut = cells.Any(c => c.WithinPenReach && c.HasTree);
            bool anyPlant = cells.Any(c => c.WithinPenReach && !c.HasTree && c.GrowableTreeDefsHere != null && c.GrowableTreeDefsHere.Any(memSet.Contains));
            if ((d.Act == RM_NatureActKind.None) != !(anyCut || anyPlant)) { bad = "act " + d.Act + " but candidates cut/plant " + anyCut + "/" + anyPlant; break; }
            if (d.Act == RM_NatureActKind.None) continue;
            seen[d.Act] = seen.TryGetValue(d.Act, out var q) ? q + 1 : 1;
            var t = cells.FirstOrDefault(c => c.Pos == d.TargetCell);
            if (!cells.Any(c => c.Pos == d.TargetCell)) { bad = "target not among the cells"; break; }
            if (!t.WithinPenReach) { bad = d.Act + " outside pen reach"; break; }
            if (d.Act == RM_NatureActKind.FellerCutTree && !t.HasTree) { bad = "felled a cell with no tree"; break; }
            if (d.Act == RM_NatureActKind.FellerPlantSapling && (t.HasTree || !memSet.Contains(d.SaplingTreeDefName ?? "") || t.GrowableTreeDefsHere == null || !t.GrowableTreeDefsHere.Contains(d.SaplingTreeDefName))) { bad = "sapling '" + d.SaplingTreeDefName + "' not a remembered kind, or where it cannot grow, or on a tree"; break; }
        }
        Row("feller_nature_picker_random", B("feller_nature", "inv_cutter_own_behaviour", "inv_feller_replants", "pen_holds", "inv_pen_contains_habit", "settings"), "random",
            bad == null ? "PASS" : "FAIL", n,
            bad == null ? "seed " + seed + ": 20000 random neighbourhoods: the feller acts exactly when a tree or a sapling cell is in its pen reach; it fells only cells with a tree (home area included); a sapling is only of a kind it remembers, only on an empty cell where that kind can grow; nothing with the nature off, busy, or with an empty memory and no tree. Acts seen: " + string.Join(", ", seen.Select(kv => kv.Key + " " + kv.Value))
                        : "seed " + seed + " case " + n + ": " + bad);

        // the fixed accept cases of feller_nature: oak felled -> oak sapling on soil, none on sand
        var memory = new RM_FelledTreeMemory(); memory.RecordFelled("Plant_TreeOak");
        var soil = new RM_NatureFellerCell { Pos = new RM_CellPos(0, 0), WithinPenReach = true, GrowableTreeDefsHere = new List<string> { "Plant_TreeOak", "Plant_TreePoplar" } };
        var sand = new RM_NatureFellerCell { Pos = new RM_CellPos(1, 0), WithinPenReach = true, GrowableTreeDefsHere = new List<string>() };
        var picks = new HashSet<string>(); int sandHits = 0;
        for (int s = 0; s < 100; s++)
        {
            var d = RM_NatureKernel.PickFellerAct(on, false, memory.RecentDefs, new List<RM_NatureFellerCell> { soil, sand }, s / 100.0, s);
            if (d.Act == RM_NatureActKind.FellerPlantSapling) { picks.Add(d.SaplingTreeDefName); if (d.TargetCell == sand.Pos) sandHits++; }
        }
        bool ok = picks.SetEquals(new[] { "Plant_TreeOak" }) && sandHits == 0;
        var orchard = new RM_NatureFellerCell { Pos = new RM_CellPos(0, 0), WithinPenReach = true, InHomeArea = true, HasTree = true, TreeDefName = "Plant_TreeApple" };
        var dh = RM_NatureKernel.PickFellerAct(on, false, null, new List<RM_NatureFellerCell> { orchard }, 0.3, 0);
        ok &= dh.Act == RM_NatureActKind.FellerCutTree;
        Row("feller_fixed_oak_sand_orchard", B("feller_nature", "inv_feller_replants", "inv_cutter_own_behaviour"), "fixed", ok ? "PASS" : "FAIL", 101,
            "after felling an oak: saplings " + string.Join(",", picks) + " (want only oak), on sand " + sandHits + " (want 0); a feller in a home-area orchard fells a fruit tree: " + dh.Act);

        // memory: recent kinds, bounded, kept over a save
        var m2 = new RM_FelledTreeMemory();
        for (int i = 0; i < 20; i++) m2.RecordFelled(kinds[i % 4]);
        m2.RecordFelled(""); m2.RecordFelled(null);
        var copy = new RM_FelledTreeMemory(); copy.LoadFromList(m2.ToSaveList());
        bool memOk = m2.RecentDefs.Count == RM_FelledTreeMemory.DefaultCapacity && m2.RecentDefs.Last() == kinds[19 % 4] && copy.RecentDefs.SequenceEqual(m2.RecentDefs) && !m2.Contains(null) && m2.Contains("Plant_TreeOak");
        Row("felled_memory_recent_and_saved", B("feller_nature", "inv_feller_replants", "whole_utility"), "fixed", memOk ? "PASS" : "FAIL", 23,
            memOk ? "20 fells of 4 kinds: the memory keeps the last " + RM_FelledTreeMemory.DefaultCapacity + " in order, ignores blank names, and a save copy equals it" : "memory " + string.Join(",", m2.RecentDefs) + " copy " + string.Join(",", copy.RecentDefs));
    }

    // ------------------------------------------------------------------ settings as shipped, swept

    static void Settings()
    {
        var failures = new List<string>(); int n = 0;
        // shipped defaults (from UtilityCreaturesMod.cs field initialisers) equal the kernel's Defaults()
        var D = RM_UtilitySettingsSnapshot.Defaults();
        var shipped = new Dictionary<string, string> {
            { "commandsEnabled", Env("UC_commandsEnabled", "?") }, { "diggerNatureEnabled", Env("UC_diggerNatureEnabled", "?") }, { "fellerNatureEnabled", Env("UC_fellerNatureEnabled", "?") },
            { "diggerNatureFrequency", Env("UC_diggerNatureFrequency", "?") }, { "fellerNatureFrequency", Env("UC_fellerNatureFrequency", "?") }, { "commandWorkSpeedMultiplier", Env("UC_commandWorkSpeedMultiplier", "?") } };
        var want = new Dictionary<string, string> {
            { "commandsEnabled", D.CommandsEnabled ? "true" : "false" }, { "diggerNatureEnabled", D.DiggerNatureEnabled ? "true" : "false" }, { "fellerNatureEnabled", D.FellerNatureEnabled ? "true" : "false" },
            { "diggerNatureFrequency", F(D.DiggerNatureFrequency) }, { "fellerNatureFrequency", F(D.FellerNatureFrequency) }, { "commandWorkSpeedMultiplier", F(D.CommandWorkSpeedMultiplier) } };
        foreach (var kv in want) { n++; if (shipped[kv.Key] != kv.Value) failures.Add(kv.Key + " shipped " + shipped[kv.Key] + " kernel default " + kv.Value); }
        if (!(D.CommandsEnabled && D.DiggerNatureEnabled && D.FellerNatureEnabled)) failures.Add("a switch is off by default");
        Row("settings_defaults_equal_shipped", B("settings", "inv_mod_settings"), "fixed", failures.Count == 0 ? "PASS" : "FAIL", n,
            failures.Count == 0 ? "the six shipped settings (UtilityCreaturesMod.cs) equal the kernel defaults; every switch on by default: " + string.Join(", ", shipped.Select(kv => kv.Key + "=" + kv.Value)) : string.Join("; ", failures));

        // every switch combination: each feature silent exactly when its switch is off, others unaffected
        failures.Clear(); n = 0;
        var trees = Rect(0, 0, 3, 3, Tree); var soil = Rect(0, 0, 3, 3, (x, z) => Soil(x, z));
        var dcells = new List<RM_NatureDiggerCell> { new RM_NatureDiggerCell { Pos = new RM_CellPos(0, 0), WithinPenReach = true, CanDigSoil = true } };
        var fcells = new List<RM_NatureFellerCell> { new RM_NatureFellerCell { Pos = new RM_CellPos(0, 0), WithinPenReach = true, HasTree = true, TreeDefName = "Plant_TreeOak" } };
        float[] freqs = { -1f, 0f, 0.05f, RM_UtilitySettingsSnapshot.MinFrequency, 0.5f, 1f, 2.5f, RM_UtilitySettingsSnapshot.MaxFrequency, 9f, float.NaN, float.PositiveInfinity };
        float[] speeds = { -1f, 0f, RM_UtilitySettingsSnapshot.MinWorkSpeed, 1f, RM_UtilitySettingsSnapshot.MaxWorkSpeed, 10f, float.NaN };
        for (int m = 0; m < 8; m++)
            foreach (var fq in freqs)
                foreach (var sp in speeds)
                {
                    var s = new RM_UtilitySettingsSnapshot { CommandsEnabled = (m & 1) != 0, DiggerNatureEnabled = (m & 2) != 0, FellerNatureEnabled = (m & 4) != 0, DiggerNatureFrequency = fq, FellerNatureFrequency = fq, CommandWorkSpeedMultiplier = sp };
                    n++;
                    var a1 = RM_OrderValidator.ValidateDrag(GoodPawn(RM_UtilitySpeciesRole.Digger), s, soil);
                    var a2 = RM_OrderValidator.ValidateDrag(GoodPawn(RM_UtilitySpeciesRole.Feller), s, trees);
                    if (a1.Accepted != s.CommandsEnabled || a2.Accepted != s.CommandsEnabled) failures.Add("commands " + s.CommandsEnabled + " drag accepted " + a1.Accepted + "/" + a2.Accepted);
                    var g = RM_GizmoRuleKernel.Evaluate(new RM_GizmoInput { Role = RM_UtilitySpeciesRole.Digger, IsPlayerFaction = true, HasLearnedSpeciesTrainable = true, CommandsEnabled = s.CommandsEnabled });
                    if (g.ShowCommandGizmo != s.CommandsEnabled) failures.Add("button with commands " + s.CommandsEnabled);
                    var dn = RM_NatureKernel.PickDiggerAct(s, false, 4, dcells, 0.5, 0);
                    if ((dn.Act != RM_NatureActKind.None) != s.DiggerNatureEnabled) failures.Add("digger nature " + s.DiggerNatureEnabled + " act " + dn.Act);
                    var fn = RM_NatureKernel.PickFellerAct(s, false, null, fcells, 0.5, 0);
                    if ((fn.Act != RM_NatureActKind.None) != s.FellerNatureEnabled) failures.Add("feller nature " + s.FellerNatureEnabled + " act " + fn.Act);
                    double pd = RM_NatureKernel.RareTickChance(s.DiggerNatureEnabled, fq);
                    if (!s.DiggerNatureEnabled && pd != 0) failures.Add("chance " + pd + " with nature off");
                    if (double.IsNaN(pd) || pd < 0 || pd > 1) failures.Add("chance out of [0,1]: " + pd + " at " + fq);
                    float cf = RM_UtilitySettingsSnapshot.ClampFrequency(fq), cw = RM_UtilitySettingsSnapshot.ClampWorkSpeed(sp);
                    if (!(cf >= RM_UtilitySettingsSnapshot.MinFrequency && cf <= RM_UtilitySettingsSnapshot.MaxFrequency)) failures.Add("freq clamp " + fq + "->" + cf);
                    if (!(cw >= RM_UtilitySettingsSnapshot.MinWorkSpeed && cw <= RM_UtilitySettingsSnapshot.MaxWorkSpeed)) failures.Add("speed clamp " + sp + "->" + cw);
                    int ft = RM_WorkSpeedKernel.FellingTicks(300f, 8f, sp), dt = RM_WorkSpeedKernel.DigNotchTicks(400, 8f, sp);
                    if (ft < 1 || dt < 1) failures.Add("ticks " + ft + "/" + dt + " at speed " + sp);
                }
        // all off: nothing acts, nothing commands, for random inputs
        var AO = RM_UtilitySettingsSnapshot.AllOff(); var rnd = new Random(55);
        for (int i = 0; i < 2000; i++)
        {
            n++;
            var dc = new List<RM_NatureDiggerCell>(); for (int j = 0; j < 6; j++) dc.Add(RandDig(rnd, j, 0));
            if (RM_NatureKernel.PickDiggerAct(AO, false, 4, dc, rnd.NextDouble(), rnd.Next()).Act != RM_NatureActKind.None) failures.Add("all off: digger acted");
            if (RM_NatureKernel.PickFellerAct(AO, false, new[] { "Plant_TreeOak" }, fcells, rnd.NextDouble(), rnd.Next()).Act != RM_NatureActKind.None) failures.Add("all off: feller acted");
            if (RM_OrderValidator.ValidateDrag(GoodPawn(RM_UtilitySpeciesRole.Digger), AO, soil).Accepted) failures.Add("all off: drag accepted");
            if (failures.Count > 0) break;
        }
        Row("settings_sweep_switches_and_ranges", B("settings", "inv_mod_settings"), "sweep", failures.Count == 0 ? "PASS" : "FAIL", n,
            failures.Count == 0 ? "8 switch sets x 11 frequencies (below, at and above the 0.1..5 range, NaN, infinity) x 7 work speeds (0.25..4 and outside): each feature is silent exactly when its own switch is off and the others still act; chance stays in [0,1] and is 0 with the nature off; the clamps land inside the shipped ranges; job ticks stay at least 1; all off, 2000 random neighbourhoods: no act and no accepted drag" : string.Join("; ", failures.Distinct().Take(8)));
    }

    static void RateAndSpeed()
    {
        // INFO: the tuning readings (C_RATE, C_SPEED are tuning readings, not bars), over the shipped ranges
        var parts = new List<string>(); bool mono = true; double prev = -1;
        foreach (float f in new[] { 0.1f, 0.25f, 0.5f, 1f, 2f, 3f, 5f })
        {
            double p = RM_NatureKernel.RareTickChance(true, f);
            if (p < prev) mono = false; prev = p;
            double perDay = p * RM_NatureKernel.RareTicksPerDay;
            double share = RM_NatureKernel.ExpectedTimeShare(true, f, 450);
            parts.Add("freq " + F(f) + ": " + F(perDay) + " acts/day, P(>=1 in 2 days) " + F(1 - Math.Pow(1 - p, 2 * RM_NatureKernel.RareTicksPerDay)) + ", time share at 450 ticks/act " + F(share));
        }
        Row("nature_rate_over_range", B("digger_nature", "feller_nature", "settings"), "info", mono ? "INFO" : "FAIL", 7,
            (mono ? "" : "chance falls as the frequency rises; ") + string.Join("; ", parts) + ". 'Now and then' at the shipped default; the top of the slider is the player's own choice. Whether the giver asks once per rare tick (250 ticks) is the game side's (lane 2).");
        // speed vs a skill-20 colonist, from the kernel's own constants
        var sp = new List<string>();
        foreach (float m in new[] { 0.25f, 0.5f, 1f, 2f, 4f })
        {
            double dig = RM_WorkSpeedKernel.EffectiveDigWorkPerTick(8f, m) / (RM_WorkSpeedKernel.DigWorkPerTickAtSpeedOne * RM_WorkSpeedKernel.ColonistSkill20MiningSpeed);
            double fell = RM_WorkSpeedKernel.EffectiveFellWorkPerTick(8f, m) / RM_WorkSpeedKernel.ColonistSkill20PlantSpeed;
            sp.Add("x" + F(m) + ": dig " + F(dig) + "x, fell " + F(fell) + "x a skill-20 colonist");
        }
        Row("speed_vs_colonist_over_range", B("inv_exceptional_at_task", "clear_trees", "dig_pit"), "info", "INFO", 5,
            string.Join("; ", sp) + ". At the shipped default both work over 3x a skill-20 colonist's rate; at the bottom of the slider (0.25) the beast works slower than that colonist (the player's own choice). Whether the colonist's real job uses these rates is the live reading C_SPEED.");
    }

    // ------------------------------------------------------------------ what the kernels cannot settle

    static void NotKernel()
    {
        Row("nk_two_beasts", B("two_beasts"), "not_kernel", "UNSETTLED", 0, "the look, the home-biome roster and taming are the game's and the species sitting's; settle in sc_command_yard (captures judged by the art judge, wildAnimals read as XML)");
        Row("nk_inv_two_new_species", B("inv_two_new_species"), "not_kernel", "UNSETTLED", 0, "own art and a home biome: settle on the species sitting's art and the roster patch, read in game");
        Row("nk_clear_trees_live", B("clear_trees"), "not_kernel", "UNSETTLED", 0, "the cut's wood, pathing tree to tree and the real time against a colonist: sc_command_yard");
        Row("nk_dig_pit_live", B("dig_pit"), "not_kernel", "UNSETTLED", 0, "FlowWorks pit cells, spoil and depth on the live map, and the real time against a colonist with a shovel: sc_command_yard");
        Row("nk_inv_exceptional_at_task", B("inv_exceptional_at_task"), "not_kernel", "UNSETTLED", 0, "the real job duration against a skill-20 colonist (C_SPEED): sc_command_yard");
        Row("nk_inv_cutter_ordered_cut", B("inv_cutter_ordered_cut"), "not_kernel", "UNSETTLED", 0, "the felling job tree after tree in game: sc_command_yard (the kernel's cell set is PASS above)");
        Row("nk_inv_digger_ordered_pit", B("inv_digger_ordered_pit"), "not_kernel", "UNSETTLED", 0, "the FlowWorks pit made by the animal's job (depth, rain fill, changed ground): sc_command_yard");
        Row("nk_inv_drag_command_one_area", B("inv_drag_command_one_area"), "not_kernel", "UNSETTLED", 0, "the drag gesture, the job giver and 'free again' on the live map: sc_command_yard");
        Row("nk_given_up_live", B("given_up"), "not_kernel", "UNSETTLED", 0, "a real need interrupting the job and a real save and load: sc_command_yard (the record's laws are PASS above)");
        Row("nk_inv_interrupted_dropped", B("inv_interrupted_dropped"), "not_kernel", "UNSETTLED", 0, "the over-head text and inspect line on the live animal after a real interruption: sc_command_yard");
        Row("nk_digger_nature_live", B("digger_nature"), "not_kernel", "UNSETTLED", 0, "the FlowWorks dig step, the mined rock and the refill on the live map, with signs: sc_left_to_nature");
        Row("nk_inv_digger_own_digging", B("inv_digger_own_digging"), "not_kernel", "UNSETTLED", 0, "a real pit or mined cell made by the loose digger: sc_left_to_nature");
        Row("nk_inv_digger_backfills", B("inv_digger_backfills"), "not_kernel", "UNSETTLED", 0, "a pit filled a level with the gravel near it, in game: sc_left_to_nature");
        Row("nk_feller_nature_live", B("feller_nature"), "not_kernel", "UNSETTLED", 0, "the felled tree, the sapling's growth condition (the game's) and the signs: sc_left_to_nature");
        Row("nk_inv_cutter_own_behaviour", B("inv_cutter_own_behaviour"), "not_kernel", "UNSETTLED", 0, "the loose feller's fells in game: sc_left_to_nature");
        Row("nk_inv_feller_replants", B("inv_feller_replants"), "not_kernel", "UNSETTLED", 0, "a sapling spawned at its first growth stage in game: sc_left_to_nature");
        Row("nk_pen_holds_live", B("pen_holds"), "not_kernel", "UNSETTLED", 0, "the pen reach (WithinPenReach) is computed by the game side under vanilla pen rules: sc_left_to_nature");
        Row("nk_inv_pen_contains_habit", B("inv_pen_contains_habit"), "not_kernel", "UNSETTLED", 0, "the pens of the scene, in game: sc_left_to_nature");
        Row("nk_trained_command_live", B("trained_command"), "not_kernel", "UNSETTLED", 0, "the Animals tab column order and the real gizmo on the selected animal: state read in sc_command_yard");
        Row("nk_inv_training_directs", B("inv_training_directs"), "not_kernel", "UNSETTLED", 0, "the trainable learned on the Animals tab in game: sc_command_yard");
        Row("nk_settings_live", B("settings"), "not_kernel", "UNSETTLED", 0, "the settings page and a load with every switch off: a live load");
        Row("nk_inv_mod_settings", B("inv_mod_settings"), "not_kernel", "UNSETTLED", 0, "the settings page in game: a live load");
        Row("nk_refused_at_drag_live", B("refused_at_drag"), "not_kernel", "UNSETTLED", 0, "the on-screen message at release and the caller's cell snapshot (rock, floor, reach): sc_command_yard");
        Row("nk_inv_refuse_at_click", B("inv_refuse_at_click"), "not_kernel", "UNSETTLED", 0, "the message on screen at the click: sc_command_yard");
        Row("nk_whole_utility", B("whole_utility"), "not_kernel", "UNSETTLED", 0, "the season with a reload and both animals: sc_whole_season");
    }

    static int Main()
    {
        Refusals();
        RandomDrags();
        OrderedScope();
        RedragAfterGiveUp();
        CommandRecord();
        CommandRecordRandom();
        ClassifyBreaks();
        Gizmo();
        DiggerNature();
        FellerNature();
        Settings();
        RateAndSpeed();
        NotKernel();
        return fails > 0 ? 1 : 0;
    }
}
