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
PATCHES = 31       # the patch classes of Source/Skin*.cs (27) and Source/Bench/BenchHost.cs (4)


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

    def missing_proof(row_name, text):
        if text.startswith("ERROR"):
            row(row_name, "FAIL", answer=text)
        else:
            row(row_name, "UNMEASURED", cause="SkinReach.Proof answered nothing", answer=text)

    def counters(k):
        return int(k.get("framed", "0")), int(k.get("lined", "0"))

    def record_delta(bucket, label, p0, t0, p1, t1):
        if p0 and p1:
            f0, l0 = counters(p0)
            f1, l1 = counters(p1)
            bucket[label] = (f1 - f0, l1 - l0)
        else:
            err = next((t for k, t in ((p0, t0), (p1, t1)) if not k and t.startswith("ERROR")), t0 if not p0 else t1)
            delta_errors.append((label, err))

    kv, text = proof("read")
    if not kv:
        if text.startswith("ERROR"):
            row("proof_answers", "FAIL", answer=text)
        else:
            row("proof_answers", "UNMEASURED", cause="SkinReach.Proof answered nothing: the Menu Shell's DLL is not loaded", answer=text)
    else:
        ok = kv.get("problem") == "none" and kv.get("source") != "NONE" and kv.get("skipped") == "0" and kv.get("now_skin") == kv.get("fields") != "0"
        row("home_read_and_every_field_holds_the_skin", "PASS" if ok else "FAIL", **kv)
        row("every_window_patch_is_on", "PASS" if int(kv.get("patched", "0")) >= PATCHES and kv.get("patch_failures") == "0" and kv.get("frame") != "-" else "FAIL",
            patched=kv.get("patched"), wanted=PATCHES, frame=kv.get("frame"))
        row("every_glow_picture_is_mixed", "PASS" if int(kv.get("mixed", "0")) > 0 and kv.get("unmixed") == "0" else "FAIL",
            mixed=kv.get("mixed"), unmixed=kv.get("unmixed"), glow=kv.get("glow"))
    shot("menu")
    before = int(kv.get("windows_drawn", "0")) if kv else 0
    roomy_deltas = {}
    tight_deltas = {}
    delta_errors = []
    for name, wtype in (("options", "RimWorld.Dialog_Options"), ("modspage", "RimWorld.Page_ModsConfig")):
        p0, t0 = proof("read") if name == "options" else (None, "")
        w = call("rimworld/open_window_by_type", windowType=wtype)
        shot(name)
        p1, t1 = proof("click") if name == "options" else (None, "")      # the window is open: its housing is in the list
        call("rimworld/close_window", windowType=wtype)
        if not (isinstance(w, dict) and w.get("success")):
            row("open_" + name, "UNMEASURED", cause=str(w)[:200])
        elif name == "options":
            record_delta(roomy_deltas, name, p0, t0, p1, t1)
    # The settings window of each mod named with --settings: our own, and a window that another mod draws.
    for mod in a.settings:
        w = call("rimworld/open_mod_settings", modId=mod)
        shot("settings_" + re.sub(r"\W+", "_", mod))
        for o in call("jawa/window_list_close", action="list").get("windows") or []:    # a mod may open a window of its own class
            kind = str(o.get("type") or o.get("typeName") or "").split(".")[-1]
            if kind and "Immediate" not in kind and "MainTab" not in kind and "EditWindow" not in kind:
                call("jawa/window_list_close", action="close", typeName=kind, closeAll=True)
        if not (isinstance(w, dict) and w.get("success")):
            row("open_settings_" + mod, "UNMEASURED", cause=str(w)[:200])
    kv2, text2 = proof("read")
    if kv2:
        drawn = int(kv2.get("windows_drawn", "0")) - before
        row("the_prefix_drew_the_ground_of_open_windows", "PASS" if drawn > 0 else "FAIL", windows_drawn_since_start_of_run=drawn)
        # Danger guarded: a face drawn with a picture coordinate over 1 shows its edge pixels as streaks over each
        # window (seen 2026-12-31). 0 means that no face was drawn.
        top = float(kv2.get("face_coord_max", "9"))
        # Danger guarded: RimWorld 1.7 draws scrollbars and text fields as grey boxes and never reads a GUI style, so a
        # style that "holds" the skin shows nothing (seen 2026-12-31). These count bars and fields that were drawn.
        if kv2.get("engine") == "waylith":
            bars, fields = int(kv2.get("bars", "0")), int(kv2.get("text_fields", "0"))
            row("scrollbars_and_text_fields_are_drawn", "PASS" if bars > 0 and fields > 0 else "FAIL", bars=bars, text_fields=fields)
        # Danger guarded: the housing outside a window is a layer of the engine's window list; a layer that stays in that list
        # takes the clicks meant for what lies under it. "cleared" counts the layers that the click step took out.
        if kv2.get("engine") == "waylith":
            row("housings_are_drawn_and_take_no_click", "PASS" if int(kv2.get("housings", "0")) > 0 and kv2.get("layered") == "True"
                and int(kv2.get("cleared", "0")) > 0 else "FAIL", housings=kv2.get("housings"), layered=kv2.get("layered"), cleared=kv2.get("cleared"))
        row("the_face_is_drawn_inside_the_picture", "PASS" if 0 < top <= 1.0005 else "FAIL", face_coord_max=top)
    else:
        missing_proof("the_prefix_drew_the_ground_of_open_windows", text2)
        missing_proof("the_face_is_drawn_inside_the_picture", text2)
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
                p0, t0 = proof("read")
                sel = call("rimworld/select_pawn", pawnId=str(people[0].get("pawnId") or people[0].get("id") or ""), pawnName=str(people[0].get("name") or ""))
                shot("inspect")
                p1, t1 = proof("read")
                if not isinstance(sel, dict) or sel.get("success", True):
                    record_delta(tight_deltas, "inspect", p0, t0, p1, t1)
            tabs = call("rimworld/list_main_tabs")
            tl = (tabs.get("tabs") or tabs.get("mainTabs") or []) if isinstance(tabs, dict) else []
            print("main tabs: " + ", ".join(str(t.get("defName") or t.get("id")) for t in tl), flush=True)
            tight_tabs = ("Architect", "Work", "Assign")
            for t in tl:
                d = str(t.get("defName") or "")
                if d in ("Architect", "Research", "Work", "Assign", "History") or not str(t.get("modPackageId") or t.get("packageId") or "ludeon").startswith("ludeon"):
                    measure = d in tight_tabs
                    p0, t0 = proof("read") if measure else (None, "")
                    r = call("rimworld/open_main_tab", mainTabId=str(t.get("id") or d))
                    shot("tab_" + (d or "x"))
                    p1, t1 = proof("read") if measure else (None, "")
                    call("rimworld/close_main_tab")
                    if not (isinstance(r, dict) and r.get("success")):
                        row("open_tab_" + d, "UNMEASURED", cause=str(r)[:200])
                    elif measure:
                        record_delta(tight_deltas, d, p0, t0, p1, t1)
            # Danger guarded: the frame's band drawn over the content of a window that lays out to its edge (the inspect
            # pane, the architect tab, a pawn table; seen 2026-12-31). Such a window gets the thin line; the options get the frame.
            if delta_errors:
                err_text = next((txt for _, txt in delta_errors if txt.startswith("ERROR")), delta_errors[0][1])
                missing_proof("windows_with_room_get_the_frame_and_tight_windows_get_the_line", err_text)
            elif not roomy_deltas or not tight_deltas:
                row("windows_with_room_get_the_frame_and_tight_windows_get_the_line", "UNMEASURED",
                    cause="need both a roomy window and a tight-margin window measured", roomy=roomy_deltas, tight=tight_deltas)
            else:
                roomy_ok = all(df > 0 and dl == 0 for df, dl in roomy_deltas.values())
                tight_ok = all(dl > 0 and df == 0 for df, dl in tight_deltas.values())
                row("windows_with_room_get_the_frame_and_tight_windows_get_the_line",
                    "PASS" if roomy_ok and tight_ok else "FAIL", roomy=roomy_deltas, tight=tight_deltas)
    kv3, text3 = proof("toggle")
    if kv3:
        ok = kv3.get("off_own") == kv3.get("fields") and kv3.get("off_active") == "False" and kv3.get("on_skin") == kv3.get("fields") and kv3.get("on_active") == "True"
        row("the_switch_gives_the_games_own_values_back_and_sets_the_skin_again", "PASS" if ok else "FAIL",
            off_own=kv3.get("off_own"), on_skin=kv3.get("on_skin"), fields=kv3.get("fields"))
    else:
        missing_proof("the_switch_gives_the_games_own_values_back_and_sets_the_skin_again", text3)
    failed = [n for n, r in ROWS if r == "FAIL"]
    blind = [n for n, r in ROWS if r not in ("PASS", "FAIL")]
    print("%d rows: %d passed%s%s" % (len(ROWS), len(ROWS) - len(failed) - len(blind),
                                      "; FAILED: " + ", ".join(failed) if failed else "", "; UNMEASURED: " + ", ".join(blind) if blind else ""))
    return 1 if failed else 3 if blind or not ROWS else 0


if __name__ == "__main__":
    sys.exit(main())
