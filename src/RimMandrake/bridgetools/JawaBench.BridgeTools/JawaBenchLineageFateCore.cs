using System;
using System.Collections.Generic;
using System.Linq;

namespace JawaBench.BridgeTools
{
    internal sealed class JawaLineageEvent
    {
        public long seq; public int tick; public string kind;   // absorb | split | detach | ingest | destroy
        public string thingId; public string def; public string otherId; public string otherDef;
        public int count; public int stackAfter; public string holder; public string destroyMode;
        public int mapUniqueId = -1; public int x = -1; public int z = -1;
        // ingest | absorb: the thing was destroyed inside the call (a meal eaten whole, a stack merged whole). The engine
        // destroys it INSIDE Thing.Ingested / TryAbsorbStack, so its destroy event is journalled BEFORE this one.
        public bool whole;
    }

    /// <summary>The `fate` of jawa/thing_lineage for a thing that no longer exists, from its own journal events.
    /// No game types, so the offline harness LineageFateSelfTest runs it (selftest_lineage_fate.py).</summary>
    internal static class JawaBenchLineageFateCore
    {
        internal static string Fate(IList<JawaLineageEvent> own)
        {
            if (own == null || own.Count == 0) return "UNRECORDED";
            // A whole consumption ends this stack's lineage even if part of it went elsewhere earlier.
            // Its nested destroy can be journalled first or missing.
            var whole = own.LastOrDefault(e => e.whole && (e.kind == "absorb" || e.kind == "ingest"));
            if (whole != null)
                return (whole.kind == "absorb" ? "absorbedInto:" : "eatenBy:") + whole.otherId;

            var absorb = own.LastOrDefault(e => e.kind == "absorb");
            var ingest = own.LastOrDefault(e => e.kind == "ingest");
            var destroy = own.LastOrDefault(e => e.kind == "destroy");
            // Preserve the partial-event fallback when a later destroy is recorded.
            return absorb != null && destroy != null && destroy.seq > absorb.seq ? "absorbedInto:" + absorb.otherId
                 : ingest != null && destroy != null && destroy.seq > ingest.seq ? "eatenBy:" + ingest.otherId
                 : destroy != null ? "destroyed:" + destroy.destroyMode
                 : "gone-after:" + own[own.Count - 1].kind;
        }
    }
}
