using System;
using System.Collections.Generic;
using Verse;

namespace RimMandrake.CreatureBehaviors
{
    // ════════════════════════════════════════════════════════════════════
    // The grid's second store: what rolls, slides, crawls on treads or steps on metal feet (RM_Gait) leaves here
    // instead of a footprint picture. Same erase API, same ageing, same mesh flag, its own records and its own layer
    // (RM_SectionLayer_RollTracks). Allocated on the first such step.
    //
    // A track runs on from cell to cell. When a body comes into a cell heading d, the cell behind it (d back) gets its
    // way out and the new cell its way in, so nothing about the pawn has to be remembered or saved.
    // ════════════════════════════════════════════════════════════════════
    public partial class RM_MapComponent_TrackGrid
    {
        private RM_RollPool rolls;
        private List<string> rollKeys = new List<string>();
        private List<RM_GaitSpec> rollSpecs = new List<RM_GaitSpec>();
        private readonly Dictionary<RM_GaitSpec, ushort> styleOf = new Dictionary<RM_GaitSpec, ushort>();
        private readonly RM_RollRecord[] rollsHere = new RM_RollRecord[RM_RollPool.PerCell];

        public RM_RollPool Rolls => rolls;

        private void RecordRoll(Pawn pawn, RM_GaitSpec spec)
        {
            if (spec.kind == RM_GaitKind.Hover) return;
            long started = System.Diagnostics.Stopwatch.GetTimestamp();
            IntVec3 c = pawn.Position;
            int dir = HeadingOf(pawn), now = Find.TickManager.TicksGame;
            if (rolls == null) rolls = new RM_RollPool(map.Size.x, map.Size.z, RM_CreatureBehaviorsSettings.trackPoolCap);
            ushort style = RollStyleFor(spec);
            if (spec.Rolls)
            {
                IntVec3 back = Behind(c, dir);
                if (back.InBounds(map))
                {
                    int b = map.cellIndices.CellToIndex(back);
                    if (rolls.Leave(b, dir, style)) DrawSoon(back);
                    else if (RM_TrackGridPatches.SurfaceAt(back, map) != null)
                    {
                        // it stood there when it set out: the track begins under it
                        LostSoon(rolls.Write(b, now, -1, dir, style));
                        DrawSoon(back);
                    }
                }
            }
            LostSoon(rolls.Write(map.cellIndices.CellToIndex(c), now, dir, -1, style));
            DrawSoon(c);
            RM_TrackGridDiag.NotedRoll(pawn, spec, System.Diagnostics.Stopwatch.GetTimestamp() - started);
        }

        /// <summary>A rolling body went onto ground that takes no tracks: its last track runs to the edge.</summary>
        public void RollOff(Pawn pawn)
        {
            if (rolls == null || rolls.Count == 0 || !RM_Gait.Rolls(pawn, null, out RM_GaitSpec spec) || !spec.Rolls) return;
            int dir = HeadingOf(pawn);
            IntVec3 back = Behind(pawn.Position, dir);
            if (back.InBounds(map) && rolls.Leave(map.cellIndices.CellToIndex(back), dir, RollStyleFor(spec))) DrawSoon(back);
        }

        private static int HeadingOf(Pawn pawn)
        {
            return RM_TrackPool.QuantizeDirection(pawn.pather?.lastMoveDirection ?? pawn.Rotation.AsAngle);
        }

        private static IntVec3 Behind(IntVec3 c, int dir) => new IntVec3(c.x - RM_RollLay.StepX(dir), 0, c.z - RM_RollLay.StepZ(dir));

        public bool TryGetRollStyle(ushort style, out RM_GaitSpec spec)
        {
            spec = default(RM_GaitSpec);
            if (style >= rollSpecs.Count) return false;
            spec = rollSpecs[style];
            return spec.kind != RM_GaitKind.Auto;
        }

