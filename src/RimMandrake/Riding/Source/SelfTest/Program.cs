using System;
using System.Collections.Generic;
using System.Reflection;
using GiddyUp.Jobs;
using RimMandrake.Riding;
using Verse;
using Verse.AI;

internal static class Program
{
    private static int passed;
    private static int failed;

    private static void Check(string name, bool cond, string detail = "")
    {
        if (cond) { passed++; Console.WriteLine("PASS: " + name); }
        else { failed++; Console.WriteLine("FAIL: " + name + (detail.Length > 0 ? "  " + detail : "")); }
    }

    private static int Main()
    {
        // 1. No fighting, work, or hauling from the saddle
        string[] blockedJobs =
        {
            "AttackMelee", "AttackStatic", "Wait_Combat", "Hunt", "Ignite",
            "Arrest", "Capture", "Kidnap", "Steal", "UseArtifact", "UseVerbOnThing",
            "HaulToCell", "HaulToContainer", "HaulToInventory", "UnloadYourHauledInventory",
            "UnloadInventory", "UnloadYourInventory", "DoBill", "TakeInventory",
            "Mine", "FinishFrame", "Sow", "Harvest", "Clean", "TendPatient",
            "RopeToPen", "RopeRoamerToUnenclosedPen", "RopeRoamerToHitchingPost",
            "ReturnedCaravan_PenAnimals", "Rescue", "Open", "Wear", "RemoveApparel", "DropEquipment"
        };
        foreach (string j in blockedJobs)
            Check("job blocked mounted: " + j, !RidingKernel.IsJobAllowedMounted(j));

        string[] allowedJobs =
        {
            "Goto", "Follow", "FollowClose", "Flee", "FleeAndCower",
            "GotoSafeTemperature", "Dismount", "PrepareCaravan_CollectAnimals",
            "Wait", "Wait_MaintainPosture", "Wait_SafeTemperature", "Wait_Wander", "GotoWander"
        };
        foreach (string j in allowedJobs)
            Check("job allowed mounted: " + j, RidingKernel.IsJobAllowedMounted(j));

        Check("carrying any item forces dismount", RidingKernel.MustDismountForJob("Goto", carryingThing: true, movingNow: true, distToDest: 50f, idleTicks: 0, maxIdleTicks: 240, inCaravanDuty: false));
        Check("disallowed work job near target forces dismount", RidingKernel.MustDismountForJob("Mine", carryingThing: false, movingNow: false, distToDest: 1f, idleTicks: 0, maxIdleTicks: 240, inCaravanDuty: false));
        Check("disallowed work job far away lets rider travel there first", !RidingKernel.MustDismountForJob("Mine", carryingThing: false, movingNow: true, distToDest: 60f, idleTicks: 0, maxIdleTicks: 240, inCaravanDuty: false));
        Check("haul job is identified as haul", RidingKernel.IsHaulJob("HaulToCell") && RidingKernel.IsHaulJob("HaulToContainer") && !RidingKernel.IsHaulJob("Goto"));

        // 2. Combat dismount triggers
        Check("drafted forces combat dismount", RidingKernel.ShouldDismountForCombat(drafted: true, attacking: false, enemyInRange: false));
        Check("attacking forces combat dismount", RidingKernel.ShouldDismountForCombat(drafted: false, attacking: true, enemyInRange: false));
        Check("enemy in range forces combat dismount", RidingKernel.ShouldDismountForCombat(drafted: false, attacking: false, enemyInRange: true));
        Check("peaceful travel stays mounted", !RidingKernel.ShouldDismountForCombat(drafted: false, attacking: false, enemyInRange: false));

        // 3. Faster-trip mount math & end-of-trip dismount
        Check("slower animal rejected (Bantha 4.5 vs human 4.6)", !RidingKernel.ShouldMountForTrip(4.6f, 4.5f, 150f, 2f, 148f, 3.5f));
        Check("equal speed animal rejected", !RidingKernel.ShouldMountForTrip(4.6f, 4.6f, 150f, 0f, 150f, 3.5f));
        Check("short trip rejected due to mount overhead (Horse 6.4, 25 cells)", !RidingKernel.ShouldMountForTrip(4.6f, 6.4f, 25f, 4f, 22f, 3.5f));
        Check("long faster trip accepted (Horse 6.4, 80 cells, 4 away)", RidingKernel.ShouldMountForTrip(4.6f, 6.4f, 80f, 4f, 77f, 3.5f));
        Check("long faster trip accepted (Tauntaun 5.5, 130 cells, 5 away)", RidingKernel.ShouldMountForTrip(4.6f, 5.5f, 130f, 5f, 126f, 3.5f));
        Check("detour too far to mount rejected", !RidingKernel.ShouldMountForTrip(4.6f, 6.4f, 60f, 35f, 55f, 3.5f));

        Check("idle past grace dismounts at end of trip", RidingKernel.MustDismountForJob("Wait_Wander", false, false, 0f, idleTicks: 240, maxIdleTicks: 240, inCaravanDuty: false));
        Check("idle wandering (GotoWander while moving) past grace still dismounts", RidingKernel.MustDismountForJob("GotoWander", false, true, 5f, idleTicks: 240, maxIdleTicks: 240, inCaravanDuty: false));
        Check("GotoWander while moving does not count as active travel", !RidingKernel.IsActiveTravel("GotoWander", movingNow: true, inCaravanDuty: false));
        Check("Goto while moving counts as active travel", RidingKernel.IsActiveTravel("Goto", movingNow: true, inCaravanDuty: false));
        Check("brief idle within grace stays mounted", !RidingKernel.MustDismountForJob("Wait", false, false, 0f, idleTicks: 60, maxIdleTicks: 240, inCaravanDuty: false));
        Check("caravan waiting stays mounted even after grace", !RidingKernel.MustDismountForJob("Wait", false, false, 0f, idleTicks: 600, maxIdleTicks: 240, inCaravanDuty: true));

        // 4. TrueWeight carrying strength
        Check("Bantha (600 kg) carries geared human (75 kg)", !RidingKernel.IsTooHeavy(75f, 600f));
        Check("Dewback (571 kg) carries geared human (75 kg)", !RidingKernel.IsTooHeavy(75f, 571f));
        Check("Tauntaun (83.2 kg) carries Jawa (45 kg)", !RidingKernel.IsTooHeavy(45f, 83.2f));
        Check("Tauntaun (83.2 kg) refuses heavily armored human (95 kg)", RidingKernel.IsTooHeavy(95f, 83.2f));
        Check("Tauntaun loaded with 40 kg cargo (43.2 left) refuses human (65 kg)", RidingKernel.IsTooHeavy(65f, 83.2f - 40f));
        Check("Warg (6.4 kg) refuses Jawa (35 kg)", RidingKernel.IsTooHeavy(35f, 6.4f));
        Check("Alpaca (17.4 kg) refuses Jawa (35 kg)", RidingKernel.IsTooHeavy(35f, 17.4f));
        Check("Flyer (0 kg) refuses any rider", RidingKernel.IsTooHeavy(10f, 0f));

        // 5. Unfit mounts refused (fixes GiddyUp's Dead/Downed/Mental/Unspawned => false bug)
        Check("dead animal is unfit", RidingKernel.IsUnfitMount(dead: true, downed: false, mental: false, unspawnedOnMap: false, burning: false, movingPct: 1f, bleedRate: 0f, needsTend: false, minMovingPct: 0.75f));
        Check("downed animal is unfit", RidingKernel.IsUnfitMount(false, true, false, false, false, 1f, 0f, false, 0.75f));
        Check("mental-state animal is unfit", RidingKernel.IsUnfitMount(false, false, true, false, false, 1f, 0f, false, 0.75f));
        Check("unspawned on map is unfit", RidingKernel.IsUnfitMount(false, false, false, true, false, 1f, 0f, false, 0.75f));
        Check("burning animal is unfit", RidingKernel.IsUnfitMount(false, false, false, false, true, 1f, 0f, false, 0.75f));
        Check("crippled animal (moving 0.5 < 0.75) is unfit", RidingKernel.IsUnfitMount(false, false, false, false, false, 0.5f, 0f, false, 0.75f));
        Check("bleeding animal (0.25) is unfit", RidingKernel.IsUnfitMount(false, false, false, false, false, 1f, 0.25f, false, 0.75f));
        Check("tendable injury is unfit", RidingKernel.IsUnfitMount(false, false, false, false, false, 1f, 0f, true, 0.75f));
        Check("healthy fit animal is fit", !RidingKernel.IsUnfitMount(false, false, false, false, false, 1f, 0f, false, 0.75f));

        // 6. Rider altitude base offset for SouthDrawsFront + top-down back height scan
        Check("wide mount uses baseU 0 (Along is already above WidePlace)", RidingKernel.RiderBaseU(mountIsWide: true) == 0f);
        Check("narrow mount uses baseU 6 (clears mount body + overlay, fits <= 34)", RidingKernel.RiderBaseU(mountIsWide: false) == 6f);
        float[] legGapCol = { 0f, 0.95f, 0.95f, 0f, 0f, 0.95f, 0.95f, 0.95f, 0f, 0f };
        Check("top-down back height skips quadruped leg/belly gap", RidingKernel.FindBackHeight(legGapCol.Length, y => legGapCol[y]) == 8);
        float[] solidCol = { 0f, 0.9f, 0.9f, 0.9f, 0.9f, 0f };
        Check("top-down back height matches solid body top", RidingKernel.FindBackHeight(solidCol.Length, y => solidCol[y]) == 5);
        Check("top-down back height returns 0 on empty column", RidingKernel.FindBackHeight(4, _ => 0f) == 0);

        // 7. Mod-off AllowedJobs restore
        var jobs = new Dictionary<string, bool> { ["Goto"] = false, ["AttackMelee"] = false, ["HaulToCell"] = false, ["DoBill"] = true };
        var backup = new Dictionary<string, bool>(jobs);
        RidingKernel.FilterAllowedJobs(jobs, stripCombat: true, stripWork: true);
        Check("filter keeps Goto and removes combat/haul/work", jobs.ContainsKey("Goto") && !jobs.ContainsKey("AttackMelee") && !jobs.ContainsKey("HaulToCell") && !jobs.ContainsKey("DoBill"));
        RidingKernel.RestoreAllowedJobs(jobs, backup);
        Check("restore brings back every original job untouched", jobs.Count == backup.Count && jobs["AttackMelee"] == false && jobs["DoBill"] == true);

        // 8. RidingPatches regressions: independent noCombatMounts/noWorkFromSaddle gating & lastActiveTick lifecycle
        var flags = BindingFlags.NonPublic | BindingFlags.Static;
        var tryAutoMount = typeof(RidingPatches).GetMethod("TryAutoMountPrefix", flags);
        var riderShouldDismount = typeof(RidingPatches).GetMethod("RiderShouldDismountPrefix", flags);
        var forceDismount = typeof(RidingPatches).GetMethod("ForceDismount", flags);

        bool CallTryAutoMount(Pawn p, string jobDefName, IntVec3 targetCell, bool validTarget = true)
        {
            object[] args = { p, new ThinkResult { Job = new Job { def = new JobDef { defName = jobDefName }, targetA = new LocalTargetInfo { IsValid = validTarget, Cell = targetCell } } } };
            return (bool)tryAutoMount.Invoke(null, args);
        }

        var pawn = new Pawn { thingIDNumber = 10, Position = new IntVec3(0, 0) };
        RidingSettings.ResetDefaults();
        RidingSettings.noCombatMounts = false; RidingSettings.noWorkFromSaddle = true;
        Check("TryAutoMount allows combat job (Hunt) when noCombatMounts=false, noWorkFromSaddle=true", CallTryAutoMount(pawn, "Hunt", new IntVec3(60, 0)));
        Check("TryAutoMount blocks short haul when noCombatMounts=false, noWorkFromSaddle=true", !CallTryAutoMount(pawn, "HaulToCell", new IntVec3(10, 0)));

        RidingSettings.noCombatMounts = true; RidingSettings.noWorkFromSaddle = false;
        Check("TryAutoMount blocks combat job (AttackMelee) when noCombatMounts=true, noWorkFromSaddle=false", !CallTryAutoMount(pawn, "AttackMelee", new IntVec3(60, 0)));
        Check("TryAutoMount allows short haul when noCombatMounts=true, noWorkFromSaddle=false", CallTryAutoMount(pawn, "HaulToCell", new IntVec3(10, 0)));

        // RiderShouldDismount must not dismount combat jobs when noCombatMounts=false and noWorkFromSaddle=true
        RidingSettings.ResetDefaults();
        RidingSettings.noCombatMounts = false; RidingSettings.noWorkFromSaddle = true;
        Find.TickManager.TicksGame = 15;
        var combatRider = new Pawn { thingIDNumber = 20, CurJobDef = new JobDef { defName = "AttackStatic" }, pather = new Pawn_PathFollower { MovingNow = false } };
        var mountA = new Pawn { thingIDNumber = 21 };
        var driverCombat = new JobDriver_Mounted { Rider = combatRider, pawn = mountA };
        riderShouldDismount.Invoke(null, new object[] { driverCombat });
        Check("RiderShouldDismount keeps combat rider mounted when noCombatMounts=false, noWorkFromSaddle=true", !driverCombat._interrupted);

        var workRider = new Pawn { thingIDNumber = 22, CurJobDef = new JobDef { defName = "Mine" }, pather = new Pawn_PathFollower { MovingNow = false } };
        var driverWork = new JobDriver_Mounted { Rider = workRider, pawn = mountA };
        riderShouldDismount.Invoke(null, new object[] { driverWork });
        Check("RiderShouldDismount still dismounts work job when noCombatMounts=false, noWorkFromSaddle=true", driverWork._interrupted);

        // Reload to an earlier TicksGame must not lock out idle dismounting via stale active > now
        RidingSettings.ResetDefaults();
        var reloadRider = new Pawn { thingIDNumber = 42, CurJobDef = new JobDef { defName = "Goto" }, pather = new Pawn_PathFollower { MovingNow = true } };
        var driverReload = new JobDriver_Mounted { Rider = reloadRider, pawn = mountA };
        Find.TickManager.TicksGame = 1_000_005;
        riderShouldDismount.Invoke(null, new object[] { driverReload });
        reloadRider.CurJobDef = new JobDef { defName = "Wait_Wander" };
        reloadRider.pather.MovingNow = false;
        Find.TickManager.TicksGame = 50_010;
        riderShouldDismount.Invoke(null, new object[] { driverReload });
        Check("idle rider not dismounted immediately after earlier-save reload", !driverReload._interrupted);
        Find.TickManager.TicksGame = 50_010 + RidingSettings.dismountIdleSeconds * 60;
        riderShouldDismount.Invoke(null, new object[] { driverReload });
        Check("idle rider dismounts after grace period following earlier-save reload", driverReload._interrupted);

        // ForceDismount must clear lastActiveTick so remounting later into idle gets full grace period
        var remountRider = new Pawn { thingIDNumber = 99, CurJobDef = new JobDef { defName = "Goto" }, pather = new Pawn_PathFollower { MovingNow = true } };
        var mountB = new Pawn { thingIDNumber = 100 };
        remountRider.ExtData.Mount = mountB; mountB.ExtData.Rider = remountRider;
        var driverRemount = new JobDriver_Mounted { Rider = remountRider, pawn = mountB };
        Find.TickManager.TicksGame = 10_005;
        riderShouldDismount.Invoke(null, new object[] { driverRemount });
        forceDismount.Invoke(null, new object[] { remountRider });
        remountRider.ExtData.Mount = mountB; mountB.ExtData.Rider = remountRider;
        remountRider.CurJobDef = new JobDef { defName = "Wait_Wander" };
        remountRider.pather.MovingNow = false;
        driverRemount._interrupted = false;
        Find.TickManager.TicksGame = 20_010;
        riderShouldDismount.Invoke(null, new object[] { driverRemount });
        Check("remounted rider after ForceDismount gets idle grace period instead of instant dismount", !driverRemount._interrupted);

        Console.WriteLine(failed == 0 ? $"PASS: Riding.SelfTest ({passed}/{passed})" : $"FAIL: Riding.SelfTest ({failed} failed, {passed} passed)");
        return failed == 0 ? 0 : 1;
    }
}
