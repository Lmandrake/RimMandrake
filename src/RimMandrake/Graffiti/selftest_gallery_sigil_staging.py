"""The gallery must paint tier-A sigils through a colony believer, or refuse the look.

A spawn_batch success alone does not prove a sigil: makerIdeo is null and the icon
is absent. The simulated bridge preserves that distinction and checks the ordinary
mark variants and dirt controls at the same time. No live state is read or written.
"""
import contextlib
import io
import sys
import types
import unittest
from unittest.mock import patch

import stage_gallery_look as gallery


SIGILS = ("RM_Graffiti_IdeoSigil", "RM_Graffiti_IdeoSigil_DripFrame", "RM_Graffiti_IdeoSigil_StencilBox")
COUNTS = {"RM_Graffiti_WarningGlyph": 3, **dict.fromkeys(SIGILS, 1)}


class Bridge:
    def __init__(self, mode="ok"):
        self.mode = mode
        self.things = []
        self.calls = []
        self.next_id = 10

    def add(self, name, x, z, maker=None, ideo=None):
        self.things.append({"defName": name, "id": name + str(self.next_id), "x": x, "z": z,
                            "values": {"maker": maker, "makerIdeo": ideo}})
        self.next_id += 1

    def call(self, tool, **kw):
        self.calls.append((tool, kw))
        if tool == "jawa/map_info":
            return {"sizeX": 250, "sizeZ": 250}
        if tool == "jawa/list_pawns":
            return {"pawns": []}
        if tool == "jawa/spawn_batch":
            ops = kw["ops"].split(";")
            failed = 0
            if self.mode == "missing_adjacent_dirt" and ops[0] == "Filth_Dirt:107,20":
                ops = ops[1:]
                failed = 1
            if self.mode == "failed_front_filth" and ops[0] == "Filth_Dirt:106,19":
                return {"success": False}
            for op in ops:
                if not op:
                    continue
                name, xz = op.split(":")
                x, z = map(int, xz.split(","))
                self.add(name, x, z)
            return {"success": True, "failed": failed}
        if tool == "jawa/static_call" and kw["method"] == "GallerySigils":
            if self.mode == "no_maker":
                return {"success": True, "result": "REFUSED no colony believer"}
            for op in kw["args"].split(";"):
                name, xz = op.split(":")
                x, z = map(int, xz.split(","))
                self.add(name, x, z, "Human900", None if self.mode == "lost_ideo" else "Colony faith")
            return {"success": True, "result": "SIGILS made 3 | maker Human900 | ideo Colony faith"}
        if tool == "jawa/list_things":
            return {"success": True, "things": self.things}
        if tool == "jawa/thing_read":
            return {"success": True, "rows": [t for t in self.things if t["defName"] in SIGILS]}
        return {"success": True}


def run(mode="ok"):
    bridge, out = Bridge(mode), io.StringIO()
    validation = types.SimpleNamespace(MARK_DEFS=list(COUNTS))
    reviewmap = types.SimpleNamespace(LiveBridge=lambda: bridge)
    with patch.dict(sys.modules, {"validation": validation, "reviewmap": reviewmap}), \
            patch.object(gallery, "texture_counts", return_value=COUNTS), contextlib.redirect_stdout(out):
        code = gallery.main()
    return code, out.getvalue(), bridge


class GallerySigilStaging(unittest.TestCase):
    def test_colony_believer_paints_every_sigil(self):
        code, out, bridge = run()
        self.assertEqual(code, 0, out)
        sigils = [t for t in bridge.things if t["defName"] in SIGILS]
        self.assertEqual(len(sigils), 3)
        self.assertTrue(all(t["values"]["maker"] == "Human900" and
                            t["values"]["makerIdeo"] == "Colony faith" for t in sigils), sigils)

    def test_no_colony_believer_refuses_the_look(self):
        code, out, _ = run("no_maker")
        self.assertEqual(code, 1, out)
        self.assertIn("REFUSED", out)

    def test_readback_with_missing_ideo_refuses_the_look(self):
        code, out, _ = run("lost_ideo")
        self.assertEqual(code, 1, out)
        self.assertIn("REFUSED", out)

    def test_failed_filth_placement_refuses_the_look(self):
        for mode in ("missing_adjacent_dirt", "failed_front_filth"):
            with self.subTest(mode=mode):
                code, out, _ = run(mode)
                self.assertEqual(code, 1, out)
                self.assertIn("REFUSED", out)

    def test_other_variants_dirt_and_page_layout_stay(self):
        code, out, bridge = run()
        self.assertEqual(code, 0, out)
        ids = [int(t["id"].split("Glyph")[-1]) for t in bridge.things
               if t["defName"] == "RM_Graffiti_WarningGlyph"]
        self.assertEqual({i % 3 for i in ids}, {0, 1, 2})
        dirt = [(t["x"], t["z"]) for t in bridge.things if t["defName"] == "Filth_Dirt"]
        self.assertCountEqual(dirt, [(106, 19), (107, 20), (111, 20), (115, 20),
                                     (119, 20), (123, 20), (127, 20)])
        self.assertIn("pages [[104, 18, 41, 4]]", out)


if __name__ == "__main__":
    unittest.main()
