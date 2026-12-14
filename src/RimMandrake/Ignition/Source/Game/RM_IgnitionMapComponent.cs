// The one Ignition simulation per map (plan.md: "Run one simulation per active map and one current wind read").
// This partial holds the frame: allocation, the tick order, save and load. Each subsystem is its own partial file
// (Wind, Fire, Air, ...). The stored fields the live scenes read are generated (Generated/RM_SurfaceFields.g.cs).
using System;
using System.Collections.Generic;
using Verse;

namespace RimMandrake.Ignition
{
    [StaticConstructorOnStartup]
    public partial class RM_IgnitionMapComponent : MapComponent
    {
        public int Width;
        public int Height;
        public int N;
        internal RM_IgnitionSettingsData S = new RM_IgnitionSettingsData();
        private int settingsReadTick = -999;
        private bool initialized;
        private bool airFieldsFromSave;

        public RM_IgnitionMapComponent(Map map) : base(map)
        {
        }

        public static RM_IgnitionMapComponent Of(Map map) => map?.GetComponent<RM_IgnitionMapComponent>();

        public int Idx(IntVec3 c) => c.z * Width + c.x;
        public int Idx(int x, int z) => z * Width + x;
        public bool InBounds(int x, int z) => x >= 0 && z >= 0 && x < Width && z < Height;
        public IntVec3 CellOf(int idx) => new IntVec3(idx % Width, 0, idx / Width);
        public static Cell2 C2(IntVec3 c) => new Cell2(c.x, c.z);
        public static IntVec3 IV(Cell2 c) => new IntVec3(c.X, 0, c.Y);
        public int Now => Find.TickManager.TicksGame;

        private void EnsureInit()
        {
            if (initialized && N == map.cellIndices.NumGridCells) return;
            Width = map.Size.x;
            Height = map.Size.z;
            N = map.cellIndices.NumGridCells;
            AllocateSurface(N);
            InitWind();
            InitFire();
            InitBurnRecord();
            InitAir();
            InitHeat();
            InitAsh();
            initialized = true;
        }

        public override void FinalizeInit()
        {
            base.FinalizeInit();
            RM_DunesAdapter.RegisterAsh();
            EnsureInit();
            RegisterBiomeWind();
            RefreshSettings(true);
            AfterLoadFire();
            // a paused, freshly loaded save shows the mound over each ash cache at once (Game/AshMound.cs)
            try { SyncAshMounds(); }
            catch (Exception e) { Log.ErrorOnce("[Ignition] standing the ash mounds after load failed (the first ash step stands them): " + e, 0x1A9104); ashMoundsSynced = false; }
            if (airFieldsFromSave)
            {
                airFieldsFromSave = false;
                try { RebuildAirFieldsAfterLoad(); }
                catch (Exception e) { Log.ErrorOnce("[Ignition] rebuilding the smoke fields after load failed (the first air step rebuilds them): " + e, 0x1A9102); }
                try { SkyLightStep(); }   // the loaded smoke tints the paused save's sky and shows its sign at once
                catch (Exception e) { Log.ErrorOnce("[Ignition] the sky step after load failed (the first sky step makes it): " + e, 0x1A9103); }
            }
        }

        private void RefreshSettings(bool force)
        {
            int now = Find.TickManager?.TicksGame ?? 0;
            if (!force && now - settingsReadTick < 30) return;
            settingsReadTick = now;
            S = RM_IgnitionSettings.ToKernelSettings();
        }

        public override void MapComponentTick()
        {
            base.MapComponentTick();
            EnsureInit();
            int t = Find.TickManager.TicksGame;
            ignitionTick = t;
            RefreshSettings(false);
            try
            {
                TickWind(t);
                TickFire(t);
                TickFoamPath(t);
                TickFireStartMarks(t);
                TickAir(t);
                TickHeat(t);
                TickBlack(t);
                TickBlast(t);
                TickSoot(t);
                TickAsh(t);
                TickSky(t);
            }
            catch (Exception e)
            {
                Log.ErrorOnce("[Ignition] map tick failed: " + e, 0x1A9101);
            }
        }

        public override void MapComponentUpdate()
        {
            base.MapComponentUpdate();
            if (!initialized || Find.CurrentMap != map) { EndFireSound(); return; }
            CheckPaintSwitch();
            SectionLayer_RMSmoke.SetBrightness(map.skyManager.CurSkyGlow);
            SectionLayer_RMSmoke.UpdateFlow(WeatherWind);
            UpdateSky();
            UpdateFireSound();
            if (S.MovingFireEnabled) RM_IgnitionDraw.EmberGlow(map, embers, Find.TickManager.TicksGame, WindAt);
        }

        public override void ExposeData()
        {
            base.ExposeData();
            if (Scribe.mode == LoadSaveMode.LoadingVars)
            {
                Width = map.Size.x;
                Height = map.Size.z;
                N = map.cellIndices.NumGridCells;
                AllocateSurface(N);
                InitWind();
                InitFire();
                InitBurnRecord();
                InitAir();
                InitHeat();
                InitAsh();
                initialized = true;
                airFieldsFromSave = true;
            }
            ExposeWind();
            ExposeFire();
            ExposeBurnRecord();
            ExposeAir();
            ExposeHeat();
            ExposeAsh();
            ExposeBlast();
            ExposeSoot();
        }

        // ------------------------------------------------------------ compact array save (one byte block per array)
        internal static void LookInts(ref int[] arr, string label, int n, int fill)
        {
            byte[] bytes = null;
            if (Scribe.mode == LoadSaveMode.Saving && arr != null)
            {
                bytes = new byte[arr.Length * 4];
                Buffer.BlockCopy(arr, 0, bytes, 0, bytes.Length);
            }
            DataExposeUtility.LookByteArray(ref bytes, label);
            if (Scribe.mode == LoadSaveMode.LoadingVars)
            {
                if (arr == null || arr.Length != n) arr = new int[n];
                if (bytes != null && bytes.Length == n * 4) Buffer.BlockCopy(bytes, 0, arr, 0, bytes.Length);
                else for (int i = 0; i < n; i++) arr[i] = fill;
            }
        }

        internal static void LookFloats(ref float[] arr, string label, int n)
        {
            byte[] bytes = null;
            if (Scribe.mode == LoadSaveMode.Saving && arr != null)
            {
                bytes = new byte[arr.Length * 4];
                Buffer.BlockCopy(arr, 0, bytes, 0, bytes.Length);
            }
            DataExposeUtility.LookByteArray(ref bytes, label);
            if (Scribe.mode == LoadSaveMode.LoadingVars)
            {
                if (arr == null || arr.Length != n) arr = new float[n];
                if (bytes != null && bytes.Length == n * 4) Buffer.BlockCopy(bytes, 0, arr, 0, bytes.Length);
            }
        }
    }
}
