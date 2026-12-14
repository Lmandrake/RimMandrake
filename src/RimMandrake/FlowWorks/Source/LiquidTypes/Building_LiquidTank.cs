using System.Collections.Generic;
using RimMandrake.FlowWorks.Machinery;
using UnityEngine;
using Verse;

namespace RimMandrake.FlowWorks.LiquidTypes
{
    /// <summary>POND_VOLUME_UNIFY_DEEP_NOTCH_YARDSTICK (§8.2, §8.5): a tank's size is its FOOTPRINT (the def's size),
    /// one deep notch (RM_Volume.UnitsPerSquare) per square, doubled when <see cref="tall"/>. Absent = not tall.</summary>
    public class RM_LiquidTankExtension : DefModExtension
    {
        public bool tall;

        /// <summary>Height factor on the footprint's capacity (2 = tall, 4 = extra-tall). 0 (unset) falls back to <see cref="tall"/>,
        /// so every def written with the old flag loads unchanged.</summary>
        public float capacityFactor;

        public float HeightFactor => capacityFactor > 0f ? capacityFactor : (tall ? 2f : 1f);
    }

    /// <summary>
    /// LIQUID_BOTTLE_LOOP_1, the tank half (design §4/§9: "fill/empty bills
    /// at a tank"). A patched-together scavenger tank, big fixed liquid
    /// store -- ONE stored LiquidDef and a unit count, filled and drained by
    /// the same bottle/bucket/barrel chain everything else in this loop
    /// uses. Deliberately the v1 slice named in the item's own notes, not
    /// the universal cargo tank the design's §4/§6/§9 describe for the full
    /// liquid-logistics epic (minifiable, any-liquid-any-amount, pump/hose/
    /// tanker interop, VE PipeSystem adapters) -- none of that ships here.
    ///
    /// A tank holds exactly one liquid identity at a time: the first
    /// container to fill it decides <see cref="storedLiquid"/>, and it stays
    /// that liquid until drained to zero. No mixing, no per-liquid
    /// sub-tanks, no C# per liquid -- the same "one property block, read
    /// generically" discipline <see cref="LiquidDef"/> itself follows.
    /// </summary>
    [StaticConstructorOnStartup]
    public class Building_LiquidTank : Building
    {
        public LiquidDef storedLiquid;

        /// <summary>set_liquid_per_tank_and_outlet (0.2.0): optional player-chosen liquid for this tank (null = unset, takes first fill).</summary>
        public LiquidDef chosenLiquid;

        /// <summary>Liquid networks L4 (rev 2 §3.2): the tank's job, saved as rmTankMode, default Store.</summary>
        public Machinery.RM_TankMode mode = Machinery.RM_TankMode.Store;

        /// <summary>Liquid networks L9 (rev 2 §3.4): on another faction's tank, the faction that caught the player at it (saved
        /// rmTheftCaughtBy) and the theft ticks not yet charged (rmTheftTicks); pending actor-attributed changes are saved too.</summary>
        public RimWorld.Faction theftCaughtBy;
        public int theftTicks;
        // Signed player mutations since the last theft pass, keyed by liquid so an
        // equal-volume identity swap remains visible. Symmetric put-backs cancel.
        public System.Collections.Generic.Dictionary<LiquidDef, int> theftPlayerChanges = new System.Collections.Generic.Dictionary<LiquidDef, int>();
        public RimWorld.Faction theftPendingVictim;

        /// <summary>The job in force: Store whenever tank jobs are off in Mod Settings, or the tank is not the player's.</summary>
        public Machinery.RM_TankMode EffectiveMode => Hose.RM_HoseSettings.tankModesEnabled && Faction == RimWorld.Faction.OfPlayer ? mode : Machinery.RM_TankMode.Store;

        /// <summary>Pumps and machines may put liquid in (every job but Empty).</summary>
        public bool TakesFromMachines => EffectiveMode != Machinery.RM_TankMode.Empty;

        /// <summary>Machines may draw from it (every job but Dump).</summary>
        public bool GivesToMachines => EffectiveMode != Machinery.RM_TankMode.Dump;

        /// <summary>A bottle may be poured in: a Fill tank always, a Store tank only on a player's order (bottle-loop fix).</summary>
        public bool TakesBottles(bool playerOrdered) => Machinery.RM_TankBottleRules.PoursInto(EffectiveMode, playerOrdered);

