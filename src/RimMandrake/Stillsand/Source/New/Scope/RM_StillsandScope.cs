using System;
using System.Collections.Generic;
using System.Linq;
using System.Xml;
using System.IO;
using System.Reflection;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;
using Verse.Sound;
using RimMandrake.CreatureBehaviors;

namespace RimMandrake.Stillsand
{
    // ════════════════════════════════════════════════════════════════════
    // Stillsand 0.1.0 scope (bars 14 and 15): the ONE place every feature asks "am I on?".
    //
    // - Master: the whole mod. Off = an ordinary extreme desert: nothing of Stillsand acts on any map and
    //   live state is cleaned at once (ApplyNow); things already on a map stay (nothing vanishes).
    // - One switch per 0.1.0 feature, default on, each already AND-ed with Master.
    // - Every 0.2.0 / later / dropped feature is a compile-time false here: nothing of it runs and it has
    //   no row on the settings page, whatever an old settings file says (the old settings fields read these).
    // Persisted by RM_StillsandSettings.ExposeData -> Expose(). Applied by ApplyNow(): from WriteSettings
    // (the page closing), on game start/load (RM_GameComponent_StillsandScope) and from the probe.
    // ════════════════════════════════════════════════════════════════════
    public static class RM_StillsandScope
    {
        // ── 0.2.0 / later / dropped: compiled off (design.md "Scope"). Each comment names the bucket. ──
        // 0.2.0: the muurrok emergence and its mirror beam are a settings row now (Leviathans, below).
        public static readonly bool Thumper = false;            // 0.2.0: the thumper
        public static readonly bool FishingWake = false;        // 0.2.0: fishing draws a swimmer
        public static readonly bool SingingDunes = false;       // 0.2.0: singing dunes and their warning
        public static readonly bool SunLance = false;           // 0.2.0: sun lance
        public static readonly bool KraytHorn = false;          // 0.2.0 (SW layer): krayt horn
        public static readonly bool GlassChain = false;         // later: sun furnace, lens bench, solar oven, sieve, recipes
        public static readonly bool CorpseToSkeleton = false;   // later: giants' corpses become skeletons
        public static readonly bool DenQuest = false;           // later: clear the den quest
        public static readonly bool Horizon = false;            // dropped: arrivals delayed behind a dust plume

        // ── 0.1.0 switches (raw values; read through the properties below, which include Master) ──
        private static bool master = true;
        private static bool pinnedSun = true, rockIsland = true, caveKeeps = true, skeletons = true, boneHarp = true,
            wreckField = true, dunesEraseTracks = true, arrivalLetters = true, landingScene = true, eggClutches = true,
            swimmers = true, leviathans = true, firmSandSafe = true, swimmersIgnoreDroids = true, drums = true, hatchOnApproach = true,
            giantShade = true, gaanokFollows = true, giantsCross = true, soorrakNest = true, windAndSand = true, rumble = true, paleGround = true, caveCool = true, rockTop = true;
        // 0.3.0
        private static bool stills = true, duneGale = true, sandBusters = true, zuurrik = true, glassCracks = true;

        /// <summary>0.3.0: the zuurrik (blood on sand wakes a swarm that strips the stain and the bodies).</summary>
        public static bool Zuurrik => master && zuurrik;

        /// <summary>0.3.0: the sand busters (the loud camp's eruption, the sleeping mound, the spread).</summary>
        public static bool SandBusters => master && sandBusters;

        /// <summary>0.3.0: the dune gale (herald, carry, what the wind uncovers, seeding).</summary>
        public static bool DuneGale => master && duneGale;
        public static bool GlassCracks => master && glassCracks;

        /// <summary>0.3.0: the solar still and the wringing still (one row, "Stills").</summary>
        public static bool SolarStill => master && stills;
        public static bool WringingStill => master && stills;

