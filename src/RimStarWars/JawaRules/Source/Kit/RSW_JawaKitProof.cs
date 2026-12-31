using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;

namespace RimMandrake.StarWars.JawaRules
{
    /// <summary>The test floor of the kit, called from outside through the bridge. Nothing in play calls it.</summary>
    public static class JawaKitProof
    {
        private static readonly Dictionary<string, Pawn> cast = new Dictionary<string, Pawn>();

        /// <summary>A new or a loaded game begins: the cast of the last one is let go, never destroyed. A map is known by its number, so a pawn of a dead
        /// map seems to stand on the new one, and to destroy him puts him among the dead of the new world, where his ids are taken.</summary>
        public static void NewGame() { cast.Clear(); last = null; }

        public static string Where()
        {
            Map m = Find.CurrentMap;
            return m == null ? "no map" : m.Size.x + " " + m.Size.z;
        }

        /// <summary>A clean floor: only the rect that the test names is emptied.</summary>
        public static string Ground(int x, int z, int w, int h, string terrain)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "no map";
            Find.TickManager.Pause();
            TerrainDef t = DefDatabase<TerrainDef>.GetNamedSilentFail(terrain) ?? TerrainDefOf.Sand;
            MapComponent dug = map.components.Find(m => m.GetType().Name == "RM_MapComponent_Excavation");
            int raised = 0, hollow = 0;
            foreach (IntVec3 c in new CellRect(x, z, w, h).ClipInsideMap(map))
            {
                if (dug != null) Level(dug, map, c, ref raised);
                foreach (Thing th in c.GetThingList(map).ToList()) if (!th.Destroyed && th.Spawned) { if (th.def.destroyable) th.Destroy(); else th.DeSpawn(); }      // a geyser cannot be destroyed
                if (map.roofGrid.Roofed(c)) map.roofGrid.SetRoof(c, null);
                map.terrainGrid.SetTerrain(c, t);
                if (c.Fogged(map)) map.fogGrid.Unfog(c);
                map.zoneManager.ZoneAt(c)?.RemoveCell(c);       // a stockpile of an earlier scene would draw the load to it
            }
            foreach (string k in cast.Where(e => e.Value == null || e.Value.Destroyed).Select(e => e.Key).ToList()) cast.Remove(k);
            if (dug != null) foreach (IntVec3 c in new CellRect(x, z, w, h).ClipInsideMap(map)) hollow += (int)HarmonyLib.AccessTools.Method(dug.GetType(), "HollowDepthAt").Invoke(dug, new object[] { c });
            if (dug != null) ForgetPond(dug, new CellRect(x, z, w, h));
            return "ground " + t.defName + ", raised " + raised + " squares, still hollow " + hollow;
        }

        /// <summary>A pond keeps a list of its squares and digs its bed again from it at the next load: a stage that stood level sinks in the walk save.</summary>
        private static void ForgetPond(MapComponent dug, CellRect rect)
        {
            object stock = HarmonyLib.AccessTools.Property(dug.GetType(), "Stock")?.GetValue(dug);
            if (!(stock != null && HarmonyLib.AccessTools.Field(stock.GetType(), "bodies")?.GetValue(stock) is System.Collections.IList bodies)) return;
            for (int i = bodies.Count - 1; i >= 0; i--)
            {
                object b = bodies[i]; int left = 0;
                foreach (string f in new[] { "cells", "receded" })
                    if (HarmonyLib.AccessTools.Field(b.GetType(), f)?.GetValue(b) is List<IntVec3> l) { l.RemoveAll(rect.Contains); left += l.Count; }
                if (left == 0) bodies.RemoveAt(i);
            }
        }

        /// <summary>FlowWorks may have dug this square or keep a dry pond's bed here: a stage stands on level ground.</summary>
        private static void Level(MapComponent dug, Map map, IntVec3 c, ref int raised)
        {
            Type t = dug.GetType();
            object[] at = { c };
            if ((int)HarmonyLib.AccessTools.Method(t, "HollowDepthAt").Invoke(dug, at) == 0) return;
            raised++;
            for (int n = 0; n < 60 && (int)HarmonyLib.AccessTools.Method(t, "ExcavatedDepthAt").Invoke(dug, at) > 0; n++) HarmonyLib.AccessTools.Method(t, "FillIn").Invoke(dug, at);
            int i = map.cellIndices.CellToIndex(c);
            foreach (string f in new[] { "bedGrid", "bedRecord" }) if (HarmonyLib.AccessTools.Field(t, f)?.GetValue(dug) is byte[] g && i < g.Length) g[i] = 0;
            HarmonyLib.AccessTools.Method(t, "BumpClimbGeneration", Type.EmptyTypes)?.Invoke(dug, null);
        }

        // ------------------------------------------------------------------ the checks of 1.3.2 (review 001)
        /// <summary>The game's own implant of a xenogerm with one gene.</summary>
        public static string Xeno(string key, string gene)
        {
            Pawn p = cast[key];
            var g = (Xenogerm)ThingMaker.MakeThing(ThingDefOf.Xenogerm);
            var set = new GeneSet(); set.AddGene(DefDatabase<GeneDef>.GetNamed(gene));
            HarmonyLib.AccessTools.Field(typeof(GeneSetHolderBase), "geneSet").SetValue(g, set);
            g.xenotypeName = "test"; g.iconDef = DefDatabase<XenotypeIconDef>.AllDefs.First();
            GeneUtility.ImplantXenogermItem(p, g);
            return "xenotype now " + p.genes.Xenotype.defName + " / " + p.genes.xenotypeName + ", inborn " + p.genes.Endogenes.Count + " | " + JawaKit.Describe(p);
        }

        /// <summary>What the game's own clothing logic does: the gain of a new robe, and what he takes off when his policy allows nothing.</summary>
        public static string Clothes(string key)
        {
            Pawn p = cast[key];
            var fresh = (Apparel)ThingMaker.MakeThing(JawaKitDefOf.RSW_JawaRobe, ThingDefOf.Cloth);
            Apparel worn = p.apparel.WornApparel.First(a => a.def == JawaKitDefOf.RSW_JawaRobe);
            string forced = " forced " + p.outfits.forcedHandler.IsForced(worn);
            worn.HitPoints = worn.MaxHitPoints / 4;
            float gain = JobGiver_OptimizeApparel.ApparelScoreGain(p, fresh, p.apparel.WornApparel.Select(a => JobGiver_OptimizeApparel.ApparelScoreRaw(p, a)).ToList());
            ApparelPolicy was = p.outfits.CurrentApparelPolicy, none = Current.Game.outfitDatabase.MakeNewOutfit();
            none.filter.SetDisallowAll();
            p.outfits.CurrentApparelPolicy = none;
            p.mindState.nextApparelOptimizeTick = -1;
            var job = (Job)HarmonyLib.AccessTools.Method(typeof(JobGiver_OptimizeApparel), "TryGiveJob").Invoke(new JobGiver_OptimizeApparel(), new object[] { p });
            p.outfits.CurrentApparelPolicy = was;
            Current.Game.outfitDatabase.TryDelete(none);
            return key + forced + " | gain of a new robe over a worn one " + gain.ToString("0.00") + " | under a policy that allows nothing he takes off: " + (job?.targetA.Thing?.def.defName ?? "nothing");
        }

