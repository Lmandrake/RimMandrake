"""Check sequence replay against a fixture with a failed first removal."""
import unittest
import xml.etree.ElementTree as ET

from junk_spawn_census import apply_op


class PatchSequenceTests(unittest.TestCase):
    def test_failed_first_removal_stops_sequence(self):
        self.check_sequence("", False, True)

    def test_always_first_removal_allows_sequence_to_continue(self):
        self.check_sequence("<success>Always</success>", True, False)

    def check_sequence(self, success, expected_result, remains):
        steps = {"Fixture": ET.fromstring(
            "<GenStepDef><genStep><groups><li><things><AncientTank>1</AncientTank>"
            "</things></li></groups></genStep></GenStepDef>"
        )}
        root = '/Defs/GenStepDef[defName="Fixture"]/genStep/groups/li/things/'
        sequence = ET.fromstring(f"""
          <Operation Class="PatchOperationSequence"><operations>
            <li Class="PatchOperationRemove">{success}<xpath>{root}Missing</xpath></li>
            <li Class="PatchOperationRemove"><xpath>{root}AncientTank</xpath></li>
          </operations></Operation>""")
        report = []
        result = apply_op(sequence, steps, report, "fixture")
        self.assertEqual(steps["Fixture"].find(".//AncientTank") is not None, remains)
        self.assertEqual(result, expected_result)


if __name__ == "__main__":
    unittest.main()