        public static bool Master => master;
        public static bool PinnedSun => master && pinnedSun;
        public static bool RockIsland => master && rockIsland;
        public static bool CaveKeeps => master && caveKeeps;
        public static bool CaveCool => master && caveCool;
        public static bool RockTop => master && rockTop;
        public static bool Skeletons => master && skeletons;
        public static bool BoneHarp => master && boneHarp;
        public static bool WreckField => master && wreckField;
        public static bool DunesEraseTracks => master && dunesEraseTracks;
        public static bool ArrivalLetters => master && arrivalLetters;
        public static bool PaleGround => master && paleGround;
        public static bool LandingScene => master && landingScene;
        public static bool EggClutches => master && eggClutches;
        public static bool Swimmers => master && swimmers;
        public static bool Leviathans => master && swimmers && leviathans;
        /// <summary>The one switch the owner left open ("is firm sand safe from below"): on, a swimmer lives in the
        /// deep sand only and firm sand is safety, as rock is. Off, it swims under firm sand too.</summary>
        public static bool FirmSandSafe => master && firmSandSafe;
        public static bool SwimmersIgnoreDroids => master && swimmersIgnoreDroids;
        public static bool Drums => master && drums;
        public static bool HatchOnApproach => master && hatchOnApproach;
        public static bool GiantShade => master && giantShade;
        public static bool GaanokFollows => master && gaanokFollows;
        public static bool GiantsCross => master && giantsCross;
        public static bool SoorrakNest => master && soorrakNest;
        public static bool WindAndSand => master && windAndSand;
        public static bool Rumble => master && rumble;

        /// <summary>One row of the settings page (and of the probe).</summary>
        public class Row
        {
            public string key, group, label, tip;
            public Func<bool> raw;
            public Action<bool> set;
            public Func<bool> effective;
        }