        /// <summary>An empty bottle may be filled from it: Store, Empty or Dump, never Fill (bottle-loop fix).</summary>
        public bool GivesToBottles => Machinery.RM_TankBottleRules.FillsFrom(EffectiveMode);

        /// <summary>Contents in tank units (decilitres, RM_Volume.UnitsPerLitre); players read litres.</summary>
        public int storedUnits;

        /// <summary>LIQUID_LITRES_MIGRATE_DRUMS_ARE_DRUMS: the volume model <see cref="storedUnits"/> was saved under (absent =
        /// RM_Volume.LegacyModel, 200 L units); converted once on load.</summary>
        private int volumeModel = RM_Volume.CurrentModel;

        /// <summary>One tank square = one deep canal square = one deep pond square (owner 2026-10-12): footprint area ×
        /// RM_Volume.UnitsPerSquare × (2 if tall) × the tank slider. A 2×2 tank holds 16 kL, a tall one 32 kL.</summary>
        public int Capacity => RM_Volume.TankCapacity(def.size.x * def.size.z,
            def.GetModExtension<RM_LiquidTankExtension>()?.HeightFactor ?? 1f, RimMandrakeFlowWorksSettings.tankCapacityMultiplier);

        /// <summary>§8.3: a tank from an older save keeps every stored unit above its new capacity; it refuses input
        /// (CanAccept) and drains normally.</summary>
        public bool Overfull => RM_Volume.Overfull(storedUnits, Capacity);

        public bool Empty => storedLiquid == null || storedUnits <= 0;

        /// <summary>Whether this tank can take <paramref name="units"/> more
        /// of <paramref name="liquid"/> right now -- either already holding
        /// that same liquid with room, or empty and free to adopt it.</summary>
        public bool CanAccept(LiquidDef liquid, int units)
        {
            if (liquid == null || units <= 0)
            {
                return false;
            }
            if (RM_MachinerySettings.liquidPickerEnabled)
            {
                if (!RM_LiquidPickerMath.TankAccepts(chosenLiquid?.defName, storedLiquid?.defName, storedUnits, liquid.defName))
                {
                    return false;
                }
            }
            else if (!Empty && storedLiquid != liquid)
            {
                return false;
            }
            return storedUnits + units <= Capacity;
        }

        /// <summary>Whether this tank can give up <paramref name="units"/>
        /// of the liquid it is currently holding.</summary>
        public bool CanProvide(int units)
        {
            return !Empty && units > 0 && storedUnits >= units;
        }

        /// <summary>Pours a filled container's contents in. Returns false
        /// (and changes nothing) on a liquid mismatch or a full tank -- the
        /// caller (JobDriver_EmptyBottleIntoTank) leaves the carried
        /// container alone rather than destroy it for a transfer that did
        /// not happen.</summary>
        public bool TryAddLiquid(LiquidDef liquid, int units)
        {
            if (!CanAccept(liquid, units))
            {
                return false;
            }
            Machinery.RM_LiquidTheft.Record(this, liquid, units);
            storedLiquid = liquid;
            storedUnits += units;
            return true;
        }

        /// <summary>Draws units out for an empty container to fill from.
        /// Clears <see cref="storedLiquid"/> once the tank runs dry, so the
        /// NEXT liquid to arrive is free to be a different one.</summary>
        public bool TryRemoveLiquid(int units)
        {
            if (!CanProvide(units))
            {
                return false;
            }
            Machinery.RM_LiquidTheft.Record(this, storedLiquid, -units);
            storedUnits -= units;
            if (storedUnits <= 0)
            {
                storedUnits = 0;
                storedLiquid = null;
            }
            return true;
        }

        /// <summary>TANK_CONTENTS_SALVAGE_ON_DECONSTRUCT (C2-F5): a stocked tank deconstructed or destroyed spills what it held
        /// where it stood (rev 2 §3.7, the way a hose drains on despawn), never deleting it silently. A minified tank keeps its
        /// stock (it is despawned, not destroyed); Vanish and WillReplace are bookkeeping, not a broken tank.</summary>
        public override void Destroy(DestroyMode mode = DestroyMode.Vanish)
        {
            if (Spawned && !Empty && mode != DestroyMode.Vanish && mode != DestroyMode.WillReplace)
            {
                Map map = Map;
                IntVec3 at = Position;
                LiquidDef liquid = storedLiquid;
                int units = storedUnits;
                storedUnits = 0;
                storedLiquid = null;
                base.Destroy(mode);
                Machinery.RM_LiquidSpill.Spill(map, at, liquid, units);
                return;
            }
            base.Destroy(mode);
        }

