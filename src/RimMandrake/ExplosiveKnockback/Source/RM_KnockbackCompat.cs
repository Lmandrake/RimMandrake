using System;
using System.Collections;
using System.Collections.Generic;
using System.Reflection;
using HarmonyLib;
using RimWorld;
using Verse;

namespace RimMandrake.ExplosiveKnockback
{
    /// <summary>
    /// Soft dependencies, resolved by type NAME at startup — never a hard reference and never a
    /// MayRequire on a patch Operation (CLAUDE.md: that attribute is inert on an Operation node).
    /// With the mod absent every member reads "no pit here" / "no hose", and nothing is patched.
    /// </summary>
    public static class RM_KnockbackCompat
    {
        // ── FlowWorks (mandrake.rm.flowworks): superdeep pits and their covers ──
        private static Type excavationType;
        private static Func<object, IntVec3, bool> isSuperdeep;
        private static Func<object, IntVec3, byte> deepen;
        private static Func<object, IntVec3, byte> fillIn;
        private static Func<Map, IntVec3, Thing> coverAt;
        private static Func<object, IntVec3, int> climbDepthAt;
        private static Func<object, IntVec3, bool> isNaturalBed;
        private static Type coverType;
        private static MethodInfo coverSpring;
        private static MethodInfo coverDeck;
        private static MethodInfo coverIsBeneath;

        // ── Gimme Some Slack (mandrake.rm.gimmesomeslack): a carried hose end ──
        private static Type hosesCompType;
        private static FieldInfo hosesReels;
        private static FieldInfo reelCarrier;
        private static MethodInfo reelDropCarry;

        // ── The Cauldron (mandrake.rm.cauldron): its vent gas, a defless grid, burns cell by cell ──
        /// <summary>The gas chain's registration with the Cauldron's vent gas (RM_MapComponent_VentGas.Ignite is patched).
        /// A proof clears it to stand in for "the grid not registered" (its control).</summary>
        public static bool VentGasRegistered;
        /// <summary>The patch itself went on (the Cauldron is loaded); VentGasRegistered is only ever true with it.</summary>
        public static bool VentGasHooked;

        public static bool FlowWorks => excavationType != null;
        /// <summary>FlowWorks' hose reels (moved there from Gimme Some Slack at the hose port) are hooked: a thrown carrier drops the hose.</summary>
        public static bool Hoses => reelDropCarry != null;

