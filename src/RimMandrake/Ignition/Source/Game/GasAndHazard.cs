// The native gas adapter (contract GasSource): vanilla GasGrid is read in place, never copied into an Ignition store;
// and the one harmful breathing-height exposure per cell (hazardHead) that the breathing watch charges.
using System;
using System.Collections.Generic;
using Verse;

namespace RimMandrake.Ignition
{
    public enum DeckKind { Grated = 0, Solid = 1 }

    public partial class RM_IgnitionMapComponent
    {
        /// <summary>Harmful irritancy of native ToxGas at full density, against Ignition smoke's irritancy of 1.</summary>
        public const float ToxGasHarm = 1.5f;

        private readonly Dictionary<int, DeckKind> decks = new Dictionary<int, DeckKind>();
        private readonly List<int> gasCells = new List<int>();

        public bool HasDeckAt(int i) => decks.ContainsKey(i);
        public bool TryGetDeck(int i, out DeckKind kind) => decks.TryGetValue(i, out kind);

        /// <summary>AirWave: a declared deck over cells (grated: air and fire pass vertically; solid: blocked).</summary>
        public void RegisterDeck(IEnumerable<IntVec3> cells, DeckKind kind)
        {
            foreach (IntVec3 c in cells) if (c.InBounds(map)) decks[Idx(c)] = kind;
        }

        public void UnregisterDeck(IEnumerable<IntVec3> cells)
        {
            foreach (IntVec3 c in cells) if (c.InBounds(map)) decks.Remove(Idx(c));
        }

        private void TickGasAdapter(int t)
        {
            for (int k = 0; k < gasCells.Count; k++)
            {
                int i = gasCells[k];
                gasBlindSmoke[i] = gasToxGas[i] = gasRotStink[i] = gasDeadlifeDust[i] = gasHead[i] = 0f;
            }
            gasCells.Clear();
            GasGrid grid = map.gasGrid;
            double mass = 0;
            if (grid != null && grid.CalculateGasEffects)
            {
                for (int i = 0; i < N; i++)
                {
                    uint packed = grid.GetDirect(i);
                    if (packed == 0) continue;
                    float smoke = (packed & 0xFF) / 255f;
                    float tox = ((packed >> 8) & 0xFF) / 255f;
                    float rot = ((packed >> 16) & 0xFF) / 255f;
                    float dust = ((packed >> 24) & 0xFF) / 255f;
                    gasBlindSmoke[i] = smoke;
                    gasToxGas[i] = tox;
                    gasRotStink[i] = rot;
                    gasDeadlifeDust[i] = dust;
                    gasHead[i] = smoke + tox + rot + dust;
                    mass += gasHead[i];
                    gasCells.Add(i);
                }
            }
            gasMassOnMap = (float)mass;
        }

        /// <summary>The one-sample union: Ignition smoke plus harmful native gas. Native BlindSmoke adds nothing (its
        /// vanilla breathing default is harmless) and RotStink keeps its own vanilla effect.</summary>
        private void WriteHazard()
        {
            float danger = Math.Max(0f, S.SmokeDangerScale);
            for (int i = 0; i < N; i++)
            {
                float h = smokeHead[i] * danger + gasToxGas[i] * ToxGasHarm;
                hazardHead[i] = h > 0f ? h : 0f;
            }
        }
    }
}
