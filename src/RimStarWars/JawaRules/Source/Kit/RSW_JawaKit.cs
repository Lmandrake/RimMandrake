using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using RimWorld;
using RimWorld.Planet;
using UnityEngine;
using Verse;
using Verse.AI;

namespace RimMandrake.StarWars.JawaRules
{
    /// <summary>The choices of one Jawa, resolved.</summary>
    public class JawaLook
    {
        public readonly RSW_JawaPartDef[] parts = new RSW_JawaPartDef[JawaKit.SlotCount];
        public RSW_JawaPartDef this[JawaSlot s] => parts[(int)s];
    }

    public static class JawaKit
    {
        public static readonly int SlotCount = Enum.GetValues(typeof(JawaSlot)).Length;
        private static readonly ConcurrentDictionary<int, JawaLook> looks = new ConcurrentDictionary<int, JawaLook>();
        private static List<RSW_JawaPartDef>[] bySlot;

        public static bool IsJawa(Pawn p) => JawaRulesMod.IsJawa(p);

        public static List<RSW_JawaPartDef> Options(JawaSlot s)
        {
            if (bySlot == null)
            {
                var all = new List<RSW_JawaPartDef>[SlotCount];
                for (int i = 0; i < SlotCount; i++)
                    all[i] = DefDatabase<RSW_JawaPartDef>.AllDefsListForReading.Where(d => (int)d.slot == i).OrderBy(d => d.defName, StringComparer.Ordinal).ToList();
                bySlot = all;
            }
            return bySlot[(int)s];
        }

        public static float Hash01(int seed, int k)
        {
            unchecked
            {
                uint x = (uint)seed * 2654435761u ^ (uint)(k * 40503 + 977);
                x ^= x >> 15; x *= 2246822519u; x ^= x >> 13; x *= 3266489917u; x ^= x >> 16;
                return (x & 0xFFFFFF) / (float)0x1000000;
            }
        }

        private static RSW_JawaPartDef Pick(List<RSW_JawaPartDef> from, float r)
        {
            float sum = 0f;
            for (int i = 0; i < from.Count; i++) sum += from[i].weight;
            if (sum <= 0f) return from.Count > 0 ? from[0] : null;
            r *= sum;
            for (int i = 0; i < from.Count; i++) { r -= from[i].weight; if (r < 0f) return from[i]; }
            return from[from.Count - 1];
        }

        internal static List<RSW_JawaPartDef> Pool(Pawn p, JawaSlot s)
        {
            string kind = p.kindDef?.defName, fac = p.Faction?.def.defName;
            foreach (RSW_JawaTribeDef t in DefDatabase<RSW_JawaTribeDef>.AllDefsListForReading)
            {
                if (!(kind != null && t.pawnKinds.Contains(kind)) && !(fac != null && t.factions.Contains(fac))) continue;
                List<RSW_JawaPartDef> own = t.parts.Where(d => d.slot == s).ToList();
                if (own.Count > 0) return own;
            }
            return Options(s);
        }

        /// <summary>The look of a Jawa: what was picked or kept for him first, then his saved look, then the roll from his id number.</summary>
        public static JawaLook LookOf(Pawn p)
        {
            if (looks.TryGetValue(p.thingIDNumber, out JawaLook l)) return l;
            l = new JawaLook();
            for (int i = 0; i < SlotCount; i++) l.parts[i] = Pick(Pool(p, (JawaSlot)i), Hash01(p.thingIDNumber, i));
            // No plain Jawa: who has no mantle has a strap. The thing slot has no empty choice.
            if (l[JawaSlot.Mantle] == null || l[JawaSlot.Mantle].none)
                if (l[JawaSlot.Strap] == null || l[JawaSlot.Strap].none)
                    l.parts[(int)JawaSlot.Strap] = Pick(Options(JawaSlot.Strap).Where(d => !d.none).ToList(), Hash01(p.thingIDNumber, 91));
            RSW_JawaLookDef saved = SavedLookOf(p);
            if (saved != null) Lay(l, saved.parts);
            List<RSW_JawaPartDef> kept = JawaKitMemory.Instance?.PicksOf(p);
            if (kept != null)
            {
                Lay(l, kept);
                // a founder who got his name after he was made: only the player's own pick stands above his saved cloth and hood
                if (saved != null && !JawaKitMemory.Instance.IsChosen(p)) Lay(l, saved.parts.Where(d => d.slot == JawaSlot.Cloth || d.slot == JawaSlot.Hood).ToList());
            }
            if (statues.TryGetValue(p.thingIDNumber, out List<RSW_JawaPartDef> model)) Lay(l, model);
            looks[p.thingIDNumber] = l;
            return l;
        }

