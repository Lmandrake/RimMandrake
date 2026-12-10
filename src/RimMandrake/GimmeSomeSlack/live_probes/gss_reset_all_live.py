"""SETTINGS_KIT_BUILD_GREY_SWITCHES_AT_LAST A3 (L1): the settings kit's "Reset all to defaults" in Gimme Some Slack's Mod
Settings window, driven through the real window on BOTH tabs (Cables, Overhead lines):

  asks    a click on "Reset all to defaults" opens a Dialog_MessageBox that asks first, and writes nothing before the answer;
  cancel  "Go back" closes the question and changes no setting of either tab;
  confirm "Confirm" puts every scalar setting of BOTH settings classes (GimmeSomeSlackSettings, AerialSettings) back to its
          shipped value. The shipped value is read independently from the field initialiser in the C# source; a field whose
          initialiser is no plain literal is held to the value the first confirm gave (it must at least be the same on
          both tabs).

Before each tab's run every scalar setting is moved off its shipped value (bool flipped, number nudged, enum to another
member) and read back after the window has drawn, so a slider that clamps on draw cannot pass for a reset. A field the
perturbation could not move is named as UNPROVEN, never counted as reset. The pre-test values are written back at the end
(the per-def `excludedConduits` list cannot be written through the bridge: its pre-test value is reported).

python.exe (Windows Python: the bridge is on Windows loopback), bridge held, GSS deployed; any game state.
argv: optional out JSON path. Exit 0 = asks, cancel and confirm PASS on both tabs and the restore held; 1 = a FAIL;
2 = UNMEASURED (GSS not loaded, the window or a button not found, a click that did nothing)."""
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "Utils"))
SRC = os.path.join(HERE, "..", "Source")
MODTYPE = "RimMandrake.GimmeSomeSlack.GimmeSomeSlackMod"
CLASSES = {"cables": ("RimMandrake.GimmeSomeSlack.GimmeSomeSlackSettings", os.path.join(SRC, "GimmeSomeSlackMod.cs")),
           "aerial": ("RimMandrake.GimmeSomeSlack.Aerial.AerialSettings", os.path.join(SRC, "Aerial", "AerialSettings.cs"))}
SKIP = {"aerial": {"fallenWireShock"}}          # derived from shockReach, not a setting (AerialSettings.SnapshotDefaults)
RESET_LABEL = "Reset all to defaults"
ASK_TEXT = "Reset every Gimme Some Slack (both tabs) setting"
TABS = ("Cables", "Overhead lines")
TAB_SECTION = {"Cables": "Messy cords and default style", "Overhead lines": "Overhead power lines"}


class Unmeasured(Exception):
    pass


# ---- the source side: scalar fields, their shipped literals, the enums ----------------------------------------------

def strip_comments(s):
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    return re.sub(r"//[^\n]*", "", s)


def enums():
    out = {}
    for root, _d, files in os.walk(SRC):
        for f in files:
            if f.endswith(".cs"):
                with open(os.path.join(root, f), encoding="utf-8") as h:
                    for name, body in re.findall(r"\benum\s+(\w+)\s*\{([^}]*)\}", strip_comments(h.read())):
                        out[name] = [m.split("=")[0].strip() for m in body.split(",") if m.strip()]
    return out


def constants():
    """-> {name: literal} of every `const` / `static readonly` scalar with a plain literal in the mod's Source."""
    out = {}
    for root, _d, files in os.walk(SRC):
        for f in files:
            if f.endswith(".cs"):
                with open(os.path.join(root, f), encoding="utf-8") as h:
                    for name, lit in re.findall(r"\b(?:const|static\s+readonly)\s+(?:bool|float|int|double)\s+(\w+)\s*=\s*"
                                                r"(true|false|-?\d+(?:\.\d+)?[fFdD]?)\s*;", strip_comments(h.read())):
                        out[name] = lit
    return out


