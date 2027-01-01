#!/usr/bin/env python3
"""selftest_menushell.py -- shell_files_static is green on the shipped mod and red on each planted break
(run against a temp copy of the mod, so the chain reads the copy's own files)."""
import importlib.util
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.abspath(os.path.join(HERE, "..", "..", "RimMandrake", "Utils"))
for p in (UTILS, os.path.join(UTILS, "modcheck")):
    if p not in sys.path:
        sys.path.insert(0, p)
import runner                                                  # noqa: E402
from modcheck import Suite                                     # noqa: E402
from northstar_driver.session import FastSession               # noqa: E402
from northstar_driver.transport import MockGame, MockTransport  # noqa: E402

FAILS = []
ORBIT = os.path.join("Textures", "RimUtinni", "MenuShell", "BG_AshkarrOrbit.png")


def check(name, cond, detail=""):
    print("%s  %s %s" % ("ok  " if cond else "FAIL", name, ("" if cond else detail)))
    if not cond:
        FAILS.append(name)


def run(mod_dir):
    spec = importlib.util.spec_from_file_location("ms_v_%d" % id(mod_dir), os.path.join(mod_dir, "validation.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    suite = Suite("MSStatic")
    for name in ("shell_files_static", "shell_orbit_static", "shell_theme_static"):
        suite.chain(name)([f for n, f in m.suite.chains if n == name][0])
    with FastSession(transport=MockTransport(MockGame()), strict=False) as s:
        res = runner.run_suite(suite, s, anchor=None, mod=None)
    return [c["verdict"] for ch in res["chains"] for c in ch["components"]]


def planted(edit):
    tmp = tempfile.mkdtemp()
    dst = os.path.join(tmp, "MenuShell")
    shutil.copytree(HERE, dst, ignore=shutil.ignore_patterns("__pycache__", "_artsrc"))
    try:
        edit(dst)
    except (AssertionError, OSError) as e:      # the fault could not be planted: the shipped mod lacks its target
        shutil.rmtree(tmp, ignore_errors=True)
        return ["NOT PLANTED: %s" % e]
    try:
        return run(dst)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def sub(rel, old, new):
    def go(d):
        p = os.path.join(d, rel)
        s = open(p, encoding="utf-8").read()
        assert old in s, old
        open(p, "w", encoding="utf-8").write(s.replace(old, new, 1))
    return go


def _paint_pixel(rel, xy, rgba):
    def go(d):
        from PIL import Image
        p = os.path.join(d, rel)
        im = Image.open(p).convert("RGBA")
        im.putpixel(xy, rgba)
        im.save(p)
    return go


def _corrupt_byte(rel):
    def go(d):
        p = os.path.join(d, rel)
        data = open(p, "rb").read()
        open(p, "wb").write(data + b"\x00")
    return go


def _test_sync_repairs_meta():
    tmp = tempfile.mkdtemp()
    dst = os.path.join(tmp, "MenuShell")
    shutil.copytree(HERE, dst, ignore=shutil.ignore_patterns("__pycache__", "_artsrc"))
    try:
        sub("RimThemes/Utinni Shell/meta.xml",
            "<Widgets.WindowBGBorderColor>(150,160,175)",
            "<Widgets.WindowBGBorderColor>(151,160,175)")(dst)
        before = run(dst)
        spec = importlib.util.spec_from_file_location("sh_sync_%d" % id(dst), os.path.join(dst, "skin_home.py"))
        sh = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sh)
        changed = sh.sync(dst)
        after = run(dst)
        return before, changed, after
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    shipped = run(HERE)
    check("shipped: every component PASS", shipped == ["PASS", "PASS", "PASS"], shipped)
    bg = "Defs/BackgroundImageDefs.xml"
    for name, edit, want in (
            ("an unguarded background def reddens the defs component",
             sub(bg, '<VBE.BackgroundImageDef MayRequire="vanillaexpanded.backgrounds">', "<VBE.BackgroundImageDef>"),
             ["FAIL", "PASS", "PASS"]),
            ("path != iconPath reddens it",
             sub(bg, "<iconPath>RimUtinni/MenuShell/BG_PantheonSlide</iconPath>", "<iconPath>X/Y</iconPath>"),
             ["FAIL", "PASS", "PASS"]),
            ("a missing texture reddens it",
             lambda d: os.remove(os.path.join(d, "Textures", "RimUtinni", "MenuShell", "BG_God_Ohm.png")),
             ["FAIL", "PASS", "PASS"]),
            ("a missing webm for an animated def reddens it",
             lambda d: os.remove(os.path.join(d, "Videos", "UI", "Backgrounds", "utinni_menu_1.webm")),
             ["FAIL", "PASS", "PASS"]),
            ("no ASH'KARR orbit background reddens the orbit component",
             sub(bg, "<defName>RUT_BG_AshkarrOrbit</defName>", "<defName>RUT_BG_Gone</defName>"),
             ["PASS", "FAIL", "PASS"]),
            ("an orbit texture under 2048x1280 reddens it",
             lambda d: __import__("PIL.Image", fromlist=["Image"]).open(os.path.join(d, ORBIT)).resize((1586, 992)).save(
                 os.path.join(d, ORBIT)),
             ["PASS", "FAIL", "PASS"]),
            ("a colour out of range reddens the theme component",
             sub("RimThemes/Utinni Shell/meta.xml", "(18,21,26,255)", "(18,21,26,999)"), ["PASS", "PASS", "FAIL"]),
            ("a RimThemes colour that differs from the home reddens the theme component",
             sub("RimThemes/Utinni Shell/meta.xml", "<Widgets.WindowBGBorderColor>(150,160,175)", "<Widgets.WindowBGBorderColor>(151,160,175)"),
             ["PASS", "PASS", "FAIL"]),
            ("a RimThemes button picture that differs from the home reddens it",
             _corrupt_byte("RimThemes/Utinni Shell/Textures/Widgets.ButtonBGAtlas.png"), ["PASS", "PASS", "FAIL"]),
            ("a <game> line that asks for a colour the home does not name reddens it",
             sub("Textures/Skin/skin.xml", "<colour>plateChosen</colour>", "<colour>plateGone</colour>"), ["PASS", "PASS", "FAIL"]),
            ("a home picture that is missing reddens it",
             lambda d: os.remove(os.path.join(d, "Textures", "UI", "RUT_Skin", "WindowFrame.png")), ["PASS", "PASS", "FAIL"]),
            ("a face that does not reach under the frame's band reddens it",
             sub("Textures/Skin/skin.xml", "<windowFaceInset>8</windowFaceInset>", "<windowFaceInset>12</windowFaceInset>"),
             ["PASS", "PASS", "FAIL"]),
            ("a frame that covers the 18 px Window.Margin content corner reddens it",
             _paint_pixel("Textures/UI/RUT_Skin/WindowFrame.png", (18, 18), (30, 35, 33, 255)),
             ["PASS", "PASS", "FAIL"]),
            ("a home that is not XML reddens it",
             sub("Textures/Skin/skin.xml", "</Skin>", "</Skinn>"), ["PASS", "PASS", "FAIL"])):
        got = planted(edit)
        check(name, got == want, got)
    before, changed, after = _test_sync_repairs_meta()
    check("skin_home.sync repairs a drifted RimThemes colour",
          before == ["PASS", "PASS", "FAIL"] and changed == 1 and after == ["PASS", "PASS", "PASS"],
          (before, changed, after))
    _test_prove_skin_live()
    print("%s: %d failure(s)" % ("FAIL" if FAILS else "OK", len(FAILS)))
    return 1 if FAILS else 0


def _run_prove_skin_live(**faults):
    """Run prove_skin_live.main() against a mock RimBridge simulating SkinReach + RimWorld windows."""
    import types
    spec = importlib.util.spec_from_file_location("prove_skin_live_test", os.path.join(HERE, "prove_skin_live.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    margins = {
        "RimWorld.Dialog_Options": 18.0,
        "RimWorld.Page_ModsConfig": 18.0,
        "Architect": 0.0,
        "Work": 6.0,
        "Assign": 6.0,
        "Research": 0.0,
        "History": 18.0,
    }
    state = {
        "drawn": 0, "framed": 0, "lined": 0, "open_margin": None,
        "after_settings": False, "read_err_fired": False,
        "on_map": False, "map_err_fired": False,
    }
    frame_min_margin = faults.get("frame_min_margin", 18.0)
    invert_margin = faults.get("invert_margin", False)
    map_fail = faults.get("map_fail", False)
    toggle_result = faults.get("toggle_result")
    kv2_result = faults.get("kv2_result")
    map_read_result = faults.get("map_read_result")

    def proof_text(toggle=False):
        s = (
            "source=MenuShell problem=none name=Helm active=True fields=15 skipped=0 "
            "frame=128x128 face=256x256 patched=1 patch_failures=0 "
            "windows_drawn=%d framed=%d lined=%d now_skin=15 now_own=0 face_tiles=6 face_coord_max=1"
            % (state["drawn"], state["framed"], state["lined"])
        )
        if toggle:
            s += " off_own=15 off_active=False on_skin=15 on_active=True"
        return s

    class FakeRimBridge:
        def __init__(self, **kw):
            pass

        def connect(self):
            pass

        def call(self, tool, params):
            if tool == "jawa/static_call":
                args = params.get("args")
                if args == "toggle":
                    if toggle_result is not None:
                        return {"result": toggle_result}
                    return {"result": proof_text(toggle=True)}
                if state["after_settings"] and not state["read_err_fired"] and kv2_result is not None:
                    state["read_err_fired"] = True
                    return {"result": kv2_result}
                if state["on_map"] and not state["map_err_fired"] and map_read_result is not None:
                    state["map_err_fired"] = True
                    return {"result": map_read_result}
                return {"result": proof_text(toggle=False)}
            if tool == "rimworld/open_window_by_type":
                state["open_margin"] = margins.get(params.get("windowType"), 18.0)
                return {"success": True}
            if tool == "rimworld/close_window":
                state["open_margin"] = None
                return {"success": True}
            if tool == "rimworld/open_mod_settings":
                state["open_margin"] = 18.0
                return {"success": True}
            if tool == "jawa/window_list_close":
                state["open_margin"] = None
                state["after_settings"] = True
                return {"success": True}
            if tool == "jawa/take_screenshot":
                m = state["open_margin"]
                if m is not None:
                    is_framed = (m < frame_min_margin) if invert_margin else (m >= frame_min_margin)
                    state["drawn"] += 10
                    if is_framed:
                        state["framed"] += 10
                    else:
                        state["lined"] += 10
                return {"success": True}
            if tool == "rimworld/start_debug_game_ready":
                if map_fail:
                    return {"success": False, "error": "timeout"}
                state["on_map"] = True
                return {"success": True}
            if tool == "rimworld/pause_game":
                return {"success": True}
            if tool == "rimworld/list_colonists":
                return {"colonists": [{"pawnId": "1", "name": "Dath"}]}
            if tool == "rimworld/select_pawn":
                state["open_margin"] = 0.0
                return {"success": True}
            if tool == "rimworld/list_main_tabs":
                return {"tabs": [
                    {"id": d, "defName": d, "modPackageId": "ludeon.rimworld"}
                    for d in ("Architect", "Work", "Assign", "Research", "History")
                ]}
            if tool == "rimworld/open_main_tab":
                state["open_margin"] = margins.get(params.get("mainTabId"), 18.0)
                return {"success": True}
            if tool == "rimworld/close_main_tab":
                state["open_margin"] = None
                return {"success": True}
            return {"success": True}

    fake_rb = types.ModuleType("rimbridge_client")
    fake_rb.resolve_endpoint = lambda: ("127.0.0.1", 0, "tok")
    fake_rb.RimBridge = FakeRimBridge
    old_rb = sys.modules.get("rimbridge_client")
    old_argv = sys.argv
    old_sleep = mod.time.sleep
    sys.modules["rimbridge_client"] = fake_rb
    sys.argv = ["prove_skin_live.py"]
    mod.time.sleep = lambda _s: None
    try:
        mod.ROWS[:] = []
        rc = mod.main()
        return rc, dict(mod.ROWS)
    finally:
        mod.time.sleep = old_sleep
        sys.argv = old_argv
        if old_rb is None:
            sys.modules.pop("rimbridge_client", None)
        else:
            sys.modules["rimbridge_client"] = old_rb


def _test_prove_skin_live():
    rc, rows = _run_prove_skin_live()
    check("prove_skin_live passes on healthy SkinReach",
          rc == 0 and rows.get("windows_with_room_get_the_frame_and_tight_windows_get_the_line") == "PASS"
          and rows.get("the_switch_gives_the_games_own_values_back_and_sets_the_skin_again") == "PASS",
          (rc, rows))
    rc, rows = _run_prove_skin_live(invert_margin=True)
    check("prove_skin_live catches inverted margin predicate",
          rc == 1 and rows.get("windows_with_room_get_the_frame_and_tight_windows_get_the_line") == "FAIL",
          (rc, rows))
    rc, rows = _run_prove_skin_live(frame_min_margin=1.0)
    check("prove_skin_live catches too-low frameMinMargin framing 6px pawn tables",
          rc == 1 and rows.get("windows_with_room_get_the_frame_and_tight_windows_get_the_line") == "FAIL",
          (rc, rows))
    rc, rows = _run_prove_skin_live(map_fail=True)
    check("prove_skin_live exits UNMEASURED (3), not FAIL (1), when quick_test_map fails",
          rc == 3 and rows.get("quick_test_map") == "UNMEASURED"
          and rows.get("windows_with_room_get_the_frame_and_tight_windows_get_the_line") != "FAIL",
          (rc, rows))
    rc, rows = _run_prove_skin_live(toggle_result="ERROR NullReferenceException: boom")
    check("prove_skin_live fails when Proof('toggle') returns ERROR",
          rc == 1 and rows.get("the_switch_gives_the_games_own_values_back_and_sets_the_skin_again") == "FAIL",
          (rc, rows))
    rc, rows = _run_prove_skin_live(toggle_result="")
    check("prove_skin_live marks UNMEASURED when Proof('toggle') answers nothing",
          rc == 3 and rows.get("the_switch_gives_the_games_own_values_back_and_sets_the_skin_again") == "UNMEASURED",
          (rc, rows))
    rc, rows = _run_prove_skin_live(kv2_result="ERROR InvalidOperationException: bad")
    check("prove_skin_live fails when post-dialog Proof('read') returns ERROR",
          rc == 1 and rows.get("the_prefix_drew_the_ground_of_open_windows") == "FAIL",
          (rc, rows))
    rc, rows = _run_prove_skin_live(map_read_result="ERROR InvalidOperationException: map")
    check("prove_skin_live fails when a map-window Proof('read') returns ERROR",
          rc == 1 and rows.get("windows_with_room_get_the_frame_and_tight_windows_get_the_line") == "FAIL",
          (rc, rows))


if __name__ == "__main__":
    sys.exit(main())