        /// <summary>He dyes his own robe: r, g, b from 0 to 100.</summary>
        public static string Dye(string key, int r, int g, int b)
        {
            Pawn p = cast[key];
            CompColorable c = p.apparel.WornApparel.First(a => a.def == JawaKitDefOf.RSW_JawaRobe).TryGetComp<CompColorable>();
            string was = JawaKit.LookOf(p)[JawaSlot.Cloth].defName;
            c.DesiredColor = new Color(r / 100f, g / 100f, b / 100f); c.Recolor();
            return key + " " + was + " -> " + JawaKit.LookOf(p)[JawaSlot.Cloth].defName;
        }

        /// <summary>He hunts a downed animal of this kind a few squares away.</summary>
        public static string Hunt(string key, string kind)
        {
            Pawn p = cast[key];
            Pawn prey = PawnGenerator.GeneratePawn(DefDatabase<PawnKindDef>.GetNamed(kind));
            GenSpawn.Spawn(prey, p.Position + new IntVec3(4, 0, 0), p.Map);
            prey.health.AddHediff(HediffDefOf.Anesthetic);
            p.Map.designationManager.AddDesignation(new Designation(prey, DesignationDefOf.Hunt));
            if (p.Drafted) p.drafter.Drafted = false;
            last = prey;
            return key + " hunts " + p.jobs.TryTakeOrderedJob(JobMaker.MakeJob(JobDefOf.Hunt, prey), JobTag.Misc) + " " + prey.def.label + " of " + (prey.BodySize * 60f).ToString("0") + " kg, limit " + RSW_Loads.Limit(p).ToString("0.0");
        }

        /// <summary>Makes some of a kind for another people, takes them all in, and says whose cloth and hood is not what it was. Call twice.</summary>
        private static readonly Dictionary<Pawn, string> met = new Dictionary<Pawn, string>();
        public static string Recruits(string kind, int n, int x, int z)
        {
            string Two(Pawn p) => JawaKit.LookOf(p)[JawaSlot.Cloth].defName.Substring(13) + "+" + JawaKit.LookOf(p)[JawaSlot.Hood].defName.Substring(12);
            if (n > 0)
            {
                met.Clear();
                Faction f = Find.FactionManager.AllFactions.First(o => o.def.humanlikeFaction && !o.IsPlayer && !o.Hidden);
                for (int i = 0; i < n; i++)
                {
                    Pawn p = PawnGenerator.GeneratePawn(new PawnGenerationRequest(DefDatabase<PawnKindDef>.GetNamed(kind), f));
                    GenSpawn.Spawn(p, new IntVec3(x + 2 * i, 0, z), Find.CurrentMap);
                    if (JawaKit.IsJawa(p)) met[p] = Two(p);
                    RecruitUtility.Recruit(p, Faction.OfPlayer);
                }
            }
            var clan = PawnsFinder.AllMaps_FreeColonists.Where(JawaKit.IsJawa).ToList();
            return met.Count + " met: " + string.Join(", ", met.Select(e => e.Value + (Two(e.Key) == e.Value ? "" : " CHANGED to " + Two(e.Key)))) + " | twins in the clan " + (clan.Count - clan.Select(Two).Distinct().Count()) + " of " + clan.Count;
        }