def shipped(path, cls, enum_names):
    """-> {field: (type, shipped value as the bridge prints it, or None when the initialiser is no plain literal)} of the
    public static fields of class `cls` alone (its body runs to the next top-level class); `X.Name` of a literal constant
    resolves to that literal."""
    with open(path, encoding="utf-8") as h:
        src = strip_comments(h.read())
    at = src.index("class %s " % cls)
    nxt = re.search(r"\n    (?:public |internal )?(?:static )?class ", src[at + 1:])
    src = src[at: at + 1 + nxt.start()] if nxt else src[at:]
    consts = constants()
    out = {}
    for typ, name, init in re.findall(r"public\s+static\s+(\w+)\s+(\w+)\s*=(?!>)\s*([^;]+);", src):
        init = init.strip()
        m = re.fullmatch(r"\w+\.(\w+)", init)
        if m and typ not in enum_names and m.group(1) in consts:
            init = consts[m.group(1)]
        if typ == "bool" and init in ("true", "false"):
            out[name] = (typ, init.capitalize())
        elif typ in ("float", "int", "double") and re.fullmatch(r"-?\d+(\.\d+)?[fFdD]?", init):
            out[name] = (typ, init.rstrip("fFdD"))
        elif typ in enum_names and re.fullmatch(r"%s\.\w+" % typ, init):
            out[name] = (typ, init.split(".", 1)[1])
        elif typ in ("bool", "float", "int", "double", "string") or typ in enum_names:
            out[name] = (typ, None)
    return out


def same(typ, a, b):
    if a is None or b is None:
        return a == b
    if typ in ("float", "double", "int"):
        try:
            return abs(float(a) - float(b)) <= 1e-4 * max(1.0, abs(float(b)))
        except ValueError:
            return str(a) == str(b)
    return str(a).lower() == str(b).lower()


def nudge(typ, v, enum_names):
    if typ == "bool":
        return "False" if str(v).lower() == "true" else "True"
    if typ == "int":
        return str(int(float(v)) + 1)
    if typ in ("float", "double"):
        x = float(v)
        return repr(round(x * 0.9 if abs(x) > 0.2 else x + 0.05, 4))
    if typ in enum_names:
        others = [m for m in enum_names[typ] if m != str(v)]
        return others[0] if others else None
    return None                                   # strings are not moved: their meaning is the mod's


# ---- the bridge side --------------------------------------------------------------------------------------------------

def connect():
    import rimbridge_client as rb
    h, p, t = rb.resolve_endpoint()
    S = rb.RimBridge(host=h, port=p, token=t, timeout=120.0)
    S.connect()

    def call(tool, **kw):
        r = S.call(tool, kw) or {}
        return json.loads(r["content"][0]["text"]) if isinstance(r, dict) and r.get("content") else r
    return call


def read_all(call, fields):
    out = {}
    for key, (typename, _p) in CLASSES.items():
        names = sorted(fields[key])
        r = call("jawa/mod_settings_fields", typeName=typename, fields=",".join(names))
        if not r.get("success"):
            raise Unmeasured("read of %s refused: %s" % (typename, json.dumps(r)[:300]))
        vals = r.get("values") or {}
        for n in names:
            out[(key, n)] = vals.get(n)
    return out


def write(call, key, name, value):
    r = call("jawa/mod_settings_field", typeName=CLASSES[key][0], action="set", field=name, value=value)
    return bool(r.get("success")), r


def surfaces(call):
    return (call("rimworld/get_ui_layout", timeoutMs=15000) or {}).get("surfaces") or []


def elements(call, pred_surface=None):
    return [(s, e) for s in surfaces(call) if pred_surface is None or pred_surface(s) for e in s.get("elements") or []]


def boxes(call):
    rows = (call("jawa/window_list_close", action="list") or {}).get("windows") or []
    return [w for w in rows if str(w.get("type", "")).endswith("Dialog_MessageBox")]


def settings_surface(s):
    return "Dialog_ModSettings" in str(s.get("type", "")) or "Dialog_ModSettings" in str(s.get("surfaceId", s.get("id", "")))


def box_surface(s):
    return "Dialog_MessageBox" in str(s.get("type", "")) or "Dialog_MessageBox" in str(s.get("surfaceId", s.get("id", "")))


def click_label(call, label, pred_surface, kind="button"):
    """Click the actionable control labelled `label` (fresh target id: they expire within a second). -> the element."""
    hits = [e for _s, e in elements(call, pred_surface)
            if (e.get("label") or "").strip() == label and e.get("kind") == kind and e.get("actionable", True)]
    if not hits:
        return None
    r = call("rimworld/click_ui_target", targetId=hits[0]["targetId"])
    time.sleep(0.6)
    return {"element": {k: hits[0].get(k) for k in ("label", "kind", "screenRect")}, "click": r}