        public static RSW_JawaLookDef SavedLookOf(Pawn p)
        {
            // a baby of the colony who happens to get a founder's name is not his twin
            long start = Find.TickManager?.gameStartAbsTick ?? 0;
            if (start > 0 && p.ageTracker != null && p.ageTracker.BirthAbsTicks > start) return null;
            string name = (p.Name as NameTriple)?.First ?? (p.Name as NameSingle)?.Name;
            return name == null ? null : DefDatabase<RSW_JawaLookDef>.AllDefsListForReading.FirstOrDefault(d => d.pawnName == name);
        }

        /// <summary>A statue draws a stand-in with a number of its own, new at each load: here is the look of the one it was made after.</summary>
        public static readonly ConcurrentDictionary<int, List<RSW_JawaPartDef>> statues = new ConcurrentDictionary<int, List<RSW_JawaPartDef>>();

        private static void Lay(JawaLook l, List<RSW_JawaPartDef> parts)
        {
            foreach (RSW_JawaPartDef d in parts) if (d != null) l.parts[(int)d.slot] = d;
        }

        public static void Forget(Pawn p) { looks.TryRemove(p.thingIDNumber, out _); }
        public static void ForgetAll() { looks.Clear(); }

        /// <summary>The player's choice for one Jawa, kept in the save and shown at once. Nothing but another choice changes it again.</summary>
        public static void SetPart(Pawn p, RSW_JawaPartDef part)
        {
            JawaKitMemory.Instance?.Choose(p, part);
            Forget(p);
            if (part.slot == JawaSlot.Cloth) Paint(p, part.color);
            Redraw(p);
        }

        /// <summary>The robe and the hood he wears take the colour of his cloth, so that the thing and the person agree.</summary>
        private static void Paint(Pawn p, Color c)
        {
            if (p.apparel == null) return;
            foreach (Apparel a in p.apparel.WornApparel) if (IsKit(a.def) && a.TryGetComp<CompColorable>()?.DesiredColor == null) a.SetColor(c, false);
        }

        /// <summary>A robe or a hood of the kit, also one that another mod made for a Jawa (the Armoury's).</summary>
        public static bool IsKit(ThingDef d) => d?.apparel != null && (KindOf(d) == JawaGear.Robe || KindOf(d) == JawaGear.Hood);

        /// <summary>The cloth of the kit that comes nearest to a dye.</summary>
        public static RSW_JawaPartDef NearestCloth(Color c)
        {
            RSW_JawaPartDef best = null; float d = float.MaxValue;
            foreach (RSW_JawaPartDef o in Options(JawaSlot.Cloth))
            {
                float r = o.color.r - c.r, g = o.color.g - c.g, b = o.color.b - c.b, x = r * r + g * g + b * b;
                if (x < d) { d = x; best = o; }
            }
            return best;
        }

        public static void RedrawAll()
        {
            foreach (Pawn p in PawnsFinder.AllMapsCaravansAndTravellingTransporters_Alive) if (p.RaceProps.Humanlike && IsJawa(p)) Redraw(p);
            foreach (Map m in Find.Maps)
                foreach (Thing t in m.listerThings.ThingsInGroup(ThingRequestGroup.Corpse))
                    if (t is Corpse c && c.InnerPawn != null && c.InnerPawn.RaceProps.Humanlike && IsJawa(c.InnerPawn)) Redraw(c.InnerPawn);
        }

        public static void Redraw(Pawn p)
        {
            p.Drawer?.renderer?.SetAllGraphicsDirty();
            PortraitsCache.SetDirty(p);
        }

        // ------------------------------------------------------------------ one rule for each kind of gear
        private static readonly ConcurrentDictionary<ThingDef, JawaGear> kinds = new ConcurrentDictionary<ThingDef, JawaGear>();