        public static void Init()
        {
            try
            {
                excavationType = AccessTools.TypeByName("RimMandrake.FlowWorks.RM_MapComponent_Excavation");
                if (excavationType != null)
                {
                    MethodInfo m = AccessTools.Method(excavationType, "IsSuperdeepExcavation", new[] { typeof(IntVec3) });
                    MethodInfo d = AccessTools.Method(excavationType, "Deepen", new[] { typeof(IntVec3) });
                    MethodInfo fi = AccessTools.Method(excavationType, "FillIn", new[] { typeof(IntVec3) });
                    MethodInfo cd = AccessTools.Method(excavationType, "ClimbDepthAt", new[] { typeof(IntVec3) });
                    MethodInfo nb = AccessTools.Method(excavationType, "IsNaturalBed", new[] { typeof(IntVec3) });
                    Type util = AccessTools.TypeByName("RimMandrake.FlowWorks.Pits.RM_PitCoverUtility");
                    MethodInfo ca = util == null ? null : AccessTools.Method(util, "CoverAt", new[] { typeof(Map), typeof(IntVec3) });
                    coverType = AccessTools.TypeByName("RimMandrake.FlowWorks.Pits.Building_PitCover");
                    coverSpring = coverType == null ? null : AccessTools.Method(coverType, "Spring", new[] { typeof(List<Pawn>) });
                    coverDeck = util == null || coverType == null ? null : AccessTools.Method(util, "Deck", new[] { coverType });
                    Type beneath = AccessTools.TypeByName("RimMandrake.FlowWorks.Pits.RM_PitCoverBeneath");
                    coverIsBeneath = beneath == null ? null : AccessTools.Method(beneath, "IsBeneath", new[] { typeof(Pawn) });
                    if (m == null)
                    {
                        excavationType = null;
                    }
                    else
                    {
                        isSuperdeep = (o, c) => (bool)m.Invoke(o, new object[] { c });
                        deepen = d == null ? null : (Func<object, IntVec3, byte>)((o, c) => (byte)d.Invoke(o, new object[] { c }));
                        fillIn = fi == null ? null : (Func<object, IntVec3, byte>)((o, c) => (byte)fi.Invoke(o, new object[] { c }));
                        climbDepthAt = cd == null ? null : (Func<object, IntVec3, int>)((o, c) => (int)cd.Invoke(o, new object[] { c }));
                        isNaturalBed = nb == null ? null : (Func<object, IntVec3, bool>)((o, c) => (bool)nb.Invoke(o, new object[] { c }));
                        coverAt = ca == null ? null : (Func<Map, IntVec3, Thing>)((map, c) => ca.Invoke(null, new object[] { map, c }) as Thing);
                    }
                }
                Type trap = AccessTools.TypeByName("RimMandrake.FlowWorks.RM_SuperdeepTrap");
                EventInfo ev = trap?.GetEvent("PitDescent", BindingFlags.Public | BindingFlags.Static);
                if (ev != null)
                {
                    ev.AddEventHandler(null, new Action<Pawn, IntVec3>((p, c) => RM_KnockbackJournal.Add("descent", 0, p, "at", c)));
                }
                Type ventGas = AccessTools.TypeByName("RimMandrake.Cauldron.RM_MapComponent_VentGas");
                MethodInfo ignite = ventGas == null ? null : AccessTools.Method(ventGas, "Ignite", new[] { typeof(IntVec3), typeof(Thing) });
                if (ignite != null && ignite.ReturnType == typeof(bool))
                {
                    new Harmony("mandrake.rm.explosiveknockback.gaschain").Patch(ignite,
                        postfix: new HarmonyMethod(typeof(RM_KnockbackCompat), nameof(VentGasIgnitePostfix)));
                    VentGasHooked = true;
                    VentGasRegistered = true;
                }
                InitWhooshSources();
                hosesCompType = AccessTools.TypeByName("RimMandrake.FlowWorks.Hose.RM_MapComponent_Hoses");   // the hose moved to FlowWorks (hose port, 2026-10-11)
                Type reel = AccessTools.TypeByName("RimMandrake.FlowWorks.Hose.CompHoseReel");
                if (hosesCompType != null && reel != null)
                {
                    hosesReels = AccessTools.Field(hosesCompType, "reels");
                    reelCarrier = AccessTools.Field(reel, "carrier");
                    reelDropCarry = AccessTools.Method(reel, "DropCarry", new[] { typeof(Pawn), typeof(bool) });
                    if (hosesReels == null || reelCarrier == null)
                    {
                        reelDropCarry = null;
                    }
                }
            }
            catch (Exception ex)
            {
                Log.Warning("[RM Explosive Knockback] compatibility probe failed, running without FlowWorks hooks (pits, hoses): " + ex.Message);
                excavationType = null;
                reelDropCarry = null;
            }
        }

        /// <summary>RIMMANDRAKE_CHAIN_FLAMMABLE_GAS_CLUMPS: one vent-gas cell burned (the Cauldron's own fire scan or any
        /// caller of Ignite) = one clump burst there. The Cauldron's chain itself spreads the fire cell by cell.</summary>
        public static void VentGasIgnitePostfix(MapComponent __instance, IntVec3 c, Thing instigator, bool __result)
        {
            if (__result && VentGasRegistered && __instance?.map != null)
            {
                RM_MapComponent_Knockback.GasBurst(__instance.map, c, instigator, "cauldron_vent_gas");
                NoteWhoosh(__instance.map, c, 0.5f, KbWhooshKind.Gas);   // a big cloud catching at once is also an air wave
            }
        }

        // ── the air wave's sources in other mods (0.4.0), by name: nothing is patched when the mod is absent ──
        /// <summary>FlowWorks' liquid fire is hooked (a channel or pit cell that lights), its spill sheet, Ignition's flash.</summary>
        public static bool LiquidFireHooked, SheetFireHooked, IgnitionFlashHooked;
        private static MethodInfo liquidBurnOf;
        private static MethodInfo burnableFluidAt;

        /// <summary>FlowWorks fuel that can burn stands on the cell (RM_LiquidFire.BurnableFluidAt); false without FlowWorks.</summary>
        public static bool BurnableFluidAt(Map map, IntVec3 c)
        {
            if (burnableFluidAt == null || map == null)
            {
                return false;
            }
            object ex = Excavation(map);
            if (ex == null)
            {
                return false;
            }
            try
            {
                return burnableFluidAt.Invoke(null, new object[] { map, ex, c }) != null;
            }
            catch (Exception)
            {
                burnableFluidAt = null;   // a FlowWorks that changed shape: fall back to fire and lit cells
                return false;
            }
        }
        private static FieldInfo flashCells, flashKind;

