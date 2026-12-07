// Blind lane 1, GimmeSomeSlack 0.4.0, cycle 1 (judge-1796606538). Written from the bars alone (record.json inventory
// texts of the 17 in-scope bars), the shipped settings and the kernel AerialMath.cs. Compiled with the shipped
// FallenUnkink.cs and the Verse-free Core, so the fallen wire is the one the game draws (FallenPolishHooked is printed).
// One JSON row per line on stdout: id, bars, kind, verdict, cases, detail.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Text;
using RimMandrake.GimmeSomeSlack.Aerial;

public static class BlindLane1
{
    static int fails;
    static string J(string s) => "\"" + (s ?? "").Replace("\\", "\\\\").Replace("\"", "\\\"").Replace("\n", " ") + "\"";
    static void Row(string id, string[] bars, string kind, string verdict, int cases, string detail)
    {
        if (verdict == "FAIL") fails++;
        Console.WriteLine("{\"id\":" + J(id) + ",\"bars\":[" + string.Join(",", bars.Select(J)) + "],\"kind\":" + J(kind) +
                          ",\"verdict\":" + J(verdict) + ",\"cases\":" + cases + ",\"detail\":" + J(detail) + "}");
    }
    static string F(double v) => v.ToString("0.###", CultureInfo.InvariantCulture);
    static string R(P2 p) => "(" + p.X.ToString("R", CultureInfo.InvariantCulture) + "," + p.Z.ToString("R", CultureInfo.InvariantCulture) + ")";

    // ---------------------------------------------------------------- launch warning
    static readonly string[] BLaunch = { "launch_names_wires_that_snap" };

    static List<LaunchAnchor> World(params (int id, int x, int z, bool aboard)[] a) =>
        a.Select(t => new LaunchAnchor { Id = t.id, X = t.x, Z = t.z, Aboard = t.aboard }).ToList();
    static void Span(List<LaunchAnchor> w, int a, int b, SpanState st)
    {
        w.First(x => x.Id == a).Spans.Add((b, st));
        w.First(x => x.Id == b).Spans.Add((a, st));
    }
    static string Names(List<LaunchSnap> l) => "[" + string.Join(",", l.Select(n => n.Ground + "@" + n.X + "," + n.Z)) + "]";

    static void LaunchFixed()
    {
        var bad = new List<string>();
        int cases = 0;
        void Expect(string name, List<LaunchAnchor> w, bool keep, string want)
        {
            cases++;
            string got = Names(AerialMath.LaunchWarning(w, keep, true));
            if (got != want) bad.Add(name + " keep=" + keep + " got " + got + " want " + want);
        }
        foreach (bool keep in new[] { true, false })
        {
            var w = World((10, 1, 1, true), (20, 5, 7, false)); Span(w, 10, 20, SpanState.Up); Expect("ship-ground up", w, keep, "[20@5,7]");
            w = World((10, 1, 1, true), (20, 5, 7, false)); Span(w, 10, 20, SpanState.Cut); Expect("ship-ground cut", w, keep, "[]");
            w = World((10, 1, 1, true), (11, 2, 1, true)); Span(w, 10, 11, SpanState.Up); Expect("both aboard", w, keep, "[]");
            w = World((20, 5, 7, false), (21, 9, 7, false)); Span(w, 20, 21, SpanState.Up); Expect("both ground", w, keep, "[]");
            w = World((10, 1, 1, true), (20, 5, 7, false)); Span(w, 10, 20, SpanState.Planned); Expect("ship-ground planned (not strung)", w, keep, "[]");
            w = World((10, 1, 1, true), (20, 5, 7, false)); Span(w, 10, 20, SpanState.Unlinking); Expect("ship-ground unlink pending (still up)", w, keep, "[20@5,7]");
            w = World((10, 1, 1, true), (12, 2, 2, true), (20, 5, 7, false)); Span(w, 10, 20, SpanState.Up); Span(w, 12, 20, SpanState.Up); Expect("two ship anchors, one ground", w, keep, "[20@5,7]");
            w = World((10, 1, 1, true), (20, 5, 7, false), (21, 8, 3, false)); Span(w, 10, 21, SpanState.Up); Span(w, 10, 20, SpanState.Up); Expect("ordered by id", w, keep, "[20@5,7,21@8,3]");
        }
        cases++;
        string line = AerialMath.LaunchSnapLine("power pole", 5, 7);
        if (!line.Contains("power pole") || !line.Contains("5") || !line.Contains("7")) bad.Add("LaunchSnapLine lacks label or cell: " + line);
        Row("L1_LAUNCH_FIXED", BLaunch, "fixed", bad.Count == 0 ? "PASS" : "FAIL", cases,
            bad.Count == 0 ? "names exactly the ground anchors whose strung wire to an aboard anchor snaps; cut, planned, aboard-aboard, ground-ground never named; one line per anchor with its cell; keepAboard both ways. line=" + line
                           : string.Join(" | ", bad));
    }

    static (List<LaunchAnchor> w, Random r) RandomWorld(Random r)
    {
        int n = r.Next(2, 9);
        var w = new List<LaunchAnchor>();
        for (int i = 0; i < n; i++) w.Add(new LaunchAnchor { Id = 100 + i * 3 + r.Next(3), X = r.Next(0, 250), Z = r.Next(0, 250), Aboard = r.NextDouble() < 0.5 });
        var states = new[] { SpanState.Up, SpanState.Cut, SpanState.Planned, SpanState.Unlinking };
        for (int i = 0; i < n; i++)
            for (int j = i + 1; j < n; j++)
                if (r.NextDouble() < 0.35) Span(w, w[i].Id, w[j].Id, states[r.Next(4)]);
        return (w, r);
    }

