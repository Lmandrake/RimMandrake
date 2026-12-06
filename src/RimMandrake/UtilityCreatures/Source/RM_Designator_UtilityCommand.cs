using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.UtilityCreatures
{
	/// <summary>
	/// Drag-area designator opened by the trained animal's gizmo button (R_COMMAND_LIKE_ATTACK_TARGET).
	/// Collects the whole dragged rectangle on release and delegates ONCE to CompUtilityCreature.TryIssueCommand,
	/// enforcing R_FOOTPRINT_REFUSED_WHOLE and refused_at_drag with a single RejectInput message on refusal.
	/// </summary>
	public class RM_Designator_UtilityCommand : Designator_Cells
	{
		private readonly Pawn animal;
		private readonly RM_CommandKind kind;

		public override bool DragDrawMeasurements => true;

		public override DrawStyleCategoryDef DrawStyleCategory => DrawStyleCategoryDefOf.Areas;

		public RM_Designator_UtilityCommand(Pawn animal, RM_CommandKind kind)
		{
			this.animal = animal;
			this.kind = kind;
			bool isDig = kind == RM_CommandKind.DigPit;
			defaultLabel = isDig ? "Dig pit" : "Clear trees";
			defaultDesc = isDig
				? "Drag the pit footprint for this animal to dig."
				: "Drag an area for this animal to clear of trees.";
			icon = ContentFinder<Texture2D>.Get(isDig ? "UI/Designators/Mine" : "UI/Designators/HarvestWood", false) ?? BaseContent.BadTex;
			soundDragSustain = SoundDefOf.Designate_DragAreaAdd;
			soundDragChanged = SoundDefOf.Designate_DragZone_Changed;
			soundSucceeded = SoundDefOf.Designate_ZoneAdd;
			useMouseIcon = true;
		}

		public override AcceptanceReport CanDesignateCell(IntVec3 loc)
		{
			if (Map == null || !loc.InBounds(Map) || loc.Fogged(Map))
			{
				return false;
			}
			return true;
		}

		public override void DesignateSingleCell(IntVec3 c)
		{
			DispatchDrag(new List<IntVec3> { c });
		}

		public override void DesignateMultiCell(IEnumerable<IntVec3> cells)
		{
			var list = new List<IntVec3>();
			if (cells != null)
			{
				foreach (IntVec3 c in cells)
				{
					list.Add(c);
				}
			}
			DispatchDrag(list);
		}

		private void DispatchDrag(List<IntVec3> cells)
		{
			CompUtilityCreature comp = animal?.TryGetComp<CompUtilityCreature>();
			if (comp == null)
			{
				Messages.Message("Cannot command: animal is no longer available.", MessageTypeDefOf.RejectInput, false);
				Find.DesignatorManager.Deselect();
				return;
			}
			RM_OrderValidationResult res = comp.TryIssueCommand(cells);
			if (res.Accepted)
			{
				FinalizeDesignationSucceeded();
			}
			else
			{
				FinalizeDesignationFailed();
			}
			Find.DesignatorManager.Deselect();
		}
	}
}
