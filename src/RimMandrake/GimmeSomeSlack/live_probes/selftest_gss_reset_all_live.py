#!/usr/bin/env python3
"""Offline check of the instrument gss_reset_all_live.py (SETTINGS_KIT_BUILD_GREY_SWITCHES_AT_LAST A3): the probe runs
against a fake bridge that models the GSS Mod Settings window (two tabs, each with "Reset all to defaults"), the kit's
confirmation question ("Confirm" / "Go back") and both settings classes, seeded from the real C# initialisers.

  honest   the fake behaves as the kit promises                     -> PASS, exit 0, the settings restored
  planted  the button writes before it asks                         -> asks FAIL
  planted  "Go back" runs the reset anyway                          -> cancel FAIL
  planted  Confirm resets the Cables class only (Overhead skipped)  -> confirm FAIL
  planted  a slider clamps one float back on draw                   -> still PASS, that field named unmovable
  planted  the Overhead lines tab click does nothing               -> UNMEASURED, exit 2
  planted  the Reset-all click does nothing                         -> UNMEASURED, exit 2 (never a mod FAIL)

Exit 0 when every case reads as stated, 1 otherwise.
    python3 src/RimMandrake/GimmeSomeSlack/live_probes/selftest_gss_reset_all_live.py"""
import io
import contextlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gss_reset_all_live as G  # noqa: E402


class Fake:
    def __init__(self, fault=None):
        self.fault = fault
        en = G.enums()
        self.ship, self.types = {}, {}
        for key, (typename, path) in G.CLASSES.items():
            for n, (typ, v) in G.shipped(path, typename.rsplit(".", 1)[1], en).items():
                self.ship[(typename, n)] = v if v is not None else "0"
                self.types[(typename, n)] = typ
        self.vals = {k: ("1.5" if self.types[k] in ("float", "int") else v) if k[1] == "slack" else v
                     for k, v in self.ship.items()}          # one user change before the test, so the restore is seen
        self.tab, self.box, self.open, self.frame = "Cables", False, False, 0

    def draw(self):
        k = (G.CLASSES["cables"][0], "slack")
        if self.fault == "clamp" and float(self.vals[k]) < 1.0:      # a slider whose range starts at the shipped value
            self.vals[k] = self.ship[k]

    def reset(self, classes):
        for k in self.vals:
            if k[0] in classes:
                self.vals[k] = self.ship[k]

    def call(self, tool, **kw):
        self.frame += 1
        if tool == "jawa/mod_settings_fields":
            names = [n for n in kw["fields"].split(",") if n]
            return {"success": True, "values": {n: self.vals.get((kw["typeName"], n)) for n in names}}
        if tool == "jawa/mod_settings_field":
            k = (kw["typeName"], kw["field"])
            if k not in self.vals:
                return {"success": False}
            self.vals[k] = kw["value"]
            self.draw()
            return {"success": True}
        if tool == "jawa/window_list_close":
            if kw.get("action") == "list":
                return {"windows": [{"type": "Verse.Dialog_MessageBox",
                                     "text": G.ASK_TEXT + " setting to its shipped default? ..."}] if self.box else []}
            if kw.get("typeName") == "Dialog_MessageBox":
                self.box = False
            if kw.get("typeName") == "Dialog_ModSettings":
                self.open = False
            return {"success": True}
        if tool == "rimworld/open_mod_settings":
            self.open = True
            return {"success": True, "dialog": {"windowId": 7, "windowType": "Verse.Dialog_ModSettings"}}
        if tool == "rimworld/get_ui_layout":
            s = []
            if self.open:
                els = [{"label": t, "kind": "label", "screenRect": {"x": 10 + 200 * i, "y": 5, "width": 100, "height": 20}}
                       for i, t in enumerate(G.TABS)]
                els += [{"label": "", "kind": "button", "targetId": "tab%d@%d" % (i, self.frame),
                         "screenRect": {"x": 5 + 200 * i, "y": 0, "width": 120, "height": 30}} for i in range(2)]
                header = "- Messy cords and default style" if self.tab == "Cables" else "+ Overhead power lines"
                els.append({"label": header, "kind": "button"})
                els.append({"label": G.RESET_LABEL, "kind": "button", "targetId": "reset@%d" % self.frame})
                s.append({"type": "Verse.Dialog_ModSettings", "elements": els})
            if self.box:
                s.append({"type": "Verse.Dialog_MessageBox", "elements": [
                    {"label": "Confirm", "kind": "button", "targetId": "ok@%d" % self.frame},
                    {"label": "Go back", "kind": "button", "targetId": "back@%d" % self.frame}]})
            return {"surfaces": s}
        if tool == "rimworld/click_ui_target":
            t = kw["targetId"].split("@")[0]
            cables, aerial = G.CLASSES["cables"][0], G.CLASSES["aerial"][0]
            if t.startswith("tab"):
                tab = G.TABS[int(t[3:])]
                if self.fault != "dead_overhead_tab" or tab != "Overhead lines":
                    self.tab = tab
            elif t == "reset":
                if self.fault == "dead_click":
                    return {"success": True}
                if self.fault == "no_ask":
                    self.reset({cables, aerial})
                self.box = True
            elif t == "back":
                self.box = False
                if self.fault == "back_resets":
                    self.reset({cables, aerial})
            elif t == "ok":
                self.box = False
                self.reset({cables} if self.fault == "cables_only" else {cables, aerial})
            self.draw()
            return {"success": True}
        return {"success": True}


