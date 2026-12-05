#!/usr/bin/env python3
"""selftest_chat_review.py — the phone/chat art-question images: names sort and carry the plain subject, the scale
image is drawn at true scale with the human, and the facings strip shows every facing and folder variant."""
import sys
import tempfile
from io import BytesIO
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chat_review as C  # noqa: E402

FAILS = []


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def png(w, h, rgba=(200, 120, 40, 255)):
    from PIL import Image
    b = BytesIO()
    Image.new("RGBA", (w, h), rgba).save(b, "PNG")
    return b.getvalue()


def job_family_from_store():
    """A job whose render left the artpipe render folder (records filed under an old artpipe root) is still shown:
    job_family takes each missing facing from the art store, through the ledger's artpipe variant event of that job.
    A facing on disk wins over the store; a job with neither still refuses by name."""
    import os
    store = {"aaa1": png(64, 64, (1, 2, 3, 255)), "bbb2": png(64, 64, (4, 5, 6, 255)), "old0": png(8, 8)}
    evs = [{"type": "variant", "kind": "artpipe", "job": "fx_eyes_v1_east", "sha": "old0"},
           {"type": "variant", "kind": "artpipe", "job": "fx_eyes_v1_east", "sha": "aaa1"},    # the later render wins
           {"type": "variant", "kind": "artpipe", "job": "fx_eyes_v1_south", "sha": "bbb2"},
           {"type": "variant", "kind": "artpipe", "job": "fx_eyes_v1_north", "sha": "gone"},   # not in the store
           {"type": "variant", "kind": "artpipe", "job": "fx_eyes_v10_east", "sha": "bbb2"}]   # another family
    saved = (C.L.read_events, C.L.store_has, C.L.store_get, os.environ.get("ARTPIPE_STATE_DIR"))
    C.L.read_events = lambda: list(evs)
    C.L.store_has = lambda s: s in store
    C.L.store_get = lambda s: store[s]
    try:
        with tempfile.TemporaryDirectory() as td:
            os.environ["ARTPIPE_STATE_DIR"] = td
            (Path(td) / "_artsrc" / "fx_eyes_v1_south").mkdir(parents=True)
            disk = png(32, 32, (9, 9, 9, 255))
            (Path(td) / "_artsrc" / "fx_eyes_v1_south" / "fx_eyes_v1_south.png").write_bytes(disk)
            try:
                fam, faces = C.job_family("fx_eyes_v1_east")
            except SystemExit as e:
                fam, faces = None, {}
                print(f"     job_family refused: {e}")
            check(fam == "fx_eyes_v1" and faces.get("east") == store["aaa1"],
                  "job_family: a facing missing from _artsrc comes from the art store (the job's latest render)")
            check(faces.get("south") == disk, "job_family: a facing on disk wins over the store")
            check("north" not in faces, "job_family: a render the store lacks is left out, not invented")
            try:
                C.job_family("fx_none_v1_east")
                check(False, "job_family: a job with no render anywhere still refuses")
            except SystemExit:
                check(True, "job_family: a job with no render anywhere still refuses")
    finally:
        C.L.read_events, C.L.store_has, C.L.store_get = saved[:3]
        if saved[3] is None:
            os.environ.pop("ARTPIPE_STATE_DIR", None)
        else:
            os.environ["ARTPIPE_STATE_DIR"] = saved[3]


def def_render_sets_from_store():
    defname = "RM_Fixture"
    tex = "Things/Fixture"
    candidate = png(64, 64)
    missing = {"kind": "artpipe", "faces": {"south": "gone"}}
    available = {"kind": "artpipe", "faces": {"east": "present"}}
    resolver = Mock()
    resolver._def.return_value = {"label": "fixture beast"}
    resolver.size.return_value = {"status": "measured"}
    subject = {"art": {"resources": [{"role": "body", "res": tex}]}}
    with (
        patch.object(C, "_job_or_none", return_value=None),
        patch.object(C.AS, "subject_row", return_value=subject),
        patch.object(C.AS, "build_row", return_value={"cols": [missing, available]}) as row,
        patch.object(C, "installed", return_value=("", {})),
        patch.object(C.L, "store_has", side_effect=lambda sha: sha == "present"),
        patch.object(C.L, "store_get", return_value=candidate),
    ):
        qs = C.questions([defname], resolver, None, {}, {})
        check([q["cand"] for q in qs] == [{"east": candidate}],
              "defName: a missing render set does not block a usable set")
        row.return_value = {"cols": [missing]}
        try:
            C.questions([defname], resolver, None, {}, {})
        except SystemExit as exc:
            check(defname in str(exc) and tex in str(exc),
                  "defName: refusal for unavailable renders names the def and texPath")
        else:
            check(False, "defName: all render sets unavailable produces a refusal")


def main():
    from PIL import Image
    check(C.slug("Black insect chitin") == "black_insect_chitin", "slug: plain subject, lower snake")
    check(C._wrap("a " * 100, 20) and all(len(x) <= 20 for x in C._wrap("a " * 100, 20)), "_wrap keeps lines short")
    size = {"status": "measured", "source": "fixture", "kind": "animal", "drawSize": [2.0, 2.0], "cells": 2.0}
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        q = {"def": "RM_Fixture", "label": "fixture beast", "tex": "Things/Fixture", "size": size,
             "cand": {"south": png(256, 256), "east": png(256, 256)}, "candLabel": "candidate — render fx_v1",
             "inst": ("installed now — Fixture Mod", {"east": png(128, 128, (90, 90, 90, 255))})}
        with patch.object(C, "ruled_scene", wraps=C.ruled_scene) as scene:
            C.scale_image(q, td / "s.png")
        check([call.args[2] for call in scene.call_args_list] == [128, 128],
              "scale image: candidate and installed panels use the same 128 px per cell")
        im = Image.open(td / "s.png")
        check(im.width >= 900 and im.height > 2 * 128, f"scale image holds candidate and installed panels ({im.size})")
        sc = C.ruled_scene(C._img(png(256, 256)), size, 128, "t")
        check(sc.width > 128 * 3, "ruled scene: human | subject at 128 px/cell plus the ruler margin")
        C.facings_image([("cand", q["cand"]), ("inst", {"AA_x_a": png(64, 64), "AA_x_b": png(64, 64)})], "t", td / "f.png")
        f = Image.open(td / "f.png")
        check(f.width >= 4 * C.TILE,
              "facings strip: south, east and both folder variants each get a column")
    check(C._main_face({"north": 1, "east": 1}, size) == "east", "an animal's main face is its side view")
    job_family_from_store()
    def_render_sets_from_store()
    check(C._main_face({"north": 1, "south": 1}, {"kind": "thing"}) == "south", "a thing's main face is south")
    print(f"{'FAIL' if FAILS else 'PASS'} selftest_chat_review ({len(FAILS)} failed)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
