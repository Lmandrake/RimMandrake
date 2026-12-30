using System.Collections.Generic;
using UnityEngine;
using Verse;

namespace RimMandrake.HugeThings
{
    /// <summary>
    /// One drawn picture of a huge plant (a Graphic_Random sub-texture, or the single texture), measured from the
    /// art by measure_huge_plant_masks.py. Never hand-written: rerun the tool.
    /// </summary>
    public class HugePlantVariant
    {
        /// <summary>The texture's file name without extension; matched against the drawn sub-graphic's path.</summary>
        public string texture;

        /// <summary>Visible-pixel box in quad coordinates: u left->right, v bottom->top, both 0..1, unflipped.</summary>
        public Vector2 opaqueMin = Vector2.zero;
        public Vector2 opaqueMax = Vector2.one;

        /// <summary>Ground-contact cells (dx, dz) relative to the root cell, at full growth (measuredSize), unflipped.</summary>
        public List<IntVec2> contact = new List<IntVec2>();

        [Unsaved] private HugeMask mask;

        /// <summary>This variant as the kernel's mask. wholeQuad: the picture box is the full quad (an unmeasured
        /// picture, whose extent is only known to be the quad).</summary>
        public HugeMask Mask(float measuredSize, bool wholeQuad = false, FootprintWorkBudget budget = null)
        {
            if (mask != null && !wholeQuad) return mask;
            HugeMask m = wholeQuad
                ? new HugeMask { U0 = 0f, V0 = 0f, U1 = 1f, V1 = 1f, MeasuredSize = measuredSize }
                : new HugeMask { U0 = opaqueMin.x, V0 = opaqueMin.y, U1 = opaqueMax.x, V1 = opaqueMax.y, MeasuredSize = measuredSize };
            for (int i = 0; i < contact.Count; i++) { budget?.Spend(); m.Contact.Add(RM_HugeFootprintKernel.Key(contact[i].x, contact[i].z)); }
            if (!wholeQuad) mask = m;
            return m;
        }
    }

    /// <summary>
    /// Opt-in for a huge PLANT. Selection wraps the whole drawn picture; pawns are blocked on the cells where the
    /// art touches the ground (per variant, measured from the art), scaled with growth. The root cell itself is
    /// never blocked: an impassable edifice there would wipe the plant (GenSpawn.SpawningWipes, BlocksPlanting).
    /// An extension with no variants (HugeThingsApi.OptInPlant's default) still gets the whole-picture
    /// selection and blocks nothing.
    /// </summary>
    public class RM_HugePlantExtension : DefModExtension
    {
        /// <summary>drawSize.x * visualMax the contact cells were measured at (the full-growth quad side).</summary>
        public float measuredSize = 0f;

        /// <summary>A3.12: the largest drawn side (drawSize.x x visual max) a giant may have before blocking is refused.</summary>
        public const float MaxDrawExtent = 200f;

        public List<HugePlantVariant> variants = new List<HugePlantVariant>();

        /// <summary>Below this growth the plant blocks nothing (a young fungus is not yet a wall).</summary>
        public float minGrowthToBlock = 0.25f;

        // ---- the room it reserves (HugeSpace.cs): nothing in the trunk, low growth only under the crown, giants a crown apart ----

        /// <summary>How far this plant keeps from other huge plants, as a share of its crown: 1 = the crowns touch and no more, 0.5 = it grows
        /// half into its neighbours (a close jungle), 1.5 = open ground between. The floor kept for low growth shrinks and widens with it.</summary>
        public float spacing = 1f;

        /// <summary>The largest drawn side, in cells, of a plant that may stand under this crown. 0 = a quarter of this plant's own drawn side,
        /// from 1.5 to 2.9 cells. A line of 3 or more lets the smaller signed-up plants stand under this one.</summary>
        public float underCrownMaxSize = 0f;

        /// <summary>The crown's width in cells at full growth. 0 = measured: the drawn side x the visible width of its pictures.</summary>
        public float crownWidth = 0f;

        /// <summary>False = pawns walk through the trunk (a jungle with a plant on nearly every cell); the trunk's cells are still kept free of
        /// other plants.</summary>
        public bool solidTrunk = true;

        /// <summary>False = only the plant's own cell is its trunk: a bush whose leaves lie on the ground has no trunk to keep clear.</summary>
        public bool keepTrunkClear = true;

        /// <summary>The crown's width in cells for a plant drawn `side` cells wide.</summary>
        public float CrownWidth(float side)
        {
            if (crownWidth > 0f) return crownWidth;
            float sum = 0f;
            int n = 0;
            foreach (HugePlantVariant v in variants)
            {
                if (v == null || v.opaqueMin == Vector2.zero && v.opaqueMax == Vector2.one) continue;   // a variant with no measured picture
                sum += v.opaqueMax.x - v.opaqueMin.x;
                n++;
            }
            return n == 0 ? side : side * sum / n;
        }

        /// <summary>Set at startup by HugeThingsApi.ValidateRenderer: false = selection only, no ground footprint.</summary>
        [Unsaved] public bool blockingSupported = true;

