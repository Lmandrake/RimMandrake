#!/usr/bin/env python3
"""Regression test for T_SETTINGS_SWEEP_OFFLINE on Explosive Knockback (bar settings_scale_and_switch: "the container mass
limit ... take[s] effect" and "the container shove off, closed containers stay put, goods kept").

Danger: the shipped throw plan stops reading a Mod Settings line, or RimMandrakeExplosiveKnockbackSettings.Rules() hands it
the wrong setting, so the player's container switch or slider does nothing. The settings sweep must go red.
Evidence: blind look LOOK-ExplosiveKnockback-blind_round-1-093ca5 planted two such faults and the sweep stayed green (rc 0):
  P7  RM_KnockbackPlan.cs Container(): `if (!q.shoveClosedContainers)` -> `if (false && !q.shoveClosedContainers)`
      (the sweep's locker row read its own mirror `!w.shoveClosedContainers ? "None"`, never the plan);
  P8  RM_KnockbackMod.cs Rules(): `containerMassLimit = closedContainerMassLimit,` -> `containerMassLimit = lightMassLimit,`
      (the static half checked Kernel()'s mapping but not Rules()').

The test copies the sweep's inputs into a scratch tree with the repo's layout, plants each fault there (the real tree is
never touched), and runs `selftest_explosiveknockback_settings_sweep.py --half offline` on the copy:
1. the unplanted copy passes (rc 0), so a red planted run is the plant's doing;
2. each planted copy fails (rc != 0) with a FAIL line that names the broken setting.

    python3 src/RimMandrake/ExplosiveKnockback/selftest_explosiveknockback_sweep_container_rules.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
MOD_REL = os.path.join("src", "RimMandrake", "ExplosiveKnockback")
UTILS_REL = os.path.join("src", "RimMandrake", "Utils")
SCENES_REL = os.path.join("design", "concepts", "ExplosiveKnockback", "scenes.json")
SWEEP = os.path.join(MOD_REL, "selftest_explosiveknockback_settings_sweep.py")

# (id, file under Source/, the shipped text, the planted text, a word the sweep's FAIL line must name)
PLANTS = [
    ("P7 plan ignores the container shove switch", "RM_KnockbackPlan.cs",
     "if (!q.shoveClosedContainers)\n", "if (false && !q.shoveClosedContainers)\n", "shoveClosedContainers"),
    ("P8 Rules() carries the goods limit as the container limit", "RM_KnockbackMod.cs",
     "containerMassLimit = closedContainerMassLimit,", "containerMassLimit = lightMassLimit,", "containerMassLimit"),
    ("P8b Rules() carries the closed guard as the container shove", "RM_KnockbackMod.cs",
     "shoveClosedContainers = shoveClosedContainers,", "shoveClosedContainers = closedContainerGuard,", "shoveClosedContainers"),
]


def mirror(dst):
    """The sweep's inputs in the repo's layout under dst (no art, no assemblies)."""
    shutil.copytree(os.path.join(REPO, MOD_REL), os.path.join(dst, MOD_REL),
                    ignore=shutil.ignore_patterns("Textures", "Assemblies", "__pycache__", "bin", "obj"))
    os.makedirs(os.path.join(dst, UTILS_REL))
    for f in ("rmpaths.py", "winbuild.py"):
        shutil.copy(os.path.join(REPO, UTILS_REL, f), os.path.join(dst, UTILS_REL, f))
    os.makedirs(os.path.dirname(os.path.join(dst, SCENES_REL)))
    shutil.copy(os.path.join(REPO, SCENES_REL), os.path.join(dst, SCENES_REL))


def run(tree):
    r = subprocess.run([sys.executable, "-B", os.path.join(tree, SWEEP), "--half", "offline"], cwd=tree,
                       capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=1200)
    return r.returncode, (r.stdout + r.stderr).replace("\r", "")


def main():
    bad = total = 0
    with tempfile.TemporaryDirectory(prefix="ek_sweep_rules_") as tmp:
        base = os.path.join(tmp, "base")
        mirror(base)
        rc, out = run(base)
        total += 1
        if "UNMEASURED" in out:
            print("FAIL UNMEASURED: no Windows dotnet.exe / D: staging root on this machine")
            return 2
        if rc != 0:
            bad += 1
            print("FAIL the unplanted copy does not pass the sweep (rc %d): %s" % (rc, " / ".join(out.strip().splitlines()[-3:])))
        else:
            print("ok   the unplanted copy passes the sweep")
        for pid, f, old, new, word in PLANTS:
            total += 1
            tree = os.path.join(tmp, pid.split()[0])
            mirror(tree)
            path = os.path.join(tree, MOD_REL, "Source", f)
            src = open(path, encoding="utf-8").read()
            if src.count(old) != 1:
                bad += 1
                print("FAIL %s: the shipped text %r is in %s %d times, not once" % (pid, old.strip(), f, src.count(old)))
                continue
            with open(path, "w", encoding="utf-8", newline="") as fh:
                fh.write(src.replace(old, new, 1))
            rc, out = run(tree)
            named = [l for l in out.splitlines() if l.startswith("FAIL") and word in l and "NOT CAUGHT" not in l]
            if rc != 0 and named:
                print("ok   %s: caught -> %s" % (pid, named[0][:200]))
            else:
                bad += 1
                print("FAIL %s: the sweep %s (rc %d); last line: %s" % (
                    pid, "names no fault of %s" % word if rc else "stays green", rc, (out.strip().splitlines() or ["-"])[-1][:300]))
    print("explosive knockback sweep container rules: %s (%d/%d ok)" % ("PASS" if not bad else "FAIL", total - bad, total))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
