#!/usr/bin/env python3
"""Offline regressions for patch replay, genome scanning, preflight, and Harmony lint."""

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from lxml import etree

import costlist_resolve_check as costlist
import genome_scan
import lint_harmony_targets as harmony
from modcheck import patch_targets
from northstar_driver import biome_preflight


class OfflineReaderTests(unittest.TestCase):
    def test_patch_only_mod_reports_missing_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Patches").mkdir()
            (root / "Patches" / "Steel.xml").write_text(
                '<Patch><Operation Class="PatchOperationRemove">'
                '<xpath>/Defs/ThingDef[defName="Steel"]/missingChild</xpath>'
                '</Operation></Patch>', encoding="utf-8")
            results, _ = patch_targets.check_mod(root, mods=[], game_data=root / "Data", locate=False)
        self.assertEqual([row["status"] for row in results], ["FAIL"])

    def test_genome_scan_loads_declared_common_genes(self):
        with tempfile.TemporaryDirectory() as tmp:
            mod = Path(tmp) / "mod"
            defs = mod / "Common" / "Defs"
            defs.mkdir(parents=True)
            (defs / "Genes.xml").write_text(
                "<Defs><GeneDef><defName>CommonGene</defName></GeneDef></Defs>", encoding="utf-8")
            version = genome_scan.GAME_VERSION
            (mod / "LoadFolders.xml").write_text(
                f'<loadFolders><v{version}><li IfModActive="test.mod">Common</li>'
                f'</v{version}></loadFolders>', encoding="utf-8")
            out = Path(tmp) / "out"
            with patch.object(sys, "argv", ["genome_scan.py", "--out", str(out)]), \
                 patch.object(genome_scan, "active_package_ids", return_value=["test.mod"]), \
                 patch.object(genome_scan, "discover_mod_dirs", return_value={"test.mod": mod}):
                self.assertEqual(genome_scan.main(), 0)
            self.assertIn("CommonGene", json.loads((out / "genes.json").read_text(encoding="utf-8")))

    def test_xpath_union_removes_material_when_first_arm_is_empty(self):
        doc = etree.ElementTree(etree.XML("<Defs><ThingDef><defName>Material</defName></ThingDef></Defs>"))
        op = etree.XML("""<Operation Class="PatchOperationRemove">
           <xpath>/Defs/ThingDef[defName='Absent'] | /Defs/ThingDef[defName='Material']</xpath>
        </Operation>""")
        costlist.Sim(doc, set(), set()).apply(op, "fixture")
        self.assertEqual(doc.xpath("/Defs/ThingDef/defName/text()"), [])

    def test_frozen_manifest_must_cover_suite_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "manifest.json"
            manifest.write_text(json.dumps({"requirement_ids": ["R1"], "rows": ["check/a"]}), encoding="utf-8")
            ctx = biome_preflight.Ctx("Fixture", manifest_path=manifest)
            with patch.object(biome_preflight, "suite_rows", return_value=["check/a", "check/b"]):
                row = biome_preflight.o_manifest(ctx)
        self.assertEqual(row.status, biome_preflight.FAIL)
        self.assertIn("check/b", row.evidence)

    def test_qualified_harmony_target_cannot_resolve_unrelated_type(self):
        widget = {"ns": "Game", "name": "Widget", "methods": {"Tick": [0]}, "base": None}
        index = {"types": {"Game.Widget": widget}, "by_simple": {"Widget": ["Game.Widget"]},
                 "namespaces": {"Game"}}
        target, = harmony.scan_text('[HarmonyPatch(typeof(Donor.Widget), "Tick")] class Patch {}')
        verdict, _ = harmony.judge(index, target, {"Game", "Donor"})
        self.assertEqual(verdict, "UNRESOLVED")


if __name__ == "__main__":
    unittest.main()
