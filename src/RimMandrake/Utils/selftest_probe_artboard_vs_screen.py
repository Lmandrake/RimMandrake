#!/usr/bin/env python3
"""Selftest for probe_artboard_vs_screen.py: verifies normal match/mismatch verdicts and proves
four planted faults cannot pass as exit 0: (1) game-frame cut missing the blast flash, (2) a
target='frame' capture that fails to move the camera onto the capture rect, (3) a capture
that fails to restore the user's camera position or rootSize, and (4) partial multi-site runs
where some sites are refused or show no flash while another matches."""
import os
import sys
import tempfile
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import probe_artboard_vs_screen as P  # noqa: E402

FAILS = []


def ok(cond, what):
    if not cond:
        FAILS.append(what)
        print("FAIL: " + what)


def make_patch_image(Image, w, h, *, white_frac=0.0, grey_frac=0.0):
    """Build an RGB image with soil background (90, 70, 50), optional near-white flash pixels
    (250, 250, 250) and flat light-grey pixels (210, 210, 210)."""
    import numpy as np
    arr = np.empty((h, w, 3), dtype=np.uint8)
    arr[:, :] = (90, 70, 50)
    total = w * h
    n_white = int(round(total * white_frac))
    n_grey = int(round(total * grey_frac))
    flat = arr.reshape(-1, 3)
    if n_white > 0:
        flat[:n_white] = (250, 250, 250)
    if n_grey > 0:
        flat[n_white:n_white + n_grey] = (210, 210, 210)
    return Image.fromarray(arr, mode="RGB")


def run_probe_with_stub(tmp, *, target="frame", n=1, screen_white=0.35, screen_grey=0.0,
                        cap_white=0.35, cap_grey=0.0, ignore_rect_move=False,
                        leave_camera_moved=False, leave_root_changed=False,
                        refuse_sites=(), no_cap_flash_sites=()):
    from PIL import Image
    state = {"cam_x": 0, "cam_z": 0, "root": 18.0, "blast_site": None, "site_idx": -1}
    shots_dir = os.path.join(tmp, "shots")
    os.makedirs(shots_dir, exist_ok=True)

    class FakeBridge:
        def __init__(self, host, port, token):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def call(self, tool, params=None):
            p = params or {}
            if tool == "jawa/set_plants":
                return {"planted": 9}
            if tool == "rimworld/jump_camera_to_cell":
                state["cam_x"], state["cam_z"] = int(p["x"]), int(p["z"])
                return {"success": True}
            if tool == "rimworld/spawn_thing":
                state["site_idx"] += 1
                state["blast_site"] = (int(p["x"]), int(p["z"]))
                return {"thingId": "Thing_101"}
            if tool == "rimworld/get_camera_state":
                return {
                    "mapPosition": {"x": state["cam_x"], "z": state["cam_z"]},
                    "rootSize": state["root"],
                }
            if tool == "jawa/take_screenshot":
                fp = os.path.join(shots_dir, p["fileName"] + ".png")
                W, H = 720, 720
                ppc = H / (2.0 * state["root"])
                im = make_patch_image(Image, W, H, white_frac=0.0, grey_frac=0.0)
                if state["blast_site"] == (state["cam_x"], state["cam_z"]):
                    bw = max(1, round(9 * ppc))
                    patch = make_patch_image(Image, bw, bw, white_frac=screen_white, grey_frac=screen_grey)
                    im.paste(patch, (round(W / 2.0 - bw / 2.0), round(H / 2.0 - bw / 2.0)))
                im.save(fp)
                return {"filePath": fp}
            if tool == "jawa/artboard_capture":
                if state["site_idx"] in refuse_sites:
                    return {"success": False, "error": "refused"}
                rx, rz, rw, rh = int(p["x"]), int(p["z"]), int(p["w"]), int(p["h"])
                cx_rect, cz_rect = rx + rw // 2, rz + rh // 2
                if ignore_rect_move:
                    sees_blast = state["blast_site"] == (state["cam_x"], state["cam_z"])
                else:
                    sees_blast = state["blast_site"] == (cx_rect, cz_rect)
                if leave_camera_moved:
                    state["cam_x"], state["cam_z"] = cx_rect, cz_rect
                if leave_root_changed:
                    state["root"] = 8.4375
                cw_use = 0.0 if state["site_idx"] in no_cap_flash_sites else cap_white
                img = make_patch_image(
                    Image, 96, 96,
                    white_frac=cw_use if sees_blast else 0.0,
                    grey_frac=cap_grey if sees_blast else 0.0,
                )
                os.makedirs(os.path.dirname(p["path"]), exist_ok=True)
                img.save(p["path"])
                return {"success": True, "path": p["path"], "target": p.get("target")}
            return {"success": True}

    fake_mod = types.ModuleType("rimbridge_client")
    fake_mod.RimBridge = FakeBridge
    fake_mod.resolve_endpoint = lambda: ("127.0.0.1", 0, "tok")
    orig_mod = sys.modules.get("rimbridge_client")
    orig_sleep = P.time.sleep
    sys.modules["rimbridge_client"] = fake_mod
    P.time.sleep = lambda _s: None
    try:
        out_prefix = os.path.join(tmp, "out", "shot")
        return P.main(["--out", out_prefix, "--x", "30", "--z", "140", "--n", str(n), "--target", target])
    finally:
        P.time.sleep = orig_sleep
        if orig_mod is None:
            sys.modules.pop("rimbridge_client", None)
        else:
            sys.modules["rimbridge_client"] = orig_mod