    static void LaunchRandom()
    {
        const int seed = 40610;
        var r = new Random(seed);
        int cases = 0, nonEmpty = 0;
        string first = null;
        for (int k = 0; k < 4000 && first == null; k++)
        {
            var (w, _) = RandomWorld(r);
            foreach (bool keep in new[] { true, false })
            {
                cases++;
                var aboard = new HashSet<int>(w.Where(a => a.Aboard).Select(a => a.Id));
                // oracle from the bar: a ground anchor with a strung (physically up) wire to an anchor aboard
                var want = w.Where(g => !g.Aboard && g.Spans.Any(s => aboard.Contains(s.Item1) &&
                                     (s.Item2 == SpanState.Up || s.Item2 == SpanState.Unlinking)))
                            .OrderBy(g => g.Id).Select(g => g.Id + "@" + g.X + "," + g.Z);
                string ws = "[" + string.Join(",", want) + "]";
                string got = Names(AerialMath.LaunchWarning(w, keep, true));
                // conservation: the dialog names exactly what the take-off snaps
                var took = new SortedSet<int>();
                foreach (var s in w.Where(a => a.Aboard))
                    foreach (int g in AerialMath.SnappedAtLaunch(AerialMath.PlanRemoval(s.Id, false, s.Spans, aboard, keep), aboard, false)) took.Add(g);
                string tk = "[" + string.Join(",", took.Select(g => { var a = w.First(x => x.Id == g); return g + "@" + a.X + "," + a.Z; })) + "]";
                if (got != "[]") nonEmpty++;
                if (got != ws || got != tk)
                    first = "world " + k + " keep=" + keep + ": dialog " + got + " bar-oracle " + ws + " take-off " + tk + " anchors " +
                            string.Join(";", w.Select(a => a.Id + (a.Aboard ? "A" : "G") + "{" + string.Join(",", a.Spans.Select(s => s.Item1 + ":" + s.Item2)) + "}"));
            }
        }
        Row("L1_LAUNCH_RANDOM", new[] { "launch_names_wires_that_snap" }, "random", first == null ? "PASS" : "FAIL", cases,
            first ?? ("seed " + seed + ": dialog == bar oracle == take-off snapped set in every world (" + nonEmpty + " worlds named at least one anchor)"));
    }

    static void LaunchSwitchOff()
    {
        const int seed = 40611;
        var r = new Random(seed);
        int cases = 0, snappedWorlds = 0;
        string first = null;
        for (int k = 0; k < 2000; k++)
        {
            var (w, _) = RandomWorld(r);
            foreach (bool keep in new[] { true, false })
            {
                cases++;
                if (AerialMath.LaunchWarning(w, keep, false).Count != 0 && first == null) first = "warn off named something in world " + k;
                var aboard = new HashSet<int>(w.Where(a => a.Aboard).Select(a => a.Id));
                int snapped = w.Where(a => a.Aboard).Sum(s => AerialMath.SnappedAtLaunch(AerialMath.PlanRemoval(s.Id, false, s.Spans, aboard, keep), aboard, false).Count);
                if (snapped > 0) snappedWorlds++;
            }
        }
        cases++;
        if (AerialMath.LaunchWarning(null, true, true).Count != 0) first = first ?? "null anchors named something";
        Row("L1_LAUNCH_SWITCH_OFF", new[] { "launch_warning_switch_off" }, "sweep", first == null ? "PASS" : "FAIL", cases,
            first ?? ("seed " + seed + ": warn off names nothing (keepAboard both ways); the take-off's snap plan takes no warn input and still snaps wires in " + snappedWorlds + " world-runs"));
    }

    static void LaunchForgets()
    {
        var bad = new List<string>();
        var info = new List<string>();
        int cases = 0;
        foreach (bool job in new[] { false, true })
            foreach (bool keep in new[] { true, false })
            {
                cases++;
                var w = World((10, 1, 1, true), (20, 5, 7, false), (21, 6, 9, false));
                Span(w, 10, 20, SpanState.Up); Span(w, 10, 21, SpanState.Up);
                if (Names(AerialMath.LaunchWarning(w, keep, true)) != "[20@5,7,21@6,9]") bad.Add("setup not named");
                // the player cancels the launch and orders the wire 10-20 down
                var (remove, next) = AerialMath.OrderUnlink(SpanState.Up, job);
                void SetBoth(SpanState? st)
                {
                    foreach (var (a, b) in new[] { (10, 20), (20, 10) })
                    {
                        var an = w.First(x => x.Id == a);
                        an.Spans.RemoveAll(s => s.Item1 == b);
                        if (st.HasValue) an.Spans.Add((b, st.Value));
                    }
                }
                SetBoth(remove ? (SpanState?)null : next);
                string pending = Names(AerialMath.LaunchWarning(w, keep, true));
                if (!remove)
                {
                    info.Add("job=" + job + " pending unlink (wire still up) -> " + pending);
                    if (AerialMath.CompleteUnlink(next.Value)) SetBoth(null); else bad.Add("CompleteUnlink refused the pending unlink");
                }
                string after = Names(AerialMath.LaunchWarning(w, keep, true));
                if (after != "[21@6,9]") bad.Add("job=" + job + " keep=" + keep + " after unlink: " + after + " want [21@6,9]");
            }
        Row("L1_LAUNCH_FORGETS_UNLINKED", new[] { "launch_warning_forgets_unlinked_wire" }, "fixed", bad.Count == 0 ? "PASS" : "FAIL", cases,
            (bad.Count == 0 ? "an unlinked wire (instant with wire jobs off; once the colonist takes it down with wire jobs on) is not named again; the other named wire stays named. " : string.Join(" | ", bad) + ". ")
            + "Reading: " + string.Join("; ", info.Distinct()) + " (with wire jobs on the ordered wire is still strung and would snap, so the dialog still names it until the job is done; Stage 6 reads the live order of acts)");
    }

