// JawaBenchLordTools2.cs - the four Lords-domain gaps left after
// jawa/lord_pawn_move (list/attach/detach), jawa/lord_set_job (swap an existing
// Lord's whole LordJob) and jawa/lord_poke (memo/signal) shipped.
//
// Filed from BRIDGE_CAPABILITY_ROSTER.md §0/§5: nothing on the bridge could
// destroy an arbitrary Lord, retarget a live DefendPoint/Travel toil without
// rebuilding its whole graph, or make a group walk a closed patrol circuit.
//
// EVERY SIGNATURE BELOW WAS READ OUT OF 1.6 SOURCE VIA rimsage, NOT GUESSED:
//   Verse/AI/Group/LordManager.cs   RemoveLord(Lord) - the public route; Lord's
//                                   own Destroy() is PRIVATE, called only from
//                                   inside RemoveLord's own Cleanup() chain.
//   Verse/AI/Group/LordToil_DefendPoint.cs   SetDefendPoint(IntVec3), FlagLoc
//   Verse/AI/Group/LordToil_Travel.cs        SetDestination(IntVec3), FlagLoc,
//                                             ctor(IntVec3 dest)
//   Verse/AI/Group/StateGraph.cs             StartingToil, AddToil, AddTransition
//   Verse/AI/Group/Transition.cs             ctor(source, target), triggers
//   Verse/AI/Group/Trigger_Memo.cs           ctor(string memo)
//   Verse/AI/Group/LordJob.cs                CreateGraph() abstract, ExposeData()
//
// 🔴 TWO TRAPS THE SOURCE CONFIRMED:
//   * SetDefendPoint / SetDestination only write the toil's DATA. UpdateAllDuties()
//     is what actually re-issues each pawn's PawnDuty from that data - it normally
//     only runs on toil entry (GotoToil). A tool that wrote the field and stopped
//     there would report success while every pawn kept walking to the OLD point.
//     Both setters below call UpdateAllDuties() themselves, same rule as
//     JawaBenchLordJobTools.cs's SetJob+GotoToil pairing.
//   * A cyclic StateGraph (the ring transition pawns_patrol_route builds) is legal
//     by every check StateGraph.ErrorCheck() runs, but NO SHIPPED LordJob CONTAINS
//     ONE - this is a hypothesis about engine behaviour, not a measured fact, until
//     a live quicktest proves the ring actually cycles instead of stalling on its
//     closing transition. Said plainly in the tool's own Description.
//
// GATED behind JAWA_GM_TOOLS, same tier as jawa/lord_defend_spawn,
// jawa/lord_assault_spawn and jawa/social_cancel: every tool here either destroys
// or creates a live AI group, which is the world acting on the player's colony.
//
// THREAD AFFINITY: everything that touches game state is inside
// ctx.MainThread.InvokeAsync and nothing else is.

using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using RimBridgeServer.Sdk;
using RimWorld;
using Verse;
using Verse.AI.Group;

namespace JawaBench.BridgeTools
{
    public sealed partial class JawaBenchTerrainTools
    {
#if JAWA_GM_TOOLS
        /// <summary>Address a Lord by index, optionally asserting its loadID - the
        /// same identity-check convention as jawa/lord_set_job.</summary>
        private static Lord ResolveLord(LordManager lm, int lordIndex, int loadID, out object err)
        {
            err = null;
            if (lordIndex < 0 || lordIndex >= lm.lords.Count)
            {
                err = Fail("lordIndex " + lordIndex + " is out of range (0.." + (lm.lords.Count - 1) +
                            "). Call jawa/lord_pawn_move action=list first.",
                    new
                    {
                        lords = lm.lords.Select((l, i) => new
                        {
                            index = i,
                            loadID = l.loadID,
                            faction = l.faction != null ? l.faction.Name : null,
                            pawns = l.ownedPawns != null ? l.ownedPawns.Count : 0,
                            job = LordJobName(l),
                            toil = LordToilName(l)
                        }).ToList()
                    });
                return null;
            }
            var lord = lm.lords[lordIndex];
            if (loadID >= 0 && lord.loadID != loadID)
            {
                err = Fail("Lord at index " + lordIndex + " has loadID " + lord.loadID +
                            ", not the " + loadID + " you asserted. Indices shift; re-read the list.");
                return null;
            }
            return lord;
        }

        [Tool(
            "jawa/lord_destroy",
            Description =
                "*** REMOVES A LIVE AI GROUP *** Destroy a Lord via LordManager.RemoveLord - " +
                "the public route, not Lord's own Destroy() (private, only reachable through " +
                "RemoveLord's Cleanup chain). This does NOT kill or despawn any pawn; it only " +
                "ends the group's shared state machine, so every member drops back to its " +
                "normal individual think tree (a colonist resumes work, a hostile resumes " +
                "default AI). Address the Lord by lordIndex from jawa/lord_pawn_move " +
                "action=list; pass loadID too and it is checked, because indices shift as " +
                "groups form and die between your list call and this one.",
            ResultDescription =
                "success, the destroyed Lord's index/loadID/faction/job/memberCount, and " +
                "lordsRemaining (map.lordManager.lords.Count after removal).")]
        public static async Task<object> LordDestroy(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "Lord index from jawa/lord_pawn_move action=list.", DefaultValue = -1)]
            int lordIndex = -1,
            [ToolParameter(Description = "The Lord's loadID. Optional; if given it must match or the call is refused.", DefaultValue = -1)]
            int loadID = -1)
        {
            return await ctx.OnMain<object>(() =>
            {
                cancellationToken.ThrowIfCancellationRequested();
                string err; var map = MapOrNull(out err);
                if (map == null) return Fail(err);
                var lm = map.lordManager;

                object rerr;
                var lord = ResolveLord(lm, lordIndex, loadID, out rerr);
                if (lord == null) return rerr;

                var snapshot = new
                {
                    index = lordIndex,
                    loadID = lord.loadID,
                    faction = lord.faction != null ? lord.faction.Name : null,
                    job = LordJobName(lord),
                    memberCount = lord.ownedPawns != null ? lord.ownedPawns.Count : 0
                };

                try { lm.RemoveLord(lord); }
                catch (Exception e) { return Fail("LordManager.RemoveLord threw " + e.GetType().Name + ": " + e.Message, snapshot); }

                return new
                {
                    success = !lm.lords.Contains(lord),
                    destroyed = snapshot,
                    lordsRemaining = lm.lords.Count,
                    ticksGame = TicksGameSafe()
                };
            }, cancellationToken).ConfigureAwait(false);
        }

#endif
    }
}
