// The Ember look he approved (ember_mockup.py, his words 11:00 AM PST 2026-12-15) and his rulings of 2026-12-15, as
// offline checks on the production kernel (RM_EmberKernel) and the draw-only show (RM_EmberShow):
//   sources   9:54 AM: "All four of those cases should generate embers. But not a fireplace or wood stove." 10:57 AM:
//             "Yes effigy and pyres should make them." Danger: a flame building that throws none, or a stove that does.
//   indoors   10:57 AM: "Embers inside a closed roofed building should not respond to map wind of course." Danger: a
//             hearth's sparks blown sideways through a closed room's walls.
//   truthful  9:42 AM: no wind, "erratically move upwards and then wink out"; with wind some "go In a parabola touching
//             another cell... that cell Is now at risk". Danger: an ember drawn touching down where no roll happened, a
//             spot fire with no ember drawn landing on it, or an ember landing in calm.
//   smooth    7:21 AM (S20261215T152105Z-5756): "jerky little glowing dots ... that lurch and stutter forward". Danger:
//             a drawn ember that stands still inside a tick and jumps at the next step.
//   colour    9:42 AM: "little glowing bits of orange". Danger: a green, dim red or white ember.
using System;
using System.Collections.Generic;
using System.Linq;

namespace RimMandrake.Ignition.SelfTest
{
    internal static class EmberLookTests
    {
        public static void Run(TestRunner t)
        {
            t.RunCase("ember_look/sources_follow_his_rulings", () =>
            {
                // A building with a flame overlay throws embers when its flame is an open fire of wood or plant matter.
                (string def, string label, string comp, bool throws)[] table =
                {
                    ("Campfire", "campfire", "CompFireOverlay", true),
                    ("TorchLamp", "torch lamp", "CompFireOverlay", true),
                    ("OilTorchLamp", "oil torch lamp", "CompFireOverlay", false),
                    ("TorchWallLamp", "wall torch", "CompFireOverlay", true),
                    ("Brazier", "brazier", "CompFireOverlay", true),
                    ("DarklightBrazier", "darklight brazier", "CompDarklightOverlay", true),
                    ("Darktorch", "darktorch", "CompDarklightOverlay", true),
                    ("DarktorchFungus", "darktorch", "CompDarklightOverlay", true),
                    ("Pyre", "pyre", "CompRitualFireOverlay", true),
                    ("Effigy", "effigy", "CompRitualFireOverlay", true),
                    ("FueledStove", "fueled stove", "CompFireOverlay", false),
                    ("AncientTableStoveFueled", "ancient fueled stove", "CompFireOverlay", false),
                    ("VFE_Fireplace", "fireplace", "CompFireOverlay", false),
                    ("Hearth_Stone", "stone hearth stove", "CompFireOverlay", false),
                    ("OilLamp", "oil lamp", "CompFireOverlay", false),
                    ("CandleStand", "candle stand", "CompFireOverlay", false),
                    ("Campfire", "campfire", null, false),
                };
                foreach (var c in table)
                    TestRunner.AssertEqual(c.throws, RM_EmberSources.HearthThrows(c.def, c.label, c.comp), "embers from " + c.def);

                // A burning wooden wall is a front cell (FuelKind.Wood) and throws embers like burning grass; a burning
                // pawn's attached fire throws them from where it stands (Launch).
                foreach (FuelKind fuel in new[] { FuelKind.Wood, FuelKind.Dry, FuelKind.Brush })
                {
                    var map = new FakeMap(64, FuelKind.Bare, 1.0);
                    var src = new Cell2(30, 30);
                    map.SetFuel(src, fuel);
                    var edge = new RM_FireEdgeKernel();
                    var k = new RM_EmberKernel(5UL);
                    var sim = new FakeSimulation(map, fireEdge: edge, embers: k, windAtTick: _ => new WindSample(RM_WindLevels.Ordinary, 0.0));
                    sim.Light(src, 1.0);
                    long before = 0;
                    sim.AdvanceTo(600, onLanding: _ => before++);
                    TestRunner.AssertTrue(before + k.Flights.Count > 0, "a burning " + fuel + " cell throws embers");
                }
                var pawnK = new RM_EmberKernel(6UL);
                EmberFlight pawn = pawnK.Launch(60, new Cell2(10, 10), 0.85, "attached", "pawn");
                TestRunner.AssertTrue(pawnK.Flights.ContainsKey(pawn.Serial), "a burning pawn throws embers");
            });

            t.RunCase("ember_look/indoors_ignores_map_wind", () =>
            {
                var map = new FakeMap(64, FuelKind.Dry, 1.0);
                var edge = new RM_FireEdgeKernel();
                var k = new RM_EmberKernel(9UL);
                var gale = new WindSample(RM_WindLevels.Gale, 0.0);
                var src = new Cell2(20, 30);
                EmberFlight inside = k.Launch(10, src, 1.2, "hearth", "a", 0.0, sheltered: true);
                EmberFlight outside = k.Launch(10, src, 1.2, "hearth", "b");
                var ends = new Dictionary<long, EmberLanding>();
                for (int tk = 20; tk <= 400; tk += IgnitionMath.StepTicks)
                    k.Step(map, edge, tk, gale, gale, null, l => ends[l.Flight.Serial] = l, shelteredAt: c => false);
                TestRunner.AssertTrue(ends.ContainsKey(inside.Serial) && ends.ContainsKey(outside.Serial), "both flights end");
                EmberLanding a = ends[inside.Serial], b = ends[outside.Serial];
                TestRunner.AssertTrue(Math.Abs(a.X - (src.X + inside.ScatterX)) < 1e-9 && Math.Abs(a.Y - (src.Y + inside.ScatterY)) < 1e-9,
                    "the sheltered flight takes no wind drift (ends at its source plus its own scatter)");
                TestRunner.AssertTrue(b.X - (src.X + outside.ScatterX) > 1.0, "its outdoor twin is blown downwind");
                TestRunner.AssertEqual(EmberFlightKind.Rise, a.Flight.Kind, "a sheltered ember rises and winks out");
                TestRunner.AssertTrue(!a.TouchedDown && !a.Lit, "a sheltered ember never touches down, even over dry fuel");

                // the predicate marks a front cell's flights sheltered too (a burning floor in a closed room)
                var k2 = new RM_EmberKernel(10UL);
                EmberFlight f2 = k2.Launch(10, src, 1.2);
                k2.Step(map, edge, 20, gale, gale, null, null, shelteredAt: c => c == src);
                TestRunner.AssertTrue(k2.Flights[f2.Serial].Sheltered, "shelteredAt marks the flight sheltered");

                // the drawn rise ember: no air indoors, so it stays over its fire; outdoors the gale carries it off
                Vec2 airIn = RM_EmberShow.AirOf(gale, true), airOut = RM_EmberShow.AirOf(gale, false);
                TestRunner.AssertTrue(airIn.X == 0.0 && airIn.Y == 0.0, "no air indoors");
                TestRunner.AssertNear(RM_EmberShow.AirCellsPerSecondPerStrength * RM_WindLevels.Gale, airOut.X, 1e-9, "outdoor air rides the wind");
                var show = new RM_EmberShow(3UL);
                show.Trickle(0, 600, 20.5, 30.5, 20.0, airIn);
                show.Trickle(0, 600, 40.5, 30.5, 20.0, airOut);
                double inMax = 0.0, outMax = 0.0;
                var pieces = new List<EmberPiece>();
                for (double tk = 0; tk < 700; tk += 2.5)
                {
                    pieces.Clear();
                    show.Frame(null, tk, pieces);
                    foreach (EmberPiece p in pieces.Where(p => p.Kind == EmberPieceKind.Body))
                    {
                        if (p.X < 30) inMax = Math.Max(inMax, Math.Abs(p.X - 20.5));
                        else outMax = Math.Max(outMax, p.X - 40.5);
                    }
                }
                TestRunner.AssertTrue(inMax < 1.6, "indoor embers stay over the fire, drift " + inMax.ToString("0.00"));
                TestRunner.AssertTrue(outMax > 4.0, "outdoor embers ride the gale, drift " + outMax.ToString("0.00"));
            });

            t.RunCase("ember_look/touchdown_draws_glow_and_catch_flare", () =>
            {
                foreach (bool lit in new[] { true, false })
                {
                    var show = new RM_EmberShow();
                    var landing = new EmberLanding
                    {
                        Flight = new EmberFlight { Serial = 1, Kind = EmberFlightKind.Lands },
                        Target = new Cell2(12, 19), X = 12.25, Y = 18.75, TouchedDown = true, Lit = lit,
                    };
                    show.Landed(landing, 60);
                    var pieces = new List<EmberPiece>();
                    show.Frame(null, 60, pieces);
                    bool AtLanding(EmberPiece p) => p.X == landing.X + 0.5 && p.Z == landing.Y + 0.5 && p.Alpha > 0;
                    TestRunner.AssertTrue(pieces.Any(p => p.Kind == EmberPieceKind.GroundHalo && AtLanding(p)),
                        "each touchdown glows at its exact ground point");
                    var flares = pieces.Where(p => p.Kind == EmberPieceKind.Flare).ToList();
                    TestRunner.AssertEqual(lit ? 1 : 0, flares.Count, "only a catch flares");
                    if (lit) TestRunner.AssertTrue(AtLanding(flares[0]), "the catch flares at the touchdown");
                }
            });

            t.RunCase("ember_look/landings_are_truthful", () =>
            {
                foreach (double strength in new[] { RM_WindLevels.Gust, RM_WindLevels.Gale, 0.0 })
                {
                    var map = new FakeMap(96, FuelKind.Bare, 1.0);
                    var src = new Cell2(30, 48);
                    map.Fill(28, 46, 32, 50, FuelKind.Dry);
                    map.Fill(36, 38, 60, 58, FuelKind.Dry);     // the grass downwind, across a bare break
                    map.Fill(33, 30, 35, 66, FuelKind.Bare);
                    var edge = new RM_FireEdgeKernel();
                    var k = new RM_EmberKernel(21UL);
                    var show = new RM_EmberShow(22UL);
                    var wind = new WindSample(strength, 0.0);
                    var sim = new FakeSimulation(map, fireEdge: edge, embers: k, windAtTick: _ => wind);
                    sim.Light(src, 1.5);
                    var landings = new List<EmberLanding>();
                    long seen = -1;
                    var pieces = new List<EmberPiece>();
                    // each landing arc: its drawn head just before its flight ends, to set beside the kernel's touchdown point
                    var arcIds = new List<(long serial, long id, int landsTick)>();
                    var arcHeads = new Dictionary<long, (double x, double z)>();
                    for (int tk = 10; tk <= 2400; tk += 10)
                    {
                        foreach (var a in arcIds.Where(a => a.landsTick <= tk).ToList())
                        {
                            arcIds.Remove(a);
                            pieces.Clear();
                            show.Frame(k, a.landsTick - 0.01, pieces);
                            foreach (EmberPiece p in pieces.Where(p => p.Kind == EmberPieceKind.Body && p.Id == a.id))
                                arcHeads[a.serial] = (p.X, p.Z);
                        }
                        sim.AdvanceTo(tk, onLanding: l => { landings.Add(l); show.Landed(l, tk); });
                        foreach (EmberFlight f in k.Flights.Values.Where(f => f.Serial > seen).OrderBy(f => f.Serial).ToList())
                        {
                            show.SeeFlight(f, RM_EmberShow.AirOf(wind, f.Sheltered), k, c => edge.IsAvailable(map, c));
                            if (show.TryArcId(f.Serial, out long arcId)) arcIds.Add((f.Serial, arcId, f.LandsTick));
                            seen = Math.Max(seen, f.Serial);
                        }
                        for (int s = 0; s < 4; s++) { pieces.Clear(); show.Frame(k, tk + s * 2.5, pieces); }
                    }
                    int touched = landings.Count(l => l.TouchedDown);
                    int lit = landings.Count(l => l.Lit);
                    TestRunner.AssertTrue(landings.Count > 20, "flights ended (" + landings.Count + ")");
                    foreach (EmberLanding l in landings)
                    {
                        TestRunner.AssertTrue(!l.Lit || l.TouchedDown, "a spot fire always has a drawn touchdown");
                        TestRunner.AssertTrue(!l.TouchedDown || l.Flight.Kind == EmberFlightKind.Lands, "only a landing flight touches down");
                        TestRunner.AssertTrue(!l.TouchedDown || FuelCatalog.IsCombustible(map.FuelAt(l.Target)) || l.Lit || edge.Fires.ContainsKey(l.Target),
                            "a touchdown lands inside a cell at risk");
                        TestRunner.AssertTrue((int)Math.Round(l.X, MidpointRounding.ToEven) == l.Target.X && (int)Math.Round(l.Y, MidpointRounding.ToEven) == l.Target.Y,
                            "the touchdown point lies in its target cell");
                    }
                    // the drawn arc ends where the kernel rolls: its head just before the flight ends is on the touchdown point
                    // its ground glow and catch flare are drawn at (the point plus half a cell)
                    int compared = 0;
                    double worst = 0.0;
                    foreach (EmberLanding l in landings.Where(l => l.TouchedDown && arcHeads.ContainsKey(l.Flight.Serial)))
                    {
                        (double x, double z) head = arcHeads[l.Flight.Serial];
                        double off = Math.Max(Math.Abs(head.x - (l.X + 0.5)), Math.Abs(head.z - (l.Y + 0.5)));
                        worst = Math.Max(worst, off);
                        compared++;
                    }
                    if (strength > 0.0)
                    {
                        TestRunner.AssertTrue(compared > 5, "wind " + strength + ": enough touchdowns with a drawn arc to compare (" + compared + ")");
                        TestRunner.AssertTrue(worst < 0.15, "wind " + strength + ": an arc ends on its kernel touchdown point, worst miss "
                            + worst.ToString("0.000") + " cells over " + compared + " touchdowns");
                    }
                    foreach (Cell2 spot in k.Spots)
                        TestRunner.AssertTrue(landings.Any(l => l.Lit && l.Target == spot), "every spot fire came from a drawn touchdown");
                    TestRunner.AssertEqual(touched, show.Touchdowns, "the show draws one ground glow per touchdown and none for a dud");
                    if (strength <= 0.0)
                    {
                        TestRunner.AssertEqual(0, touched, "no wind: none lands");
                        TestRunner.AssertEqual(0, lit, "no wind: no ember lights anything");
                        TestRunner.AssertEqual(0, show.Duds, "no wind: no arcs, so no duds");
                    }
                    else
                    {
                        TestRunner.AssertTrue(touched > 0, "wind " + strength + ": some embers touch down on the grass");
                        TestRunner.AssertTrue(touched < landings.Count, "wind " + strength + ": many wink out on the way");
                        TestRunner.AssertTrue(show.Duds >= 2 * show.Arcs, "two or three duds fly toward cells at risk for each landing arc");
                    }
                }
            });

            t.RunCase("ember_look/drawn_motion_has_no_jump", () =>
            {
                // a lit campfire in a gust, flights and decoration, drawn at 144 frames a second at speed 1 and at 60 at
                // speed 3: each ember's head moves every frame and no frame carries a jump
                foreach ((double speed, double fps) in new[] { (1.0, 144.0), (3.0, 60.0) })
                {
                    var map = new FakeMap(96, FuelKind.Bare, 1.0);
                    var edge = new RM_FireEdgeKernel();
                    var k = new RM_EmberKernel(31UL);
                    var show = new RM_EmberShow(32UL);
                    var wind = new WindSample(RM_WindLevels.Gust, 20.0);
                    var hearth = new Cell2(40, 40);
                    var tracks = new Dictionary<long, List<(double x, double z)>>();
                    var pieces = new List<EmberPiece>();
                    double perFrame = speed * 60.0 / fps;
                    int stepped = 0;
                    long seen = -1;
                    for (double tf = 0; tf < 900; tf += perFrame)
                    {
                        while (stepped + 10 <= tf)
                        {
                            stepped += 10;
                            k.EmitSteady(stepped, hearth, RM_EmberKernel.HearthHeat(21.0), wind.Strength, true, "hearth", "c", 10, RM_EmberKernel.HearthSparkRate);
                            k.Step(map, edge, stepped, wind, wind, null, l => show.Landed(l, stepped));
                            foreach (EmberFlight f in k.Flights.Values.Where(f => f.Serial > seen).ToList())
                            {
                                show.SeeFlight(f, RM_EmberShow.AirOf(wind, false), k, c => edge.IsAvailable(map, c));
                                seen = Math.Max(seen, f.Serial);
                            }
                            show.Trickle(stepped, 10, hearth.X + 0.5, hearth.Y + 0.5, 8.0, RM_EmberShow.AirOf(wind, false));
                            show.Pops(stepped, 10, hearth.X + 0.5, hearth.Y + 0.5, 1.6, RM_EmberShow.AirOf(wind, false));
                        }
                        if (tf < 120) continue;
                        pieces.Clear();
                        show.Frame(k, tf, pieces);
                        foreach (EmberPiece p in pieces.Where(p => p.Kind == EmberPieceKind.Body))
                        {
                            if (!tracks.TryGetValue(p.Id, out var tr)) tracks[p.Id] = tr = new List<(double, double)>();
                            tr.Add((p.X, p.Z));
                        }
                    }
                    var shares = new List<double>();
                    int frozen = 0, pairs = 0;
                    foreach (var tr in tracks.Values)
                    {
                        var steps = new List<double>();
                        for (int i = 1; i < tr.Count; i++) steps.Add(Math.Sqrt(Math.Pow(tr[i].x - tr[i - 1].x, 2) + Math.Pow(tr[i].z - tr[i - 1].z, 2)));
                        pairs += steps.Count;
                        frozen += steps.Count(s => s < 1e-5);
                        if (steps.Count < 20 || steps.Sum() <= 1e-6) continue;
                        double top = steps.OrderByDescending(s => s).Take(Math.Max(1, steps.Count / 10)).Sum();
                        shares.Add(top / steps.Sum());
                    }
                    TestRunner.AssertTrue(shares.Count > 20, "enough embers drawn long enough to judge (" + shares.Count + ")");
                    TestRunner.AssertTrue(frozen == 0, "speed " + speed + ": " + frozen + " of " + pairs + " frames left an ember standing still");
                    double mean = shares.Average();
                    TestRunner.AssertTrue(mean < 0.25, "speed " + speed + ": the largest tenth of frames carries " + mean.ToString("0.000") + " of the path (steady motion 0.10; a step jump >= 0.5)");
                }
            });

            t.RunCase("ember_look/colour_is_glowing_orange", () =>
            {
                // the body is orange at every glow; the core is yellow-white and smaller than the body; nothing is green
                foreach (double g in new[] { 0.05, 0.3, 0.6, 1.0 })
                {
                    RM_EmberShow.BodyColour(g, out double r, out double gg, out double b);
                    double hue = Hue(r, gg, b);
                    TestRunner.AssertTrue(hue >= 15.0 && hue <= 40.0, "body hue " + hue.ToString("0") + " at glow " + g + " is orange");
                    TestRunner.AssertTrue(r > 0.9, "the body stays bright (not a dim red dot) at glow " + g);
                }
                TestRunner.AssertTrue(RM_EmberShow.CoreSigma < 0.6 * RM_EmberShow.BodySigma, "the white core is smaller than the orange body");
                double coreHue = Hue(RM_EmberShow.CoreR, RM_EmberShow.CoreG, RM_EmberShow.CoreB);
                TestRunner.AssertTrue(coreHue >= 30.0 && coreHue <= 60.0, "the core is yellow-white, hue " + coreHue.ToString("0"));
            });

            t.RunCase("ember_look/warm_start_restores_embers_and_smoke_trails_on_paused_load", () =>
            {
                // Loading a saved map while paused (walk_look_arrival_1 Run 11 Station 1) must show glowing embers
                // and wispy smoke trails above active burning fires immediately, without waiting for a tick.
                var wind = new WindSample(RM_WindLevels.Ordinary, 0.0);
                Vec2 airOut = RM_EmberShow.AirOf(wind, false);
                Vec2 airIn = RM_EmberShow.AirOf(wind, true);
                var show = new RM_EmberShow(41UL);
                double now = 5105.0;
                int added = 0;
                for (int i = 0; i < 10; i++)
                    added += show.WarmStart(now, 124.0, 121.5 + (i % 4), 11.5 + (i / 4), 0.75, airOut, minAgeTicks: 20.0);
                TestRunner.AssertTrue(added > 0, "warm start populates live rising embers across an active 10-cell fire (" + added + ")");
                var pieces = new List<EmberPiece>();
                show.Frame(null, now, pieces);
                int bodies = pieces.Count(p => p.Kind == EmberPieceKind.Body);
                int smokes = pieces.Count(p => p.Kind == EmberPieceKind.Smoke);
                TestRunner.AssertTrue(bodies >= 2, "paused load immediately draws glowing ember bodies (" + bodies + ")");
                TestRunner.AssertTrue(smokes >= 2, "paused load immediately draws wispy smoke trails behind rising embers (" + smokes + ")");

                // Brand-new fire (<= minAgeTicks old) or zero rate adds nothing.
                var fresh = new RM_EmberShow(42UL);
                TestRunner.AssertEqual(0, fresh.WarmStart(now, 10.0, 182.5, 13.5, 0.75, airOut, minAgeTicks: 20.0),
                    "a 10-tick-old fire gets no pre-fire warm-start embers");
                TestRunner.AssertEqual(0, fresh.WarmStart(now, 120.0, 121.5, 12.5, 0.0, airOut),
                    "zero emission rate adds no warm-start embers");

                // Sheltered indoor fire keeps its warm-start embers near the source with zero wind drift.
                var indoor = new RM_EmberShow(43UL);
                for (int i = 0; i < 20; i++)
                    indoor.WarmStart(now, 144.0, 50.5, 50.5, 2.0, airIn);
                pieces.Clear();
                indoor.Frame(null, now, pieces);
                double maxDrift = pieces.Where(p => p.Kind == EmberPieceKind.Body).Select(p => Math.Abs(p.X - 50.5)).DefaultIfEmpty(0.0).Max();
                TestRunner.AssertTrue(pieces.Any(p => p.Kind == EmberPieceKind.Body) && maxDrift < 1.6,
                    "sheltered warm-start embers stay above their flame (maxDrift " + maxDrift.ToString("0.00") + ")");

                // A long-burning fire (history far above max Rise life 2.4 s) caps its thinning window at 2.4 s
                // rather than underflowing Poisson and returning an empty warm-start.
                var longBurn = new RM_EmberShow(44UL);
                int longAdded = 0;
                for (int i = 0; i < 10; i++)
                    longAdded += longBurn.WarmStart(now, 100000.0, 121.5 + (i % 4), 11.5 + (i / 4), 0.75, airOut, minAgeTicks: 20.0);
                pieces.Clear();
                longBurn.Frame(null, now, pieces);
                TestRunner.AssertTrue(longAdded > 0 && pieces.Count(p => p.Kind == EmberPieceKind.Body) >= 2
                    && pieces.Count(p => p.Kind == EmberPieceKind.Smoke) >= 2,
                    "long-burning fire warm-start caps history at 2.4 s and still draws embers and smoke (added " + longAdded + ")");

                // SeeFlight with a finite maxBirthTick (paused load) clamps both Rise births and Lands dud births
                // to <= now so flights launched just before the save draw immediately on Frame(k, now, ...).
                var riseShow = new RM_EmberShow(45UL);
                for (int i = 0; i < 12; i++)
                {
                    var rf = new EmberFlight { Serial = 100 + i, Source = new Cell2(30, 30), LaunchedTick = (int)now - 2, LandsTick = (int)now + 60, Kind = EmberFlightKind.Rise };
                    riseShow.SeeFlight(rf, airOut, null, null, maxBirthTick: now);
                }
                pieces.Clear();
                riseShow.Frame(null, now, pieces);
                int riseDrawn = pieces.Where(p => p.Kind == EmberPieceKind.Body).Select(p => p.Id).Distinct().Count();
                TestRunner.AssertEqual(12, riseDrawn, "maxBirthTick clamps every restored Rise flight to <= now (" + riseDrawn + "/12)");

                var galeMap = new FakeMap(64, FuelKind.Dry, 1.0);
                var galeEdge = new RM_FireEdgeKernel();
                var galeK = new RM_EmberKernel(46UL);
                var gale = new WindSample(RM_WindLevels.Gale, 0.0);
                Vec2 galeAir = RM_EmberShow.AirOf(gale, false);
                for (int i = 0; i < 6; i++)
                    galeK.Launch((int)now - 4, new Cell2(20, 30), 1.5);
                galeK.Step(galeMap, galeEdge, (int)now, gale, gale, null, null);
                var landsShow = new RM_EmberShow(47UL);
                foreach (EmberFlight lf in galeK.Flights.Values.Where(f => f.Kind == EmberFlightKind.Lands).OrderBy(f => f.Serial))
                    landsShow.SeeFlight(lf, galeAir, galeK, c => galeEdge.IsAvailable(galeMap, c), maxBirthTick: now);
                TestRunner.AssertTrue(landsShow.Arcs > 0 && landsShow.Duds >= 2 * landsShow.Arcs,
                    "restored Lands flights create arcs and duds (" + landsShow.Arcs + " arcs, " + landsShow.Duds + " duds)");
                pieces.Clear();
                landsShow.Frame(galeK, now, pieces);
                int landsDrawn = pieces.Where(p => p.Kind == EmberPieceKind.Body).Select(p => p.Id).Distinct().Count();
                TestRunner.AssertEqual(landsShow.Arcs + landsShow.Duds, landsDrawn,
                    "maxBirthTick clamps every restored Lands arc and dud to <= now (" + landsDrawn + "/" + (landsShow.Arcs + landsShow.Duds) + ")");
            });

            t.RunCase("ember_look/streaks_stay_short_and_soft_not_star_map_webs", () =>
            {
                // Run 13 Station 2 Plumes: long 0.1 s high-alpha (0.9) streaks over a dense campfire cluster joined
                // neighboring sparks into a branching constellation / star-map shape. Keep each streak a short, soft
                // motion hint behind its head.
                TestRunner.AssertTrue(RM_EmberShow.StreakSeconds <= 0.06,
                    "StreakSeconds stays short (<= 0.06 s, got " + RM_EmberShow.StreakSeconds.ToString("0.000") + ")");
                var show = new RM_EmberShow(51UL);
                Vec2 air = RM_EmberShow.AirOf(new WindSample(RM_WindLevels.Ordinary, 0.0), false);
                show.WarmStart(1357.0, 144.0, 6.5, 6.5, 4.0, air);
                var pieces = new List<EmberPiece>();
                show.Frame(null, 1357.0, pieces);
                var streaks = pieces.Where(p => p.Kind == EmberPieceKind.Streak).ToList();
                TestRunner.AssertTrue(streaks.Count > 0, "rising embers still emit short motion streaks");
                double maxAlpha = streaks.Max(p => p.Alpha);
                TestRunner.AssertTrue(maxAlpha <= 0.60,
                    "streak alpha stays soft (<= 0.60, got " + maxAlpha.ToString("0.000") + ") so nearby sparks never look joined by solid bars");
            });
        }

        private static double Hue(double r, double g, double b)
        {
            double max = Math.Max(r, Math.Max(g, b)), min = Math.Min(r, Math.Min(g, b));
            if (max - min < 1e-9) return 0.0;
            double h = max == r ? (g - b) / (max - min) : max == g ? 2.0 + (b - r) / (max - min) : 4.0 + (r - g) / (max - min);
            h *= 60.0;
            return h < 0 ? h + 360.0 : h;
        }
    }
}