    // ---------------------------------------------------------------- wire jobs (link / unlink / switch)
    static void WireJobs()
    {
        var bad = new List<string>();
        int cases = 0;
        void Check(bool ok, string what) { cases++; if (!ok) bad.Add(what); }
        // link_is_colonist_job
        var st = AerialMath.OrderLink(false, SpanState.Up, true, false);
        Check(st == SpanState.Planned, "player link, jobs on -> " + st + " want Planned");
        Check(!AerialMath.SpanCarriesPower(SpanState.Planned), "Planned carries power");
        Check(!AerialMath.SpanIsPhysicallyUp(SpanState.Planned), "Planned is drawn strung");
        Check(AerialMath.PendingOrderOf(SpanState.Planned) == WireOrderKind.Link, "Planned has no pending link order");
        Check(AerialMath.CompleteLink(SpanState.Planned) == SpanState.Up, "completing the planned link does not bring it Up");
        Check(AerialMath.SpanCarriesPower(SpanState.Up), "Up carries no power");
        var cl = AerialMath.CancelLink(SpanState.Planned);
        Check(cl.remove, "cancel of a planned wire does not remove it");
        var cu = AerialMath.CancelLink(SpanState.Up);
        Check(!cu.remove && cu.next == SpanState.Up, "cancel after stringing removed or changed the wire");
        Check(AerialMath.WatchdogRepairs(new[] { new SpanNetRead { Span = 1, NetA = 3, NetB = 4, State = SpanState.Planned } }).Count == 0, "watchdog joins the nets of a planned wire");
        Check(AerialMath.OrderLink(true, SpanState.Planned, true, false) == null, "re-link of a planned wire changes it");
        // unlink_is_colonist_job
        var ou = AerialMath.OrderUnlink(SpanState.Up, true);
        Check(!ou.remove && ou.next == SpanState.Unlinking, "unlink order, jobs on -> remove=" + ou.remove + " next " + ou.next);
        Check(AerialMath.SpanCarriesPower(SpanState.Unlinking) && AerialMath.SpanIsPhysicallyUp(SpanState.Unlinking), "pending unlink drops power or the wire");
        Check(AerialMath.WatchdogRepairs(new[] { new SpanNetRead { Span = 1, NetA = 3, NetB = 4, State = SpanState.Unlinking } }).Count == 1, "watchdog does not keep a pending-unlink wire's nets joined");
        Check(AerialMath.CancelUnlink(SpanState.Unlinking) == SpanState.Up, "cancel of a pending unlink does not restore Up");
        Check(AerialMath.CompleteUnlink(SpanState.Unlinking), "completing the unlink job does not remove the wire");
        Check(!AerialMath.CompleteUnlink(SpanState.Up), "completing an unlink job removes a wire with no order");
        Check(AerialMath.OrderLink(true, SpanState.Unlinking, true, false) == SpanState.Up, "re-link does not cancel a pending unlink");
        var op = AerialMath.OrderUnlink(SpanState.Planned, true);
        Check(op.remove, "unlink of a planned wire does not cancel it");
        // new_switches_plain_default_on: switch off = instant
        Check(AerialMath.OrderLink(false, SpanState.Up, false, false) == SpanState.Up, "jobs off: link is not instant");
        Check(AerialMath.OrderUnlink(SpanState.Up, false).remove, "jobs off: unlink is not instant");
        Check(AerialMath.OrderLink(true, SpanState.Cut, false, false) == SpanState.Up, "jobs off: link on a cut wire is not an instant restore");
        // a dying anchor: a planned wire drops nothing, a pending-unlink wire falls like an up one
        var pr = AerialMath.PlanRemoval(1, true, new List<(int, SpanState)> { (2, SpanState.Planned), (3, SpanState.Unlinking) });
        Check(pr.Fallen.Count == 1 && pr.Fallen[0].Survivor == 3, "killed anchor: fallen " + string.Join(",", pr.Fallen.Select(f => f.Survivor)) + " want 3 only");
        Row("L1_WIREJOB_STATES", new[] { "link_is_colonist_job", "unlink_is_colonist_job", "new_switches_plain_default_on" }, "fixed",
            bad.Count == 0 ? "PASS" : "FAIL", cases, bad.Count == 0 ? "planned wire: no power, not strung, cancellable, Up on completion; ordered-down wire: stays up with power, cancellable, removed only on completion; switch off: instant link/unlink" : string.Join(" | ", bad));

        // conservation over every state: an unlink ORDER never makes a wire carry power or hang that did not before
        var bad2 = new List<string>();
        int c2 = 0;
        foreach (SpanState s in Enum.GetValues(typeof(SpanState)))
            foreach (bool job in new[] { true, false })
            {
                c2++;
                var (rm, nx) = AerialMath.OrderUnlink(s, job);
                bool powerAfter = !rm && nx.HasValue && AerialMath.SpanCarriesPower(nx.Value);
                bool upAfter = !rm && nx.HasValue && AerialMath.SpanIsPhysicallyUp(nx.Value);
                if (powerAfter && !AerialMath.SpanCarriesPower(s)) bad2.Add("OrderUnlink(" + s + ", jobs=" + job + ") -> " + nx + ": a wire that carried no power now carries power");
                if (upAfter && !AerialMath.SpanIsPhysicallyUp(s)) bad2.Add("OrderUnlink(" + s + ", jobs=" + job + ") -> " + nx + ": a wire that was down now hangs strung");
                var (lnRm, lnNx) = (false, AerialMath.OrderLink(true, s, job, false));
            }
        Row("L1_WIREJOB_UNLINK_CREATES_NO_POWER", new[] { "unlink_is_colonist_job" }, "sweep", bad2.Count == 0 ? "PASS" : "FAIL", c2,
            bad2.Count == 0 ? "no unlink order creates power or a strung wire" :
            string.Join(" | ", bad2) + ". Shrunk case: a cut span (both halves lying at their poles, no power) ordered down with wire jobs on. Bar: the wire 'stays up and carries power until a colonist has worked to take it down' -- a cut wire is not up and carries none; ordering it down must not re-energise it or redraw it strung. Would pass: OrderUnlink(Cut, true) leaves no power-carrying state (remove at once, or a pending-removal state that SpanCarriesPower/SpanIsPhysicallyUp read false). Stage-2 lane must read whether a caller reaches OrderUnlink with a Cut span (UnlinkClick accepts 'up or cut').");

        // timing: works a while; scales with length and speed
        var bad3 = new List<string>();
        int c3 = 0;
        int prev = 0;
        for (double len = 0; len <= 40; len += 0.5)
        {
            c3++;
            int t = AerialMath.WireWorkTicks(len, 1.0);
            if (t < 30) bad3.Add("len " + F(len) + " -> " + t + " ticks (< 30)");
            if (t < prev) bad3.Add("len " + F(len) + " shorter work than a shorter wire");
            prev = t;
        }
        int ps = int.MaxValue;
        foreach (double spd in new[] { 0.0, 0.05, 0.1, 0.3, 0.5, 1, 1.5, 2, 3 })
        {
            c3++;
            int t = AerialMath.WireWorkTicks(20, spd);
            if (t > ps) bad3.Add("speed " + F(spd) + " slower than a slower worker");
            if (t <= 0) bad3.Add("speed " + F(spd) + " -> " + t);
            ps = t;
        }
        Row("L1_WIREJOB_WORK_TIME", new[] { "link_is_colonist_job", "unlink_is_colonist_job" }, "sweep", bad3.Count == 0 ? "PASS" : "FAIL", c3,
            bad3.Count == 0 ? "work ticks >= 30, nondecreasing with span length (0..40), nonincreasing with construction speed (0..3); 20 cells at 1.0 = " + AerialMath.WireWorkTicks(20, 1) : string.Join(" | ", bad3));
    }

