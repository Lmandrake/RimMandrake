// A fire that can be lit again and again (dev and walks, 0.2.0): a small marker building that holds a recipe of what stands
// round it and what burns, and sets it all up afresh at a press. Its ThingDef lives in a disposable test mod; Ignition ships
// the class only, as it ships its other fixtures' classes.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Text;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Ignition
{
    /// <summary>Recipe: steps split by ';'. thing:DEF[:STUFF[:COUNT]]@dx,dz[,w,h] · terrain:DEF@dx,dz[,w,h] ·
    /// pawn:KIND[:SPLASHKIND|-[:lying]]@dx,dz · fire[:SIZE[:plain]]@dx,dz[,w,h] · boom:PROJECTILE@dx,dz (it bursts there) · burn@dx,dz (sets the creature there alight).</summary>
    public class RM_FireStation : Building
    {
        public string recipe = "", title = "";
        public int reach = 3;
        private readonly List<(IntVec3 c, ThingDef shell)> booms = new List<(IntVec3 c, ThingDef shell)>();
        private List<Pawn> actors = new List<Pawn>();

        public override void DrawGUIOverlay() => GenMapUI.DrawThingLabel(this, LabelNoCount, Color.white);
        public override string LabelNoCount => string.IsNullOrEmpty(title) ? base.LabelNoCount : title;

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref recipe, "recipe", "");
            Scribe_Values.Look(ref title, "title", "");
            Scribe_Values.Look(ref reach, "reach", 3);
            Scribe_Collections.Look(ref actors, "actors", LookMode.Reference);
            if (Scribe.mode == LoadSaveMode.PostLoadInit) { if (actors == null) actors = new List<Pawn>(); actors.RemoveAll(a => a == null); }
        }

        public override IEnumerable<Gizmo> GetGizmos()
        {
            foreach (Gizmo g in base.GetGizmos()) yield return g;
            yield return new Command_Action { defaultLabel = "Light this fire again", defaultDesc = "Sets this station up afresh and lights it.",
                icon = ContentFinder<Texture2D>.Get(RM_FireKindDraw.Folder + "Hearth/FireA"), action = () => Run(true) };
            yield return new Command_Action { defaultLabel = "Light ALL fires again", defaultDesc = "Sets every station on this map up afresh and lights them together.",
                icon = ContentFinder<Texture2D>.Get(RM_FireKindDraw.Folder + "Chemfuel/FireA"), action = () => RM_FireStations.RunAll(Map, true) };
            yield return new Command_Action { defaultLabel = "Put it out, set it up", defaultDesc = "Sets this station up afresh without fire.",
                icon = ContentFinder<Texture2D>.Get(RM_FireKindDraw.Folder + "Hearth/FireC"), action = () => Run(false) };
        }

        private IEnumerable<IntVec3> Cells() => CellRect.CenteredOn(Position, reach).ClipInsideMap(Map).Cells;

        public string Run(bool light)
        {
            Map map = Map;
            RM_IgnitionMapComponent m = RM_IgnitionMapComponent.Of(map);
            foreach (Pawn a in actors.ToList()) if (a != null && !a.Destroyed) { a.Corpse?.Destroy(); if (!a.Destroyed) a.Destroy(); }
            actors.Clear();
            foreach (IntVec3 c in Cells())
            {
                foreach (Thing t in c.GetThingList(map).ToList())
                    if (t != this && !(t is Pawn p && (p.IsColonist || p.Faction == Faction.OfPlayer)) && !(t is RM_FireStation)
                        && t.def.category != ThingCategory.Mote && t.def.defName.IndexOf("Sign", StringComparison.OrdinalIgnoreCase) < 0 && t.def.destroyable && !t.Destroyed)
                        t.Destroy();
                m?.FreshGround(c);
            }
            var fires = new List<(IntVec3 c, float size, bool plain)>();
            var burn = new List<IntVec3>();
            booms.Clear();
            var said = new StringBuilder();
            foreach (string raw in recipe.Split(';'))
            {
                string step = raw.Trim();
                if (step.Length == 0) continue;
                try { Do(step, map, fires, burn); }
                catch (Exception e) { said.Append(" [").Append(step).Append(": ").Append(e.Message).Append(']'); }
            }
            if (!light) return "set up " + title + said;
            foreach ((IntVec3 c, float size, bool plain) in fires)
            {
                if (!c.InBounds(map)) continue;
                var f = c.GetFirstThing(map, ThingDefOf.Fire) as Fire;
                if (f == null)
                {
                    f = (Fire)ThingMaker.MakeThing(ThingDefOf.Fire);
                    f.fireSize = size;
                    CompRM_IgnitionFireKind.Of(f).plainLook = plain;
                    GenSpawn.Spawn(f, c, map, Rot4.North);
                }
            }
            foreach ((IntVec3 c, ThingDef shell) in booms)
                GenExplosion.DoExplosion(c, map, shell.projectile.explosionRadius, shell.projectile.damageDef, null, projectile: shell,
                    postExplosionSpawnThingDef: shell.projectile.postExplosionSpawnThingDef, postExplosionSpawnChance: shell.projectile.postExplosionSpawnChance, preExplosionSpawnThingDef: shell.projectile.preExplosionSpawnThingDef, preExplosionSpawnChance: shell.projectile.preExplosionSpawnChance);
            foreach (IntVec3 c in burn) c.GetFirstPawn(map)?.TryAttachFire(0.3f, null);
            return "lit " + title + " fires=" + fires.Count + said;
        }

        private void Do(string step, Map map, List<(IntVec3, float, bool)> fires, List<IntVec3> burn)
        {
            string[] at = step.Split('@');
            string[] what = at[0].Split(':');
            int[] n = at[1].Split(',').Select(x => int.Parse(x.Trim(), CultureInfo.InvariantCulture)).ToArray();
            int w = n.Length > 2 ? n[2] : 1, h = n.Length > 3 ? n[3] : 1;
            string A(int i) => what.Length > i && what[i].Length > 0 ? what[i] : null;
            for (int z = 0; z < h; z++)
                for (int x = 0; x < w; x++)
                {
                    IntVec3 c = Position + new IntVec3(n[0] + x, 0, n[1] + z);
                    if (!c.InBounds(map)) continue;
                    switch (what[0])
                    {
                        case "terrain": map.terrainGrid.SetTerrain(c, Def<TerrainDef>(A(1))); break;
                        case "fire": fires.Add((c, A(1) != null ? float.Parse(A(1), CultureInfo.InvariantCulture) : 0.5f, A(2) == "plain")); break;
                        case "burn": burn.Add(c); break;
                        case "boom": booms.Add((c, Def<ThingDef>(A(1)))); break;
                        case "pawn":
                            Pawn p = PawnGenerator.GeneratePawn(new PawnGenerationRequest(Def<PawnKindDef>(A(1)), null, forceGenerateNewPawn: true));
                            GenSpawn.Spawn(p, c, map, Rot4.South);
                            actors.Add(p);
                            if (A(2) != null && A(2) != "-") RM_IgnitionFireKinds.Splash(p, A(2), 1f);
                            if (A(3) == "lying") p.health.AddHediff(HediffDefOf.Anesthetic);
                            break;
                        case "thing":
                            ThingDef d = Def<ThingDef>(A(1));
                            if (d.category == ThingCategory.Filth) { FilthMaker.TryMakeFilth(c, map, d); break; }
                            Thing t = ThingMaker.MakeThing(d, A(2) != null ? Def<ThingDef>(A(2)) : d.MadeFromStuff ? GenStuff.DefaultStuffFor(d) : null);
                            if (A(3) != null) t.stackCount = Math.Min(d.stackLimit, int.Parse(A(3)));
                            if (t is Plant plant) plant.Growth = 1f;
                            if (d.CanHaveFaction && d.building != null) t.SetFactionDirect(Faction.OfPlayer);
                            GenSpawn.Spawn(t, c, map, Rot4.South, WipeMode.Vanish);
                            t.TryGetComp<CompRefuelable>()?.Refuel(1000f);
                            if (d.category == ThingCategory.Item) t.SetForbidden(true, false);
                            break;
                        default: throw new ArgumentException("no such step");
                    }
                }
        }

        private static T Def<T>(string name) where T : Def, new() =>
            DefDatabase<T>.GetNamedSilentFail(name ?? "") ?? throw new ArgumentException("no " + typeof(T).Name + " " + name);
    }

    public partial class RM_IgnitionMapComponent
    {
        /// <summary>The cell forgets its last fire and its wetness (a fixture sets it up afresh).</summary>
        internal void FreshGround(IntVec3 c)
        {
            if (!c.InBounds(map)) return;
            int i = Idx(c);
            fireEdge?.Extinguish(C2(c));
            burnedTick[i] = -1;
            litTick[i] = -1;
            wetness[i] = 0f;
            violentSoak.Remove(i);
            if (ashDepth != null) ashDepth[i] = 0f;
        }
    }

    /// <summary>Dev reads and calls (bridge static_call; one string argument).</summary>
    public static class RM_FireStations
    {
        /// <summary>"x~z~reach~title~recipe": puts a station up (ThingDef RM_TestFireStation of the test mod).</summary>
        public static string Place(string arg)
        {
            string[] a = arg.Split(new[] { '~' }, 5);
            Map map = Find.CurrentMap;
            var c = new IntVec3(int.Parse(a[0]), 0, int.Parse(a[1]));
            foreach (Thing old in c.GetThingList(map).Where(t => t is RM_FireStation).ToList()) old.Destroy();
            ThingDef d = DefDatabase<ThingDef>.GetNamedSilentFail("RM_TestFireStation");
            if (d == null) return "ERROR the test mod is not loaded";
            var s = (RM_FireStation)ThingMaker.MakeThing(d);
            s.reach = int.Parse(a[2]); s.title = a[3]; s.recipe = a[4];
            s.SetFactionDirect(Faction.OfPlayer);
            GenSpawn.Spawn(s, c, map, Rot4.North, WipeMode.Vanish);
            return s.Run(false);
        }

        /// <summary>"all" or a title: light it.</summary>
        public static string Light(string title) => Each(title, true);
        public static string SetUp(string title) => Each(title, false);

        private static string Each(string title, bool light)
        {
            var sb = new StringBuilder();
            foreach (RM_FireStation s in Find.CurrentMap.listerThings.AllThings.OfType<RM_FireStation>().ToList())
                if (title.Trim() == "all" || s.title == title.Trim()) sb.Append(s.Run(light)).Append('\n');
            return sb.Length == 0 ? "no station " + title : sb.ToString();
        }

        public static void RunAll(Map map, bool light)
        {
            foreach (RM_FireStation s in map.listerThings.AllThings.OfType<RM_FireStation>().ToList()) s.Run(light);
        }

        /// <summary>Every kind and what a rule says of it, or the defs of one kind: "Wood".</summary>
        public static string Census(string only) => RM_FireKindOf.Census(only);

        /// <summary>"x,z,w,h": each fire in the rect: cell, kind, size, drawn cells, light, heat field, ticks alight.</summary>
        public static string Fires(string rect)
        {
            int[] n = rect.Split(',').Select(int.Parse).ToArray();
            Map map = Find.CurrentMap;
            RM_IgnitionMapComponent m = RM_IgnitionMapComponent.Of(map);
            var sb = new StringBuilder();
            foreach (IntVec3 c in new CellRect(n[0], n[1], n[2], n[3]).ClipInsideMap(map))
                foreach (Thing t in c.GetThingList(map))
                    if (t is Fire f)
                    {
                        CompRM_IgnitionFireKind k = CompRM_IgnitionFireKind.Of(f);
                        var glow = f.GetComp<CompGlower>();
                        sb.Append(c.x).Append(',').Append(c.z).Append(' ').Append(k.kind).Append(f.parent != null ? " on " + f.parent.LabelShort : "")
                          .Append(" size=").Append(f.fireSize.ToString("0.00", CultureInfo.InvariantCulture))
                          .Append(" drawn=").Append(RM_FireKindKernel.DrawnSize(k.Profile, f.fireSize, f.parent is Pawn p ? p.BodySize : 1.0).ToString("0.00", CultureInfo.InvariantCulture))
                          .Append(" light=").Append(glow.GlowRadius.ToString("0.0", CultureInfo.InvariantCulture)).Append('/').Append(glow.GlowColor.r).Append(',').Append(glow.GlowColor.g).Append(',').Append(glow.GlowColor.b)
                          .Append(" heat=").Append(m.sourceHeat[m.Idx(c)].ToString("0.00", CultureInfo.InvariantCulture))
                          .Append(" age=").Append(f.TicksSinceSpawn).Append('\n');
                    }
            return "changes=" + CompRM_IgnitionFireKind.KindChanges + " drawn=" + RM_FireKindDraw.DrawnLastFrame + " great=" + RM_FireKindDraw.GreatLastFrame + "\n" + sb;
        }

        /// <summary>"field=value": sets one of Ignition's settings and gives standing fires their light again (not saved).</summary>
        public static string Set(string arg)
        {
            string[] a = arg.Split('=');
            var f = typeof(RM_IgnitionSettings).GetField(a[0].Trim());
            if (f == null) return "no field " + a[0];
            f.SetValue(null, Convert.ChangeType(a[1].Trim(), f.FieldType, CultureInfo.InvariantCulture));
            RM_IgnitionMapComponent.Of(Find.CurrentMap)?.RefreshFireLights();
            return a[0].Trim() + "=" + f.GetValue(null);
        }

        public static string Splash(string arg)
        {
            string[] a = arg.Split('~');   // ThingID~kind
            Pawn p = Find.CurrentMap.mapPawns.AllPawnsSpawned.FirstOrDefault(x => x.ThingID == a[0]);
            return p == null ? "no pawn" : "splash " + RM_IgnitionFireKinds.Splash(p, a[1], 1f);
        }
    }
}