        public static JawaGear KindOf(ThingDef d)
        {
            if (kinds.TryGetValue(d, out JawaGear g)) return g;
            g = Sort(d);
            kinds[d] = g;
            return g;
        }

        private static JawaGear Sort(ThingDef d)
        {
            ApparelProperties ap = d.apparel;
            if (d.GetModExtension<RSW_JawaGearRule>() is RSW_JawaGearRule rule) return rule.kind;
            if (ap.layers.Contains(JawaKitDefOf.RSW_JawaRobeLayer)) return JawaGear.Robe;
            if (ap.layers.Contains(JawaKitDefOf.RSW_JawaHoodLayer)) return JawaGear.Hood;
            bool upper = ap.bodyPartGroups.Contains(BodyPartGroupDefOf.UpperHead), full = ap.bodyPartGroups.Contains(BodyPartGroupDefOf.FullHead);
            bool torso = ap.bodyPartGroups.Contains(BodyPartGroupDefOf.Torso);
            if (!torso)
            {
                // a soft hood goes under the Jawa's own hood, never over it (Armoury: hood, simple); one with a mask shows the mask
                if ((upper || full) && NameHas(d, "hood", "cowl") && d.GetStatValueAbstract(StatDefOf.ArmorRating_Sharp, d.MadeFromStuff ? GenStuff.DefaultStuffFor(d) : null) < 0.3f)
                    return NameHas(d, "mask", "respirator", "breather") ? JawaGear.Mask : JawaGear.Under;
                if (upper || full && ap.LastLayer != ApparelLayerDefOf.EyeCover && !NameHas(d, "mask", "respirator", "breather")) return JawaGear.Hat;
                if (full || NameHas(d, "mask", "respirator", "breather")) return JawaGear.Mask;
                if (ap.bodyPartGroups.Contains(BodyPartGroupDefOf.Eyes)) return JawaGear.Goggles;
            }
            if (ap.LastLayer == ApparelLayerDefOf.Belt)
                return ap.wornGraphicData != null && ap.wornGraphicData.renderUtilityAsPack ? JawaGear.Pack : JawaGear.Belt;
            if (!torso) return JawaGear.Under;
            bool shell = ap.layers.Contains(ApparelLayerDefOf.Shell), middle = ap.layers.Contains(ApparelLayerDefOf.Middle);
            if (shell && NameHas(d, "cape", "cloak", "mantle", "poncho")) return JawaGear.Mantle;
            // hard armour: made of no cloth, or of a set metal, and strong against a blade
            float sharp = d.GetStatValueAbstract(StatDefOf.ArmorRating_Sharp, d.MadeFromStuff ? GenStuff.DefaultStuffFor(d) : null);
            if ((shell || middle) && sharp >= 0.3f && !(d.MadeFromStuff && d.stuffCategories.Contains(StuffCategoryDefOf.Fabric))) return JawaGear.Armour;
            return shell ? JawaGear.Bulk : JawaGear.Under;
        }

        private static bool NameHas(ThingDef d, params string[] words)
        {
            string n = (d.defName + " " + d.label).ToLowerInvariant();
            for (int i = 0; i < words.Length; i++) if (n.Contains(words[i])) return true;
            return false;
        }

        public static string ArmourGrade(Apparel a)
        {
            float m = a.def.GetStatValueAbstract(StatDefOf.Mass, a.Stuff);
            return m < 4f ? "Board" : m < 10f ? "Shell" : "Heavy";
        }

        public static bool Wears(Pawn p, JawaGear g)
        {
            if (p.apparel == null) return false;
            List<Apparel> w = p.apparel.WornApparel;
            for (int i = 0; i < w.Count; i++) if (KindOf(w[i].def) == g) return true;
            return false;
        }

        // ------------------------------------------------------------------ the two lights follow the health of each eye
        public enum Light { Whole, Dim, Cracked, Missing }

        public static Light LightOf(Pawn p, bool right)
        {
            HediffSet set = p.health?.hediffSet;
            if (set == null) return Light.Whole;
            string tag = right ? "RightEye" : "LeftEye";
            Light state = Light.Whole;
            List<BodyPartRecord> all = p.RaceProps.body.AllParts;
            for (int i = 0; i < all.Count; i++)
            {
                BodyPartRecord part = all[i];
                if (part.woundAnchorTag != tag || part.def != BodyPartDefOf.Eye) continue;
                if (set.PartIsMissing(part)) return Light.Missing;
                List<Hediff> hs = set.hediffs;
                for (int k = 0; k < hs.Count; k++)
                {
                    if (hs[k].Part != part) continue;
                    if (hs[k] is Hediff_Injury inj && inj.IsPermanent()) { if (state < Light.Cracked) state = Light.Cracked; }
                    else if (hs[k].def.isBad && state < Light.Dim) state = Light.Dim;
                }
            }
            return state;
        }