    // ---------------------------------------------------------------- retract
    static void Retract()
    {
        const int seed = 40612;
        var r = new Random(seed);
        var states = new[] { SpanState.Up, SpanState.Cut, SpanState.Planned, SpanState.Unlinking };
        string first = null;
        int cases = 0;
        for (int k = 0; k < 20000 && first == null; k++)
        {
            cases++;
            int nc = r.Next(0, 5), nl = r.Next(0, 6);
            var cords = new List<CordInfo>();
            for (int i = 0; i < nc; i++) cords.Add(new CordInfo { Partner = r.NextDouble() < 0.4 ? -1 : r.Next(1, 50), AimX = r.Next(0, 200), AimZ = r.Next(0, 200), TowardX = r.Next(0, 200), TowardZ = r.Next(0, 200) });
            var links = new List<(int, SpanState)>();
            for (int i = 0; i < nl; i++) links.Add((1000 + i, states[r.Next(4)]));
            bool show = AerialMath.ShowRetractBrokenWires(cords, links);
            var plan = AerialMath.PlanRetract(cords, links);
            bool broken = nc > 0 || links.Any(l => l.Item2 == SpanState.Cut);
            var wantCut = links.Where(l => l.Item2 == SpanState.Cut).Select(l => l.Item1).ToList();
            if (show != broken) first = "case " + k + ": button shown=" + show + " with broken=" + broken;
            else if (plan.CordIndices.Count != nc || plan.CordIndices.Distinct().Count() != nc) first = "case " + k + ": takes " + plan.CordIndices.Count + " of " + nc + " fallen cords";
            else if (!plan.CutPartnerIds.OrderBy(x => x).SequenceEqual(wantCut.OrderBy(x => x))) first = "case " + k + ": cut spans taken " + string.Join(",", plan.CutPartnerIds) + " want " + string.Join(",", wantCut);
            else if (plan.Any != broken) first = "case " + k + ": plan.Any=" + plan.Any;
        }
        // nulls (a pole with no lists)
        cases++;
        if (AerialMath.ShowRetractBrokenWires(null, null) || AerialMath.PlanRetract(null, null).Any) first = first ?? "null lists show or plan something";
        Row("L1_RETRACT_PLAN_RANDOM", new[] { "retract_broken_wires_job" }, "random", first == null ? "PASS" : "FAIL", cases,
            first ?? ("seed " + seed + ": the order shows exactly when the pole has a broken wire, whatever the far pole (dead partner -1, any id); it takes every fallen cord once and every cut span, never an up, planned or pending-unlink span (conservation: taken + left = all)"));

        var bad = new List<string>();
        int c2 = 0;
        void Check(bool ok, string what) { c2++; if (!ok) bad.Add(what); }
        Check(AerialMath.RetractExempt(true, 77, 77), "the retracting colonist is shocked by his own pole's wire");
        Check(!AerialMath.RetractExempt(true, 77, 78), "the retracting colonist is exempt from another pole's wire");
        Check(!AerialMath.RetractExempt(false, 77, 77), "a colonist on another job is exempt");
        Check(AerialMath.ShockTakes(true, false, false, false), "a crossing pawn is not shocked");
        int prev = 0;
        for (int n = 0; n <= 12; n++)
        {
            int t = AerialMath.RetractWorkTicks(n, 1.0);
            Check(t >= 30, "retract " + n + " wires -> " + t + " ticks");
            Check(t >= prev, "retract " + n + " wires faster than fewer");
            prev = t;
        }
        Check(AerialMath.RetractWorkTicks(3, 0.0) >= AerialMath.RetractWorkTicks(3, 2.0), "a slow worker retracts faster");
        Row("L1_RETRACT_EXEMPT_AND_TIME", new[] { "retract_broken_wires_job" }, "fixed", bad.Count == 0 ? "PASS" : "FAIL", c2,
            bad.Count == 0 ? "exempt only on the retract job of this pole, from this pole's wires; works >= 30 ticks, more for more wires (1 wire at 1.0 = " + AerialMath.RetractWorkTicks(1, 1) + ")" : string.Join(" | ", bad));
        Row("L1_RETRACT_EXEMPT_ID_ZERO", new[] { "retract_broken_wires_job" }, "info", "INFO", 1,
            "RetractExempt requires jobTargetAnchorId > 0: a pole with thingIDNumber 0 never exempts its retracting colonist (RetractExempt(true,0,0)=" + AerialMath.RetractExempt(true, 0, 0) + "). Rare: thing ids are large in play.");
    }

