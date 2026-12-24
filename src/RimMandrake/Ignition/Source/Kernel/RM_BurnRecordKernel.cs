// Pure C# fire-start mark & burn-lineage kernel (Game/FireStartMark.cs, bar fire_start_mark, Ignition 0.2.0).
// Bar: "After a large fire the player finds a mark on the map where the fire started and reads what lit it."
// Tracks each fire's origin cell, cause and actor through spread, extinction and save/load; places a selectable mark
// once the fire reaches LargeFireCells; formats plain cause text (lightning, blast, order, named creature/device,
// or unknown); fades the mark with the burn scar. Zero Verse/UnityEngine dependencies.
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition
{
    public sealed class RM_FireIncident
    {
        public int Id;
        public Cell2 Origin;
        public string Cause;
        public string Actor;
        public int StartTick;
        public int LastActiveTick;
        public int BurnedCells;
        public bool MarkPlaced;
        public int MarkPlacedTick;
        public bool MarkFaded;
    }

    public struct BurnRecordSnapshot
    {
        public int NextId;
        public List<RM_FireIncident> Incidents;
        public List<KeyValuePair<Cell2, int>> CellToIncident;
    }

    public sealed class RM_BurnRecordKernel
    {
        /// <summary>Minimum distinct burning/burned cells for a fire to count as a large fire that leaves a start mark.</summary>
        public const int LargeFireCells = 6;

        /// <summary>How long a fire-start mark lingers before fading with the scar (5 in-game days, matching soot/scar life).</summary>
        public const int MarkFadeTicks = 300000;

        /// <summary>Minimum lifetime before plant regrowth on the origin cell can fade the mark (1 in-game day).</summary>
        public const int MinMarkTicksBeforeRegrowthFade = 60000;

        /// <summary>Quiet ticks after last activity before an incident releases its cells (6 game hours), allowing
        /// repeat fires on regrown ground to start fresh incidents and bounding save size.</summary>
        public const int IncidentQuietTicks = 15000;

        private int _nextId = 1;
        private readonly Dictionary<int, RM_FireIncident> _incidents = new Dictionary<int, RM_FireIncident>();
        private readonly Dictionary<Cell2, int> _cellToIncident = new Dictionary<Cell2, int>();

        public IReadOnlyDictionary<int, RM_FireIncident> Incidents => _incidents;

        /// <summary>Record a new fire ignition at origin (or attach to an active incident if origin already belongs to one).</summary>
        public RM_FireIncident NoteOrigin(Cell2 origin, int tick, string cause, string actor)
        {
            if (_cellToIncident.TryGetValue(origin, out int existingId) && _incidents.TryGetValue(existingId, out RM_FireIncident existing))
            {
                if (tick - existing.LastActiveTick < IncidentQuietTicks)
                {
                    existing.LastActiveTick = Math.Max(existing.LastActiveTick, tick);
                    return existing;
                }
                _cellToIncident.Remove(origin);
            }
            var inc = new RM_FireIncident
            {
                Id = _nextId++,
                Origin = origin,
                Cause = NormalizeCause(cause),
                Actor = NormalizeActor(actor),
                StartTick = tick,
                LastActiveTick = tick,
                BurnedCells = 1,
                MarkPlaced = false,
                MarkPlacedTick = -1,
                MarkFaded = false,
            };
            _incidents[inc.Id] = inc;
            _cellToIncident[origin] = inc.Id;
            return inc;
        }

        /// <summary>Record fire spread (direct, ember, or multi-cell blast) from source to target, preserving origin
        /// lineage and counting cells. If target was just registered as an isolated 1-cell origin on the same tick
        /// (because Light's onIgnited runs before Step's onSpread), re-parent it into source's incident.</summary>
        public RM_FireIncident NoteSpread(Cell2 source, Cell2 target, int tick, string fallbackCause = "unknown", string fallbackActor = "unknown")
        {
            if (!_cellToIncident.TryGetValue(source, out int id) || !_incidents.TryGetValue(id, out RM_FireIncident inc)
                || tick - inc.LastActiveTick >= IncidentQuietTicks)
            {
                inc = NoteOrigin(source, tick, fallbackCause, fallbackActor);
            }
            inc.LastActiveTick = Math.Max(inc.LastActiveTick, tick);
            if (_cellToIncident.TryGetValue(target, out int prevId))
            {
                if (prevId == inc.Id) return inc;
                if (_incidents.TryGetValue(prevId, out RM_FireIncident prev))
                {
                    bool sameTickSolo = prev.StartTick == tick && prev.BurnedCells == 1 && !prev.MarkPlaced;
                    bool staleOld = tick - prev.LastActiveTick >= IncidentQuietTicks;
                    if (!sameTickSolo && !staleOld) return inc;
                    if (sameTickSolo) _incidents.Remove(prevId);
                }
            }
            _cellToIncident[target] = inc.Id;
            inc.BurnedCells++;
            return inc;
        }

        /// <summary>Expire quiet incidents from _cellToIncident and drop finished old incidents so repeat fires on
        /// regrown cells start fresh and save files stay bounded.</summary>
        public void Prune(int nowTick, IEnumerable<Cell2> liveCells = null)
        {
            // A front can remain alight without spreading for longer than the quiet period.
            if (liveCells != null)
            {
                foreach (Cell2 cell in liveCells)
                {
                    if (TryGetIncidentAt(cell, out RM_FireIncident inc))
                        inc.LastActiveTick = Math.Max(inc.LastActiveTick, nowTick);
                }
            }

            var expiredCells = new List<Cell2>();
            foreach (KeyValuePair<Cell2, int> kv in _cellToIncident)
            {
                if (!_incidents.TryGetValue(kv.Value, out RM_FireIncident inc)
                    || nowTick - inc.LastActiveTick >= IncidentQuietTicks)
                {
                    expiredCells.Add(kv.Key);
                }
            }
            for (int i = 0; i < expiredCells.Count; i++) _cellToIncident.Remove(expiredCells[i]);

            var expiredIncidents = new List<int>();
            foreach (RM_FireIncident inc in _incidents.Values)
            {
                bool quiet = nowTick - inc.LastActiveTick >= IncidentQuietTicks;
                bool faded = inc.MarkFaded || nowTick - inc.MarkPlacedTick >= MarkFadeTicks;
                if (quiet && (!inc.MarkPlaced || faded)) expiredIncidents.Add(inc.Id);
            }
            for (int i = 0; i < expiredIncidents.Count; i++) _incidents.Remove(expiredIncidents[i]);
        }

        /// <summary>Returns all incidents that now qualify for a fire-start mark (large fire, not yet marked, switch on)
        /// and marks them as placed at nowTick.</summary>
        public List<RM_FireIncident> CollectMarksToPlace(bool fireStartMarkEnabled, int nowTick)
        {
            var due = new List<RM_FireIncident>();
            if (!fireStartMarkEnabled) return due;
            foreach (RM_FireIncident inc in _incidents.Values)
            {
                if (!inc.MarkPlaced && !inc.MarkFaded && inc.BurnedCells >= LargeFireCells)
                {
                    inc.MarkPlaced = true;
                    inc.MarkPlacedTick = nowTick;
                    due.Add(inc);
                }
            }
            return due;
        }

        public bool TryGetIncidentAt(Cell2 cell, out RM_FireIncident incident)
        {
            if (_cellToIncident.TryGetValue(cell, out int id) && _incidents.TryGetValue(id, out incident))
                return true;
            incident = null;
            return false;
        }

        /// <summary>Whether a placed mark should fade away with the burn scar.</summary>
        public static bool ShouldFadeMark(int placedTick, int nowTick, bool groundRegrown)
        {
            if (placedTick < 0) return false;
            int age = nowTick - placedTick;
            if (age >= MarkFadeTicks) return true;
            if (groundRegrown && age >= MinMarkTicksBeforeRegrowthFade) return true;
            return false;
        }

        // NormalizeCause is a pure function of its text, run on every ignition (Trim and ToLowerInvariant build strings):
        // its answers are kept per cause text (a handful of ids in play; capped)
        private static readonly Dictionary<string, string> NormalizedCauses = new Dictionary<string, string>(StringComparer.Ordinal);
        private static readonly object NormalizedLock = new object();

        public static string NormalizeCause(string cause)
        {
            if (string.IsNullOrWhiteSpace(cause)) return "unknown";
            lock (NormalizedLock)
                if (NormalizedCauses.TryGetValue(cause, out string known)) return known;
            string result = NormalizeCauseUncached(cause);
            lock (NormalizedLock)
                if (NormalizedCauses.Count < 256) NormalizedCauses[cause] = result;
            return result;
        }

        private static string NormalizeCauseUncached(string cause)
        {
            string c = cause.Trim().ToLowerInvariant();
            if (c.Contains("lightning") || c.Contains("flashstorm")) return "lightning";
            if (c.Contains("blast") || c.Contains("explosion") || c.Contains("flash")) return "blast";
            if (c == "order" || c == "rag" || c == "fire_order" || c == "burning_rag" || c == "light_fire") return "order";
            if (c == "declared_device" || c == "device") return "device";
            if (c == "creature" || c == "animal" || c == "attached") return "creature";
            if (c == "incoming_fire" || c == "burn_query") return "incoming_fire";
            if (c == "vanilla" || c == "unknown") return "unknown";
            return cause.Trim();
        }

        private static readonly string[] OwnCauses = { "lightning", "blast", "order", "device", "creature", "incoming_fire", "unknown" };
        private static readonly Dictionary<string, string> DeclaredWords = new Dictionary<string, string>(StringComparer.Ordinal);
        private static readonly object DeclaredLock = new object();

        /// <summary>The contract for a calling mod's own cause id (bar fire_start_mark: "its label says what lit the fire"):
        /// the caller declares the words a player reads after "Lit by" (e.g. "a wildfire on the wind"). Refused (false) when
        /// the id is empty or is one of Ignition's own causes, or when the words are empty or read as a code name
        /// (<see cref="IsPlayerWords"/>). An undeclared caller id is never shown: its mark reads as an unknown cause.</summary>
        public static bool DeclareCause(string causeId, string words)
        {
            if (string.IsNullOrWhiteSpace(causeId) || !IsPlayerWords(words)) return false;
            string id = causeId.Trim();
            if (Array.IndexOf(OwnCauses, NormalizeCause(id)) >= 0) return false;
            lock (DeclaredLock) DeclaredWords[id] = words.Trim();
            return true;
        }

        /// <summary>Words a player can read: not empty, no underscore, and no lower-to-upper case join inside a word (a code
        /// or type name such as "PyrelandsClock").</summary>
        public static bool IsPlayerWords(string words)
        {
            if (string.IsNullOrWhiteSpace(words)) return false;
            string w = words.Trim();
            if (w.IndexOf('_') >= 0) return false;
            for (int i = 1; i < w.Length; i++)
                if (char.IsLower(w[i - 1]) && char.IsUpper(w[i])) return false;
            return true;
        }

        private static string DeclaredFor(string cause)
        {
            if (string.IsNullOrWhiteSpace(cause)) return null;
            lock (DeclaredLock) return DeclaredWords.TryGetValue(cause.Trim(), out string w) ? w : null;
        }

        public static string NormalizeActor(string actor)
        {
            if (string.IsNullOrWhiteSpace(actor)) return "unknown";
            string a = actor.Trim();
            return string.Equals(a, "unknown", StringComparison.OrdinalIgnoreCase) ? "unknown" : a;
        }

        /// <summary>Plain player-facing text describing what lit the fire (names lightning, blast, order, named creature/device, or unknown).</summary>
        public static string FormatCause(string cause, string actor)
        {
            string declared = DeclaredFor(cause);
            if (declared != null) return $"Lit by {declared}.";
            string c = NormalizeCause(cause);
            string a = NormalizeActor(actor);
            bool hasActor = a != "unknown";
            if (Array.IndexOf(OwnCauses, c) < 0)
            {
                // An undeclared caller id (Pyrelands 0.3.0 visit 2: 'Lit by pyrelands_burn (PyrelandsClock)') is never shown;
                // its actor is shown only when it reads as a player's words.
                c = "unknown";
                hasActor = hasActor && IsPlayerWords(a);
            }

            switch (c)
            {
                case "lightning":
                    return "Lit by lightning.";
                case "blast":
                    return hasActor ? $"Lit by a hot blast ({a})." : "Lit by a hot blast.";
                case "order":
                    return hasActor ? $"Lit by order ({a})." : "Lit by deliberate order.";
                case "device":
                    return hasActor ? $"Lit by device: {a}." : "Lit by a fiery device.";
                case "creature":
                    return hasActor ? $"Lit by creature: {a}." : "Lit by a burning creature.";
                case "incoming_fire":
                    return hasActor ? $"Started as an incoming fire ({a})." : "Started as an incoming fire from upwind.";
                case "unknown":
                    return hasActor ? $"Lit by {a}." : "Started from an unknown cause.";
                default:
                    return "Started from an unknown cause.";
            }
        }

        /// <summary>The short form drawn on the map beside a mark: <see cref="FormatCause"/> without its closing full stop.</summary>
        public static string FormatCauseLabel(string cause, string actor)
        {
            return FormatCause(cause, actor).TrimEnd('.');
        }

        /// <summary>Which words the pane and the card use for what lit the fire: Lightning, Blast, Order, Device, Creature,
        /// Incoming, Unknown, each with "Named" after it when `name` is set (the last two never), or Declared. `name` is what
        /// goes in the words, or null; a code name is never given. The pane has no named words for a blast or an order.</summary>
        public static string CauseWords(string cause, string actor, out string name)
        {
            name = DeclaredFor(cause);
            if (name != null) return "Declared";
            string c = NormalizeCause(cause);
            string a = NormalizeActor(actor);
            if (a != "unknown" && IsPlayerWords(a)) name = a;
            string named = name != null ? "Named" : "";
            switch (c)
            {
                case "lightning": name = null; return "Lightning";
                case "blast": return "Blast" + named;
                case "order": return "Order" + named;
                case "device": return "Device" + named;
                case "creature": return "Creature" + named;
                case "incoming_fire": name = null; return "Incoming";
                default: return "Unknown" + named;
            }
        }

        public static string FormatInspect(string cause, string actor, int burnedCells)
        {
            string line = FormatCause(cause, actor);
            if (burnedCells > 0)
                return $"Fire started here. {line} Spread across {burnedCells} cells.";
            return $"Fire started here. {line}";
        }

        public BurnRecordSnapshot SaveState()
        {
            var incs = new List<RM_FireIncident>(_incidents.Count);
            foreach (RM_FireIncident inc in _incidents.Values)
            {
                incs.Add(new RM_FireIncident
                {
                    Id = inc.Id,
                    Origin = inc.Origin,
                    Cause = inc.Cause,
                    Actor = inc.Actor,
                    StartTick = inc.StartTick,
                    LastActiveTick = inc.LastActiveTick,
                    BurnedCells = inc.BurnedCells,
                    MarkPlaced = inc.MarkPlaced,
                    MarkPlacedTick = inc.MarkPlacedTick,
                    MarkFaded = inc.MarkFaded,
                });
            }
            var cells = new List<KeyValuePair<Cell2, int>>(_cellToIncident);
            return new BurnRecordSnapshot { NextId = _nextId, Incidents = incs, CellToIncident = cells };
        }

        public void LoadState(BurnRecordSnapshot snap)
        {
            _incidents.Clear();
            _cellToIncident.Clear();
            _nextId = Math.Max(1, snap.NextId);
            if (snap.Incidents != null)
            {
                for (int i = 0; i < snap.Incidents.Count; i++)
                {
                    RM_FireIncident inc = snap.Incidents[i];
                    _incidents[inc.Id] = inc;
                }
            }
            if (snap.CellToIncident != null)
            {
                for (int i = 0; i < snap.CellToIncident.Count; i++)
                    _cellToIncident[snap.CellToIncident[i].Key] = snap.CellToIncident[i].Value;
            }
        }
    }
}