def main():
    with tempfile.TemporaryDirectory(prefix="selftest_probe_artboard_") as tmp:
        rc = run_probe_with_stub(os.path.join(tmp, "ok_frame"), target="frame",
                                 screen_white=0.35, screen_grey=0.0, cap_white=0.35, cap_grey=0.0)
        ok(rc == 0, "good target=frame must exit 0 (got %d)" % rc)

        rc = run_probe_with_stub(os.path.join(tmp, "bad_tex"), target="texture",
                                 screen_white=0.35, screen_grey=0.0, cap_white=0.35, cap_grey=0.108)
        ok(rc == 1, "faulty target=texture must exit 1 (got %d)" % rc)

        rc = run_probe_with_stub(os.path.join(tmp, "no_screen_flash"), target="frame",
                                 screen_white=0.0, screen_grey=0.0, cap_white=0.35, cap_grey=0.0)
        ok(rc == 2, "missing flash in game frame (sw < WHITE_MIN) must exit 2, not MATCH (got %d)" % rc)

        rc = run_probe_with_stub(os.path.join(tmp, "no_cam_move"), target="frame",
                                 screen_white=0.35, screen_grey=0.0, cap_white=0.35, cap_grey=0.0,
                                 ignore_rect_move=True)
        ok(rc != 0, "broken target=frame that never moves camera onto rect must not exit 0 (got %d)" % rc)

        rc = run_probe_with_stub(os.path.join(tmp, "no_cam_restore_pos"), target="frame",
                                 screen_white=0.35, screen_grey=0.0, cap_white=0.35, cap_grey=0.0,
                                 leave_camera_moved=True)
        ok(rc == 1, "broken target=frame that leaves camera moved must exit 1 (got %d)" % rc)

        rc = run_probe_with_stub(os.path.join(tmp, "no_cam_restore_root"), target="frame",
                                 screen_white=0.35, screen_grey=0.0, cap_white=0.35, cap_grey=0.0,
                                 leave_root_changed=True)
        ok(rc == 1, "broken target=frame that leaves rootSize changed must exit 1 (got %d)" % rc)

        rc = run_probe_with_stub(os.path.join(tmp, "three_all_ok"), target="frame", n=3,
                                 screen_white=0.35, screen_grey=0.0, cap_white=0.35, cap_grey=0.0)
        ok(rc == 0, "all 3 matching sites must exit 0 (got %d)" % rc)

        rc = run_probe_with_stub(os.path.join(tmp, "partial_refused"), target="frame", n=3,
                                 screen_white=0.35, screen_grey=0.0, cap_white=0.35, cap_grey=0.0,
                                 refuse_sites=(1, 2))
        ok(rc == 2, "2 of 3 sites refused must exit 2 (COULD NOT LOOK), not MATCH (got %d)" % rc)

        rc = run_probe_with_stub(os.path.join(tmp, "partial_no_flash"), target="frame", n=3,
                                 screen_white=0.35, screen_grey=0.0, cap_white=0.35, cap_grey=0.0,
                                 no_cap_flash_sites=(1,))
        ok(rc == 2, "1 of 3 sites missing capture flash must exit 2 (COULD NOT LOOK), not MATCH (got %d)" % rc)

        rc = run_probe_with_stub(os.path.join(tmp, "partial_with_mismatch"), target="texture", n=3,
                                 screen_white=0.35, screen_grey=0.0, cap_white=0.35, cap_grey=0.108,
                                 refuse_sites=(1,))
        ok(rc == 1, "observed fault with another site refused must still exit 1 (got %d)" % rc)

    if FAILS:
        print("FAILED: %d check(s)" % len(FAILS))
        return 1
    print("PASS: all 10 probe_artboard_vs_screen checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
