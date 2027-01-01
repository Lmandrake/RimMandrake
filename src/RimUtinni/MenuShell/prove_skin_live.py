#!/usr/bin/env python3
r"""prove_skin_live.py: the live proof of the interface skin on a running game, with pictures.

Run from this folder with the Windows Python of the machine, under the hold and the environment of one game
(game_instance.py env <Game>), with the Menu Shell in the mod list:

    python.exe prove_skin_live.py [--tag NAME] [--no-map] [--settings PACKAGE_ID ...]

It reads SkinReach.Proof, opens windows of the game (options, the mods page, the settings window of our mod and of
another mod, then on a quick test map the architect tab, the research tab, each main tab of another mod) and takes one screenshot of each into the game's Screenshots
folder as skin_<tag>_<name>.png. It prints one row for each check and exits 0 when every row passed, 1 when a row
failed, 3 when a row could not look. It changes no setting for good: the toggle row puts the player's setting back.
Danger guarded: a game update renames a field or the window call, and the mod loads clean while it paints nothing.
"""
import argparse
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.join("..", "..", "RimMandrake", "Utils"))

ROWS = []


def row(row_name, result, **ev):
    ROWS.append((row_name, result))
    print("%s %s  %s" % (result, row_name, json.dumps(ev, default=str)[:500]), flush=True)


