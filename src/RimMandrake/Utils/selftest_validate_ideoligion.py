#!/usr/bin/env python3
"""Offline selftest for validate_ideoligion.py (synthetic dump, no live game).

Verifies that validate_ideoligion.py keeps its documented exit-code contract:
  - "Exit 0 = no ERRORs. WARNs and INFO never change the exit code."
  - Malformed XML in --xml <dir> or --xml <file> produces an ERROR and exits 1
    rather than printing "No errors." and exiting 0.
  - _active_mods() reads <activeMods> only (not <knownExpansions>).
  - Active-mod / MayRequire lookup checks each def in its own def-type table.
"""
import contextlib
import io
import json
import os
import sys
import tempfile
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import validate_ideoligion as V  # noqa: E402


GOOD_FACTION_XML = """<?xml version="1.0" encoding="utf-8"?>
<Defs>
  <FactionDef>
    <defName>RM_TestFaction</defName>
    <ideoName>Test Faith</ideoName>
    <fixedIdeo>true</fixedIdeo>
    <forcedMemes>
      <li>Structure_TheistEmbodied</li>
      <li>HumanPrimacy</li>
    </forcedMemes>
    <deityPresets>
      <li><name>Sun</name></li>
    </deityPresets>
  </FactionDef>
</Defs>
"""

BROKEN_XML = "<Defs><FactionDef><defName>Broken</FactionDef></Defs>"

MODS_CONFIG_XML = """<?xml version="1.0" encoding="utf-8"?>
<ModsConfigData>
  <activeMods>
    <li>ludeon.rimworld</li>
    <li>ludeon.rimworld.ideology</li>
  </activeMods>
  <knownExpansions>
    <li>ludeon.rimworld.royalty</li>
    <li>sneaky.expansion.only</li>
  </knownExpansions>
</ModsConfigData>
"""


def write_synthetic_dump(root: Path) -> Path:
    defs_dir = root / "defs"
    defs_dir.mkdir(parents=True, exist_ok=True)
    (root / "manifest.json").write_text(
        json.dumps({"capturedUtc": "2026-12-02T00:00:00Z", "gameVersion": "1.6.test"}),
        encoding="utf-8",
    )
    (defs_dir / "MemeDef.json").write_text(
        json.dumps({
            "defs": [
                {
                    "defName": "Structure_TheistEmbodied",
                    "packageId": "ludeon.rimworld.ideology",
                    "modName": "Ideology",
                    "fields": {"category": "Structure", "impact": 1, "deityCount": {"min": 1, "max": 1}},
                },
                {
                    "defName": "HumanPrimacy",
                    "packageId": "ludeon.rimworld.ideology",
                    "modName": "Ideology",
                    "fields": {"category": "Normal", "impact": 2},
                },
                {
                    "defName": "SharedName",
                    "packageId": "ludeon.rimworld.ideology",
                    "modName": "Ideology",
                    "fields": {"category": "Normal", "impact": 1},
                },
            ]
        }),
        encoding="utf-8",
    )
    (defs_dir / "PreceptDef.json").write_text(json.dumps({"defs": []}), encoding="utf-8")
    (defs_dir / "IssueDef.json").write_text(json.dumps({"defs": []}), encoding="utf-8")
    (defs_dir / "StyleCategoryDef.json").write_text(
        json.dumps({
            "defs": [
                {"defName": "Techist", "packageId": "ludeon.rimworld.ideology", "modName": "Ideology", "fields": {}},
                {"defName": "SharedName", "packageId": "mod.inactive.style", "modName": "Inactive Style Mod", "fields": {}},
            ]
        }),
        encoding="utf-8",
    )
    (defs_dir / "RitualPatternDef.json").write_text(json.dumps({"defs": []}), encoding="utf-8")
    return defs_dir


