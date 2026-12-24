#!/usr/bin/env python3
"""Offline regression selftest for PyrelandsMechanics (Deep Desert Tribes).

Compiles the real C# sources (BurnCairn.cs, HarvestCamp.cs, LordJob_RUT_FireRite.cs,
TribesParty.cs) with minimal RimWorld stubs to test:
  1. BurnCairn.cs: PyrelandsMechanicsGate.On and null-def guards in RaiseOrAddStone,
     HediffComp_RUT_DaughterFlame.GiveTo, and CompPostTick.
  2. HarvestCamp.cs: Building_RUT_HarvestHearth.Destroy cleans up hides even when
     destroyed directly without Strike().
  3. LordJob_RUT_FireRite.cs: Trigger_RUT_OpenAttack breaks truce on PawnArrestAttempted
     even when Faction.OfPlayer.leader is forgiven or in mental state, and on
     PawnLost(MadePrisoner) with HostFaction == Faction.OfPlayer when dinfo.Instigator is null.
  4. TribesParty.cs: TrySendRite respects PyrelandsMechanicsGate.On, and Send rejects
     out-of-bounds origins before reaching map.reachability.CanReach.
  5. validation.py: live Harmony patch check for FruitDriveGuard (Pawn.PreApplyDamage)
     and live RUT_TribesProbe chain fail on planted faults and pass on valid replies.
"""
import argparse
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]