        public static readonly List<Row> Rows = new List<Row>
        {
            R("Master", null, "Stillsand on",
                "Off: the Stillsand becomes an ordinary extreme desert. Nothing below acts on any map, and whatever is running stops at once. Things already on the map stay.",
                () => master, v => master = v, () => Master),
            R("PinnedSun", "The land", "The pinned sun and its shade",
                "The sun stands still over the Stillsand: no night, and shade is the only cool. Off: ordinary day and night on Stillsand maps.",
                () => pinnedSun, v => pinnedSun = v, () => PinnedSun),
            R("PaleGround", "The land", "Bone-pale ground",
                "The Stillsand's sand is the colour of old bone, its deep sand paler still, and its dunes are bone, not gold. Off: the base game's tan sand and gold dunes.",
                () => paleGround, v => paleGround = v, () => PaleGround),
            R("RockIsland", "The land", "The rock island and its cave",
                "New maps get one wind-shaped rock island with a cave in its shaded side. Off: new maps keep their rock as generated, with no cave. Maps already made keep theirs.",
                () => rockIsland, v => rockIsland = v, () => RockIsland),
            R("RockTop", "The land", "The carved top of the rock",
                "The rock island is seen from above as wind-carved stone, lit by the pinned sun. Off: the base game's flat dark rock. The look only.",
                () => rockTop, v => rockTop = v, () => RockTop),
            R("CaveCool", "The land", "A shut cave stays cool",
                "A cave of the rock island stays near 18 C for as long as its mouth is walled or has a door, however hot the day. Off: the desert's heat creeps in through the rock.",
                () => caveCool, v => caveCool = v, () => CaveCool),
            R("CaveKeeps", "The land", "A held cave keeps what is stored",
                "Food and bodies inside a cave you hold do not rot. Off: they rot as anywhere else.",
                () => caveKeeps, v => caveKeeps = v, () => CaveKeeps),
            R("Skeletons", "The land", "Great skeletons",
                "New maps get the bones of dead giants to shelter under. Off: no new skeletons; those already lying there stay.",
                () => skeletons, v => skeletons = v, () => Skeletons),
            R("BoneHarp", "The land", "The wind through the ribs",
                "Wind moaning through a skeleton's ribs, louder in a strong wind. Off: the bones are silent.",
                () => boneHarp, v => boneHarp = v, () => BoneHarp),
            R("WreckField", "The land", "Wreck field",
                "New maps get a few old wrecks to salvage. Off: no new wrecks; those already there stay.",
                () => wreckField, v => wreckField = v, () => WreckField),
            R("DunesEraseTracks", "The land", "Dunes erase tracks",
                "Moving sand buries footprints. Off: footprints stay until they fade on their own.",
                () => dunesEraseTracks, v => dunesEraseTracks = v, () => DunesEraseTracks),
            R("ArrivalLetters", "The land", "Arrival letters",
                "Letters that describe the Stillsand and its rock island when you land. Off: no such letters.",
                () => arrivalLetters, v => arrivalLetters = v, () => ArrivalLetters),
            R("LandingScene", "The land", "The landing scene",
                "What you see first on a new map: a track in the sand and something moving under it far off. Off: you land on bare sand.",
                () => landingScene, v => landingScene = v, () => LandingScene),
            R("EggClutches", "The land", "Egg clutches on the sand",
                "A few half-buried clutches on a new map: some are water you can drink, some hatch when you come near. Off: no clutches are laid at map start.",
                () => eggClutches, v => eggClutches = v, () => EggClutches),
            R("Swimmers", "Under the sand", "Swimmers under the sand",
                "Creatures that swim under the sand: their wake, their rumble, their strike from below and the marks they leave. Off: they walk on the surface like any animal.",
                () => swimmers, v => swimmers = v, () => Swimmers),
            R("Leviathans", "Under the sand", "The muurrok comes",
                "Now and then a muurrok, the giant with the mirror sail, comes to hunt one of your people. Off: it never comes.",
                () => leviathans, v => leviathans = v, () => Leviathans),
            R("SandBusters", "Under the sand", "Sand busters",
                "A camp that hammers, digs and shoots on sand for days is answered: sand busters come up through the deep sand at the shoal's edge and leave a mound that breeds. One mound sleeps on every new map. Off: no eruption comes, no mound is laid, and standing mounds stop spreading.",
                () => sandBusters, v => sandBusters = v, () => SandBusters),
            R("Zuurrik", "Under the sand", "Zuurrik",
                "Blood on the sand wakes a swarm of zuurrik. They strip the stain, then the bodies beside it to the bone, and the sand closes over them again. They harm nobody. Off: no swarm wakes.",
                () => zuurrik, v => zuurrik = v, () => Zuurrik),
            R("FirmSandSafe", "Under the sand", "Firm sand is safe from below",
                "Swimmers live in the deep sand only: on firm sand, as on rock, nothing can come up under you. Off: they swim under firm sand too.",
                () => firmSandSafe, v => firmSandSafe = v, () => FirmSandSafe),
            R("SwimmersIgnoreDroids", "Under the sand", "Swimmers ignore droids",
                "Nothing under the sand hunts a body with no water in it, so droids and mechanoids walk safely. Off: swimmers attack them too.",
                () => swimmersIgnoreDroids, v => swimmersIgnoreDroids = v, () => SwimmersIgnoreDroids),
            R("DuneGale", "The sky", "The dune gale",
                "Now and then a gale walks the dunes for a day or two: the sun is off you, nothing under the sand hears a step, light things are carried off the crests, and the wind uncovers something. Off: it never comes, and one that is blowing stops.",
                () => duneGale, v => duneGale = v, () => DuneGale),
            R("GlassCracks", "Living here", "Glass cracks underfoot",
                "The dead glass nubs crack under a walker's weight, and the third step breaks one. Off: nothing notices a step.",
                () => glassCracks, v => glassCracks = v, () => GlassCracks),
            R("Stills", "Living here", "Stills",
                "The solar still and the wringing still, which draw water out of eggs, raw meat and (the wringing still) the dead. Off: every still, old or new, stands idle.",
                () => stills, v => stills = v, () => SolarStill),
            R("Drums", "Liars and eggs", "Drums",
                "Creatures that drum like something good to eat and draw hunters to them. Off: they hunt like ordinary animals.",
                () => drums, v => drums = v, () => Drums),
            R("HatchOnApproach", "Liars and eggs", "Eggs that hatch on approach",
                "Some clutches hatch when someone walks close, and the young strike. Off: those eggs hatch on their own time.",
                () => hatchOnApproach, v => hatchOnApproach = v, () => HatchOnApproach),
            R("GiantShade", "Giants", "Giants carry their shade",
                "A giant's body throws real moving shade, and small creatures walk in it. Off: giants cast no shade and nothing follows them.",
                () => giantShade, v => giantShade = v, () => GiantShade),
            R("GiantsCross", "Giants", "Giants cross the map",
                "Now and then a giant walks across the map from edge to edge. Off: no giant walks across; one already crossing finishes its walk.",
                () => giantsCross, v => giantsCross = v, () => GiantsCross),
            R("GaanokFollows", "Giants", "The follower",
                "The gaanok trails people who travel the open sand, at a distance. Off: it is an ordinary predator.",
                () => gaanokFollows, v => gaanokFollows = v, () => GaanokFollows),
            R("SoorrakNest", "The sky", "The soorrak nests on the rock",
                "The flying soorrak nest on the rock island. Off: they do not nest.",
                () => soorrakNest, v => soorrakNest = v, () => SoorrakNest),
            R("WindAndSand", "Sound", "Wind and sand",
                "The voices of the wind over sand, rock and cloth, rising with the wind, and the hush and drip at an opened cave. Off: neither. Their loudness is in the settings of Creature Behaviors.",
                () => windAndSand, v => windAndSand = v, () => WindAndSand),
            R("Rumble", "Sound", "The rumble",
                "The low rumble of a swimmer passing under the sand. Off: swimmers move silently.",
                () => rumble, v => rumble = v, () => Rumble),
        };