        // ------------------------------------------------------------------ dressing
        public static void Dress(Pawn p)
        {
            if (p?.apparel == null || p.Dead || !IsJawa(p) || p.DevelopmentalStage.Baby()) return;
            foreach (ThingDef d in new[] { JawaKitDefOf.RSW_JawaRobe, JawaKitDefOf.RSW_JawaHood })
            {
                if (Wears(p, KindOf(d)) || !d.apparel.developmentalStageFilter.Has(p.DevelopmentalStage)) continue;
                var a = (Apparel)ThingMaker.MakeThing(d, ThingDefOf.Cloth);
                a.TryGetComp<CompQuality>()?.SetQuality(QualityCategory.Normal, ArtGenerationContext.Outsider);
                a.SetColor(LookOf(p)[JawaSlot.Cloth].color, false);
                p.apparel.Wear(a, false);
            }
        }

        // ------------------------------------------------------------------ for a test: state in words, and a pick by name
        public static string Describe(Pawn pawn)
        {
            if (pawn == null) return "no pawn";
            if (!IsJawa(pawn)) return pawn.LabelShort + " is no Jawa";
            JawaLook l = LookOf(pawn);
            var sb = new StringBuilder(pawn.LabelShort).Append(':');
            foreach (RSW_JawaPartDef d in l.parts) sb.Append(' ').Append(d?.defName ?? "-");
            sb.Append(" | worn:");
            if (pawn.apparel != null) foreach (Apparel a in pawn.apparel.WornApparel) sb.Append(' ').Append(a.def.defName).Append('=').Append(KindOf(a.def));
            sb.Append(" | lights R=").Append(LightOf(pawn, true)).Append(" L=").Append(LightOf(pawn, false));
            return sb.ToString();
        }

        /// <summary>"RSW_JawaHood_Tall RSW_JawaCloth_Russet": sets those parts.</summary>
        public static string Set(Pawn pawn, string defNames)
        {
            if (pawn == null || !IsJawa(pawn)) return "no Jawa";
            foreach (string n in defNames.Split(new[] { ' ' }, StringSplitOptions.RemoveEmptyEntries))
            {
                RSW_JawaPartDef d = DefDatabase<RSW_JawaPartDef>.GetNamedSilentFail(n);
                if (d == null) return "no part " + n;
                SetPart(pawn, d);
            }
            return Describe(pawn);
        }
    }

    [DefOf]
    public static class JawaKitDefOf
    {
        public static ApparelLayerDef RSW_JawaRobeLayer, RSW_JawaHoodLayer;
        public static ThingDef RSW_JawaRobe, RSW_JawaHood;
        public static JobDef RSW_BeSecond, RSW_CallSecond, RSW_CarryWith, RSW_TakeApart;
        static JawaKitDefOf() { DefOfHelper.EnsureInitializedInCtor(typeof(JawaKitDefOf)); }
    }

    public static class Patch_OrderedHimself
    {
        public static void Postfix(Pawn ___pawn) => JawaKitMemory.Instance?.TakenOver(___pawn);
    }

    /// <summary>Keeps what was picked for a Jawa, keeps clan mates apart, and redraws a Jawa whose lights or sleep changed.</summary>
    public class JawaKitMemory : GameComponent
    {
        public static JawaKitMemory Instance;
        private Dictionary<int, List<RSW_JawaPartDef>> picks = new Dictionary<int, List<RSW_JawaPartDef>>();
        private readonly Dictionary<int, int> seen = new Dictionary<int, int>();

        public JawaKitMemory(Game game) { Instance = this; JawaKit.ForgetAll(); JawaRulesMod.ForgetBorn(); JawaKit.statues.Clear(); RSW_Loads.Reset(); JawaKitProof.NewGame(); }