        private static void InitWhooshSources()
        {
            var h = new Harmony("mandrake.rm.explosiveknockback.whoosh");
            try
            {
                // RM_LiquidFire.Ignite(Map map, IntVec3 c, int i, int hops, FluidDef fluid, int now): one channel cell lights
                Type lf = AccessTools.TypeByName("RimMandrake.FlowWorks.RM_LiquidFire");
                MethodInfo ignite = null;
                if (lf != null)
                {
                    foreach (MethodInfo m in AccessTools.GetDeclaredMethods(lf))
                    {
                        ParameterInfo[] ps = m.GetParameters();
                        if (m.Name == "Ignite" && ps.Length >= 5 && ps[0].ParameterType == typeof(Map) && ps[1].ParameterType == typeof(IntVec3)
                            && ps[0].Name == "map" && ps[1].Name == "c" && ps[4].Name == "fluid")
                        {
                            ignite = m;
                        }
                    }
                    liquidBurnOf = AccessTools.Method(lf, "BurnOf");
                    burnableFluidAt = AccessTools.Method(lf, "BurnableFluidAt");
                }
                if (ignite != null)
                {
                    h.Patch(ignite, postfix: new HarmonyMethod(typeof(RM_KnockbackCompat), nameof(LiquidIgnitePostfix)));
                    LiquidFireHooked = true;
                }
            }
            catch (Exception ex)
            {
                Log.Warning("[RM Explosive Knockback] FlowWorks liquid fire not hooked (no air wave from lit liquid): " + ex.Message);
            }
            try
            {
                // Sheet.RM_MapComponent_Sheet.TryLight(IntVec3 c) : bool, one spill cell lights
                Type sheet = AccessTools.TypeByName("RimMandrake.FlowWorks.Sheet.RM_MapComponent_Sheet");
                MethodInfo light = sheet == null ? null : AccessTools.Method(sheet, "TryLight", new[] { typeof(IntVec3) });
                if (light != null && light.ReturnType == typeof(bool))
                {
                    h.Patch(light, postfix: new HarmonyMethod(typeof(RM_KnockbackCompat), nameof(SheetLightPostfix)));
                    SheetFireHooked = true;
                }
            }
            catch (Exception ex)
            {
                Log.Warning("[RM Explosive Knockback] FlowWorks spill fire not hooked (no air wave from a lit spill): " + ex.Message);
            }
            try
            {
                // Ignition: public static event Action<Map, FlashNotice> RM_IgnitionAirWave.Flash; FlashNotice.Cells, .Kind
                Type aw = AccessTools.TypeByName("RimMandrake.Ignition.RM_IgnitionAirWave");
                EventInfo ev = aw?.GetEvent("Flash", BindingFlags.Public | BindingFlags.Static);
                Type notice = AccessTools.TypeByName("RimMandrake.Ignition.FlashNotice");
                if (ev != null && notice != null)
                {
                    flashCells = AccessTools.Field(notice, "Cells");
                    flashKind = AccessTools.Field(notice, "Kind");
                    if (flashCells != null)
                    {
                        ev.AddEventHandler(null, Delegate.CreateDelegate(ev.EventHandlerType,
                            typeof(RM_KnockbackCompat).GetMethod(nameof(OnIgnitionFlash), BindingFlags.Public | BindingFlags.Static)));
                        IgnitionFlashHooked = true;
                    }
                }
            }
            catch (Exception ex)
            {
                Log.Warning("[RM Explosive Knockback] Ignition's flash signal not hooked (no air wave from its flashes): " + ex.Message);
            }
        }

        private static void NoteWhoosh(Map map, IntVec3 c, float charge, KbWhooshKind kind)
        {
            map?.GetComponent<RM_MapComponent_Knockback>()?.Whoosh.Note(c, charge, 0f, kind);
        }

        /// <summary>A cell of burning liquid counts by how it burns (FlowWorks' own BurnOf): chemfuel and propane 1, astrofuel
        /// 1.5 (it also detonates on its own), tar and oil 0.5.</summary>
        public static void LiquidIgnitePostfix(Map map, IntVec3 c, object fluid)
        {
            float charge = 1f;
            try
            {
                string kind = liquidBurnOf?.Invoke(null, new[] { fluid })?.ToString();
                charge = kind == "Detonation" ? 1.5f : kind == "Ordinary" ? 0.5f : 1f;
            }
            catch (Exception)
            {
                charge = 1f;
            }
            NoteWhoosh(map, c, charge, KbWhooshKind.Liquid);
        }

