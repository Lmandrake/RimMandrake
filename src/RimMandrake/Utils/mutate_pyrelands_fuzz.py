#!/usr/bin/env python3
"""Planted-bug check for the Pyrelands fuzz: plants one defect at a time in a production kernel, runs
selftest_pyrelands_fuzz.py, and requires it to FAIL; always restores the kernel byte-identical (and verifies it).

    python3 src/RimMandrake/Utils/mutate_pyrelands_fuzz.py [N]      # N = only mutation number N (1-based)

Each mutation waits >=4 s before its run: winbuild's staged build can reuse a stale copy otherwise.
"""
import os
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
K = os.path.join(os.path.dirname(HERE), "Pyrelands", "Source", "Kernel")
FUZZ = os.path.join(os.path.dirname(HERE), "Pyrelands", "selftest_pyrelands_fuzz.py")

MUTATIONS = [
    ('RM_BurnKernel.cs', 'return (now + mapId) % intervalTicks == 0;', 'return now % intervalTicks == 0;', 'maps measure on the same tick'),
    ('RM_BurnKernel.cs', 'cx = sumX / count;', 'cx = sumZ / count;', "the burn centre's x is its z"),
    ('RM_BurnKernel.cs', 'if (ticks.Count > 0 && now - ticks[ticks.Count - 1] < intervalTicks)', 'if (ticks.Count > 0 && now - ticks[ticks.Count - 1] <= intervalTicks)', 'history samples one tick further apart'),
    ('RM_BurnKernel.cs', 'while (ticks.Count > 0 && now - ticks[0] > keepTicks)', 'while (ticks.Count > 0 && now - ticks[0] > keepTicks * 2)', 'the burn history is never pruned in time'),
    ('RM_BurnKernel.cs', 'if (ticks[i] <= cutoff)', 'if (ticks[i] < cutoff)', 'a sample exactly as old as asked for is skipped'),
    ('RM_BurnKernel.cs', 'return hasInstigator && instigatorHasFaction && factionIsPlayer;', 'return !hasInstigator || (instigatorHasFaction && factionIsPlayer);', "lightning is the colony's fault"),
    ('RM_BurnKernel.cs', 'return Math.Min(cap, debt + playerFires * perFirePerCheck);', 'return debt + playerFires * perFirePerCheck;', 'arson debt has no cap'),
    ('RM_BurnKernel.cs', 'return Math.Max(0f, debt - decayPerCheck);', 'return debt - decayPerCheck;', 'arson debt goes negative'),
    ('RM_BurnKernel.cs', 'return Math.Min(threshold, cap);', 'return threshold;', 'a raid threshold above the cap can never be reached'),
    ('RM_BurnKernel.cs', 'if (ticksSinceAnyFire < quietTicks)', 'if (ticksSinceAnyFire <= quietTicks)', 'the standing burn waits one check longer'),
    ('RM_BurnKernel.cs', 'if (now - lastAttemptTick < retryTicks)', 'if (now - lastAttemptTick <= retryTicks)', 'reseed retry a check longer'),
    ('RM_BurnKernel.cs', 'ticksSinceAnyFire = 0;\n                return RM_ReseedDecision.FiresPresent;', 'return RM_ReseedDecision.FiresPresent;', 'a fire does not reset the quiet clock'),
    ('RM_BurnKernel.cs', 'if (inHomeArea)', 'if (false)', 'the biome lights fires inside the home area'),
    ('RM_BurnKernel.cs', 'return distSq < minDistFromColony * minDistFromColony;', 'return distSq <= minDistFromColony * minDistFromColony;', 'a cell exactly at the minimum distance is too close'),
    ('RM_BurnKernel.cs', 'nextFrontTick = -1;\n                return RM_FrontAction.Disabled;', 'return RM_FrontAction.Disabled;', 'a switched-off fire clock keeps its stale deadline'),
    ('RM_BurnKernel.cs', 'if (now < nextFrontTick)', 'if (now <= nextFrontTick)', 'the front fires a tick late'),
    ('RM_BurnKernel.cs', 'nextFrontTick = now + schedule();\n            return RM_FrontAction.Fire;', 'return RM_FrontAction.Fire;', 'a fired front is never re-armed'),
    ('RM_BurnKernel.cs', 'float days = minDays + roll01 * (maxDays - minDays);', 'float days = minDays + roll01 * maxDays;', 'fronts scheduled past the maximum interval'),
    ('RM_BurnKernel.cs', 'double ux = sx / m, uz = sz / m;', 'double ux = sx, uz = sz;', 'a diagonal front folds onto too few cells'),
    ('RM_BurnKernel.cs', 'for (int i = -half; i < width - half; i++)', 'for (int i = -half; i <= half; i++)', 'an even-width front is one cell too wide'),
    ('RM_BurnKernel.cs', 'if (debt < EffectiveRaidThreshold(threshold, cap))', 'if (debt <= EffectiveRaidThreshold(threshold, cap))', 'the raid needs one point more debt'),
    ('RM_BurnKernel.cs', 'return hostile || hasGoodwill;\n        }\n\n        /// <summary>TryExecuteWorker, first half', 'return hostile;\n        }\n\n        /// <summary>TryExecuteWorker, first half', 'a neutral tribe can never be soured into a raid'),
    ('RM_BurnKernel.cs', 'return hasGoodwill ? RM_RaidPlan.InsultFirst : RM_RaidPlan.Refuse;', 'return RM_RaidPlan.InsultFirst;', 'a faction with no goodwill is insulted'),
    ('RM_BurnKernel.cs', 'return Math.Max(minPoints, points * factor);', 'return points * factor;', 'a small raid has no floor'),
    ('RM_BurnKernel.cs', 'if (!anyBurn || fireCount < minFires)', 'if (!anyBurn || fireCount <= minFires)', 'the harvest needs one fire more than asked'),
    ('RM_BurnKernel.cs', 'return tribesPresent && !hostile;', 'return tribesPresent;', 'hostile tribes still send a harvest'),
    ('RM_BurnKernel.cs', 'return enabled && !(roll01 >= fraction);', 'return enabled && !(roll01 > fraction);', 'the rite roll is inclusive'),
    ('RM_BurnKernel.cs', 'hi = max < min ? min : max;', 'hi = max;', 'a rite party range with max below min'),
    # bar fire_catches_and_runs: the Fire pace
    ('RM_BurnKernel.cs', 'Math.Max(FirePacePercentMin, Math.Min(FirePacePercentMax, pacePct));', 'Math.Max(FirePacePercentMin, pacePct);', 'the Fire pace runs past its high end'),
    ('RM_BurnKernel.cs', 'public static int CarryTicks(int pacePct) => WindCarryTicks * 100 / ClampPace(pacePct);', 'public static int CarryTicks(int pacePct) => WindCarryTicks;', 'the carry clock ignores the Fire pace'),
    ('RM_BurnKernel.cs', 'WindCarryExtraTicks * 100 / ClampPace(pacePct);', 'WindCarryExtraTicks * ClampPace(pacePct) / 100;', 'a faster pace waits longer for its spread'),
    ('RM_FurnaceKernel.cs', 'float over = Math.Min(ambient - chargeAmbientC, chargeSpanC);', 'float over = ambient - chargeAmbientC;', 'a freak reading fills the beast in one check'),
    ('RM_FurnaceKernel.cs', 'step = -bleedPerCheckAtFullCold * (under / bleedSpanC);', 'step = bleedPerCheckAtFullCold * (under / bleedSpanC);', 'cold charges the beast'),
    ('RM_FurnaceKernel.cs', 'return charge < 0f ? 0f : charge > 1f ? 1f : charge;', 'return charge > 1f ? 1f : charge;', 'charge below zero'),
    ('RM_FurnaceKernel.cs', 'return slept < minRestTicks ? RM_RestOutcome.WokeTooShort : RM_RestOutcome.WokeRested;', 'return slept <= minRestTicks ? RM_RestOutcome.WokeTooShort : RM_RestOutcome.WokeRested;', 'a rest of exactly the minimum is too short'),
    ('RM_FurnaceKernel.cs', 'restingTicks = 0;\n            return slept', 'return slept', 'the rest clock survives waking'),
    ('RM_FurnaceKernel.cs', 'return Math.Max(0.25f, baseSize / classicBodySize);', 'return baseSize / classicBodySize;', 'a small beast has no size floor'),
    ('RM_FurnaceKernel.cs', 'spread = Math.Max(1.5f, 1.5f * sizeRatio);', 'spread = 1.5f * sizeRatio;', 'a small beast smoulders in a pinpoint'),
    ('RM_FurnaceKernel.cs', 'return now - lastSortieTick >= cooldownTicks;', 'return now - lastSortieTick > cooldownTicks;', 'the hawk sortie cooldown a tick long'),
    ('RM_FireEcoKernel.cs', 'if (rainfall < rMin || rainfall >= rMax)', 'if (rainfall < rMin || rainfall > rMax)', 'rainfall band is closed at the top'),
    ('RM_FireEcoKernel.cs', 'if (mountainousOrImpassable)', 'if (false)', 'the grassland biome wins mountain tiles'),
    ('RM_FireEcoKernel.cs', 'if (rolled.Count > bound)', 'if (false)', 'the roll set is never cleared'),
    ('RM_FireEcoKernel.cs', 'return gateOn && rainFallsBlack && chosenDefName', 'return gateOn && chosenDefName', 'black rain ignores the biome trait (every biome rains black)'),
    ('RM_FireEcoKernel.cs', '!spawned || attachedToPawn)', '!spawned)', 'a burning pawn seeds scorch-fruit'),
    ('RM_FireEcoKernel.cs', 'n == "Gravel" ||', '', 'gravel is not scorchable'),
    ('RM_FireEcoKernel.cs', 'return gateOn && rainFallsBlack && chosenDefName != null && Array.IndexOf(OrdinaryRainDefNames, chosenDefName) >= 0;', 'return gateOn && rainFallsBlack && chosenDefName != null;', 'black rain replaces clear skies too'),
    ('RM_FireEcoKernel.cs', 'StartsWith("RM_FE_", StringComparison.Ordinal);\n        }\n\n        /// <summary>The fire-tick gate', 'StartsWith("RM_FE", StringComparison.Ordinal);\n        }\n\n        /// <summary>The fire-tick gate', 'the ground prefix loses its underscore'),
    ('RM_FireEcoKernel.cs', 'return IsPyrelandsGround(n) ||', 'return n.StartsWith("RM_FE_Ground_", StringComparison.Ordinal) ||', 'the fire-tick gate narrows back to RM_FE_Ground_* (deep-ash regression)'),
    ('RM_FireEcoKernel.cs', 'if (v > cap)', 'if (false)', 'ash fertility is uncapped'),
    ('RM_FireEcoKernel.cs', 'return pyrelandsEnabled && bonusOn && spawned && !attachedToPawn && scorchable;', 'return pyrelandsEnabled && spawned && !attachedToPawn && scorchable;', 'the burn stamp ignores its toggle'),
    ('RM_FireEcoKernel.cs', 'return fireEcologyOn && IsScorchableGround(terrainDefName);', 'return IsScorchableGround(terrainDefName);', 'the fire-tick hook ignores the fire-ecology switches'),
    # bar pyre_smoke_weather_chokes: the choking smoke
    ('RM_FireEcoKernel.cs', 'if (!gateOn || !smokeOn || !breathes || roofed || !(share > 0f)) return 0f;', 'if (!gateOn || !smokeOn || !breathes || !(share > 0f)) return 0f;', 'the smoke chokes a pawn under a roof'),
    ('RM_FireEcoKernel.cs', 'return SmokeGainPerCheck * s * (1f - res);', 'return SmokeGainPerCheck * s;', 'a gas mask does nothing against the smoke'),
    ('RM_FireEcoKernel.cs', 'public const float SmokeGainPerCheck = 0.02f;', 'public const float SmokeGainPerCheck = 0.01f;', 'the smoke is too thin to show its sign inside its shortest spell'),
    ('RM_FireEcoKernel.cs', 'if (!enabled || !gateOn || !(xmlWeight > 0f) || !(frequency > 0f)) return 0f;', 'if (!gateOn || !(xmlWeight > 0f) || !(frequency > 0f)) return 0f;', 'the smoke still comes with its switch off'),
]


