using HarmonyLib;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Reflection;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.Graffiti
{
    /// <summary>0.3.0 live probes for the blood lure (jawa/static_call; one string in, one line out). They stage with the game's own calls
    /// and read state back. Never called by play.</summary>
    public static class RM_GraffitiLureProof
    {
        private static readonly CultureInfo CI = CultureInfo.InvariantCulture;

        private static IntVec3 CellOf(string s)
        {
            string[] a = s.Trim().Split(',');
            return new IntVec3(int.Parse(a[0].Trim()), 0, int.Parse(a[1].Trim()));
        }

        private static Pawn Named(string name)
        {
            name = (name ?? "").Trim();
            if (name.StartsWith("#")) return Find.CurrentMap.mapPawns.FreeColonistsSpawned.OrderBy(p => p.thingIDNumber).Skip(int.Parse(name.Substring(1))).FirstOrDefault();
            return Find.CurrentMap.mapPawns.AllPawnsSpawned.FirstOrDefault(p => p.LabelShort == name);
        }

        private static Faction Enemy(string name)
        {
            name = (name ?? "enemy").Trim();
            var hostile = Find.FactionManager.AllFactions.Where(f => !f.IsPlayer && !f.Hidden && !f.defeated && f.def.humanlikeFaction && f.HostileTo(Faction.OfPlayer)).ToList();
            if (name == "enemy") return hostile.FirstOrDefault();
            if (name == "enemy2") return hostile.Skip(1).FirstOrDefault();
            return Find.FactionManager.AllFactions.FirstOrDefault(f => f.Name == name);
        }

        private static Filth_Mark LureAt(string cell)
        {
            Map map = Find.CurrentMap;
            IntVec3 c = CellOf(cell);
            return c.InBounds(map) ? c.GetThingList(map).OfType<Filth_Mark>().FirstOrDefault(m => RaiderLure.IsLure(m)) : null;
        }

        private static string Read(Filth_Mark m)
        {
            if (m == null || !m.Spawned) return "none";
            float b = m.BloodNow();
            return "blood " + b.ToString("0.000", CI) + " look " + RM_GraffitiKernel.LureLook(b, m.WashedLately) + " step " + m.weatherStep + " by " + (m.makerFaction?.Name ?? "-")
                + " | " + m.StoryLines();
        }

        /// <summary>"faction;x,z": a raider of that faction stands at x,z as its raid leaves and sprays the lure the game's way (RaiderLure.TryPaint,
        /// letter and all); the raider is then removed. A third part "kidnap" sprays it as a band turning to kidnap or steal (0.3.4 N1).
        /// -> LEAVES made|none | the lure | the letter.</summary>
        public static string Leaves(string args)
        {
            Map map = Find.CurrentMap;
            string[] a = args.Split(';');
            Faction f = Enemy(a[0]);
            if (f == null) return "REFUSED no hostile faction";
            IntVec3 c = CellOf(a[1]);
            Pawn p = PawnGenerator.GeneratePawn(new PawnGenerationRequest(f.RandomPawnKind() ?? PawnKindDefOf.Villager, f, PawnGenerationContext.NonPlayer, forceGenerateNewPawn: true));
            GenSpawn.Spawn(p, c, map);
            int before = RaiderLure.Painted;
            bool made = RaiderLure.TryPaint(p, !(a.Length > 2 && a[2].Trim() == "kidnap"));
            p.Destroy();
            Filth_Mark lure = RaiderLure.Standing(map, f).LastOrDefault();
            return "LEAVES " + (made ? "made" : "none") + " (painted " + (RaiderLure.Painted - before) + ") @" + (lure?.Position.ToString() ?? "-") + " | " + Read(lure) + " | LETTER " + RaiderLure.LastLetter.Replace("\n", " / ");
        }

        /// <summary>"x,z[;blood[;washed]]": read the lure there; with a value, set its blood now (and mark it washed lately with "washed").</summary>
        public static string Blood(string args)
        {
            string[] a = args.Split(';');
            Filth_Mark m = LureAt(a[0]);
            if (m == null) return "REFUSED no lure at " + a[0];
            if (a.Length > 1 && a[1].Trim() != "")
            {
                m.blood = float.Parse(a[1], CI);
                m.bloodTick = Find.TickManager.TicksGame;
                m.washedTick = a.Length > 2 && a[2].Trim() == "washed" ? Find.TickManager.TicksGame : -1;
            }
            return "BLOOD " + Read(m);
        }

        /// <summary>"Clear|Rain|RainyThunderstorm|...": the weather now, at once (no transition). -> WEATHER def rainRate harsh.</summary>
        public static string Weather(string args)
        {
            Map map = Find.CurrentMap;
            WeatherDef w = DefDatabase<WeatherDef>.GetNamedSilentFail(args.Trim());
            if (w == null) return "REFUSED no weather " + args + " (have " + string.Join(",", DefDatabase<WeatherDef>.AllDefs.Select(d => d.defName)) + ")";
            map.weatherManager.curWeather = w;
            map.weatherManager.lastWeather = w;
            map.weatherManager.curWeatherAge = 100000;
            // hold it: the weather decider would change it within hours
            typeof(WeatherDecider).GetField("curWeatherDuration", BindingFlags.Instance | BindingFlags.NonPublic)?.SetValue(map.weatherDecider, 50000000);
            return "WEATHER " + w.defName + " rainRate " + map.weatherManager.RainRate.ToString("0.00", CI) + " harsh " + RaiderLure.HarshRain(map);
        }

        private static readonly string[] HandTraits = { "Kind", "Psychopath", "Bloodlust", "Wimp" };

        /// <summary>"name;Kind|Psychopath|Bloodlust|Wimp|plain": strip those traits (and Nerves) and give the one named. -> HAND name traits.</summary>
        public static string Hand(string args)
        {
            string[] a = args.Split(';');
            Pawn p = Named(a[0]);
            if (p?.story?.traits == null) return "REFUSED no pawn " + a[0];
            foreach (Trait t in p.story.traits.allTraits.ToList())
            {
                if (HandTraits.Contains(t.def.defName) || t.def.defName == "Nerves") p.story.traits.RemoveTrait(t);
            }
            string want = a.Length > 1 ? a[1].Trim() : "plain";
            if (want != "plain") p.story.traits.GainTrait(new Trait(DefDatabase<TraitDef>.GetNamed(want)));
            RaiderLure.HandOf(p, out bool unmoved, out bool sensitive);
            return "HAND " + p.LabelShort + " " + string.Join(",", p.story.traits.allTraits.Select(t => t.def.defName)) + " unmoved " + unmoved + " sensitive " + sensitive;
        }

        /// <summary>"name": that pawn's blood-scrub memories. -> MOOD name n [stage offset label]...</summary>
        public static string Mood(string args)
        {
            Pawn p = Named(args);
            if (p?.needs?.mood == null) return "REFUSED no pawn " + args;
            ThoughtDef rec = DefDatabase<ThoughtDef>.GetNamedSilentFail("RM_Graffiti_Reclaimed");     // 0.3.2 (N1): read beside it
            var ms = p.needs.mood.thoughts.memories.Memories.Where(t => t.def == RMGraffitiDefOf.RM_Graffiti_ScrubbedBlood || t.def == rec).ToList();
            return "MOOD " + p.LabelShort + " " + ms.Count + string.Concat(ms.Select(t => " [stage " + t.CurStageIndex + " " + t.MoodOffset().ToString("0.#", CI) + " '" + t.LabelCap + "']"));
        }

        /// <summary>0.3.3 (F1) "name[;forget]": that pawn's graffiti memories (any def named RM_Graffiti_*); with "forget", drop them first.
        /// -> GMEM name n [def offset 'label']...</summary>
        public static string GMem(string args)
        {
            string[] a = args.Split(';');
            Pawn p = Named(a[0]);
            if (p?.needs?.mood == null) return "REFUSED no pawn " + args;
            var mem = p.needs.mood.thoughts.memories;
            if (a.Length > 1 && a[1].Trim() == "forget")
            {
                foreach (ThoughtDef d in mem.Memories.Select(t => t.def).Where(d => d.defName.StartsWith("RM_Graffiti_")).Distinct().ToList()) mem.RemoveMemoriesOfDef(d);
                return "GMEM " + p.LabelShort + " forgot";
            }
            var ms = mem.Memories.Where(t => t.def.defName.StartsWith("RM_Graffiti_")).ToList();
            return "GMEM " + p.LabelShort + " " + ms.Count + string.Concat(ms.Select(t => " [" + t.def.defName + " " + t.MoodOffset().ToString("0.#", CI) + " '" + t.LabelCap + "']"));
        }

        /// <summary>"x,z": the information card's rows of the marks on the wall there (the story the wall's pane held until 0.3.10).
        /// -> CARD n | story | story.</summary>
        public static string Card(string args)
        {
            IntVec3 c = CellOf(args);
            List<Filth_Mark> marks = WallInspectPatch.MarksOn(c.GetEdifice(Find.CurrentMap));
            if (marks == null) return "REFUSED no wall at " + c;
            return "CARD " + marks.Count + string.Concat(marks.Select(m => " | " + WallInspectPatch.CardStory(m)));
        }

        /// <summary>0.3.3 (F3) "x,z": the label and inspect text of the mark there. -> LABEL label | title | inspect.</summary>
        public static string Label(string args)
        {
            IntVec3 c = CellOf(args);
            Filth_Mark m = c.GetThingList(Find.CurrentMap).OfType<Filth_Mark>().FirstOrDefault();
            if (m == null) return "REFUSED no mark at " + c;
            return "LABEL " + m.Label + " | " + m.LabelCap + " | " + m.GetInspectString().Replace("\n", " / ");
        }

        /// <summary>"name": drop that pawn's blood-scrub memories (a clean start for the next check).</summary>
        public static string Forget(string args)
        {
            Pawn p = Named(args);
            if (p?.needs?.mood == null) return "REFUSED no pawn " + args;
            p.needs.mood.thoughts.memories.RemoveMemoriesOfDef(RMGraffitiDefOf.RM_Graffiti_ScrubbedBlood);
            ThoughtDef rec = DefDatabase<ThoughtDef>.GetNamedSilentFail("RM_Graffiti_Reclaimed");
            if (rec != null) p.needs.mood.thoughts.memories.RemoveMemoriesOfDef(rec);
            return "FORGET " + p.LabelShort;
        }

        /// <summary>"x,z": the player's scrub order on the lure there (the designation the scrub designator places). -> ORDER placed.</summary>
        public static string ScrubOrder(string args)
        {
            Filth_Mark m = LureAt(args);
            if (m == null) return "REFUSED no lure at " + args;
            Map map = m.Map;
            if (map.designationManager.DesignationOn(m, RMGraffitiDefOf.RM_ScrubGraffiti) == null)
                map.designationManager.AddDesignation(new Designation(m, RMGraffitiDefOf.RM_ScrubGraffiti));
            return "ORDER scrub on " + m.Position;
        }

        /// <summary>"name;x,z": that colonist takes the scrub job on the lure there now (the job the scrub order hands out), ordered.
        /// -> SCRUBJOB started|refused.</summary>
        public static string ScrubBy(string args)
        {
            string[] a = args.Split(';');
            Pawn p = Named(a[0]);
            Filth_Mark m = LureAt(a[1]);
            if (p == null || m == null) return "REFUSED pawn " + (p != null) + " lure " + (m != null);
            bool ok = p.jobs.TryTakeOrderedJob(JobMaker.MakeJob(RMGraffitiDefOf.RM_ScrubMark, m, m.Position), Verse.AI.JobTag.Misc);
            return "SCRUBJOB " + (ok ? "started" : "refused") + " " + p.LabelShort + " on " + m.Position;
        }

        /// <summary>"name;x,z": that colonist takes the game's own Clean job on the lure there (a right-click "clean" by the player).</summary>
        public static string CleanBy(string args)
        {
            string[] a = args.Split(';');
            Pawn p = Named(a[0]);
            Filth_Mark m = LureAt(a[1]);
            if (p == null || m == null) return "REFUSED pawn " + (p != null) + " lure " + (m != null);
            Verse.AI.Job job = JobMaker.MakeJob(JobDefOf.Clean);
            job.AddQueuedTarget(Verse.AI.TargetIndex.A, m);
            bool ok = p.jobs.TryTakeOrderedJob(job, Verse.AI.JobTag.Misc);
            return "CLEANJOB " + (ok ? "started" : "refused") + " " + p.LabelShort + " on " + m.Position;
        }

        /// <summary>"x,z": is there still a lure there? -> AT lure|none.</summary>
        public static string At(string args)
        {
            Filth_Mark m = LureAt(args);
            return "AT " + (m == null ? "none" : "lure " + Read(m));
        }

        /// <summary>"n[;base]": let the raid worker pick a band n times as the storyteller would (no band given), and count who it picks.
        /// "base" first forbids the lure pick (ProbePick -1) for a baseline. -> PICK faction=k ... | lure picks.</summary>
        public static string Pick(string args)
        {
            Map map = Find.CurrentMap;
            string[] a = args.Split(';');
            int n = int.Parse(a[0].Trim());
            int keep = RaiderLure.ProbePick;
            RaiderLure.ProbePick = a.Length > 1 && a[1].Trim() == "base" ? -1 : 0;
            MethodInfo resolve = AccessTools_Method(typeof(IncidentWorker_RaidEnemy), "TryResolveRaidFaction");
            var counts = new Dictionary<string, int>();
            int picks0 = RaiderLure.Picks;
            try
            {
                for (int i = 0; i < n; i++)
                {
                    var parms = new IncidentParms { target = map, points = 800f };
                    bool ok = (bool)resolve.Invoke(IncidentDefOf.RaidEnemy.Worker, new object[] { parms });
                    string k = ok ? parms.faction?.Name ?? "null" : "none";
                    counts[k] = counts.TryGetValue(k, out int c) ? c + 1 : 1;
                }
            }
            finally { RaiderLure.ProbePick = keep; }
            return "PICK " + string.Join(" ", counts.OrderByDescending(kv => kv.Value).Select(kv => kv.Key.Replace(' ', '_') + "=" + kv.Value)) + " | lure picks " + (RaiderLure.Picks - picks0) + " | " + RaiderLure.LastPick;
        }

        private static MethodInfo AccessTools_Method(System.Type t, string name)
        {
            return t.GetMethod(name, BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.Public);
        }

        /// <summary>0.3.2 (N3) "faction;n": n edge walk-in raids of that band resolved (nothing spawned), each as if on another day (the draw's
        /// seed shifted), and after each the breach decision of the same raid for its lure. -> DRAWRATE drawn k of n | breach agrees j of n | mean dist.</summary>
        public static string DrawRate(string args)
        {
            Map map = Find.CurrentMap;
            string[] a = args.Split(';');
            Faction f = Enemy(a[0]);
            if (f == null) return "REFUSED no hostile faction";
            int n = int.Parse(a[1]);
            List<Filth_Mark> all = RaiderLure.Standing(map, f);
            Filth_Mark lure = all.FirstOrDefault();
            if (lure == null) return "REFUSED no lure of " + f.Name;
            int drawn = 0, agree = 0, breachOwn = 0;
            var to = new Dictionary<Filth_Mark, int>();
            float sum = 0f;
            try
            {
                for (int i = 0; i < n; i++)
                {
                    RaiderLure.ProbeSeedShift = 1 + i * 7919;
                    IncidentParms parms = StorytellerUtility.DefaultParmsNow(IncidentCategoryDefOf.ThreatBig, map);
                    parms.faction = f;
                    parms.raidArrivalMode = PawnsArrivalModeDefOf.EdgeWalkIn;
                    parms.spawnCenter = IntVec3.Invalid;
                    int before = RaiderLure.Draws;
                    if (!PawnsArrivalModeDefOf.EdgeWalkIn.Worker.TryResolveRaidSpawnCenter(parms)) continue;
                    bool d = RaiderLure.Draws > before;
                    // 0.3.3 (F2): which lure drew it (the one stamped this tick), and does the same raid's breach follow that lure and no other?
                    Filth_Mark which = d ? RaiderLure.LastDrawnLure : null;
                    if (d) { drawn++; if (which != null) to[which] = to.TryGetValue(which, out int c) ? c + 1 : 1; }
                    if (all.All(m => RaiderLure.DrawsBreach(m, f, 900000 + i) == (m == which && which != null))) agree++;
                    // without the arrival's record (as after a load), the breach rolls once by its lord: at most one lure
                    if (all.Count(m => RaiderLure.Pick(map, f, 900000 + i) == m) <= 1) breachOwn++;
                    sum += (parms.spawnCenter - (which ?? lure).Position).LengthHorizontal;
                }
            }
            finally { RaiderLure.ProbeSeedShift = 0; }
            return "DRAWRATE " + f.Name + " lure @" + lure.Position.x + "," + lure.Position.z + " blood " + lure.BloodNow().ToString("0.00", CI) + " | drawn " + drawn + " of " + n
                + " | breach agrees " + agree + " of " + n + " | by lure " + string.Join(" ", to.Select(kv => kv.Key.Position.x + "," + kv.Key.Position.z + "=" + kv.Value))
                + " | lures " + all.Count + " bloods " + string.Join(" ", all.Select(m => m.BloodNow().ToString("0.00", CI))) + " | one breach lure " + breachOwn + " of " + n + " | mean dist " + (n > 0 ? (sum / n).ToString("0.#", CI) : "-");
        }

        /// <summary>0.3.2 (observation) "name[;faction]": that colonist dies where they stand (the body stays), for the letter's whose-blood
        /// line. 0.3.3 (F4): with a faction word, a raider of that band deals the blow (a generated pawn, not spawned); without, nobody does.
        /// -> KILLED name | by band | fallen to <band>: names (the letter's line for that band).</summary>
        public static string Kill(string args)
        {
            string[] a = args.Split(';');
            Pawn p = Named(a[0].Trim());
            if (p == null) return "REFUSED no pawn";
            Faction by = a.Length > 1 ? Enemy(a[1].Trim()) : null;
            Faction asked = a.Length > 2 ? Enemy(a[2].Trim()) : by;
            string name = p.LabelShort;
            if (by != null)
            {
                Pawn raider = PawnGenerator.GeneratePawn(by.RandomPawnKind(), by);
                p.Kill(new DamageInfo(DamageDefOf.Cut, 99f, instigator: raider));
            }
            else p.Kill(null);
            List<string> fallen = RaiderLure.FallenHere(Find.CurrentMap, asked);
            return "KILLED " + name + " dead " + p.Dead + " | by " + (by?.Name ?? "nobody") + " | fallen to " + (asked?.Name ?? "-") + ": " + string.Join(", ", fallen)
                + " | line: " + RM_GraffitiKernel.LureWhoseBlood(fallen);
        }

        /// <summary>0.3.4 (N1) "faction;x,z;kidnap|exit": a real lord of that band (an assault) with one raider at x,z turns to kidnapping
        /// (LordToil_KidnapCover) or to leaving (LordToil_ExitMap) through Lord.GotoToil, the game's own hook; the lure roll is forced.
        /// -> TURN made|none | the letter.</summary>
        public static string Turn(string args)
        {
            Map map = Find.CurrentMap;
            string[] a = args.Split(';');
            Faction f = Enemy(a[0]);
            if (f == null) return "REFUSED no hostile faction";
            IntVec3 c = CellOf(a[1]);
            Pawn p = PawnGenerator.GeneratePawn(new PawnGenerationRequest(f.RandomPawnKind() ?? PawnKindDefOf.Villager, f, PawnGenerationContext.NonPlayer, forceGenerateNewPawn: true));
            GenSpawn.Spawn(p, c, map);
            var lord = Verse.AI.Group.LordMaker.MakeNewLord(f, new LordJob_AssaultColony(f, canKidnap: true, canTimeoutOrFlee: true), map, new[] { p });
            int before = RaiderLure.Painted, force = RaiderLure.ProbeForce;
            string was = RaiderLure.LastLetter;
            RaiderLure.ProbeForce = 1;
            try
            {
                // the lord's own graph toils (its kidnap subgraph, its exit), as the game's transitions would reach them
                bool kidnap = a.Length > 2 && a[2].Trim() == "kidnap";
                Verse.AI.Group.LordToil to = kidnap ? lord.Graph.lordToils.FirstOrDefault(t => t is LordToil_KidnapCover)
                    : lord.Graph.lordToils.FirstOrDefault(t => t is Verse.AI.Group.LordToil_ExitMap);
                if (to == null) return "REFUSED the lord's graph has no " + (kidnap ? "kidnap" : "exit") + " toil";
                lord.GotoToil(to);
            }
            finally { RaiderLure.ProbeForce = force; }
            string toil = lord.CurLordToil?.GetType().Name;
            bool made = RaiderLure.Painted > before;
            Filth_Mark lure = made ? RaiderLure.Standing(map, f).LastOrDefault() : null;
            map.lordManager.RemoveLord(lord);
            p.Destroy();
            return "TURN " + (made ? "made" : "none") + " (" + toil + ") @" + (lure?.Position.ToString() ?? "-") + " | LETTER " + (made ? RaiderLure.LastLetter.Replace("\n", " / ") : "-");
        }

        /// <summary>0.3.4 (N4) "name;faction": a real, light wound on that colonist from a raider of that band (Pawn.TakeDamage).</summary>
        public static string Hurt(string args)
        {
            string[] a = args.Split(';');
            Pawn p = Named(a[0].Trim());
            Faction by = a.Length > 1 ? Enemy(a[1].Trim()) : null;
            if (p == null || by == null) return "REFUSED pawn or faction";
            Pawn raider = PawnGenerator.GeneratePawn(by.RandomPawnKind(), by);
            p.TakeDamage(new DamageInfo(DamageDefOf.Cut, 3f, instigator: raider));
            return "HURT " + p.LabelShort + " by " + by.Name + " at " + Find.TickManager.TicksGame + " | " + Hurts(" ");
        }

        /// <summary>0.3.4 (N4) "name;ticks": that colonist's whose-blood record dates from this many ticks earlier (a wound long ago,
        /// without waiting a game day on a colony the storyteller may wreck meanwhile). -> BACKDATED | records.</summary>
        public static string Backdate(string args)
        {
            string[] a = args.Split(';');
            Pawn p = Named(a[0].Trim());
            if (p == null || a.Length < 2) return "REFUSED pawn or ticks";
            var d = (System.Collections.Generic.Dictionary<int, (int faction, int tick)>)AccessTools.Field(typeof(RaiderLure), "lastHurtBy").GetValue(null);
            if (!d.TryGetValue(p.thingIDNumber, out var h)) return "REFUSED no record for " + p.LabelShort;
            d[p.thingIDNumber] = (h.faction, h.tick - int.Parse(a[1].Trim()));
            return "BACKDATED " + p.LabelShort + " | " + Hurts(" ");
        }

        /// <summary>0.3.4 (N4): the whose-blood records held now. -> HURTS n: id=faction@tick ...</summary>
        public static string Hurts(string args)
        {
            var d = (System.Collections.Generic.Dictionary<int, (int faction, int tick)>)AccessTools.Field(typeof(RaiderLure), "lastHurtBy").GetValue(null);
            return "HURTS " + d.Count + ": " + string.Join(" ", d.Select(kv => kv.Key + "=" + kv.Value.faction + "@" + kv.Value.tick));
        }

        /// <summary>0.3.3 (F4) "faction": whose bodies the letter of that band would name. -> FALLEN band: names | line.</summary>
        public static string Fallen(string args)
        {
            Faction f = Enemy(args.Trim());
            if (f == null) return "REFUSED no faction " + args;
            List<string> fallen = RaiderLure.FallenHere(Find.CurrentMap, f);
            return "FALLEN " + f.Name + ": " + string.Join(", ", fallen) + " | line: " + RM_GraffitiKernel.LureWhoseBlood(fallen);
        }

        /// <summary>"force|never|roll" for the daily call, the band pick and the paint-over grudge: "call=force;pick=roll;grudge=never".</summary>
        public static string Probe(string args)
        {
            foreach (string kv in args.Split(';'))
            {
                string[] p = kv.Split('=');
                if (p.Length != 2) continue;
                int v = p[1].Trim() == "force" ? 1 : (p[1].Trim() == "never" ? -1 : 0);
                switch (p[0].Trim())
                {
                    case "call": RaiderLure.ProbeCall = v; break;
                    case "pick": RaiderLure.ProbePick = v; break;
                    case "grudge": RaiderLure.ProbeGrudge = v; break;
                    case "draw": RaiderLure.ProbeDraw = v; break;
                }
            }
            return "PROBE call " + RaiderLure.ProbeCall + " pick " + RaiderLure.ProbePick + " grudge " + RaiderLure.ProbeGrudge + " draw " + RaiderLure.ProbeDraw;
        }

        /// <summary>"x,z;daysAgo": date the lure's last call (or its band's last raid here) back that many days.</summary>
        public static string Called(string args)
        {
            string[] a = args.Split(';');
            Filth_Mark m = LureAt(a[0]);
            if (m == null) return "REFUSED no lure at " + a[0];
            int ago = (int)(float.Parse(a[1], CI) * GenDate.TicksPerDay);
            m.calledTick = Find.TickManager.TicksGame - ago;
            m.placedTick = System.Math.Min(m.placedTick, m.calledTick);
            return "CALLED " + m.Position + " " + a[1] + " days ago";
        }

        /// <summary>Run the daily call now and list the raids queued. -> CALL calls k | queued: faction@tick...</summary>
        public static string CallNow(string args)
        {
            Map map = Find.CurrentMap;
            int c0 = RaiderLure.Calls;
            RaiderLure.DailyCall(map);
            return "CALL calls " + (RaiderLure.Calls - c0) + " | " + RaiderLure.LastCall + " | " + Queue(" ");
        }

        /// <summary>The raids in the storyteller's queue. "clear" empties it first... no: "clear" empties it after reading.</summary>
        public static string Queue(string args)
        {
            var list = new List<string>();
            foreach (object o in Find.Storyteller.incidentQueue)
            {
                if (o is QueuedIncident q && q.FiringIncident?.def == IncidentDefOf.RaidEnemy)
                    list.Add((q.FiringIncident.parms?.faction?.Name ?? "-").Replace(' ', '_') + "@" + q.FireTick);
            }
            if (args.Trim() == "clear") Find.Storyteller.incidentQueue.Clear();
            return "QUEUE " + list.Count + " " + string.Join(" ", list) + (args.Trim() == "clear" ? " (cleared)" : "");
        }

        /// <summary>Counters and last words of the lure's trade-off.</summary>
        public static string Counters(string args)
        {
            return "COUNT scrubs " + RaiderLure.Scrubs + " grudges " + RaiderLure.Grudges + " calls " + RaiderLure.Calls + " picks " + RaiderLure.Picks + " faded " + RaiderLure.Faded
                + " draws " + RaiderLure.Draws + " | scrub: " + RaiderLure.LastScrub + " | grudge: " + RaiderLure.LastGrudge;
        }

        /// <summary>"faction": what a 1000-point edge raid of that band is priced at here, after the game's and this mod's adjustments.</summary>
        public static string Points(string args)
        {
            Faction f = Enemy(args);
            if (f == null) return "REFUSED no faction";
            float pts = IncidentWorker_Raid.AdjustedRaidPoints(1000f, PawnsArrivalModeDefOf.EdgeWalkIn, RaidStrategyDefOf.ImmediateAttack, f, PawnGroupKindDefOf.Combat, Find.CurrentMap);
            return "POINTS " + f.Name + " " + pts.ToString("0.#", CI) + " grudge " + RaiderLure.GrudgeActive(Find.CurrentMap, f) + " pressure marks " + GameComponent_RaiderPressure.StandingCount(f);
        }

        /// <summary>"faction[;x,z]": that band's pawns on the map now, and their mean distance to x,z. -> HOSTILES n mean d.</summary>
        public static string Hostiles(string args)
        {
            string[] a = args.Split(';');
            Faction f = Enemy(a[0]);
            if (f == null) return "REFUSED no faction";
            var ps = Find.CurrentMap.mapPawns.AllPawnsSpawned.Where(p => p.Faction == f && !p.Dead).ToList();
            string d = "";
            if (a.Length > 1 && ps.Count > 0) { IntVec3 c = CellOf(a[1]); d = " mean dist " + ps.Average(p => (p.Position - c).LengthHorizontal).ToString("0.#", CI); }
            return "HOSTILES " + f.Name + " " + ps.Count + d;
        }

        /// <summary>0.3.1 (W1): a walk save that lives. Threats off kept through a save (a non-custom difficulty is rebuilt from its def on load,
        /// Storyteller.ExposeData, so Calm's numbers were lost: the custom difficulty keeps them), and "n" survival meals by the first colonist.
        /// -> WALKCALM difficulty threats big | meals placed.</summary>
        public static string WalkCalm(string args)
        {
            Storyteller st = Find.Storyteller;
            DifficultyDef custom = DefDatabase<DifficultyDef>.AllDefs.FirstOrDefault(d => d.isCustom);
            if (custom != null) st.difficultyDef = custom;
            Difficulty d = st.difficulty;
            d.threatScale = 0f; d.allowBigThreats = false; d.allowIntroThreats = false; d.allowViolentQuests = false;
            d.predatorsHuntHumanlikes = false;     // a timber wolf killed a walk colonist on the first try
            int n = int.TryParse((args ?? "").Trim(), out int k) ? k : 60;
            Map map = Find.CurrentMap;
            Pawn first = map.mapPawns.FreeColonistsSpawned.FirstOrDefault();
            int placed = 0;
            while (first != null && placed < n)
            {
                Thing meal = ThingMaker.MakeThing(ThingDefOf.MealSurvivalPack);
                meal.stackCount = System.Math.Min(10, n - placed);
                if (!GenPlace.TryPlaceThing(meal, first.Position, map, ThingPlaceMode.Near)) break;
                meal.SetForbidden(false, false);
                placed += meal.stackCount;
            }
            return "WALKCALM difficulty " + st.difficultyDef.defName + " threats " + d.threatScale + " big " + d.allowBigThreats + " predators " + d.predatorsHuntHumanlikes + " | meals " + placed;
        }

        /// <summary>The letters in the stack now, by label. -> LETTERS n: label | label ...</summary>
        public static string Letters(string args)
        {
            var ls = Find.LetterStack.LettersListForReading;
            return "LETTERS " + ls.Count + ": " + string.Join(" | ", ls.Select(l => l.Label.ToString()));
        }

        /// <summary>"faction": that faction's goodwill with the player. -> GOODWILL n.</summary>
        public static string Goodwill(string args)
        {
            Faction f = Enemy(args);
            return f == null ? "REFUSED no faction" : "GOODWILL " + f.Name + " " + f.GoodwillWith(Faction.OfPlayer) + " base " + f.BaseGoodwillWith(Faction.OfPlayer);
        }

        // ── 0.3.5 (review 034 F2, question 7) ──
        private static int awayLord = -1;

        private static Verse.AI.Group.Lord AwayLord()
        {
            foreach (Map map in Find.Maps)
                foreach (Verse.AI.Group.Lord l in map.lordManager.lords)
                    if (l.loadID == awayLord) return l;
            return null;
        }

        /// <summary>0.3.5 (F2) "faction;x,z[;exit]": a raider of a real assault lord stands at x,z (away from walls) as its band turns to kidnap
        /// (or to leave), with the lure roll forced. The lord is kept. -> AWAY made|none | owed n | pawn | toil.</summary>
        public static string TurnAway(string args)
        {
            Map map = Find.CurrentMap;
            string[] a = args.Split(';');
            Faction f = Enemy(a[0]);
            if (f == null) return "REFUSED no hostile faction";
            Pawn p = PawnGenerator.GeneratePawn(new PawnGenerationRequest(f.RandomPawnKind() ?? PawnKindDefOf.Villager, f, PawnGenerationContext.NonPlayer, forceGenerateNewPawn: true));
            GenSpawn.Spawn(p, CellOf(a[1]), map);
            var lord = Verse.AI.Group.LordMaker.MakeNewLord(f, new LordJob_AssaultColony(f, canKidnap: true, canTimeoutOrFlee: true), map, new[] { p });
            awayLord = lord.loadID;
            int before = RaiderLure.Painted, force = RaiderLure.ProbeForce;
            RaiderLure.ProbeForce = 1;
            try
            {
                bool exit = a.Length > 2 && a[2].Trim() == "exit";
                Verse.AI.Group.LordToil to = exit ? lord.Graph.lordToils.FirstOrDefault(t => t is Verse.AI.Group.LordToil_ExitMap) : lord.Graph.lordToils.FirstOrDefault(t => t is LordToil_KidnapCover);
                if (to == null) return "REFUSED no toil";
                lord.GotoToil(to);
            }
            finally { RaiderLure.ProbeForce = force; }
            return "AWAY " + (RaiderLure.Painted > before ? "made" : "none") + " | owed " + RaiderLure.OwedCount + " | pawn " + p.LabelShort + " @" + p.Position + " | toil " + lord.CurLordToil?.GetType().Name;
        }

        /// <summary>0.3.5 (F2) "x,z": the kept raider is moved to x,z (as if walking out past a wall) and the owed lures are tried once, as the
        /// game tries them every 250 ticks. "-" tries without moving. -> OWED made|none @cell | owed n | letter.</summary>
        public static string OwedWalk(string args)
        {
            Verse.AI.Group.Lord lord = AwayLord();
            if (lord == null) return "OWED no lord | owed " + RaiderLure.OwedCount;
            Pawn p = lord.ownedPawns.FirstOrDefault();
            if (p == null || !p.Spawned) return "OWED no pawn | owed " + RaiderLure.OwedCount;
            if (args.Trim() != "-")
            {
                p.Position = CellOf(args);
                p.Notify_Teleported();
                p.jobs.StartJob(JobMaker.MakeJob(JobDefOf.Wait, 5000), JobCondition.InterruptForced);
            }
            int before = RaiderLure.Painted;
            string was = RaiderLure.LastLetter;
            RaiderLure.TickOwed();
            bool made = RaiderLure.Painted > before;
            Filth_Mark lure = made ? RaiderLure.Standing(lord.Map, lord.faction).LastOrDefault() : null;
            return "OWED " + (made ? "made" : "none") + " @" + (lure?.Position.ToString() ?? "-") + " | owed " + RaiderLure.OwedCount + " | toil " + lord.CurLordToil?.GetType().Name
                + " | LETTER " + (made ? RaiderLure.LastLetter.Replace("\n", " / ") : "-");
        }

        /// <summary>0.3.5: the kept raider and its lord leave the map. -> AWAYEND.</summary>
        public static string AwayEnd(string args)
        {
            Verse.AI.Group.Lord lord = AwayLord();
            if (lord == null) return "AWAYEND none";
            foreach (Pawn p in lord.ownedPawns.ToList()) if (p.Spawned) p.Destroy();
            if (lord.Map != null && lord.Map.lordManager.lords.Contains(lord)) lord.Map.lordManager.RemoveLord(lord);
            return "AWAYEND | owed " + RaiderLure.OwedCount;
        }

        /// <summary>0.3.5 (question 7): what the lure's own calls brought. -> CALLS arrivals n | last draw.</summary>
        public static string Calls035(string args)
        {
            return "CALLS arrivals " + RaiderLure.CalledArrivals + " | calls " + RaiderLure.Calls + " | owed " + RaiderLure.OwedCount + " painted-owed " + RaiderLure.OwedPainted + " | last " + RaiderLure.LastDraw;
        }
    }
}