        /// <summary>What the kit has already done for this save: -1 a save from before the kit, 0 one of 1.3.1 or older, 2 this version.</summary>
        private int made = -1;

        public List<RSW_JawaPartDef> PicksOf(Pawn p) => picks.TryGetValue(p.thingIDNumber, out var l) ? l : null;

        public void Keep(Pawn p, RSW_JawaPartDef part)
        {
            if (!picks.TryGetValue(p.thingIDNumber, out var l)) picks[p.thingIDNumber] = l = new List<RSW_JawaPartDef>();
            l.RemoveAll(d => d == null || d.slot == part.slot);
            l.Add(part);
        }

        // whose cloth or hood the player chose himself: the rule that keeps the clan apart leaves them alone
        private HashSet<int> chosen = new HashSet<int>();

        public bool IsChosen(Pawn p) => chosen.Contains(p.thingIDNumber);

        public void Choose(Pawn p, RSW_JawaPartDef part)
        {
            Keep(p, part);
            if (part.slot != JawaSlot.Cloth && part.slot != JawaSlot.Hood) return;
            // the other half of the pair is what he wears now: it must not change under the player either
            JawaLook l = JawaKit.LookOf(p);
            JawaSlot other = part.slot == JawaSlot.Cloth ? JawaSlot.Hood : JawaSlot.Cloth;
            if (l[other] != null) Keep(p, l[other]);
            chosen.Add(p.thingIDNumber);
        }

        // ------------------------------------------------------------------ who is whose second pair of hands
        private Dictionary<Pawn, Pawn> seconds = new Dictionary<Pawn, Pawn>();
        private List<Pawn> tmpLeads, tmpSeconds;

        /// <summary>Whom the pair itself drafted: the player never asked for that, so it ends with the pair.</summary>
        private HashSet<int> calledUp = new HashSet<int>();
        /// <summary>An order or a draft by the player: from now on it is his.</summary>
        public void TakenOver(Pawn p) { if (calledUp.Count > 0) calledUp.Remove(p.thingIDNumber); }
        private void StandDown(Pawn s)
        {
            if (!calledUp.Remove(s.thingIDNumber) || !s.Spawned || s.Dead || !s.Drafted || SteadiesSomebody(s)) return;
            // another order since then is the player's own: he wants him drafted
            if (s.CurJob != null && s.CurJob.playerForced && s.CurJobDef != JawaKitDefOf.RSW_BeSecond || s.equipment?.Primary != null && RSW_TooBig.Gun(s) != 0 && SecondOf(s) != null) return;
            s.drafter.Drafted = false;
        }

        public Pawn SecondOf(Pawn lead) => lead != null && seconds.TryGetValue(lead, out Pawn s) ? s : null;

        public bool SteadiesSomebody(Pawn p) => seconds.Count > 0 && seconds.ContainsValue(p);

        public void Pair(Pawn lead, Pawn second)
        {
            Pawn old = SecondOf(lead);
            if (second != null) calledUp.Remove(lead.thingIDNumber);     // he calls a second himself: the player leads him now
            seconds.Remove(lead);
            if (old?.CurJobDef == JawaKitDefOf.RSW_BeSecond) old.jobs.EndCurrentJob(JobCondition.InterruptForced);
            if (old != null && old != second) StandDown(old);
            if (second == null) return;
            foreach (Pawn l in seconds.Where(e => e.Value == second).Select(e => e.Key).ToList()) seconds.Remove(l);
            // nobody steadies a gun and needs steadying at once: neither of them would shoot
            if (SecondOf(second) != null) Pair(second, null);
            foreach (Pawn l in seconds.Where(e => e.Value == lead).Select(e => e.Key).ToList()) Pair(l, null);
            if (second.drafter != null && second.RaceProps.IsFlesh && second.IsColonistPlayerControlled && !second.Drafted) { second.drafter.Drafted = true; calledUp.Add(second.thingIDNumber); }
            if (!second.RaceProps.IsFlesh && second.Drafted) second.drafter.Drafted = false;     // a droid helps of its own will, never under orders
            seconds[lead] = second;
            Job job = JobMaker.MakeJob(JawaKitDefOf.RSW_BeSecond, lead);
            job.playerForced = true;
            second.jobs.StartJob(job, JobCondition.InterruptForced, null, false, true, null, JobTag.DraftedOrder);
        }