        private static Row R(string key, string group, string label, string tip, Func<bool> raw, Action<bool> set, Func<bool> eff)
        {
            return new Row { key = key, group = group, label = label, tip = tip, raw = raw, set = set, effective = eff };
        }

        public static Row RowFor(string key)
        {
            return Rows.FirstOrDefault(r => string.Equals(r.key, key, StringComparison.OrdinalIgnoreCase));
        }

        /// <summary>Scribed inside RM_StillsandSettings (one settings file, keys "scope_*").</summary>
        public static void Expose()
        {
            foreach (Row r in Rows)
            {
                bool v = r.raw();
                Scribe_Values.Look(ref v, "scope_" + r.key, true);
                r.set(v);
            }
            Scribe_Values.Look(ref RM_SkeletonSettings.maxSkeletonsPerMap, "scope_maxSkeletonsPerMap", 3);
        }

        public static void ResetAll()
        {
            foreach (Row r in Rows) r.set(true);
            RM_SkeletonSettings.maxSkeletonsPerMap = 3;
        }

        // ── ownership helpers ──
        /// <summary>Stillsand's own content pack (set by RM_StillsandMod's constructor).</summary>
        public static ModContentPack Content;

        public static bool Ours(Def def)
        {
            // the piinnok is the Watchers engine's def, placed in this biome by the Stillsand's patch: it goes with the master switch too
            return def != null && Content != null && (def.modContentPack == Content && InOwnFolder(def) || def.defName == "RM_Piinnok");
        }

        private static HashSet<string> joinedNames;      // the names in this mod's own Defs folder; null until asked, and alone
        private static bool ownFolderRead;

        /// <summary>Alone, every def of the content pack is the Stillsand's. Inside a joined mod (Baroque Biomes) the pack holds
        /// every biome, and only the defs of the folder "Stillsand" are: the shivven of the Sleeping Ice keeps its own ground.</summary>
        private static bool InOwnFolder(Def def)
        {
            if (!ownFolderRead)
            {
                ownFolderRead = true;
                string folder = RM_GuardKernel.MemberFolder(Content.foldersToLoadDescendingOrder, "Stillsand");
                if (folder != null) joinedNames = DefNamesUnder(Path.Combine(folder, "Defs"));
            }
            return joinedNames == null || def.defName != null && joinedNames.Contains(def.defName);
        }

        private static HashSet<string> DefNamesUnder(string folder)
        {
            HashSet<string> names = new HashSet<string>();
            if (Directory.Exists(folder))
            {
                foreach (string f in Directory.GetFiles(folder, "*.xml", SearchOption.AllDirectories))
                {
                    try
                    {
                        XmlDocument doc = new XmlDocument();
                        doc.Load(f);
                        foreach (XmlNode n in doc.SelectNodes("/Defs/*/defName")) names.Add(n.InnerText.Trim());
                    }
                    catch (Exception e) { Log.Warning("[Stillsand] could not read the names of " + f + ": " + e.Message); }
                }
            }
            if (names.Count == 0) Log.Error("[Stillsand] no defs read under " + folder + ": its switches reach nothing.");
            return names;
        }

        private static BiomeDef biomeCached;

        public static BiomeDef Biome => biomeCached ?? (biomeCached = DefDatabase<BiomeDef>.GetNamedSilentFail("RM_Stillsand"));

        public static bool IsStillsand(Map map)
        {
            return map != null && map.Biome != null && map.Biome == Biome;
        }

