"""SETTINGS_KIT_BUILD_GREY_SWITCHES_AT_LAST A2 (L1): the settings kit's master greying, driven through the real Mod Settings
windows of Gimme Some Slack and Pyrelands. For each case (a declared master and one dependent checkbox it greys):

  live    with the master ON, a click on the dependent's checkbox flips its value (the click route works, so a "no change"
          below is the kit's doing, never a dead click);
  inert   with the master OFF, a click on the dependent's checkbox leaves its value as it was;
  kept    the dependent's value set before the master went off is the value it holds when the master is back ON;
  shaded  a capture of the window with the master OFF, and one with the pointer on the dependent (the kit's tooltip names
          the master), for a judge's look: the shade is a drawn box, which no layout field reports.

Each case's master and dependent are written back to their pre-test values. Captures: <out dir>/<case>_{off,tooltip}.png.

python.exe (Windows Python: the bridge is on Windows loopback), bridge held, GSS and Pyrelands deployed; any game state.
argv: optional out JSON path (captures beside it). Exit 0 = live, inert and kept PASS on every case and the restore held;
1 = a FAIL; 2 = UNMEASURED (a mod not loaded, a control not found, the live click did nothing)."""
import json
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gss_reset_all_live as G  # noqa: E402  (connect, elements)

CASES = [
    {"name": "gss_messy_cords", "mod": "RimMandrake.GimmeSomeSlack.GimmeSomeSlackMod",
     "settings": "RimMandrake.GimmeSomeSlack.GimmeSomeSlackSettings",
     "master": ("enabled", "Messy cords (master switch)"),
     "dependent": ("hideHookupWires", "Hide vanilla's thin machine hookup wires (power overlay lines always stay)")},
    {"name": "pyrelands_mod_enabled", "mod": "RimMandrake.Pyrelands.RM_PyrelandsMod",
     "settings": "RimMandrake.Pyrelands.RM_PyrelandsSettings",
     "master": ("pyrelandsEnabled", "Mod enabled"),
     "dependent": ("scorchFruitEnabled", "Fire seeds scorch-fruit")},
]


class Unmeasured(Exception):
    pass


def is_true(v):
    return str(v).lower() == "true"