        /// <summary>A pair ends when one of them is lost or is told to do something else.</summary>
        private void WatchPairs()
        {
            if (seconds.Count == 0) return;
            foreach (Pawn l in seconds.Keys.ToList())
                if (l == null || !l.Spawned || !l.Drafted || RSW_TooBig.Gun(l) == 0 || !RSW_TooBig.CanBeSecond(l, seconds[l]) || seconds[l].CurJobDef != JawaKitDefOf.RSW_BeSecond) Pair(l, null);
        }

        public override void ExposeData()
        {
            Scribe_Collections.Look(ref seconds, "jawaSeconds", LookMode.Reference, LookMode.Reference, ref tmpLeads, ref tmpSeconds);
            if (seconds == null) seconds = new Dictionary<Pawn, Pawn>();
            Scribe_Collections.Look(ref RSW_Loads.pairs, "jawaLoads", LookMode.Deep);
            if (RSW_Loads.pairs == null) RSW_Loads.pairs = new List<RSW_LoadPair>();
            if (Scribe.mode == LoadSaveMode.PostLoadInit) RSW_Loads.pairs.RemoveAll(e => e?.lead == null || e.second == null || e.thing == null);
            Scribe_Collections.Look(ref calledUp, "jawaCalledUp", LookMode.Value);
            if (calledUp == null) calledUp = new HashSet<int>();
            Scribe_Values.Look(ref made, "jawaKitMade", 0, true);
            Scribe_Collections.Look(ref chosen, "jawaChosen", LookMode.Value);
            if (chosen == null) chosen = new HashSet<int>();
            List<int> ids = null; List<string> names = null;
            if (Scribe.mode == LoadSaveMode.Saving)
            {
                ids = picks.Keys.ToList();
                names = ids.Select(i => string.Join(" ", picks[i].Where(d => d != null).Select(d => d.defName))).ToList();
            }
            Scribe_Collections.Look(ref ids, "jawaIds", LookMode.Value);
            Scribe_Collections.Look(ref names, "jawaParts", LookMode.Value);
            if (Scribe.mode == LoadSaveMode.LoadingVars && ids != null && names != null)
            {
                picks.Clear();
                for (int i = 0; i < ids.Count && i < names.Count; i++)
                    picks[ids[i]] = names[i].Split(' ').Select(n => DefDatabase<RSW_JawaPartDef>.GetNamedSilentFail(n)).Where(d => d != null).ToList();
                JawaKit.ForgetAll();
            }
        }

        public override void StartedNewGame() { JawaKit.ForgetAll(); made = 2; }
        public override void LoadedGame()
        {
            if (made < 0)
            {
                // a save from before the kit: its clothing policies do not know the robe and the hood and would strip them, and nobody has any
                foreach (ApparelPolicy o in Current.Game.outfitDatabase.AllOutfits)
                {
                    o.filter.SetAllow(JawaKitDefOf.RSW_JawaRobe, true);
                    o.filter.SetAllow(JawaKitDefOf.RSW_JawaHood, true);
                    if (DefDatabase<ThingDef>.GetNamedSilentFail("RSW_ToolRack") is ThingDef rack) o.filter.SetAllow(rack, true);
                }
                if (RSW_JawaRulesSettings.kitBornDressed)
                    foreach (Map m in Find.Maps) foreach (Pawn p in m.mapPawns.AllPawns.ToList()) if (p.RaceProps.Humanlike) { Settle(p); JawaKit.Dress(p); }
            }
            else if (made < 2)
            {
                // until 1.3.1 the kit marked robe and hood as forced, and nobody ever changed them for better ones
                foreach (Pawn p in PawnsFinder.All_AliveOrDead)
                    if (p.outfits != null && p.apparel != null && JawaKit.IsJawa(p))
                        foreach (Apparel a in p.apparel.WornApparel) if (JawaKit.IsKit(a.def)) p.outfits.forcedHandler.SetForced(a, false);
            }
            made = 2;
            foreach (Pawn p in PawnsFinder.AllMapsCaravansAndTravellingTransporters_Alive)
                if (p.RaceProps.Humanlike && JawaKit.IsJawa(p) && !picks.ContainsKey(p.thingIDNumber) && JawaKit.SavedLookOf(p) == null) { JawaLook l = JawaKit.LookOf(p); Pin(p, l[JawaSlot.Cloth], l[JawaSlot.Hood]); }
        }

