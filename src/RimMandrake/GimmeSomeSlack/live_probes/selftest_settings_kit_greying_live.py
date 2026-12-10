#!/usr/bin/env python3
"""Offline check of the instrument settings_kit_greying_live.py (SETTINGS_KIT_BUILD_GREY_SWITCHES_AT_LAST A2): the probe
runs against a fake bridge that models a Mod Settings window with a master checkbox and a dependent checkbox per case.

  honest      a greyed dependent ignores clicks and keeps its value          -> PASS, exit 0, values restored
  planted     the dependent still toggles with its master off                -> inert FAIL
  planted     the master coming back on resets the dependent                 -> kept FAIL
  planted     no click lands (the bridge's click does nothing)               -> UNMEASURED, exit 2 (never a mod FAIL)
  planted     the dependent is not drawn in the window                       -> UNMEASURED, exit 2

Exit 0 when every case reads as stated, 1 otherwise.
    python3 src/RimMandrake/GimmeSomeSlack/live_probes/selftest_settings_kit_greying_live.py"""
import contextlib
import io
import json
import os
import sys
import tempfile
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import settings_kit_greying_live as P  # noqa: E402
import gss_reset_all_live as G  # noqa: E402


class Fake:
    def __init__(self, fault, screenshot):
        self.fault, self.mod, self.frame = fault, None, 0
        self.screenshot = screenshot
        self.vals = {}
        for c in P.CASES:
            self.vals[(c["settings"], c["master"][0])] = "True"
            self.vals[(c["settings"], c["dependent"][0])] = "False"      # a user value, so the restore is seen
        self.before = dict(self.vals)

    def case(self):
        return next(c for c in P.CASES if c["mod"] == self.mod)

    def call(self, tool, **kw):
        self.frame += 1
        if tool == "jawa/mod_settings_field":
            k = (kw["typeName"], kw["field"])
            if k not in self.vals:
                return {"success": False}
            if kw["action"] == "set":
                c = next((c for c in P.CASES if c["settings"] == k[0]), None)
                if self.fault == "not_kept" and c and k[1] == c["master"][0] and kw["value"] == "True":
                    self.vals[(k[0], c["dependent"][0])] = "False"
                self.vals[k] = kw["value"]
            return {"success": True, "value": self.vals[k]}
        if tool == "rimworld/open_mod_settings":
            self.mod = kw["modId"]
            return {"success": True, "dialog": {"windowId": 3, "windowType": "Verse.Dialog_ModSettings"}}
        if tool == "jawa/window_list_close":
            if kw.get("typeName") == "Dialog_ModSettings":
                self.mod = None
            return {"success": True}
        if tool == "rimworld/get_ui_layout":
            if not self.mod:
                return {"surfaces": []}
            c = self.case()
            els = [{"label": c["master"][1], "kind": "checkbox", "targetId": "m@%d" % self.frame}]
            if self.fault != "not_drawn":
                els.append({"label": c["dependent"][1], "kind": "checkbox", "targetId": "d@%d" % self.frame})
            els.append({"kind": "scroll_view", "targetId": "sv", "scroll": {"atBottom": True}})
            return {"surfaces": [{"type": "Verse.Dialog_ModSettings", "elements": els}]}
        if tool == "rimworld/click_ui_target":
            if self.fault == "dead":
                return {"success": True}
            c = self.case()
            s = c["settings"]
            which = c["master"][0] if kw["targetId"].startswith("m@") else c["dependent"][0]
            master_on = self.vals[(s, c["master"][0])] == "True"
            if which == c["master"][0] or master_on or self.fault == "not_inert":
                self.vals[(s, which)] = "False" if self.vals[(s, which)] == "True" else "True"
            return {"success": True}
        if tool == "rimworld/take_screenshot":
            return {"success": True, "path": self.screenshot}
        return {"success": True}


def run(fault):
    with tempfile.TemporaryDirectory(prefix="skit_a2_selftest_") as temp:
        root = Path(temp)
        screenshot = root / "bridge.png"
        screenshot_bytes = b"bridge screenshot fixture"
        screenshot.write_bytes(screenshot_bytes)
        f = Fake(fault, str(screenshot) if fault is None else None)
        G.connect = lambda: f.call
        P.G.connect = G.connect
        P.time.sleep = lambda s: None
        out = root / "report" / "A2.json"
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            sys.argv = ["x", str(out)]
            rc = P.main()
        with out.open() as h:
            rep = json.load(h)
        captures = [out.parent / ("%s_%s.png" % (case["name"], tag))
                    for case in P.CASES for tag in ("off", "tooltip")]
        captured = all(path.is_file() and path.read_bytes() == screenshot_bytes for path in captures)
        return rc, rep, f.vals == f.before, captured, buf.getvalue()


def main():
    bad = []

    def expect(fault, rc_want, test):
        rc, rep, restored, captured, text = run(fault)
        ok = rc == rc_want and test(rep) and restored and (fault is not None or captured)
        print("%-9s rc=%d verdict=%s restored=%s captures=%s %s" % (fault or "honest", rc, rep.get("verdict"), restored, captured, "ok" if ok else "WRONG"))
        if not ok:
            bad.append(fault or "honest")
            print(text[-1500:])
    cases = lambda r: r.get("cases") or {}  # noqa: E731
    expect(None, 0, lambda r: all(v.get(c) == "PASS" for v in cases(r).values() for c in ("live", "inert", "kept"))
           and len(cases(r)) == len(P.CASES))
    expect("not_inert", 1, lambda r: all(v.get("inert") == "FAIL" for v in cases(r).values()))
    expect("not_kept", 1, lambda r: all(v.get("kept") == "FAIL" for v in cases(r).values()))
    expect("dead", 2, lambda r: r.get("verdict") == "UNMEASURED" and all("live" not in v for v in cases(r).values()))
    expect("not_drawn", 2, lambda r: r.get("verdict") == "UNMEASURED" and len(r["unmeasured"]) == len(P.CASES))
    print("PASS" if not bad else "FAIL: %s" % ", ".join(bad))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
