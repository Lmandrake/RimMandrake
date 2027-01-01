// The proof type (DESIGN.md "The proof type"; the contract is written above the scenes in validation.py). Every method is static,
// takes string arguments only and returns text, one entry a line. It only reads: it changes nothing in the game, except
// PlantLighterWrecked, which stages the control row of sc_three_looks_rows.
// A thing argument is the thing's id text; the thing is found by the number at its end, so an id read before a repair still names
// the machine after it (the swap keeps the thing id number).
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using PipeSystem;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.WreckedMachines
{
    public static class RM_WreckedMachinesProof
    {
        private static string B(bool b) => b ? "true" : "false";

        private static string F(float f) => f.ToString("0.#####", CultureInfo.InvariantCulture);

        private static string N(Def d) => d != null ? d.defName : "none";

        public static string Loaded()
        {
            Version v = typeof(RM_WreckedMachinesProof).Assembly.GetName().Version;
            return "LOADED version " + v.Major + "." + v.Minor + "." + Math.Max(0, v.Build) + " | lines " + RM_MachineLines.All.Count;
        }

        public static string Machines()
        {
            var sb = new StringBuilder();
            foreach (RM_MachineLineDef l in RM_MachineLines.All)
                sb.Append("MACHINE ").Append(l.key).Append(" | on ").Append(B(RM_MachineLines.IsOn(l)))
                  .Append(" | wrecked ").Append(N(l.wrecked)).Append(" | kludged ").Append(N(l.kludged))
                  .Append(" | refurbished ").Append(N(l.refurbished)).Append(" | original ").Append(N(l.original)).Append('\n');
            return sb.ToString().TrimEnd('\n');
        }

        public static string Settings()
        {
            var sb = new StringBuilder();
            foreach (FieldInfo f in typeof(WreckedMachinesSettings).GetFields(BindingFlags.Public | BindingFlags.Static))
            {
                if (f.IsLiteral || f.IsInitOnly) continue;
                sb.Append("SETTING ").Append(f.Name).Append(" | value ").Append(WreckedMachinesSettings.ValueText(f.Name, f.GetValue(null)))
                  .Append(" | shipped ").Append(WreckedMachinesSettings.ShippedText(f.Name)).Append('\n');
            }
            return sb.ToString().TrimEnd('\n');
        }

        public static string Projects() => ProjectRows(null);

        /// <summary>Project rows from a fresh research tab's getter, including its Harmony filters.</summary>
        public static string VisibleProjects() => ProjectRows(new MainTabWindow_Research().VisibleResearchProjects);

        private static string ProjectRows(List<ResearchProjectDef> visible)
        {
            var sb = new StringBuilder();
            foreach (RM_MachineLineDef l in RM_MachineLines.All)
                for (int step = 1; step <= 2; step++)
                {
                    ResearchProjectDef p = RM_MachineLines.ProjectFor(l, step);
                    if (p != null && (visible == null || visible.Contains(p)))
                        sb.Append("PROJECT ").Append(p.defName).Append(" | line ").Append(l.key).Append(" | step ").Append(step).Append('\n');
                }
            return sb.ToString().TrimEnd('\n');
        }

        /// <summary>The thing whose id number is the digits at the end of `id`: spawned on any map, or inside a minified thing.</summary>
        public static Thing FindThing(string id)
        {
            if (string.IsNullOrEmpty(id) || Find.Maps == null) return null;
            int end = id.Length;
            while (end > 0 && char.IsWhiteSpace(id[end - 1])) end--;
            int start = end;
            while (start > 0 && char.IsDigit(id[start - 1])) start--;
            if (start == end || !int.TryParse(id.Substring(start, end - start), NumberStyles.Integer, CultureInfo.InvariantCulture, out int n))
                return null;
            foreach (Map m in Find.Maps)
                foreach (Thing t in m.listerThings.AllThings)
                {
                    if (t.thingIDNumber == n) return t;
                    if (t is MinifiedThing mt && mt.InnerThing != null && mt.InnerThing.thingIDNumber == n) return mt.InnerThing;
                }
            return null;
        }

        public static string Level(string id)
        {
            Thing t = FindThing(id);
            if (t == null) return "LEVEL none | line none | def none";
            RM_MachineLineDef l = RM_MachineLines.LineOf(t.def, out int level);
            string name = l != null && level >= RM_WreckedMachinesKernel.Wrecked && level <= RM_WreckedMachinesKernel.Refurbished
                ? RM_WreckedMachinesRepair.LevelName(level) : "none";
            return "LEVEL " + name + " | line " + (l != null ? l.key : "none") + " | def " + t.def.defName;
        }

        /// <summary>Walk staging: "id,sessions,fraction" finishes that many study sessions, ends the cooldown, and leaves the next
        /// session that far done, so the last session can end on the owner's walk (review_003 WM3-4).</summary>
        public static string StudyStage(string arg)
        {
            string[] a = (arg ?? "").Split(',');
            CompMachineStudy c = FindThing(a[0])?.TryGetComp<CompMachineStudy>();
            if (c == null) return "STUDY none";
            Pawn any = Find.CurrentMap?.mapPawns.FreeColonistsSpawned.FirstOrFallback();
            int n = a.Length > 1 ? int.Parse(a[1], CultureInfo.InvariantCulture) : 0;
            for (int i = 0; i < n && any != null && !c.Complete; i++) c.OnAnalyzed(any);
            c.cooldownUntil = 0;
            if (a.Length > 2) c.sessionWork = float.Parse(a[2], CultureInfo.InvariantCulture) * c.SessionTotal;
            return "STUDY " + c.CompInspectStringExtra() + " | card " + string.Join("; ", c.SpecialDisplayStats().Select(e => e.LabelCap + " " + e.ValueString)) + " | complete " + c.Complete;
        }

        public static string Repair(string id)
        {
            CompWreckedMachine c = FindThing(id)?.TryGetComp<CompWreckedMachine>();
            return RM_WreckedMachinesRepair.ProofLine(c?.rec);
        }

        /// <summary>review_004 WM4-2: every power comp of the machine: whom it is wired to, its net, power on; and the queue of the
        /// map's power manager. -> "POWER id | connectToPower b | CompPowerTrader wired X net N on b | queued n".</summary>
        public static string Power(string id)
        {
            ThingWithComps t = FindThing(id) as ThingWithComps;
            if (t == null) return "POWER none";
            var parts = new List<string>();
            foreach (ThingComp c in t.AllComps)
            {
                if (!(c is CompPower p)) continue;
                parts.Add(c.GetType().Name + " wired " + (p.connectParent != null ? p.connectParent.parent.ThingID : "none")
                    + " net " + (p.PowerNet != null ? "yes" : "none") + " on " + (p is CompPowerTrader tr ? B(tr.PowerOn) : "-"));
            }
            int queued = -1;
            if (t.Spawned)
            {
                FieldInfo f = typeof(PowerNetManager).GetField("delayedActions", BindingFlags.Instance | BindingFlags.NonPublic);
                if (f?.GetValue(t.Map.powerNetManager) is System.Collections.ICollection q) queued = q.Count;
            }
            return "POWER " + t.ThingID + " | connectToPower " + B(t.def.ConnectToPower) + " | " + string.Join(" ; ", parts)
                + " | queued " + queued;
        }

        /// <summary>Walk staging (review_004 WM4-4): make a staged Jawa whole: missing parts grown back, every bad hediff and sour memory gone.
        /// -> "HEALED id n".</summary>
        public static string Heal(string id)
        {
            Pawn p = FindThing(id) as Pawn;
            if (p?.health == null) return "HEALED none";
            int n = 0;
            foreach (Hediff h in p.health.hediffSet.hediffs.ToList())
            {
                if (!p.health.hediffSet.hediffs.Contains(h)) continue;
                if (h is Hediff_MissingPart && h.Part != null) { p.health.RestorePart(h.Part); n++; }
                else if (h.def.isBad) { p.health.RemoveHediff(h); n++; }
            }
            var mem = p.needs?.mood?.thoughts?.memories;          // staging leaves sour memories (slept on the ground, awful barracks)
            if (mem != null)
                foreach (Thought_Memory m in mem.Memories.ToList())
                    if (m.MoodOffset() < 0f) { mem.RemoveMemory(m); n++; }
            // review_005 / the owner (7:42 PM, a quiet map keeps the crew calm): a walk crew carries no break-prone trait
            // (a Neurotic Jawa at mood 0.34 read "Minor break risk" with +9 of thoughts)
            var traits = p.story?.traits;
            if (traits != null)
                foreach (Trait t in traits.allTraits.ToList())
                {
                    string d = t.def.defName;
                    if (d == "Neurotic" || d == "Pyromaniac" || ((d == "Nerves" || d == "NaturalMood") && t.Degree < 0)) { traits.RemoveTrait(t); n++; }
                }
            return "HEALED " + p.ThingID + " " + n;
        }

        /// <summary>Walk staging (review_004 WM4-4): take every letter off the stack (the debug map's "Area revealed" notes) so
        /// the walk opens on a clean screen. -> "LETTERS removed n".</summary>
        public static string ClearLetters()
        {
            int n = 0;
            foreach (Letter l in Find.LetterStack.LettersListForReading.ToList()) { Find.LetterStack.RemoveLetter(l); n++; }
            return "LETTERS removed " + n;
        }

        /// <summary>Walk staging (the owner, 7:42 PM: a quiet map keeps the crew calm): read, and with an argument set, the
        /// difficulty's colonist mood offset. -> "MOOD offset old -> new | base b | difficulty d".</summary>
        public static string QuietMood(string arg)
        {
            Difficulty d = Find.Storyteller?.difficulty;
            if (d == null) return "MOOD none";
            float old = d.colonistMoodOffset;
            if (!string.IsNullOrEmpty(arg?.Trim()))
            {
                d.colonistMoodOffset = float.Parse(arg.Trim(), CultureInfo.InvariantCulture);
                // a preset difficulty is rebuilt from its def at every load (Storyteller.ExposeData): only the custom one keeps
                // the offset in the save. The values stay the preset's; only the mood offset changes.
                DifficultyDef custom = DefDatabase<DifficultyDef>.AllDefsListForReading.FirstOrDefault(x => x.isCustom);
                if (custom != null) Find.Storyteller.difficultyDef = custom;
            }
            return "MOOD offset " + F(old) + " -> " + F(d.colonistMoodOffset) + " | base " + F(DefDatabase<NeedDef>.GetNamed("Mood").baseLevel)
                + " | difficulty " + (Find.Storyteller.difficultyDef?.defName ?? "custom");
        }

        /// <summary>Walk staging (review_005 WM4-4 remnant): remove every quest of the debug colony (the Archonexus quest's
        /// "Quest available" letter appeared during the walk). -> "QUESTS removed n: names".</summary>
        public static string ClearQuests()
        {
            var gone = new List<string>();
            foreach (Quest q in Find.QuestManager.QuestsListForReading.ToList()) { gone.Add(q.name); q.CleanupQuestParts(); Find.QuestManager.Remove(q); }
            return "QUESTS removed " + gone.Count + ": " + string.Join(", ", gone);
        }

        /// <summary>Walk trial (review_004 WM4-1): one line per colonist: downed, dead, mental state, the worst bad hediff, and the
        /// temperature of the room he stands in. -> "CREW name | id | at x,z | room T | downed b | mental m | worst h s".</summary>
        public static string Crew()
        {
            var lines = new List<string>();
            foreach (Pawn p in PawnsFinder.AllMaps_FreeColonists.Concat(Find.CurrentMap?.mapPawns.AllPawns.Where(x => x.Dead || x.Faction == Faction.OfPlayer && x.RaceProps.Humanlike) ?? Enumerable.Empty<Pawn>()).Distinct())
            {
                Hediff worst = p.health?.hediffSet.hediffs.Where(h => h.def.isBad && !(h is Hediff_MissingPart)).OrderByDescending(h => h.Severity).FirstOrDefault();
                string temp = p.Spawned ? F(p.Position.GetTemperature(p.Map)) : "-";
                lines.Add("CREW " + p.LabelShort + " | " + p.ThingID + " | at " + (p.Spawned ? p.Position.x + "," + p.Position.z : "-")
                    + " | room " + temp + " | downed " + B(p.Downed) + " | dead " + B(p.Dead) + " | mental " + (p.MentalStateDef?.defName ?? "none")
                    + " | worst " + (worst != null ? worst.def.defName + " " + F(worst.Severity) : "none")
                    // review_005 WM5-1: every need and every bad hediff, so the walk trial sees thirst and a coming break
                    + " | needs " + string.Join(",", p.needs?.AllNeeds.Select(n => n.def.defName + " " + F(n.CurLevelPercentage)) ?? Enumerable.Empty<string>())
                    + " | hediffs " + string.Join(",", p.health?.hediffSet.hediffs.Where(h => h.def.isBad && !(h is Hediff_MissingPart)).Select(h => h.def.defName + " " + F(h.Severity)) ?? Enumerable.Empty<string>()));
            }
            foreach (Corpse c in Find.CurrentMap?.listerThings.ThingsInGroup(ThingRequestGroup.Corpse).OfType<Corpse>() ?? Enumerable.Empty<Corpse>())
                if (c.InnerPawn?.Faction == Faction.OfPlayer) lines.Add("CREW " + c.InnerPawn.LabelShort + " | dead true | corpse");
            return string.Join("\n", lines);
        }

        /// <summary>Walk trial: the temperature of the room at each "x,z;x,z" cell. -> "TEMP x,z T ; ...".</summary>
        public static string Temps(string arg)
        {
            Map map = Find.CurrentMap;
            var r = new List<string>();
            foreach (string one in (arg ?? "").Split(';'))
            {
                string[] a = one.Split(',');
                if (a.Length < 2 || map == null) continue;
                var c = new IntVec3(int.Parse(a[0].Trim()), 0, int.Parse(a[1].Trim()));
                r.Add(c.x + "," + c.z + " " + (c.InBounds(map) ? F(c.GetTemperature(map)) : "-"));
            }
            return "TEMP " + string.Join(" ; ", r);
        }

        /// <summary>review_004 WM4-2 probe: the transmitter vanilla would wire this machine to, then one vanilla connect attempt.</summary>
        public static string PowerProbe(string id)
        {
            ThingWithComps t = FindThing(id) as ThingWithComps;
            CompPower p = t?.GetComp<CompPower>();
            if (p == null || !t.Spawned) return "PROBE none";
            CompPower best = PowerConnectionMaker.BestTransmitterForConnector(t.Position, t.Map);
            string before = "best " + (best != null ? best.parent.ThingID + " transNet " + (best.transNet != null ? "yes" : "none") : "none");
            PowerConnectionMaker.TryConnectToAnyPowerNet(p);
            return "PROBE " + before + " | after " + Power(id);
        }

        /// <summary>review_004 WM4-2: order the next repair (if none is open), deliver every material and do all the work, so the
        /// machine is swapped at once through the same DoWork a colonist calls. -> "SWAPPED id def" or "REFUSED why".</summary>
        public static string FinishRepair(string id)
        {
            CompWreckedMachine c = FindThing(id)?.TryGetComp<CompWreckedMachine>();
            if (c == null) return "REFUSED no machine";
            if (!c.Active && !c.GiveOrder()) return "REFUSED order: " + CompWreckedMachine.Reasons(c.Blocks(out var pr, out var nx), pr, nx);
            foreach (string name in c.rec.defs.ToList())
            {
                ThingDef d = DefDatabase<ThingDef>.GetNamedSilentFail(name);
                int miss = RM_WreckedMachinesRepair.Missing(c.rec, name);
                if (d != null && miss > 0) c.Deliver(d, miss);
            }
            Thing n = c.DoWork(1e9f);
            return n != null ? "SWAPPED " + n.ThingID + " " + n.def.defName : "REFUSED no swap | " + RM_WreckedMachinesRepair.ProofLine(c.rec);
        }

        public static string SignalLog()
        {
            return string.Join("\n", RM_LevelLog.Lines);
        }

        /// <summary>What map generation may place now, read from the switches: "PLACE &lt;def&gt; | where &lt;ruin|ordinary&gt;".</summary>
        public static string Placement()
        {
            return string.Join("\n", RM_WreckPlacer.PlacementLines());
        }

        /// <summary>"ROOM true" when the cell x,z of the current map lies in a room of an ancient ruin (the rooms placement reads).</summary>
        public static string InRuinRoom(string xz)
        {
            string[] p = (xz ?? "").Split(',');
            if (p.Length != 2 || !int.TryParse(p[0].Trim(), NumberStyles.Integer, CultureInfo.InvariantCulture, out int x)
                || !int.TryParse(p[1].Trim(), NumberStyles.Integer, CultureInfo.InvariantCulture, out int z))
                return "REFUSED not a cell: " + (xz ?? "");
            Map map = Find.CurrentMap;
            if (map == null) return "REFUSED no current map";
            return "ROOM " + B(RM_WreckPlacer.InRuinRoom(map, new IntVec3(x, 0, z)));
        }

        private static readonly HarmonyLib.AccessTools.FieldRef<Thing, Graphic> GraphicOf =
            HarmonyLib.AccessTools.FieldRefAccess<Thing, Graphic>("graphicInt");

        /// <summary>The control row of sc_three_looks_rows, and the one proof method that changes the game: the first spawned Kludged
        /// machine of <paramref name="line"/> on the current map draws the Wrecked picture of its line in a lighter shade (its colour
        /// times <see cref="PlantLighten"/>), so a reader who tells the levels apart must call that row not told apart. The thing,
        /// its def and its level do not change; only its cached graphic (Thing.graphicInt, read by Thing.DefaultGraphic when the
        /// thing has no style) is replaced, and the map mesh of its cell is redrawn. A reload, or a style on the thing, ends it.
        /// -> "PLANTED &lt;Kludged def&gt; | thing &lt;id&gt; | drawn &lt;Wrecked texPath&gt;", or a REFUSED line that names why.</summary>
        public static string PlantLighterWrecked(string line)
        {
            RM_MachineLineDef l = RM_MachineLines.ByKey(line?.Trim());
            if (l == null) return "REFUSED no machine line " + (line ?? "");
            if (l.kludged == null || l.wrecked?.graphicData == null) return "REFUSED line " + l.key + " has no Kludged def or no Wrecked picture";
            Map map = Find.CurrentMap;
            if (map == null) return "REFUSED no current map";
            Thing k = map.listerThings.ThingsOfDef(l.kludged).FirstOrDefault(t => t.Spawned);
            if (k == null) return "REFUSED no spawned " + l.kludged.defName + " on the current map";
            if (k.StyleDef != null) return "REFUSED " + k.ThingID + " has a style, which draws over the planted picture";
            GraphicData gd = l.wrecked.graphicData;
            Graphic w = gd.Graphic;
            Color c = gd.color;
            Color lighter = new Color(c.r * PlantLighten, c.g * PlantLighten, c.b * PlantLighten, c.a);
            GraphicOf(k) = w.GetColoredVersion(w.Shader, lighter, gd.colorTwo);
            map.mapDrawer.MapMeshDirty(k.Position, MapMeshFlagDefOf.Things);
            return "PLANTED " + l.kludged.defName + " | thing " + k.ThingID + " | drawn " + gd.texPath;
        }

        /// <summary>The planted row's shade: the Wrecked picture's colour times this. Not a tuning of the mod: the control only needs a
        /// shade a reader can see differs from the Wrecked row beside it while it still reads as the Wrecked picture.</summary>
        public const float PlantLighten = 1.35f;

        /// <summary>The applied work speed of a machine against its Original (1). A machine our speed postfix has seen answers the
        /// factor it applied; one it has not seen answers the ratio of its level; anything else answers 1.</summary>
        public static string Speed(string id)
        {
            Thing t = FindThing(id);
            if (t == null) return "SPEED 1";
            return "SPEED " + F(RM_ProcessLists.SpeedFactor(t));
        }

        public static string Onboarding(string line)
        {
            RM_MachineLineDef l = RM_MachineLines.ByKey(line?.Trim());
            if (l == null) return "ROW " + (line ?? "") + " | kludged  | refurbished ";
            RM_ProcessLists.Row(l, out List<string> k, out List<string> r);
            return "ROW " + l.key + " | kludged " + string.Join(",", k) + " | refurbished " + string.Join(",", r);
        }

        /// <summary>What each repair of a line costs now, after the cost sliders: "COST line | step 1|2 | materials def:n,... | work n".
        /// The rows that validation.py's materialCostFactor drive reads.</summary>
        public static string Costs(string line)
        {
            RM_MachineLineDef l = RM_MachineLines.ByKey(line?.Trim());
            if (l == null) return "REFUSED no machine line " + (line ?? "");
            var sb = new StringBuilder();
            for (int step = 1; step <= 2; step++)
                sb.Append("COST ").Append(l.key).Append(" | step ").Append(step).Append(" | materials ")
                  .Append(string.Join(",", RM_MachineLines.StepCost(l, step).Select(c => c.thingDef.defName + ":" + c.count)))
                  .Append(" | work ").Append(F(RM_MachineLines.StepWork(l, step))).Append('\n');
            return sb.ToString().TrimEnd('\n');
        }

        // ── 0.2.0 ──

        /// <summary>The light of a machine now (CompLevelLights.Describe), or "LIGHT none" for a thing with no lights.</summary>
        public static string Light(string id)
        {
            CompLevelLights c = FindThing(id)?.TryGetComp<CompLevelLights>();
            return c == null ? "LIGHT none" : c.Describe();
        }

        /// <summary>The kernel's curve of a style over `seconds` at 10 samples a second, for a seed and channel:
        /// "TRACE style | min | max | mean | below0.15 share | above1 share". Argument: "style,seconds,seed,channel".</summary>
        public static string LightTrace(string arg)
        {
            string[] p = (arg ?? "").Split(',');
            if (p.Length < 2) return "REFUSED want style,seconds[,seed[,channel]]";
            int style = p[0].Trim() == "Gutter" ? RM_WreckedMachinesLights.Gutter : p[0].Trim() == "Surge" ? RM_WreckedMachinesLights.Surge : RM_WreckedMachinesLights.Steady;
            float seconds = float.Parse(p[1], CultureInfo.InvariantCulture);
            int seed = p.Length > 2 ? int.Parse(p[2]) : 1, channel = p.Length > 3 ? int.Parse(p[3]) : 0;
            float min = 9, max = 0, sum = 0; int n = 0, low = 0, high = 0;
            for (float t = 0; t < seconds; t += 0.1f)
            {
                float s = RM_WreckedMachinesLights.Strength(style, RM_WreckedMachinesLights.Working, t, seed, channel, true);
                min = Math.Min(min, s); max = Math.Max(max, s); sum += s; n++;
                if (s < 0.15f) low++;
                if (s > 1.001f) high++;
            }
            return "TRACE " + p[0].Trim() + " | min " + F(min) + " | max " + F(max) + " | mean " + F(sum / Math.Max(1, n))
                + " | low " + F(low / (float)Math.Max(1, n)) + " | high " + F(high / (float)Math.Max(1, n));
        }

        /// <summary>Move the lights' clock on by seconds (a paused game's clock stands still).</summary>
        public static string LightClock(string seconds)
        {
            RM_LightClock.Advance(double.Parse(seconds, CultureInfo.InvariantCulture));
            return "CLOCK " + RM_LightClock.Now.ToString("0.###", CultureInfo.InvariantCulture);
        }

        /// <summary>The current map's wealth after a fresh count, and what was left out of it:
        /// "WEALTH total | buildings | items | relics n | relicBuildings v | relicItems v | switch".</summary>
        public static string Wealth()
        {
            Map map = Find.CurrentMap;
            if (map == null) return "REFUSED no current map";
            map.wealthWatcher.ForceRecount();
            Patch_RelicWealth.Sum(map, out float b, out float i, out int n);
            return "WEALTH total " + F(map.wealthWatcher.WealthTotal) + " | buildings " + F(map.wealthWatcher.WealthBuildings) + " | items "
                + F(map.wealthWatcher.WealthItems) + " | relics " + n + " | relicBuildings " + F(b) + " | relicItems " + F(i)
                + " | switch " + B(WreckedMachinesSettings.relicsOutOfWealth);
        }

        /// <summary>Set one bool setting by name ("name=true|false"), re-derive the defs, and answer the new value. For scenes only.</summary>
        public static string SetSwitch(string arg)
        {
            string[] p = (arg ?? "").Split('=');
            if (p.Length != 2) return "REFUSED want name=true|false";
            FieldInfo f = typeof(WreckedMachinesSettings).GetField(p[0].Trim(), BindingFlags.Public | BindingFlags.Static);
            if (f == null || f.FieldType != typeof(bool)) return "REFUSED no bool setting " + p[0];
            f.SetValue(null, p[1].Trim() == "true");
            WreckedMachinesPatcher.Apply();
            return "SETTING " + f.Name + " | value " + B((bool)f.GetValue(null));
        }

        /// <summary>Switch one machine line on or off ("key=true|false"), as the Mod Settings row does, and re-derive the defs.
        /// -> "LINE key | on true|false". For scenes only.</summary>
        public static string SetLine(string arg)
        {
            string[] p = (arg ?? "").Split('=');
            RM_MachineLineDef line = p.Length == 2 ? RM_MachineLines.All.FirstOrDefault(l => l.key == p[0].Trim()) : null;
            if (line == null) return "REFUSED want key=true|false with a line's key";
            WreckedMachinesSettings.machineLines[line.key] = p[1].Trim() == "true";
            WreckedMachinesPatcher.Apply();
            RM_WreckedMachinesGame.SettingsClosed();
            return "LINE " + line.key + " | on " + B(RM_MachineLines.IsOn(line));
        }

        /// <summary>Set one number setting by name ("name=value") as closing Mod Settings does. For scenes only.</summary>
        public static string SetNumber(string arg)
        {
            string[] p = (arg ?? "").Split('=');
            FieldInfo f = p.Length == 2 ? typeof(WreckedMachinesSettings).GetField(p[0].Trim(), BindingFlags.Public | BindingFlags.Static) : null;
            if (f == null || f.FieldType != typeof(float)) return "REFUSED want name=value of a number setting";
            f.SetValue(null, float.Parse(p[1].Trim(), CultureInfo.InvariantCulture));
            WreckedMachinesPatcher.Apply();
            RM_WreckedMachinesGame.SettingsClosed();
            return "SETTING " + f.Name + " | value " + F((float)f.GetValue(null));
        }

        /// <summary>Test scene only. Put an already minified machine on a new caravan at the colony.</summary>
        public static string PackCaravan(string id)
        {
            var bundle = Find.CurrentMap.listerThings.AllThings.OfType<MinifiedThing>().FirstOrDefault(x => x.InnerThing?.ThingID == id);
            if (bundle == null) return "REFUSED no bundle";
            var pawn = PawnGenerator.GeneratePawn(PawnKindDefOf.Colonist, Faction.OfPlayer);
            var caravan = RimWorld.Planet.CaravanMaker.MakeCaravan(new[] { pawn }, Faction.OfPlayer, Find.CurrentMap.Tile, true);
            bundle.DeSpawn();
            return pawn.inventory.innerContainer.TryAdd(bundle, false) ? "PACKED " + caravan.Label + " " + id : "REFUSED inventory";
        }

        /// <summary>What a machine carries across a repair: its switch, Study order, overclock, each job (def, ticks left of all, load,
        /// repeat, count, paused, current) and an autofarmer's field. Also the current research and one line's projects.</summary>
        public static string Kept(string id)
        {
            var t = (FindThing(id) ?? RM_Jobs.HeldThings().FirstOrDefault(x => x.ThingID == id)) as ThingWithComps;
            if (t == null) return "REFUSED no machine";
            var s = new List<string> { "KEPT " + t.ThingID + " " + t.def.defName + " faction " + (t.Faction?.def.defName ?? "none") };
            CompFlickable flick = t.GetComp<CompFlickable>();
            if (flick != null) s.Add("switch " + B(flick.SwitchIsOn));
            CompMachineStudy study = t.GetComp<CompMachineStudy>();
            if (study != null) s.Add("study " + B(study.studyOn));
            if (t is VanillaFurnitureExpandedFactory.Building_Autofarmer)
                foreach (string f in new[] { "zoneLength", "autoHarvest", "autoSow", "autocycle", "plantDefToGrow", "state" })
                    s.Add(f + " " + HarmonyLib.AccessTools.Field(typeof(VanillaFurnitureExpandedFactory.Building_Autofarmer), f).GetValue(t));
            CompAdvancedResourceProcessor c = t.GetComp<CompAdvancedResourceProcessor>();
            if (c != null)
            {
                s.Add("overclock " + F(c.overclockMultiplier));
                Process now = c.ProcessStack.FirstCanDo;
                foreach (Process j in c.ProcessStack.Processes)
                    s.Add((j == now ? "job* " : "job ") + j.Def.defName + " " + j.tickLeft + "/" + j.ticksOrQualityTicks + " done " + F(j.Progress)
                        + " load " + string.Join("+", j.IngredientsOwners.Select(o => o.Count)) + " " + j.repeatMode?.defName + " " + j.targetCount
                        + " paused " + B((bool)HarmonyLib.AccessTools.Field(typeof(Process), "suspended").GetValue(j)));
            }
            foreach (ResearchProjectDef p in new[] { RM_MachineLines.LineOf(t.def, out _)?.firstProject, RM_MachineLines.LineOf(t.def, out _)?.secondProject })
                if (p != null) s.Add("project " + F(p.ProgressReal) + "/" + F(p.baseCost) + " finished " + B(p.IsFinished));
            foreach (var conv in t.AllComps.Where(x => x.GetType().Name == "CompLiquidConverter"))
                foreach (string field in new[] { "accrued", "totalIn", "totalOut", "pendingCount", "lastInput" })
                    s.Add(field + " " + HarmonyLib.AccessTools.Field(conv.GetType(), field)?.GetValue(conv));
            s.Add("researching " + N(Find.ResearchManager.GetProject()));
            return string.Join(" | ", s);
        }

        /// <summary>For a walk save (review_006 WM4-4): the colony's ideoligion asks for no building any more, and warm clothes for the
        /// whole crew lie forbidden on shelves from "x,z" eastward, so neither alert stands on the owner's screen.</summary>
        public static string QuietAlerts(string arg)
        {
            string[] p = (arg ?? "").Split(',');
            int asked = 0;
            foreach (Ideo ideo in Faction.OfPlayer.ideos.AllIdeos)
                foreach (Precept x in ideo.PreceptsListForReading.Where(x => x is Precept_Building).ToList()) { ideo.RemovePrecept(x); asked++; }
            Map map = Find.CurrentMap; int want = map.mapPawns.FreeColonistsSpawnedCount + 2, laid = 0;
            for (int i = 0; laid < want && i < 12; i++)
            {
                var c = new IntVec3(int.Parse(p[0]) + 2 * i, 0, int.Parse(p[1]));
                ThingDef shelf = DefDatabase<ThingDef>.GetNamed("Shelf");
                var s = (Building_Storage)ThingMaker.MakeThing(shelf, ThingDefOf.Steel);
                s.SetFaction(Faction.OfPlayer); GenSpawn.Spawn(s, c, map, Rot4.North);
                ThingDef parka = DefDatabase<ThingDef>.GetNamed("Apparel_Parka");
                s.settings.filter.SetAllow(parka, true);
                foreach (IntVec3 cell in s.AllSlotCellsList())
                    for (int k = 0; k < 2 && laid < want; k++, laid++)
                    {
                        Thing t = ThingMaker.MakeThing(parka, DefDatabase<ThingDef>.GetNamed("WoolMegasloth"));
                        GenSpawn.Spawn(t, cell, map); t.SetForbidden(true, false);
                    }
            }
            return "QUIET | building wishes taken off " + asked + " | parkas " + laid;
        }

        /// <summary>The walk map: every colonist wears a warm coat of the given stuff. "Need warm clothes" counts what is worn: the base
        /// game's own count of clothes on shelves always comes out 0 (review_007 WM4-4).</summary>
        public static string Dress(string arg)
        {
            var said = new List<string>();
            foreach (Pawn p in Find.CurrentMap.mapPawns.FreeColonistsSpawned)
            {
                var coat = (Apparel)ThingMaker.MakeThing(DefDatabase<ThingDef>.GetNamed("Apparel_Parka"), DefDatabase<ThingDef>.GetNamed(arg.NullOrEmpty() ? "WoolCamel" : arg));
                foreach (Apparel worn in p.apparel.WornApparel.ToList())
                    if (!ApparelUtility.CanWearTogether(worn.def, coat.def, p.RaceProps.body)) { p.apparel.Remove(worn); worn.Destroy(); }
                p.apparel.Wear(coat, false);
                p.outfits?.forcedHandler.SetForced(coat, true);
                said.Add(p.LabelShort + " " + p.GetStatValue(StatDefOf.ComfyTemperatureMin).ToString("F0"));
            }
            return "DRESSED " + string.Join(", ", said);
        }

        /// <summary>The walk map: steam geysers in a rect go ("x0,z0,x1,z1"); the game marks them as not destroyable.</summary>
        public static string NoGeysers(string arg)
        {
            int[] r = arg.Split(',').Select(int.Parse).ToArray(); int n = 0;
            foreach (Thing g in Find.CurrentMap.listerThings.ThingsOfDef(ThingDefOf.SteamGeyser).ToList())
                if (g.Position.x >= r[0] && g.Position.z >= r[1] && g.Position.x < r[2] && g.Position.z < r[3])
                {
                    Thing.allowDestroyNonDestroyable = true;
                    try { g.Destroy(DestroyMode.Vanish); n++; } finally { Thing.allowDestroyNonDestroyable = false; }
                }
            return "GEYSERS gone " + n;
        }

        /// <summary>What a gravship's flight does to a machine: despawned with WillReplace, spawned again. "id[,dx]".</summary>
        public static string Fly(string arg)
        {
            string[] p = (arg ?? "").Split(',');
            Thing t = FindThing(p[0]);
            if (t == null) return "REFUSED no machine";
            Map map = t.Map; IntVec3 at = t.Position; Rot4 rot = t.Rotation;
            if (p.Length > 1) at.x += int.Parse(p[1]);
            t.DeSpawn(DestroyMode.WillReplace);
            GenSpawn.Spawn(t, at, map, rot);
            return "FLOWN " + t.ThingID + " | " + RM_WreckedMachinesRepair.ProofLine(t.TryGetComp<CompWreckedMachine>().rec);
        }

        /// <summary>Set private fields of an autofarmer for a scene: "id,zoneLength=5,autocycle=true,plantDefToGrow=Plant_Corn".</summary>
        public static string SetFarmer(string arg)
        {
            string[] p = (arg ?? "").Split(',');
            if (!(FindThing(p[0]) is VanillaFurnitureExpandedFactory.Building_Autofarmer t)) return "REFUSED no autofarmer " + p[0];
            foreach (string one in p.Skip(1))
            {
                string[] kv = one.Split('=');
                FieldInfo f = HarmonyLib.AccessTools.Field(t.GetType(), kv[0].Trim());
                f.SetValue(t, f.FieldType == typeof(int) ? int.Parse(kv[1]) : f.FieldType == typeof(bool) ? kv[1] == "true"
                    : (object)DefDatabase<ThingDef>.GetNamed(kv[1]));
            }
            return Kept(p[0]);
        }

        /// <summary>Give a machine a bill for a scene: "id,ProcessDefName" (repeat forever). -> "BILL def | processes n".</summary>
        public static string AddProcess(string arg)
        {
            string[] p = (arg ?? "").Split(',');
            if (p.Length != 2) return "REFUSED want id,ProcessDefName";
            var t = FindThing(p[0]) as ThingWithComps;
            CompAdvancedResourceProcessor c = t?.TryGetComp<CompAdvancedResourceProcessor>();
            ProcessDef def = DefDatabase<ProcessDef>.GetNamedSilentFail(p[1].Trim());
            if (c == null || def == null) return "REFUSED no processor on " + p[0] + " or no ProcessDef " + p[1];
            c.ProcessStack.AddProcess(def, t, BillRepeatModeDefOf.Forever);
            return "BILL " + def.defName + " | processes " + c.ProcessStack.Processes.Count;
        }

        /// <summary>Stage many things in one call: Stage's argument, several times, separated by ';'. -> "STAGED n | ids ... | refused ...".</summary>
        public static string StageMany(string arg)
        {
            var ids = new List<string>(); var bad = new List<string>();
            foreach (string one in (arg ?? "").Split(';'))
            {
                if (one.Trim().Length == 0) continue;
                string r;
                try { r = Stage(one.Trim()); } catch (Exception e) { r = "REFUSED " + e.GetType().Name; }
                if (r.StartsWith("SPAWNED ")) ids.Add(r.Substring(8)); else bad.Add(one.Trim() + " (" + r + ")");
            }
            return "STAGED " + ids.Count + " | ids " + string.Join(",", ids) + " | refused " + string.Join(", ", bad);
        }

        /// <summary>Stage one thing for a scene: "defName,x,z[,rot 0-3[,player|none]]" on the current map (god-spawned, the player's
        /// by default). -> "SPAWNED id". For scenes and the walk map only.</summary>
        public static string Stage(string arg)
        {
            string[] p = (arg ?? "").Split(',');
            Map map = Find.CurrentMap;
            if (p.Length < 3 || map == null) return "REFUSED want defName,x,z[,rot[,player|none]] and a map";
            ThingDef def = DefDatabase<ThingDef>.GetNamedSilentFail(p[0].Trim());
            if (def == null) return "REFUSED no ThingDef " + p[0];
            var c = new IntVec3(int.Parse(p[1]), 0, int.Parse(p[2]));
            Rot4 rot = p.Length > 3 && int.Parse(p[3]) >= 0 ? new Rot4(int.Parse(p[3])) : def.defaultPlacingRot;
            if (!def.rotatable) Patch_UprightSpawn.Upright(def, ref c, ref rot);   // 0.2.7: a one-picture thing faces its placing way
            Thing t = ThingMaker.MakeThing(def, def.MadeFromStuff ? GenStuff.DefaultStuffFor(def) : null);
            if (def.CanHaveFaction && !(p.Length > 4 && p[4].Trim() == "none")) t.SetFactionDirect(Faction.OfPlayer);
            t = GenSpawn.Spawn(t, c, map, rot, WipeMode.Vanish);
            return "SPAWNED " + t.ThingID;
        }

        /// <summary>0.2.7: every thing on the current map that a player cannot turn and that does not face its def's placing way
        /// (drawn upside down or sideways). -> "UPSIDE n" then one line per thing.</summary>
        public static string Upside(string arg)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "REFUSED no map";
            var bad = map.listerThings.AllThings.Where(t => t.def.category == ThingCategory.Building && !t.def.rotatable && !(t is Building_Door)
                && t.Rotation != t.def.defaultPlacingRot).ToList();
            var sb = new System.Text.StringBuilder("UPSIDE " + bad.Count);
            foreach (Thing t in bad) sb.Append("\n").Append(t.ThingID).Append(" at ").Append(t.Position).Append(" rot ").Append(t.Rotation.AsInt)
                .Append(" wants ").Append(t.def.defaultPlacingRot.AsInt).Append(" graphic ").Append(t.def.graphicData?.graphicClass?.Name);
            return sb.ToString();
        }

        /// <summary>0.2.7 proof: "on|off" the upright guard (off only to stage a south-facing machine for the old-save check).</summary>
        public static string UprightOff(string arg)
        {
            Patch_UprightSpawn.off = (arg ?? "").Trim() == "on";
            return "UPRIGHT GUARD " + (Patch_UprightSpawn.off ? "OFF" : "ON");
        }

        /// <summary>0.2.7 proof: how the def's graphic is turned at each facing: "defName" -> drawRotated and angle per rot.</summary>
        public static string Angle(string arg)
        {
            ThingDef def = DefDatabase<ThingDef>.GetNamedSilentFail((arg ?? "").Trim());
            if (def?.graphic == null) return "REFUSED no graphic";
            Graphic g = def.graphic;
            return "ANGLE " + def.defName + " | " + g.GetType().Name + " | rotatable " + def.rotatable + " | defaultPlacingRot " + def.defaultPlacingRot.AsInt
                + " | ShouldDrawRotated " + g.ShouldDrawRotated + " | angle N/E/S/W " + string.Join("/", new[] { 0, 1, 2, 3 }.Select(r => g.QuatFromRot(new Rot4(r)).eulerAngles.y.ToString("0")));
        }

        /// <summary>0.2.7 proof: one thing's facing and cells: "thingId" -> rot and occupied rect.</summary>
        public static string Facing(string arg)
        {
            Thing t = Find.CurrentMap?.listerThings.AllThings.FirstOrDefault(x => x.ThingID == (arg ?? "").Trim());
            if (t == null) return "REFUSED no thing " + arg;
            return "FACING " + t.ThingID + " | rot " + t.Rotation.AsInt + " | pos " + t.Position + " | rect " + t.OccupiedRect();
        }

        /// <summary>0.2.7 proof: "thingId,x,z,rot": take the machine up (minified, as an uninstall does) and set it down again the
        /// way a finished install blueprint does (GenSpawn of the inner thing at the blueprint's cell and facing). -> FACING line.</summary>
        public static string Reinstall(string arg)
        {
            string[] p = (arg ?? "").Split(',');
            Map map = Find.CurrentMap;
            Thing t = map?.listerThings.AllThings.FirstOrDefault(x => x.ThingID == p[0].Trim());
            if (t == null || p.Length < 4) return "REFUSED want thingId,x,z,rot";
            MinifiedThing m = t.MakeMinified();
            Thing inner = m.InnerThing; m.InnerThing = null; m.Destroy();
            GenSpawn.Spawn(inner, new IntVec3(int.Parse(p[1]), 0, int.Parse(p[2])), map, new Rot4(int.Parse(p[3])), WipeMode.Vanish);
            return Facing(inner.ThingID);
        }

        public static string LineLabels()
        {
            return string.Join("\n", RM_MachineLines.All.Select(l => "LABEL " + l.key + " | label " + WreckedMachinesSettings.LineLabel(l)));
        }

        /// <summary>For each level def: the MD5 of the texture file the game loads for it from this mod (the first of the path's
        /// single, south and north files that exists), else a hash of the loaded texture's name and size.</summary>
        public static string TextureIds()
        {
            ModContentPack mod = LoadedModManager.RunningModsListForReading
                .FirstOrDefault(m => m.assemblies != null && m.assemblies.loadedAssemblies.Contains(typeof(RM_WreckedMachinesProof).Assembly));
            var sb = new StringBuilder();
            foreach (RM_MachineLineDef l in RM_MachineLines.All)
                foreach (ThingDef d in new[] { l.wrecked, l.kludged, l.refurbished })
                {
                    if (d == null) continue;
                    sb.Append("TEX ").Append(d.defName).Append(" | hash ").Append(TexHash(mod, d)).Append('\n');
                }
            return sb.ToString().TrimEnd('\n');
        }

        private static string TexHash(ModContentPack mod, ThingDef d)
        {
            string path = d.graphicData?.texPath;
            if (path.NullOrEmpty()) return "none";
            if (mod?.foldersToLoadDescendingOrder != null)
                foreach (string folder in mod.foldersToLoadDescendingOrder)
                    foreach (string suffix in new[] { "", "_south", "_north" })
                    {
                        string file = Path.Combine(Path.Combine(folder, "Textures"), path + suffix + ".png");
                        if (!File.Exists(file)) continue;
                        using (MD5 md5 = MD5.Create())
                            return BitConverter.ToString(md5.ComputeHash(File.ReadAllBytes(file))).Replace("-", "").ToLowerInvariant();
                    }
            Texture tex = d.graphic?.MatSingle?.mainTexture;
            if (tex == null) return "none";
            using (MD5 md5 = MD5.Create())
                return "loaded-" + BitConverter.ToString(md5.ComputeHash(Encoding.UTF8.GetBytes(tex.name + ":" + tex.width + "x" + tex.height)))
                    .Replace("-", "").ToLowerInvariant();
        }
    }
}