        public override void GameComponentTick()
        {
            int t = Find.TickManager.TicksGame;
            if (t % 30 == 0) { Watch(); WatchPairs(); }
            if (t % 60 == 0 && RSW_JawaRulesSettings.tooBigEnabled) RSW_Loads.JoinDraggers();
            if (t % 10 == 0 && RSW_Loads.pairs.Count + RSW_Loads.waiting.Count > 0) RSW_Loads.Watch();
        }

        // drafted small people who are alone with a gun that is too big: the mark of two hands stands over them
        private readonly List<Pawn> alone = new List<Pawn>();
        private static Material markMat;

        public override void GameComponentUpdate()
        {
            if (Current.ProgramState != ProgramState.Playing || Find.CurrentMap == null || !WorldRendererUtility.DrawingMap) return;
            if (RSW_Loads.waiting.Count > 0 || RSW_Loads.pairs.Count > 0) RSW_Loads.DrawMarks(Mark);
            if (alone.Count > 0)
            {
                foreach (Pawn p in alone)
                {
                    if (!p.Spawned || !p.Drafted || p.Map != Find.CurrentMap) continue;
                    Mark(p.DrawPos);
                }
            }
            foreach (KeyValuePair<Pawn, Pawn> e in seconds)
                if (e.Key != null && e.Value != null && e.Key.Spawned && e.Value.Spawned && e.Key.Map == Find.CurrentMap && e.Value.Map == e.Key.Map
                    && (Find.Selector.IsSelected(e.Key) || Find.Selector.IsSelected(e.Value))) GenDraw.DrawLineBetween(e.Key.DrawPos, e.Value.DrawPos, SimpleColor.White);
        }

        private static void Mark(Vector3 over)
        {
            if (markMat == null) markMat = MaterialPool.MatFrom("RSW_JawaKit/Item/Second", ShaderDatabase.MetaOverlay);
            Vector3 at = over + new Vector3(0f, 0f, 0.62f);
            at.y = AltitudeLayer.MetaOverlays.AltitudeFor();
            Graphics.DrawMesh(MeshPool.plane05, at, Quaternion.identity, markMat, 0);
        }

        private void Watch()
        {
            alone.Clear();
            foreach (Map m in Find.Maps)
            {
                IReadOnlyList<Pawn> all = m.mapPawns.AllPawnsSpawned;
                for (int i = 0; i < all.Count; i++)
                {
                    Pawn p = all[i];
                    if (p.Drafted && RSW_TooBig.Gun(p) > 0 && RSW_TooBig.Steadier(p) == null) alone.Add(p);
                    if (!p.RaceProps.Humanlike || !JawaKit.IsJawa(p)) continue;
                    int s = (int)JawaKit.LightOf(p, true) | (int)JawaKit.LightOf(p, false) << 3 | (p.Awake() ? 64 : 0) | (p.InBed() ? 128 : 0) | (int)p.GetPosture() << 8 | (p.Downed ? 1 << 16 : 0);
                    s = Gen.HashCombineInt(s, p.Name?.ToStringFull.GetHashCode() ?? 0);
                    if (seen.TryGetValue(p.thingIDNumber, out int was) && was == s) continue;
                    seen[p.thingIDNumber] = s;
                    JawaKit.Forget(p);            // a founder may get his name after he is made
                    JawaKit.Redraw(p);
                }
            }
        }

        // the pairs of cloth and hood of those who were made last and stand on no map yet: a band is parted among itself
        private readonly Queue<(RSW_JawaPartDef, RSW_JawaPartDef)> lately = new Queue<(RSW_JawaPartDef, RSW_JawaPartDef)>();

        /// <summary>Cloth and hood are written down: a recruit changes his kind with his people, and a new roll would follow the kind.</summary>
        private void Pin(Pawn p, RSW_JawaPartDef cloth, RSW_JawaPartDef hood)
        {
            if (cloth != null) Keep(p, cloth);
            if (hood != null) Keep(p, hood);
            JawaKit.Forget(p);
        }