    // ---------------------------------------------------------------- Ignition wind lean
    static void Wind()
    {
        const int seed = 40613;
        var r = new Random(seed);
        var bad = new List<string>();
        int overChord = 0; double overStrength = double.MaxValue;
        int cases = 0;
        for (int k = 0; k < 3000 && bad.Count < 4; k++)
        {
            cases++;
            double ang = r.NextDouble() * 2 * Math.PI, len = 2 + r.NextDouble() * 20;
            double dx = Math.Cos(ang) * len, dz = Math.Sin(ang) * len;
            double wa = r.NextDouble() * 2 * Math.PI, ws = 0.2 + r.NextDouble() * 2.3;
            double vx = Math.Cos(wa) * ws, vz = Math.Sin(wa) * ws;
            double strength = 0.25 + r.NextDouble() * 1.75, sag = 0.2 + r.NextDouble() * 1.4;
            int sd = r.Next();
            double cross = AerialMath.CrossSpanWind(dx, dz, vx, vz);
            // the lean in world space, averaged over 30 s: mean lat along the span normal n=(-dz,dx)/|d|
            (double mx, double mz, bool still) Lean(double ddx, double ddz, double wvx, double wvz)
            {
                double nx = -ddz / Math.Sqrt(ddx * ddx + ddz * ddz), nz = ddx / Math.Sqrt(ddx * ddx + ddz * ddz);
                double sum = 0; int n = 0; bool st = true;
                for (double t = 0; t < 30; t += 0.25)
                {
                    var f = AerialMath.SwayFrameWithWindVector(WireSwayLook.Gust, t, ddx, ddz, wvx, wvz, false, strength, sag, sd, 0, 10, 10);
                    if (!f.Still) st = false;
                    AerialMath.SwayPose(f, 0.5, out double lat, out _);
                    sum += lat; n++;
                }
                return (nx * sum / n, nz * sum / n, st);
            }
            var l1 = Lean(dx, dz, vx, vz);
            double windCrossWorldX = vx - (vx * dx + vz * dz) / (len * len) * dx, windCrossWorldZ = vz - (vx * dx + vz * dz) / (len * len) * dz;
            double along = l1.mx * windCrossWorldX + l1.mz * windCrossWorldZ;
            if (Math.Abs(cross) > 0.1)
            {
                if (l1.still) bad.Add("case " + k + ": still in wind cross=" + F(cross));
                else if (along <= 0) bad.Add("case " + k + ": the mean lean points against the cross wind (lean . crosswind = " + F(along) + ", cross " + F(cross) + ")");
                // the same wire named from its other end leans the same way in the world
                var l2 = Lean(-dx, -dz, vx, vz);
                double m1 = Math.Sqrt(l1.mx * l1.mx + l1.mz * l1.mz), m2 = Math.Sqrt(l2.mx * l2.mx + l2.mz * l2.mz);
                double cosd = m1 < 1e-9 || m2 < 1e-9 ? 1 : (l1.mx * l2.mx + l1.mz * l2.mz) / (m1 * m2);
                // a 30 s window of a gusting shiver is not a whole number of periods: the two means differ by a few percent, which
                // nobody sees; a lean that points another way or is a fifth bigger is the fault
                if (cosd < 0.98 || (m1 > 1e-6 && (m2 / m1 < 0.85 || m2 / m1 > 1.18)))
                    bad.Add("case " + k + ": the lean depends on which end is A (" + F(l1.mx) + "," + F(l1.mz) + " vs " + F(l2.mx) + "," + F(l2.mz) + ")");
                // wind turned 180 degrees: the lean turns too
                var l3 = Lean(dx, dz, -vx, -vz);
                if (l3.mx * l1.mx + l3.mz * l1.mz >= 0) bad.Add("case " + k + ": reversed wind does not reverse the lean");
            }
            // calm and zero wind: still
            var fc = AerialMath.SwayFrameWithWindVector(WireSwayLook.Gust, 3, dx, dz, vx, vz, true, strength, sag, sd, 0, 1, 1);
            var fz = AerialMath.SwayFrameWithWindVector(WireSwayLook.Pendulum, 3, dx, dz, 0, 0, false, strength, sag, sd, 0, 1, 1);
            if (!fc.Still || !fz.Still) bad.Add("case " + k + ": not still in calm");
            // ends never move
            var f0 = AerialMath.SwayFrameWithWindVector(WireSwayLook.Gust, 7, dx, dz, vx, vz, false, strength, sag, sd, 1, 1, 1);
            AerialMath.SwayPose(f0, 0, out double a0, out double b0); AerialMath.SwayPose(f0, 1, out double a1, out double b1);
            if (a0 != 0 || b0 != 0 || a1 != 0 || b1 != 0) bad.Add("case " + k + ": the insulator end moves");
            for (double t = 0.05; t < 1; t += 0.1)
            {
                AerialMath.SwayPose(f0, t, out double lt, out double rs);
                if (Math.Abs(lt) > sag + 1e-9 || rs < -1e-9) { bad.Add("case " + k + ": t=" + F(t) + " lat " + F(lt) + " rise " + F(rs) + " outside the sag " + F(sag)); break; }
                if (rs > sag + 1e-9) { overChord++; overStrength = Math.Min(overStrength, strength); break; }
            }
        }
        // strength 0 (the sway setting off) is still with Ignition too
        cases++;
        if (!AerialMath.SwayFrameWithWindVector(WireSwayLook.Gust, 1, 1, 0, 0, 2, false, 0, 0.6, 1, 0, 0, 0).Still) bad.Add("strength 0 still sways under Ignition wind");
        Row("L1_WIND_OVER_CHORD_INFO", new[] { "wires_lean_with_ignition_wind" }, "info", "INFO", cases,
            overChord + " random cases swing the wire's middle above the straight line between its insulators (rise > sag: the lean plus shiver passes 90 deg); lowest sway strength among them " + (overChord > 0 ? F(overStrength) : "n/a") + " (slider 0..2, default 1). Taste at high strength, no bar words on it.");
        Row("L1_WIND_LEAN_RANDOM", new[] { "wires_lean_with_ignition_wind" }, "random", bad.Count == 0 ? "PASS" : "FAIL", cases,
            bad.Count == 0 ? "seed " + seed + ": the time-mean lean points with the cross-span wind in world space, is the same from either end, reverses with the wind, is still in calm and zero wind, ends fixed, never past the sag" : "seed " + seed + ": " + string.Join(" | ", bad));

        var bad2 = new List<string>();
        int c2 = 0;
        foreach (WireSwayLook look in Enum.GetValues(typeof(WireSwayLook)))
            foreach (double w in new[] { 0.15, 0.5, 0.9, 1.5, 2.2 })
            {
                c2++;
                bool moved = false;
                for (double t = 0; t < 10 && !moved; t += 0.3)
                {
                    var f = AerialMath.SwayFrame(look, t, w, 1.0, 0.6, 5, 0, 3, 3);
                    AerialMath.SwayPose(f, 0.5, out double lat, out _);
                    if (Math.Abs(lat) > 1e-4) moved = true;
                }
                if (!moved) bad2.Add(look + " wind " + F(w) + " never moves");
            }
        Row("L1_WIND_OWN_SWAY_WITHOUT_IGNITION", new[] { "wires_lean_with_ignition_wind" }, "sweep", bad2.Count == 0 ? "PASS" : "FAIL", c2,
            bad2.Count == 0 ? "without Ignition (SwayFrame) every look sways at every vanilla wind 0.15..2.2" : string.Join(" | ", bad2));
        double along0 = 0;
        var fa = AerialMath.SwayFrameWithWindVector(WireSwayLook.Gust, 2, 1, 0, 2, 0, false, 1, 0.6, 1, 0, 0, 0);
        Row("L1_WIND_ALONG_SPAN_INFO", new[] { "wires_lean_with_ignition_wind" }, "info", "INFO", 1,
            "a wind straight along the span leaves the wire Still=" + fa.Still + " (no cross component): it neither leans nor shivers in a strong along-span wind. The bar says 'hang still in calm'; along-span wind is not calm, but a wire has nothing to lean across. Taste, not a bar breach." + (along0 == 0 ? "" : ""));
    }