def _raise_on_signal(signum, _frame):
    # A `timeout` or a watchdog sends SIGTERM; Python's default dies without running `finally`, which once left a planted
    # mutant (`if (false)`) in RM_FireEcoKernel.cs. Turning the signal into an exception makes the restore below run.
    raise KeyboardInterrupt("signal %d" % signum)


def main(argv):
    for sig in (signal.SIGTERM, getattr(signal, "SIGHUP", None)):
        if sig is not None:
            signal.signal(sig, _raise_on_signal)
    only = None
    if argv:
        try:
            only = int(argv[0])
        except ValueError:
            print(f"ERROR: invalid mutation number {argv[0]!r} (expected 1..{len(MUTATIONS)})")
            return 2
        if not (1 <= only <= len(MUTATIONS)):
            print(f"ERROR: mutation number {only} out of range (expected 1..{len(MUTATIONS)})")
            return 2
    caught = missed = 0
    for n, (f, old, new, label) in enumerate(MUTATIONS, 1):
        if only is not None and n != only:
            continue
        p = os.path.join(K, f)
        with open(p, "rb") as fh:
            orig = fh.read()
        text = orig.decode("utf-8")
        if text.count(old) != 1:
            print(f"{n:2d} SKIP (pattern matches {text.count(old)}x) {label}")
            missed += 1
            continue
        try:
            with open(p, "wb") as fh:
                fh.write(text.replace(old, new).encode("utf-8"))
            time.sleep(4)
            os.utime(p, None)
            rc = subprocess.run([sys.executable, FUZZ, "--fuzz-scale", "0.5"], capture_output=True, text=True)
            out = rc.stdout + rc.stderr
            first = next((l for l in out.splitlines() if l.startswith("FAIL")), "")
            # A real catch needs both a non-zero exit AND a FAIL line from the fuzz itself; a build failure
            # or an unrun harness crash (traceback / missing winbuild) has no FAIL line and must not read CAUGHT.
            failed = rc.returncode != 0 and "selftest build FAILED" not in out and bool(first)
            detail = first or (next((l for l in out.splitlines() if l.strip()), "") if rc.returncode != 0 else "")
            print(f"{n:2d} {'CAUGHT' if failed else 'MISSED'} {label} | {detail}")
            caught += failed
            missed += not failed
        finally:
            with open(p, "wb") as fh:
                fh.write(orig)
            with open(p, "rb") as fh:
                assert fh.read() == orig, "restore failed"
    print(f"mutations: {caught} caught, {missed} missed/skipped")
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