CSHARP_DRIVER = r"""
using System;
using System.Collections.Generic;
using RimMandrake.Pyrelands;
using RimMandrake.Utinni.PyrelandsMechanics;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;
using Verse.AI.Group;

public static class Program
{
    private static int failures;

    private static void Check(bool cond, string msg)
    {
        if (!cond)
        {
            Console.Error.WriteLine("FAIL: " + msg);
            failures++;
        }
        else
        {
            Console.WriteLine("PASS: " + msg);
        }
    }

    public static int Main()
    {
        TestBurnCairnGate();
        TestHarvestHearthDestroyCleansHides();
        TestOpenAttackArrestAndPrisoner();
        TestTribesPartyGateAndBounds();
        return failures == 0 ? 0 : 1;
    }

    private static void ResetGlobals()
    {
        PyrelandsMechanicsGate.On = true;
        PyrelandsMechanicsSettings.burnCairnEnabled = true;
        PyrelandsMechanicsSettings.sacredFireEnabled = true;
        PyrelandsMechanicsSettings.harvestCampEnabled = true;
        PyrelandsMechanicsSettings.fireRiteEnabled = true;
        PyrelandsMechanicsSettings.fireRiteFraction = 1f;
        PyrelandsMechanicsSettings.fireRiteCarryPerPawn = 20;
        PyrelandsMechanicsSettings.fireRiteHarvestHours = 4f;
        PyrelandsMechanicsSettings.fireRiteGroupMin = 2;
        PyrelandsMechanicsSettings.fireRiteGroupMax = 2;
        PyrelandsMechanicsDefOf.RUT_BurnCairn = new ThingDef { defName = "RUT_BurnCairn" };
        PyrelandsMechanicsDefOf.RUT_DaughterFlame = new HediffDef { defName = "RUT_DaughterFlame" };
        PyrelandsMechanicsDefOf.RUT_HarvestHearth = new ThingDef { defName = "RUT_HarvestHearth" };
        PyrelandsMechanicsDefOf.RUT_HideWindbreak = new ThingDef { defName = "RUT_HideWindbreak" };
        PyrelandsMechanicsDefOf.RUT_ColdCamp = new ThingDef { defName = "RUT_ColdCamp" };
        PyrelandsMechanicsDefOf.RUT_PitchCamp = new JobDef { defName = "RUT_PitchCamp" };
        PyrelandsMechanicsDefOf.RUT_RiteHarvest = new DutyDef { defName = "RUT_RiteHarvest" };
        PyrelandsMechanicsDefOf.TribeCivil = new FactionDef { defName = "TribeCivil" };
        PyrelandsMechanicsDefOf.RUT_TribesTruceBound = new FactionDef { defName = "RUT_TribesTruceBound" };
        Find.TickManager.TicksGame = 10000;
        GameComponent_RUT_TribesTruce.Instance = new GameComponent_RUT_TribesTruce();
        Faction.OfPlayer = new Faction { Name = "Colony" };
        PyrelandsFactions.Tribes = new Faction { Name = "Deep Desert Tribes", def = PyrelandsMechanicsDefOf.TribeCivil };
        PyrelandsFactions.Truce = new Faction { Name = "Deep Desert Tribes", def = PyrelandsMechanicsDefOf.RUT_TribesTruceBound };
        PyrelandsFactions.Sacred = true;
        FleckMaker.GlowCalls = 0;
        FleckMaker.SparkCalls = 0;
    }

    private static void TestBurnCairnGate()
    {
        ResetGlobals();
        Map map = new Map(100, 100);
        IntVec3 at = new IntVec3(50, 0, 50);

        // Gate OFF: RaiseOrAddStone must return null and spawn nothing.
        PyrelandsMechanicsGate.On = false;
        Building_RUT_BurnCairn raisedOff = BurnCairns.RaiseOrAddStone(map, at, tell: false);
        Check(raisedOff == null && BurnCairns.On(map).Count == 0,
            "BurnCairn: RaiseOrAddStone refuses when PyrelandsMechanicsGate.On is false");

        // Gate OFF: GiveTo must return null and add no hediff.
        Pawn bearer = new Pawn { Map = map, Spawned = true, Position = at, thingIDNumber = 60 };
        Lord lord = new Lord { Map = map, ownedPawns = new List<Pawn> { bearer } };
        Pawn gotOff = HediffComp_RUT_DaughterFlame.GiveTo(lord);
        Check(gotOff == null && !bearer.health.hediffSet.HasHediff(PyrelandsMechanicsDefOf.RUT_DaughterFlame),
            "BurnCairn: DaughterFlame.GiveTo refuses when PyrelandsMechanicsGate.On is false");

        // Gate turns OFF while pawn already holds DaughterFlame: CompPostTick extinguishes it at hash tick 60.
        PyrelandsMechanicsGate.On = true;
        Pawn gotOn = HediffComp_RUT_DaughterFlame.GiveTo(lord);
        Check(gotOn == bearer, "BurnCairn: DaughterFlame.GiveTo grants brand when gate is on");
        HediffComp_RUT_DaughterFlame comp = new HediffComp_RUT_DaughterFlame { parent = new HediffWithComps { pawn = bearer } };
        PyrelandsMechanicsGate.On = false;
        Find.TickManager.TicksGame = 10020; // (60 + 10020) % 60 == 0
        float sev = 0f;
        comp.CompPostTick(ref sev);
        Check(comp.CompShouldRemove && FleckMaker.GlowCalls == 0,
            "BurnCairn: DaughterFlame.CompPostTick extinguishes brand when PyrelandsMechanicsGate.On turns false");

        // Null def guard with gate ON: must return null without throwing.
        PyrelandsMechanicsGate.On = true;
        PyrelandsMechanicsDefOf.RUT_BurnCairn = null;
        bool threw = false;
        Building_RUT_BurnCairn raisedNull = null;
        try { raisedNull = BurnCairns.RaiseOrAddStone(map, at, tell: false); }
        catch (Exception) { threw = true; }
        Check(!threw && raisedNull == null, "BurnCairn: RaiseOrAddStone returns null safely when RUT_BurnCairn def is null");

        // Positive control: gate ON and def present raises a cairn.
        PyrelandsMechanicsDefOf.RUT_BurnCairn = new ThingDef { defName = "RUT_BurnCairn" };
        Building_RUT_BurnCairn raisedOn = BurnCairns.RaiseOrAddStone(map, at, tell: false);
        Check(raisedOn != null && BurnCairns.On(map).Count == 1,
            "BurnCairn: RaiseOrAddStone spawns cairn when gate is on");
    }

    private static void TestHarvestHearthDestroyCleansHides()
    {
        ResetGlobals();
        Map map = new Map(100, 100);
        Lord lord = new Lord { Map = map };
        Building_RUT_HarvestHearth hearth = new Building_RUT_HarvestHearth
        {
            def = PyrelandsMechanicsDefOf.RUT_HarvestHearth,
            Map = map,
            Spawned = true,
            Position = new IntVec3(40, 0, 40),
        };
        Thing hide1 = new Thing { def = PyrelandsMechanicsDefOf.RUT_HideWindbreak, Map = map, Spawned = true, Position = new IntVec3(39, 0, 41) };
        Thing hide2 = new Thing { def = PyrelandsMechanicsDefOf.RUT_HideWindbreak, Map = map, Spawned = true, Position = new IntVec3(41, 0, 41) };
        hearth.Bind(lord, new List<Thing> { hide1, hide2 });

        // Direct Destroy (e.g. wiped by meteorite/ship chunk without calling Strike) must destroy hides.
        hearth.Destroy(DestroyMode.Vanish);
        Check(!hide1.Spawned && hide1.Destroyed && !hide2.Spawned && hide2.Destroyed,
            "HarvestCamp: Building_RUT_HarvestHearth.Destroy cleans up hides when destroyed without Strike");

        // Positive control: Strike() destroys hides, destroys hearth, and spawns ColdCamp once.
        Building_RUT_HarvestHearth hearth2 = new Building_RUT_HarvestHearth
        {
            def = PyrelandsMechanicsDefOf.RUT_HarvestHearth,
            Map = map,
            Spawned = true,
            Position = new IntVec3(45, 0, 45),
        };
        Thing hide3 = new Thing { def = PyrelandsMechanicsDefOf.RUT_HideWindbreak, Map = map, Spawned = true, Position = new IntVec3(44, 0, 46) };
        hearth2.Bind(lord, new List<Thing> { hide3 });
        hearth2.Strike();
        Check(!hide3.Spawned && hide3.DestroyCalls == 1 && !hearth2.Spawned
            && map.listerThings.ThingsOfDef(PyrelandsMechanicsDefOf.RUT_ColdCamp).Count == 1,
            "HarvestCamp: Strike cleans up hides once and spawns ColdCamp");
    }

    private static void TestOpenAttackArrestAndPrisoner()
    {
        ResetGlobals();
        Map map = new Map(100, 100);
        Pawn member = new Pawn
        {
            Map = map,
            Spawned = true,
            Position = new IntVec3(20, 0, 20),
            Faction = PyrelandsFactions.Truce,
            thingIDNumber = 101,
        };
        Pawn leader = new Pawn
        {
            Map = map,
            Spawned = true,
            Position = new IntVec3(22, 0, 20),
            Faction = Faction.OfPlayer,
            InMentalState = true,
            thingIDNumber = 202,
        };
        Faction.OfPlayer.leader = leader;
        PawnsFinder.AllMaps_FreeColonistsSpawned = new List<Pawn> { leader };

        LordJob_RUT_FireRite job = new LordJob_RUT_FireRite(new IntVec3(20, 0, 20), 10000, true);
        Lord lord = new Lord { Map = map, LordJob = job, faction = PyrelandsFactions.Truce, ownedPawns = new List<Pawn> { member } };
        job.lord = lord;
        Trigger_RUT_OpenAttack trigger = new Trigger_RUT_OpenAttack(job);

        // Case 1a: PawnArrestAttempted when Faction.OfPlayer.leader is InMentalState must still break truce.
        trigger.ActivateOn(lord, new TriggerSignal { type = TriggerSignalType.PawnArrestAttempted, thing = member });
        job.LordJobTick();
        Check(GameComponent_RUT_TribesTruce.Instance.BreakCalls == 1,
            "LordJob_RUT_FireRite: PawnArrestAttempted breaks truce even when leader is in mental state");

        // Case 1b: PawnArrestAttempted when Faction.OfPlayer.leader is forgiven (driving) must still break truce.
        GameComponent_RUT_TribesTruce.Instance.BreakCalls = 0;
        leader.InMentalState = false;
        var drivingField = typeof(LordJob_RUT_FireRite).GetField("driving",
            System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance);
        ((List<int>)drivingField.GetValue(job)).Add(leader.thingIDNumber);
        trigger.ActivateOn(lord, new TriggerSignal { type = TriggerSignalType.PawnArrestAttempted, thing = member });
        job.LordJobTick();
        Check(GameComponent_RUT_TribesTruce.Instance.BreakCalls == 1,
            "LordJob_RUT_FireRite: PawnArrestAttempted breaks truce even when leader is forgiven from fruit defence");

        // Case 2: PawnLost(MadePrisoner) with null dinfo.Instigator and HostFaction == Faction.OfPlayer breaks truce.
        GameComponent_RUT_TribesTruce.Instance.BreakCalls = 0;
        member.HostFaction = Faction.OfPlayer;
        trigger.ActivateOn(lord, new TriggerSignal
        {
            type = TriggerSignalType.PawnLost,
            condition = PawnLostCondition.MadePrisoner,
            thing = member,
            dinfo = default(DamageInfo),
        });
        job.LordJobTick();
        Check(GameComponent_RUT_TribesTruce.Instance.BreakCalls == 1,
            "LordJob_RUT_FireRite: PawnLost(MadePrisoner) with null Instigator breaks truce for player prisoner");

        // Negative control 1: MadePrisoner by another faction must NOT break truce with the player.
        GameComponent_RUT_TribesTruce.Instance.BreakCalls = 0;
        member.HostFaction = PyrelandsFactions.Tribes;
        trigger.ActivateOn(lord, new TriggerSignal
        {
            type = TriggerSignalType.PawnLost,
            condition = PawnLostCondition.MadePrisoner,
            thing = member,
            dinfo = default(DamageInfo),
        });
        job.LordJobTick();
        Check(GameComponent_RUT_TribesTruce.Instance.BreakCalls == 0,
            "LordJob_RUT_FireRite: PawnLost(MadePrisoner) by non-player faction does not break truce");

        // Negative control 2: Animal harm must still NOT break truce (no_animal_blame).
        GameComponent_RUT_TribesTruce.Instance.BreakCalls = 0;
        Pawn animal = new Pawn { Faction = Faction.OfPlayer, RaceProps = new RaceProperties { Animal = true }, thingIDNumber = 303 };
        trigger.ActivateOn(lord, new TriggerSignal
        {
            type = TriggerSignalType.PawnDamaged,
            thing = member,
            dinfo = new DamageInfo { Def = new DamageDef(), Instigator = animal },
        });
        job.LordJobTick();
        Check(GameComponent_RUT_TribesTruce.Instance.BreakCalls == 0,
            "LordJob_RUT_FireRite: animal harm does not break truce");
    }

    private static void TestTribesPartyGateAndBounds()
    {
        ResetGlobals();
        Map map = new Map(100, 100);
        IntVec3 validOrigin = new IntVec3(50, 0, 50);

        // Gate OFF: TrySendRite must return false.
        PyrelandsMechanicsGate.On = false;
        bool sentOff = TribesParty.TrySendRite(map, validOrigin);
        Check(!sentOff && map.lordManager.lords.Count == 0,
            "TribesParty: TrySendRite returns false when PyrelandsMechanicsGate.On is false");

        // Out-of-bounds origin (IsValid == true, InBounds == false): Send must return false without touching CanReach.
        PyrelandsMechanicsGate.On = true;
        IntVec3 outOfBounds = new IntVec3(-5, 0, 10);
        bool threw = false;
        bool sentOob = false;
        try { sentOob = TribesParty.Send(map, outOfBounds, lightsFire: true, out _); }
        catch (Exception) { threw = true; }
        Check(!threw && !sentOob && map.lordManager.lords.Count == 0,
            "TribesParty: Send rejects out-of-bounds origin before CanReach");

        // Positive control: Gate ON and in-bounds origin sends rite party.
        bool sentOn = TribesParty.TrySendRite(map, validOrigin);
        Check(sentOn && map.lordManager.lords.Count == 1,
            "TribesParty: TrySendRite sends rite party when gate is on and origin is in bounds");
    }
}

namespace UnityEngine
{
    public struct Color { public Color(float r, float g, float b) { } public static Color white = new Color(1, 1, 1); }
    public struct Vector3
    {
        public float x, y, z;
        public Vector3(float x, float y, float z) { this.x = x; this.y = y; this.z = z; }
        public static Vector3 operator +(Vector3 a, Vector3 b) => new Vector3(a.x + b.x, a.y + b.y, a.z + b.z);
    }
    public static class Mathf
    {
        public static int Max(int a, int b) => a > b ? a : b;
        public static float Min(float a, float b) => a < b ? a : b;
        public static int RoundToInt(float f) => (int)Math.Round(f);
    }
}

namespace Verse
{
    public enum DestroyMode { Vanish, KillFinalize }
    public enum WipeMode { Vanish }
    public enum LoadSaveMode { LoadingVars, Saving, PostLoadInit }
    public enum LookMode { Value, Reference }
    public enum Traversability { Standable, PassThroughOnly, Impassable }
    public enum Danger { None, Some, Deadly }
    public enum TraverseMode { ByPawn, PassDoors }
    public struct Rot4 { public static Rot4 FromAngleFlat(float angle) => default; }
    public struct TaggedString
    {
        public string raw;
        public static implicit operator string(TaggedString t) => t.raw ?? "";
        public static implicit operator TaggedString(string s) => new TaggedString { raw = s };
    }
    public struct IntVec3
    {
        public int x, y, z;
        public IntVec3(int x, int y, int z) { this.x = x; this.y = y; this.z = z; }
        public static readonly IntVec3 Invalid = new IntVec3(-1000, -1000, -1000);
        public static readonly IntVec3 South = new IntVec3(0, 0, -1);
        public bool IsValid => y >= 0;
        public int LengthHorizontalSquared => x * x + z * z;
        public float AngleFlat => 0f;
        public bool InHorDistOf(IntVec3 other, float dist) => (this - other).LengthHorizontalSquared <= dist * dist;
        public static IntVec3 operator +(IntVec3 a, IntVec3 b) => new IntVec3(a.x + b.x, a.y + b.y, a.z + b.z);
        public static IntVec3 operator -(IntVec3 a, IntVec3 b) => new IntVec3(a.x - b.x, a.y - b.y, a.z - b.z);
        public static bool operator ==(IntVec3 a, IntVec3 b) => a.x == b.x && a.y == b.y && a.z == b.z;
        public static bool operator !=(IntVec3 a, IntVec3 b) => !(a == b);
        public override bool Equals(object obj) => obj is IntVec3 o && this == o;
        public override int GetHashCode() => HashCode.Combine(x, y, z);
        public Vector3 ToVector3Shifted() => new Vector3(x + 0.5f, 0f, z + 0.5f);
    }

    public class Def { public string defName = ""; }
    public class ThingDef : Def { public GraphicData graphicData = new GraphicData(); }
    public class HediffDef : Def { }
    public class JobDef : Def { }
    public class DutyDef : Def { }
    public class FactionDef : Def { }
    public class IncidentDef : Def { }
    public class BiomeDef : Def { }
    public class TerrainDef : Def { public bool IsWater; public Traversability passability = Traversability.Standable; }
    public class PawnKindDef : Def { }
    public class DamageDef : Def { public bool ExternalViolenceFor(Thing t) => true; }
    public class ShaderTypeDef { public object Shader; }
    public class GraphicData { public ShaderTypeDef shaderType; public Vector3 drawSize; }
    public class Graphic { }
    public class Graphic_Single : Graphic { }
    public static class ShaderDatabase { public static object Cutout = new object(); }
    public static class GraphicDatabase { public static Graphic Get<T>(string path, object shader, Vector3 size, Color c) => new Graphic(); }

    public struct DamageInfo
    {
        public DamageDef Def;
        public Thing Instigator;
    }

    public class Thing
    {
        public ThingDef def;
        public Map Map;
        public bool Spawned;
        public bool Destroyed;
        public int DestroyCalls;
        public IntVec3 Position;
        public RimWorld.Faction Faction;
        public int thingIDNumber;
        public string LabelShort => "Thing";
        public Vector3 DrawPos => Position.ToVector3Shifted();
        public virtual Graphic Graphic => new Graphic();
        public virtual void SpawnSetup(Map map, bool respawningAfterLoad) { Map = map; Spawned = true; }
        public virtual void ExposeData() { }
        public virtual string GetInspectString() => "";
        protected virtual void Tick() { }
        public virtual void PreApplyDamage(ref DamageInfo dinfo, out bool absorbed) { absorbed = false; }
        public virtual void Destroy(DestroyMode mode = DestroyMode.Vanish)
        {
            DestroyCalls++;
            Spawned = false;
            Destroyed = true;
            Map?.listerThings.Remove(this);
        }
        protected void DirtyMapMesh(Map map) { }
    }
    public class Building : Thing { }

    public class RaceProperties { public bool Animal; }
    public class Hediff { public HediffDef def; public Pawn pawn; }
    public class HediffWithComps : Hediff { }
    public class HediffCompProperties { public Type compClass; }
    public class HediffComp
    {
        public HediffWithComps parent;
        public Pawn Pawn => parent?.pawn;
        public virtual bool CompShouldRemove => false;
        public virtual void CompExposeData() { }
        public virtual void CompPostTick(ref float severityAdjustment) { }
        public virtual void Notify_PawnKilled() { }
    }
    public class HediffSet
    {
        public List<Hediff> hediffs = new List<Hediff>();
        public bool HasHediff(HediffDef d) => hediffs.Exists(h => h.def == d);
    }
    public class Pawn_HealthTracker
    {
        public HediffSet hediffSet = new HediffSet();
        public void AddHediff(HediffDef d) => hediffSet.hediffs.Add(new Hediff { def = d });
    }
    public class ThingOwner
    {
        public int TotalStackCountOfDef(ThingDef d) => 0;
    }
    public class Pawn_InventoryTracker { public ThingOwner innerContainer = new ThingOwner(); }
    public class Pawn_MindState { public Verse.AI.PawnDuty duty; }
    public class Pawn : Thing
    {
        public bool Dead;
        public bool Downed;
        public bool InMentalState;
        public RaceProperties RaceProps = new RaceProperties();
        public Pawn_HealthTracker health = new Pawn_HealthTracker();
        public Pawn_InventoryTracker inventory = new Pawn_InventoryTracker();
        public Pawn_MindState mindState = new Pawn_MindState();
        public Verse.AI.Pawn_JobTracker jobs = new Verse.AI.Pawn_JobTracker();
        public Verse.AI.Job CurJob => jobs.curJob;
        public JobDef CurJobDef => jobs.curJob?.def;
        public RimWorld.Faction HostFaction;
    }

    public class Area { public bool this[IntVec3 c] => false; }
    public class AreaManager { public Area Home = new Area(); }
    public class ListerThings
    {
        private readonly Dictionary<ThingDef, List<Thing>> byDef = new Dictionary<ThingDef, List<Thing>>();
        public void Add(Thing t)
        {
            if (t?.def == null) return;
            if (!byDef.TryGetValue(t.def, out var list)) byDef[t.def] = list = new List<Thing>();
            if (!list.Contains(t)) list.Add(t);
        }
        public void Remove(Thing t)
        {
            if (t?.def != null && byDef.TryGetValue(t.def, out var list)) list.Remove(t);
        }
        public List<Thing> ThingsOfDef(ThingDef d) => d != null && byDef.TryGetValue(d, out var list) ? list : new List<Thing>();
    }
    public class MapPawns
    {
        public List<Pawn> SpawnedPawnsInFaction(RimWorld.Faction f) => new List<Pawn>();
    }
    public class Reachability
    {
        private readonly Map map;
        public Reachability(Map map) { this.map = map; }
        public bool CanReach(IntVec3 start, IntVec3 dest, Verse.AI.PathEndMode pe, TraverseMode tm, Danger d)
        {
            if (!start.InBounds(map) || !dest.InBounds(map))
                throw new IndexOutOfRangeException("CanReach called with out-of-bounds cell");
            return true;
        }
    }
    public class Map
    {
        public readonly int Width, Height;
        public BiomeDef Biome = new BiomeDef { defName = "RM_Pyrelands" };
        public int Tile = 1;
        public AreaManager areaManager = new AreaManager();
        public ListerThings listerThings = new ListerThings();
        public MapPawns mapPawns = new MapPawns();
        public Verse.AI.Group.LordManager lordManager = new Verse.AI.Group.LordManager();
        public Reachability reachability;
        public Map(int w, int h) { Width = w; Height = h; reachability = new Reachability(this); }
    }

    public class TickManager { public int TicksGame; }
    public class LetterStack { public void ReceiveLetter(string label, string text, object def, LookTargets look, RimWorld.Faction f) { } }
    public static class Find
    {
        public static TickManager TickManager = new TickManager();
        public static LetterStack LetterStack = new LetterStack();
    }
    public static class Scribe { public static LoadSaveMode mode; }
    public static class Scribe_Values { public static void Look<T>(ref T val, string label, T defVal = default) { } }
    public static class Scribe_References { public static void Look<T>(ref T val, string label) { } }
    public static class Scribe_Collections
    {
        public static void Look<T>(ref List<T> list, string label, LookMode lm) { }
        public static void Look<K, V>(ref Dictionary<K, V> dict, string label, LookMode klm, LookMode vlm) { }
    }
    public struct LookTargets
    {
        public LookTargets(Thing t) { }
        public LookTargets(IntVec3 c, Map m) { }
    }
    public static class Log { public static void Message(string s) { } }
    public static class Rand
    {
        public static float Value => 0.1f;
        public static int RangeInclusive(int min, int max) => min;
    }
    public static class ThingMaker
    {
        public static Thing MakeThing(ThingDef def)
        {
            if (def == null) throw new ArgumentNullException(nameof(def));
            if (def == PyrelandsMechanicsDefOf.RUT_BurnCairn) return new Building_RUT_BurnCairn { def = def };
            if (def == PyrelandsMechanicsDefOf.RUT_HarvestHearth) return new Building_RUT_HarvestHearth { def = def };
            if (def == PyrelandsMechanicsDefOf.RUT_ColdCamp) return new Building_RUT_ColdCamp { def = def };
            return new Thing { def = def };
        }
    }
    public static class GenSpawn
    {
        public static Thing Spawn(Thing t, IntVec3 cell, Map map, WipeMode wipe = WipeMode.Vanish)
        {
            t.Position = cell;
            t.SpawnSetup(map, false);
            map.listerThings.Add(t);
            return t;
        }
    }
    public static class GenRadial
    {
        public static readonly IntVec3[] RadialPattern = BuildPattern();
        private static IntVec3[] BuildPattern()
        {
            var list = new List<IntVec3> { new IntVec3(0, 0, 0) };
            for (int r = 1; r <= 16; r++)
                for (int dx = -r; dx <= r; dx++)
                    for (int dz = -r; dz <= r; dz++)
                        if (Math.Max(Math.Abs(dx), Math.Abs(dz)) == r)
                            list.Add(new IntVec3(dx, 0, dz));
            return list.ToArray();
        }
        public static int NumCellsInRadius(float r) => Math.Min(RadialPattern.Length, 49);
    }
    public static class GenAdj
    {
        public static readonly IntVec3[] CardinalDirections = { new IntVec3(0, 0, 1), new IntVec3(1, 0, 0), new IntVec3(0, 0, -1), new IntVec3(-1, 0, 0) };
    }
    public static class GenSight
    {
        public static IEnumerable<IntVec3> PointsOnLineOfSight(IntVec3 a, IntVec3 b) { yield break; }
    }
    public static class TraverseParms { public static object For(Pawn p) => p; }
    public static class CellFinder
    {
        public const float EdgeRoadChance_Neutral = 0.75f;
        public static bool TryFindRandomEdgeCellWith(Predicate<IntVec3> pred, Map map, float roadChance, out IntVec3 cell)
        {
            IntVec3 c = new IntVec3(0, 0, map.Height / 2);
            if (pred(c)) { cell = c; return true; }
            cell = IntVec3.Invalid;
            return false;
        }
        public static IntVec3 RandomClosewalkCellNear(IntVec3 root, Map map, int radius, Predicate<IntVec3> extra = null) => root;
        public static bool TryFindRandomReachableNearbyCell(IntVec3 root, Map map, float radius, object tp, Predicate<IntVec3> pred, object unused, out IntVec3 cell)
        {
            cell = root;
            return true;
        }
    }
    public static class DefDatabase<T> where T : Def { public static T GetNamedSilentFail(string name) => null; }

    public static class Extensions
    {
        public static bool NullOrEmpty(this string s) => string.IsNullOrEmpty(s);
        public static string TrimEndNewlines(this string s) => (s ?? "").TrimEnd('\r', '\n');
        public static TaggedString Translate(this string key, params object[] args) => key;
        public static string ToStringTicksToPeriod(this int ticks, bool allowSeconds = true) => ticks + "t";
        public static bool IsHashIntervalTick(this Thing t, int interval) => (t.thingIDNumber + Find.TickManager.TicksGame) % interval == 0;
        public static T FirstOrFallback<T>(this List<T> list) => list != null && list.Count > 0 ? list[0] : default;
        public static bool InBounds(this IntVec3 c, Map map) => map != null && c.x >= 0 && c.z >= 0 && c.x < map.Width && c.z < map.Height;
        public static int DistanceToEdge(this IntVec3 c, Map map) => Math.Min(Math.Min(c.x, c.z), Math.Min(map.Width - 1 - c.x, map.Height - 1 - c.z));
        public static bool Standable(this IntVec3 c, Map map) => c.InBounds(map);
        public static bool Fogged(this IntVec3 c, Map map) => false;
        public static bool Roofed(this IntVec3 c, Map map) => false;
        public static Building GetEdifice(this IntVec3 c, Map map) => null;
        public static TerrainDef GetTerrain(this IntVec3 c, Map map) => new TerrainDef();
        public static Thing GetFirstItem(this IntVec3 c, Map map) => null;
        public static RimWorld.Plant GetPlant(this IntVec3 c, Map map) => null;
        public static Thing GetFirstThing(this IntVec3 c, Map map, ThingDef d) => null;
        public static Pawn GetFirstPawn(this IntVec3 c, Map map) => null;
        public static bool CanReach(this Pawn p, IntVec3 c, Verse.AI.PathEndMode pe, Danger d) => true;
        public static bool CanReach(this Pawn p, Thing t, Verse.AI.PathEndMode pe, Danger d) => true;
        public static Verse.AI.Group.Lord GetLord(this Pawn p) => null;
    }
}

namespace Verse.AI
{
    public enum PathEndMode { Touch, OnCell, ClosestTouch }
    public enum JobCondition { InterruptForced }
    public enum LocomotionUrgency { Amble, Walk, Jog }
    public enum TargetIndex { A }
    public struct LocalTargetInfo { public Thing Thing; public IntVec3 Cell; }
    public class Job
    {
        public JobDef def;
        public LocalTargetInfo targetA;
        public LocomotionUrgency locomotionUrgency;
        public int expiryInterval;
        public bool checkOverrideOnExpire;
        public bool killIncappedTarget;
        public object verbToUse;
        public Rot4 overrideFacing;
    }
    public static class JobMaker
    {
        public static Job MakeJob(JobDef def) => new Job { def = def };
        public static Job MakeJob(JobDef def, IntVec3 cell) => new Job { def = def, targetA = new LocalTargetInfo { Cell = cell } };
        public static Job MakeJob(JobDef def, Thing t) => new Job { def = def, targetA = new LocalTargetInfo { Thing = t } };
    }
    public class Pawn_JobTracker
    {
        public Job curJob;
        public void StartJob(Job j, JobCondition c) => curJob = j;
        public void EndCurrentJob(JobCondition c) => curJob = null;
    }
    public class PawnDuty
    {
        public DutyDef def;
        public IntVec3 focusSecond;
        public float radius;
        public float wanderRadius;
        public PawnDuty(DutyDef d, IntVec3 origin) { def = d; }
    }
    public abstract class ThinkNode_JobGiver { protected abstract Job TryGiveJob(Pawn pawn); }
    public class Toil
    {
        public Action tickAction;
        public Toil WithProgressBarToilDelay(TargetIndex idx) => this;
    }
    public static class Toils_Goto { public static Toil GotoCell(TargetIndex idx, PathEndMode pe) => new Toil(); }
    public static class Toils_General
    {
        public static Toil Wait(int ticks, TargetIndex idx) => new Toil();
        public static Toil Do(Action act) => new Toil();
    }
    public abstract class JobDriver
    {
        public Pawn pawn;
        public Map Map => pawn?.Map;
        public IntVec3 TargetLocA;
        public abstract bool TryMakePreToilReservations(bool errorOnFailed);
        protected abstract IEnumerable<Toil> MakeNewToils();
        protected void FailOn(Func<bool> f) { }
    }
}

namespace Verse.AI.Group
{
    public enum TriggerSignalType { PawnDamaged, PawnLost, PawnArrestAttempted }
    public enum PawnLostCondition { Killed, Incapped, MadePrisoner }
    public struct TriggerSignal
    {
        public TriggerSignalType type;
        public PawnLostCondition condition;
        public Thing thing;
        public DamageInfo dinfo;
        public Pawn Pawn => thing as Pawn;
    }
    public abstract class Trigger { public abstract bool ActivateOn(Lord lord, TriggerSignal signal); }
    public class Trigger_Memo : Trigger { public Trigger_Memo(string m) { } public override bool ActivateOn(Lord l, TriggerSignal s) => false; }
    public class Trigger_TicksPassed : Trigger { public Trigger_TicksPassed(int t) { } public override bool ActivateOn(Lord l, TriggerSignal s) => false; }
    public class TransitionAction_EndAllJobs { }
    public class Transition
    {
        public bool canMoveToSameState;
        public Transition(LordToil a, LordToil b) { }
        public void AddSource(LordToil t) { }
        public void AddSources(List<LordToil> ts) { }
        public void AddTrigger(Trigger t) { }
        public void AddPostAction(object a) { }
    }
    public class StateGraph
    {
        public LordToil StartingToil;
        public List<LordToil> lordToils = new List<LordToil>();
        public StateGraph AttachSubgraph(StateGraph g) => g;
        public void AddToil(LordToil t) => lordToils.Add(t);
        public void AddTransition(Transition t, bool highPriority = false) { }
    }
    public class LordToil
    {
        public Lord lord;
        public Map Map => lord?.Map;
        public virtual IntVec3 FlagLoc => IntVec3.Invalid;
        public virtual bool AllowSatisfyLongNeeds => true;
        public virtual void Init() { }
        public virtual void Cleanup() { }
        public virtual void UpdateAllDuties() { }
    }
    public class LordToil_ExitMap : LordToil { public LordToil_ExitMap(Verse.AI.LocomotionUrgency u, bool canDig = false) { } }
    public abstract class LordJob
    {
        public Lord lord;
        public Map Map => lord?.Map;
        public virtual bool AddFleeToil => true;
        public abstract StateGraph CreateGraph();
        public virtual void Notify_AddedToLord() { }
        public virtual void ExposeData() { }
        public virtual void LordJobTick() { }
        public virtual void Cleanup() { }
    }
    public class LordJob_Travel : LordJob
    {
        public LordJob_Travel(IntVec3 dest) { }
        public override StateGraph CreateGraph() => new StateGraph { StartingToil = new LordToil() };
    }
    public class Lord
    {
        public Map Map;
        public LordJob LordJob;
        public LordToil CurLordToil;
        public RimWorld.Faction faction;
        public List<Pawn> ownedPawns = new List<Pawn>();
        public void ReceiveMemo(string m) { }
    }
    public class LordManager { public List<Lord> lords = new List<Lord>(); }
    public static class LordMaker
    {
        public static Lord MakeNewLord(RimWorld.Faction f, LordJob job, Map map, List<Pawn> pawns)
        {
            Lord l = new Lord { faction = f, LordJob = job, Map = map, ownedPawns = new List<Pawn>(pawns) };
            job.lord = l;
            map.lordManager.lords.Add(l);
            return l;
        }
    }
}

namespace RimWorld
{
    public class Faction
    {
        public static Faction OfPlayer;
        public string Name = "";
        public FactionDef def;
        public Pawn leader;
    }
    public class Plant : Thing { public bool HarvestableNow; }
    public static class ThingDefOf
    {
        public static ThingDef Fire = new ThingDef { defName = "Fire" };
        public static ThingDef Filth_RubbleRock = new ThingDef { defName = "Filth_RubbleRock" };
    }
    public static class JobDefOf
    {
        public static JobDef Wait = new JobDef { defName = "Wait" };
        public static JobDef Goto = new JobDef { defName = "Goto" };
        public static JobDef Harvest = new JobDef { defName = "Harvest" };
        public static JobDef TakeInventory = new JobDef { defName = "TakeInventory" };
        public static JobDef AttackMelee = new JobDef { defName = "AttackMelee" };
    }
    public static class MessageTypeDefOf
    {
        public static object NeutralEvent = new object();
        public static object NegativeEvent = new object();
        public static object ThreatSmall = new object();
        public static object ThreatBig = new object();
    }
    public static class LetterDefOf { public static object NeutralEvent = new object(); }
    public static class Messages { public static void Message(string text, LookTargets look, object type, bool historical = true) { } }
    public static class FleckMaker
    {
        public static int GlowCalls;
        public static int SparkCalls;
        public static void ThrowDustPuffThick(Vector3 loc, Map map, float scale, Color color) { }
        public static void ThrowFireGlow(Vector3 loc, Map map, float size) => GlowCalls++;
        public static void ThrowMicroSparks(Vector3 loc, Map map) => SparkCalls++;
        public static void ThrowSmoke(Vector3 loc, Map map, float size) { }
    }
    public static class FilthMaker { public static bool TryMakeFilth(IntVec3 c, Map map, ThingDef d, int count) => true; }
    public static class FireUtility { public static bool TryStartFireIn(IntVec3 c, Map map, float size, Thing instigator) => true; }
    public static class GenDate { public const int TicksPerDay = 60000; }
    public static class PawnsFinder { public static List<Pawn> AllMaps_FreeColonistsSpawned = new List<Pawn>(); }
    public enum PawnGenerationContext { NonPlayer }
    public struct PawnGenerationRequest
    {
        public PawnGenerationRequest(PawnKindDef kind, Faction faction, PawnGenerationContext ctx, int tile,
            bool forceGenerateNewPawn = false, bool allowDead = false, bool allowDowned = false,
            bool canGeneratePawnRelations = true, bool mustBeCapableOfViolence = false,
            float colonistRelationChanceFactor = 1f) { }
    }
    public static class PawnGenerator
    {
        private static int nextId = 1000;
        public static Pawn GeneratePawn(PawnGenerationRequest req) => new Pawn { thingIDNumber = ++nextId };
    }
    public class IncidentParms { public object target; }
    public class IncidentWorker
    {
        protected virtual bool CanFireNowSub(IncidentParms parms) => true;
        protected virtual bool TryExecuteWorker(IncidentParms parms) => true;
    }
}

namespace RimMandrake.Pyrelands
{
    public static class PyrelandsMechanicsGate { public static bool On = true; }
    public static class RM_PyrelandsSettings
    {
        public static bool burnLineEnabled = true;
        public static bool fireClockEnabled = true;
    }
    public static class PyrelandsTuning
    {
        public const int FireRiteTravelTimeoutTicks = 15000;
        public const float FireRiteHarvestRadius = 45f;
        public const float FireRiteWanderRadius = 12f;
        public const int FireRiteSpawnSpread = 3;
    }
    public static class RM_BurnKernel
    {
        public static bool RiteRoll(bool enabled, float roll, float frac) => enabled && roll < frac;
        public static int RiteHarvestTicks(float hours, float tph) => (int)(hours * tph);
        public static void RitePartyRange(int min, int max, out int omin, out int omax) { omin = min; omax = max; }
        public static int RiteHarvestWanted(int cap, int carried) => Math.Max(0, cap - carried);
        public static bool RiteHarvestInRange(int dx, int dz, float r) => dx * dx + dz * dz <= r * r;
        public static bool RiteRetryAtOrigin(int lit, bool atOrigin) => false;
        public static bool TribesIncidentSwitchesOn(bool a, bool b, bool c, bool d) => a && b && c && d;
    }
    public class MapComponent_BurnLine
    {
        public int NextScheduledBurnTick = -1;
        public bool AnyBurn;
        public int FireCount;
        public IntVec3 BurnCenter = IntVec3.Invalid;
        public static MapComponent_BurnLine For(Map map) => null;
        public int BearRiteFruitNow(IntVec3 origin, int n, int minTick) => 0;
        public void GrantRiteFruit(IntVec3 origin, int n) { }
        public int IgniteRiteFront(IntVec3 at, Pawn lead) => 1;
    }
    public class MapComponent_PyrelandsAshField
    {
        public static MapComponent_PyrelandsAshField For(Map map) => null;
        public int BurnTickAt(IntVec3 c) => -1;
    }
}

namespace RimMandrake.Utinni.PyrelandsMechanics
{
    public static class PyrelandsMechanicsDefOf
    {
        public static FactionDef TribeCivil;
        public static FactionDef RUT_TribesTruceBound;
        public static DutyDef RUT_RiteHarvest;
        public static IncidentDef RUT_FlameHarvest;
        public static ThingDef RUT_BurnCairn;
        public static HediffDef RUT_DaughterFlame;
        public static ThingDef RUT_HarvestHearth;
        public static ThingDef RUT_HideWindbreak;
        public static ThingDef RUT_ColdCamp;
        public static JobDef RUT_PitchCamp;
    }
    public static class PyrelandsMechanicsSettings
    {
        public static bool fireRiteEnabled = true;
        public static bool flameHarvestEnabled = true;
        public static bool fruitDefenceEnabled = true;
        public static bool tribesHostileEnabled = true;
        public static bool burnCairnEnabled = true;
        public static bool sacredFireEnabled = true;
        public static bool harvestCampEnabled = true;
        public static int flameHarvestMinFires = 20;
        public static float fireRiteFraction = 1f;
        public static int fireRiteGroupMin = 2;
        public static int fireRiteGroupMax = 2;
        public static float fireRiteHarvestHours = 4f;
        public static int fireRiteCarryPerPawn = 20;
    }
    internal static class PyrelandsFactions
    {
        public static Faction Tribes;
        public static Faction Truce;
        public static bool Sacred = true;
        internal static bool IsSacredGround(Map map) => Sacred;
        internal static Faction TribesOrNull() => Tribes;
        internal static Faction TruceBoundOrCreate() => Truce;
    }
    public class GameComponent_RUT_TribesTruce
    {
        public static GameComponent_RUT_TribesTruce Instance;
        public bool GrudgeHeld;
        public int BreakCalls;
        internal void Break(Map map, List<Pawn> party, Thing attacker, bool sacrilege = false) => BreakCalls++;
        internal void CairnThrownDown(Map map, Thing attacker) { }
    }
    public static class TribesCast
    {
        public static PawnKindDef HarvesterKind = new PawnKindDef { defName = "RUT_TuskenHarvester" };
        public static void ShowLighting(Pawn lead, IntVec3 toward) { }
    }
    internal static class FruitDriveGuard
    {
        internal static object BluntVerb(Pawn p) => null;
    }
    public static class JobGiver_RUT_HarvestScorchFruit
    {
        internal const string PlantDefName = "RM_FE_Plant_ScorchFruit";
        internal const string YieldDefName = "RM_FE_ScorchFruitYield";
    }
}
"""