        /// <summary>One person. what: jawa, child, human. parts: part def names with commas, or "-". gear: garments and weapons with commas, or "-"
        /// ("norobe" and "nohood" take those off). wounds: RightEye=scar,LeftEye=missing, or "-".</summary>
        public static string Person(string key, int x, int z, string what, string name, string parts, string gear, string wounds)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "no map";
            bool jawa = what != "human", child = what == "child";
            var req = new PawnGenerationRequest(PawnKindDefOf.Colonist, Faction.OfPlayer, PawnGenerationContext.NonPlayer, forceGenerateNewPawn: true,
                canGeneratePawnRelations: false, fixedBiologicalAge: child ? 8f : 30f,
                forcedXenotype: jawa ? DefDatabase<XenotypeDef>.GetNamed(JawaRulesMod.JawaXenotype) : XenotypeDefOf.Baseliner,
                developmentalStages: child ? DevelopmentalStage.Child : DevelopmentalStage.Adult);
            Pawn p = PawnGenerator.GeneratePawn(req);
            // a scene must not hang on a dice roll: a grown person of the test floor can shoot, haul and craft
            const WorkTags needed = WorkTags.Violent | WorkTags.Hauling | WorkTags.Crafting | WorkTags.ManualDumb | WorkTags.ManualSkilled | WorkTags.AllWork;
            for (int i = 0; i < 80 && !child && (p.CombinedDisabledWorkTags & needed) != 0; i++) { JawaKit.Forget(p); p = PawnGenerator.GeneratePawn(req); }
            var note = new StringBuilder();
            if (!child && (p.CombinedDisabledWorkTags & needed) != 0) note.Append(" CANNOT_" + p.CombinedDisabledWorkTags);
            if (jawa && !(JawaKit.Wears(p, JawaGear.Robe) && JawaKit.Wears(p, JawaGear.Hood))) note.Append(" BORN_BARE");
            if (!jawa)   // the yardstick: the game's middle man, without hair that adds to his height
            {
                p.gender = Gender.Male; p.story.bodyType = BodyTypeDefOf.Male; p.story.hairDef = HairDefOf.Bald;
                if (p.style != null) p.style.beardDef = BeardDefOf.NoBeard;
            }
            p.apparel.DestroyAll(); p.equipment.DestroyAllEquipment(); p.inventory.DestroyAll();
            JawaKit.Dress(p);
            if (name != "-") p.Name = new NameTriple(name, name, "Trial");
            JawaKit.Forget(p);
            GenSpawn.Spawn(p, new IntVec3(x, 0, z), map);
            cast[key] = p;
            if (jawa && parts != "-") JawaKit.Set(p, parts.Replace(',', ' '));
            foreach (string g in Split(gear))
            {
                if (g == "norobe" || g == "nohood")
                {
                    foreach (Apparel a in p.apparel.WornApparel.Where(a => JawaKit.KindOf(a.def) == (g == "norobe" ? JawaGear.Robe : JawaGear.Hood)).ToList()) { p.apparel.Remove(a); a.Destroy(); }
                    continue;
                }
                ThingDef d = DefDatabase<ThingDef>.GetNamedSilentFail(g);
                if (d == null) { note.Append(" NO_DEF:").Append(g); continue; }
                Thing t = ThingMaker.MakeThing(d, d.MadeFromStuff ? GenStuff.DefaultStuffFor(d) : null);
                if (t is Apparel no && !EquipmentUtility.CanEquip(no, p, out string why, false)) { note.Append(" REFUSED:").Append(g).Append(" (").Append(why).Append(")"); continue; }
                if (t is Apparel ap) p.apparel.Wear(ap);                      // the game's own way: it drops what cannot be worn together
                else p.equipment.AddEquipment((ThingWithComps)t);
            }
            // a colony that prizes blindness has people born without eyes (PawnGenerator.TryGenerateSightlessness)
            if (jawa && (JawaKit.LightOf(p, true) != JawaKit.Light.Whole || JawaKit.LightOf(p, false) != JawaKit.Light.Whole)) note.Append(" BORN_BLIND");
            p.health.RemoveAllHediffs();
            foreach (string w in Split(wounds)) note.Append(Wound(p, w));
            if (jawa && gear.IndexOf("norobe") < 0 && !JawaKit.Wears(p, JawaGear.Robe)) note.Append(" ROBE_LOST");
            if (jawa && gear.IndexOf("nohood") < 0 && !JawaKit.Wears(p, JawaGear.Hood)) note.Append(" HOOD_LOST");
            JawaKit.Redraw(p);
            return JawaKit.Describe(p) + note;
        }

        private static IEnumerable<string> Split(string s) => s == "-" ? Enumerable.Empty<string>() : s.Split(',');

        private static string Wound(Pawn p, string spec)
        {
            string[] a = spec.Split('=');
            BodyPartRecord part = p.RaceProps.body.AllParts.FirstOrDefault(b => b.def == BodyPartDefOf.Eye && b.woundAnchorTag == a[0]);
            if (part == null) return " NO_EYE:" + a[0];
            if (a[1] == "missing") p.health.AddHediff(HediffMaker.MakeHediff(HediffDefOf.MissingBodyPart, p, part), part);
            else
            {
                Hediff h = HediffMaker.MakeHediff(a[1] == "cataract" ? HediffDef.Named("Cataract") : HediffDefOf.Cut, p, part);
                if (h is Hediff_Injury) h.Severity = 2f;
                p.health.AddHediff(h, part);
                if (a[1] == "scar") h.TryGetComp<HediffComp_GetsPermanent>().IsPermanent = true;
            }
            return "";
        }

        /// <summary>All of the cast look one way: 0 north, 1 east, 2 south, 3 west.</summary>
        public static string Face(int rot)
        {
            foreach (Pawn p in cast.Values.Where(p => p.Spawned)) { p.jobs?.StopAll(); if (p.jobs != null && !p.Dead && !p.Downed) p.jobs.StartJob(JobMaker.MakeJob(JobDefOf.Wait, 600), JobCondition.InterruptForced); p.Rotation = new Rot4(rot); }     // without a job the game draws no weapon
            return cast.Count + " face " + new Rot4(rot).ToStringWord();
        }

        /// <summary>Puts one of the cast in a state: sleep (on the ground), bed (a bed is made for him), down, dead. Then let some ticks pass.</summary>
        public static string State(string key, string state)
        {
            if (!cast.TryGetValue(key, out Pawn p) || !p.Spawned) return "nobody " + key;
            if (state == "down") { p.health.AddHediff(HediffDefOf.Anesthetic); return key + " downed " + p.Downed; }
            if (state == "dead") { p.Kill(null); return key + " dead " + p.Dead; }
            if (state == "swim")
            {
                foreach (IntVec3 c in CellRect.CenteredOn(p.Position, 2)) p.Map.terrainGrid.SetTerrain(c, TerrainDefOf.WaterDeep);
                Job swim = JobMaker.MakeJob(DefDatabase<JobDef>.GetNamed("GoSwimming"), p.Position);
                swim.swimming = true;
                p.jobs.StartJob(swim, JobCondition.InterruptForced);
                return key + " swims " + p.Swimming;
            }
            if (state == "statue")
            {
                Thing statue = CompStatue.GenerateSpecificStatue(p, p);
                GenSpawn.Spawn(statue, p.Position + new IntVec3(2, 0, 0), p.Map);
                var model = (Pawn)HarmonyLib.AccessTools.Field(typeof(CompStatue), "fakePawn").GetValue(statue.TryGetComp<CompStatue>());
                return JawaKit.Describe(p) + "\n" + JawaKit.Describe(model);
            }
            Building_Bed bed = null;
            if (state == "bed")
            {
                bed = (Building_Bed)ThingMaker.MakeThing(ThingDefOf.Bed, ThingDefOf.WoodLog);
                bed.SetFaction(Faction.OfPlayer);
                GenSpawn.Spawn(bed, p.Position, p.Map, Rot4.North);
                p.ownership.ClaimBedIfNonMedical(bed);
            }
            Job j = bed != null ? JobMaker.MakeJob(JobDefOf.LayDown, bed) : JobMaker.MakeJob(JobDefOf.LayDown, p.Position);
            j.forceSleep = true;
            if (p.needs?.rest != null) p.needs.rest.CurLevel = 0.01f;
            p.jobs.StartJob(j, JobCondition.InterruptForced);
            return key + " lies down, bed " + (bed != null);
        }

        /// <summary>A pair with a gun, and a target: "lead|second|gun def". An empty second lets the lead go. Reads body size, aim factor, who steadies, and where he stands.</summary>
        public static string Second(string lead, string second, string gun)
        {
            if (!cast.TryGetValue(lead, out Pawn p) || !p.Spawned) return "nobody " + lead;
            if (gun != "-")
            {
                p.equipment.DestroyAllEquipment();
                ThingDef d = DefDatabase<ThingDef>.GetNamed(gun);
                p.equipment.AddEquipment((ThingWithComps)ThingMaker.MakeThing(d, d.MadeFromStuff ? GenStuff.DefaultStuffFor(d) : null));
            }
            p.drafter.Drafted = true;
            if (second == "release") JawaKitMemory.Instance.Pair(p, null);
            else if (second != "-") JawaKitMemory.Instance.Pair(p, cast[second]);
            Pawn s = JawaKitMemory.Instance.SecondOf(p);
            return $"{lead} at {p.Position} body {p.BodySize:0.00} gun class {RSW_TooBig.Gun(p)} aim x{p.GetStatValue(StatDefOf.AimingDelayFactor, true, 0):0.00} speed {p.GetStatValue(StatDefOf.MoveSpeed, true, 0):0.00} second {s?.LabelShort ?? "-"} job {s?.CurJobDef?.defName ?? "-"} at his shoulder {RSW_TooBig.Steadier(p) != null} | " + p.GetInspectString().Replace("\n", " / ");
        }

        /// <summary>He fires at a square so many squares east of him; let ticks pass and read Second.</summary>
        public static string Fire(string key, int east)
        {
            Pawn p = cast[key];
            return key + " at " + p.Position + " fires " + p.equipment.PrimaryEq.PrimaryVerb.TryStartCastOn(new LocalTargetInfo(p.Position + new IntVec3(east, 0, 0)));
        }

        /// <summary>He fires at that square.</summary>
        public static string FireAt(string key, int x, int z) =>
            key + " at " + cast[key].Position + " fires " + cast[key].equipment.PrimaryEq.PrimaryVerb.TryStartCastOn(new LocalTargetInfo(new IntVec3(x, 0, z)));

        /// <summary>One of a pawn kind joins us as if bought ("hediff=severity" or "-" for his state), and says whether he may help the lead.</summary>
        public static string Bought(string key, string kind, int x, int z, string hediff, string lead)
        {
            Pawn p = PawnGenerator.GeneratePawn(DefDatabase<PawnKindDef>.GetNamed(kind), Faction.OfPlayer);
            GenSpawn.Spawn(p, new IntVec3(x, 0, z), Find.CurrentMap);
            string[] h = hediff.Split('=');
            if (h.Length == 2) p.health.AddHediff(HediffDef.Named(h[0])).Severity = float.Parse(h[1], System.Globalization.CultureInfo.InvariantCulture);
            cast[key] = p;
            return key + " is " + p.LabelShort + ", may help: " + RSW_TooBig.CanBeSecond(cast[lead], p);
        }

        /// <summary>A load and a store for it: "def|x|z|store x|store z". A def of a pawn kind gives a corpse. Then let ticks pass and read Loads.</summary>
        public static string Load(string def, int x, int z, int sx, int sz)
        {
            Map map = Find.CurrentMap;
            var c = new IntVec3(x, 0, z);
            Thing t;
            PawnKindDef kind = DefDatabase<PawnKindDef>.GetNamedSilentFail(def);
            if (kind != null)
            {
                Pawn p = PawnGenerator.GeneratePawn(kind);
                GenSpawn.Spawn(p, c, map); p.Kill(null); t = p.Corpse;
            }
            else
            {
                ThingDef d = DefDatabase<ThingDef>.GetNamed(def);
                t = ThingMaker.MakeThing(d, d.MadeFromStuff ? GenStuff.DefaultStuffFor(d) : null);
                if (d.Minifiable) t = t.MakeMinified();
                GenSpawn.Spawn(t, c, map);
            }
            t.SetForbidden(false, false);
            var zone = new Zone_Stockpile(StorageSettingsPreset.DefaultStockpile, map.zoneManager);
            map.zoneManager.RegisterZone(zone);
            foreach (IntVec3 cell in new CellRect(sx, sz, 2, 2)) if (map.zoneManager.ZoneAt(cell) == null) zone.AddCell(cell);
            zone.settings.filter.SetAllowAll(null);
            zone.settings.Priority = StoragePriority.Critical;
            map.designationManager.RemoveAllDesignationsOn(t);
            if (t.def.designateHaulable) map.designationManager.AddDesignation(new Designation(t, DesignationDefOf.Haul));
            last = t;
            return t.LabelShort + " mass " + RSW_Loads.Mass(t).ToString("0.0") + " at " + t.Position;
        }
        private static Thing last;

        /// <summary>Takes a pawn of the map into the cast by his ThingID, so that the other calls can name him.</summary>
        public static string Adopt(string key, string id)
        {
            Pawn p = Find.CurrentMap.mapPawns.AllPawnsSpawned.FirstOrDefault(x => x.ThingID == id);
            if (p == null) return "nobody " + id;
            cast[key] = p;
            return key + " is " + p.LabelShort + ", may help: " + (cast.Values.FirstOrDefault(c => c != null && c.Spawned && c != p && RSW_TooBig.Small(c)) is Pawn small ? RSW_TooBig.CanBeSecond(small, p).ToString() : "nobody asks") + ", drafts: " + (p.drafter != null && p.IsColonistPlayerControlled);
        }

        /// <summary>Everybody of ours who is not of the cast is drafted, so that only the cast works; the cast hauls before all else.</summary>
        public static string OnlyCast()
        {
            int n = 0;
            foreach (Pawn p in Find.CurrentMap.mapPawns.FreeColonistsSpawned.ToList())
            {
                if (!cast.ContainsValue(p)) { if (p.drafter != null) { p.drafter.Drafted = true; n++; } continue; }
                if (p.drafter != null) p.drafter.Drafted = false;
                foreach (Need need in p.needs.AllNeeds) need.CurLevelPercentage = 1f;
                if (p.workSettings == null || p.WorkTagIsDisabled(WorkTags.Hauling)) continue;
                p.workSettings.EnableAndInitializeIfNotAlreadyInitialized();
                foreach (WorkTypeDef w in DefDatabase<WorkTypeDef>.AllDefs) if (!p.WorkTypeIsDisabled(w)) p.workSettings.SetPriority(w, w == WorkTypeDefOf.Hauling ? 1 : 0);
            }
            return n + " others drafted; cast can haul: " + string.Join(",", cast.Where(e => e.Value != null && e.Value.Spawned).Select(e => e.Key + "=" + !e.Value.WorkTagIsDisabled(WorkTags.Hauling)));
        }

        /// <summary>What the right-click menu of these people says at a square ("a,b" selects two), and which buttons the first one shows.</summary>
        public static string Menu(string keys, int x, int z)
        {
            List<Pawn> who = keys.Split(',').Select(k => cast[k]).ToList();
            Find.Selector.ClearSelection();
            foreach (Pawn p in who) Find.Selector.Select(p, false, false);
            var at = new IntVec3(x, 0, z);
            List<FloatMenuOption> o = FloatMenuMakerMap.GetOptions(who, at.ToVector3Shifted(), out _);
            return "menu: " + string.Join(" ; ", o.Select(f => (f.Disabled ? "[off] " : "") + f.Label)) + " | buttons: " + string.Join(" ; ", who[0].GetGizmos().OfType<Command>().Select(c => c.Label));
        }

        /// <summary>Several calls in one, since each bridge call costs two seconds: "Person a|94|100|jawa|-|-|-|-;;State a|swim". The answers, a line each.</summary>
        public static string Many(string calls) => string.Join("\n", calls.Split(new[] { ";;" }, StringSplitOptions.RemoveEmptyEntries).Select(c =>
        {
            int i = c.IndexOf(' ');
            string name = i < 0 ? c : c.Substring(0, i);
            string[] a = i < 0 ? new string[0] : c.Substring(i + 1).Split((char)126);      // the bridge itself splits at the upright bar
            System.Reflection.MethodInfo m = typeof(JawaKitProof).GetMethod(name);
            if (m == null || m.GetParameters().Length != a.Length) return name + ": no such call with " + a.Length;
            try { return name + ": " + m.Invoke(null, m.GetParameters().Select((q, n) => q.ParameterType == typeof(int) ? int.Parse(a[n]) : (object)a[n]).ToArray()); }
            catch (Exception e) { return name + " FAILED " + (e.InnerException ?? e).Message; }
        }));

        /// <summary>A thing or a building of ours at a square.</summary>
        public static string Put(string def, int x, int z, int count)
        {
            ThingDef d = DefDatabase<ThingDef>.GetNamedSilentFail(def);
            if (d == null) return "NO_DEF " + def;
            Thing t = ThingMaker.MakeThing(d, d.MadeFromStuff ? GenStuff.DefaultStuffFor(d) : null);
            t.stackCount = Mathf.Clamp(count, 1, d.stackLimit);
            if (d.CanHaveFaction) t.SetFaction(Faction.OfPlayer);
            GenSpawn.Spawn(t, new IntVec3(x, 0, z), Find.CurrentMap);
            return t.LabelCap + " at " + t.Position;
        }

        /// <summary>How much he would like to put on a garment by himself (below 0.05 he leaves it), and whether the menu lets him.</summary>
        public static string Wants(string key, string def)
        {
            Pawn p = cast[key];
            ThingDef d = DefDatabase<ThingDef>.GetNamed(def);
            var a = (Apparel)ThingMaker.MakeThing(d, d.MadeFromStuff ? GenStuff.DefaultStuffFor(d) : null);
            float gain = JobGiver_OptimizeApparel.ApparelScoreGain(p, a, p.apparel.WornApparel.Select(w => JobGiver_OptimizeApparel.ApparelScoreRaw(p, w)).ToList());
            return key + " " + def + " gain " + gain.ToString("0.00") + " may wear " + EquipmentUtility.CanEquip(a, p, out string why) + " " + why;
        }

        /// <summary>The game's own incident with a faction whose people are all Jawas for this session: "RaidEnemy|TribeRough|points", "TraderCaravanArrival|...".</summary>
        public static string Send(string incident, string faction, int points)
        {
            Map map = Find.CurrentMap;
            Faction f = Find.FactionManager.AllFactions.FirstOrDefault(x => x.def.defName == faction && !x.IsPlayer);
            if (f == null) return "no faction; there are " + string.Join(" ", Find.FactionManager.AllFactions.Where(x => x.def.humanlikeFaction && !x.Hidden).Select(x => x.def.defName + (x.HostileTo(Faction.OfPlayer) ? "(foe)" : "")));
            var set = new XenotypeSet();
            HarmonyLib.AccessTools.Field(typeof(XenotypeSet), "xenotypeChances").SetValue(set, new List<XenotypeChance> { new XenotypeChance(DefDatabase<XenotypeDef>.GetNamed(JawaRulesMod.JawaXenotype), 1f) });
            f.def.xenotypeSet = set;
            IncidentDef d = DefDatabase<IncidentDef>.GetNamed(incident);
            IncidentParms parms = StorytellerUtility.DefaultParmsNow(d.category, map);
            parms.faction = f; parms.points = points; parms.forced = true;
            bool ok = d.Worker.TryExecute(parms);
            return incident + " of " + f.Name + " " + ok + "\n" + Guests(faction);
        }

        /// <summary>Every person of that faction on the map: where, kind, trader or not, and what he wears.</summary>
        public static string Guests(string faction) => string.Join("\n", Find.CurrentMap.mapPawns.AllPawnsSpawned.Where(x => x.RaceProps.Humanlike && x.Faction?.def.defName == faction)
            .Select(x => x.Position + " " + x.kindDef.defName + (x.trader != null ? " TRADER" : "") + (JawaKit.IsJawa(x) && !(JawaKit.Wears(x, JawaGear.Robe) && JawaKit.Wears(x, JawaGear.Hood)) ? " BARE " : " ") + JawaKit.Describe(x)));

        /// <summary>What the rack does for him and costs him, read from the stats; and whether a night without a bed gives the bare-ground thought.</summary>
        public static string RackReads(string key)
        {
            Pawn p = cast[key];
            string Stats() => $"carries {RSW_Loads.Limit(p):0.0} builds x{p.GetStatValue(StatDefOf.ConstructionSpeed, true, 0):0.00} hand work x{p.GetStatValue(StatDefOf.GeneralLaborSpeed, true, 0):0.00} walks {p.GetStatValue(StatDefOf.MoveSpeed, true, 0):0.00} dodges {p.GetStatValue(StatDefOf.MeleeDodgeChance, true, 0):0.000}";
            HarmonyLib.AccessTools.Method(typeof(Toils_LayDown), "ApplyBedThoughts").Invoke(null, new object[] { p, null });
            bool ground = p.needs.mood.thoughts.memories.GetFirstMemoryOfDef(ThoughtDefOf.SleptOnGround) != null;
            return key + " rack " + JawaKit.Wears(p, JawaGear.Rack) + ": " + Stats() + ", slept on the ground " + ground;
        }

        /// <summary>He is told to take the last load apart, as the menu does it.</summary>
        public static string TakeApart(string key)
        {
            Pawn p = cast[key];
            if (!RSW_FieldVice.Takes(last)) return "not taken: " + last.def.defName;
            p.drafter.Drafted = false;
            return last.LabelShort + " " + p.jobs.TryTakeOrderedJob(JobMaker.MakeJob(JawaKitDefOf.RSW_TakeApart, last), JobTag.Misc);
        }

        /// <summary>All things that lie within so many squares of him, and his job.</summary>
        public static string Around(string key, int reach)
        {
            Pawn p = cast[key];
            return p.Position + " " + p.CurJobDef?.defName + " carries " + (p.carryTracker.CarriedThing?.LabelShort ?? "-") + " | " + string.Join(", ", GenRadial.RadialDistinctThingsAround(p.Position, p.Map, reach, true).Where(t => t.def.category == ThingCategory.Item).Select(t => t.LabelCap + " @" + t.Position));
        }

        /// <summary>A Jawa baby of ours is born here, then grows to so many years by the game's own ageing: what does he wear at each step?</summary>
        public static string GrowUp(string key, int x, int z, int years)
        {
            Pawn p = PawnGenerator.GeneratePawn(new PawnGenerationRequest(PawnKindDefOf.Colonist, Faction.OfPlayer, PawnGenerationContext.NonPlayer, forceGenerateNewPawn: true,
                canGeneratePawnRelations: false, fixedBiologicalAge: 1f, fixedChronologicalAge: 1f, forcedXenotype: DefDatabase<XenotypeDef>.GetNamed(JawaRulesMod.JawaXenotype), developmentalStages: DevelopmentalStage.Baby));
            GenSpawn.Spawn(p, new IntVec3(x, 0, z), Find.CurrentMap);
            cast[key] = p;
            string before = p.DevelopmentalStage + " " + JawaKit.Describe(p);
            p.ageTracker.DebugSetAge((long)years * 3600000L + 1000L);
            return before + "\n" + p.DevelopmentalStage + " " + JawaKit.Describe(p);
        }

        /// <summary>Clicks the line of that right-click menu whose words hold this text.</summary>
        public static string Click(string keys, int x, int z, string text)
        {
            List<Pawn> who = keys.Split(',').Select(k => cast[k]).ToList();
            FloatMenuOption o = FloatMenuMakerMap.GetOptions(who, new IntVec3(x, 0, z).ToVector3Shifted(), out _).FirstOrDefault(f => f.Label.Contains(text));
            if (o == null || o.Disabled) return "no line " + text;
            o.action();
            return "clicked " + o.Label + "; " + string.Join(", ", who.Select(p => p.LabelShort + " " + p.CurJobDef?.defName));
        }

        /// <summary>Presses the button of his that holds this text, as a click does.</summary>
        public static string Press(string key, string text)
        {
            Command_Action b = cast[key].GetGizmos().OfType<Command_Action>().FirstOrDefault(g => g.Label != null && g.Label.Contains(text));
            if (b == null || b.Disabled) return "no button " + text;
            b.action();
            return "pressed " + b.Label;
        }

        /// <summary>He makes a piece at a bench made here: "key|bench|product". Call it again while he works: the piece is then nearly done, or has
        /// so much work left as the last word says (a number).</summary>
        public static string Bench(string key, string bench, string product)
        {
            Pawn p = cast[key];
            if (p.CurJobDef == JobDefOf.DoBill)
            {
                float left = float.TryParse(product, out float asked) ? asked : 5f;
                if (p.jobs.curDriver is JobDriver_DoBill now && now.workLeft > left) now.workLeft = left;
                List<UnfinishedThing> begun = p.Map.listerThings.AllThings.OfType<UnfinishedThing>().ToList();
                foreach (UnfinishedThing u in begun) u.workLeft = left;
                return key + " at " + p.CurJobDef.defName + ", pieces begun " + begun.Count + ", work left " + left;
            }
            RecipeDef r = DefDatabase<RecipeDef>.AllDefs.First(d => d.ProducedThingDef?.defName == product);
            ThingDef b = DefDatabase<ThingDef>.GetNamed(bench);
            Thing t = GenSpawn.Spawn(ThingMaker.MakeThing(b, b.MadeFromStuff ? GenStuff.DefaultStuffFor(b) : null), p.Position + new IntVec3(3, 0, 0), p.Map, Rot4.North);
            t.SetFaction(Faction.OfPlayer);
            Bill bill = r.MakeNewBill();
            ((IBillGiver)t).BillStack.AddBill(bill);
            foreach (SkillRecord s in p.skills.skills) if (s.Level < 12) s.Level = 12;
            if (r.requiredGiverWorkType != null) p.workSettings.SetPriority(r.requiredGiverWorkType, 1);
            int n = 0;
            foreach (IngredientCount i in r.ingredients)
            {
                ThingDef d = i.filter.AllowedThingDefs.FirstOrDefault(x => x == ThingDefOf.BlocksGranite) ?? i.filter.AllowedThingDefs.First();
                Thing m = ThingMaker.MakeThing(d); m.stackCount = Mathf.Min(d.stackLimit, 75);
                GenPlace.TryPlaceThing(m, t.Position + new IntVec3(2, 0, n++), p.Map, ThingPlaceMode.Near);      // one stack of each, beyond the spot, so that he is seen
            }
            Job j = null;
            foreach (WorkGiverDef w in DefDatabase<WorkGiverDef>.AllDefs.Where(w => w.fixedBillGiverDefs?.Contains(b) == true))
                if ((j = (w.Worker as WorkGiver_Scanner)?.JobOnThing(p, t, true)) != null) break;
            if (j == null) return "no job: " + JobFailReason.Reason + " bill " + bill.Label + " at " + t.Position;
            return key + " " + j.def.defName + " " + p.jobs.TryTakeOrderedJob(j, JobTag.Misc) + " bill " + bill.Label;
        }

        /// <summary>Carries all survival meals and water bottles of the map to one place, out of the scenes.</summary>
        public static string Stock(int x, int z)
        {
            Map map = Find.CurrentMap;
            List<Thing> all = map.listerThings.AllThings.Where(t => t.def.defName == "MealSurvivalPack" || t.def.defName.StartsWith("RM_Bottle")).ToList();
            foreach (Thing t in all) { t.DeSpawn(); GenPlace.TryPlaceThing(t, new IntVec3(x, 0, z), map, ThingPlaceMode.Near); }
            return all.Count + " stacks moved, " + all.Count(t => !t.Destroyed && t.Spawned) + " lie";
        }

        /// <summary>Only these people of ours have work ("a,b*"): with a star he hauls, with a ! he does nothing by himself, else he crafts. The crew that is not of the cast is drafted.</summary>
        public static string Workers(string keys)
        {
            var may = new Dictionary<Pawn, int>();
            foreach (string k in keys.Split(',')) if (cast.TryGetValue(k.TrimEnd('*', '!'), out Pawn c)) may[c] = k.EndsWith("*") ? 1 : k.EndsWith("!") ? 0 : 2;
            int n = 0, crew = 0;
            Area_Allowed camp = null;
            foreach (Pawn p in Find.CurrentMap.mapPawns.SpawnedPawnsInFaction(Faction.OfPlayer).ToList())
            {
                if (p.workSettings == null || p.DevelopmentalStage.Baby() || (!p.IsFreeColonist && !may.ContainsKey(p))) continue;
                p.workSettings.EnableAndInitializeIfNotAlreadyInitialized();
                may.TryGetValue(p, out int does);
                foreach (WorkTypeDef w in DefDatabase<WorkTypeDef>.AllDefs)
                    if (!p.WorkTypeIsDisabled(w)) p.workSettings.SetPriority(w, (does == 1 && w == WorkTypeDefOf.Hauling) || (does == 2 && (w == WorkTypeDefOf.Crafting || w == WorkTypeDefOf.Smithing)) ? 3 : 0);
                if (!cast.ContainsValue(p) && p.drafter != null && !p.Downed) 
                {
                    p.drafter.Drafted = true; crew++;
                    if (camp == null && p.Map.areaManager.TryMakeNewAllowed(out camp))
                    {
                        camp.RenamableLabel = "Camp";
                        foreach (IntVec3 c in CellRect.CenteredOn(p.Position, 8).ClipInsideMap(p.Map)) camp[c] = true;
                    }
                    if (camp != null && p.playerSettings != null) p.playerSettings.AreaRestrictionInPawnCurrentMap = camp;
                }
                n++;
            }
            return may.Count + " of " + n + " work, crew drafted " + crew;
        }

        /// <summary>These people ("a,b") keep to one piece of ground: they haul nothing from another scene and do not wander off.</summary>
        private static readonly List<Area> kept = new List<Area>();
        public static string Keep(string keys, int x, int z, int w, int h, string name)
        {
            Map map = Find.CurrentMap;
            // a name that is there already gets this ground too: an area of two islands is two calls
            var area = map.areaManager.AllAreas.OfType<Area_Allowed>().FirstOrDefault(a => a.Label == name);
            if (area == null) { if (!map.areaManager.TryMakeNewAllowed(out area)) throw new InvalidOperationException("no more areas: a map holds ten; Clear drops those made here"); area.RenamableLabel = name; kept.Add(area); }
            foreach (IntVec3 c in new CellRect(x, z, w, h)) if (c.InBounds(map)) area[c] = true;
            foreach (string k in keys.Split(',')) cast[k].playerSettings.AreaRestrictionInPawnCurrentMap = area;
            return string.Join(", ", keys.Split(',').Select(k => k + " " + cast[k].playerSettings.EffectiveAreaRestrictionInPawnCurrentMap?.Label + " respects " + cast[k].playerSettings.RespectsAllowedArea));
        }

        /// <summary>Takes ground away from an area that Keep made.</summary>
        public static string Cut(int x, int z, int w, int h, string name)
        {
            Area a = kept.First(k => k.Label == name);
            foreach (IntVec3 c in new CellRect(x, z, w, h)) if (c.InBounds(a.Map)) a[c] = false;
            return name + " holds " + a.TrueCount;
        }

        /// <summary>Everybody of the cast who has no ground of his own stands where he is, undrafted, on the game's own long Wait: the game ends a draft
        /// after 10,000 idle ticks, and a row must still be a row then. An order of the player ends the wait. Who is named ("a,b") stays though he has ground.</summary>
        public static string Stay(string keys)
        {
            int n = 0;
            var named = new HashSet<Pawn>(keys.Split(',').Where(cast.ContainsKey).Select(k => cast[k]));
            foreach (Pawn p in cast.Values)
            {
                if (p == null || p.Dead || !p.Spawned || !p.Awake() || p.InBed() || p.CurJobDef == JobDefOf.LayDown || p.playerSettings == null || (p.playerSettings.AreaRestrictionInPawnCurrentMap != null && !named.Contains(p))) continue;
                if (p.Drafted) p.drafter.Drafted = false;
                p.jobs.StartJob(JobMaker.MakeJob(JobDefOf.Wait, 600000), JobCondition.InterruptForced);
                p.Rotation = Rot4.South; n++;
            }
            return n + " keep their places";
        }

        /// <summary>What can be hauled on this square is forbidden ("no") or allowed ("yes").</summary>
        public static string Allow(int x, int z, string yes)
        {
            List<Thing> all = new IntVec3(x, 0, z).GetThingList(Find.CurrentMap).Where(t => t.def.EverHaulable).ToList();
            foreach (Thing t in all) t.SetForbidden(yes != "yes", false);
            return string.Join(", ", all.Select(t => t.LabelShort + " forbidden " + t.IsForbidden(Faction.OfPlayer)));
        }

        /// <summary>For the test of the above: ends every draft at once, or ("where") says where all of us stand.</summary>
        public static string Undraft(string what)
        {
            var all = Find.CurrentMap.mapPawns.FreeColonistsSpawned.ToList();
            if (what != "where") foreach (Pawn p in all) if (p.Drafted) p.drafter.Drafted = false;
            return string.Join(", ", all.Select(p => p.LabelShort + " " + p.Position.x + "," + p.Position.z + (p.playerSettings?.AreaRestrictionInPawnCurrentMap is Area a && !a[p.Position] ? " OUT" : "") + (p.CurJobDef == JobDefOf.Wait ? " waits" : "")));
        }

        /// <summary>One is told to haul the last load as the menu does it ("lead|-"), or two together ("lead|second").</summary>
        public static string Haul(string lead, string second)
        {
            Pawn p = cast[lead];
            Job j = second == "-" ? HaulAIUtility.HaulToStorageJob(p, last, true) : JobMaker.MakeJob(JawaKitDefOf.RSW_CallSecond, last, cast[second]); if (second != "-") j.count = 2;
            if (j == null) return "refused: " + JobFailReason.Reason;
            p.drafter.Drafted = false;
            return j.def.defName + " " + p.jobs.TryTakeOrderedJob(j, JobTag.Misc) + " limit " + RSW_Loads.Limit(p).ToString("0.0");
        }

        /// <summary>Puts one of the cast on another square, his job kept: a helper who is left behind.</summary>
        public static string Stray(string key, int x, int z)
        {
            Pawn p = cast[key]; p.Position = new IntVec3(x, 0, z); p.pather.StopDead();
            return key + " at " + p.Position + " " + p.CurJobDef?.defName;
        }

        /// <summary>The player's own order to walk there, drafted or not.</summary>
        public static string Walk(string key, int x, int z) => key + " walks " + cast[key].jobs.TryTakeOrderedJob(JobMaker.MakeJob(JobDefOf.Goto, new IntVec3(x, 0, z)), JobTag.DraftedOrder);

        public static string Loads()
        {
            var s = new StringBuilder();
            if (RSW_Loads.pairs.Count > 0) last = RSW_Loads.pairs[0].thing;     // after a load of a save the old one is of a dead map
            foreach (RSW_LoadPair e in RSW_Loads.pairs)
                s.AppendLine($"gap {RSW_Loads.Apart(e.lead, e.second):0.00} {e.lead.LabelShort} {e.lead.Position} {e.lead.CurJobDef?.defName} speed {e.lead.GetStatValue(StatDefOf.MoveSpeed, true, 0):0.00} + {e.second.LabelShort} {e.second.Position} speed {e.second.GetStatValue(StatDefOf.MoveSpeed, true, 0):0.00} {e.second.CurJobDef?.defName}: {e.thing.LabelShort} carried {e.Carrying} | {e.lead.GetInspectString().Replace("\n", " / ")} | {e.second.GetInspectString().Replace("\n", " / ")}");
            foreach (Pawn p in Find.CurrentMap.mapPawns.FreeColonistsSpawned) if (RSW_Loads.Dragged(p) is Thing d) s.AppendLine($"drags {p.LabelShort} {p.Position} {p.CurJobDef?.defName} {d.LabelShort} speed {p.GetStatValue(StatDefOf.MoveSpeed, true, 0):0.00} | {p.GetInspectString().Replace("\n", " / ")}");
            foreach (var w in RSW_Loads.waiting) s.AppendLine("waits: " + w.Key.LabelShort + " | " + w.Key.GetInspectString().Replace("\n", " / "));
            if (last != null) s.Append("last load " + (last.Destroyed ? "gone" : last.PositionHeld.ToString() + (last.Spawned ? " lies" : " held")));
            return s.ToString();
        }

        /// <summary>The portrait of one of the cast, as the colonist bar draws it, written as raw RGBA, bottom row first (stage.py makes a png).</summary>
        public static string Portrait(string key, string path)
        {
            if (!cast.TryGetValue(key, out Pawn p)) return "nobody " + key;
            RenderTexture from = PortraitsCache.Get(p, new Vector2(160f, 160f), Rot4.South), old = RenderTexture.active;
            RenderTexture.active = from;
            var t = new Texture2D(from.width, from.height, TextureFormat.RGBA32, false);
            t.ReadPixels(new Rect(0, 0, from.width, from.height), 0, 0); t.Apply();
            RenderTexture.active = old;
            System.IO.File.WriteAllBytes(path, t.GetRawTextureData());
            UnityEngine.Object.Destroy(t);
            return from.width + " " + from.height;
        }

        /// <summary>What drawing costs: the three draw steps of each pawn of a row ("six"), called so many times on the main thread, timed by step.
        /// The game holds 60 frames whatever the mod costs, so a frame rate tells nothing.</summary>
        public static string DrawCost(string row, int rounds)
        {
            List<Pawn> who = cast.Where(e => e.Value != null && e.Value.Spawned && e.Key.StartsWith(row) && e.Key.Substring(row.Length).All(char.IsDigit)).Select(e => e.Value).ToList();
            if (who.Count == 0) return "nobody " + row;
            foreach (Pawn p in who) p.DynamicDrawPhase(DrawPhase.EnsureInitialized);
            var steps = new[] { DrawPhase.EnsureInitialized, DrawPhase.ParallelPreDraw, DrawPhase.Draw };
            var t = new System.Diagnostics.Stopwatch[] { new System.Diagnostics.Stopwatch(), new System.Diagnostics.Stopwatch(), new System.Diagnostics.Stopwatch() };
            for (int r = 0; r < rounds; r++)
                for (int s = 0; s < 3; s++)
                {
                    t[s].Start();
                    for (int i = 0; i < who.Count; i++) who[i].DynamicDrawPhase(steps[s]);
                    t[s].Stop();
                }
            float per = 1000f / rounds / who.Count;
            return $"{row}: {who.Count} pawns, zoom {Find.CameraDriver.ZoomRootSize:0.0}, microseconds a pawn a frame: init {t[0].Elapsed.TotalMilliseconds * per:0.0} pre {t[1].Elapsed.TotalMilliseconds * per:0.0} draw {t[2].Elapsed.TotalMilliseconds * per:0.0}";
        }

        /// <summary>One switch of the settings by its field name, or "all" back as shipped. Only what the settings window itself redraws is redrawn.</summary>
        public static string Switch(string field, string on)
        {
            RSW_JawaRulesSettings.RedrawIfChanged();
            if (field == "all") RSW_JawaRulesSettings.ResetFields(typeof(RSW_JawaRulesSettings).GetFields().Select(f => f.Name).ToArray());
            else
            {
                System.Reflection.FieldInfo f = typeof(RSW_JawaRulesSettings).GetField(field);
                if (f == null || f.FieldType != typeof(bool)) return "no switch " + field;
                f.SetValue(null, on == "on");
            }
            RSW_JawaRulesSettings.RedrawIfChanged();
            int bare = cast.Values.Count(p => p != null && !p.Destroyed && JawaKit.IsJawa(p) && !(JawaKit.Wears(p, JawaGear.Robe) && JawaKit.Wears(p, JawaGear.Hood)));
            return field + " " + on + ", Jawas without robe or hood: " + bare;
        }

        /// <summary>What the selector will do: a choice for somebody who stands there already. parts: part def names with spaces.</summary>
        public static string Choose(string key, string parts) => cast.TryGetValue(key, out Pawn p) ? key + " " + JawaKit.Set(p, parts) : "no " + key;
        /// <summary>Runs the rule that keeps the clan apart, now.</summary>
        public static string Apart(string _) { return Report(); }
        /// <summary>Which traders of the game can carry a thing, and in how many of so many stocks it lay.</summary>
        public static string Sells(string def, int rounds)
        {
            ThingDef d = DefDatabase<ThingDef>.GetNamedSilentFail(def);
            if (d == null) return "no def " + def;
            var sb = new StringBuilder(def + " tradeability=" + d.tradeability + " tags=" + (d.tradeTags == null ? "-" : string.Join(",", d.tradeTags)) + "\n");
            foreach (TraderKindDef t in DefDatabase<TraderKindDef>.AllDefsListForReading)
            {
                if (!t.stockGenerators.Any(g => g.HandlesThingDef(d))) continue;
                int hit = 0;
                for (int i = 0; i < rounds; i++)
                    foreach (StockGenerator g in t.stockGenerators.Where(g => g.HandlesThingDef(d)))
                        foreach (Thing x in g.GenerateThings(Find.CurrentMap.Tile, null)) if (x.def == d) { hit++; break; }
                sb.Append(t.defName + " faction=" + (t.faction?.defName ?? "-") + " stocks=" + hit + "/" + rounds + "\n");
            }
            return sb.ToString();
        }
        public static string Report() => string.Join("\n", cast.Select(e => e.Key + " " + JawaKit.Describe(e.Value)));
        public static string Clear()
        {
            foreach (Pawn p in cast.Values) if (!p.Destroyed && p.MapHeld != null) p.Destroy();
            cast.Clear();
            foreach (Area a in kept) if (a.areaManager.AllAreas.Contains(a)) a.Delete();
            kept.Clear();
            return "clear";
        }
    }
}