        public static void SheetLightPostfix(MapComponent __instance, IntVec3 c, bool __result)
        {
            if (__result)
            {
                NoteWhoosh(__instance?.map, c, 1f, KbWhooshKind.Liquid);
            }
        }

        public static void OnIgnitionFlash(Map map, object notice)
        {
            if (map == null || notice == null || !(flashCells.GetValue(notice) is List<IntVec3> cells))
            {
                return;
            }
            bool gas = (flashKind?.GetValue(notice)?.ToString() ?? "").IndexOf("Gas", StringComparison.Ordinal) >= 0;
            for (int i = 0; i < cells.Count; i++)
            {
                NoteWhoosh(map, cells[i], gas ? 0.5f : 1f, gas ? KbWhooshKind.Gas : KbWhooshKind.Flash);
            }
        }

        private static object Excavation(Map map)
        {
            if (excavationType == null || map == null)
            {
                return null;
            }
            List<MapComponent> comps = map.components;
            for (int i = 0; i < comps.Count; i++)
            {
                if (comps[i] != null && excavationType.IsInstanceOfType(comps[i]))
                {
                    return comps[i];
                }
            }
            return null;
        }

        /// <summary>Dug to D = 4 (covered or not).</summary>
        public static bool IsSuperdeep(Map map, IntVec3 c)
        {
            object ex = Excavation(map);
            return ex != null && isSuperdeep(ex, c);
        }

        public static Thing CoverAt(Map map, IntVec3 c)
        {
            return coverAt == null ? null : coverAt(map, c);
        }

        public static bool IsCover(Thing t) => coverType != null && t != null && coverType.IsInstanceOfType(t);

        /// <summary>FlowWorks' own read: is this pawn in the pit beneath a cover's lid (not standing on its deck)? False without
        /// FlowWorks' probe.</summary>
        public static bool IsBeneathCover(Pawn p) => coverIsBeneath != null && p != null && (bool)coverIsBeneath.Invoke(null, new object[] { p });

        /// <summary>RIMMANDRAKE_BREAK_COVER_UNDER_LANDING_STACK_STILL_WHOLE: the cover at c gives way under a landed stack, through
        /// FlowWorks' own Building_PitCover.Spring, so the whole deck goes and everyone standing on it falls, exactly as FlowWorks'
        /// blast rule springs it (RM_Patch_ExplosionBreaksPitCover; whoever is beneath the lid stays below). FlowWorks' deck load
        /// is not touched. True when a cover was there and sprang.</summary>
        public static bool BreakCoverUnder(Map map, IntVec3 c, out int fallers)
        {
            fallers = 0;
            Thing cover = CoverAt(map, c);
            if (cover == null || coverSpring == null)
            {
                return false;
            }
            var riders = new List<Pawn>();
            IEnumerable deck = coverDeck?.Invoke(null, new object[] { cover }) as IEnumerable;
            foreach (object o in deck ?? new object[] { cover })
            {
                if (!(o is Thing d) || !d.Spawned)
                {
                    continue;
                }
                foreach (Thing t in d.Position.GetThingList(map))
                {
                    if (t is Pawn p && !IsBeneathCover(p))
                    {
                        riders.Add(p);
                    }
                }
            }
            coverSpring.Invoke(cover, new object[] { riders });
            fallers = riders.Count;
            return CoverAt(map, c) == null;
        }

        // ── Closed containers (owner 2026-11-10/11; plan step 2, dl_closed_means_hidden; thrown whole, owner 2026-11-12) ──
        // Vanilla 1.6 has no player-built closed storage: shelves (Building_Storage) show their goods, and its sealed
        // crates (Building_Crate: ancient, hermetic, security) hold theirs in a ThingOwner, unspawned, where an explosion
        // never reaches them. A closed container is: storage whose def hides its contents (a comp or extension with a
        // bool field `showContents` set false: LWM's Deep Storage), our opt-in tag RM_KnockbackClosedStorage on any
        // building def that hides its contents in a way this test cannot see (we put it on none of ours: owner 2026-11-12,
        // "Anything that draws its contents is open", so shelves, hoppers and Cold Storage's lockers and crock are open),
        // or, with vanillaCratesClosed on, a Building_Crate. Decided per def (cached) plus the crate setting.
        private static readonly Dictionary<ThingDef, bool> closedByDef = new Dictionary<ThingDef, bool>();