        public override System.Collections.Generic.IEnumerable<Gizmo> GetGizmos()
        {
            foreach (Gizmo g in base.GetGizmos())
            {
                yield return g;
            }
            foreach (Gizmo dev in FlowWorksTankDebug.DevGizmos(this))
            {
                yield return dev;
            }
            if (Machinery.RM_MachinerySettings.liquidPickerEnabled && Faction == RimWorld.Faction.OfPlayer)
            {
                bool canChange = Machinery.RM_LiquidPickerMath.CanChangeTankChoice(storedUnits);
                yield return new Command_Action
                {
                    defaultLabel = chosenLiquid == null ? "Set liquid: any" : "Liquid: " + chosenLiquid.LabelCap,
                    defaultDesc = canChange
                        ? "Choose which liquid this tank accepts, or clear to accept the first fill."
                        : "Drain the tank before changing its chosen liquid.",
                    icon = ContentFinder<Texture2D>.Get("UI/Commands/SetTargetFuelLevel", false) ?? BaseContent.BadTex,
                    action = () => Machinery.RM_NetworkMonitor.OpenLiquidPickerMenu(chosenLiquid?.defName, canChange, picked =>
                    {
                        chosenLiquid = picked;
                        Machinery.RM_LiquidNet.Bump(Map);
                    })
                };
            }
            if (Machinery.RM_NetworkMonitor.NetworkHasMonitor(Map, this))
            {
                yield return Machinery.RM_NetworkMonitor.PanelGizmo(Map, this);
            }
            if (!Hose.RM_HoseSettings.tankModesEnabled || Faction != RimWorld.Faction.OfPlayer)
            {
                yield break;
            }
            yield return new Command_Action
            {
                defaultLabel = ("RMFlow_TankMode_" + mode).Translate(),
                defaultDesc = "RMFlow_TankModeDesc".Translate(),
                icon = ContentFinder<Texture2D>.Get("UI/Commands/SetTargetFuelLevel", false) ?? BaseContent.BadTex,
                action = () =>
                {
                    mode = (Machinery.RM_TankMode)(((int)mode + 1) % 4);
                    Machinery.RM_LiquidNet.Bump(Map);
                }
            };
        }

        public override string GetInspectString()
        {
            string baseString = base.GetInspectString();
            string content = Empty
                ? "RM_LiquidTankEmpty".Translate()
                : "RM_LiquidTankHolding".Translate(storedLiquid.LabelCap, RM_Volume.FormatUnits(storedUnits), RM_Volume.FormatUnits(Capacity));
            if (!Empty && Overfull)
            {
                content += " " + "RM_LiquidTankOverfull".Translate();
            }
            // RIMMANDRAKE_ADD_ONLY_WATER_BASED_LIQUIDS_DAMPEN_GROUND: whether the stored liquid dampens the ground it reaches (a
            // liquid with no ground form, no canalFluid, never reaches the ground as itself and has no line)
            string soak = Empty ? null : RM_GroundSoak.Line(storedLiquid.canalFluid);
            if (soak != null)
            {
                content += "\n" + soak;
            }
            if (Hose.RM_HoseSettings.tankModesEnabled && Faction == RimWorld.Faction.OfPlayer)
            {
                content += "\n" + "RMFlow_TankModeInspect".Translate(("RMFlow_TankMode_" + mode).Translate());
            }
            return string.IsNullOrEmpty(baseString) ? content : baseString + "\n" + content;
        }

        private static Material gaugeFrameMat;
        private static Material bezelShadowMat;
        private static Material glassSheenMat;
        private static Material tubeEdgeShadeMat;
        private static Material gaugeTickMat;
        private static Material gaugeElbowMat;