def run(fault):
    f = Fake(fault)
    before = dict(f.vals)
    G.connect = lambda: f.call
    G.time.sleep = lambda s: None
    out = os.path.join(os.environ.get("TMPDIR", "/tmp"), "gss_reset_all_selftest_%s.json" % fault)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        sys.argv = ["x", out]
        rc = G.main()
    with open(out) as h:
        rep = json.load(h)
    return rc, rep, f.vals == before, buf.getvalue()


def main():
    bad = []

    def expect(fault, rc_want, test):
        rc, rep, restored, text = run(fault)
        ok = rc == rc_want and test(rep) and restored
        print("%-11s rc=%d verdict=%s restored=%s %s" % (fault or "honest", rc, rep.get("verdict"), restored, "ok" if ok else "WRONG"))
        if not ok:
            bad.append(fault or "honest")
            print(text[-1500:])
    tabs = lambda r: r.get("tabs") or {}  # noqa: E731
    expect(None, 0, lambda r: all(tabs(r)[t]["asks"] == tabs(r)[t]["cancel"] == tabs(r)[t]["confirm"] == "PASS" for t in G.TABS)
           and all(tabs(r)[t]["moved"] >= 45 for t in G.TABS))
    expect("no_ask", 1, lambda r: tabs(r)["Cables"]["asks"] == "FAIL")
    expect("back_resets", 1, lambda r: tabs(r)["Cables"]["cancel"] == "FAIL")
    expect("cables_only", 1, lambda r: tabs(r)["Cables"]["confirm"] == "FAIL"
           and all(w.startswith("aerial.") for w in tabs(r)["Cables"]["confirm_wrong"]))
    expect("clamp", 0, lambda r: any("cables.slack" in u for t in G.TABS for u in tabs(r)[t]["unmovable"]))
    expect("dead_overhead_tab", 2, lambda r: r.get("verdict") == "UNMEASURED"
           and tabs(r)["Cables"]["confirm"] == "PASS"
           and "asks" not in tabs(r)["Overhead lines"]
           and any("Overhead lines" in reason for reason in r["unmeasured"]))
    expect("dead_click", 2, lambda r: r.get("verdict") == "UNMEASURED" and r["unmeasured"])
    print("PASS" if not bad else "FAIL: %s" % ", ".join(bad))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