        private ushort RollStyleFor(RM_GaitSpec spec)
        {
            if (styleOf.TryGetValue(spec, out ushort had)) return had;
            string key = spec.Key;
            int i = rollKeys.IndexOf(key);
            if (i < 0)
            {
                i = rollKeys.Count;
                rollKeys.Add(key);
                rollSpecs.Add(spec);
            }
            styleOf[spec] = (ushort)i;
            return (ushort)i;
        }

        /// <summary>The newest rolled track of a cell, told as a print, for the erasers that ask whether a cell holds a mark.</summary>
        private bool TryGetRollAsPrint(int index, out RM_TrackRecord rec)
        {
            rec = default(RM_TrackRecord);
            if (rolls == null || rolls.At(index, rollsHere) == 0) return false;
            RM_RollRecord r = rollsHere[0];
            rec = new RM_TrackRecord { cell = index, tick = r.tick, bits = (byte)Math.Max(0, (int)r.inDir), style = RM_TrackPool.StyleMask };
            return true;
        }

        private bool ClearRoll(int index)
        {
            if (rolls == null || !rolls.Clear(index)) return false;
            DrawSoon(map.cellIndices.IndexToCell(index));
            return true;
        }

        private void LostSoon(int index)
        {
            if (index >= 0) DrawSoon(map.cellIndices.IndexToCell(index));
        }

        /// <summary>A mark cuts into the marks round it and ends where its next piece is gone, so a change at the border of a
        /// section shows in the next section as well.</summary>
        private void DrawSoon(IntVec3 c)
        {
            DirtySoon(c);
            int x = c.x % Section.Size, z = c.z % Section.Size;
            if (x > 0 && x < Section.Size - 1 && z > 0 && z < Section.Size - 1) return;
            for (int i = 0; i < 8; i++)
            {
                IntVec3 n = new IntVec3(c.x + RM_RollLay.StepX(i), 0, c.z + RM_RollLay.StepZ(i));
                if (n.InBounds(map)) DirtySoon(n);
            }
        }

        // The steps of a quarter of a second are drawn together, at any speed of the game: the body stands over its newest
        // track anyway. danger: at triple speed a crowd of machines asks for a redraw of the same section every tick.
        private const float DrawEvery = 0.25f;
        private float drawnAt = -1f;
        private readonly Dictionary<int, IntVec3> drawSoon = new Dictionary<int, IntVec3>();

        private void DirtySoon(IntVec3 c) { drawSoon[c.x / Section.Size * 1024 + c.z / Section.Size] = c; }

        private void DrawRolls()
        {
            if (drawSoon.Count == 0) return;
            float now = UnityEngine.Time.realtimeSinceStartup;
            if (now - drawnAt < DrawEvery && now >= drawnAt) return;
            drawnAt = now;
            foreach (KeyValuePair<int, IntVec3> s in drawSoon) Dirty(s.Value);
            drawSoon.Clear();
        }

        private void DirtyIndex(int index)
        {
            if (index >= 0) Dirty(map.cellIndices.IndexToCell(index));
        }

        private void ExposeRolls()
        {
            byte[] data = Scribe.mode == LoadSaveMode.Saving && rolls != null && rolls.Count > 0 ? rolls.ToBytes() : null;
            DataExposeUtility.LookByteArray(ref data, "rollRecords");
            Scribe_Collections.Look(ref rollKeys, "rollStyles", LookMode.Value);
            if (Scribe.mode != LoadSaveMode.LoadingVars) return;
            if (rollKeys == null) rollKeys = new List<string>();
            rollSpecs.Clear();
            styleOf.Clear();
            foreach (string key in rollKeys)
            {
                RM_GaitSpec.TryParse(key, out RM_GaitSpec s);
                rollSpecs.Add(s);
            }
            rolls = null;
            if (data == null) return;
            rolls = RM_RollPool.FromBytes(data, map.Size.x, map.Size.z, RM_CreatureBehaviorsSettings.trackPoolCap, out string error);
            if (rolls == null) Log.Warning("[RM CreatureBehaviors] wheel tracks not restored (" + error + "); starting empty.");
        }
    }
}