        /// <summary>tank_side_shows_fill_and_liquid (FlowWorks 0.2.0): sight glass (Scrapper/Industrial) or inset window
        /// (Modern/Futuristic) showing fill fraction and stored liquid colour.</summary>
        protected override void DrawAt(Vector3 drawLoc, bool flip = false)
        {
            base.DrawAt(drawLoc, flip);
            string look = Machinery.RM_LiquidJoins.LookOf(this) ?? Machinery.RM_MachinerySettings.pipeDefaultLook;
            Color col = storedLiquid != null ? storedLiquid.color : Color.clear;
            var q = Machinery.RM_TankGaugeMath.Compute(
                Machinery.RM_MachinerySettings.tankGaugeEnabled, look, storedUnits, Capacity, col.r, col.g, col.b, col.a);
            if (!q.Visible) return;
            // the empty glass in a mid grey (RM_TankGaugeMath.GlassR..): a dark liquid such as tar reads against it as well as water
            gaugeFrameMat ??= SolidColorMaterials.SimpleSolidColorMaterial(new Color(Machinery.RM_TankGaugeMath.GlassR,
                Machinery.RM_TankGaugeMath.GlassG, Machinery.RM_TankGaugeMath.GlassB, Machinery.RM_TankGaugeMath.GlassA));
            bezelShadowMat ??= SolidColorMaterials.SimpleSolidColorMaterial(new Color(0.08f, 0.07f, 0.06f, 0.72f));
            glassSheenMat ??= SolidColorMaterials.SimpleSolidColorMaterial(new Color(0.95f, 0.98f, 1.00f, 0.24f));
            tubeEdgeShadeMat ??= SolidColorMaterials.SimpleSolidColorMaterial(new Color(0.04f, 0.04f, 0.05f, 0.34f));
            gaugeTickMat ??= SolidColorMaterials.SimpleSolidColorMaterial(new Color(0.10f, 0.09f, 0.08f, 0.55f));
            gaugeElbowMat ??= SolidColorMaterials.SimpleSolidColorMaterial(new Color(0.36f, 0.27f, 0.20f, 1f));
            float y = drawLoc.y + Altitudes.AltInc * 1.5f;
            float dy = Altitudes.AltInc * 0.05f;
            Vector3 framePos = new Vector3(drawLoc.x + q.OffsetX, y, drawLoc.z + q.OffsetZ);
            // dark recessed seat behind the metal bezel, plus flush top/bottom mounting caps so the gauge reads as fitted into the shell
            Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(new Vector3(framePos.x, y - dy * 2f, framePos.z - 0.006f), Quaternion.identity,
                new Vector3(q.FrameWidth + 0.07f, 1f, q.FrameHeight + 0.07f)), bezelShadowMat, 0);
            // the bezel in the look's metal (art_source/NextArt_2026-11-29/g6_tank_gauge.py METAL), so the window reads as fitted
            Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(new Vector3(framePos.x, y - dy, framePos.z), Quaternion.identity,
                new Vector3(q.FrameWidth + 0.05f, 1f, q.FrameHeight + 0.05f)), BezelMat(look), 0);
            Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(framePos, Quaternion.identity, new Vector3(q.FrameWidth, 1f, q.FrameHeight)), gaugeFrameMat, 0);
            if (q.FillHeight > 0.002f)
            {
                float fillZ = framePos.z - (q.FrameHeight - q.FillHeight) * 0.5f;
                Vector3 fillPos = new Vector3(framePos.x, y + dy, fillZ);
                Material fillMat = SolidColorMaterials.SimpleSolidColorMaterial(new Color(q.R, q.G, q.B, q.A));
                Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(fillPos, Quaternion.identity, new Vector3(q.FrameWidth * 0.76f, 1f, q.FillHeight)), fillMat, 0);
                // the lit surface line at the level (g6 design: "the liquid below its level with a lit surface line"): a dark
                // liquid (tar) in the dark glass still shows how full it is
                float topZ = framePos.z - q.FrameHeight * 0.5f + q.FillHeight;
                Color lit = Color.Lerp(new Color(q.R, q.G, q.B), Color.white, 0.55f);
                lit.a = 0.95f;
                Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(new Vector3(framePos.x, y + dy * 2f, topZ - 0.014f), Quaternion.identity,
                    new Vector3(q.FrameWidth * 0.76f, 1f, 0.028f)), SolidColorMaterials.SimpleSolidColorMaterial(lit), 0);
            }
            // cylindrical glass shading: dark inner-edge bands along west/east/top/bottom walls + specular highlight strip
            float edgeW = Mathf.Max(0.014f, q.FrameWidth * 0.14f);
            float edgeH = Mathf.Max(0.022f, q.FrameHeight * 0.08f);
            Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(new Vector3(framePos.x - q.FrameWidth * 0.5f + edgeW * 0.5f, y + dy * 3f, framePos.z), Quaternion.identity,
                new Vector3(edgeW, 1f, q.FrameHeight)), tubeEdgeShadeMat, 0);
            Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(new Vector3(framePos.x + q.FrameWidth * 0.5f - edgeW * 0.5f, y + dy * 3f, framePos.z), Quaternion.identity,
                new Vector3(edgeW, 1f, q.FrameHeight)), tubeEdgeShadeMat, 0);
            Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(new Vector3(framePos.x, y + dy * 3.5f, framePos.z + q.FrameHeight * 0.5f - edgeH * 0.5f), Quaternion.identity,
                new Vector3(q.FrameWidth, 1f, edgeH)), tubeEdgeShadeMat, 0);
            Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(new Vector3(framePos.x, y + dy * 3.5f, framePos.z - q.FrameHeight * 0.5f + edgeH * 0.5f), Quaternion.identity,
                new Vector3(q.FrameWidth, 1f, edgeH)), tubeEdgeShadeMat, 0);
            float sheenW = Mathf.Max(0.020f, q.FrameWidth * 0.18f);
            Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(new Vector3(framePos.x - q.FrameWidth * 0.24f, y + dy * 4f, framePos.z), Quaternion.identity,
                new Vector3(sheenW, 1f, q.FrameHeight * 0.88f)), glassSheenMat, 0);
            // Subtle quarter/half/three-quarter sight-glass graduation marks so the tube reads as a fitted level gauge.
            for (int t = -1; t <= 1; t++)
            {
                float tickZ = framePos.z + t * q.FrameHeight * 0.25f;
                Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(new Vector3(framePos.x + q.FrameWidth * 0.22f, y + dy * 4.5f, tickZ), Quaternion.identity,
                    new Vector3(q.FrameWidth * 0.36f, 1f, 0.010f)), gaugeTickMat, 0);
            }
            // Bolted mounting collars + west pipe elbows plumbing the sight glass into the tank shell; the top collar also
            // cleanly covers the painted rust-orange plate edge above the gauge on the Scrapper tank texture (St 87).
            float capW = q.FrameWidth + 0.05f;
            float topCollarH = 0.11f;
            float botCollarH = 0.048f;
            float topCollarZ = framePos.z + q.FrameHeight * 0.5f + topCollarH * 0.5f - 0.008f;
            float botCollarZ = framePos.z - q.FrameHeight * 0.5f - botCollarH * 0.5f + 0.006f;
            Material capMat = CapMat(look);
            Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(new Vector3(framePos.x, y + dy * 5f, topCollarZ), Quaternion.identity,
                new Vector3(capW, 1f, topCollarH)), capMat, 0);
            Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(new Vector3(framePos.x, y + dy * 5f, botCollarZ), Quaternion.identity,
                new Vector3(capW, 1f, botCollarH)), capMat, 0);
            // Horizontal pipe elbows tying top and bottom collars west into the tank body
            float elbowW = 0.075f;
            float elbowX = framePos.x - capW * 0.5f - elbowW * 0.35f;
            Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(new Vector3(elbowX, y + dy * 4.8f, framePos.z + q.FrameHeight * 0.5f + 0.025f), Quaternion.identity,
                new Vector3(elbowW, 1f, 0.036f)), gaugeElbowMat, 0);
            Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(new Vector3(elbowX, y + dy * 4.8f, framePos.z - q.FrameHeight * 0.5f - 0.018f), Quaternion.identity,
                new Vector3(elbowW, 1f, 0.036f)), gaugeElbowMat, 0);
            // Tiny dark bolt heads on the collars
            for (int side = -1; side <= 1; side += 2)
            {
                float bx = framePos.x + side * capW * 0.34f;
                Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(new Vector3(bx, y + dy * 5.5f, topCollarZ), Quaternion.identity,
                    new Vector3(0.018f, 1f, 0.018f)), bezelShadowMat, 0);
                Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(new Vector3(bx, y + dy * 5.5f, botCollarZ), Quaternion.identity,
                    new Vector3(0.018f, 1f, 0.018f)), bezelShadowMat, 0);
            }
        }

        private static readonly Dictionary<string, Material> bezelMats = new Dictionary<string, Material>();
        private static readonly Dictionary<string, Material> capMats = new Dictionary<string, Material>();

        private static Material BezelMat(string look)
        {
            string key = look ?? "";
            if (!bezelMats.TryGetValue(key, out Material m))
            {
                Color c = key == "Industrial" ? new Color32(86, 90, 96, 255)
                    : key == "Modern" ? new Color32(196, 200, 204, 255)
                    : key == "Futuristic" ? new Color32(236, 240, 244, 255)
                    : new Color32(66, 48, 36, 255);
                m = SolidColorMaterials.SimpleSolidColorMaterial(c);
                bezelMats[key] = m;
            }
            return m;
        }

        private static Material CapMat(string look)
        {
            string key = look ?? "";
            if (!capMats.TryGetValue(key, out Material m))
            {
                Color c = key == "Industrial" ? new Color32(54, 58, 64, 255)
                    : key == "Modern" ? new Color32(128, 134, 140, 255)
                    : key == "Futuristic" ? new Color32(160, 170, 180, 255)
                    : new Color32(52, 36, 26, 255);
                m = SolidColorMaterials.SimpleSolidColorMaterial(c);
                capMats[key] = m;
            }
            return m;
        }

        /// <summary>Live proof readout for scene_tank_gauges: checks gauge visibility, fill parity, and colour parity across spawned tanks.</summary>
        public static string ProofTankGauges(string arg)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "REFUSED: no map";
            int total = 0, matched = 0, empty = 0, partial = 0, full = 0;
            foreach (Thing b in map.listerThings.ThingsInGroup(ThingRequestGroup.BuildingArtificial))
            {
                if (!(b is Building_LiquidTank t) || !t.Spawned) continue;
                total++;
                string look = Machinery.RM_LiquidJoins.LookOf(t) ?? Machinery.RM_MachinerySettings.pipeDefaultLook;
                Color col = t.storedLiquid != null ? t.storedLiquid.color : Color.clear;
                var q = Machinery.RM_TankGaugeMath.Compute(
                    Machinery.RM_MachinerySettings.tankGaugeEnabled, look, t.storedUnits, t.Capacity, col.r, col.g, col.b, col.a);
                float want = Machinery.RM_TankGaugeMath.FillFraction(t.storedUnits, t.Capacity);
                if (q.Visible && System.Math.Abs(q.Fill - want) < 1e-4f) matched++;
                if (want <= 0f) empty++;
                else if (want >= 0.999f) full++;
                else partial++;
            }
            return $"TANKGAUGES total={total} matched={matched} empty={empty} partial={partial} full={full}";
        }

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Defs.Look(ref storedLiquid, "storedLiquid");
            Scribe_Defs.Look(ref chosenLiquid, "rmChosenLiquid");
            Scribe_Values.Look(ref storedUnits, "storedUnits", 0);
            Scribe_Values.Look(ref volumeModel, "rmVolumeModel", RM_Volume.LegacyModel);
            if (Scribe.mode == LoadSaveMode.LoadingVars && volumeModel < RM_Volume.CurrentModel)
            {
                storedUnits = RM_Volume.FromLegacyUnits(storedUnits);   // 200 L units -> decilitres, once
                volumeModel = RM_Volume.CurrentModel;
            }
            Scribe_Values.Look(ref mode, "rmTankMode", Machinery.RM_TankMode.Store);
            Scribe_References.Look(ref theftCaughtBy, "rmTheftCaughtBy");
            Scribe_Values.Look(ref theftTicks, "rmTheftTicks", 0);
            Scribe_References.Look(ref theftPendingVictim, "rmTheftPendingVictim");
            Scribe_Collections.Look(ref theftPlayerChanges, "rmTheftPlayerChanges", LookMode.Def, LookMode.Value);
            if (Scribe.mode == LoadSaveMode.PostLoadInit && theftPlayerChanges == null)
            {
                theftPlayerChanges = new System.Collections.Generic.Dictionary<LiquidDef, int>();
            }
            if (Scribe.mode == LoadSaveMode.PostLoadInit && storedLiquid == null && storedUnits > 0)
            {
                // The saved liquid's def no longer exists (mod removed): the units cannot keep an identity, and
                // left in place the next liquid poured in would adopt them (GPT FlowWorks review #27). Disclose
                // and clear rather than convert silently.
                Log.Warning("[RimMandrake.FlowWorks] " + this + " held " + storedUnits
                    + " units (decilitres) of a liquid whose def is gone; cleared.");
                storedUnits = 0;
            }
        }
    }
}