        // ── ApplyNow: make live state match the switches. Idempotent; safe with no game loaded. ──
        private static readonly MethodInfo swimSurface = AccessTools.Method(typeof(RM_CompSandSwim), "Surface", new[] { typeof(Pawn), typeof(bool) });
        private static readonly MethodInfo swimEndRumble = AccessTools.Method(typeof(RM_CompSandSwim), "EndRumble");
        private static readonly FieldInfo lureTarget = AccessTools.Field(typeof(RM_CompDrumLure), "luredTarget");
        private static readonly MethodInfo lureClear = AccessTools.Method(typeof(RM_CompDrumLure), "ClearLure");
        private static readonly MethodInfo lureVisible = AccessTools.Method(typeof(RM_CompDrumLure), "BecomeVisible");
        private static readonly MethodInfo pinEnsure = AccessTools.Method(typeof(RM_MapComponent_PinnedSun), "EnsureEventState");

        public static int ApplyCount;
        public static string LastApplyError;

        public static void ApplyNow()
        {
            ApplyCount++;
            try
            {
                RM_SandSwimRemainderStartup.ApplyRumble(Rumble);
                EndOurSustainers();
                ApplySwimGround();
                if (Current.Game == null || Find.Maps == null) return;
                foreach (Map map in Find.Maps.ToList())
                {
                    ApplyMap(map);
                }
                lastPale = PaleGround;
                lastTop = RockTop;
                LastApplyError = null;
            }
            catch (Exception e)
            {
                LastApplyError = e.ToString();
                Log.Error("[Stillsand] applying the settings failed: " + e);
            }
        }

        private static bool lastPale = true, lastTop = true;

        private static TerrainDef deepSand;
        public static TerrainDef DeepSand => deepSand ?? (deepSand = DefDatabase<TerrainDef>.GetNamedSilentFail("RM_DeepSand"));
        public static int swimGroundDefs;

        /// <summary>Firm sand is safe from below: our swimmers' swim ground is the deep sand alone. Set on the defs
        /// (the engine reads it there); off, the list is cleared and the engine's default (all sand) holds.</summary>
        private static void ApplySwimGround()
        {
            if (Content == null || DeepSand == null) return;
            swimGroundDefs = 0;
            foreach (ThingDef d in DefDatabase<ThingDef>.AllDefsListForReading)
            {
                if (!Ours(d)) continue;
                RM_SandSwimExtension ext = d.GetModExtension<RM_SandSwimExtension>();
                if (ext == null) continue;
                if (FirmSandSafe)
                {
                    if (ext.swimTerrains == null || ext.swimTerrains.Count != 1 || ext.swimTerrains[0] != DeepSand)
                        ext.swimTerrains = new List<TerrainDef> { DeepSand };
                }
                else if (ext.swimTerrains != null && ext.swimTerrains.Count == 1 && ext.swimTerrains[0] == DeepSand)
                {
                    ext.swimTerrains = null;
                }
                swimGroundDefs++;
            }
        }

