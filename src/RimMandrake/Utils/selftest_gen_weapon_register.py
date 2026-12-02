#!/usr/bin/env python3
"""Offline selftest for gen_weapon_register.py formulas and apDerived classification.

Verifies:
  1 ranged_dps and melee_dps reproduce published RimWorld figures (assault rifle 10.88, 1.4 gladius 7.04).
  2 projectile_ap matches Verse.ProjectileProperties.GetArmorPenetration across all branches:
    - armorless DamageDef (EMP/Stun/Smoke) -> 0.0
    - explicit armorPenetrationBase (including explicit 0.0) -> that value
    - defaultArmorPenetration when damageAmountBase == -1 and armorPenetrationBase < 0
    - derived damage * 0.015 using damageDef.defaultDamage when damageAmountBase == -1 (e.g. Flame 10 -> 0.15)
    - None (UNMEASURED) when neither damageAmountBase nor defaultDamage is usable
  3 _ranged_fields and _melee_fields set apDerived accurately (never True on explicit 0.0, armorless 0.0,
    or defaultArmorPenetration; True only when derived from damage * 0.015).

    python3 src/RimMandrake/Utils/selftest_gen_weapon_register.py
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_weapon_register as G  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    print(("PASS  " if cond else "FAIL  ") + name + ("" if cond else f"  [{detail}]"))
    if not cond:
        FAILS.append(name)


def approx(got, want, tol=1e-6):
    return got is not None and abs(got - want) <= tol


def main() -> int:
    # 1. Core DPS formulas
    ar = G.ranged_dps(11.0, 3.0, 1.0, 1.7, 10.0)
    check("1a assault rifle ranged_dps == 10.88", approx(ar, 10.88, 0.01), str(ar))
    gl = G.melee_dps(G.CALIB_FORMULA_TOOLS)
    check("1b gladius melee_dps == 7.04", approx(gl, 7.04, 0.01), str(gl))

    # 2. projectile_ap branches
    flame = {"label": "flame", "armorCategory": "Heat", "defaultArmorPenetration": -1, "defaultDamage": 10, "harmsHealth": True}
    sharp = {"label": "bullet", "armorCategory": "Sharp", "defaultArmorPenetration": -1, "defaultDamage": 12, "harmsHealth": True}
    sharp_defap = {"label": "stab", "armorCategory": "Sharp", "defaultArmorPenetration": 0.25, "defaultDamage": 50, "harmsHealth": True}
    emp = {"label": "EMP", "armorCategory": None, "defaultArmorPenetration": -1, "defaultDamage": 50, "harmsHealth": False}
    nodmg = {"label": "mystery", "armorCategory": "Sharp", "defaultArmorPenetration": -1, "defaultDamage": -1, "harmsHealth": True}

    ap_explicit = G.projectile_ap({"damageAmountBase": 11, "armorPenetrationBase": 0.19}, sharp)
    check("2a explicit armorPenetrationBase", approx(ap_explicit, 0.19), str(ap_explicit))

    ap_zero = G.projectile_ap({"damageAmountBase": 11, "armorPenetrationBase": 0.0}, sharp)
    check("2b explicit 0.0 armorPenetrationBase", approx(ap_zero, 0.0), str(ap_zero))

    ap_emp = G.projectile_ap({"damageAmountBase": -1, "armorPenetrationBase": -1}, emp)
    check("2c armorless DamageDef -> 0.0", approx(ap_emp, 0.0), str(ap_emp))

    ap_from_dmg = G.projectile_ap({"damageAmountBase": 11, "armorPenetrationBase": -1}, sharp)
    check("2d explicit dmg + -1 AP -> dmg * 0.015", approx(ap_from_dmg, 0.165), str(ap_from_dmg))

    ap_defap = G.projectile_ap({"damageAmountBase": -1, "armorPenetrationBase": -1}, sharp_defap)
    check("2e -1 dmg + -1 AP + defaultArmorPenetration -> defaultArmorPenetration",
          approx(ap_defap, 0.25), str(ap_defap))

    ap_flame = G.projectile_ap({"damageAmountBase": -1, "armorPenetrationBase": -1}, flame)
    check("2f -1 dmg + -1 AP + -1 defaultAP -> defaultDamage * 0.015 (Molotov/Flame = 0.15)",
          approx(ap_flame, 0.15), str(ap_flame))

    ap_unmeasured = G.projectile_ap({"damageAmountBase": -1, "armorPenetrationBase": -1}, nodmg)
    check("2g -1 dmg + -1 defaultDamage -> None (UNMEASURED, not 0.0)",
          ap_unmeasured is None, str(ap_unmeasured))

    # 3. _ranged_fields and _melee_fields apDerived
    dmgdefs = {"Flame": flame, "Bullet": sharp, "Stab": sharp_defap, "EMP": emp}
    projs = {
        "Proj_Molotov": {"damageDef": "Flame", "damageAmountBase": -1, "armorPenetrationBase": -1},
        "Proj_ZeroAP": {"damageDef": "Bullet", "damageAmountBase": 10, "armorPenetrationBase": 0.0},
        "Proj_EMP": {"damageDef": "EMP", "damageAmountBase": -1, "armorPenetrationBase": -1},
        "Proj_DefAP": {"damageDef": "Stab", "damageAmountBase": -1, "armorPenetrationBase": -1},
    }

    def run_ranged(proj_name):
        r = {"kind": "ranged", "isTurretGun": False}
        G._ranged_fields(r, {"tools": []}, {"defaultProjectile": proj_name, "range": 20, "warmupTime": 1.0},
                         {"RangedWeapon_Cooldown": 1.5}, dmgdefs, projs)
        return r

    rm = run_ranged("Proj_Molotov")
    check("3a ranged Molotov derives 0.15 AP and sets apDerived=True",
          approx(rm["ap"], 0.15) and rm["apDerived"] is True, f"ap={rm['ap']} apDerived={rm['apDerived']}")

    rz = run_ranged("Proj_ZeroAP")
    check("3b ranged explicit 0.0 AP sets apDerived=False",
          approx(rz["ap"], 0.0) and rz["apDerived"] is False, f"ap={rz['ap']} apDerived={rz['apDerived']}")

    re_ = run_ranged("Proj_EMP")
    check("3c ranged armorless EMP sets ap=0.0 and apDerived=False",
          approx(re_["ap"], 0.0) and re_["apDerived"] is False, f"ap={re_['ap']} apDerived={re_['apDerived']}")

    rd = run_ranged("Proj_DefAP")
    check("3d ranged defaultArmorPenetration sets ap=0.25 and apDerived=False",
          approx(rd["ap"], 0.25) and rd["apDerived"] is False, f"ap={rd['ap']} apDerived={rd['apDerived']}")

    rmel_zero = {"kind": "melee", "label": "club", "craftable": True, "costList": [], "stuffable": False}
    G._melee_fields(rmel_zero, {}, [{"label": "head", "power": 10, "cooldownTime": 2.0, "armorPenetration": 0.0, "capacities": ["Blunt"]}], dmgdefs)
    check("3e melee explicit 0.0 AP sets apDerived=False",
          approx(rmel_zero["ap"], 0.0) and rmel_zero["apDerived"] is False,
          f"ap={rmel_zero['ap']} apDerived={rmel_zero['apDerived']}")

    rmel_der = {"kind": "melee", "label": "blade", "craftable": True, "costList": [], "stuffable": False}
    G._melee_fields(rmel_der, {}, [{"label": "edge", "power": 10, "cooldownTime": 2.0, "armorPenetration": -1, "capacities": ["Cut"]}], dmgdefs)
    check("3f melee -1 AP derives 0.15 and sets apDerived=True",
          approx(rmel_der["ap"], 0.15) and rmel_der["apDerived"] is True,
          f"ap={rmel_der['ap']} apDerived={rmel_der['apDerived']}")

    print(f"RESULT: {'PASS' if not FAILS else 'FAIL'} ({len(FAILS)} failure(s))")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