def main():
    ap = argparse.ArgumentParser(description="Live proof of the interface skin, with pictures.")
    ap.add_argument("--tag", default="own", help="a word for the file names of the pictures")
    ap.add_argument("--no-map", action="store_true", help="stay at the main menu")
    ap.add_argument("--settings", nargs="*", default=["mandrake.rut.menushell", "void.charactereditor"],
                    help="package ids of mods whose settings window the proof opens for a picture")
    a = ap.parse_args()
    import rimbridge_client as rb
    host, port, token = rb.resolve_endpoint()
    s = rb.RimBridge(host=host, port=port, token=token, timeout=600.0)
    s.connect()

    def call(tool, **p):
        r = s.call(tool, p) or {}
        if isinstance(r, dict) and r.get("content"):
            try:
                r = json.loads(r["content"][0]["text"])
            except Exception:
                pass
        return r

    def proof(args):
        r = call("jawa/static_call", type="RimUtinni.MenuShell.SkinReach", method="Proof", args=args)
        text = str((r or {}).get("result") or "")
        return dict(re.findall(r"(\w+)=(\S+)", text)), text or str(r)[:200]

    def shot(name):
        time.sleep(1.5)
        r = call("jawa/take_screenshot", fileName="skin_%s_%s" % (a.tag, name))
        time.sleep(1.0)
        return bool(r.get("success", True)) if isinstance(r, dict) else False

    kv, text = proof("read")
    if not kv:
        row("proof_answers", "UNMEASURED", cause="SkinReach.Proof answered nothing: the Menu Shell's DLL is not loaded", answer=text)
    else:
        ok = kv.get("problem") == "none" and kv.get("source") != "NONE" and kv.get("skipped") == "0" and kv.get("now_skin") == kv.get("fields") != "0"
        row("home_read_and_every_field_holds_the_skin", "PASS" if ok else "FAIL", **kv)
        row("window_prefix_patched", "PASS" if kv.get("patched") == "1" and kv.get("patch_failures") == "0" and kv.get("frame") != "-" else "FAIL",
            patched=kv.get("patched"), frame=kv.get("frame"))
    shot("menu")
    before = int(kv.get("windows_drawn", "0")) if kv else 0
    for name, wtype in (("options", "RimWorld.Dialog_Options"), ("modspage", "RimWorld.Page_ModsConfig")):
        w = call("rimworld/open_window_by_type", windowType=wtype)
        shot(name)
        call("rimworld/close_window", windowType=wtype)
        if not (isinstance(w, dict) and w.get("success")):
            row("open_" + name, "UNMEASURED", cause=str(w)[:200])
    # The settings window of each mod named with --settings: our own, and a window that another mod draws.
    for mod in a.settings:
        w = call("rimworld/open_mod_settings", modId=mod)
        shot("settings_" + re.sub(r"\W+", "_", mod))
        call("jawa/window_list_close", action="close", closeAll=True)
        if not (isinstance(w, dict) and w.get("success")):
            row("open_settings_" + mod, "UNMEASURED", cause=str(w)[:200])
    kv2, text2 = proof("read")
    if kv2:
        drawn = int(kv2.get("windows_drawn", "0")) - before
        row("the_prefix_drew_the_ground_of_open_windows", "PASS" if drawn > 0 else "FAIL", windows_drawn_since_start_of_run=drawn)
        # Danger guarded: a face drawn with a picture coordinate over 1 shows its edge pixels as streaks over each
        # window (seen 2026-12-31). The reach draws whole tiles, so no coordinate may pass 1.
        tiles, top = int(kv2.get("face_tiles", "0")), float(kv2.get("face_coord_max", "9"))
        row("the_face_is_drawn_as_tiles_inside_the_picture", "PASS" if tiles >= 1 and top <= 1.0005 else "FAIL", face_tiles=tiles, face_coord_max=top)
    if not a.no_map:
        g = call("rimworld/start_debug_game_ready", readiness="visual", timeoutMs=300000)
        if not (isinstance(g, dict) and g.get("success")):
            row("quick_test_map", "UNMEASURED", cause=str(g)[:300])
        else:
            call("rimworld/pause_game", pause=True)
            shot("map")
            cols = call("rimworld/list_colonists")
            people = (cols.get("colonists") or cols.get("pawns") or []) if isinstance(cols, dict) else []
            if people:
                call("rimworld/select_pawn", pawnId=str(people[0].get("pawnId") or people[0].get("id") or ""), pawnName=str(people[0].get("name") or ""))
                shot("inspect")
            tabs = call("rimworld/list_main_tabs")
            tl = (tabs.get("tabs") or tabs.get("mainTabs") or []) if isinstance(tabs, dict) else []
            print("main tabs: " + ", ".join(str(t.get("defName") or t.get("id")) for t in tl), flush=True)
            for t in tl:
                d = str(t.get("defName") or "")
                if d in ("Architect", "Research", "Work", "Assign", "History") or not str(t.get("modPackageId") or t.get("packageId") or "ludeon").startswith("ludeon"):
                    r = call("rimworld/open_main_tab", mainTabId=str(t.get("id") or d))
                    shot("tab_" + (d or "x"))
                    call("rimworld/close_main_tab")
                    if not (isinstance(r, dict) and r.get("success")):
                        row("open_tab_" + d, "UNMEASURED", cause=str(r)[:200])
    kv4, text4 = proof("read")
    if kv4 and not a.no_map:
        # Danger guarded: the frame's band drawn over the content of a window that lays out to its edge (the inspect
        # pane, the architect tab, a pawn table; seen 2026-12-31). Such a window gets the thin line; the options get the frame.
        framed, lined = int(kv4.get("framed", "0")), int(kv4.get("lined", "0"))
        row("windows_with_room_get_the_frame_and_tight_windows_get_the_line", "PASS" if framed > 0 and lined > 0 else "FAIL", framed=framed, lined=lined)
    kv3, text3 = proof("toggle")
    if kv3:
        ok = kv3.get("off_own") == kv3.get("fields") and kv3.get("off_active") == "False" and kv3.get("on_skin") == kv3.get("fields") and kv3.get("on_active") == "True"
        row("the_switch_gives_the_games_own_values_back_and_sets_the_skin_again", "PASS" if ok else "FAIL",
            off_own=kv3.get("off_own"), on_skin=kv3.get("on_skin"), fields=kv3.get("fields"))
    failed = [n for n, r in ROWS if r == "FAIL"]
    blind = [n for n, r in ROWS if r not in ("PASS", "FAIL")]
    print("%d rows: %d passed%s%s" % (len(ROWS), len(ROWS) - len(failed) - len(blind),
                                      "; FAILED: " + ", ".join(failed) if failed else "", "; UNMEASURED: " + ", ".join(blind) if blind else ""))
    return 1 if failed else 3 if blind or not ROWS else 0


if __name__ == "__main__":
    sys.exit(main())
