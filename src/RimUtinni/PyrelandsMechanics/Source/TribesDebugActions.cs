using LudeonTK;
using RimMandrake.Pyrelands;
using RimWorld;
using Verse;

namespace RimMandrake.Utinni.PyrelandsMechanics
{
    /// <summary>Dev-mode actions (debug menu, "Deep Desert Tribes"), so a walk does not have to wait for the fire clock's
    /// roll or the storyteller: the same code paths, minus the dice.</summary>
    public static class RUT_TribesDebugActions
    {
        [DebugAction("Deep Desert Tribes", "Send fire rite to...", actionType = DebugActionType.ToolMap, allowedGameStates = AllowedGameStates.PlayingOnMap)]
        private static void SendRite()
        {
            Report(TribesParty.Send(Find.CurrentMap, UI.MouseCell(), lightsFire: true, out _));
        }

        [DebugAction("Deep Desert Tribes", "Send harvest visit to...", actionType = DebugActionType.ToolMap, allowedGameStates = AllowedGameStates.PlayingOnMap)]
        private static void SendVisit()
        {
            Report(TribesParty.Send(Find.CurrentMap, UI.MouseCell(), lightsFire: false, out _));
        }

        [DebugAction("Deep Desert Tribes", "End the grudge", actionType = DebugActionType.Action, allowedGameStates = AllowedGameStates.PlayingOnMap)]
        private static void EndGrudge()
        {
            RUT_TribesProbe.ClearGrudge(" ");
            Messages.Message("The Tribes' grudge is ended.", MessageTypeDefOf.NeutralEvent, historical: false);
        }

        private static void Report(bool sent)
        {
            if (sent) return;
            string why = TribesParty.Refusal(Find.CurrentMap) ?? "no way in, or nobody could be made";
            Messages.Message("No party was sent: " + why + ".", MessageTypeDefOf.RejectInput, historical: false);
        }
    }
}