    // ---------------------------------------------------------------- fallen wire
    static readonly string[] BFallen = { "fallen_wire_curves_onto_ground" };

    static List<P2> Resample(List<P2> pts, double step)
    {
        var o = new List<P2> { pts[0] };
        double carry = 0;
        for (int i = 1; i < pts.Count; i++)
        {
            P2 a = pts[i - 1], b = pts[i];
            double L = P2.Dist(a, b);
            if (L < 1e-12) continue;
            double s = step - carry;
            while (s <= L) { o.Add(P2.Lerp(a, b, s / L)); s += step; }
            carry = L - (s - step);
        }
        if (P2.Dist(o[o.Count - 1], pts[pts.Count - 1]) > 1e-9) o.Add(pts[pts.Count - 1]);
        return o;
    }

    /// <summary>Sharpest turn: the largest heading change between the chords (p[i-k], p[i]) and (p[i], p[i+k]) on a 0.02-cell resample,
    /// k = 5 (0.1 cell each side). A circle of radius R turns 2 asin(0.05/R) between such chords: 60 deg = R 0.1 cell, the cord's floor.</summary>
    static (double deg, P2 at, int idx) SharpestTurn(List<P2> pts, int from, int to)
    {
        var q = Resample(pts.GetRange(from, to - from + 1), 0.02);
        double best = 0; P2 at = default; int bi = -1;
        const int k = 5;
        for (int i = k; i + k < q.Count; i++)
        {
            double ax = q[i].X - q[i - k].X, az = q[i].Z - q[i - k].Z, bx = q[i + k].X - q[i].X, bz = q[i + k].Z - q[i].Z;
            double la = Math.Sqrt(ax * ax + az * az), lb = Math.Sqrt(bx * bx + bz * bz);
            if (la < 1e-9 || lb < 1e-9) continue;
            double c = Math.Max(-1, Math.Min(1, (ax * bx + az * bz) / (la * lb)));
            double d = Math.Acos(c) * 180 / Math.PI;
            if (d > best) { best = d; at = q[i]; bi = i; }
        }
        return (best, at, bi);
    }

    /// <summary>The drawn length of the ground wire in each cell: each segment split exactly where it crosses a cell line
    /// (its own crossings, sorted), each piece credited to the cell of its midpoint.</summary>
    static Dictionary<(int, int), double> DrawnGroundLengths(FallenLay l)
    {
        var s = new Dictionary<(int, int), double>();
        if (l.GroundFrom < 0) return s;
        for (int i = l.GroundFrom; i + 1 < l.Pts.Count; i++)
        {
            P2 a = l.Pts[i], b = l.Pts[i + 1];
            double L = P2.Dist(a, b);
            if (L < 1e-12) continue;
            var ts = new List<double> { 0, 1 };
            double dx = b.X - a.X, dz = b.Z - a.Z;
            if (Math.Abs(dx) > 1e-15) for (double x = Math.Ceiling(Math.Min(a.X, b.X)); x <= Math.Max(a.X, b.X); x++) { double t = (x - a.X) / dx; if (t > 0 && t < 1) ts.Add(t); }
            if (Math.Abs(dz) > 1e-15) for (double z = Math.Ceiling(Math.Min(a.Z, b.Z)); z <= Math.Max(a.Z, b.Z); z++) { double t = (z - a.Z) / dz; if (t > 0 && t < 1) ts.Add(t); }
            ts.Sort();
            for (int k = 0; k + 1 < ts.Count; k++)
            {
                double len = (ts[k + 1] - ts[k]) * L;
                if (len <= 0) continue;
                P2 m = P2.Lerp(a, b, (ts[k] + ts[k + 1]) / 2);
                var c = ((int)Math.Floor(m.X), (int)Math.Floor(m.Z));
                s[c] = (s.TryGetValue(c, out double v) ? v : 0) + len;
            }
        }
        return s;
    }