        private static void ApplyMap(Map map)
        {
            // the look of the ground is mesh only: ask for a rebuild when the switch has moved
            if (PaleGround != lastPale && IsStillsand(map) && map.mapDrawer != null)
            {
                try { map.mapDrawer.WholeMapChanged((ulong)MapMeshFlagDefOf.Terrain | (ulong)MapMeshFlagDefOf.Sand); }
                catch (Exception) { /* sections not built yet */ }
            }

            if (RockTop != lastTop && IsStillsand(map) && map.mapDrawer != null)
            {
                try { map.mapDrawer.WholeMapChanged((ulong)MapMeshFlagDefOf.FogOfWar); }
                catch (Exception) { /* sections not built yet */ }
            }

            // The dune gale switched off: a gale that blows stops, without its aftermath (nothing is uncovered, nothing
            // sown). Pawns it already took stay held by FlowWorks' taken-by-land service and still come back.
            List<GameCondition> conds = DuneGale ? null : map.gameConditionManager?.ActiveConditions;
            if (conds != null)
            {
                foreach (GameCondition gc in conds.ToList())
                {
                    if (!Ours(gc.def) || gc.Permanent) continue;
                    RM_GameCondition_DuneGale.endQuietly = true;
                    try { gc.End(); }
                    finally { RM_GameCondition_DuneGale.endQuietly = false; }
                }
            }

            List<Pawn> pawns = map.mapPawns.AllPawnsSpawned.ToList();
            bool stillsand = IsStillsand(map);
            foreach (Pawn p in pawns)
            {
                if (!Ours(p.def)) continue;
                RM_CompSandSwim swim = p.GetComp<RM_CompSandSwim>();
                if (swim != null)
                {
                    if (!Swimmers && swim.Submerged) swimSurface?.Invoke(swim, new object[] { p, false });
                    if (!Swimmers || !Rumble) swimEndRumble?.Invoke(swim, null);
                }
                RM_CompDrumLure lure = p.GetComp<RM_CompDrumLure>();
                if (lure != null && !Drums)
                {
                    if (lureTarget?.GetValue(lure) is Pawn victim && victim.Spawned && victim.jobs != null
                        && victim.CurJobDef == JobDefOf.Goto)
                    {
                        victim.jobs.EndCurrentJob(JobCondition.InterruptForced); // the walk the drum forced on it
                    }
                    lureClear?.Invoke(lure, new object[] { true });
                    lureVisible?.Invoke(lure, new object[] { p });
                }
                RM_Comp_ShadowCaster caster = p.GetComp<RM_Comp_ShadowCaster>();
                if (caster != null && caster.CastsMovingShade)
                {
                    RM_MapComponent_ShadeGrid grid = RM_MapComponent_ShadeGrid.For(map);
                    if (GiantShade) grid?.RegisterMovingCaster(p);
                    else grid?.UnregisterMovingCaster(p);
                }
            }

            if (stillsand && !Drums)
            {
                // A lure hediff left on any pawn here (its drummer gone): take it off.
                foreach (Pawn p in pawns)
                {
                    RemoveHediffNamed(p, "RM_DrumLureLured");
                    if (Ours(p.def)) RemoveHediffNamed(p, "RM_DrumLureSubmersion");
                }
            }

            if (stillsand)
            {
                // The pinned sky and the one-sun shade: re-resolve now rather than at the next coarse refresh.
                RM_MapComponent_PinnedSun pin = RM_MapComponent_PinnedSun.For(map);
                if (pin != null) pinEnsure?.Invoke(pin, null);
                RM_MapComponent_ShadeGrid.For(map)?.Recompute();
            }

            // A held cave lets go of what it froze (rot resumes) the moment its switch is off.
            RM_MapComponent_PreciousCave cave = map.GetComponent<RM_MapComponent_PreciousCave>();
            if (cave != null && cave.hasCave && !CaveKeeps) RM_CavePreservation.Scan(cave);
        }

        private static void RemoveHediffNamed(Pawn p, string defName)
        {
            if (p?.health?.hediffSet == null) return;
            HediffDef d = DefDatabase<HediffDef>.GetNamedSilentFail(defName);
            if (d == null) return;
            Hediff h = p.health.hediffSet.GetFirstHediffOfDef(d);
            if (h == null) return;
            if (defName == "RM_DrumLureSubmersion") p.GetInvisibilityComp()?.BecomeVisible(instant: true);
            p.health.RemoveHediff(h);
        }

        /// <summary>The switch a live sustainer of ours belongs to, or null when the sound is not ours.</summary>
        public static bool? SoundAllowed(SoundDef def)
        {
            if (def == null || !Ours(def)) return null;
            switch (def.defName)
            {
                case "RM_CaveDrip":
                case "RM_Stillsand_Wind_Open":
                case "RM_Stillsand_Wind_Rock":
                case "RM_Stillsand_Wind_Sand":
                case "RM_Stillsand_Wind_Cloth":
                case "RM_Stillsand_SandFall": return WindAndSand;
                case "RM_SandSwimRumble": return Rumble && Swimmers;
                case "RM_BoneHarp": return BoneHarp;
                case "RM_DuneSong": return SingingDunes && Master;
                default: return Master;
            }
        }

        private static void EndOurSustainers()
        {
            List<Sustainer> all = Find.SoundRoot?.sustainerManager?.AllSustainers;
            if (all == null) return;
            foreach (Sustainer s in all.ToList())
            {
                if (s != null && !s.Ended && SoundAllowed(s.def) == false) s.End();
            }
        }
    }

    /// <summary>Applies the switches once on every game start and load (maps are loaded by then).</summary>
    public class RM_GameComponent_StillsandScope : GameComponent
    {
        public RM_GameComponent_StillsandScope(Game game)
        {
            // made once for each game, before its first tick
            RM_StillsandShadeSeek.ResetAll();
            RM_StillsandSwimRules.ResetAll();
        }

        public override void LoadedGame() { RM_StillsandScope.ApplyNow(); }

        public override void StartedNewGame() { RM_StillsandScope.ApplyNow(); }
    }
}