def run_cli(argv, dump_defs_dir: Path):
    orig_dump = V.DUMP
    orig_override = V.MODS_CONFIG_OVERRIDE
    orig_argv = sys.argv
    buf = io.StringIO()
    err = io.StringIO()
    V.DUMP = dump_defs_dir
    V.MODS_CONFIG_OVERRIDE = None
    sys.argv = ["validate_ideoligion.py"] + argv
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
            try:
                rc = V.main()
            except SystemExit as e:
                rc = e.code if isinstance(e.code, int) else 1
    finally:
        V.DUMP = orig_dump
        V.MODS_CONFIG_OVERRIDE = orig_override
        sys.argv = orig_argv
    return rc, buf.getvalue(), err.getvalue()


def main():
    fails = []

    def check(name, cond, detail=""):
        if cond:
            print(f"  ok   {name}")
        else:
            print(f"  FAIL {name}  {detail}")
            fails.append(name)

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        dump_defs = write_synthetic_dump(root / "dump")
        mods_cfg = root / "ModsConfig.xml"
        mods_cfg.write_text(MODS_CONFIG_XML, encoding="utf-8")

        # 1. --xml <dir> with 1 valid + 1 malformed XML must exit 1 and not claim "No errors."
        mixed_dir = root / "mixed_xml"
        mixed_dir.mkdir()
        (mixed_dir / "good.xml").write_text(GOOD_FACTION_XML, encoding="utf-8")
        (mixed_dir / "broken.xml").write_text(BROKEN_XML, encoding="utf-8")
        rc, out, _ = run_cli(["--xml", str(mixed_dir), "--mods-config", str(mods_cfg)], dump_defs)
        check(
            "xml dir with valid + malformed XML exits 1 and reports xml/parse",
            rc == 1 and "xml/parse" in out and "No errors." not in out,
            f"rc={rc} out={out!r}",
        )

        # 2. --xml <single malformed file> exits 1 and reports xml/parse (not "no religions found")
        broken_file = mixed_dir / "broken.xml"
        rc2, out2, _ = run_cli(["--xml", str(broken_file), "--mods-config", str(mods_cfg)], dump_defs)
        check(
            "single malformed XML file exits 1 with xml/parse error",
            rc2 == 1 and "xml/parse" in out2 and "no religions found" not in out2,
            f"rc={rc2} out={out2!r}",
        )

        # 3. --xml <dir> with only valid XML exits 0 and reports "No errors."
        good_dir = root / "good_xml"
        good_dir.mkdir()
        (good_dir / "good.xml").write_text(GOOD_FACTION_XML, encoding="utf-8")
        rc3, out3, _ = run_cli(["--xml", str(good_dir), "--mods-config", str(mods_cfg)], dump_defs)
        check(
            "xml dir with only valid XML exits 0",
            rc3 == 0 and "No errors." in out3,
            f"rc={rc3} out={out3!r}",
        )

        # 4. _active_mods() reads <activeMods> only, ignoring <knownExpansions>
        orig_override = V.MODS_CONFIG_OVERRIDE
        try:
            V.MODS_CONFIG_OVERRIDE = mods_cfg
            active = V._active_mods()
        finally:
            V.MODS_CONFIG_OVERRIDE = orig_override
        check(
            "_active_mods reads activeMods only (not knownExpansions)",
            "ludeon.rimworld.ideology" in active and "sneaky.expansion.only" not in active,
            f"active={active!r}",
        )

        # 5. Active-mod lookup checks styles in D.styles (not shadowed by same-named MemeDef)
        spec_path = root / "collision_spec.json"
        spec_path.write_text(
            json.dumps({
                "religions": [{
                    "name": "StyleCollision",
                    "memes": ["Structure_TheistEmbodied", "HumanPrimacy"],
                    "styles": ["SharedName"],
                    "deities": 1,
                }]
            }),
            encoding="utf-8",
        )
        rc5, out5, _ = run_cli(["--spec", str(spec_path), "--mods-config", str(mods_cfg)], dump_defs)
        check(
            "style active-mod check uses D.styles even when a MemeDef shares defName",
            rc5 == 1 and "def/inactive-mod" in out5 and "mod.inactive.style" in out5,
            f"rc={rc5} out={out5!r}",
        )

    print(f"\n{'FAIL' if fails else 'PASS'}: {len(fails)} failure(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
