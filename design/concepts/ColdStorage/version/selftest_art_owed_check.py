#!/usr/bin/env python3
"""Regression checks for how the carbon art check matches tracked textures."""
import contextlib
import io
import unittest
from unittest.mock import patch

import art_owed_check


class CarbonTexturesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.textures = art_owed_check.our_textures()

    def carbon_exit(self, textures):
        with patch.object(art_owed_check, "our_textures", return_value=textures):
            with contextlib.redirect_stdout(io.StringIO()):
                return art_owed_check.main(["art_owed_check.py", "carbon"])

    def test_tracked_carbon_art_passes(self):
        self.assertEqual(self.carbon_exit(self.textures), 0)

    def test_charge_requires_exact_texture(self):
        charge = "Things/Item/Resource/RSW_CarboniteCharge"
        textures = (self.textures - {charge}) | {charge + "_south"}
        self.assertEqual(self.carbon_exit(textures), 1)

    def test_pack_inherits_single_texture_requirement(self):
        pack = "Things/Item/Resource/RSW_CarbonitePack/RSW_CarbonitePack_Meat"
        textures = (self.textures - {pack}) | {pack + "/one"}
        self.assertEqual(self.carbon_exit(textures), 1)


if __name__ == "__main__":
    unittest.main()