        public static bool IsClosedContainer(Thing b)
        {
            return b?.def != null && IsClosedDef(b.def);
        }

        /// <summary>The same rule read from a def alone (a thing's class is its def's thingClass), so the proof build's
        /// IsClosed reads the shipped rule itself, never a copy of it.</summary>
        public static bool IsClosedDef(ThingDef d)
        {
            if (d == null || d.category != ThingCategory.Building)
            {
                return false;
            }
            if (!closedByDef.TryGetValue(d, out bool closed))
            {
                closed = d.HasModExtension<RM_KnockbackClosedStorage>() || AnyHides(d.comps) || AnyHides(d.modExtensions);
                closedByDef[d] = closed;
            }
            return closed || (d.thingClass != null && typeof(Building_Crate).IsAssignableFrom(d.thingClass)
                && RimMandrakeExplosiveKnockbackSettings.vanillaCratesClosed);
        }

        private static bool AnyHides(IList list)
        {
            if (list == null)
            {
                return false;
            }
            foreach (object o in list)
            {
                FieldInfo f = o?.GetType().GetField("showContents", BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance);
                if (f != null && f.FieldType == typeof(bool) && !(bool)f.GetValue(o))
                {
                    return true;
                }
            }
            return false;
        }

        /// <summary>Dig a cell to superdeep (runner scenes only). False if FlowWorks is absent.</summary>
        public static bool DigToSuperdeep(Map map, IntVec3 c)
        {
            object ex = Excavation(map);
            if (ex == null || deepen == null)
            {
                return false;
            }
            for (int i = 0; i < 4 && !isSuperdeep(ex, c); i++)
            {
                deepen(ex, c);
            }
            return isSuperdeep(ex, c);
        }

#if RM_PROOFS
        /// <summary>The depth FlowWorks' relative climb rule reads at a cell: dug, or a dry natural pond bed (proof site checks
        /// only; visit 2, 2026-11-15: a quicktest pond's bed under a scene origin turned a pit fall into a one-notch step).
        /// 0 without FlowWorks.</summary>
        public static int ClimbDepthAt(Map map, IntVec3 c)
        {
            object ex = Excavation(map);
            return ex == null || climbDepthAt == null ? 0 : climbDepthAt(ex, c);
        }

        /// <summary>FlowWorks records a natural pond's bed under this cell (it outlasts the water: painting the cell over leaves
        /// it). False without FlowWorks.</summary>
        public static bool NaturalBedAt(Map map, IntVec3 c)
        {
            object ex = Excavation(map);
            return ex != null && isNaturalBed != null && isNaturalBed(ex, c);
        }

        /// <summary>Fill a dug cell back to the surface (proof scenes only: a pit an earlier scene dug at a reused origin
        /// otherwise catches the next scene's throw — live 2026-10-07, thump cannon "2 cells" was a stop in a leftover pit).
        /// True when the cell ends at the surface or FlowWorks is absent.</summary>
        public static bool FillToSurface(Map map, IntVec3 c)
        {
            object ex = Excavation(map);
            if (ex == null || fillIn == null)
            {
                return ex == null;
            }
            for (int i = 0; i < 8; i++)
            {
                if (fillIn(ex, c) == 0)
                {
                    return true;
                }
            }
            return false;
        }

#endif
        /// <summary>Owner Q6: a carried hose end drops where the carrier stood. True if one was dropped.</summary>
        public static bool DropCarriedHose(Pawn p)
        {
            if (reelDropCarry == null || p?.Map == null)
            {
                return false;
            }
            MapComponent hoses = null;
            foreach (MapComponent mc in p.Map.components)
            {
                if (mc != null && hosesCompType.IsInstanceOfType(mc))
                {
                    hoses = mc;
                    break;
                }
            }
            if (hoses == null || !(hosesReels.GetValue(hoses) is IList reels))
            {
                return false;
            }
            bool dropped = false;
            for (int i = reels.Count - 1; i >= 0; i--)
            {
                object reel = reels[i];
                if (reel != null && reelCarrier.GetValue(reel) == p)
                {
                    dropped |= (bool)reelDropCarry.Invoke(reel, new object[] { p, true });
                }
            }
            return dropped;
        }
    }
}
