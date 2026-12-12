using System.Collections.Generic;
using RimWorld;
using RimMandrake.EnvironmentalHazards;
using UnityEngine;
using Verse;

namespace RimMandrake.LeaningScrub
{
    [StaticConstructorOnStartup]
    public static class RM_RoutineThornRoutes
    {
        private static readonly HediffDef mark = DefDatabase<HediffDef>.GetNamed("RM_SwornSapMarked");
        private static readonly List<ThingDef> thornDefs = FindThornDefs();
        private static List<ThingDef> FindThornDefs()
        {
            var result = new List<ThingDef>();
            foreach(var def in DefDatabase<ThingDef>.AllDefsListForReading)
                if(def.comps != null)
                    foreach(var comp in def.comps)
                        if(comp is RM_CompProperties_MarkedThorns) { result.Add(def); break; }
            return result;
        }
        private static bool HasStand(Map map)
        {
            if(map == null) return false;
            foreach(var def in thornDefs) if(map.listerThings.ThingsOfDef(def).Count > 0) return true;
            return false;
        }
        static RM_RoutineThornRoutes()
        {
            RM_RouteCellFilters.RegisterPawn("leaning-scrub-marked-thorns",
                p => RM_LeaningScrubSettings.modEnabled && HasStand(p.Map) && RM_RouteSettings.enabled && p.Faction == Faction.OfPlayer && !p.Flying && !RM_ExpeditionRoute.Allowed(p),
                (p, map, cell) =>
                {
                    if (!RM_EnvironmentalHazardsSettings.contactVenomEnabled
                        || RM_EnvironmentalHazardsSettings.contactVenomScratchMultiplier <= 0f
                        || RM_EnvironmentalHazardsSettings.hazardDamageMultiplier <= 0f) return false;
                    var thorn = cell.GetPlant(map)?.TryGetComp<RM_CompMarkedThorns>();
                    return thorn != null && thorn.Armed && !thorn.Spares(p);
                },
                p => RM_WindCalendar.On(RM_LeaningScrubSettings.swornSparesMarkedEnabled)
                    && p.health.hediffSet.HasHediff(mark) ? "marked" : "unmarked");
        }
    }
    // Uses existing owned images inspected in version/evidence/healing/range.md.
    // Only the three maxMeshCount=1 stateful forms bind this Plant subclass.
    public class RM_PlantSavedForm : Plant
    {
        public bool ActiveState
        {
            get
            {
                var rear = this.TryGetComp<RM_CompRearing>();
                if (rear != null) return RM_WindCalendar.On(RM_LeaningScrubSettings.rearingEnabled) && rear.Reared;
                var quench = this.TryGetComp<RM_CompQuench>();
                if (quench != null) return !RM_WindCalendar.On(RM_LeaningScrubSettings.quenchEnabled) || quench.Ready;
                return !RM_WindCalendar.On(RM_LeaningScrubSettings.twitcherLashEnabled) || this.TryGetComp<RM_CompLash>().Poised;
            }
        }
        public override Graphic Graphic => GraphicDatabase.Get<Graphic_Single>(
            def.graphicData.texPath + "/" + def.defName + "_" + RM_FormVisualKernel.Variant(def.defName, ActiveState),
            def.graphicData.shaderType.Shader, def.graphicData.drawSize, def.graphicData.color);

        public override void SpawnSetup(Map map, bool respawningAfterLoad)
        {
            base.SpawnSetup(map, respawningAfterLoad);
            map.GetComponent<RM_MapComponent_FormGraphics>().Register(this);
        }
        public override void DeSpawn(DestroyMode mode = DestroyMode.Vanish)
        {
            Map?.GetComponent<RM_MapComponent_FormGraphics>().Deregister(this);
            base.DeSpawn(mode);
        }
        public override void Print(SectionLayer layer)
        {
            if (def.defName != "RM_TwitcherVenomvine" || ActiveState || Position.GetSnowDepth(Map) > .8f)
            { base.Print(layer); return; }
            // The engine's single-plant plane, anchored to its cell, compressed vertically while spent.
            // No def, material or cached Graphic is mutated for neighboring poised plants.
            float size = def.graphicData.drawSize.x * def.plant.visualSizeRange.LerpThroughRange(Growth);
            Vector2 extent = new Vector2(size, size * RM_FormVisualKernel.Height(def.defName, false));
            Vector3 center = this.TrueCenter();
            center.z = Position.z + extent.y / 2f;
            Color32[] colors = new Color32[4];
            PlantUtility.SetWindExposureColors(colors, this);
            Printer_Plane.PrintPlane(layer, center, extent, Graphic.MatSingleFor(this), 0f, false,
                null, colors, .1f, this.HashOffset() % 1024);
        }
    }
    public class RM_MapComponent_FormGraphics : MapComponent
    {
        private readonly Dictionary<RM_PlantSavedForm, bool> states = new Dictionary<RM_PlantSavedForm, bool>();
        private readonly List<RM_PlantSavedForm> changes = new List<RM_PlantSavedForm>();
        public RM_MapComponent_FormGraphics(Map map) : base(map) { }
        public void Register(RM_PlantSavedForm plant) => states[plant] = plant.ActiveState;
        public void Deregister(RM_PlantSavedForm plant) => states.Remove(plant);
        public override void MapComponentTick()
        {
            changes.Clear();
            foreach(var entry in states)
                if(entry.Key.ActiveState != entry.Value) changes.Add(entry.Key);
            foreach(var plant in changes)
            {
                states[plant] = plant.ActiveState;
                map.mapDrawer.MapMeshDirty(plant.Position, MapMeshFlagDefOf.Things);
            }
            changes.Clear();
        }
    }
}