    /// <summary>Shock cells against drawn cells: a cell the wire is drawn through for 0.01 cell or more must shock; a shocking cell must
    /// carry some drawn wire. A sliver under 0.01 cell (a corner nick) may go either way: nobody sees or steps on it.</summary>
    static string CellMismatch(FallenLay l)
    {
        var shock = new HashSet<(int, int)>(AerialMath.GroundCells(l).Select(c => (c.x, c.z)));
        var drawn = DrawnGroundLengths(l);
        var miss = drawn.Where(kv => kv.Value >= 0.01 && !shock.Contains(kv.Key)).Select(kv => kv.Key + "=" + F(kv.Value)).ToList();
        var extra = shock.Where(c => !drawn.ContainsKey(c) && !(l.Pts.Count - l.GroundFrom == 1)).ToList();
        if (miss.Count == 0 && extra.Count == 0) return null;
        return "drawn-not-shock " + string.Join(";", miss) + " shock-not-drawn " + string.Join(";", extra);
    }

    static FallenLay RandomLay(Random r, Func<int, int, bool> walk, out string desc, out P2 basePt)
    {
        basePt = new P2(50 + 0.5, 50 + 0.5);
        double ang = r.NextDouble() * 2 * Math.PI, dist = 1.5 + r.NextDouble() * 18.5;
        var toward = new P2(basePt.X + Math.Cos(ang) * dist, basePt.Z + Math.Sin(ang) * dist);
        double h = 0.8 + r.NextDouble() * 1.8, ix = (r.NextDouble() - 0.5) * 0.8;
        var top = new P2(basePt.X + ix, basePt.Z + h);
        int sd = r.Next();
        int side = r.Next(-1, 2);
        double length = dist * 1.05;
        desc = "base " + R(basePt) + " toward " + R(toward) + " top " + R(top) + " len " + length.ToString("R", CultureInfo.InvariantCulture) + " seed " + sd + " side " + side;
        return AerialMath.LayFallen(top, basePt, toward, length, sd, walk, side);
    }

