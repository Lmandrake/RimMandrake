using System.Collections.Generic;
using System.Linq;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Graffiti
{
    // GRAFFITI_PUNK_IDEOLIGION_SCOPE_1 mechanism 1: "A Filth subclass
    // carrying provenance (maker pawn, maker faction, maker ideo, subject,
    // placed tick, placer)." Everything else this item adds - relation-keyed
    // reactions, going-over, scrub protection, tier-A sigil rendering -
    // reads these fields. RM_BaseGraffiti's <thingClass> now names this
    // class instead of plain Filth (Defs/ThingDefs_Graffiti.xml).
    //
    // References are Scribe_References, not Scribe_Deep - maker/subject are
    // Pawns and makerFaction/makerIdeo are Factions/Ideos that already exist
    // elsewhere in the save (Pawn, Faction and Ideo are all
    // ILoadReferenceable - Ideo confirmed via RimSage this pass,
    // RimWorld/Ideo.cs:9 "public class Ideo : IExposable,
    // ILoadReferenceable"). A dead pawn counts as destroyed, and
    // Scribe_References writes "null" for a destroyed thing unless
    // saveDestroyedThings is set (Verse/Scribe_References.cs): every
    // memorial forgot who it was for at its first save (live, pass 10:
    // Lark's memorial to Pell saved rmMarkSubject null, lost Pell's painted
    // face, and Lark painted Pell another). The pawns are kept the way
    // vanilla keeps a relation's: saveDestroyedThings, and a pawn the
    // world has discarded is let go before the save so nothing warns.
    public class Filth_Mark : Filth
    {
        public Pawn maker;
        public Faction makerFaction;
        public Ideo makerIdeo;
        public Pawn subject;
        public int placedTick = -1;

        // GRAFFITI_WALLFACE (owner, by card 2026-10-22: "Q9 → Graffiti floor cell drawn offset facing wall"): the side of the
        // floor cell the wall it was painted on stands (RM_GraffitiKernel.WallSide; Rot4 int, NoWall = none). Read at the
        // first spawn (a mark from an older save has none and reads it then). The paint goes with its wall
        // (RaidExitTagger's sibling WallLossPatch): nothing may hang in the air. Print draws the mark on that wall cell and turned to face it.
        public int wallSide = RM_GraffitiKernel.NoWall;

        // Which of the def's drawings this is, and its pigment, chosen when painted to differ from what's already on this stretch of
        // wall. -1 (an older save's mark): the old pick by thing id.
        public int variant = -1;
        public int pigment;

        // The faction a mark insults; the name of who it's about, for when their body is long gone; who crossed it out.
        public Faction targetFaction;
        public string subjectName;
        public bool defaced;
        public Pawn defacedBy;

        // Who has read this mark and when; which factions' visitors have; how it landed, for anyone who inspects the wall.
        private Dictionary<int, int> readBy = new Dictionary<int, int>();
        private List<int> factionsRead = new List<int>();
        private int angered, amused, moved;
        private bool skipCleanNotice;

        // Owner, 2026-11-07: "Please ensure that a person's art skill goes into the art's effect." The painter's hand, rolled by the game's own
        // quality roll when the mark is made (RM_GraffitiKernel.CraftBeauty, CraftReach, CraftLook). A mark from an older save, or with no
        // maker, has no craft and keeps its def's Beauty.
        public int craft = RM_GraffitiKernel.Normal;
        public bool hasCraft;

        // Paint weathers (RM_GraffitiKernel.WeatherDays): it fades over the last 40% of its life and then is gone. A permanent mark never does:
        // left for the owner's later Luminous Pigments, which make graffiti permanent. weatherStep is the fade drawn now, 0..4.
        public bool permanent;
        internal int weatherStep;

        // Run 2: painted in luminous pigment (the player's luminous order, a colonist's trained hand). It is permanent, much more
        // beautiful (RM_GraffitiKernel.LuminousBeauty) and LuminousDraw glows and glints it. Never true of a mark the colony didn't make.
        public bool luminous;

        // 0.2.3 (review C5): the tick its wall came down for a rebuild in place (a blueprint or frame of a paintable wall on the cell); -1 not held.
        // The mark waits RM_GraffitiKernel.RebuildGraceTicks for the new wall (MapComponent_GraffitiSocial.Weather settles it by HeldMarkFate).
        public int heldTick = -1;
        public IntVec3 WallCell => Position + new Rot4(wallSide).FacingCell;

        /// <summary>Luminous and counted as such: the pigment is on the wall and the switch is on.</summary>
        public bool Luminous => luminous && RM_GraffitiSettings.luminousEnabled;

        // What LuminousDraw needs, gathered when the mark is printed (plain data: Print may run off the main thread).
        internal List<Vector3> glints;
        internal List<Vector3> glowVerts;
        internal List<Vector2> glowUVs;
        internal List<int> glowTris;
        internal Texture2D glowTex;
        internal Color glowColor = Color.white;
        internal Mesh glowMesh;

        /// <summary>On the main thread: the mark's own shape as a mesh, for the glow drawn over it.</summary>
        internal void BuildGlowMesh()
        {
            if (glowVerts == null || glowVerts.Count < 3) return;
            List<Vector3> verts = glowVerts;
            List<Vector2> uvs = glowUVs;
            List<int> tris = glowTris;
            if (verts == null || uvs == null || tris == null || uvs.Count != verts.Count) return;
            Mesh mesh = new Mesh { name = "RM_Graffiti_Glow" };
            mesh.SetVertices(verts);
            mesh.SetUVs(0, uvs);
            mesh.SetTriangles(tris, 0);
            mesh.RecalculateBounds();
            glowMesh = mesh;
        }

        /// <summary>A looks switch changed: everything built from the old look is built again at the next print.</summary>
        internal void LooksChanged()
        {
            sigilMatsBuilt = false;
            glowMesh = null;
        }

        /// <summary>How many of this def's pictures 0.1.0 shipped (ModExtension_Graffiti.secondLooksFrom), 0 when all are.</summary>
        private int OriginalLooks => def.GetModExtension<ModExtension_Graffiti>()?.secondLooksFrom ?? 0;

        /// <summary>The picture this mark shows now, of `pictures`: its own, or an original with second looks off.</summary>
        private int LookShown(int pictures)
        {
            return RM_GraffitiKernel.LookShown(variant, pictures, OriginalLooks, RM_GraffitiSettings.secondLooksEnabled);
        }

        // A reply in paint, painted over the mark it answers: the last word. Whoever it's about may scrub it, cross it out or have it out
        // with the painter, but not paint back (live pass 13: Karen and Lark painted a mockery over each other's every four hours, seven
        // messages in seven hours, and nothing ever ended it).
        public bool lastWord;

        // The share of its drawing's full size this mark was painted at, squeezed into a gap (GraffitiPool.FitFor). Its width on the wall
        // is Width, which every overlap and gap measure uses, so a smaller tag is neither erased nor erasing as if it were full size.
        public float fit = 1f;

        internal float Width => GraffitiPool.WidthOf(def) * fit;

        // Who held this mark dear: readers it moved, a tribute's subject, a mourner. Somebody who scrubs it in a cleaning fit answers to them.
        private List<int> valuedBy = new List<int>();

        // Tier-A rendering cache (design §3.1): built lazily from
        // ModExtension_Graffiti.sigilTierA + sigilFrameTexPath + makerIdeo.
        // Never Scribed - rebuilt from the (Scribed) fields above every
        // load, same as any other Material/Graphic cache in vanilla.
        private Material cachedFrameMat;
        private Material cachedIconMat;
        private Material[] cachedIconCopies;
        private Material cachedHeadMat;
        private bool sigilMatsBuilt;

        /// <summary>Test reads (RM_GraffitiProof, GRAFFITI_V1_LIVE_PROOF_1 A3): the tier-A composite's two materials, null when absent.</summary>
        internal Material ProbeFrameMat => cachedFrameMat;
        internal Material ProbeIconMat => cachedIconMat;

        public override void SpawnSetup(Map map, bool respawningAfterLoad)
        {
            // Before base.SpawnSetup, which registers the mark for the map mesh that Print then builds.
            if (wallSide == RM_GraffitiKernel.NoWall)
            {
                wallSide = ReadWallSide(Position, map);
            }
            base.SpawnSetup(map, respawningAfterLoad);
            // A raider's (or any stranger's) mark is never luminous or permanent, whatever a save or another mod says.
            if (luminous && makerFaction != null && makerFaction != Faction.OfPlayerSilentFail)
            {
                luminous = false;
                permanent = false;
            }
            weatherStep = WeatherStepNow(out _);
            if (placedTick < 0 && !respawningAfterLoad)
            {
                placedTick = Find.TickManager.TicksGame;
            }
            // Materials wait for Print: this can run on the loading thread, and painting an icon needs the main one.
            sigilMatsBuilt = false;
            MapComponent_GraffitiSocial.For(map)?.marks.Add(this);
        }

        /// <summary>Proof read-outs (this process): marks a lifting gravship carried, kept on landing, and lost on landing.</summary>
        public static int ShipCarried, ShipLandedKept, ShipLandedLost;

        /// <summary>0.3.6: a gravship has set this mark down with its wall, maybe turned. The mark looks at its wall again: still on a front
        /// face in view, it stays (with the side as it is now); on a face turned edge-on or away from view, the paint can no longer be seen
        /// and the mark goes quietly, as every other rule here keeps paint only where it shows.</summary>
        public override void PostSwapMap()
        {
            base.PostSwapMap();
            if (!Spawned) return;
            int side = ReadWallSide(Position, Map);
            if (!GraffitiJobUtility.OnFace(Position, Map))
            {
                ShipLandedLost++;
                GraffitiSocial.Trace(def.defName.Replace("RM_Graffiti_", "") + "@" + Position + " no longer on a face in view after the landing (side " + side + "): gone");
                SkipCleanNotice();
                Destroy();
                return;
            }
            ShipLandedKept++;
            if (side != wallSide)
            {
                wallSide = side;
                Map.mapDrawer.MapMeshDirty(Position, MapMeshFlagDefOf.Things, regenAdjacentCells: true, regenAdjacentSections: true);
            }
        }

        public override void DeSpawn(DestroyMode mode = DestroyMode.Vanish)
        {
            MapComponent_GraffitiSocial.For(Map)?.marks.Remove(this);
            base.DeSpawn(mode);
        }

        public override void Destroy(DestroyMode mode = DestroyMode.Vanish)
        {
            if (Spawned && !skipCleanNotice)
            {
                GraffitiSocial.Notify_Cleaned(this);
            }
            if (Spawned) GraffitiSocial.Notify_MockeryGone(this);
            base.Destroy(mode);
        }

        /// <summary>Where the paint is: on the face of its wall, three quarters of a cell on from the floor cell the mark stands on. The
        /// scrub order's icon, the selection bracket, the cleaning dust and its progress bar go to the paint, not the floor before it (live
        /// 2026-11-08: every scrub icon sat on the floor). Print draws from the wall itself and takes only this altitude.</summary>
        public override Vector3 DrawPos
        {
            get
            {
                Vector3 v = base.DrawPos;
                if (wallSide < 0 || wallSide > 3) return v;
                IntVec3 f = new Rot4(wallSide).FacingCell;
                return v + new Vector3(f.x * 0.75f, 0f, f.z * 0.75f);
            }
        }

        /// <summary>This mark is going by another hand than the cleaning job, and that hand tells the story itself.</summary>
        internal void SkipCleanNotice() { skipCleanNotice = true; }

        /// <summary>What this mark says, from its def, or worked out from the kind of mark it is.</summary>
        public RM_Meaning Meaning
        {
            get
            {
                ModExtension_Graffiti ext = def.GetModExtension<ModExtension_Graffiti>();
                if (ext == null) return RM_Meaning.None;
                // A tribute to someone who has died since is their memorial now: nobody is jealous of the dead, and a friend reading it
                // mourns (GPT broaden pass 13, lead 6).
                if (ext.meaning == RM_Meaning.Tribute && subject != null && subject.Dead) return RM_Meaning.Memorial;
                if (ext.meaning != RM_Meaning.None) return ext.meaning;
                if (ext.sigilTierA || !ext.requiresAnyMeme.NullOrEmpty()) return RM_Meaning.Devotion;
                if (ext.category == GraffitiCategory.Mural) return RM_GraffitiKernel.MuralMeaning(hasCraft, craft);
                if (ext.category == GraffitiCategory.Jest && ext.form != GraffitiForm.Scrawl) return RM_Meaning.Jest;
                return RM_Meaning.None;
            }
        }

        public string SubjectName => subject?.LabelShort ?? subjectName ?? "someone";

        internal bool ReadyToBeRead(Pawn viewer, int now)
        {
            return !readBy.TryGetValue(viewer.thingIDNumber, out int last) || now - last >= RM_GraffitiKernel.ReadAgainTicks;
        }

        /// <summary>Has this pawn never read this mark? Opinion and grudges come only from the first reading.</summary>
        internal bool FirstReadBy(Pawn viewer) { return !readBy.ContainsKey(viewer.thingIDNumber); }

        internal void NoteValued(Pawn p) { if (p != null && !valuedBy.Contains(p.thingIDNumber)) valuedBy.Add(p.thingIDNumber); }

        internal bool ValuedBy(Pawn p) { return p != null && valuedBy.Contains(p.thingIDNumber); }

        /// <summary>How far its meaning reaches, by its maker's hand: a clumsy insult is laughed off and a great one sticks.</summary>
        public float Reach => hasCraft ? RM_GraffitiKernel.CraftReach(craft) : 1f;

        public string CraftLabel => hasCraft ? ((QualityCategory)craft).GetLabel() : null;

        /// <summary>How weathered the mark is drawn and counted now: its last weather step, 0 fresh to 1 gone.</summary>
        internal float Fade => weatherStep * 0.25f;

        /// <summary>The weather step its age has reached (0..4), 0 for a permanent mark or one with no date.</summary>
        internal int WeatherStepNow(out float fade)
        {
            fade = 0f;
            if (placedTick == -1 || !Spawned) return 0;     // -1 is no date; a proof may date a mark back before the game began
            bool permanentNow = RM_GraffitiKernel.PermanentNow(permanent, luminous, RM_GraffitiSettings.luminousEnabled);
            ModExtension_Graffiti ext = def.GetModExtension<ModExtension_Graffiti>();
            float life = RM_GraffitiKernel.WeatherDays(ext?.form ?? GraffitiForm.Scrawl, hasCraft ? craft : RM_GraffitiKernel.Normal, !Map.roofGrid.Roofed(Position), thingIDNumber);
            // Fix pass A-F26: wear is gathered step by step at the rate of the roof over it then (indoor or outdoor life), not the whole age
            // against the roof of this moment: an indoor mark past half its indoor life was "dead" by the outdoor count the moment its roof
            // came off, and roofing a nearly gone outdoor mark drew it fresh again. A mark dated anew (painted, repainted, dated by a proof)
            // starts its wear from its age.
            // 0.2.4 (F3): the wear is kept while the mark is permanent too (it holds), so a luminous mark whose switch goes off weathers from
            // that moment, not all at once for its whole age (live: a weeks-old luminous mark was gone within a day of the switch going off).
            int now = Find.TickManager.TicksGame;
            // 0.3.0: a raider's lure is blood, not paint. While lures are on, its own clock (BloodNow) is its weathering: fresh, it is drawn
            // fresh; gone, it is gone. With lures off it weathers as the paint mark it then is.
            if (RM_GraffitiKernel.LureShown(RM_GraffitiSettings.raiderLuresEnabled, RaiderLure.IsLure(this)))
            {
                float b = BloodNow();
                fade = 1f - b;
                return RM_GraffitiKernel.LureStep(b);     // 0.3.1 (R2): drawn by the same grades its words use
            }
            bloodTick = -1;
            bool reckoned = wear >= 0f && wearBase == placedTick && wearTick >= 0 && wearTick <= now;
            wear = RM_GraffitiKernel.WearNow(permanentNow, permanent, wear, reckoned, (now - placedTick) / (float)GenDate.TicksPerDay,
                reckoned ? (now - wearTick) / (float)GenDate.TicksPerDay : 0f, life);
            wearBase = placedTick;
            wearTick = now;
            if (permanentNow) return 0;
            fade = RM_GraffitiKernel.WeatherFade(wear * life, life);
            return RM_GraffitiKernel.WeatherStep(fade);
        }

        // 0.3.0: a lure's blood, 1 fresh to 0 gone (-1 until first seen); the tick it was last reckoned at (-1: start the clock now); the last
        // tick rain washed it (for "fading rapidly").
        internal float blood = -1f;
        internal int bloodTick = -1;
        internal int washedTick = -1;
        internal int calledTick = -1;     // 0.3.0: the last tick this lure brought its band (a lured raid, or its own call)

        /// <summary>0.3.0: the blood left on this lure now, gathered since the last look at the rate of the weather over it now
        /// (RM_GraffitiKernel.LureRainMult). The Weather pass looks every hour, so the rain of each hour counts for that hour.</summary>
        internal float BloodNow()
        {
            int now = Find.TickManager.TicksGame;
            // 0.3.1 (M4): a lure from before 0.3.0 (no blood saved) starts as old as it is, not fresh with a new pull
            if (blood < 0f) { blood = placedTick >= 0 && placedTick < now ? RM_GraffitiKernel.LureBloodAfter(1f, (now - placedTick) / (float)GenDate.TicksPerDay, 1f) : 1f; bloodTick = now; }
            if (bloodTick < 0 || bloodTick > now) bloodTick = now;
            if (!Spawned || now == bloodTick) return blood;
            float mult = RM_GraffitiKernel.LureRainMult(Map.weatherManager.RainRate, RaiderLure.HarshRain(Map), Map.roofGrid.Roofed(Position));
            if (mult > 1f) washedTick = now;
            blood = RM_GraffitiKernel.LureBloodAfter(blood, (now - bloodTick) / (float)GenDate.TicksPerDay, mult);
            bloodTick = now;
            return blood;
        }

        /// <summary>0.3.0: rain washed this lure lately.</summary>
        internal bool WashedLately => washedTick >= 0 && Find.TickManager.TicksGame - washedTick < RM_GraffitiKernel.LureRapidTicks;

        // A-F26: the share of its life this mark has worn through, gathered at each look (WeatherStepNow); -1 until first worked out.
        private float wear = -1f;
        private int wearTick = -1;
        private int wearBase = int.MinValue;

        // The room counts a mark's beauty on the floor cell it was painted from (CellBeauty ignores whatever stands on a wall's own cell), and
        // under a roof it counts filth at 0.3. This undoes that for craft, so a masterwork is worth its table value indoors and out.
        /// <summary>A raider's blood lure while lures are on (RM_GraffitiKernel.LureShown).</summary>
        internal bool LureShown => RM_GraffitiKernel.LureShown(RM_GraffitiSettings.raiderLuresEnabled, RaiderLure.IsLure(this));

        public override float GetBeauty(bool outside)
        {
            if (!hasCraft && !LureShown) return base.GetBeauty(outside);
            float net = NetBeauty;
            return Spawned && Map.roofGrid.Roofed(Position) ? net / 0.3f : net;
        }

        /// <summary>What this mark does to its cell's beauty, roofs aside: its craft as its form takes it (a scrawl's vandalism costs more:
        /// RM_GraffitiKernel.MarkBeauty), or a crossed-out ruin of it. This is the number the Beauty stat and both inspect lines show, so it
        /// sits on the stat's own grid: Beauty rounds (StatDef roundValue, a banker's round), and a half step left the stat at -10 while the
        /// inspect lines and the room said -9.5 (visit 1 on ArchBig, 2026-12-06, sc_beauty_pair: awful -10 vs -9.5, poor -2 vs -2.5).</summary>
        public float NetBeauty
        {
            get
            {
                float net;
                // 0.3.2 (N2): blood is never beautiful, whoever smeared it: its ugliness goes by how fresh it is, not the raider's craft
                if (LureShown) net = RM_GraffitiKernel.LureBeauty(RM_GraffitiKernel.LureStep(Spawned ? BloodNow() : blood));
                else if (!hasCraft) net = RM_GraffitiKernel.WornBeauty(Luminous ? RM_GraffitiKernel.LuminousBeauty(this.GetStatValue(StatDefOf.Beauty)) : this.GetStatValue(StatDefOf.Beauty), Fade);
                else
                {
                    ModExtension_Graffiti ext = def.GetModExtension<ModExtension_Graffiti>();
                    float made = ext != null ? RM_GraffitiKernel.MarkBeauty(ext.form, craft) : RM_GraffitiKernel.CraftBeauty(craft);
                    if (Luminous) made = RM_GraffitiKernel.LuminousBeauty(made);
                    net = RM_GraffitiKernel.WornBeauty(defaced ? System.Math.Min(made, RM_GraffitiKernel.CraftBeauty(RM_GraffitiKernel.Poor)) : made, Fade);
                }
                return StatDefOf.Beauty.roundValue ? (float)Mathf.RoundToInt(net) : net;
            }
        }

        /// <summary>The same mark painted again where it stands is a new piece of work, by a new hand: nobody has read it, nobody has crossed it out.</summary>
        private void MadeAfresh()
        {
            placedTick = Find.TickManager.TicksGame;
            weatherStep = WeatherStepNow(out _);
            readBy.Clear();
            factionsRead.Clear();
            valuedBy.Clear();
            angered = amused = moved = 0;
            defaced = false;
            defacedBy = null;
        }

        internal void NoteRead(Pawn viewer, int now) { readBy[viewer.thingIDNumber] = now; }

        internal bool FactionHasRead(Faction f) { return factionsRead.Contains(f.loadID); }

        internal void NoteFactionRead(Faction f) { factionsRead.Add(f.loadID); }

        internal void NoteReaction(RM_Reaction r)
        {
            switch (r)
            {
                case RM_Reaction.Humiliated: case RM_Reaction.FriendDefends: case RM_Reaction.Jealous: case RM_Reaction.Offended: case RM_Reaction.RivalTag:
                case RM_Reaction.Disapproves: case RM_Reaction.Scoffs: case RM_Reaction.Defiant: case RM_Reaction.Uneasy:
                    angered++;
                    break;
                case RM_Reaction.Amused: case RM_Reaction.Gleeful: case RM_Reaction.ShrugsOff:
                    amused++;
                    break;
                case RM_Reaction.Moved: case RM_Reaction.Honored: case RM_Reaction.Mourning: case RM_Reaction.Uplifted: case RM_Reaction.Warmed: case RM_Reaction.FriendTag:
                    moved++;
                    break;
            }
        }

        /// <summary>A brush through it: it stays on the wall, crossed out, and has lost its power over anyone but its maker.</summary>
        internal void CrossOut(Pawn by)
        {
            defaced = true;
            defacedBy = by;
            if (Spawned) Map.mapDrawer.MapMeshDirty(Position, MapMeshFlagDefOf.Things);
        }

        /// <summary>The maker's ideoligion by name, for a mark that is a faith's sign (a tier-A sigil or a meme's glyph); null otherwise
        /// or when the game is played without ideoligions.</summary>
        internal string FaithName
        {
            get
            {
                if (makerIdeo == null || !ModsConfig.IdeologyActive || makerIdeo.classicMode) return null;
                ModExtension_Graffiti ext = def.GetModExtension<ModExtension_Graffiti>();
                if (ext == null || !(ext.sigilTierA || ext.form == GraffitiForm.Sigil || !ext.requiresAnyMeme.NullOrEmpty())) return null;
                return makerIdeo.name;
            }
        }

        /// <summary>The story of this mark, for whoever inspects its wall.</summary>
        internal string StoryLines()
        {
            bool lure = LureShown;
            // 0.3.2 (M6): with lures switched off a lure is not called one (the 0.2.3 rule): it is a raiders' mark like any other
            string line = !lure && RaiderLure.IsLure(this) ? "Raiders' mark" : def.LabelCap.ToString();
            if (hasCraft && !lure) line += " (" + CraftLabel + ")";     // 0.3.2 (N2): a smear of blood has no craft to name
            if (Luminous) line += ", in luminous pigment";
            // 0.3.0: the blood is judged by eye (RM_GraffitiKernel.LureLookWords), never by a number
            // 0.3.4 (N2): the label already says blood; the look follows it without a second "in blood"
            if (lure) line = RM_GraffitiKernel.LureStoryHead(line, RM_GraffitiKernel.LureLookWords[RM_GraffitiKernel.LureLook(Spawned ? BloodNow() : blood, WashedLately)]);
            else if (weatherStep > 0) line += weatherStep >= 3 ? ", nearly weathered away" : ", fading";
            if (maker != null) line += ", by " + maker.LabelShort;
            else if (makerFaction != null) line += ", by " + makerFaction.Name;
            // 0.2.0: a sigil or a creed's glyph says whose faith it is (the gallery's sigils all read alike without it).
            string faith = FaithName;
            if (faith != null) line += ", sign of " + faith;
            if (subject != null || !subjectName.NullOrEmpty()) line += ", about " + SubjectName + (subject != null && subject.Dead && def != RMGraffitiDefOf.RM_Graffiti_Memorial ? " (dead since)" : "");
            if (targetFaction != null) line += ", insulting " + targetFaction.Name;
            if (defaced) line += (defacedBy != null ? ". Crossed out by " + defacedBy.LabelShort : ". Crossed out") + (lure ? ", but still a claim" : "");     // 0.3.1 (M3): once
            if (!lure && angered + amused + moved > 0)     // 0.3.2 (N4): a blood lure's line carries no count
            {
                var felt = new List<string>();
                if (angered > 0) felt.Add(angered + " angered");
                if (amused > 0) felt.Add(amused + " amused");
                if (moved > 0) felt.Add(moved + " moved");
                line += " (" + string.Join(", ", felt) + ")";
            }
            // 0.3.1 (M1): the cost of the scrub order is said where the player gives it, not only in a letter long gone
            if (lure)
            {
                float b = Spawned ? BloodNow() : blood;
                line += ". " + RM_GraffitiKernel.LureClaimWords(b) + " " + RM_GraffitiKernel.LureScrubWarning(b);     // 0.3.2 (N1): graded
            }
            return line;
        }

        public override void ExposeData()
        {
            base.ExposeData();
            if (Scribe.mode == LoadSaveMode.Saving)
            {
                if (maker != null && maker.Discarded) maker = null;
                if (subject != null && subject.Discarded) subject = null;
                if (defacedBy != null && defacedBy.Discarded) defacedBy = null;
                // An ideoligion the game no longer lists (its last believer gone) is not saved, as a discarded pawn is not: a reference
                // to it reloads as a cross-reference error and a null (walk 2026-11-14 row 1). The probe switch is a test's control only.
                if (makerIdeo != null && !ProbeSkipIdeoGuard && Find.IdeoManager != null && !Find.IdeoManager.IdeosListForReading.Contains(makerIdeo))
                {
                    makerIdeo = null;
                    sigilMatsBuilt = false;
                }
            }
            Scribe_References.Look(ref maker, "rmMarkMaker", saveDestroyedThings: true);
            Scribe_References.Look(ref makerFaction, "rmMarkMakerFaction");
            Scribe_References.Look(ref makerIdeo, "rmMarkMakerIdeo");
            Scribe_References.Look(ref subject, "rmMarkSubject", saveDestroyedThings: true);
            Scribe_Values.Look(ref placedTick, "rmMarkPlacedTick", -1);
            Scribe_Values.Look(ref heldTick, "rmMarkHeldTick", -1);
            Scribe_Values.Look(ref wear, "rmMarkWear", -1f);
            Scribe_Values.Look(ref wearTick, "rmMarkWearTick", -1);
            Scribe_Values.Look(ref wearBase, "rmMarkWearBase", int.MinValue);
            Scribe_Values.Look(ref blood, "rmMarkBlood", -1f);
            Scribe_Values.Look(ref bloodTick, "rmMarkBloodTick", -1);
            Scribe_Values.Look(ref washedTick, "rmMarkWashedTick", -1);
            Scribe_Values.Look(ref calledTick, "rmMarkCalledTick", -1);
            Scribe_Values.Look(ref permanent, "rmMarkPermanent");
            Scribe_Values.Look(ref luminous, "rmMarkLuminous");
            Scribe_Values.Look(ref lastWord, "rmMarkLastWord");
            Scribe_Values.Look(ref fit, "rmMarkFit", 1f);
            Scribe_Values.Look(ref wallSide, "rmMarkWallSide", RM_GraffitiKernel.NoWall);
            Scribe_Values.Look(ref variant, "rmMarkVariant", -1);
            Scribe_Values.Look(ref pigment, "rmMarkPigment", 0);
            Scribe_References.Look(ref targetFaction, "rmMarkTargetFaction");
            Scribe_Values.Look(ref subjectName, "rmMarkSubjectName");
            Scribe_Values.Look(ref defaced, "rmMarkDefaced");
            Scribe_References.Look(ref defacedBy, "rmMarkDefacedBy", saveDestroyedThings: true);
            Scribe_Collections.Look(ref readBy, "rmMarkReadBy", LookMode.Value, LookMode.Value);
            Scribe_Collections.Look(ref factionsRead, "rmMarkFactionsRead", LookMode.Value);
            Scribe_Values.Look(ref angered, "rmMarkAngered");
            Scribe_Values.Look(ref amused, "rmMarkAmused");
            Scribe_Values.Look(ref moved, "rmMarkMoved");
            Scribe_Values.Look(ref craft, "rmMarkCraft", RM_GraffitiKernel.Normal);
            Scribe_Values.Look(ref hasCraft, "rmMarkHasCraft");
            Scribe_Collections.Look(ref valuedBy, "rmMarkValuedBy", LookMode.Value);
            if (Scribe.mode == LoadSaveMode.PostLoadInit)
            {
                sigilMatsBuilt = false;
                readBy = readBy ?? new Dictionary<int, int>();
                factionsRead = factionsRead ?? new List<int>();
                valuedBy = valuedBy ?? new List<int>();
                // A form's ceiling can come down between versions (pass 9: a scrawl is never better than poor work); a saved mark keeps to it.
                ModExtension_Graffiti ext = def?.GetModExtension<ModExtension_Graffiti>();
                if (hasCraft && ext != null) craft = System.Math.Min(craft, RM_GraffitiKernel.CraftCeiling(ext.form));
            }
        }

        // Stamps provenance on a freshly (or already-)made mark. Called by
        // GraffitiPool's placers instead of FilthMaker.TryMakeFilth
        // directly, so every placer (spree, joy, designator, raid-exit)
        // shares one going-over + provenance implementation.
        //
        // Going-over (design §1.6 / fork F4, ruled 2026-10-09: "going-over in v1"): a rival
        // mark already at the cell is destroyed first, never thickened
        // alongside the new one - two different marks papering over each
        // other, not one filth pile growing. "Rival" = any other
        // Filth_Mark whose def differs from markDef; thickening the SAME
        // def (the vanilla FilthMaker behaviour) is left alone.
        //
        // The brush's own check, for every caller: paint goes only where a wall's front face is in view (GraffitiJobUtility.OnFace, the test
        // every cell finder and the designator use), never on a wall's hidden far side nor one seen edge-on, whatever changed since the cell
        // was chosen (RIMMANDRAKE_REFUSE_HIDDEN_FACE_PAINT_ORDER_OUTLIVED_ITS_WALL). `staged` is for the render stages that paint every face on purpose.
        public static Filth_Mark MakeMark(IntVec3 cell, Map map, ThingDef markDef, Pawn maker, Pawn subject = null, Faction targetFaction = null, bool ordered = false, bool reply = false, float fit = 1f, bool staged = false, bool luminous = false)
        {
            if (!staged && cell.IsValid && map != null && !GraffitiJobUtility.OnFace(cell, map))
            {
                GraffitiSocial.Trace((maker?.LabelShort ?? "nobody") + " found no wall to paint at " + cell + " (side " + ReadWallSide(cell, map) + ", no face in view)");
                return null;
            }
            bool repaint = false;
            Filth_Mark sameMark = null;
            // A mark that sends its own message carries the going-over in it: one act, one line.
            bool tells = subject != null || targetFaction != null;
            var over = new System.Collections.Generic.List<string>();
            // GPT deep review 2026-10-22 #6: rivals are collected first and destroyed only once the new mark exists, so a
            // refused placement no longer erases the old mark and leaves the wall bare
            var rivals = new System.Collections.Generic.List<Filth_Mark>();
            if (cell.IsValid && map != null)
            {
                foreach (Thing t in cell.GetThingList(map))
                {
                    if (t is Filth_Mark rival && RM_GraffitiKernel.IsRival(true, rival.def == markDef))
                    {
                        rivals.Add(rival);
                    }
                    else if (t is Filth_Mark same && same.def == markDef)
                    {
                        // Fix pass A-F25: the old maker hears of it once the paint is on (below), not before; and a drawing already five coats
                        // thick is painted over fresh, as a rival is (the game refuses a sixth coat, and the order waited for good).
                        if (same.CanBeThickened) { repaint = true; sameMark = same; }
                        else rivals.Add(same);
                    }
                }
                // Going over reaches along the wall: whatever this mark's drawing will lie on top of, on either face of it.
                int side = ReadWallSide(cell, map);
                if (side != RM_GraffitiKernel.NoWall)
                {
                    foreach (Filth_Mark under in MarksOverlapping(cell + new Rot4(side).FacingCell, side, GraffitiPool.WidthOf(markDef) * fit / 2f, map, null))
                    {
                        if (under.Position != cell && !rivals.Contains(under))
                        {
                            rivals.Add(under);
                        }
                    }
                }
            }
            // GRAFFITI_V1_LIVE_PROOF_1 (GPT review): no propagation. Vanilla filth spills onto a neighbour when the cell will not
            // take it; a mark is painted on THIS wall cell or not at all, and a spill elsewhere would let the going-over below erase
            // the rival with nothing painted over it.
            // Fix pass A-F17: paint on a wall, not dirt on the floor in front of it. The game's filth rules (a straw mat takes dirt 1 time in 20,
            // water and marsh take none) refused it, and the painter worked the full time for nothing. Only a cell nobody can stand on or one
            // open to vacuum refuses it now.
            if (cell.GetTerrain(map).exposesToVacuum || !cell.WalkableByAny(map))
            {
                GraffitiSocial.Trace((maker?.LabelShort ?? "nobody") + " found no footing to paint at " + cell);
                return null;
            }
            Filth outFilth;
            if (sameMark != null && !sameMark.Destroyed)
            {
                sameMark.ThickenFilth();
                outFilth = sameMark;
            }
            else
            {
                outFilth = (Filth)ThingMaker.MakeThing(markDef);
                GenSpawn.Spawn(outFilth, cell, map);
            }
            if (sameMark != null && sameMark.maker != null && sameMark.maker != maker)
            {
                GraffitiSocial.Notify_WentOver(sameMark, maker, tells, reply, sameMark, ordered);    // the same drawing, repainted by this hand
                if (!over.Contains(sameMark.maker.LabelShort)) over.Add(sameMark.maker.LabelShort);
            }
            foreach (Filth_Mark rival in rivals)
            {
                if (rival.Destroyed) continue;
                GraffitiSocial.Notify_WentOver(rival, maker, tells, reply, outFilth as Filth_Mark, ordered);
                RaiderLure.PaintedOver(rival, maker, outFilth as Filth_Mark);     // 0.3.0: no trauma; the band may take it as a grudge
                if (rival.maker != null && rival.maker != maker && !over.Contains(rival.maker.LabelShort)) over.Add(rival.maker.LabelShort);
                rival.SkipCleanNotice();
                rival.Destroy();
            }
            if (!(outFilth is Filth_Mark mark))
            {
                return null;
            }
            if (repaint) mark.MadeAfresh();
            // Luminous only from a colonist's hand; a plain repaint of a luminous mark is plain paint again.
            mark.luminous = luminous && maker != null && maker.Faction == Faction.OfPlayerSilentFail;
            mark.permanent = mark.luminous;
            mark.fit = fit;
            mark.maker = maker;
            mark.makerFaction = maker?.Faction;
            mark.makerIdeo = GraffitiJobUtility.IdeoOf(maker);
            mark.subject = subject;
            mark.subjectName = subject?.LabelShort;
            mark.targetFaction = targetFaction;
            if (mark.placedTick < 0)
            {
                mark.placedTick = Find.TickManager.TicksGame;
            }
            mark.hasCraft = maker?.skills != null && maker.RaceProps.Humanlike;
            // Ordered work may spend an inspiration; a tag dashed off in an idle moment doesn't use one up (personality pass, section 9).
            mark.craft = mark.hasCraft ? (int)QualityUtility.GenerateQualityCreatedByPawn(maker, SkillDefOf.Artistic, ordered) : RM_GraffitiKernel.Normal;
            ModExtension_Graffiti form = markDef.GetModExtension<ModExtension_Graffiti>();
            if (form != null) mark.craft = System.Math.Min(mark.craft, RM_GraffitiKernel.CraftCeiling(form.form));
            // Fix pass B-F3: the look and pigment first; the sigil's frame and colour are built from them (built before, ten fresh sigils were one copy).
            mark.ChooseLook(cell, map);
            mark.sigilMatsBuilt = false;
            mark.RebuildSigilMats();
            map.mapDrawer.MapMeshDirty(cell, MapMeshFlagDefOf.Things);
            // The room's beauty and impressiveness were worked out when the mark spawned, before its craft was rolled.
            cell.GetRoom(map)?.Notify_ContainedThingSpawnedOrDespawned(mark);
            // Painting a mockery over the one its subject painted of you is a reply, whatever road the brush came by.
            mark.lastWord = reply || (subject != null && rivals.Any(r => r.subject == maker && r.maker == subject && r.def == RMGraffitiDefOf.RM_Graffiti_Mockery));
            GraffitiSocial.Notify_Painted(mark, maker, tells && over.Count > 0 ? string.Join(" and ", over) : null);
            return mark;
        }

        /// <summary>This mark's drawing and pigment, unlike what's near it on the same line of sight: a second tag on this wall is
        /// the same hand in another colour or another hand, not a stamp.</summary>
        private void ChooseLook(IntVec3 cell, Map map)
        {
            var usedVariants = new System.Collections.Generic.HashSet<int>();
            var usedPigments = new System.Collections.Generic.HashSet<int>();
            foreach (IntVec3 c in GenRadial.RadialCellsAround(cell, LookRadius, useCenter: true))
            {
                if (!c.InBounds(map)) continue;
                foreach (Thing t in c.GetThingList(map))
                {
                    if (t is Filth_Mark m && m != this && m.def == def)
                    {
                        usedVariants.Add(m.variant);
                        usedPigments.Add(m.pigment);
                    }
                }
            }
            int count = Graphic is Graphic_Random random ? random.SubGraphicsCount : 1;
            count = RM_GraffitiKernel.LooksOffered(count, OriginalLooks, RM_GraffitiSettings.secondLooksEnabled);
            variant = RM_GraffitiKernel.PickFree(count, usedVariants, Rand.Value);
            // A pigment the wall would swallow is no choice at all: chalk on marble, soot on slate.
            Color wallColor = WallPlane.FaceColor(cell + new Rot4(wallSide == RM_GraffitiKernel.NoWall ? 0 : wallSide).FacingCell, map);
            for (int i = 0; i < RM_GraffitiKernel.PigmentCount; i++)
            {
                if (!RM_GraffitiKernel.PigmentReads(i, wallColor.r, wallColor.g, wallColor.b)) usedPigments.Add(i);
            }
            pigment = RM_GraffitiKernel.PickFree(RM_GraffitiKernel.PigmentCount, usedPigments, Rand.Value);
            // A tag is its writer's: the same hand in the same colour, wherever they go, and one crew's raiders in one colour. So a wall shows
            // whose it is. A colour the wall would swallow falls through to the pick above.
            // 0.2.4 (F9): only a signature tag (a Tag drawn in pigment); a mockery, tribute, memorial or cross-out is its own picture.
            ModExtension_Graffiti handExt = def.GetModExtension<ModExtension_Graffiti>();
            bool tag = handExt != null && RM_GraffitiKernel.HandSigned(handExt.form == GraffitiForm.Tag, handExt.pigmented);
            int who = maker != null && maker.Faction == Faction.OfPlayer ? maker.thingIDNumber : (makerFaction?.loadID ?? -1);
            if (tag && who >= 0)
            {
                variant = RM_GraffitiKernel.HandChoice(who, count, 1);
                int own = RM_GraffitiKernel.HandChoice(who, RM_GraffitiKernel.PigmentCount, 2);
                if (RM_GraffitiKernel.PigmentReads(own, wallColor.r, wallColor.g, wallColor.b)) pigment = own;
            }
        }

        private const float LookRadius = 9f;

        /// <summary>An older save's pigment that its wall swallows under today's rule (RM_GraffitiKernel.PigmentReads: soot needs a pale wall)
        /// goes to the next one that reads, so the same mark keeps a colour, just a visible one. True if it changed.</summary>
        internal bool RepickUnreadPigment()
        {
            if (wallSide == RM_GraffitiKernel.NoWall || def.GetModExtension<ModExtension_Graffiti>()?.pigmented != true) return false;
            Color wall = WallPlane.FaceColor(Position + new Rot4(wallSide).FacingCell, Map);
            if (RM_GraffitiKernel.PigmentReads(pigment, wall.r, wall.g, wall.b)) return false;
            for (int k = 1; k < RM_GraffitiKernel.PigmentCount; k++)
            {
                int p = (pigment + k) % RM_GraffitiKernel.PigmentCount;
                if (!RM_GraffitiKernel.PigmentReads(p, wall.r, wall.g, wall.b)) continue;
                pigment = p;
                sigilMatsBuilt = false;
                Map.mapDrawer.MapMeshDirty(Position, MapMeshFlagDefOf.Things);
                return true;
            }
            return false;
        }

        /// <summary>A poor hand's paint: overmixed toward mud, the colours gone brown and dull.</summary>
        private static Color Muddied(Color c, float mud)
        {
            if (mud <= 0f) return c;
            RM_Rgb m = RM_GraffitiKernel.Mud;
            Color muddy = new Color(m.r, m.g, m.b) * (0.6f + 0.4f * c.grayscale) * 1.6f;
            Color o = Color.Lerp(c, muddy, mud);
            o.a = 1f;
            return o;
        }

        private static Color PigmentOf(int index)
        {
            RM_Rgb p = RM_GraffitiKernel.PigmentColor(index);
            return new Color(p.r, p.g, p.b);
        }

        /// <summary>0.3.3 (F1): the beauty word, in blood's terms for a blood lure.</summary>
        internal string BeautyWordNow(float beauty) { return LureShown ? RM_GraffitiKernel.LureBeautyWord(beauty) : RM_GraffitiKernel.BeautyWord(beauty); }

        /// <summary>0.3.3 (F3): with lures switched off a lure is labelled a raiders' mark (title, hover, inspect pane).</summary>
        public override string LabelNoCount => RM_GraffitiKernel.LureLabel(RM_GraffitiSettings.raiderLuresEnabled, RaiderLure.IsLure(this), base.LabelNoCount);

        public override string GetInspectString()
        {
            string baseText = base.GetInspectString();
            string line = PaneText();
            return string.IsNullOrEmpty(baseText) ? line : baseText + "\n" + line;
        }

        /// <summary>The mark by name, with whose hand it was when that is known: "Tally marks by Osk".</summary>
        internal string NameAndMaker()
        {
            string name = LabelNoCount.CapitalizeFirst();
            string by = maker != null ? maker.LabelShort : makerFaction?.Name;
            return by.NullOrEmpty() ? name : "RM_Graffiti_NameBy".Translate(name, by).ToString();
        }

        /// <summary>From this weather step on (of 4) most of the mark is gone.</summary>
        private const int MostlyGoneStep = 3;

        private bool SubjectIsDead => subject != null && subject.Dead && def != RMGraffitiDefOf.RM_Graffiti_Memorial;

        /// <summary>One thing about the mark, the one a person would notice first. The rest is on the card.</summary>
        private string PaneText()
        {
            string name = NameAndMaker();
            if (defaced)
            {
                string bare = LabelNoCount.CapitalizeFirst();
                return defacedBy != null ? "RM_Graffiti_Pane_Mark_CrossedBy".Translate(bare, defacedBy.LabelShort) : "RM_Graffiti_Pane_Mark_Crossed".Translate(bare);
            }
            if (LureShown)
            {
                switch (RM_GraffitiKernel.LureLook(Spawned ? BloodNow() : blood, WashedLately))
                {
                    case 0: return "RM_Graffiti_Pane_Blood_Fresh".Translate();
                    case 1: return "RM_Graffiti_Pane_Blood_Plain".Translate();
                    case 2: return "RM_Graffiti_Pane_Blood_Fading".Translate();
                    case 3: return "RM_Graffiti_Pane_Blood_Washed".Translate();
                    default: return "RM_Graffiti_Pane_Blood_Stain".Translate();
                }
            }
            if (weatherStep >= MostlyGoneStep) return "RM_Graffiti_Pane_Mark_Gone".Translate(LabelNoCount.CapitalizeFirst());
            if (RaiderLure.IsLure(this)) return "RM_Graffiti_Pane_Blood_Off".Translate();
            if (targetFaction != null) return "RM_Graffiti_Pane_Mark_Insult".Translate(name, targetFaction.Name);
            if (SubjectIsDead) return "RM_Graffiti_Pane_Mark_Dead".Translate(name, SubjectName);
            if (Luminous) return "RM_Graffiti_Pane_Mark_Glows".Translate(name);
            if (weatherStep > 0) return "RM_Graffiti_Pane_Mark_Fading".Translate(name);
            return "RM_Graffiti_Pane_Mark_Ordinary".Translate(name, BeautyWordNow(NetBeauty).CapitalizeFirst());
        }

        private static StatDrawEntry Row(string key, string value, string desc, int priority)
        {
            return new StatDrawEntry(StatCategoryDefOf.BasicsImportant, key.Translate(), value, desc, priority);
        }

        public override IEnumerable<StatDrawEntry> SpecialDisplayStats()
        {
            foreach (StatDrawEntry e in base.SpecialDisplayStats()) yield return e;
            bool lure = LureShown;
            if (lure)
            {
                float b = Spawned ? BloodNow() : blood;
                string look = RM_GraffitiKernel.LureLookWords[RM_GraffitiKernel.LureLook(b, WashedLately)];
                yield return Row("RM_Graffiti_Card_Claim_Label", makerFaction != null ? makerFaction.Name : "RM_Graffiti_Card_Claim_Unknown".Translate().ToString(), RM_GraffitiKernel.LureClaimWords(b), 4012);
                yield return Row("RM_Graffiti_Card_Blood_Label", look, RM_GraffitiKernel.LureBloodSentence(look), 4011);
                yield return Row("RM_Graffiti_Card_Scrub_Label", (b >= 0.2f ? "RM_Graffiti_Card_Scrub_All" : "RM_Graffiti_Card_Scrub_Soft").Translate(), RM_GraffitiKernel.LureScrubWarning(b), 4010);
            }
            else
            {
                string by = maker != null ? maker.LabelShort : makerFaction?.Name;
                if (!by.NullOrEmpty()) yield return Row("RM_Graffiti_Card_Maker_Label", hasCraft ? "RM_Graffiti_Card_Maker_Value".Translate(by, CraftLabel).ToString() : by, "RM_Graffiti_Card_Maker_Desc".Translate(), 4012);
                else if (hasCraft) yield return Row("RM_Graffiti_Card_Craft_Label", CraftLabel, "RM_Graffiti_Card_Maker_Desc".Translate(), 4012);
            }
            float beauty = NetBeauty;
            yield return Row("RM_Graffiti_Card_Beauty_Label", "RM_Graffiti_Card_Beauty_Value".Translate(beauty.ToString("+0;-0;0"), BeautyWordNow(beauty)), "RM_Graffiti_Card_Beauty_Desc".Translate(), 4009);
            if (subject != null || !subjectName.NullOrEmpty())
                yield return Row("RM_Graffiti_Card_About_Label", SubjectIsDead ? "RM_Graffiti_Card_About_Dead".Translate(SubjectName).ToString() : SubjectName, "RM_Graffiti_Card_About_Desc".Translate(), 4008);
            if (targetFaction != null) yield return Row("RM_Graffiti_Card_Insult_Label", targetFaction.Name, "RM_Graffiti_Card_Insult_Desc".Translate(), 4007);
            string faith = FaithName;
            if (faith != null) yield return Row("RM_Graffiti_Card_Faith_Label", faith, "RM_Graffiti_Card_Faith_Desc".Translate(), 4006);
            if (Luminous) yield return Row("RM_Graffiti_Card_Paint_Label", "RM_Graffiti_Card_Paint_Luminous".Translate(), "RM_Graffiti_Card_Paint_Desc".Translate(), 4005);
            if (!lure && weatherStep > 0) yield return Row("RM_Graffiti_Card_Wear_Label", (weatherStep >= MostlyGoneStep ? "RM_Graffiti_Card_Wear_Gone" : "RM_Graffiti_Card_Wear_Fading").Translate(), "RM_Graffiti_Card_Wear_Desc".Translate(), 4004);
            if (defaced) yield return Row("RM_Graffiti_Card_Crossed_Label", defacedBy != null ? defacedBy.LabelShort : "RM_Graffiti_Card_Crossed_Unknown".Translate().ToString(), (lure ? "RM_Graffiti_Card_Crossed_Desc_Blood" : "RM_Graffiti_Card_Crossed_Desc").Translate(), 4003);
            if (!lure && angered + amused + moved > 0) yield return Row("RM_Graffiti_Card_Felt_Label", "RM_Graffiti_Card_Felt_Value".Translate(angered, amused, moved), "RM_Graffiti_Card_Felt_Desc".Translate(), 4002);
        }

        /// <summary>Whose hand: a colonist's own, else their faction's (raiders of one band copy alike), else the mark's own.</summary>
        private int Hand => maker != null ? maker.thingIDNumber : (makerFaction?.loadID ?? thingIDNumber);

        /// <summary>How well it was made, or what its form allows when no hand is recorded (a staged mark, a save from before craft).</summary>
        private int Look
        {
            get
            {
                ModExtension_Graffiti ext = def.GetModExtension<ModExtension_Graffiti>();
                return hasCraft ? craft : (ext != null ? System.Math.Min(RM_GraffitiKernel.Normal, RM_GraffitiKernel.CraftCeiling(ext.form)) : RM_GraffitiKernel.Normal);
            }
        }

        /// <summary>Test probe only, never a setting: true makes a save keep a lost ideoligion's reference (H1_IDEO_RELOAD's control).</summary>
        internal static bool ProbeSkipIdeoGuard;

        // Marks whose sigil materials were asked for off the main thread, built on it by BuildOwedSigils.
        private static readonly List<Filth_Mark> sigilsOwed = new List<Filth_Mark>();

        private void RebuildSigilMats()
        {
            // Off the main thread (the first new game after a launch prints its map from a worker) no texture or material can be
            // made: the materials stay unbuilt and are owed to the main thread, never marked built with nothing in them.
            if (!UnityData.IsInMainThread)
            {
                lock (sigilsOwed)
                {
                    if (!sigilsOwed.Contains(this)) sigilsOwed.Add(this);
                }
                return;
            }
            BuildSigilMats();
            sigilMatsBuilt = true;
        }

        /// <summary>On the main thread (MapComponent_GraffitiSocial.MapComponentUpdate): build each owed sigil and reprint its cell.</summary>
        internal static void BuildOwedSigils()
        {
            Filth_Mark[] owed;
            lock (sigilsOwed)
            {
                if (sigilsOwed.Count == 0) return;
                owed = sigilsOwed.ToArray();
                sigilsOwed.Clear();
            }
            foreach (Filth_Mark m in owed)
            {
                if (m.sigilMatsBuilt || m.Destroyed || !m.Spawned) continue;
                m.RebuildSigilMats();
                m.Map.mapDrawer.MapMeshDirty(m.Position, MapMeshFlagDefOf.Things);
            }
        }

        private void BuildSigilMats()
        {
            cachedFrameMat = null;
            cachedIconMat = null;
            cachedIconCopies = null;
            cachedHeadMat = null;
            ModExtension_Graffiti ext = def.GetModExtension<ModExtension_Graffiti>();
            if (ext != null && subject != null && ext.hasSubject)
            {
                // The head in a can that stands off the drawing round it and off the wall: live pass 19, an ochre head under an ochre crown was
                // one blot. A pigmented drawing is the mark's own pigment, so the head takes the next one that reads.
                Color art = ext.pigmented ? PigmentOf(pigment) : WallPlane.PaintColor(ArtMat());
                Color face = WallColor();
                int can = RM_GraffitiKernel.ContrastingPigment(pigment + (ext.pigmented ? 1 : 0), art.r, art.g, art.b, face.r, face.g, face.b);
                Texture2D head = WallPlane.PaintedPortrait(subject, can >= 0 ? can : pigment);
                if (head != null) cachedHeadMat = MaterialPool.MatFrom(head, ShaderDatabase.Mote, Color.white);
            }
            else if (ext != null && targetFaction != null)
            {
                Texture2D emblem = WallPlane.PaintedIcon(targetFaction.def.FactionIcon, Hand, Look);
                if (emblem != null) cachedHeadMat = MaterialPool.MatFrom(emblem, ShaderDatabase.Mote, Color.Lerp(targetFaction.Color, new Color(0.45f, 0.42f, 0.38f), 0.3f));
            }
            if (ext == null || !ext.sigilTierA || makerIdeo == null)
            {
                return;
            }
            // Ideoligion colours are clean UI colours; on a wall they are the same hue in a mixed pigment.
            Color sign = Color.Lerp(makerIdeo.Color, new Color(0.45f, 0.42f, 0.38f), 0.3f) * 0.9f;
            sign.a = 1f;
            Color wall = WallColor();
            if (ext.sigilSignInHand)
            {
                // The sign in the writer's own can, standing off the chalk halo over it and off the wall: three believers, three colours.
                int own = RM_GraffitiKernel.ContrastingPigment(pigment, 0.92f, 0.90f, 0.83f, wall.r, wall.g, wall.b);
                if (own >= 0) sign = PigmentOf(own);
            }
            if (!string.IsNullOrEmpty(ext.sigilFrameTexPath) && ext.sigilCopies <= 1)
            {
                Color frame = Color.white;
                if (ext.sigilFrameInHand)
                {
                    int own = RM_GraffitiKernel.ContrastingPigment(pigment, sign.r, sign.g, sign.b, wall.r, wall.g, wall.b);
                    if (own >= 0) frame = PigmentOf(own);
                }
                // Second look: the def's folder holds a second frame drawing (name_1 beside name_0), shown by the marks whose look it is.
                string framePath = ext.sigilFrameTexPath;
                int looks = Graphic is Graphic_Random frames ? frames.SubGraphicsCount : 1;
                if (looks > 1 && framePath.EndsWith("_0"))
                {
                    string alt = framePath.Substring(0, framePath.Length - 1) + LookShown(looks);
                    if (ContentFinder<Texture2D>.Get(alt, false) != null) framePath = alt;
                }
                cachedFrameMat = MaterialPool.MatFrom(framePath, ShaderDatabase.Mote, frame);
            }
            Texture2D icon = WallPlane.PaintedIcon(makerIdeo.Icon, Hand, Look) ?? makerIdeo.Icon;
            if (icon != null)
            {
                // Over its frame, whatever order the layer happens to draw them in: live pass 19, the sign went under the swipe it was sprayed onto.
                cachedIconMat = MaterialPool.MatFrom(new MaterialRequest(icon, ShaderDatabase.Mote, sign) { renderQueue = (cachedFrameMat?.renderQueue ?? ShaderDatabase.Mote.renderQueue) + 1 });
                if (ext.sigilCopies > 1)
                {
                    // A stencil run: one card, sprayed again and again along the wall as the can runs low. Each copy caught the paint its own
                    // way (a copy per hand of the card), and each is thinner than the last.
                    // Fix pass A-F7: the run's second look is two cans, not one: every other copy in a second pigment that reads on this wall,
                    // and the run stepping down the wall instead of up (StencilRunSecondLook). Before, look 0 and look 1 drew the same run.
                    cachedIconCopies = new Material[ext.sigilCopies];
                    bool twoCans = StencilRunSecondLook;
                    int other = twoCans ? RM_GraffitiKernel.ContrastingPigment(pigment + 1, sign.r, sign.g, sign.b, wall.r, wall.g, wall.b) : -1;
                    for (int k = 0; k < ext.sigilCopies; k++)
                    {
                        Texture2D copy = k == 0 ? icon : (WallPlane.PaintedIcon(makerIdeo.Icon, Hand + k, Look) ?? icon);
                        Color thin = twoCans && other >= 0 && k % 2 == 1 ? Color.Lerp(PigmentOf(other), new Color(0.45f, 0.42f, 0.38f), 0.2f) : sign;
                        thin.a = 1f - 0.4f * k / (ext.sigilCopies - 1);
                        cachedIconCopies[k] = MaterialPool.MatFrom(new MaterialRequest(copy, ShaderDatabase.Mote, thin));
                    }
                }
            }
        }

        /// <summary>A stencil run (sigilCopies > 1) showing its second look.</summary>
        private bool StencilRunSecondLook
        {
            get
            {
                int looks = Graphic is Graphic_Random gr ? gr.SubGraphicsCount : 1;
                return looks > 1 && (def.GetModExtension<ModExtension_Graffiti>()?.sigilCopies ?? 0) > 1 && LookShown(looks) == 1;
            }
        }

        /// <summary>The colour of the wall face this mark is on; a middling grey with none.</summary>
        private Color WallColor()
        {
            return Spawned && wallSide != RM_GraffitiKernel.NoWall ? WallPlane.FaceColor(Position + new Rot4(wallSide).FacingCell, Map) : new Color(0.45f, 0.45f, 0.45f);
        }

        /// <summary>The material of this mark's own drawing (its variant), before pigment, craft or weather.</summary>
        private Material ArtMat()
        {
            return ArtGraphic(out _)?.MatAt(Rot4.North, this);
        }

        /// <summary>This mark's own drawing. awful: it is one drawn badly for an awful hand (ModExtension_Graffiti.awfulTexPath).</summary>
        private Graphic ArtGraphic(out bool awful)
        {
            Graphic g = Graphic;
            string path = def.GetModExtension<ModExtension_Graffiti>()?.awfulTexPath;
            awful = g != null && RM_GraffitiKernel.AwfulDrawing(Look, !path.NullOrEmpty());
            if (awful) g = GraphicDatabase.Get<Graphic_Random>(path, g.Shader, g.drawSize, g.color);
            if (g is Graphic_Random random) g = variant >= 0 ? random.SubGraphicAtIndex(LookShown(random.SubGraphicsCount)) : random.SubGraphicFor(this);
            return g;
        }

        // A painted mark lies in its wall's plane (WallPlane, RM_GraffitiKernel.MarkPieces): stopped at the crease and the corners,
        // squashed the way the camera squashes that face. Tier-A sigils print the same way, frame then ideo icon. A mark with no
        // wall recorded draws as vanilla filth, flat on its floor.
        public override void Print(SectionLayer layer)
        {
            if (!sigilMatsBuilt)
            {
                RebuildSigilMats();
            }
            if (wallSide == RM_GraffitiKernel.NoWall)
            {
                base.Print(layer);
                return;
            }
            ModExtension_Graffiti ext = def.GetModExtension<ModExtension_Graffiti>();
            Vector2 size = def.graphicData?.drawSize ?? Vector2.one;
            RM_GraffitiKernel.HandOf(thingIDNumber, size.x, out float slope, out float scale, out float slide, out float lift, out bool flip);
            if (ext?.form == GraffitiForm.Scrawl)
            {
                scale = 1f;     // the ugliest thing on the wall gets no modest hand: the picture agrees with its Beauty
            }
            // A mark nobody's hand made (a staged one, a save from before craft) looks as its form allows: a scrawl is never neat.
            int look = Look;
            RM_GraffitiKernel.CraftLook(look, out float craftThrough, out float wobble, out float mud);
            if (RM_GraffitiStage.smearOver) RM_GraffitiKernel.CraftLookBefore(look, ref mud);
            if (RM_GraffitiStage.oldWeather) craftThrough += RM_GraffitiKernel.CraftThroughPass16(look);
            slope *= wobble;
            float width = size.x * scale * fit;
            float height = RM_GraffitiKernel.ClimbHeight * Mathf.Min(1f, size.y) * scale * fit;
            float fade = Fade;
            float through = Mathf.Clamp(ThroughOf(ext) + craftThrough + 0.1f * fade, 0.04f, 0.85f);
            if (cachedFrameMat == null && cachedIconMat == null)
            {
                Graphic g = ArtGraphic(out bool awfulDrawing);
                if (g == null) return;
                Material mat = g.MatAt(Rot4.North, this);
                if (ext != null && ext.pigmented && !string.IsNullOrEmpty(g.path))
                {
                    mat = MaterialPool.MatFrom(g.path, g.Shader, Muddied(PigmentOf(pigment), mud));
                }
                else if (mud > 0f && !string.IsNullOrEmpty(g.path))
                {
                    mat = MaterialPool.MatFrom(g.path, g.Shader, Muddied(Color.white, mud));
                }
                // A gouge is the wall, and the wall doesn't run. An awful drawing has its own runs and botches in it.
                float runs = RM_GraffitiStage.oldWeather || awfulDrawing || ext?.wallThrough == 0f ? 0f : RM_GraffitiKernel.CraftDrips(look);
                if (runs > 0f && mat.mainTexture != null)
                {
                    Texture2D run = WallPlane.Dripped(mat.mainTexture, runs, thingIDNumber);
                    if (run != null) mat = MaterialPool.MatFrom(new MaterialRequest(run, g.Shader, mat.color));
                }
                bool bloodLure = RM_GraffitiKernel.LureShown(RM_GraffitiSettings.raiderLuresEnabled, RaiderLure.IsLure(this));
                if (bloodLure && mat.mainTexture != null)
                {
                    // 0.3.1 (R1, R2): blood, not paint: the whole picture in blood red going to brown, thinning with its step as the words say
                    // (fresh and dark ... barely visible), worn in patches as paint is.
                    RM_Rgb ink = RM_GraffitiKernel.LureInk(weatherStep);
                    Texture2D worn = weatherStep > 0 ? WallPlane.Weathered(mat.mainTexture, weatherStep, thingIDNumber) : null;
                    mat = MaterialPool.MatFrom(new MaterialRequest(worn ?? (Texture2D)mat.mainTexture, g.Shader,
                        new Color(ink.r, ink.g, ink.b, mat.color.a * RM_GraffitiKernel.LureAlpha(weatherStep))));
                }
                else if (fade > 0f && mat.mainTexture != null)
                {
                    // Worn in patches, not thinned all over (WallPlane.Weathered): what's left is still paint.
                    // A pigment on a pale drawing chalks the way the drawing's own colours do in Weathered: paler in its hue, not thinner
                    // (pass 16; thinned, old paint over a wall read as a stain).
                    Color worn = Color.Lerp(mat.color, Color.white, WallPlane.BleachPerStep * (RM_GraffitiStage.oldWeather ? 1.7f : 1.2f) * weatherStep);
                    worn.a = mat.color.a * (1f - 0.08f * fade);
                    Texture2D eaten = WallPlane.Weathered(mat.mainTexture, weatherStep, thingIDNumber);
                    mat = eaten != null ? MaterialPool.MatFrom(new MaterialRequest(eaten, g.Shader, worn)) : MaterialPool.MatFrom(g.path, g.Shader, worn);
                }
                if (cachedHeadMat != null)
                {
                    // Their head (or the faction's emblem) in the gap the art leaves, under the art: the horns go over the hair. Its queue says so:
                    // with the art's own queue the engine chose the order, and some emblems covered the X that crosses them out (live, 2027-01-01).
                    float tc = WallPlane.CenterT(this, width, height, slope, lift);
                    float headH = height * ext.gapSize;
                    // The head is paint like the rest: it weathers with its frame and the wall comes back through it (pass 16; it had stayed crisp
                    // and lit like the UI while the horns round it wore away).
                    Texture headTex = (fade > 0f ? WallPlane.Weathered(cachedHeadMat.mainTexture, weatherStep, thingIDNumber) : null) ?? cachedHeadMat.mainTexture;
                    Color headTone = cachedHeadMat.color;     // a worn emblem keeps its faction's colour (it had turned white)
                    headTone.a *= 1f - 0.08f * fade;
                    Material head = MaterialPool.MatFrom(new MaterialRequest(headTex, cachedHeadMat.shader, headTone) { renderQueue = mat.renderQueue - RM_GraffitiKernel.HeadUnder });
                    WallPlane.Print(layer, this, head, headH * 0.92f, headH, slide, slope, lift, false, through, 0f, tc + (ext.gapV - 0.5f) * height);
                }
                float smear = awfulDrawing ? 0f : RM_GraffitiKernel.CraftSmear(look);
                if (smear > 0f && !RM_GraffitiStage.smearOver)
                {
                    // A clumsy hand's first go, off true and squashed, in thin paint UNDER the shape it then went over: the ghost of a hand that
                    // couldn't, around a shape that still reads. Live 2026-11-08: drawn over the mark with its own wall show-through, it washed a poor
                    // glyph into a green smudge on the day-19 wall, a mess rather than a message.
                    Color thin = mat.color;
                    thin.a *= RM_GraffitiStage.oldWeather ? RM_GraffitiKernel.SmearAlpha : RM_GraffitiKernel.SmearAlphaFull;
                    Material under = MaterialPool.MatFrom(new MaterialRequest((Texture2D)mat.mainTexture, mat.shader, thin) { renderQueue = mat.renderQueue - RM_GraffitiKernel.CoatUnder });
                    WallPlane.Print(layer, this, under, width * (1f + 0.12f * smear), height * (1f - 0.18f * smear), slide + 0.09f * smear * width,
                        -slope, lift - 0.04f * smear, flip && cachedHeadMat == null, 0f, 0.0005f);
                }
                // A portrait can't flip with its frame: a mark about someone keeps their face the right way round.
                bool lum = Luminous;
                glints = null; glowVerts = null; glowMesh = null; glowTex = null;
                if (lum && mat.mainTexture is Texture2D lumTex)
                {
                    // Luminous pigment: a pale aura sprayed wider under the paint, less wall through it, and the shape kept for LuminousDraw.
                    Material aura = MaterialPool.MatFrom(new MaterialRequest(lumTex, mat.shader, new Color(0.62f, 1f, 0.86f, 0.6f)) { renderQueue = mat.renderQueue - RM_GraffitiKernel.AuraUnder });
                    WallPlane.Print(layer, this, aura, width * 1.16f, height * 1.16f, slide, slope, lift, flip && cachedHeadMat == null, 0f, 0.0003f, WallPlane.CenterT(this, width, height, slope, lift));
                    through = Mathf.Min(through, 0.1f);
                    glowTex = lumTex;
                    glowColor = mat.color;
                    WallPlane.CaptureFor = this;
                }
                try { WallPlane.Print(layer, this, mat, width, height, slide, slope, lift, flip && cachedHeadMat == null, through, 0.001f); }
                finally { WallPlane.CaptureFor = null; }
                if (lum) GatherGlints(mat, width, height, slide, slope, lift, flip && cachedHeadMat == null);
                if (smear > 0f && RM_GraffitiStage.smearOver)
                {
                    WallPlane.Print(layer, this, mat, width * (1f + 0.12f * smear), height * (1f - 0.18f * smear), slide + 0.09f * smear * width,
                        -slope, lift - 0.04f * smear, flip && cachedHeadMat == null, Mathf.Clamp(through + 0.22f, 0.04f, 0.6f), 0.0015f);
                }
                if (!defaced && fade < 0.5f && !bloodLure && !string.IsNullOrEmpty(g.path)) PrintSkill(layer, g, mat, look, width, height, slide, slope, lift, flip && cachedHeadMat == null);
                if (!bloodLure) PrintSignature(layer, ext, WallPlane.PaintColor(mat), width, height, slide, slope, lift, through, mat.renderQueue + 2);
                PrintCrossOut(layer, width, height, slide, slope, lift);
                return;
            }
            // Fix pass A-F3: a luminous sigil glows as a luminous piece does: a pale aura under its frame (or its icon), that shape kept for
            // LuminousDraw, and glints on it. Before, the sigil branch had none of it and a luminous sigil looked like plain paint.
            glints = null; glowVerts = null; glowMesh = null; glowTex = null;
            bool sigilLum = Luminous;
            Material lead = cachedFrameMat ?? cachedIconMat ?? (cachedIconCopies != null && cachedIconCopies.Length > 0 ? cachedIconCopies[0] : null);
            if (sigilLum && lead != null && lead.mainTexture is Texture2D sigilTex)
            {
                if (cachedFrameMat != null) through = Mathf.Min(through, 0.1f);
                glowTex = sigilTex;
                glowColor = lead.color;
            }
            if (cachedFrameMat != null)
            {
                if (sigilLum && glowTex != null) LuminousAura(layer, cachedFrameMat, width, height, slide, slope, lift, flip, WallPlane.CenterT(this, width, height, slope, lift));
                if (sigilLum && glowTex != null) WallPlane.CaptureFor = this;
                try { WallPlane.Print(layer, this, cachedFrameMat, width, height, slide, slope, lift, flip, cachedIconMat == null ? through : 0f); }
                finally { WallPlane.CaptureFor = null; }
                if (sigilLum && glowTex != null) GatherGlints(cachedFrameMat, width, height, slide, slope, lift, flip);
            }
            if (cachedIconCopies != null)
            {
                // Along the wall, each copy a step higher or lower than the last (the writer's arm drifting as they walked), none flipped.
                int n = cachedIconCopies.Length;
                float iconH = height * 0.6f, iconW = iconH * 0.8f;
                float step = Mathf.Min(iconW * 0.92f, (width - iconW) / (n - 1));
                float tc = WallPlane.CenterT(this, width, height, slope, lift);
                float climb = (flip ? -1f : 1f) * (StencilRunSecondLook ? -1f : 1f) * 0.06f * height;
                for (int k = 0; k < n; k++)
                {
                    float along = (k - (n - 1) / 2f) * step;
                    float tk = tc + (k - (n - 1) / 2f) * climb;
                    bool leadCopy = sigilLum && glowTex != null && cachedFrameMat == null && k == 0;
                    if (sigilLum && glowTex != null) LuminousAura(layer, cachedIconCopies[k], iconW, iconH, slide + along, slope * (1f + 0.5f * k), lift, false, tk);
                    if (leadCopy) WallPlane.CaptureFor = this;
                    try { WallPlane.Print(layer, this, cachedIconCopies[k], iconW, iconH, slide + along, slope * (1f + 0.5f * k), lift, false, through, 0.001f + 0.0002f * k, tk); }
                    finally { WallPlane.CaptureFor = null; }
                    if (leadCopy) GatherGlints(cachedIconCopies[k], iconW, iconH, slide + along, slope * (1f + 0.5f * k), lift, false);
                }
            }
            else if (cachedIconMat != null)
            {
                // The icon's square in the wall's plane, centred in its frame. An icon may have text-like symmetry, so no flip.
                float iconH = height * 0.78f;
                float tcI = WallPlane.CenterT(this, width, height, slope, lift);
                bool leadIcon = sigilLum && glowTex != null && cachedFrameMat == null;
                if (sigilLum && glowTex != null) LuminousAura(layer, cachedIconMat, iconH * 0.8f, iconH, slide, slope, lift, false, tcI);
                if (leadIcon) WallPlane.CaptureFor = this;
                try { WallPlane.Print(layer, this, cachedIconMat, iconH * 0.8f, iconH, slide, slope, lift, false, through, 0.001f, tcI); }
                finally { WallPlane.CaptureFor = null; }
                if (leadIcon) GatherGlints(cachedIconMat, iconH * 0.8f, iconH, slide, slope, lift, false);
            }
            PrintSignature(layer, ext, WallPlane.PaintColor(cachedFrameMat ?? cachedIconMat), width, height, slide, slope, lift, through, (cachedIconMat ?? cachedFrameMat).renderQueue + 2);
            PrintCrossOut(layer, width, height, slide, slope, lift);
        }

        /// <summary>The pale aura sprayed wider under a luminous shape (as under a luminous piece).</summary>
        private void LuminousAura(SectionLayer layer, Material shape, float width, float height, float slide, float slope, float lift, bool flip, float centerT)
        {
            if (!(shape?.mainTexture is Texture2D tex)) return;
            Material aura = MaterialPool.MatFrom(new MaterialRequest(tex, shape.shader, new Color(0.62f, 1f, 0.86f, 0.6f)) { renderQueue = shape.renderQueue - 2 });
            WallPlane.Print(layer, this, aura, width * 1.16f, height * 1.16f, slide, slope, lift, flip, 0f, 0.0003f, centerT);
        }

        /// <summary>Where a luminous mark's glints sit, in the world: on the top edges of its paint (ShinePoints), or spread over it.</summary>
        private void GatherGlints(Material paint, float width, float height, float slide, float slope, float lift, bool flip)
        {
            var found = new List<Vector3>();
            float[] grid = WallPlane.AlphaGrid(paint.mainTexture, out int cols, out int rows);
            List<float[]> points = grid != null ? RM_GraffitiKernel.ShinePoints(grid, cols, rows, 6, thingIDNumber) : new List<float[]>();
            if (points.Count < 4)
            {
                // a drawing with no clean top edges still glints: a few fixed places across its middle
                for (int k = points.Count; k < 5; k++) points.Add(new[] { 0.18f + 0.16f * k, 0.35f + 0.3f * ((thingIDNumber >> k) & 1) });
            }
            foreach (float[] p in points)
            {
                WallPlane.PointOn(this, width, height, slide, slope, lift, flip, p[0], p[1], out float s, out float t);
                if (WallPlane.WorldOf(this, s, t, out Vector3 w)) found.Add(w);
            }
            glints = found;
        }

        /// <summary>A skilled hand's piece stands off the wall: its block shadow under the paint, down and along, in the paint's own darkest
        /// shade; a master's carries shine glints on its letters' top edges. Nothing for normal work or worse.</summary>
        private void PrintSkill(SectionLayer layer, Graphic g, Material paint, int look, float width, float height, float slide, float slope, float lift, bool flip)
        {
            RM_GraffitiKernel.CraftDepth(look, out float drop, out int steps, out int glints);
            if (steps <= 0) return;
            Color tone = paint.color;
            Color dark = new Color(0.05f + tone.r * 0.16f, 0.045f + tone.g * 0.14f, 0.05f + tone.b * 0.16f, 0.88f * tone.a);
            // A queue under the paint's, so only the block's edge shows past the letters. An altitude bump alone doesn't decide it: live, the
            // block drew over the letters and a masterwork went to a dark mass.
            Material shadow = MaterialPool.MatFrom(new MaterialRequest((Texture2D)paint.mainTexture, g.Shader, dark) { renderQueue = paint.renderQueue - RM_GraffitiKernel.CoatUnder });
            float tc = WallPlane.CenterT(this, width, height, slope, lift);
            for (int i = 1; i <= steps; i++)
            {
                float d = drop * i / steps;
                WallPlane.Print(layer, this, shadow, width, height, slide + d, slope, lift, flip, 0f, 0.0005f, tc - d * 1.4f);
            }
            if (glints <= 0) return;
            Texture tex = paint.mainTexture;
            float[] grid = WallPlane.AlphaGrid(tex, out int cols, out int rows);
            if (grid == null) return;
            Material shine = MaterialPool.MatFrom(new MaterialRequest(WallPlane.GlintTexture(), ShaderDatabase.Mote, new Color(1f, 1f, 1f, 0.95f)) { renderQueue = paint.renderQueue + 2 });
            foreach (float[] p in RM_GraffitiKernel.ShinePoints(grid, cols, rows, glints, thingIDNumber))
            {
                WallPlane.PointOn(this, width, height, slide, slope, lift, flip, p[0], p[1], out float s, out float t);
                float size = 0.2f + 0.05f * (look - RM_GraffitiKernel.Masterwork);
                WallPlane.Print(layer, this, shine, size, size, s, 0f, lift, false, 0f, 0.003f, t);
            }
        }

        private static readonly string[] SignatureDefs = { "RM_Graffiti_Tag_A", "RM_Graffiti_Tag_B", "RM_Graffiti_Tag_C" };

        /// <summary>The writer's own tag (RM_GraffitiKernel.Signed), in the hand their tags carry everywhere (PickLook) and in a colour that stands off
        /// both the wall and the shape it signs, along the shape's lower right, in a quick hand's slant: the symbol was cut once, the signature is theirs.
        /// Nobody's hand (a staged or very old mark), nothing.</summary>
        private void PrintSignature(SectionLayer layer, ModExtension_Graffiti ext, Color paint, float width, float height, float slide, float slope, float lift, float through, int queue)
        {
            if (RM_GraffitiStage.oldWeather || ext == null || defaced || Fade >= 0.75f) return;
            if (!RM_GraffitiKernel.Signed(ext.form, ext.hasSubject, !ext.requiresAnyMeme.NullOrEmpty())) return;
            int who = maker != null && maker.Faction == Faction.OfPlayer ? maker.thingIDNumber : (makerFaction?.loadID ?? -1);
            if (who < 0) return;
            ThingDef tagDef = DefDatabase<ThingDef>.GetNamedSilentFail(SignatureDefs[RM_GraffitiKernel.HandChoice(who, SignatureDefs.Length, 3)]);
            if (!(tagDef?.graphic is Graphic_Random tags) || tags.SubGraphicsCount == 0) return;
            Graphic hand = tags.SubGraphicAtIndex(RM_GraffitiKernel.HandChoice(who, tags.SubGraphicsCount, 1));
            Color wall = WallPlane.FaceColor(Position + new Rot4(wallSide).FacingCell, Map);
            int ink = RM_GraffitiKernel.ContrastingPigment(RM_GraffitiKernel.HandChoice(who, RM_GraffitiKernel.PigmentCount, 2), paint.r, paint.g, paint.b, wall.r, wall.g, wall.b);
            if (ink < 0) return;
            Material mat = MaterialPool.MatFrom(new MaterialRequest((Texture2D)hand.MatSingle.mainTexture, ShaderDatabase.Mote, PigmentOf(ink)) { renderQueue = queue });
            float tw = RM_GraffitiKernel.SignatureWidth(width), th = tw * 0.62f;
            float tc = WallPlane.CenterT(this, width, height, slope, lift) - height * 0.26f;
            WallPlane.Print(layer, this, mat, tw, th, slide + width * 0.5f - tw * 0.48f, 0.1f - slope * 0.5f, lift, false, through, 0.002f, tc);
        }

        private void PrintCrossOut(SectionLayer layer, float width, float height, float slide, float slope, float lift)
        {
            if (!defaced) return;
            Material strike = MaterialPool.MatFrom("Things/Filth/Art/RM_Graffiti_CrossOut/crossout_" + (thingIDNumber & 1), ShaderDatabase.Mote);
            WallPlane.Print(layer, this, strike, Mathf.Min(width * 1.05f, 3f), height, slide, slope, lift, (thingIDNumber & 2) != 0, 0f, 0.0015f, WallPlane.CenterT(this, width, height, slope, lift));
        }

        /// <summary>How much of the wall stays visible through paint: paper hides most of it, a gouge is the wall, spray and a dry brush let it through.</summary>
        private static float ThroughOf(ModExtension_Graffiti ext)
        {
            if (ext == null) return 0.24f;
            return ext.wallThrough >= 0f ? ext.wallThrough : (ext.form == GraffitiForm.Paste ? 0.18f : 0.24f);
        }

        /// <summary>A wall is gone: every mark painted on it goes too.</summary>
        internal static void Notify_WallGone(IntVec3 wall, Map map, bool shipLifting = false)
        {
            RimWorld.Planet.Gravship ship = shipLifting ? Current.Game?.Gravship : null;
            for (int i = 0; i < 4; i++)
            {
                Rot4 side = new Rot4(i);
                IntVec3 floor = wall - side.FacingCell;
                if (!floor.InBounds(map)) continue;
                foreach (Thing t in floor.GetThingList(map).ToArray())
                {
                    if (t is Filth_Mark m && m.wallSide == i && !m.Destroyed)
                    {
                        if (RM_GraffitiKernel.MarkFliesWithShip(ship != null, ship != null && ship.Things.Contains(m)))
                        {
                            GraffitiSocial.Trace(m.def.defName.Replace("RM_Graffiti_", "") + "@" + m.Position + " flies with its ship wall at " + wall);
                            ShipCarried++;
                            continue;
                        }
                        if (RebuildStands(wall, map))
                        {
                            m.heldTick = Find.TickManager.TicksGame;
                            GraffitiSocial.Trace(m.def.defName.Replace("RM_Graffiti_", "") + "@" + m.Position + " held for the wall rebuilt at " + wall);
                            continue;
                        }
                        GraffitiSocial.Trace(m.def.defName.Replace("RM_Graffiti_", "") + "@" + m.Position + " went with its wall at " + wall);
                        m.SkipCleanNotice();
                        m.Destroy();
                    }
                }
            }
        }

        /// <summary>0.2.3 (C5): a blueprint or frame of a paintable wall stands on this cell: the wall is being rebuilt in place.</summary>
        internal static bool RebuildStands(IntVec3 wall, Map map)
        {
            if (!wall.InBounds(map)) return false;
            foreach (Thing t in wall.GetThingList(map))
            {
                ThingDef built = (t as Blueprint_Build)?.def.entityDefToBuild as ThingDef ?? (t as Frame)?.def.entityDefToBuild as ThingDef;
                if (built != null && GraffitiJobUtility.IsPaintableWall(built)) return true;
            }
            return false;
        }

        /// <summary>0.2.3 (C5): a paintable wall stands on this cell.</summary>
        internal static bool WallStands(IntVec3 wall, Map map)
        {
            if (!wall.InBounds(map)) return false;
            Building b = wall.GetEdifice(map);
            return b != null && GraffitiJobUtility.IsPaintableWall(b.def);
        }

        /// <summary>Marks whose drawing overlaps a width centred on `wall`, a wall cell: looked for along the wall's line, on this one face.
        /// The other side of a one-thick wall is another face and carries its own.</summary>
        internal static System.Collections.Generic.List<Filth_Mark> MarksOverlapping(IntVec3 wall, int side, float halfWidth, Map map, Filth_Mark except)
        {
            var found = new System.Collections.Generic.List<Filth_Mark>();
            Rot4 dir = new Rot4(side);
            IntVec3 along = dir.Rotated(RotationDirection.Clockwise).FacingCell;
            IntVec3 normal = dir.FacingCell;
            for (int k = -WallSearchCells; k <= WallSearchCells; k++)
            {
                IntVec3 onWall = wall + along * k;
                IntVec3 floor = onWall - normal;
                if (!floor.InBounds(map)) continue;
                foreach (Thing t in floor.GetThingList(map))
                {
                    if (!(t is Filth_Mark m) || m == except || m.wallSide != side) continue;
                    if (RM_GraffitiKernel.WallMarksOverlap(k, halfWidth, m.Width / 2f) && !found.Contains(m))
                    {
                        found.Add(m);
                    }
                }
            }
            return found;
        }

        private const int WallSearchCells = 4;

        /// <summary>The side of `cell` the wall stands on (RM_GraffitiKernel.WallSide), NoWall with none.</summary>
        internal static int ReadWallSide(IntVec3 cell, Map map)
        {
            if (map == null || !cell.IsValid)
            {
                return RM_GraffitiKernel.NoWall;
            }
            return RM_GraffitiKernel.WallSide(
                GraffitiJobUtility.IsFullWallAt(cell + IntVec3.North, map),
                GraffitiJobUtility.IsFullWallAt(cell + IntVec3.East, map),
                GraffitiJobUtility.IsFullWallAt(cell + IntVec3.South, map),
                GraffitiJobUtility.IsFullWallAt(cell + IntVec3.West, map));
        }

        /// <summary>Test probe (jawa/static_call; GRAFFITI_WALLFACE): every Filth_Mark on the current map ->
        /// "marks=N;onWall=N;sides=n,e,s,w;mismatch=N" where mismatch counts marks whose recorded side no longer has a wall.</summary>
        public static string ProbeWallFaces()
        {
            Map map = Find.CurrentMap;
            if (map == null)
            {
                return "error=no current map";
            }
            int marks = 0, onWall = 0, mismatch = 0;
            int[] sides = new int[4];
            foreach (Thing t in map.listerThings.ThingsInGroup(ThingRequestGroup.Filth))
            {
                if (!(t is Filth_Mark m))
                {
                    continue;
                }
                marks++;
                if (m.wallSide >= 0 && m.wallSide <= 3)
                {
                    onWall++;
                    sides[m.wallSide]++;
                    if (!GraffitiJobUtility.IsFullWallAt(m.Position + new Rot4(m.wallSide).FacingCell, map))
                    {
                        mismatch++;
                    }
                }
            }
            return "marks=" + marks + ";onWall=" + onWall + ";sides=" + sides[0] + "," + sides[1] + "," + sides[2] + "," + sides[3]
                + ";mismatch=" + mismatch;
        }
    }
}