def run_csharp_tests():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name in ("BurnCairn.cs", "HarvestCamp.cs", "LordJob_RUT_FireRite.cs", "TribesParty.cs"):
            shutil.copyfile(HERE / "Source" / name, root / name)
        (root / "Program.cs").write_text(CSHARP_DRIVER, encoding="utf-8")
        (root / "TribesTest.csproj").write_text(
            '<Project Sdk="Microsoft.NET.Sdk">'
            '<PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net10.0</TargetFramework>'
            '<LangVersion>latest</LangVersion></PropertyGroup>'
            '</Project>',
            encoding="utf-8",
        )
        dotnet = shutil.which("dotnet") or str(Path.home() / ".dotnet" / "dotnet")
        res = subprocess.run(
            [dotnet, "run", "--project", str(root / "TribesTest.csproj")],
            env={**os.environ, "DOTNET_CLI_TELEMETRY_OPTOUT": "1",
                 "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT": "1"},
            capture_output=True,
            text=True,
        )
        if res.stdout:
            print(res.stdout, end="")
        if res.stderr:
            print(res.stderr, end="", file=sys.stderr)
        return res.returncode


class _FakeComponent:
    def __init__(self, ctx, name):
        self.ctx = ctx
        self.name = name

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            self.ctx.results.append((self.name, "UNMEASURED" if self.ctx.upstream_failed else "PASS", ""))
            return True
        self.ctx.results.append((self.name, "FAIL", str(exc)))
        self.ctx.upstream_failed = True
        return True


