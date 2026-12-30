"""Exercise the working-dead validation chain from a surface map."""
import unittest
from contextlib import nullcontext
from pathlib import Path
from runpy import run_path

validation = run_path(str(Path(__file__).resolve().parents[1] / "LanternDeeps/validation.py"))


class Quicktest:
    def __init__(self, enter=True, placement=True):
        self.deep = False
        self.enter = enter
        self.placement = placement
        self.calls = []

    def component(self, *args, **kwargs):
        return nullcontext()

    def _guard(self):
        return True

    def set_setting(self, *args):
        pass

    def bridge_call(self, verb, **kwargs):
        if verb == "jawa/get_defs":
            return {"success": True, "foundCount": 1}
        method = kwargs["method"]
        self.calls.append(method)
        if method == "EnterDeep":
            self.deep = self.enter
            return {"result": "entered Collapse" if self.deep else "could not enter"}
        if method == "LeaveDeep":
            assert self.deep
            self.deep = False
            return {}
        assert self.deep, f"{method} ran on the surface"
        return {"result": {
            "ProofPlace": "sites=1 corpses=1 chassis=1 minds=1" if self.placement else "sites=0 corpses=0 minds=0",
            "ProofAnimate": "standing=1 facingLight=0 slumped=0",
        }[method]}


class WorkingDeadChainTests(unittest.TestCase):
    def run_chain(self, site):
        validation["working_dead"](site)

    def test_placement_and_animation_run_in_deep(self):
        site = Quicktest()
        self.run_chain(site)
        self.assertEqual(site.calls, ["EnterDeep", "ProofPlace", "ProofAnimate", "LeaveDeep"])
        self.assertFalse(site.deep)

    def test_refused_entry_skips_proofs(self):
        site = Quicktest(enter=False)
        self.run_chain(site)
        self.assertEqual(site.calls, ["EnterDeep"])
        self.assertTrue(site.upstream_failed)

    def test_failed_proof_still_leaves_deep(self):
        site = Quicktest(placement=False)
        with self.assertRaises(validation["ExpectationFailed"]):
            self.run_chain(site)
        self.assertEqual(site.calls, ["EnterDeep", "ProofPlace", "LeaveDeep"])
        self.assertFalse(site.deep)


if __name__ == "__main__":
    unittest.main()