        /// <summary>When a Jawa is made, before anybody has seen him, he gets a cloth and a hood that no clan mate, no Jawa on a map, no founder and
        /// nobody of his own band has, as long as a free pair is left. After that nothing but the player's pick changes them.</summary>
        public void Settle(Pawn p)
        {
            if (!RSW_JawaRulesSettings.kitClanApart || p == null || !JawaKit.IsJawa(p) || picks.ContainsKey(p.thingIDNumber)) return;
            JawaLook l = JawaKit.LookOf(p);
            var pair = (l[JawaSlot.Cloth], l[JawaSlot.Hood]);
            if (JawaKit.SavedLookOf(p) == null)
            {
                var taken = new HashSet<(RSW_JawaPartDef, RSW_JawaPartDef)>(lately);
                foreach (RSW_JawaLookDef d in DefDatabase<RSW_JawaLookDef>.AllDefsListForReading)
                    taken.Add((d.parts.Find(x => x.slot == JawaSlot.Cloth), d.parts.Find(x => x.slot == JawaSlot.Hood)));
                if (Current.ProgramState != ProgramState.Playing && Find.GameInitData?.startingAndOptionalPawns != null)
                    foreach (Pawn o in Find.GameInitData.startingAndOptionalPawns)
                        if (o != null && o != p && JawaKit.IsJawa(o)) { JawaLook k = JawaKit.LookOf(o); taken.Add((k[JawaSlot.Cloth], k[JawaSlot.Hood])); }
                if (Current.ProgramState == ProgramState.Playing)
                    foreach (Pawn o in PawnsFinder.AllMapsCaravansAndTravellingTransporters_Alive)
                        if (o != p && o.RaceProps.Humanlike && JawaKit.IsJawa(o)) { JawaLook k = JawaKit.LookOf(o); taken.Add((k[JawaSlot.Cloth], k[JawaSlot.Hood])); }
                if (taken.Contains(pair))
                {
                    var free = (from c in JawaKit.Pool(p, JawaSlot.Cloth) where c.weight > 0f from h in JawaKit.Pool(p, JawaSlot.Hood) where h.weight > 0f && !taken.Contains((c, h)) select (c, h)).ToList();
                    // a cloth that nobody wears comes first: colour is what the eye sees from afar
                    var worn = new HashSet<RSW_JawaPartDef>(taken.Select(x => x.Item1));
                    var best = free.Where(x => !worn.Contains(x.c)).ToList();
                    if (best.Count > 0) free = best;
                    if (free.Count > 0)
                    {
                        pair = free[(int)(JawaKit.Hash01(p.thingIDNumber, 77) * free.Count)];
                    }
                }
                Pin(p, pair.Item1, pair.Item2);
            }
            lately.Enqueue(pair);
            while (lately.Count > 16) lately.Dequeue();
        }
    }

    /// <summary>A clothing policy never strips a Jawa of robe or hood, and yet he changes them for better ones: the game asks the same question in both
    /// places, so the answer is "keep it" only while it looks for things to take off.</summary>
    public static class Patch_KeepsHisRobe
    {
        private static bool looking, scoring;
        public static class Look
        {
            public static void Prefix(Pawn pawn) { looking = JawaKit.IsJawa(pawn); }
            public static void Finalizer() { looking = false; scoring = false; }
        }
        public static class Score
        {
            public static void Prefix() { scoring = true; }
            public static void Finalizer() { scoring = false; }
        }
        public static void Postfix(Apparel ap, ref bool __result) { if (__result && looking && !scoring && ap != null && JawaKit.IsKit(ap.def)) __result = false; }
    }

    /// <summary>A dyed robe or hood is seen: the Jawa takes the cloth of the kit that comes nearest to the dye, as a pick of the player.</summary>
    public static class Patch_DyedRobe
    {
        public static void Postfix(CompColorable __instance)
        {
            if (!(__instance.parent is Apparel a) || !JawaKit.IsKit(a.def) || a.Wearer == null || !JawaKit.IsJawa(a.Wearer)) return;
            RSW_JawaPartDef cloth = JawaKit.NearestCloth(__instance.Color);
            if (cloth == null) return;
            JawaKitMemory.Instance?.Choose(a.Wearer, cloth);      // the robe itself keeps the exact dye: people and faiths look at that
            JawaKit.Forget(a.Wearer);
            JawaKit.Redraw(a.Wearer);
        }
    }
}