class _FakeContext:
    def __init__(self, handler):
        self.handler = handler
        self.upstream_failed = False
        self.upstream_reason = ""
        self.results = []

    def _guard(self):
        return not self.upstream_failed

    def component(self, name, toggle=None, beyond_toggle=False, shows=None, independent=False):
        return _FakeComponent(self, name)

    def bridge_call(self, tool, **params):
        if not self._guard():
            return None
        return self.handler(tool, params)


def _load_validation():
    spec = importlib.util.spec_from_file_location("pyrelands_mechanics_validation", HERE / "validation.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _find_chain(suite, name):
    for item in suite.chains:
        cname = item[0] if isinstance(item, tuple) else getattr(item, "name", None)
        fn = item[1] if isinstance(item, tuple) else getattr(item, "fn", None)
        if cname == name:
            return fn
    return None


def run_validation_tests():
    val = _load_validation()
    failures = 0

    def check(cond, msg):
        nonlocal failures
        if not cond:
            print("FAIL: " + msg, file=sys.stderr)
            failures += 1
        else:
            print("PASS: " + msg)

    problems = val.static_checks()
    check(not problems, "validation.py static_checks pass (got %r)" % (problems,))
    check(val.suite is not None, "validation.py exposes suite")
    if val.suite is None:
        return 1

    # 1. Imperative Harmony patch chain for FruitDriveGuard (Pawn.PreApplyDamage)
    harmony_fn = _find_chain(val.suite, "fruit_drive_guard_harmony")
    check(harmony_fn is not None, "validation.py registers fruit_drive_guard_harmony chain")
    if harmony_fn is not None:
        # Planted fault: FruitDriveGuard failed to patch Pawn.PreApplyDamage -> must FAIL
        ctx_bad = _FakeContext(lambda tool, p: {"success": True, "prefixes": [], "postfixes": []})
        harmony_fn(ctx_bad)
        check(any(v == "FAIL" for _, v, _ in ctx_bad.results),
              "validation.py fruit_drive_guard_harmony goes RED when PreApplyDamage prefix is absent")

        # Real shape: mandrake.rut.pyrelandsmechanics owns a prefix -> must PASS
        ctx_ok = _FakeContext(lambda tool, p: {
            "success": True,
            "prefixes": [{"owner": "mandrake.rut.pyrelandsmechanics", "method": "Prefix"}],
            "postfixes": [],
        })
        harmony_fn(ctx_ok)
        check(bool(ctx_ok.results) and all(v == "PASS" for _, v, _ in ctx_ok.results),
              "validation.py fruit_drive_guard_harmony goes GREEN when PreApplyDamage prefix is present")

    # 2. Live RUT_TribesProbe chain covering locked bars and probes
    probe_fn = _find_chain(val.suite, "tribes_probes_answer")
    check(probe_fn is not None, "validation.py registers tribes_probes_answer chain")
    if probe_fn is not None:
        # Planted fault: probe returns error -> must FAIL
        ctx_bad = _FakeContext(lambda tool, p: {"success": True, "result": "error=no map"})
        probe_fn(ctx_bad)
        check(any(v == "FAIL" for _, v, _ in ctx_bad.results),
              "validation.py tribes_probes_answer goes RED on probe error reply")

        # Real shape: each probe returns well-formed readback -> must PASS
        good_replies = {
            "State": "now=1000;cast=Tusken;sacred=True;tribes=Tribes/Hostile;truceFaction=null;grudge=False;grudgeUntil=-1;broken=0;fires=0;raidsQueued=0;driveSoftened=0;driveWithheld=0",
            "Pods": "now=1000;pods=0;loose=0;burnedCells=0;riteFruitLeft=-1;ash=True",
            "Cairns": "n=0; next=-1 now=1000",
            "Bearers": "n=0",
            "Camp": "enabled=True ; RUT_HarvestHearth= ; RUT_HideWindbreak= ; RUT_ColdCamp=",
            "ClearGrudge": "now=1000;cast=Tusken;sacred=True;grudge=False",
            "ForceRite": "sent=False;refusal=not the Pyrelands",
            "ForceVisit": "sent=False;refusal=not the Pyrelands",
        }

        def good_handler(tool, p):
            if tool == "jawa/static_call" and p.get("method") in good_replies:
                return {"success": True, "result": good_replies[p["method"]]}
            return {"success": False, "error": "unexpected call %s %r" % (tool, p)}

        ctx_ok = _FakeContext(good_handler)
        probe_fn(ctx_ok)
        check(len(ctx_ok.results) == 8 and all(v == "PASS" for _, v, _ in ctx_ok.results),
              "validation.py tribes_probes_answer goes GREEN on valid probe replies (got %r)" % (ctx_ok.results,))

    return 0 if failures == 0 else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    rc_cs = run_csharp_tests()
    rc_val = run_validation_tests()
    return 0 if (rc_cs == 0 and rc_val == 0) else 1


if __name__ == "__main__":
    raise SystemExit(main())