def main():
    out_path = sys.argv[1] if len(sys.argv) > 1 else None
    out_dir = os.path.dirname(os.path.abspath(out_path)) if out_path else None
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    report = {"started": time.strftime("%Y-%m-%dT%H:%M:%S"), "cases": {}, "unmeasured": [], "errors": []}

    def save():
        if out_path:
            with open(out_path, "w", encoding="utf-8") as h:
                json.dump(report, h, indent=1, default=str)

    call = G.connect()

    def get(cls, f):
        r = call("jawa/mod_settings_field", typeName=cls, action="get", field=f)
        if not r.get("success"):
            raise Unmeasured("%s.%s not readable: %s" % (cls, f, json.dumps(r)[:200]))
        return r.get("value")

    def set_field(cls, f, v):
        r = call("jawa/mod_settings_field", typeName=cls, action="set", field=f, value=str(v))
        if not r.get("success"):
            raise Unmeasured("%s.%s not writable: %s" % (cls, f, json.dumps(r)[:200]))

    def find(label, kind="checkbox"):
        """-> the settings window's control labelled `label`, scrolling down until it is drawn (fresh target id)."""
        for _ in range(24):
            els = [e for _s, e in G.elements(call, G.settings_surface)]
            hit = next((e for e in els if (e.get("label") or "").strip() == label and e.get("kind") == kind), None)
            if hit:
                return hit
            sc = [e for e in els if e.get("kind") == "scroll_view"]
            if not sc or (sc[0].get("scroll") or {}).get("atBottom"):
                return None
            call("rimworld/scroll_ui_target", targetId=sc[0]["targetId"], deltaY=300, timeoutMs=15000)
            time.sleep(0.3)
        return None

    def click(label):
        hit = find(label)
        if not hit:
            raise Unmeasured("no checkbox %r in the settings window" % label)
        call("rimworld/click_ui_target", targetId=hit["targetId"])
        time.sleep(0.6)
        return hit

    def shot(case, tag, target):
        if not out_dir:
            return None
        s = call("rimworld/take_screenshot", fileName="skit_a2_%s_%s_%d" % (case, tag, time.time_ns() // 1000000),
                 clipTargetId=target, clipPadding=0, suppressMessage=True)
        p = s.get("path") or s.get("filePath")
        if p and os.path.exists(p):
            dst = os.path.join(out_dir, "%s_%s.png" % (case, tag))
            shutil.copy(p, dst)
            return dst
        return None

    for case in CASES:
        name, cls = case["name"], case["settings"]
        (mf, ml), (df, dl) = case["master"], case["dependent"]
        row = report["cases"][name] = {"master": ml, "dependent": dl}
        orig = None
        try:
            orig = (get(cls, mf), get(cls, df))
            if orig[0] is None or orig[1] is None:
                raise Unmeasured("%s: settings not loaded" % name)
            call("jawa/window_list_close", action="close", typeName="Dialog_ModSettings", closeAll=True, doCloseSound=False)
            opened = call("rimworld/open_mod_settings", modId=case["mod"], replaceExisting=True)
            target = "window:%s:%s" % (opened["dialog"]["windowId"], opened["dialog"]["windowType"])
            time.sleep(1.0)
            # live: master on, the click flips the dependent
            set_field(cls, mf, "True")
            set_field(cls, df, "False")
            time.sleep(0.6)
            click(dl)
            row["live_after_click"] = get(cls, df)
            if not is_true(row["live_after_click"]):
                raise Unmeasured("%s: with the master on, a click on %r changed nothing (the click route is dead)" % (name, dl))
            row["live"] = "PASS"
            # inert: master off, the click changes nothing; the value is kept
            set_field(cls, df, "True")
            set_field(cls, mf, "False")
            time.sleep(0.8)
            row["capture_off"] = shot(name, "off", target)
            hit = click(dl)
            row["inert_after_click"] = get(cls, df)
            row["inert"] = "PASS" if is_true(row["inert_after_click"]) else "FAIL"
            try:
                hit = find(dl) or hit
                call("rimworld/set_hover_target", targetId=hit["targetId"], durationMs=6000, settleMs=1200)
                row["capture_tooltip"] = shot(name, "tooltip", target)
                call("rimworld/clear_hover_target")
            except Exception as e:  # noqa: BLE001 - a capture is evidence for the judge, never a verdict
                row["capture_tooltip"] = "COULD NOT LOOK: %s" % e
            # kept: master back on, the dependent holds the value it had before the master went off
            set_field(cls, mf, "True")
            time.sleep(0.6)
            row["kept_value"] = get(cls, df)
            row["kept"] = "PASS" if is_true(row["kept_value"]) else "FAIL"
        except Unmeasured as e:
            report["unmeasured"].append(str(e))
        except Exception as e:  # noqa: BLE001 - a crash of the probe is UNMEASURED, never a mod verdict
            report["unmeasured"].append("%s: %s: %s" % (name, type(e).__name__, e))
        finally:
            try:
                call("rimworld/clear_hover_target")
            except Exception:  # noqa: BLE001
                pass
            try:
                if orig and orig[0] is not None:
                    set_field(cls, mf, orig[0])
                    set_field(cls, df, orig[1])
                    row["restored"] = (get(cls, mf), get(cls, df)) == orig
                call("jawa/window_list_close", action="close", typeName="Dialog_ModSettings", closeAll=True, doCloseSound=False)
            except Exception as e:  # noqa: BLE001
                report["errors"].append("%s restore: %s: %s" % (name, type(e).__name__, e))
                row["restored"] = False
        save()
        print("%s: live %s | inert %s | kept %s | restored %s | captures %s, %s" % (
            name, row.get("live"), row.get("inert"), row.get("kept"), row.get("restored"),
            row.get("capture_off"), row.get("capture_tooltip")))
    rows = report["cases"].values()
    verdicts = [r.get(c) for r in rows for c in ("live", "inert", "kept")]
    if any(v == "FAIL" for v in verdicts) or any(r.get("restored") is False for r in rows):
        verdict, rc = "FAIL", 1
    elif report["unmeasured"] or len(rows) != len(CASES) or not all(v == "PASS" for v in verdicts):
        verdict, rc = "UNMEASURED", 2
    else:
        verdict, rc = "PASS", 0
    report["verdict"] = verdict
    save()
    print("%s A2 master greying (GSS, Pyrelands) | unmeasured: %s" % (verdict, "; ".join(report["unmeasured"]) or "none"))
    return rc


if __name__ == "__main__":
    sys.exit(main())
