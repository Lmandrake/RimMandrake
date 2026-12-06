using System.Linq;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.GimmeSomeSlack.Aerial
{
    /// <summary>On every anchor def: hidden from the architect menu while aerial lines are switched off; while placing,
    /// the range ring and a preview line to the anchor auto-link would choose (design 2.4).</summary>
    public class PlaceWorker_AerialRange : PlaceWorker
    {
        // PIPE_POLE_SWITCH_DECIDE_HOSTAGE_TO_WIRES: each kind's own switch (a pipe pole is FlowWorks', not the power master's)
        public override bool IsBuildDesignatorVisible(BuildableDef def) => AerialLineProfiles.KindOn(AerialLineProfiles.KindOf(def as ThingDef));

        public override void DrawGhost(ThingDef def, IntVec3 center, Rot4 rot, Color ghostCol, Thing thing = null)
        {
            Map map = Find.CurrentMap;
            if (map == null) return;
            AerialLineKind kind = AerialLineProfiles.KindOf(def);   // phase 4: a pipe pole rings and previews at the pipe range
            float range = AerialLineProfiles.RangeFor(kind);
            float r = Mathf.Min(range, GenRadial.MaxRadialPatternRadius - 0.01f);
            GenDraw.DrawRadiusRing(center, r);
            if (!AerialLineProfiles.KindBehaviour(kind, AerialSettings.autoLink)) return;   // the same rule as the real auto-link
            RM_MapComponent_Aerial comp = map.GetComponent<RM_MapComponent_Aerial>();
            if (comp == null) return;
            var self = new AnchorInfo
            {
                Id = -1, X = center.x, Z = center.z, Faction = Faction.OfPlayer.loadID,
                MaxLinks = def.GetModExtension<AerialAnchorExtension>()?.maxLinks ?? 4, Roofed = map.roofGrid.Roofed(center), Kind = kind,
            };
            // C11: the same candidates as the real auto-link: anchors of the look (and kind) this pole will be built in
            ThingStyleDef picked = (Find.DesignatorManager.SelectedDesignator as Designator_Build)?.ThingStyleDefNonPreceptSource;
            var others = comp.AutoLinkCandidates(AerialLineProfiles.LookOfPick(def, picked), null, center, kind);
            int pick = AerialMath.AutoLinkPick(self, others.Select(o => o.Info()).ToList(), range);
            if (pick < 0) return;
            CompAerialAnchor o2 = others.First(o => o.thingIDNumber == pick);
            float y = AltitudeLayer.MetaOverlays.AltitudeFor();
            GenDraw.DrawLineBetween(new Vector3(center.x + 0.5f, y, center.z + 0.5f), new Vector3(o2.Position.x + 0.5f, y, o2.Position.z + 0.5f), SimpleColor.White, 0.08f);
        }
    }

    /// <summary>The power-tap clamp must bite another faction's transmitter (conduit, battery, generator ...) on a
    /// cardinal side. Hidden from the architect menu when taps or aerial lines are switched off.</summary>
    public class PlaceWorker_PowerTap : PlaceWorker
    {
        public override bool IsBuildDesignatorVisible(BuildableDef def) => AerialSettings.enabled && AerialSettings.tapsEnabled;

        public override AcceptanceReport AllowsPlacing(BuildableDef checkingDef, IntVec3 loc, Rot4 rot, Map map, Thing thingToIgnore = null, Thing thing = null)
        {
            if (!AerialSettings.tapsEnabled) return "Power taps are switched off in Mod Settings.";
            foreach (IntVec3 c in GenAdj.CellsAdjacentCardinal(loc, rot, IntVec2.One))
            {
                if (!c.InBounds(map)) continue;
                Building tr = c.GetTransmitter(map);
                if (tr != null && tr.Faction != Faction.OfPlayer && tr.PowerComp?.PowerNet != null) return AcceptanceReport.WasAccepted;
            }
            return "Must bite someone else's power line: place it next to another faction's conduit or power building.";
        }
    }

    /// <summary>GSS 0.4.0 (bars shock_floor_laid_like_floor, new_switches_plain_default_on): hides the shock floor from
    /// the architect build menu when Shock floors is switched off in Mod Settings.</summary>
    public class PlaceWorker_ShockFloor : PlaceWorker
    {
        public override bool IsBuildDesignatorVisible(BuildableDef def) => ShockRule.ShockFloorInBuildMenu(AerialSettings.shockFloorsEnabled);

        public override AcceptanceReport AllowsPlacing(BuildableDef checkingDef, IntVec3 loc, Rot4 rot, Map map, Thing thingToIgnore = null, Thing thing = null)
        {
            if (!ShockRule.ShockFloorInBuildMenu(AerialSettings.shockFloorsEnabled))
                return "Shock floors are switched off in Mod Settings.";
            return AcceptanceReport.WasAccepted;
        }
    }
}
