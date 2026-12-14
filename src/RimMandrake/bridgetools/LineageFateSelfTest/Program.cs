// Offline harness for JawaBenchLineageFateCore.cs (bridge review 2026-12-13, lineage-fate-misreads-nested-destroy).
// Run: python3 src/RimMandrake/bridgetools/selftest_lineage_fate.py. The journal orders below are the engine's
// (MEASURED_NO_GAME.md): Thing.Ingested and Thing.TryAbsorbStack call Destroy() inside their own bodies, so the
// destroy postfix journals before the ingest or absorb postfix.
using System;
using System.Collections.Generic;
using JawaBench.BridgeTools;

internal static class Program
{
    private static JawaLineageEvent Ev(long seq, string kind, string other = null, string mode = null, bool whole = false)
        => new JawaLineageEvent { seq = seq, kind = kind, thingId = "Meal1", otherId = other, destroyMode = mode, whole = whole };

    private static int Main()
    {
        int failed = 0;
        void Want(string name, string want, params JawaLineageEvent[] own)
        {
            string got = JawaBenchLineageFateCore.Fate(new List<JawaLineageEvent>(own));
            bool ok = got == want;
            if (!ok) failed++;
            Console.WriteLine("U " + name + " " + (ok ? "ok" : "got " + got + ", want " + want));
        }

        Want("meal_eaten_whole_engine_order", "eatenBy:Col1", Ev(5, "destroy", mode: "Vanish"), Ev(6, "ingest", "Col1", whole: true));
        Want("stack_merged_whole_engine_order", "absorbedInto:Meat3", Ev(5, "destroy", mode: "Vanish"), Ev(6, "absorb", "Meat3", whole: true));
        Want("whole_meal_with_events_between", "eatenBy:Col1",
             Ev(5, "destroy", mode: "Vanish"), Ev(6, "split", "Other9"), Ev(9, "ingest", "Col1", whole: true));
        Want("whole_meal_destroy_not_journalled", "eatenBy:Col1", Ev(6, "ingest", "Col1", whole: true));
        Want("partial_ingest_then_destroyed_later", "eatenBy:Col1", Ev(5, "ingest", "Col1"), Ev(8, "destroy", mode: "Vanish"));
        Want("partial_merge_then_burned", "absorbedInto:Meat3", Ev(5, "absorb", "Meat3"), Ev(8, "destroy", mode: "KillFinalize"));
        Want("partial_ingest_destroy_before_is_not_eaten", "destroyed:Vanish", Ev(5, "destroy", mode: "Vanish"), Ev(6, "ingest", "Col1"));
        Want("partial_merge_then_whole_ingest", "eatenBy:Col1",
             Ev(5, "absorb", "Meal2"), Ev(8, "destroy", mode: "Vanish"), Ev(9, "ingest", "Col1", whole: true));
        Want("plain_destroy", "destroyed:KillFinalize", Ev(5, "split", "Meal2"), Ev(6, "destroy", mode: "KillFinalize"));
        Want("detached_and_gone", "gone-after:detach", Ev(5, "detach"));
        Want("no_events", "UNRECORDED");
        return failed == 0 ? 0 : 1;
    }
}
