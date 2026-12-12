"""Offline regression checks for the production guards and proof fixture boundaries."""
from pathlib import Path
import unittest

SOURCE = Path(__file__).resolve().parent / "Source"


def source(name):
    return (SOURCE / (name + ".cs")).read_text()


class Repairs(unittest.TestCase):
    def test_ownership_event_has_a_zero_amount(self):
        code = source("RM_EconomyCapture")
        self.assertIn('Event("resource_owner",__instance.ThingID,0,', code)
        self.assertRegex(code, r'amount\s*==\s*0[^;]+kind\s*!=\s*"resource_owner"')

    def test_fire_proof_excludes_existing_blazes_and_stampers(self):
        code = source("RM_FireStamp")
        proof = code.split("public static string ProofStamp", 1)[1]
        self.assertEqual(2, proof.count("ConvergePass(sendMessage: false, fixture: made)"))
        self.assertIn("StampPass(fixture: made)", proof)
        self.assertIn("fixture == null || fixture.Contains(fires[i])", code)
        self.assertEqual(2, code.count("fixture == null || fixture.Contains(p)"))

    def test_master_off_releases_marked_thorn_routes(self):
        code = source("RM_FormGraphics").split('RegisterPawn("leaning-scrub-marked-thorns",', 1)[1]
        self.assertRegex(code, r'p\s*=>\s*RM_LeaningScrubSettings\.modEnabled\s*&&')

    def test_camp_settings_describe_the_remaining_camp(self):
        tooltip = source("RM_LeaningScrubMod").split("New Leaning Scrub maps have living camps", 1)[1].split(");", 1)[0]
        self.assertNotIn("vaporator farmers", tooltip)
        self.assertIn("scavenger clan", tooltip)

    def test_native_search_filters_zero_credit_in_both_job_types(self):
        code = source("RM_MaterialFuel")
        for native, prefix in (("FindBestFuel", "FindBestFuelPrefix"), ("FindAllFuel", "FindAllFuelPrefix")):
            with self.subTest(native=native):
                self.assertRegex(code, rf'"{native}"[^\n]+nameof\({prefix}\)')
        self.assertEqual(2, code.count("filter.Allows(t) && RM_CompMaterialFuel.Value(t) > 0"))

    def test_rub_requires_station_before_coat_is_taken(self):
        code = source("RM_SweetlineScratching").split("public static void Rub", 1)[1].split("public static string Proof", 1)[0]
        self.assertRegex(code.split("RM_CoatKernel.Rub", 1)[0],
                         r'tree\.TryGetComp<RM_CompSweetlineStation>\(\)[\s\S]*?if\s*\(station == null\)\s*return;')

    def test_smothered_stand_disarms_contact_and_route(self):
        forms = source("RM_VenomvineForms")
        armed = next(line for line in forms.splitlines() if "public bool Armed" in line)
        self.assertIn("TryGetComp<RM_CompSmotherable>()?.Smothered != true", armed)
        self.assertIn("thorns.Armed &&", forms)
        self.assertIn("thorn.Armed &&", source("RM_FormGraphics"))

    def test_four_form_proof_keeps_existing_plant(self):
        proof = source("RM_VenomvineFourForms").split("public static class RM_FourFormsProof", 1)[1]
        self.assertIn("c.GetPlant(map) != null", proof.split("private static Plant Stand", 1)[0])
        self.assertNotRegex(proof, r'GetPlant\(map\)\?\.Destroy\(')


if __name__ == "__main__":
    unittest.main()
