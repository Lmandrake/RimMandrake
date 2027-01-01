using System.Collections.Generic;
using System.Linq;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Graffiti
{
    // GRAFFITI_PUNK_IDEOLIGION_SCOPE_1 mechanism 4's Designator placer
    // (design §2.2's "Designator" placer column). Marks a wall cell for
    // graffiti the way vanilla marks a cell for mining or planting - a
    // DesignationDef the pawn later fulfils. Fork F6 (ruled 2026-10-09,
    // "full designator + bill - choose mark, choose wall";
    // GRAFFITI_DESIGNATOR_MARK_CHOICE_1): clicking the gizmo opens a float
    // menu of every designatorEligible mark plus "any", the same shape as
    // vanilla Designator_Build's stuff menu. The choice is stored per cell in
    // MapComponent_GraffitiOrders; "any" (null) leaves the pick to
    // GraffitiPool.PickForDesignator at paint time.
    public class Designator_PaintGraffitiMark : Designator_Cells
    {
        private ThingDef chosenMark;
        private Pawn chosenSubject;
        private Faction chosenFaction;
        /// <summary>Run 2: this designator's orders are painted in luminous pigment (Designator_PaintLuminousMark).</summary>
        protected bool luminousOrder;
        public Designator_PaintGraffitiMark()
        {
            // Plain string literals, matching this mod's existing
            // convention (RM_GraffitiMod.cs's settings labels) - no
            // Languages/ keyed-string infra exists here yet to route
            // .Translate() through.
            defaultLabel = "Paint graffiti here";
            defaultDesc = "Choose a mark, or let the painter pick, then place the order on open floor directly south of a wall for a colonist doing Art work to paint.";
            icon = ContentFinder<Texture2D>.Get("Things/Filth/Art/RM_Graffiti_Vandal/vandal_0", reportFailure: false);
            useMouseIcon = true;
            soundDragSustain = SoundDefOf.Designate_DragStandard;
            soundDragChanged = SoundDefOf.Designate_DragStandard_Changed;
            soundSucceeded = SoundDefOf.Designate_Claim;
            hotKey = KeyBindingDefOf.Misc2;
        }

        protected override DesignationDef Designation => RMGraffitiDefOf.RM_PaintGraffitiHere;

        // Fix pass A-F20: with painting switched off nobody takes an order, so none is offered.
        public override bool Visible => RM_GraffitiSettings.paintingEnabled && base.Visible;

        public override AcceptanceReport CanDesignateCell(IntVec3 loc)
        {
            if (!loc.InBounds(Map))
            {
                return false;
            }
            if (!RM_GraffitiSettings.paintingEnabled) return "Graffiti painting is switched off in Mod Settings.";
            if (Map.designationManager.DesignationAt(loc, RMGraffitiDefOf.RM_PaintGraffitiHere) != null)
            {
                return false;
            }
            // Coarse but honest: reuse the same "is there a cardinal wall
            // nearby" search the job itself later uses, so this refuses a
            // designation nowhere near any wall at all rather than
            // accepting it and letting it sit unworked forever.
            // GPT deep review 2026-10-22 #5: the job paints the CLICKED cell, so that cell itself must stand against a wall
            // (a wall merely "nearby" accepted orders that painted open floor)
            if (!loc.Standable(Map) || !GraffitiJobUtility.HasCardinalWall(loc, Map))
            {
                return "Select an open floor cell directly south of a wall.";
            }
            if (GraffitiJobUtility.FaceTooShort(loc, Map)) return RM_GraffitiKernel.StubRefusal;     // 0.3.7 (review 036 R4)
            if (!GraffitiJobUtility.OnFace(loc, Map))
            {
                return "Paint goes on a wall's face: stand south of the wall, where its face is in view.";
            }
            // 0.3.8 (review 037 N3): a cross-out order whose mark is already crossed out was taken, used up and nothing said
            if (chosenMark == RMGraffitiDefOf.RM_Graffiti_CrossOut)
            {
                Filth_Mark struck = JobDriver_PaintGraffiti.MarkStruckFrom(loc, Map);
                if (struck != null && struck.defaced) return RM_GraffitiKernel.AlreadyCrossedRefusal;
            }
            // Bar player_orders: the player gets exactly the marks ordered. Two orders whose marks would overlap on the wall cannot both be
            // painted: the second goes over the first (Filth_Mark.MakeMark), so three orders side by side left one mark (visit 1 on ArchBig,
            // 2026-12-06, sc_player_orders: painted 1 of 3). The second order is refused at the click instead, in words.
            float mine = chosenMark != null ? GraffitiPool.WidthOf(chosenMark) : 1f;
            MapComponent_GraffitiOrders orders = MapComponent_GraffitiOrders.For(Map);
            foreach (Designation d in Map.designationManager.SpawnedDesignationsOfDef(RMGraffitiDefOf.RM_PaintGraffitiHere))
            {
                IntVec3 o = d.target.Cell;
                if (o.z != loc.z || o == loc) continue;
                float theirs = GraffitiPool.WidthOf(orders?.OrderAt(o)) ;
                if (System.Math.Abs(o.x - loc.x) < (mine + theirs) / 2f)
                {
                    return "Too close to another paint order: the two marks would cover each other.";
                }
            }
            // 0.2.3 (review C6): luminous pigment is a colonist's lasting work; an order beside it is refused rather than painting over it
            if (GraffitiJobUtility.CoversLuminousBeside(loc, Map, mine)) return "This would paint over a luminous mark beside it.";
            return true;
        }

        public override void ProcessInput(Event ev)
        {
            if (!CheckCanInteract())
            {
                return;
            }
            List<FloatMenuOption> options = new List<FloatMenuOption>
            {
                new FloatMenuOption("Any mark (painter's pick)", delegate
                {
                    chosenMark = null;
                    chosenSubject = null;
                    chosenFaction = null;
                    base.ProcessInput(ev);
                })
            };
            // Fix pass A-F21: a mark nobody on this map may paint (a faith's glyph none of them holds, a crossed-out crown) is shown greyed with
            // the reason, not taken as an order that would wait for good.
            List<Pawn> hands = Map?.mapPawns.FreeColonistsSpawned.ToList() ?? new List<Pawn>();
            foreach (ThingDef d in GraffitiPool.AllDesignatorEligible().OrderBy(d => d.label))
            {
                ThingDef local = d;
                if (hands.Count > 0 && !hands.Any(p => GraffitiPool.PainterMayPaint(local, p)))
                {
                    string why = GraffitiPool.WhyNot(local, hands[0]);
                    options.Add(new FloatMenuOption(local.LabelCap + " (" + (string.IsNullOrEmpty(why) ? "nobody here would paint it" : "nobody here: " + why) + ")", null, local));
                    continue;
                }
                options.Add(new FloatMenuOption(local.LabelCap, delegate
                {
                    chosenMark = local;
                    chosenSubject = null;
                    chosenFaction = null;
                    ModExtension_Graffiti ext = local.GetModExtension<ModExtension_Graffiti>();
                    if (ext != null && ext.hasSubject)
                    {
                        ChooseWhom(ev, ext);
                    }
                    else if (ext != null && ext.meaning == RM_Meaning.Insult)
                    {
                        ChooseFaction(ev);
                    }
                    else
                    {
                        base.ProcessInput(ev);
                    }
                }, local));
            }
            Find.WindowStack.Add(new FloatMenu(options));
        }

        /// <summary>A mark about someone asks who: the colonists, or for a memorial the colony's dead.</summary>
        private void ChooseWhom(Event ev, ModExtension_Graffiti ext)
        {
            IEnumerable<Pawn> who = ext.meaning == RM_Meaning.Memorial
                ? Find.WorldPawns.AllPawnsDead.Concat(Map.mapPawns.AllPawns.Where(p => p.Dead)).Where(p => p.Faction == Faction.OfPlayer && p.RaceProps.Humanlike)
                : Map.mapPawns.FreeColonists;
            List<FloatMenuOption> options = who.OrderBy(p => p.LabelShort).Select(p => new FloatMenuOption(p.LabelShort, delegate
            {
                chosenSubject = p;
                base.ProcessInput(ev);
            })).ToList();
            if (options.Count == 0)
            {
                options.Add(new FloatMenuOption("Nobody to paint about (a memorial needs a dead colonist)", null));
            }
            Find.WindowStack.Add(new FloatMenu(options));
        }

        private void ChooseFaction(Event ev)
        {
            List<FloatMenuOption> options = Find.FactionManager.AllFactionsVisibleInViewOrder.Where(f => !f.IsPlayer && !f.Hidden).Select(f => new FloatMenuOption(f.Name, delegate
            {
                chosenFaction = f;
                base.ProcessInput(ev);
            })).ToList();
            if (options.Count == 0)
            {
                options.Add(new FloatMenuOption("Nobody to insult", null));
            }
            Find.WindowStack.Add(new FloatMenu(options));
        }

        public override void DesignateSingleCell(IntVec3 c)
        {
            Map.designationManager.AddDesignation(new Designation(c, RMGraffitiDefOf.RM_PaintGraffitiHere));
            MapComponent_GraffitiOrders.For(Map)?.SetOrder(c, chosenMark, chosenSubject, chosenFaction, luminousOrder);
        }
    }
}
