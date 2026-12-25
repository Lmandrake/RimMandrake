#if RM_PROOFS
// Proof build only (RM_PROOFS): live hooks for the air wave (0.4.0). WhooshLight stands in for a source that declares its
// cells (a lit moat) on a list without FlowWorks; WhooshRead reads what the waves did.
using System;
using System.Globalization;
using RimWorld;
using Verse;

namespace RimMandrake.ExplosiveKnockback
{
    public static partial class RM_KnockbackProof
    {
        /// <summary>DoorHold("x,z"): the door on the cell is set to hold open and opened now. Returns "DOOR open=True".</summary>
        public static string DoorHold(string arg)
        {
            Map map = Find.CurrentMap;
            string[] a = (arg ?? "").Split(',');
            if (map == null || a.Length < 2)
            {
                return "REFUSED: x,z on a current map";
            }
            var c = new IntVec3(int.Parse(a[0]), 0, int.Parse(a[1]));
            if (!(c.GetEdifice(map) is Building_Door door))
            {
                return "REFUSED: no door at " + c;
            }
            HarmonyLib.Traverse.Create(door).Field("holdOpenInt").SetValue(true);
            HarmonyLib.Traverse.Create(door).Method("DoorOpen", new object[] { 110 }).GetValue();
            return "DOOR open=" + door.Open + " hold=" + door.HoldOpen;
        }

        /// <summary>WhooshLight("x1,z1,x2,z2[,kind[,charge]]"): every cell of the rect catches now, as a source cell of the
        /// given kind (Liquid by default; Gas, Flash) and charge (1). Returns "LIT n pending=p".</summary>
        public static string WhooshLight(string arg)
        {
            Map map = Find.CurrentMap;
            string[] a = (arg ?? "").Split(',');
            if (map == null || a.Length < 4)
            {
                return "REFUSED: x1,z1,x2,z2[,kind[,charge]] on a current map";
            }
            int x1 = int.Parse(a[0]), z1 = int.Parse(a[1]), x2 = int.Parse(a[2]), z2 = int.Parse(a[3]);
            KbWhooshKind kind = a.Length > 4 ? (KbWhooshKind)Enum.Parse(typeof(KbWhooshKind), a[4], true) : KbWhooshKind.Liquid;
            float charge = a.Length > 5 ? float.Parse(a[5], CultureInfo.InvariantCulture) : 1f;
            RM_MapComponent_Knockback comp = map.GetComponent<RM_MapComponent_Knockback>();
            int n = 0;
            for (int x = Math.Min(x1, x2); x <= Math.Max(x1, x2); x++)
            {
                for (int z = Math.Min(z1, z2); z <= Math.Max(z1, z2); z++)
                {
                    comp.Whoosh.Note(new IntVec3(x, 0, z), charge, 0f, kind);
                    n++;
                }
            }
            return "LIT " + n + " idle=" + comp.Whoosh.Idle + " tick=" + Find.TickManager.TicksGame;
        }

        /// <summary>WhooshRead(""): the current map's wave counters and which outside sources are hooked.</summary>
        public static string WhooshRead(string arg)
        {
            RM_WhooshState w = Find.CurrentMap?.GetComponent<RM_MapComponent_Knockback>()?.Whoosh;
            if (w == null)
            {
                return "NONE no map";
            }
            CultureInfo inv = CultureInfo.InvariantCulture;
            return "WHOOSH started=" + w.Started + " queued=" + w.Queued + " idle=" + w.Idle + " lastCharge=" + w.LastCharge.ToString("0.##", inv)
                + " lastReach=" + w.LastReach.ToString("0.##", inv) + " lastForce=" + w.LastForce.ToString("0.###", inv) + " lastReached=" + w.LastReached + " harmed=" + w.Harmed + " lastBurn=" + w.LastBurn.ToString("0.##", inv) + " lastBruise=" + w.LastBruise.ToString("0.##", inv) + " lastKnock=" + w.LastKnock
                + " gusts=" + RM_KnockbackWhooshShow.GustsDrawn + " sounds=" + RM_KnockbackWhooshShow.SoundsPlayed
                + " shake=" + RM_KnockbackWhooshShow.lastShakeKick.ToString("0.###", inv)
                + " hooks liquid=" + RM_KnockbackCompat.LiquidFireHooked + " sheet=" + RM_KnockbackCompat.SheetFireHooked
                + " ignitionFlash=" + RM_KnockbackCompat.IgnitionFlashHooked + " ventGas=" + RM_KnockbackCompat.VentGasHooked
                + " flowworks=" + RM_KnockbackCompat.FlowWorks + " enabled=" + RimMandrakeExplosiveKnockbackSettings.whooshEnabled;
        }
    }
}
#endif
