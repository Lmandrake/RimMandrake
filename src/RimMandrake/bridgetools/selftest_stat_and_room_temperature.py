"""The room proof needs a measured temperature for each indoor room."""
import contextlib
import io
import unittest
from unittest.mock import patch

with contextlib.redirect_stdout(io.TextIOWrapper(io.BytesIO())):
    import prove_stat_and_room as proof


class RoomTemperature(unittest.TestCase):
    def test_missing_indoor_temperatures_fail_the_room_proof(self):
        names = [{"name": name} for name in proof.NEW]

        class Bridge:
            def connect(self):
                pass

            def list_tools(self):
                return names

            def call(self, tool, args):
                if tool == "jawa/list_pawns":
                    return {"pawns": [{"id": "Pawn1"}]}
                if tool == "jawa/spawn_pawn":
                    return {"pawns": [{"id": "Pawn2"}]}
                if tool == "jawa/pawn_stats":
                    if args["stats"] == "ComfortableTemperatureMin":
                        return {"success": False, "details": {"refused": [{"suggestions": ["ComfyTemperatureMin"]}]}}
                    return {"stats": [{"defName": name, "value": 20} for name in args["stats"].split(",")]}
                if tool == "jawa/pawn_get":
                    return {"equipment": [{"def": "Weapon"}]}
                if tool == "jawa/thing_stats":
                    if args["stats"] == "ArmourPenetrationSharp":
                        return {"success": False, "refused": [{"stat": args["stats"]}]}
                    return {"success": True, "things": [{"stats": [{"defBase": 1, "value": 1}]}]}
                if tool == "jawa/room_get":
                    return {"success": True, "rooms": [
                        {"id": i, "role": "Bedroom", "isOutdoors": False} for i in range(3)]}
                raise AssertionError(tool)

        with patch.object(proof.rc, "resolve_endpoint", return_value=("offline", 1, "token")), \
                patch.object(proof.rc, "RimBridge", return_value=Bridge()), \
                patch.object(proof, "expect_tools", return_value=set(proof.NEW)), \
                patch.object(proof, "fails", []), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(proof.main(["--rect", "1,1,9,9"]), 1, out.getvalue())
            self.assertIn("missing temperatures: [0, 1, 2]", out.getvalue())


if __name__ == "__main__":
    unittest.main()
