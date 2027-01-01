using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Reflection;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;

namespace RimMandrake.Graffiti
{
    /// <summary>Test probes for run 2's bars (jawa/static_call; each takes one string and answers one line). They stage a scene with the
    /// game's own calls and read state back; what happens in between is the mod's doing. Never called by play.</summary>
    public static class RM_GraffitiV020Proof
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
            Map map = Find.CurrentMap;
            if (name == "" || name == "first") return map.mapPawns.FreeColonistsSpawned.OrderBy(p => p.thingIDNumber).FirstOrDefault();
            return map.mapPawns.AllPawnsSpawned.FirstOrDefault(p => p.LabelShort == name)
                ?? PawnsFinder.AllMapsWorldAndTemporary_AliveOrDead.FirstOrDefault(p => p.LabelShort == name);
        }

        private static Faction FactionNamed(string name)
        {
            name = (name ?? "").Trim();
            if (name == "enemy") return Find.FactionManager.AllFactions.FirstOrDefault(f => !f.IsPlayer && !f.Hidden && !f.defeated && f.def.humanlikeFaction && f.HostileTo(Faction.OfPlayer));
            if (name == "enemy2") return Find.FactionManager.AllFactions.Where(f => !f.IsPlayer && !f.Hidden && !f.defeated && f.def.humanlikeFaction && f.HostileTo(Faction.OfPlayer)).Skip(1).FirstOrDefault();
            if (name == "friend") return Find.FactionManager.AllFactions.FirstOrDefault(f => !f.IsPlayer && !f.Hidden && !f.defeated && f.def.humanlikeFaction && f.HasGoodwill && !f.HostileTo(Faction.OfPlayer));
            return Find.FactionManager.AllFactions.FirstOrDefault(f => f.Name == name);
        }

        private static Filth_Mark MarkAt(IntVec3 c, Map map)
        {
            return c.InBounds(map) ? c.GetThingList(map).OfType<Filth_Mark>().FirstOrDefault() : null;
        }

        /// <summary>"x,z,len[,stuff[,roof]]": clear a strip and build one wall row of len cells at (x..x+len-1, z); its paint cells are the
        /// row z-1. Stuff: Steel (default), BlocksGranite, WoodLog, BlocksMarble, BlocksSandstone. "roof" roofs the strip. -> WALL rect.</summary>
        public static string Wall(string args)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "REFUSED no current map";
            string[] a = args.Split(',');
            int x = int.Parse(a[0]), z = int.Parse(a[1]), len = int.Parse(a[2]);
            ThingDef stuff = a.Length > 3 && a[3].Trim() != "" ? DefDatabase<ThingDef>.GetNamed(a[3].Trim()) : ThingDefOf.Steel;
            bool roof = a.Length > 4 && a[4].Trim() == "roof";
            CellRect rect = new CellRect(x - 1, z - 4, len + 2, 6).ClipInsideMap(map);
            foreach (IntVec3 c in rect)
            {
                foreach (Thing t in c.GetThingList(map).ToList())
                {
                    if (t is Pawn p) { if (!p.IsColonist) p.Destroy(); continue; }
                    if (t.def.destroyable) t.Destroy();
                }
                map.terrainGrid.SetTerrain(c, TerrainDefOf.Concrete);
                map.roofGrid.SetRoof(c, roof ? RoofDefOf.RoofConstructed : null);
                map.areaManager.Home[c] = true;
            }
            for (int i = 0; i < len; i++)
            {
                Thing wall = ThingMaker.MakeThing(ThingDefOf.Wall, stuff);
                wall.SetFaction(Faction.OfPlayer);
                GenSpawn.Spawn(wall, new IntVec3(x + i, 0, z), map);
            }
            map.fogGrid.ClearAllFog();
            return "WALL " + rect.minX + "," + rect.minZ + "," + rect.Width + "," + rect.Height + " | paint row z " + (z - 1);
        }

        /// <summary>"x,z;n;any|DefName;plain|lum[;step]": the player's paint order on n cells from (x,z) going east every `step` cells (1),
        /// through the designator's own acceptance and designate calls. -> ORDERS accepted k of n | refusals.</summary>
        public static string Orders(string args)
        {
            Map map = Find.CurrentMap;
            string[] a = args.Split(';');
            IntVec3 c0 = CellOf(a[0]);
            int n = int.Parse(a[1]);
            ThingDef def = a[2].Trim() == "any" ? null : DefDatabase<ThingDef>.GetNamed(a[2].Trim());
            bool lum = a.Length > 3 && a[3].Trim() == "lum";
            int step = a.Length > 4 ? int.Parse(a[4]) : 1;
            Designator_PaintGraffitiMark des = lum ? new Designator_PaintLuminousMark() : new Designator_PaintGraffitiMark();
            typeof(Designator_PaintGraffitiMark).GetField("chosenMark", BindingFlags.Instance | BindingFlags.NonPublic).SetValue(des, def);
            int ok = 0;
            var refused = new List<string>();
            for (int i = 0; i < n; i++)
            {
                IntVec3 c = new IntVec3(c0.x + i * step, 0, c0.z);
                AcceptanceReport rep = des.CanDesignateCell(c);
                if (!rep.Accepted) { refused.Add(c.x + ":" + rep.Reason); continue; }
                des.DesignateSingleCell(c);
                ok++;
            }
            return "ORDERS accepted " + ok + " of " + n + " | visible " + des.Visible + (refused.Count > 0 ? " | refused " + string.Join(" / ", refused) : "");
        }

        /// <summary>"x,z,w,h[;name]": the player right-click-prioritises every paint order waiting in the rect on one colonist (named, or the first
        /// the work giver accepts), queued in order west to east; and says for each order who may take it and why not. -> WORK queued k | reasons.</summary>
        public static string Work(string args)
        {
            Map map = Find.CurrentMap;
            string[] a = args.Split(';');
            string[] q = a[0].Split(',');
            CellRect rect = new CellRect(int.Parse(q[0]), int.Parse(q[1]), int.Parse(q[2]), int.Parse(q[3]));
            WorkGiverDef wgDef = DefDatabase<WorkGiverDef>.GetNamed("RM_PaintGraffitiDesignated");
            var wg = (WorkGiver_Scanner)wgDef.Worker;
            Pawn only = a.Length > 1 ? Named(a[1]) : null;
            var rows = new List<string>();
            int queued = 0;
            Pawn worker = only;
            foreach (Designation d in map.designationManager.SpawnedDesignationsOfDef(RMGraffitiDefOf.RM_PaintGraffitiHere).Where(x => rect.Contains(x.target.Cell)).OrderBy(x => x.target.Cell.z).ThenBy(x => x.target.Cell.x).ToList())
            {
                IntVec3 c = d.target.Cell;
                string row = c.x + "," + c.z + ":";
                foreach (Pawn p in map.mapPawns.FreeColonistsSpawned)
                {
                    if (only != null && p != only) continue;
                    JobFailReason.Clear();
                    bool has = wg.HasJobOnCell(p, c, true);
                    row += p.LabelShort + "=" + (has ? "yes" : "no(" + (JobFailReason.HaveReason ? JobFailReason.Reason : "-") + ")") + " ";
                    if (has && worker == null) worker = p;
                }
                if (worker != null)
                {
                    Job job = wg.JobOnCell(worker, c, true);
                    if (job != null)
                    {
                        job.workGiverDef = wgDef;
                        job.playerForced = true;
                        if (worker.jobs.TryTakeOrderedJob(job, JobTag.Misc, requestQueueing: queued > 0)) queued++;
                    }
                }
                rows.Add(row.Trim());
            }
            return "WORK queued " + queued + " on " + (worker?.LabelShort ?? "-") + " | " + string.Join(" | ", rows);
        }

        /// <summary>"name;on|off|berserk|calm|sleep": draft or undraft this colonist as the player's R key does; or start/end a mental break;
        /// or put them to sleep on the spot. -> DRAFT state.</summary>
        public static string Draft(string args)
        {
            string[] a = args.Split(';');
            Pawn p = Named(a[0]);
            if (p == null) return "REFUSED no pawn";
            switch (a[1].Trim())
            {
                case "on": p.drafter.Drafted = true; break;
                case "off": p.drafter.Drafted = false; break;
                case "berserk": p.mindState.mentalStateHandler.TryStartMentalState(MentalStateDefOf.Wander_Sad, "test", true); break;
                case "calm": p.MentalState?.RecoverFromState(); break;
                case "sleep": p.jobs.StartJob(JobMaker.MakeJob(JobDefOf.LayDown, p.Position), JobCondition.InterruptForced); break;
            }
            return "DRAFT " + p.LabelShort + " drafted " + p.Drafted + " | mental " + (p.MentalStateDef?.defName ?? "-") + " | awake " + p.Awake() + " | job " + (p.CurJobDef?.defName ?? "-")
                + " | can answer " + JobGiver_AnswerMark.PainterCanAnswer(p);
        }

        /// <summary>"name;x,z": put this pawn on that cell (test casting). -> AT cell.</summary>
        public static string Place(string args)
        {
            string[] a = args.Split(';');
            Pawn p = Named(a[0]);
            if (p == null) return "REFUSED no pawn";
            p.Position = CellOf(a[1]);
            p.Notify_Teleported();
            return "AT " + p.Position;
        }

        /// <summary>"x,z,w,h": every mark whose floor cell is in the rect, west to east:
        /// x,z:def:width:look/pictures:lum:perm:craft:beauty:fade:maker:crossed, and how many orders still wait there.</summary>
        public static string Rect(string args)
        {
            Map map = Find.CurrentMap;
            string[] a = args.Split(',');
            CellRect rect = new CellRect(int.Parse(a[0]), int.Parse(a[1]), int.Parse(a[2]), int.Parse(a[3]));
            var rows = new List<string>();
            int overlaps = 0;
            List<Filth_Mark> marks = MapComponent_GraffitiSocial.For(map).marks.Where(m => m.Spawned && rect.Contains(m.Position)).OrderBy(m => m.Position.z).ThenBy(m => m.Position.x).ToList();
            foreach (Filth_Mark m in marks)
            {
                int pics = m.Graphic is Graphic_Random r ? r.SubGraphicsCount : 1;
                rows.Add(m.Position.x + "," + m.Position.z + ":" + m.def.defName.Replace("RM_Graffiti_", "") + ":w" + m.Width.ToString("0.##", CI) + ":look" + m.variant + "/" + pics
                    + ":lum" + (m.luminous ? 1 : 0) + ":perm" + (m.permanent ? 1 : 0) + ":" + (m.hasCraft ? m.CraftLabel : "nocraft") + ":b" + m.NetBeauty.ToString("0.#", CI)
                    + ":f" + m.Fade.ToString("0.##", CI) + ":" + (m.maker?.LabelShort ?? m.makerFaction?.Name ?? "-") + (m.defaced ? ":X" : ""));
                foreach (Filth_Mark o in marks)
                {
                    if (o != m && o.Position.z == m.Position.z && o.thingIDNumber > m.thingIDNumber
                        && RM_GraffitiKernel.WallMarksOverlap(o.Position.x - m.Position.x, o.Width / 2f, m.Width / 2f)) overlaps++;
                }
            }
            int waiting = map.designationManager.SpawnedDesignationsOfDef(RMGraffitiDefOf.RM_PaintGraffitiHere).Count(d => rect.Contains(d.target.Cell));
            return "RECT marks " + marks.Count + " | overlapping pairs " + overlaps + " | orders waiting " + waiting + " | " + string.Join(" ", rows);
        }

        /// <summary>"pawn;DefName;x,z[;lum][;n;step]": this hand paints this mark at that floor cell now (Filth_Mark.MakeMark, the brush's own call),
        /// n times going east every step cells. `pawn` may be a colonist's name, "first", or "faction:NAME|enemy" for a raider of that faction. -> PAINT k</summary>
        public static string Paint(string args)
        {
            Map map = Find.CurrentMap;
            string[] a = args.Split(';');
            Pawn hand = a[0].StartsWith("faction:") ? RaiderOf(FactionNamed(a[0].Substring(8))) : Named(a[0]);
            if (hand == null) return "REFUSED no such hand '" + a[0] + "'";
            ThingDef def = DefDatabase<ThingDef>.GetNamed(a[1].Trim());
            IntVec3 c0 = CellOf(a[2]);
            bool lum = a.Length > 3 && a[3].Trim() == "lum";
            int n = a.Length > 4 ? int.Parse(a[4]) : 1, step = a.Length > 5 ? int.Parse(a[5]) : 2;
            Faction about = a.Length > 6 ? FactionNamed(a[6]) : null;
            int made = 0;
            string last = "";
            for (int i = 0; i < n; i++)
            {
                Filth_Mark m = Filth_Mark.MakeMark(new IntVec3(c0.x + i * step, 0, c0.z), map, def, hand, null, about, luminous: lum);
                if (m != null) { made++; last = " | last lum " + m.luminous + " perm " + m.permanent + " look " + m.variant + " by " + (m.makerFaction?.Name ?? "-"); }
            }
            return "PAINT " + made + " of " + n + last;
        }

        private static readonly Dictionary<Faction, Pawn> raiders = new Dictionary<Faction, Pawn>();

        /// <summary>A raider of this faction to hold the can (generated, not spawned): the maker of a staged raider mark.</summary>
        private static Pawn RaiderOf(Faction f)
        {
            if (f == null) return null;
            if (raiders.TryGetValue(f, out Pawn p) && p != null && !p.Destroyed) return p;
            PawnKindDef kind = f.RandomPawnKind() ?? PawnKindDefOf.Villager;
            p = PawnGenerator.GeneratePawn(new PawnGenerationRequest(kind, f, PawnGenerationContext.NonPlayer, forceGenerateNewPawn: true));
            Find.WorldPawns.PassToWorld(p, RimWorld.Planet.PawnDiscardDecideMode.KeepForever);
            raiders[f] = p;
            return p;
        }

        /// <summary>"x,z;fade[;craft]": date the mark at that cell back so its weathering stands at `fade` (0 fresh .. 1 nearly gone), and
        /// optionally set its craft (0 awful .. 6 legendary). -> AGE def craft fade step beauty.</summary>
        public static string Age(string args)
        {
            Map map = Find.CurrentMap;
            string[] a = args.Split(';');
            Filth_Mark m = MarkAt(CellOf(a[0]), map);
            if (m == null) return "REFUSED no mark at " + a[0];
            float fade = float.Parse(a[1], CI);
            if (a.Length > 2) { m.craft = int.Parse(a[2]); m.hasCraft = true; }
            ModExtension_Graffiti ext = m.def.GetModExtension<ModExtension_Graffiti>();
            if (m.hasCraft && ext != null) m.craft = System.Math.Min(m.craft, RM_GraffitiKernel.CraftCeiling(ext.form));
            float life = RM_GraffitiKernel.WeatherDays(ext?.form ?? GraffitiForm.Scrawl, m.hasCraft ? m.craft : RM_GraffitiKernel.Normal, !map.roofGrid.Roofed(m.Position), m.thingIDNumber);
            float ageDays = fade <= 0f ? 0f : (0.6f + 0.4f * Mathf.Min(fade, 0.99f)) * life;
            m.placedTick = Find.TickManager.TicksGame - (int)(ageDays * GenDate.TicksPerDay);
            m.weatherStep = m.WeatherStepNow(out float f);
            map.mapDrawer.MapMeshDirty(m.Position, MapMeshFlagDefOf.Things);
            return "AGE " + m.def.defName.Replace("RM_Graffiti_", "") + " | craft " + m.CraftLabel + " | fade " + f.ToString("0.##", CI) + " | step " + m.weatherStep
                + " | perm " + m.permanent + " | beauty " + m.NetBeauty.ToString("0.#", CI) + " | stat " + m.GetStatValue(StatDefOf.Beauty).ToString("0.#", CI)
                + " | inspect " + m.GetInspectString().Replace("\n", " / ");
        }

        /// <summary>"a/b[/now]": a takes a grudge against b that calls for a confrontation (the mod's own AddGrudge); "now" makes it due at once.
        /// -> GRUDGE open B | painter can answer B.</summary>
        public static string Confront(string args)
        {
            string[] a = args.Split('/');
            Pawn p = Named(a[0]), against = Named(a[1]);
            if (p == null || against == null) return "REFUSED want a/b";
            MapComponent_GraffitiSocial comp = MapComponent_GraffitiSocial.For(p.Map);
            comp.AddGrudge(p, null, against, RM_Answer.Confront, null);
            RM_Grudge g = Grudges(comp).FirstOrDefault(x => x.pawn == p);
            if (g != null && a.Length > 2) g.notBefore = Find.TickManager.TicksGame;
            return "GRUDGE open " + (g != null) + " | answer " + (g?.answer.ToString() ?? "-") + " | painter can answer " + JobGiver_AnswerMark.PainterCanAnswer(against);
        }

        private static List<RM_Grudge> Grudges(MapComponent_GraffitiSocial comp)
        {
            return (List<RM_Grudge>)typeof(MapComponent_GraffitiSocial).GetField("grudges", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(comp);
        }

        /// <summary>"a/b": a's job now, whether the grudge is still open, when it is next due, whether b can answer, and what a's think node
        /// would hand out if asked this tick. -> GRUDGEREAD ...</summary>
        public static string GrudgeRead(string args)
        {
            string[] a = args.Split('/');
            Pawn p = Named(a[0]), against = Named(a[1]);
            MapComponent_GraffitiSocial comp = MapComponent_GraffitiSocial.For(p.Map);
            RM_Grudge g = Grudges(comp).FirstOrDefault(x => x.pawn == p);
            int now = Find.TickManager.TicksGame;
            return "GRUDGEREAD job " + (p.CurJobDef?.defName ?? "-") + " | open " + (g != null) + " | dueIn " + (g != null ? (g.notBefore - now).ToString() : "-")
                + " | painter drafted " + against.Drafted + " downed " + against.Downed + " mental " + against.InMentalState + " awake " + against.Awake()
                + " | can answer " + JobGiver_AnswerMark.PainterCanAnswer(against)
                + " | confront jobs started " + ConfrontStarts + " | trace " + string.Join(" // ", GraffitiSocial.TraceTail(3));
        }

        /// <summary>Counted by JobDriver_ConfrontPainter for bar 3: jobs that began, and those that ended within a few ticks without the row.</summary>
        public static int ConfrontStarts;

        /// <summary>"faction": how this faction stands with the colony: base goodwill, goodwill as the game reads it, the ceiling and its reason,
        /// what the memory holds. -> MEMORY ...</summary>
        public static string Memory(string args)
        {
            Faction f = FactionNamed(args);
            if (f == null) return "REFUSED no faction '" + args + "'";
            GameComponent_GraffitiMemory comp = GameComponent_GraffitiMemory.Get;
            if (comp == null) return "REFUSED no GameComponent_GraffitiMemory";
            comp.Refresh();
            RM_InsultMemory mem = comp.Of(f);
            int now = Find.TickManager.TicksGame;
            return "MEMORY faction " + f.Name + " | base " + Faction.OfPlayer.BaseGoodwillWith(f) + " | goodwill " + Faction.OfPlayer.GoodwillWith(f)
                + " | max " + Find.GoodwillSituationManager.GetMaxGoodwill(f) + " | drop " + comp.DropFor(f) + " | remembered " + (mem != null)
                + " | goneFor " + (mem == null || mem.goneSince < 0 ? "-" : (now - mem.goneSince).ToString()) + " | standing insults " + GameComponent_GraffitiMemory.StandingInsults(f).Count
                + " | reasons " + Find.GoodwillSituationManager.GetExplanation(f).Replace("\n", "; ")
                + " | letters " + comp.lettersSent + " eases " + comp.easesSent + " remarks " + comp.remarks + " | kind " + f.PlayerRelationKind;
        }

        /// <summary>"faction;base": set the faction's base goodwill (test casting). -> MEMORY line.</summary>
        public static string Goodwill(string args)
        {
            string[] a = args.Split(';');
            Faction f = FactionNamed(a[0]);
            int want = int.Parse(a[1]);
            f.TryAffectGoodwillWith(Faction.OfPlayer, want - f.BaseGoodwillWith(Faction.OfPlayer), canSendMessage: false, canSendHostilityLetter: false);
            return Memory(a[0]);
        }

        private static readonly List<Pawn> visitors = new List<Pawn>();

        /// <summary>"faction;x,z": a visitor of this faction walks onto that cell (spawned there, standing). What they read is theirs.
        /// "leave" as faction: every staged visitor leaves the map. -> VISITOR name.</summary>
        public static string Visitor(string args)
        {
            Map map = Find.CurrentMap;
            string[] a = args.Split(';');
            if (a[0].Trim() == "leave")
            {
                int n = 0;
                foreach (Pawn v in visitors) if (v.Spawned) { v.DeSpawn(); n++; }
                visitors.Clear();
                return "VISITOR left " + n;
            }
            Faction f = FactionNamed(a[0]);
            if (f == null) return "REFUSED no faction '" + a[0] + "'";
            PawnKindDef kind = f.RandomPawnKind() ?? PawnKindDefOf.Villager;
            Pawn p = PawnGenerator.GeneratePawn(new PawnGenerationRequest(kind, f, PawnGenerationContext.NonPlayer, forceGenerateNewPawn: true));
            GenSpawn.Spawn(p, CellOf(a[1]), map);
            p.jobs.StartJob(JobMaker.MakeJob(JobDefOf.Wait, 20000), JobCondition.InterruptForced);
            visitors.Add(p);
            return "VISITOR " + p.LabelShort + " of " + f.Name + " at " + p.Position + " | hostile " + f.HostileTo(Faction.OfPlayer);
        }

        /// <summary>"x,z;cross|scrub": cross the mark at that cell out (a colonist's brush through it) or take it off the wall. -> MARK ...</summary>
        public static string Answer(string args)
        {
            Map map = Find.CurrentMap;
            string[] a = args.Split(';');
            Filth_Mark m = MarkAt(CellOf(a[0]), map);
            if (m == null) return "REFUSED no mark at " + a[0];
            if (a[1].Trim() == "cross") { m.CrossOut(Named("first")); return "MARK crossed out | still on wall " + m.Spawned; }
            m.Destroy();
            return "MARK scrubbed | on wall " + m.Spawned;
        }

        /// <summary>"faction;n[;drop]": where n raids of this faction would arrive on this map, asked of the arrival worker a real raid uses
        /// (edge walk-in, or edge drop pods), with no raid spawned. -> ARRIVE lure x,z | centers x,z(dist) ... | mean dist | draws.</summary>
        public static string Arrive(string args)
        {
            Map map = Find.CurrentMap;
            string[] a = args.Split(';');
            Faction f = FactionNamed(a[0]);
            if (f == null) return "REFUSED no faction '" + a[0] + "'";
            int n = int.Parse(a[1]);
            // "drop", or any arrival mode's defName (fix pass B-F4: EdgeWalkInGroups, EdgeDropGroups, RandomDrop, CenterDrop ...)
            string ms = a.Length > 2 ? a[2].Trim() : "";
            PawnsArrivalModeDef mode = ms == "drop" ? PawnsArrivalModeDefOf.EdgeDrop : ms != "" ? DefDatabase<PawnsArrivalModeDef>.GetNamed(ms) : PawnsArrivalModeDefOf.EdgeWalkIn;
            Filth_Mark lure = RaiderLure.Standing(map, f).FirstOrDefault();
            IntVec3 refCell = lure != null ? lure.Position : RefCell;
            var rows = new List<string>();
            float sum = 0f;
            int before = RaiderLure.Draws, ok = 0;
            for (int i = 0; i < n; i++)
            {
                IncidentParms parms = StorytellerUtility.DefaultParmsNow(IncidentCategoryDefOf.ThreatBig, map);
                parms.faction = f;
                parms.raidArrivalMode = mode;
                parms.spawnCenter = IntVec3.Invalid;
                if (!mode.Worker.TryResolveRaidSpawnCenter(parms)) { rows.Add("none"); continue; }
                if (!parms.spawnCenter.IsValid) { rows.Add("nocentre:" + parms.raidArrivalMode.defName); continue; }
                float d = (parms.spawnCenter - refCell).LengthHorizontal;
                sum += d; ok++;
                rows.Add(parms.spawnCenter.x + "," + parms.spawnCenter.z + "(" + d.ToString("0", CI) + ")" + (parms.raidArrivalMode != mode ? ">" + parms.raidArrivalMode.defName : ""));
            }
            return "ARRIVE faction " + f.Name + " | lure " + (lure != null ? lure.Position.x + "," + lure.Position.z + (lure.defaced ? " crossed" : "") : "none")
                + " | measured from " + refCell.x + "," + refCell.z + " | mean dist " + (ok > 0 ? (sum / ok).ToString("0.#", CI) : "-") + " | drawn " + (RaiderLure.Draws - before) + " of " + n
                + " | " + string.Join(" ", rows) + " | last " + RaiderLure.LastDraw;
        }

        /// <summary>0.3.7 (review 036 R5): Arrive, read quietly: the real arrival decision's place, with no message to the player, no call
        /// consumed and no decision kept. For walk staging.</summary>
        public static string ArriveQuiet(string args)
        {
            RaiderLure.ProbeQuiet = true;
            try { return Arrive(args); }
            finally { RaiderLure.ProbeQuiet = false; }
        }

        /// <summary>Where Arrive measures from when no lure stands (so a with-lure and a without-lure run compare): set by "x,z".</summary>
        public static IntVec3 RefCell;
        public static string Ref(string args) { RefCell = CellOf(args); return "REF " + RefCell; }

        /// <summary>"faction[;points]": a real raid of this faction, through the storyteller's own raid incident, edge walk-in, attacking at once.
        /// -> RAID fired B | where its pawns stand | dist to the lure.</summary>
        public static string Raid(string args)
        {
            Map map = Find.CurrentMap;
            string[] a = args.Split(';');
            Faction f = FactionNamed(a[0]);
            if (f == null) return "REFUSED no faction";
            Filth_Mark lure = RaiderLure.Standing(map, f).FirstOrDefault();
            IncidentParms parms = StorytellerUtility.DefaultParmsNow(IncidentCategoryDefOf.ThreatBig, map);
            parms.faction = f;
            parms.forced = true;
            parms.points = a.Length > 1 ? float.Parse(a[1], CI) : 300f;
            parms.raidArrivalMode = PawnsArrivalModeDefOf.EdgeWalkIn;
            parms.raidStrategy = RaidStrategyDefOf.ImmediateAttack;
            var before = new HashSet<Pawn>(map.mapPawns.AllPawnsSpawned);
            bool fired = IncidentDefOf.RaidEnemy.Worker.TryExecute(parms);
            List<Pawn> came = map.mapPawns.AllPawnsSpawned.Where(p => !before.Contains(p) && p.Faction == f).ToList();
            IntVec3 refCell = lure != null ? lure.Position : RefCell;
            float mean = came.Count > 0 ? came.Average(p => (p.Position - refCell).LengthHorizontal) : -1f;
            return "RAID fired " + fired + " | faction " + f.Name + " | pawns " + came.Count + " | spawnCenter " + parms.spawnCenter + " | mean dist to "
                + (lure != null ? "lure " : "ref ") + refCell.x + "," + refCell.z + " " + mean.ToString("0.#", CI) + " | last " + RaiderLure.LastDraw;
        }

        /// <summary>"x,z;n[;deepfire]": n luminous pigment on that cell (this mod's paint, or the Luminous Pigment mod's deepfire). -> PIGMENT def n.</summary>
        public static string Pigment(string args)
        {
            Map map = Find.CurrentMap;
            string[] a = args.Split(';');
            ThingDef def = DefDatabase<ThingDef>.GetNamedSilentFail(a.Length > 2 && a[2].Trim() == "deepfire" ? "RM_Deepfire" : "RM_Graffiti_LuminousPaint");
            if (def == null) return "REFUSED that pigment's def is not loaded";
            Thing t = ThingMaker.MakeThing(def);
            t.stackCount = int.Parse(a[1]);
            GenPlace.TryPlaceThing(t, CellOf(a[0]), map, ThingPlaceMode.Near);
            return "PIGMENT " + def.defName + " " + t.stackCount + " at " + t.Position + " | pigments known " + string.Join(",", Luminous.Pigments.Select(d => d.defName))
                + " | on map " + Luminous.Pigments.Sum(d => map.listerThings.ThingsOfDef(d).Sum(x => x.stackCount));
        }

        /// <summary>-> LUM marks luminous n | drawn last frame n | frames drawn n | glints and glow per mark | pigment on map | sky glow.</summary>
        public static string Lum(string args)
        {
            Map map = Find.CurrentMap;
            if (!string.IsNullOrWhiteSpace(args)) map.skyManager.ForceSetCurSkyGlow(float.Parse(args, CI));
            List<Filth_Mark> lum = MapComponent_GraffitiSocial.For(map).marks.Where(m => m.luminous).ToList();
            return "LUM marks " + lum.Count + " | counted luminous " + lum.Count(m => m.Luminous) + " | drawn last frame " + LuminousDraw.LastDrawn + " | frames " + LuminousDraw.FramesDrawn
                + " | " + string.Join(" ", lum.Take(8).Select(m => m.Position.x + "," + m.Position.z + ":g" + (m.glints?.Count ?? -1) + ":v" + (m.glowVerts?.Count ?? -1) + ":mesh" + (m.glowMesh != null ? 1 : 0)))
                + " | pigment on map " + Luminous.Pigments.Sum(d => map.listerThings.ThingsOfDef(d).Sum(x => x.stackCount)) + " | skyGlow " + map.skyManager.CurSkyGlow.ToString("0.##", CI);
        }

        /// <summary>The four new switches, the push and the pace as they stand; "field=value;field=value" sets them first (push accepts NaN),
        /// then every map's marks are reprinted as closing the settings window does. -> SETTINGS ...</summary>
        public static string Settings(string args)
        {
            foreach (string kv in (args ?? "").Split(';'))
            {
                string[] p = kv.Split('=');
                if (p.Length != 2) continue;
                FieldInfo fi = typeof(RM_GraffitiSettings).GetField(p[0].Trim(), BindingFlags.Public | BindingFlags.Static);
                if (fi == null) return "REFUSED no setting " + p[0];
                if (fi.FieldType == typeof(bool)) fi.SetValue(null, p[1].Trim().ToLowerInvariant() == "true");
                else if (fi.FieldType == typeof(int)) fi.SetValue(null, int.Parse(p[1].Trim(), CI));
                else if (fi.FieldType == typeof(float)) fi.SetValue(null, float.Parse(p[1].Trim(), CI));
            }
            if (!string.IsNullOrWhiteSpace(args) && Current.ProgramState == ProgramState.Playing)
            {
                RM_GraffitiDream.RedrawAllMarks();
                Find.GoodwillSituationManager?.RecalculateAll(false);
            }
            return "SETTINGS memory " + RM_GraffitiSettings.factionMemoryEnabled + " | lures " + RM_GraffitiSettings.raiderLuresEnabled + " | luminous " + RM_GraffitiSettings.luminousEnabled
                + " | secondLooks " + RM_GraffitiSettings.secondLooksEnabled + " | push " + RM_GraffitiSettings.raiderPressurePush.ToString(CI) + " | pace " + RM_GraffitiSettings.paintIntervalTicks
                + " | mode " + RM_GraffitiSettings.raiderPressureMode;
        }

        /// <summary>"force|never|roll": the next leaving raid's lure roll (RaiderLure.ProbeForce). -> LUREROLL state | painted so far.</summary>
        public static string LureRoll(string args)
        {
            RaiderLure.ProbeForce = args.Trim() == "force" ? 1 : args.Trim() == "never" ? -1 : 0;
            return "LUREROLL " + RaiderLure.ProbeForce + " | lures painted " + RaiderLure.Painted + " | draws " + RaiderLure.Draws;
        }
    }
}