        /// <summary>Set at startup by HugeThingsApi.ValidateRenderer (owner ruling 2026-10-07 21:08): every measured picture
        /// touches the ground only in the plant's own cell, so the plant def itself was made Impassable.</summary>
        [Unsaved] public bool rootImpassable;

        [Unsaved] private HugePlantVariant union;
        [Unsaved] private HugeMask unionMask;

        /// <summary>The kernel mask for the picture drawn: the measured variant, or the union over the whole quad.</summary>
        public HugeMask MaskFor(HugePlantVariant v, bool measured, FootprintWorkBudget budget = null)
        {
            if (measured) return v.Mask(measuredSize, budget: budget);
            return unionMask ?? (unionMask = GetUnion(budget).Mask(measuredSize, wholeQuad: true, budget: budget));
        }

        public HugePlantVariant Find(string texture, FootprintWorkBudget budget = null)
        {
            if (texture == null) return null;
            for (int i = 0; i < variants.Count; i++)
            {
                budget?.Spend();
                if (variants[i] != null && variants[i].texture == texture) return variants[i];
            }
            return null;
        }

        /// <summary>For a picture the tool never measured (an immature or leafless graphic): every variant's
        /// contact cells together, and the full quad as the picture.</summary>
        public HugePlantVariant Union => GetUnion(null);

        public HugePlantVariant GetUnion(FootprintWorkBudget budget)
        {
            if (union != null) return union;
            var all = new HashSet<IntVec2>();
            foreach (HugePlantVariant variant in variants)
            {
                budget?.Spend();
                if (variant?.contact == null) continue;
                foreach (IntVec2 cell in variant.contact) { budget?.Spend(); all.Add(cell); }
            }
            budget?.Spend(all.Count);
            union = new HugePlantVariant { texture = null, contact = new List<IntVec2>(all) };
            return union;
        }

        public override IEnumerable<string> ConfigErrors()
        {
            foreach (string e in base.ConfigErrors()) yield return e;
            if (variants.Count > 0 && !(measuredSize > 0f && measuredSize < 200f)) yield return "RM_HugePlantExtension measuredSize " + measuredSize + " is not in (0, 200)";
            if (!(minGrowthToBlock >= 0f && minGrowthToBlock <= 1f)) yield return "RM_HugePlantExtension minGrowthToBlock " + minGrowthToBlock + " is not in [0, 1]";
            if (!(spacing > 0f && spacing <= 4f)) yield return "RM_HugePlantExtension spacing " + spacing + " is not in (0, 4]";
            if (!(underCrownMaxSize >= 0f && underCrownMaxSize <= MaxDrawExtent)) yield return "RM_HugePlantExtension underCrownMaxSize " + underCrownMaxSize + " is not in [0, " + MaxDrawExtent + "]";
            if (!(crownWidth >= 0f && crownWidth <= MaxDrawExtent)) yield return "RM_HugePlantExtension crownWidth " + crownWidth + " is not in [0, " + MaxDrawExtent + "]";
            HashSet<string> names = new HashSet<string>();
            for (int i = 0; i < variants.Count; i++)
            {
                // PLANT_FOOTPRINT_HARDENING_1 (A3.12): a null <li> variant, and contact cells outside the measured frame
                // (dx within +-measuredSize/2 of the root column, dz in [0, measuredSize)), are data errors.
                if (variants[i] == null) { yield return "RM_HugePlantExtension variant " + i + " is null (an empty <li>)"; continue; }
                if (variants[i].contact == null) { yield return "RM_HugePlantExtension variant " + i + " has a null contact list"; continue; }
                float half = measuredSize / 2f + 1f;
                foreach (IntVec2 c in variants[i].contact)
                {
                    if (c.x < -half || c.x > half || c.z < 0 || c.z > measuredSize)
                    {
                        yield return "RM_HugePlantExtension variant " + variants[i].texture + " contact cell " + c + " is outside its measured frame (size " + measuredSize + ")";
                        break;
                    }
                }
                if (variants[i].texture.NullOrEmpty()) yield return "RM_HugePlantExtension variant " + i + " has no texture";
                else if (!names.Add(variants[i].texture)) yield return "RM_HugePlantExtension variant " + variants[i].texture + " is listed twice";
                Vector2 mn = variants[i].opaqueMin, mx = variants[i].opaqueMax;
                if (!(mn.x >= 0f && mn.y >= 0f && mx.x <= 1f && mx.y <= 1f && mn.x < mx.x && mn.y < mx.y))
                    yield return "RM_HugePlantExtension variant " + variants[i].texture + " opaque box " + mn + ".." + mx + " is not inside 0..1";
                if (variants[i].contact.Contains(IntVec2.Zero)) yield return "RM_HugePlantExtension variant " + variants[i].texture + " blocks the root cell";
            }
        }
    }

    /// <summary>
    /// Opt-in for a huge PAWN race: a selection hitbox of (drawn body size x hitboxFraction) cells, centred
    /// on the pawn, never smaller than its footprint (Large Pawns' square when present).
    /// </summary>
    public class RM_HugePawnExtension : DefModExtension
    {
        /// <summary>Share of the current life stage's drawSize that counts as body (sprites carry margin).</summary>
        public float hitboxFraction = 0.6f;
    }
}
