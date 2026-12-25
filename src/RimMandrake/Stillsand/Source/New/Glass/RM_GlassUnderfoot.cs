using System.Collections.Generic;
using System.Text;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.Sound;

namespace RimMandrake.Stillsand
{
    /// <summary>The owner at the walk of 0.2.0: "I walked right over the light-pipe nub and they didn't even flinch."
    /// The living glass (piinnok) shuts before a foot reaches it; the dead glass (the light-pipe nub, a plant) now
    /// answers a step too: it cracks under a walker's weight (a crunch, a puff of grit, a third of its strength), and
    /// the third step breaks it. Only what walks on the sand counts: nothing that flies, swims under it or weighs
    /// less than a small dog.</summary>
    public class RM_MapComponent_GlassUnderfoot : MapComponent
    {
        public const int Interval = 10;
        public const float MinBodySize = 0.5f, CrackDamage = 20f;

        private readonly Dictionary<int, IntVec3> lastCell = new Dictionary<int, IntVec3>();
        private ThingDef nub;
        private bool looked;
        public int cracked, broken;          // probe
        public string last = "none";

        public RM_MapComponent_GlassUnderfoot(Map map) : base(map) { }

        public override void MapComponentTick()
        {
            if (Find.TickManager.TicksGame % Interval != 0 || !RM_StillsandScope.GlassCracks) return;
            if (!looked)
            {
                looked = true;
                nub = DefDatabase<ThingDef>.GetNamedSilentFail("RM_LightPipeNub");
            }
            if (nub == null) return;
            IReadOnlyList<Pawn> pawns = map.mapPawns.AllPawnsSpawned;
            for (int i = pawns.Count - 1; i >= 0; i--)
            {
                Pawn p = pawns[i];
                IntVec3 c = p.Position;
                int id = p.thingIDNumber;
                if (lastCell.TryGetValue(id, out IntVec3 was) && was == c) continue;
                lastCell[id] = c;
                Step(p, c);
            }
            if (lastCell.Count > 400) lastCell.Clear();
        }

        /// <summary>One foot on one cell. True when glass cracked under it.</summary>
        public bool Step(Pawn p, IntVec3 c)
        {
            if (p == null || p.Dead || p.Downed || p.RaceProps == null || p.BodySize < MinBodySize || p.Flying) return false;
            if (!c.InBounds(map)) return false;
            Thing glass = null;
            List<Thing> here = map.thingGrid.ThingsListAtFast(c);
            for (int i = 0; i < here.Count; i++)
            {
                if (here[i].def == nub) { glass = here[i]; break; }
            }
            if (glass == null) return false;
            RimMandrake.CreatureBehaviors.RM_CompSandSwim swim = p.GetComp<RimMandrake.CreatureBehaviors.RM_CompSandSwim>();
            if (swim != null && swim.Submerged) return false;
            Vector3 at = c.ToVector3Shifted();
            FleckMaker.ThrowDustPuffThick(at, map, 0.55f, new Color(0.86f, 0.90f, 0.92f, 0.55f));
            Sound()?.PlayOneShot(new TargetInfo(c, map));
            cracked++;
            int hp = glass.HitPoints - Mathf.RoundToInt(CrackDamage);
            if (hp <= 0)
            {
                broken++;
                last = "broke under " + p.LabelShort + " at " + c;
                glass.Destroy(DestroyMode.KillFinalize);
                FleckMaker.ThrowDustPuffThick(at, map, 0.9f, new Color(0.86f, 0.90f, 0.92f, 0.7f));
            }
            else
            {
                glass.HitPoints = hp;
                last = "cracked under " + p.LabelShort + " at " + c + " hp=" + hp;
            }
            return true;
        }

        private static SoundDef sound;
        private static bool soundLooked;
        private static SoundDef Sound()
        {
            if (!soundLooked)
            {
                soundLooked = true;
                // a stand-in until the glass has a crunch of its own (outbox/art_wanted.md)
                foreach (string n in new[] { "RM_GlassCrunch", "Pawn_Melee_SmallScratch_HitBuilding", "BulletImpact_Ground" })
                {
                    sound = DefDatabase<SoundDef>.GetNamedSilentFail(n);
                    if (sound != null) break;
                }
            }
            return sound;
        }
    }

    public static class RM_GlassProbe
    {
        public static string State(string unused)
        {
            Map map = Find.CurrentMap;
            RM_MapComponent_GlassUnderfoot g = map?.GetComponent<RM_MapComponent_GlassUnderfoot>();
            if (g == null) return "no component";
            ThingDef nub = DefDatabase<ThingDef>.GetNamedSilentFail("RM_LightPipeNub");
            int n = nub == null ? -1 : map.listerThings.ThingsOfDef(nub).Count;
            return new StringBuilder().Append("switch=").Append(RM_StillsandScope.GlassCracks).Append(" nubs=").Append(n)
                .Append(" cracked=").Append(g.cracked).Append(" broken=").Append(g.broken).Append(" last=").Append(g.last).ToString();
        }

        /// <summary>"x,z": what glass lies on the cell, and its strength.</summary>
        public static string At(string arg)
        {
            Map map = Find.CurrentMap;
            string[] a = (arg ?? "").Split(',');
            if (map == null || a.Length < 2 || !int.TryParse(a[0], out int x) || !int.TryParse(a[1], out int z)) return "usage: x,z";
            foreach (Thing t in new IntVec3(x, 0, z).GetThingList(map))
            {
                if (t.def.defName == "RM_LightPipeNub") return "nub hp=" + t.HitPoints + "/" + t.MaxHitPoints;
            }
            return "no nub";
        }
    }
}