    static void Fallen()
    {
        Row("L1_FALLEN_POLISH_HOOKED", BFallen, "info", "INFO", 1, "FallenPolishHooked=" + AerialMath.FallenPolishHooked + " (the shipped FallenUnkink polish is compiled in: lane 1 tests the wire the game draws)");
        Func<int, int, bool> open = (x, z) => true;
        // open ground
        {
            const int seed = 40614;
            var r = new Random(seed);
            int cases = 0, groundless = 0;
            var tdBad = new List<string>(); var anyBad = new List<string>(); var cellBad = new List<string>(); var topBad = new List<string>();
            double worstTd = 0, worstAny = 0;
            for (int k = 0; k < 1500; k++)
            {
                cases++;
                var l = RandomLay(r, open, out string desc, out P2 bp);
                if (l.GroundFrom < 0) { groundless++; if (groundless <= 2) tdBad.Add("case " + k + " never reaches the ground: " + desc); continue; }
                // touchdown: 0.6 cell of arc each side of the first ground point
                double[] cum = new double[l.Pts.Count];
                for (int i = 1; i < l.Pts.Count; i++) cum[i] = cum[i - 1] + P2.Dist(l.Pts[i - 1], l.Pts[i]);
                int a = l.GroundFrom, b = l.GroundFrom;
                while (a > 0 && cum[l.GroundFrom] - cum[a] < 0.6) a--;
                while (b < l.Pts.Count - 1 && cum[b] - cum[l.GroundFrom] < 0.6) b++;
                if (b - a >= 2)
                {
                    var td = SharpestTurn(l.Pts, a, b);
                    worstTd = Math.Max(worstTd, td.deg);
                    if (td.deg > 60 && tdBad.Count < 3) tdBad.Add("case " + k + " touchdown turns " + F(td.deg) + " deg within 0.1 cell at " + td.at + ": " + desc);
                }
                var any = SharpestTurn(l.Pts, 0, l.Pts.Count - 1);
                worstAny = Math.Max(worstAny, any.deg);
                if (any.deg > 60 && anyBad.Count < 3) anyBad.Add("case " + k + " turns " + F(any.deg) + " deg within 0.1 cell at " + any.at + ": " + desc);
                string mm = CellMismatch(l);
                if (mm != null && cellBad.Count < 3) cellBad.Add("case " + k + ": " + mm + ": " + desc);
                if (P2.Dist(l.Pts[0], new P2(bp.X, bp.Z)) > 3 && topBad.Count < 1) topBad.Add("case " + k + " starts far from its pole");
            }
            Row("L1_FALLEN_OPEN_TOUCHDOWN", BFallen, "random", tdBad.Count == 0 ? "PASS" : "FAIL", cases,
                tdBad.Count == 0 ? "seed " + seed + ": on open ground no touchdown turns more than 60 deg within 0.1 cell of arc (radius >= the 0.1-cell cord floor); worst " + F(worstTd) + " deg" : "seed " + seed + ": " + string.Join(" | ", tdBad) + " (worst " + F(worstTd) + ")");
            Row("L1_FALLEN_OPEN_NO_TIGHT_TURN", BFallen, "random", anyBad.Count == 0 ? "PASS" : "FAIL", cases,
                anyBad.Count == 0 ? "seed " + seed + ": on open ground nothing forces a tight turn and none is drawn (worst " + F(worstAny) + " deg within 0.1 cell)" : "seed " + seed + ": on open ground, where no wall forces it: " + string.Join(" | ", anyBad) + " (worst " + F(worstAny) + ")");
            Row("L1_FALLEN_OPEN_SHOCK_CELLS_ARE_DRAWN_CELLS", BFallen, "random", cellBad.Count == 0 ? "PASS" : "FAIL", cases,
                cellBad.Count == 0 ? "seed " + seed + ": GroundCells (the shock contacts) equals the cells the drawn ground wire passes through (an independent exact split of each segment at the cell lines; slivers under 0.01 cell may go either way) in every lay" : "seed " + seed + ": " + string.Join(" | ", cellBad));
        }
        // blocked ground: random walls and rocks
        {
            const int seed = 40615;
            var r = new Random(seed);
            int cases = 0;
            var onBlock = new List<string>(); var cellBad = new List<string>(); var freeKink = new List<string>();
            double worstDepth = 0; int nicks = 0;
            for (int k = 0; k < 1200; k++)
            {
                cases++;
                var blocked = new HashSet<(int, int)>();
                int nb = r.Next(1, 7);
                for (int b = 0; b < nb; b++)
                {
                    int x0 = 50 + r.Next(-12, 13), z0 = 50 + r.Next(-12, 13), w = r.Next(1, 6), d = r.Next(1, 6);
                    if (r.NextDouble() < 0.5) d = 1; else w = 1;   // wall runs
                    for (int x = x0; x < x0 + w; x++) for (int z = z0; z < z0 + d; z++) blocked.Add((x, z));
                }
                blocked.Remove((50, 50));
                Func<int, int, bool> walk = (x, z) => !blocked.Contains((x, z));
                var l = RandomLay(r, walk, out string desc, out P2 bp);
                if (l.GroundFrom < 0) continue;
                for (int i = l.GroundFrom; i < l.Pts.Count; i++)
                {
                    P2 p = l.Pts[i];
                    if (P2.Dist(p, bp) <= 0.75 || !blocked.Contains(((int)Math.Floor(p.X), (int)Math.Floor(p.Z)))) continue;
                    // how deep inside the blocked ground: the distance to the nearest open cell
                    double depth = double.MaxValue;
                    for (int x = (int)Math.Floor(p.X) - 3; x <= (int)Math.Floor(p.X) + 3; x++)
                        for (int z = (int)Math.Floor(p.Z) - 3; z <= (int)Math.Floor(p.Z) + 3; z++)
                            if (!blocked.Contains((x, z)))
                            {
                                double ex = Math.Max(0, Math.Max(x - p.X, p.X - (x + 1))), ez = Math.Max(0, Math.Max(z - p.Z, p.Z - (z + 1)));
                                depth = Math.Min(depth, Math.Sqrt(ex * ex + ez * ez));
                            }
                    worstDepth = Math.Max(worstDepth, depth);
                    nicks++;
                    // a nick of a wall's edge is hidden under the wall; 0.15 cell in is a wire drawn through it
                    if (depth > 0.15) { if (onBlock.Count < 3) onBlock.Add("case " + k + " ground point " + p + " lies " + F(depth) + " cell inside blocked ground: " + desc); break; }
                }
                string mm = CellMismatch(l);
                if (mm != null && cellBad.Count < 3) cellBad.Add("case " + k + ": " + mm + ": " + desc);
                // a tight turn away from every blocked cell (more than 1.5 cells from any) is not forced by a wall
                var q = Resample(l.Pts.GetRange(l.GroundFrom, l.Pts.Count - l.GroundFrom), 0.02);
                for (int i = 5; i + 5 < q.Count; i++)
                {
                    double ax = q[i].X - q[i - 5].X, az = q[i].Z - q[i - 5].Z, bx = q[i + 5].X - q[i].X, bz = q[i + 5].Z - q[i].Z;
                    double la = Math.Sqrt(ax * ax + az * az), lb = Math.Sqrt(bx * bx + bz * bz);
                    if (la < 1e-9 || lb < 1e-9) continue;
                    double deg = Math.Acos(Math.Max(-1, Math.Min(1, (ax * bx + az * bz) / (la * lb)))) * 180 / Math.PI;
                    if (deg <= 60) continue;
                    bool nearWall = blocked.Any(c => Math.Abs(c.Item1 + 0.5 - q[i].X) <= 2.0 && Math.Abs(c.Item2 + 0.5 - q[i].Z) <= 2.0);
                    if (!nearWall) { if (freeKink.Count < 3) freeKink.Add("case " + k + " turns " + F(deg) + " deg at " + q[i] + " with no blocked cell within 1.5 cells: " + desc); break; }
                }
            }
            Row("L1_FALLEN_BLOCKED_STAYS_ON_OPEN_GROUND", BFallen, "random", onBlock.Count == 0 ? "PASS" : "FAIL", cases,
                onBlock.Count == 0 ? "seed " + seed + ": with random walls/rocks no ground point past the pole's own 0.75 cell lies more than 0.15 cell inside blocked ground (" + nicks + " points nick a wall edge, deepest " + F(worstDepth) + " cell)" : "seed " + seed + ": " + string.Join(" | ", onBlock));
            Row("L1_FALLEN_BLOCKED_SHOCK_CELLS_ARE_DRAWN_CELLS", BFallen, "random", cellBad.Count == 0 ? "PASS" : "FAIL", cases,
                cellBad.Count == 0 ? "seed " + seed + ": shock cells equal drawn ground cells with walls about" : "seed " + seed + ": " + string.Join(" | ", cellBad));
            Row("L1_FALLEN_BLOCKED_TIGHT_TURN_ONLY_BY_WALL", BFallen, "random", freeKink.Count == 0 ? "PASS" : "FAIL", cases,
                freeKink.Count == 0 ? "seed " + seed + ": every tight turn (> 60 deg within 0.1 cell) on the ground stands within 1.5 cells of a blocked cell" : "seed " + seed + ": " + string.Join(" | ", freeKink));
        }
        // LayTouches agrees with GroundCells
        {
            var r = new Random(40616);
            string bad = null; int cases = 0;
            for (int k = 0; k < 200 && bad == null; k++)
            {
                cases++;
                var l = RandomLay(r, (x, z) => true, out string desc, out _);
                var gc = new HashSet<(int, int)>(AerialMath.GroundCells(l).Select(c => (c.x, c.z)));
                for (int x = 30; x < 72 && bad == null; x++) for (int z = 30; z < 72; z++)
                        if (AerialMath.LayTouches(l, x, z) != gc.Contains((x, z))) { bad = "case " + k + " cell " + x + "," + z + ": " + desc; break; }
            }
            Row("L1_FALLEN_LAYTOUCHES_MATCHES_CELLS", BFallen, "random", bad == null ? "PASS" : "FAIL", cases, bad ?? "seed 40616: LayTouches (the shock test) is true exactly on GroundCells");
        }
    }

    public static int Main()
    {
        LaunchFixed(); LaunchRandom(); LaunchSwitchOff(); LaunchForgets();
        WireJobs(); Retract(); Wind(); Fallen();
        return fails > 0 ? 1 : 0;
    }
}