def open_tab(call, tab):
    """The tab's label is not actionable: click the button under it (stations_030.settings_shots)."""
    els = [e for _s, e in elements(call, settings_surface)]
    lab = next((e for e in els if (e.get("label") or "").strip() == tab), None)
    if not lab:
        raise Unmeasured("tab %r not in the settings layout" % tab)
    r0 = lab.get("screenRect") or {}
    cx, cy = r0.get("x", 0) + r0.get("width", 0) / 2, r0.get("y", 0) + r0.get("height", 0) / 2

    def inside(e):
        r = e.get("screenRect") or {}
        return r.get("x", 1e9) <= cx <= r.get("x", 0) + r.get("width", 0) and r.get("y", 1e9) <= cy <= r.get("y", 0) + r.get("height", 0)
    btn = next((e for e in els if e.get("kind") == "button" and e.get("actionable", True) and inside(e)), None)
    if btn:
        call("rimworld/click_ui_target", targetId=btn["targetId"])
        time.sleep(0.8)
    return bool(btn)


def settings_button_labels(call):
    return {(e.get("label") or "").strip() for _s, e in elements(call, settings_surface)
            if e.get("kind") == "button"}


def main():
    out_path = sys.argv[1] if len(sys.argv) > 1 else None
    report = {"started": time.strftime("%Y-%m-%dT%H:%M:%S"), "tabs": {}, "errors": [], "unmeasured": []}

    def save():
        if out_path:
            os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
            with open(out_path, "w", encoding="utf-8") as h:
                json.dump(report, h, indent=1, default=str)

    en = enums()
    fields, truth = {}, {}
    for key, (typename, path) in CLASSES.items():
        sh = shipped(path, typename.rsplit(".", 1)[1], en)
        fields[key] = {n: typ for n, (typ, _v) in sh.items() if n not in SKIP.get(key, ())}
        for n, (typ, v) in sh.items():
            if n in fields[key]:
                truth[(key, n)] = (typ, v)
    report["fields"] = {k: len(v) for k, v in fields.items()}
    call = connect()
    original = None
    try:
        original = read_all(call, fields)
        if all(v is None for v in original.values()):
            raise Unmeasured("no GSS setting read back: GSS not loaded?")
        report["excludedConduits_before"] = (call("jawa/mod_settings_fields", typeName=CLASSES["cables"][0],
                                                  fields="excludedConduits").get("values") or {}).get("excludedConduits")
        call("jawa/window_list_close", action="close", typeName="Dialog_MessageBox", closeAll=True, doCloseSound=False)
        call("jawa/window_list_close", action="close", typeName="Dialog_ModSettings", closeAll=True, doCloseSound=False)
        opened = call("rimworld/open_mod_settings", modId=MODTYPE, replaceExisting=True)
        report["opened"] = opened
        time.sleep(1.0)
        first_confirm = None
        for tab in TABS:
            row = report["tabs"][tab] = {}
            row["tab_clicked"] = open_tab(call, tab)
            labels = settings_button_labels(call)
            section = TAB_SECTION[tab]
            if not labels.intersection(("- " + section, "+ " + section)):
                raise Unmeasured("%s: section %r missing from the settings layout" % (tab, section))
            row["reset_all_drawn"] = RESET_LABEL in labels
            if not row["reset_all_drawn"]:
                raise Unmeasured("%s: no %r button in the layout" % (tab, RESET_LABEL))
            # perturb every scalar of both classes, then let the window draw before the reading
            moved, unmovable = [], []
            base = read_all(call, fields)
            for (key, n), v in base.items():
                typ = fields[key][n]
                nv = nudge(typ, v, en)
                if nv is None:
                    unmovable.append("%s.%s (%s)" % (key, n, typ))
                    continue
                ok, r = write(call, key, n, nv)
                if not ok:
                    unmovable.append("%s.%s refused: %s" % (key, n, json.dumps(r)[:160]))
            time.sleep(1.0)
            x = read_all(call, fields)
            for (key, n), v in x.items():
                typ, ship = truth[(key, n)]
                target = ship if ship is not None else (first_confirm or {}).get((key, n))
                if target is not None and same(typ, v, target):
                    unmovable.append("%s.%s sat back on its shipped value after the draw" % (key, n))
                else:
                    moved.append((key, n))
            row["moved"], row["unmovable"] = len(moved), unmovable
            # asks
            c = click_label(call, RESET_LABEL, settings_surface)
            if not c:
                raise Unmeasured("%s: Reset all not clickable" % tab)
            bx = boxes(call)
            row["asks_text"] = (bx[-1].get("text") or "")[:300] if bx else None
            after_ask = read_all(call, fields)
            wrote = sorted("%s.%s" % k for k in x if not same(fields[k[0]][k[1]], after_ask[k], x[k]))
            if not bx:
                raise Unmeasured("%s: the Reset all click opened no dialog (click %s)" % (tab, json.dumps(c["click"])[:200]))
            row["asks"] = "PASS" if (ASK_TEXT in (bx[-1].get("text") or "") and not wrote) else "FAIL"
            row["asks_wrote_before_answer"] = wrote
            # cancel
            c = click_label(call, "Go back", box_surface)
            if not c:
                raise Unmeasured("%s: no 'Go back' button in the question's layout" % tab)
            if boxes(call):
                raise Unmeasured("%s: 'Go back' click left the question open" % tab)
            after_cancel = read_all(call, fields)
            changed = sorted("%s.%s" % k for k in x if not same(fields[k[0]][k[1]], after_cancel[k], x[k]))
            row["cancel"] = "PASS" if not changed else "FAIL"
            row["cancel_changed"] = changed
            # confirm
            if not click_label(call, RESET_LABEL, settings_surface) or not boxes(call):
                raise Unmeasured("%s: second Reset all click opened no dialog" % tab)
            c = click_label(call, "Confirm", box_surface)
            if not c:
                raise Unmeasured("%s: no 'Confirm' button in the question's layout" % tab)
            if boxes(call):
                raise Unmeasured("%s: 'Confirm' click left the question open" % tab)
            time.sleep(0.6)
            r = read_all(call, fields)
            wrong, unproven = [], []
            for k in moved:
                typ, ship = truth[k]
                want = ship if ship is not None else (first_confirm or {}).get(k)
                if want is None:
                    if same(typ, r[k], x[k]):
                        wrong.append("%s.%s stayed at the perturbed %s" % (k[0], k[1], r[k]))
                    else:
                        unproven.append("%s.%s (initialiser no literal; first tab sets the reference: %s)" % (k[0], k[1], r[k]))
                elif not same(typ, r[k], want):
                    wrong.append("%s.%s = %s, shipped %s (perturbed %s)" % (k[0], k[1], r[k], want, x[k]))
            row["confirm"] = "PASS" if not wrong else "FAIL"
            row["confirm_wrong"], row["confirm_reference_only"] = wrong, unproven
            if first_confirm is None:
                first_confirm = dict(r)
            save()
            print("%s: asks %s | cancel %s | confirm %s | moved %d, unmovable %d%s" % (
                tab, row["asks"], row["cancel"], row["confirm"], len(moved), len(unmovable),
                ("; wrong: " + "; ".join(wrong[:6])) if wrong else ""))
    except Unmeasured as e:
        report["unmeasured"].append(str(e))
    except Exception as e:  # noqa: BLE001 - a crash of the probe is UNMEASURED, never a mod verdict
        report["unmeasured"].append("%s: %s" % (type(e).__name__, e))
    finally:
        try:
            call("jawa/window_list_close", action="close", typeName="Dialog_MessageBox", closeAll=True, doCloseSound=False)
            if original:
                bad = []
                for (key, n), v in original.items():
                    if v is not None and not write(call, key, n, str(v))[0]:
                        bad.append("%s.%s" % (key, n))
                back = read_all(call, fields)
                bad += ["%s.%s" % k for k, v in original.items() if v is not None and not same(fields[k[0]][k[1]], back[k], v)]
                report["restored"] = not bad
                report["restore_failed"] = sorted(set(bad))
            call("jawa/window_list_close", action="close", typeName="Dialog_ModSettings", closeAll=True, doCloseSound=False)
        except Exception as e:  # noqa: BLE001
            report["errors"].append("restore: %s: %s" % (type(e).__name__, e))
            report["restored"] = False
    tabs = report["tabs"]
    verdicts = [tabs.get(t, {}).get(c) for t in TABS for c in ("asks", "cancel", "confirm")]
    if any(v == "FAIL" for v in verdicts) or report.get("restored") is False:
        verdict, rc = "FAIL", 1
    elif report["unmeasured"] or not all(v == "PASS" for v in verdicts):
        verdict, rc = "UNMEASURED", 2
    else:
        verdict, rc = "PASS", 0
    report["verdict"] = verdict
    save()
    print("%s A3 reset-all both tabs | restored=%s | unmeasured: %s" % (verdict, report.get("restored"), "; ".join(report["unmeasured"]) or "none"))
    return rc


if __name__ == "__main__":
    sys.exit(main())
