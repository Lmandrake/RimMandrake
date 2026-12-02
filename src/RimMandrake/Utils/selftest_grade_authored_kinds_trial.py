#!/usr/bin/env python3
"""Selftest for src/RimMandrake/Utils/grade_authored_kinds_trial.py.

Covers:
  1. HEAD worktree passes all checks (including post-split GalacticEmpire_Campaign.xml).
  2. STOP SIGN 2 catches vanilla Tribal_* inside an inline <kindDef>Combat</kindDef>
     block of a wholesale <pawnGroupMakers Inherit="False"> DeepDesertTribes patch.
  3. STOP SIGN 2 catches vanilla Pirate* inside an inline <kindDef>Combat</kindDef>
     block of a wholesale BlackstarCompany patch.
  4. STOP SIGN 2 does NOT false-positive on vanilla Tribal_* inside a non-combat
     <kindDef>Trader</kindDef> block (restored vanilla group).
  5. Pre-split GalacticEmpire.xml worktrees remain accepted.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
SCRIPT = HERE / "grade_authored_kinds_trial.py"
PATCH_REL = Path("src/RimUtinni/UtinniPatches/Patches")


def _run(root: Path) -> tuple[int, str, str]:
    p = subprocess.run(
        [sys.executable, str(SCRIPT), str(root)],
        capture_output=True,
        text=True,
    )
    return p.returncode, p.stdout, p.stderr


def _copy_patches(dst_root: Path, empire_name: str = "GalacticEmpire_Campaign.xml") -> Path:
    dst = dst_root / PATCH_REL
    dst.mkdir(parents=True, exist_ok=True)
    src = REPO / PATCH_REL
    shutil.copy2(src / "DeepDesertTribes.xml", dst / "DeepDesertTribes.xml")
    shutil.copy2(src / "BlackstarCompany.xml", dst / "BlackstarCompany.xml")
    shutil.copy2(src / "GalacticEmpire_Campaign.xml", dst / empire_name)
    return dst


def main() -> int:
    ok = fail = 0

    def check(name: str, cond: bool, detail: str = "") -> None:
        nonlocal ok, fail
        if cond:
            ok += 1
            print(f"  PASS  {name}")
        else:
            fail += 1
            print(f"  FAIL  {name}  ({detail})")

    # 1. HEAD passes cleanly
    rc, out, err = _run(REPO)
    check(
        "HEAD passes all checks (including GalacticEmpire_Campaign.xml)",
        rc == 0 and "FAILED" not in out,
        f"rc={rc}\n{out}{err}",
    )

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)

        # 2. Inline Combat block with vanilla Tribal_Warrior MUST FAIL STOP SIGN 2
        wt1 = root / "wt_tribal"
        pdir = _copy_patches(wt1)
        ddt = pdir / "DeepDesertTribes.xml"
        text = ddt.read_text(encoding="utf-8")
        assert "<kindDef>Combat</kindDef>" in text and "<options>" in text
        idx_c = text.index("<kindDef>Combat</kindDef>")
        idx_o = text.index("<options>", idx_c)
        patched = (
            text[: idx_o + len("<options>")]
            + "\n              <Tribal_Warrior>10</Tribal_Warrior>"
            + text[idx_o + len("<options>") :]
        )
        ddt.write_text(patched, encoding="utf-8")
        rc, out, err = _run(wt1)
        check(
            "STOP SIGN 2 catches Tribal_Warrior inside inline Inherit=False Combat block",
            rc == 1 and "FAIL  DeepDesertTribes: no vanilla kinds in a Combat group" in out,
            f"rc={rc}\n{out}{err}",
        )

        # 3. Inline Combat block with vanilla Pirate in BlackstarCompany MUST FAIL STOP SIGN 2
        wt2 = root / "wt_pirate"
        pdir = _copy_patches(wt2)
        bsc = pdir / "BlackstarCompany.xml"
        bsc.write_text(
            "<Patch><Operation Class=\"PatchOperationReplace\">"
            "<xpath>Defs/FactionDef[defName=\"Pirate\"]/pawnGroupMakers</xpath>"
            "<value><pawnGroupMakers Inherit=\"False\">"
            "<li><kindDef>Trader</kindDef><options><Pirate>1</Pirate></options></li>"
            "<li><kindDef>Peaceful</kindDef><options><Pirate>1</Pirate></options></li>"
            "<li><kindDef>Settlement</kindDef><options><Pirate>1</Pirate></options></li>"
            "<li><kindDef>Combat</kindDef><options>"
            "<RUT_Jawa_Blackstar_Raider>5</RUT_Jawa_Blackstar_Raider>"
            "<Pirate>5</Pirate>"
            "</options></li>"
            "</pawnGroupMakers></value></Operation></Patch>\n",
            encoding="utf-8",
        )
        rc, out, err = _run(wt2)
        check(
            "STOP SIGN 2 catches Pirate inside inline BlackstarCompany Combat block",
            rc == 1 and "FAIL  BlackstarCompany: no vanilla kinds in a Combat group" in out,
            f"rc={rc}\n{out}{err}",
        )

        # 4. Vanilla Tribal_* in a non-combat Trader block must NOT fail STOP SIGN 2
        wt3 = root / "wt_noncombat"
        pdir = _copy_patches(wt3)
        ddt = pdir / "DeepDesertTribes.xml"
        text = ddt.read_text(encoding="utf-8")
        idx_t = text.index("<kindDef>Trader</kindDef>")
        idx_o = text.index("<options>", idx_t)
        patched = (
            text[: idx_o + len("<options>")]
            + "\n              <Tribal_Warrior>10</Tribal_Warrior>"
            + text[idx_o + len("<options>") :]
        )
        ddt.write_text(patched, encoding="utf-8")
        rc, out, err = _run(wt3)
        check(
            "STOP SIGN 2 ignores vanilla Tribal_* in non-combat Trader group",
            rc == 0 and "PASS  DeepDesertTribes: no vanilla kinds in a Combat group" in out,
            f"rc={rc}\n{out}{err}",
        )

        # 5. Pre-split GalacticEmpire.xml remains accepted
        wt4 = root / "wt_presplit"
        _copy_patches(wt4, empire_name="GalacticEmpire.xml")
        rc, out, err = _run(wt4)
        check(
            "pre-split GalacticEmpire.xml worktree passes",
            rc == 0 and "PASS  GalacticEmpire parses as XML" in out,
            f"rc={rc}\n{out}{err}",
        )

    print(f"\n  {ok}/{ok + fail} passed")
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
