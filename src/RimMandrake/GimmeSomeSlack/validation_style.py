"""validation_style.py -- Gimme Some Slack per-build style, STAGES 1-2 (poles; conduit runs): functional script beside validation_aerial.py.

Design: design/RimMandrake/messyconduit_style_per_build_design.md (architecture B, section 5 stage 1, owner decisions
2026-10-04). The look is stored on each building in the engine's own style field (CompStyleable, ThingStyleDefs in
Defs/Aerial/RM_AerialStyles.xml); StylePicker.cs adds the build-button menu, the designator style getter, the copy
carry-over, the legacy read (unstyled -> default look, never written) and a Frame guard.

    python3 validation_style.py --offline                    # S0: style defs, art on disk, no ideo category lists them
    python.exe validation_style.py --live [--save NAME]      # S1-S8: THE one behaviour check of stage 1 (needs colonists),
                                                             # then S9 + S10: stage 2's two behaviour checks (conduit runs)

STAGE 2 (design 5 stage 2, owner decisions 2026-10-04; ConduitStyles.cs / ConduitStylePicker.cs / RM_MapComponent_ConduitRuns.cs).
The probe verbs are on the AerialProbe channel (ConduitStyleProbe): cstyles / cplace / cline / cfinishbuild / crestyle /
cdeconstruct / cprocess.
  S9  two runs in two styles (Industrial 6 cells, Modern orange 3 cells + a Modern switch), a Futuristic cell bridging them
      (the 6-cell run wins: all Industrial, the switch too, a message naming Modern and Industrial), a split by
      deconstruction (both halves stay Industrial), a "Restyle this run" of one half to Modern random mix (the other half
      untouched), a build-mode Futuristic line (blueprint -> frame -> building keeps the style); then every cell's stored
      style and every cord piece's printed material are read (a piece prints its run's look; the section meshes hold it);
      with --save, the same read after save/load must be identical.
  S10 an unstyled (legacy) conduit line built outside the menu: nothing is stored, nothing is written when it is
      processed, and every piece chooses the SAME Material objects the pre-stage-2 default-look set chose (an older
      save looks unchanged -- the materials-identity proof standing in for a screenshot hash).

The ONE live scene (design 5, stage 1): the four mast looks placed through the REAL Architect designator twice -- build
mode (blueprint -> frame -> building, completed by the engine's own Blueprint.TryReplaceWithSolidThing and
Frame.CompleteConstruction with a real colonist) and god mode -- plus a Copy of one mast, a pack-up + reinstall of one,
one legacy (unstyled) mast; then save/load (with --save). Each mast's stored StyleDef, the graphic it draws and every
span's look/texture/width are read through AerialProbe "styles", never from screenshots. The look is picked by
StylePicker.Pick -- the same call the menu option makes -- so only the mouse click itself is not exercised.

LEARNED (each line is a check below):
  * Frame.CompleteConstruction (decompiled 1.6) copies the frame's style ONLY when the worker has an ideoligion
    (GetIdeoForStyle). S2 reports workerHasIdeo and frameStyleRestored: if the worker had no ideo and the style still
    arrived, the Frame guard did it.
  * Industrial and Modern spans fall back to the SAME cable texture (Strand_BlackRubber) and differ only by width, so
    S6 compares look AND width, never the texture name alone.
"""
import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import validation as V  # noqa: E402

LOOKS = ["Scrapper", "Industrial", "Modern", "Futuristic"]
ANCHORS = ["RM_AerialMast", "RM_AerialLampMast", "RM_AerialWallBracket"]
TEX = os.path.join(HERE, "Textures")
X0, Z0 = 60, 120                         # scene origin (left of validation_aerial's site at 90,180)
SITE = (X0 - 2, Z0 - 2, 40, 22)
ROW_B = [(X0 + 4 * i, Z0) for i in range(4)]          # build mode: 4-cell spans, autolinked in a row
ROW_G = [(X0 + 4 * i, Z0 + 8) for i in range(4)]      # god mode
COPY_AT = (X0 + 20, Z0 + 8)                           # copy of the god-mode Industrial mast
REINSTALL_AT = (X0 + 20, Z0)                          # the build-mode Futuristic mast moves here
LEGACY_AT = (X0 + 4, Z0 + 14)                         # built by jawa/build_batch: no designator, no style
LEGACY_JOINED_AT = (X0 + 12, Z0 + 14)                  # the same, strung to the styled masts by auto-link (S8b)
TWIN_AT = (X0 + 8, Z0 + 11)                           # a second Modern god mast 3 cells from the first: a same-look span


# ============================================================================ offline
def s0_offline(rows):
    probs, info = [], {}
    p = os.path.join(HERE, "Defs", "Aerial", "RM_AerialStyles.xml")
    root = ET.parse(p).getroot()
    styles = {e.findtext("defName"): e for e in root.findall("ThingStyleDef")}
    want = {"%s_%s" % (a, l) for a in ANCHORS for l in LOOKS}
    if set(styles) != want:
        probs.append("style defs: missing %s extra %s" % (sorted(want - set(styles)), sorted(set(styles) - want)))
    for n, e in styles.items():
        tp = e.findtext("graphicData/texPath") or ""
        cls = e.findtext("graphicData/graphicClass") or ""
        look = n.rsplit("_", 1)[-1]
        if "/Styles/%s/" % look not in tp:
            probs.append("%s: texPath %s is not its own look's folder" % (n, tp))
        files = [tp + s + ".png" for s in (("_north", "_east", "_south") if cls == "Graphic_Multi" else ("",))]
        for f in files:
            if not os.path.exists(os.path.join(TEX, f)):
                probs.append("%s: art missing %s" % (n, f))
    anchors = open(os.path.join(HERE, "Defs", "Aerial", "RM_AerialAnchors.xml"), encoding="utf-8").read()
    base = anchors[anchors.index('Name="RM_AerialAnchorBase"'):anchors.index("</ThingDef>")]
    if "CompProperties_Styleable" not in base:
        probs.append("RM_AerialAnchorBase lacks CompProperties_Styleable")
    # sanity probe: the parser sees the anchor defs it must see
    info["anchorDefsSeen"] = sum(1 for a in ANCHORS if "<defName>%s</defName>" % a in anchors)
    if info["anchorDefsSeen"] != 3:
        probs.append("sanity: anchor defs not found in RM_AerialAnchors.xml (%d/3)" % info["anchorDefsSeen"])
    # design 6: no StyleCategoryDef may list our styles (an ideoligion would then hand them out); sweep every Defs xml
    hits, seen = [], 0
    for dp, _, fs in os.walk(os.path.join(V.REPO, "src")):
        for f in fs:
            if not f.endswith(".xml") or "Defs" not in dp:
                continue
            seen += 1
            try:
                t = open(os.path.join(dp, f), encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            if re.search(r"<StyleCategoryDef[\s>]", t) and re.search(r"RM_Aerial(Mast|LampMast|WallBracket)_", t):
                hits.append(os.path.relpath(os.path.join(dp, f), V.REPO))
    info["defsXmlSwept"] = seen
    if hits:
        probs.append("a StyleCategoryDef lists our styles: %s" % hits)
    # stage 1 removed the shared-def edit: nothing in AerialMaterials writes a ThingDef's graphic any more
    am = open(os.path.join(HERE, "Source", "Aerial", "AerialMaterials.cs"), encoding="utf-8").read()
    if re.search(r"\bd\.graphicData\s*=|\bd\.graphic\s*=|ext\.attachZ\s*=", am):
        probs.append("AerialMaterials still edits a shared ThingDef / extension")
    V.row(rows, "S0_style_defs_offline", "FAIL" if probs else "PASS", "MOD", {"problems": probs, **info, "styleDefs": len(styles)})
    s0b_offline(rows)


COLOURS = ["Orange", "Green", "Brown", "Yellow", "Blue"]
CONDUITS = ["PowerConduit", "WaterproofConduit"]


def stage2_style_names():
    names = []
    for d in CONDUITS:
        for l in LOOKS:
            names.append("%s_%s" % (d, l))
            if l == "Modern":
                names += ["%s_Modern_%s" % (d, c) for c in COLOURS + ["Mix"]]
    return (names + ["PowerSwitch_%s" % l for l in LOOKS] + ["StandingLamp_%s" % l for l in LOOKS]
            + ["WallLamp_%s" % l for l in LOOKS] + ["Battery_%s" % l for l in LOOKS])


def s0b_offline(rows):
    """Stage 2 offline: the 36 style defs (28, and the 4 wall lamp and 4 battery looks of 0.2.0) (conduit markers carry NO graphic; switch styles point at art on disk), the guarded
    CompProperties_Styleable patch, and the per-look art the cord layer and the switch now pick."""
    probs, info = [], {}
    root = ET.parse(os.path.join(HERE, "Defs", "Aerial", "RM_ConduitStyles.xml")).getroot()
    styles = {e.findtext("defName"): e for e in root.findall("ThingStyleDef")}
    want = set(stage2_style_names())
    if set(styles) != want:
        probs.append("stage-2 style defs: missing %s extra %s" % (sorted(want - set(styles)), sorted(set(styles) - want)))
    for n, e in styles.items():
        has_g = e.find("graphicData") is not None
        if n.startswith("PowerSwitch_") or n.startswith("StandingLamp_"):
            tp = e.findtext("graphicData/texPath") or ""
            if not os.path.exists(os.path.join(TEX, tp + ".png")):
                probs.append("%s: art missing %s" % (n, tp))
            if n.startswith("StandingLamp_") and tp != "RimMandrake/GimmeSomeSlack/Styles/%s/StandingLamp" % n.split("_", 1)[1]:
                probs.append("%s: lamp must draw its own look's art, got %s" % (n, tp))
        elif n.startswith("WallLamp_"):
            # 0.2.0 wall_lamp_takes_looks: a picture per facing it draws (west mirrors east), each lamp pointing away from its wall
            tp = e.findtext("graphicData/texPath") or ""
            if tp != "RimMandrake/GimmeSomeSlack/Styles/%s/WallLamp" % n.split("_", 1)[1]:
                probs.append("%s: lamp must draw its own look's art, got %s" % (n, tp))
            if (e.findtext("graphicData/graphicClass") or "") != "RimMandrake.GimmeSomeSlack.Aerial.Graphic_WallLampLook":
                probs.append("%s: a wall lamp points away from its wall: Graphic_WallLampLook" % n)
            for f in ("north", "east", "south"):
                if not os.path.exists(os.path.join(TEX, tp + "_%s.png" % f)):
                    probs.append("%s: art missing %s_%s" % (n, tp, f))
        elif n.startswith("Battery_"):
            # 0.2.0 battery_takes_looks (8c13ce0390): the look's own battery, a picture per facing it draws
            tp = e.findtext("graphicData/texPath") or ""
            if tp != "RimMandrake/GimmeSomeSlack/Styles/%s/Battery" % n.split("_", 1)[1]:
                probs.append("%s: battery must draw its own look's art, got %s" % (n, tp))
            for f in ("north", "east"):
                if not os.path.exists(os.path.join(TEX, tp + "_%s.png" % f)):
                    probs.append("%s: art missing %s_%s" % (n, tp, f))
        elif has_g:
            probs.append("%s: a conduit style must be a marker (a graphic would make the conduit visible)" % n)
    pt = os.path.join(HERE, "Patches", "RM_ConduitStyleable.xml")
    patch = open(pt, encoding="utf-8").read() if os.path.exists(pt) else ""
    for d in ("PowerConduit", "PowerSwitch", "StandingLamp", "WallLamp", "Battery"):
        if 'defName="%s"]/comps/li[@Class="CompProperties_Styleable"]' % d not in patch or "PatchOperationConditional" not in patch:
            probs.append("patch: %s lacks the guarded CompProperties_Styleable add" % d)
    if 'defName="WaterproofConduit"' in patch:
        probs.append("patch: WaterproofConduit inherits PowerConduit's comps; patching it too lists the comp twice")
    # every look's switch on/off frames, live frayed ends, and Modern's dark strip (art stage 2026-10-04)
    need = ["PowerSwitch.png", "PowerSwitch_Off.png"] + ["Styles/%s/PowerSwitch%s.png" % (l, s) for l in LOOKS[1:] for s in ("", "_Off")]
    need += ["Styles/%s/EndFrayed_Live.png" % f for f in ("StarWars", "ExtCord", "Cybertek")] + ["Styles/ExtCord/PowerStrip_Off.png"]
    need += ["Styles/ExtCord/Strand_%s.png" % c for c in COLOURS] + ["Styles/StarWars/Strand_%s.png" % k for k in ("BlackRubber", "CorrugatedSteel", "CoiledBlack")]
    need += ["Styles/Cybertek/Strand.png", "Strand_Jawa.png"]
    # art round 5: the floor lamp per look, the power-tap clamp per look (Scrapper = root Aerial/TapClamp)
    need += ["Styles/%s/StandingLamp.png" % l for l in LOOKS] + ["Aerial/TapClamp.png"] + ["Aerial/Styles/%s/TapClamp.png" % l for l in LOOKS[1:]]
    miss = [f for f in need if not os.path.exists(os.path.join(TEX, "RimMandrake", "GimmeSomeSlack", f))]
    info["artChecked"] = len(need)
    if miss:
        probs.append("art missing: %s" % miss)
    hits = 0
    for dp, _, fs in os.walk(os.path.join(V.REPO, "src")):
        for f in fs:
            if f.endswith(".xml") and "Defs" in dp:
                t = open(os.path.join(dp, f), encoding="utf-8", errors="replace").read()
                if re.search(r"<StyleCategoryDef[\s>]", t) and re.search(r"(PowerConduit|WaterproofConduit|PowerSwitch|StandingLamp|WallLamp|Battery)_(Scrapper|Industrial|Modern|Futuristic)", t):
                    hits += 1
    if hits:
        probs.append("%d StyleCategoryDef files list stage-2 styles" % hits)
    info["styleDefsSeen"] = len(styles)
    if len(styles) < 20:
        probs.append("sanity: parser saw only %d stage-2 style defs" % len(styles))
    V.row(rows, "S0b_stage2_defs_offline", "FAIL" if probs else "PASS", "MOD", {"problems": probs, **info})


# ============================================================================ live
def prepare_site(B, rect, rows, rid):
    """validation_core.prepare_site (shared with FlowWorks' validation_style_hose.py since the hose port)."""
    import validation_core as VC
    return VC.prepare_site(B, rect, rows, rid)


def _A():
    import validation_aerial as VA
    return VA.A()


def _by_pos(st):
    return {(a["x"], a["z"]): a for a in st.get("anchors") or []}


def _look_of(style):
    return style.rsplit("_", 1)[-1] if style else None


def run_live(args):
    B = _A()
    rows = []
    res = {"mod": V.MOD, "mode": "live", "script": "validation_style.py", "tier": V.TIER, "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "rows": rows}
    d = B.ap("defaults")
    if not d.get("success"):
        V.row(rows, "S_probe_channel", "FAIL", "HARNESS", d)
        res["aborted"] = "aerial probe dead"
        return res
    B.ap("clearpicks")
    if not (prepare_site(B, SITE, rows, "S_site_ready") & prepare_site(B, SITE2, rows, "S9_site_ready")):
        res["aborted"] = "site not ready (terrain)"
        return res
    B.call("rimworld/frame_cell_rect", x=SITE[0], z=SITE[1], width=SITE[2], height=SITE[3], paddingCells=1)
    B.ticks(2)

    # ---------------------------------------------------------------- S1: menu pick -> designator -> blueprint (build mode)
    placed = []
    for look, c in zip(LOOKS, ROW_B):
        placed.append((look, c, B.ap("place:RM_AerialMast:%s:%d,%d:build" % (look, c[0], c[1]))))
    bad = [(l, r.get("designatorStyle"), (r.get("made") or {}).get("kind"), (r.get("made") or {}).get("rawStyle"), r.get("error"))
           for l, c, r in placed if not r.get("success") or r.get("designatorStyle") != "RM_AerialMast_" + l
           or (r.get("made") or {}).get("kind") != "blueprint" or (r.get("made") or {}).get("rawStyle") != "RM_AerialMast_" + l]
    V.row(rows, "S1_pick_reaches_blueprint", "FAIL" if bad else "PASS", "MOD",
          {"bad": bad, "meaning": "PASS = each picked look is the designator's style (getter patch, any game mode) and is stored on the blueprint"})

    # ---------------------------------------------------------------- S2: blueprint -> frame -> building
    fb = B.ap("finishbuild")
    B.ticks(3)
    st = B.ap("styles")
    bp = _by_pos(st)
    bad = []
    for look, c in zip(LOOKS, ROW_B):
        a = bp.get(c)
        if not a or a.get("rawStyle") != "RM_AerialMast_" + look or "/Styles/%s/" % look not in (a.get("graphicPath") or ""):
            bad.append((look, c, a and a.get("rawStyle"), a and a.get("graphicPath")))
    V.row(rows, "S2_blueprint_frame_building", "FAIL" if bad or not fb.get("success") else "PASS", "MOD",
          {"bad": bad, "finishbuild": fb, "frameStyleRestored": st.get("frameStyleRestored"),
           "meaning": "PASS = the engine carried each look blueprint -> frame -> building, and each mast DRAWS its look's art"})

    # ---------------------------------------------------------------- S3: god mode
    gres = [(look, c, B.ap("place:RM_AerialMast:%s:%d,%d:god" % (look, c[0], c[1]))) for look, c in zip(LOOKS, ROW_G)]
    B.ticks(3)
    st = B.ap("styles")
    bp = _by_pos(st)
    bad = [(l, c, r.get("error"), (bp.get(c) or {}).get("rawStyle"), (bp.get(c) or {}).get("graphicPath")) for l, c, r in gres
           if not r.get("success") or (r.get("made") or {}).get("kind") != "building" or (bp.get(c) or {}).get("rawStyle") != "RM_AerialMast_" + l
           or "/Styles/%s/" % l not in ((bp.get(c) or {}).get("graphicPath") or "")]
    V.row(rows, "S3_god_mode", "FAIL" if bad else "PASS", "MOD", {"bad": bad, "meaning": "PASS = god mode writes the picked look straight onto the building"})
    twin = B.ap("place:RM_AerialMast:Modern:%d,%d:god" % TWIN_AT)        # for S6's same-look span
    if not twin.get("success"):
        res["twin"] = twin

    # ---------------------------------------------------------------- S4: Copy carries the look (picks last set Futuristic)
    ind = bp.get(ROW_G[1]) or {}
    cp = B.ap("copy:%s:%d,%d" % (ind.get("id"), COPY_AT[0], COPY_AT[1])) if ind else {"success": False, "error": "no Industrial god mast"}
    B.ap("finishbuild")
    B.ticks(3)
    st = B.ap("styles")
    bp = _by_pos(st)
    got = (bp.get(COPY_AT) or {}).get("rawStyle")
    V.row(rows, "S4_copy_carries_look", "PASS" if cp.get("success") and got == "RM_AerialMast_Industrial" else "FAIL", "MOD",
          {"copy": cp, "built": got, "lastPicked": st.get("lastPicked"),
           "meaning": "PASS = copying an Industrial mast builds Industrial although the button's last pick is Futuristic"})

    # ---------------------------------------------------------------- S5: pack up + reinstall keeps the look
    fut = bp.get(ROW_B[3]) or {}
    ri = B.ap("reinstall:%s:%d,%d" % (fut.get("id"), REINSTALL_AT[0], REINSTALL_AT[1])) if fut else {"success": False}
    B.ap("finishbuild")
    B.ticks(3)
    st = B.ap("styles")
    bp = _by_pos(st)
    moved = bp.get(REINSTALL_AT) or {}
    V.row(rows, "S5_reinstall_keeps_look", "PASS" if ri.get("success") and ri.get("minifiedStyle") == "RM_AerialMast_Futuristic"
          and moved.get("id") == fut.get("id") and moved.get("rawStyle") == "RM_AerialMast_Futuristic" else "FAIL", "MOD",
          {"reinstall": ri, "after": {k: moved.get(k) for k in ("id", "rawStyle", "graphicPath")}})

    # ---------------------------------------------------------------- S8 (scene part): a legacy mast, no designator, no style
    # stood alone: auto-link would string it to a styled mast, and a member joining a run that stores its look stores it too (S8b)
    B.ap("set:autoLink=False")
    V_build = B.call("jawa/build_batch", ops="RM_AerialMast:%d,%d" % LEGACY_AT, faction="player", wipeExisting=False)
    B.ticks(3)
    B.ap("set:autoLink=True")
    st = B.ap("styles")
    bp = _by_pos(st)
    lg = bp.get(LEGACY_AT) or {}
    dl = st.get("defaultLook")
    V.row(rows, "S8_legacy_unstyled_draws_default", "PASS" if lg and lg.get("rawStyle") is None and lg.get("style") == "RM_AerialMast_%s" % dl
          and "/Styles/%s/" % dl in (lg.get("graphicPath") or "") else "FAIL", "MOD",
          {"build": V_build.get("success"), "legacy": {k: lg.get(k) for k in ("rawStyle", "style", "graphicPath")}, "defaultLook": dl,
           "meaning": "PASS = an unstyled mast stores NO style (an older save is unchanged) yet draws the default look"})
    # GSS_STYLED_WINNER_FIX_KEEPS_LEGACY_LOOK: the same unstyled mast strung to a styled run stores the run's look, so a later
    # change of the default cannot split the one run into two looks. The other side of S8's coin: it goes red if either rule goes.
    B.ap("set:autoLink=False")
    B.call("jawa/build_batch", ops="RM_AerialMast:%d,%d" % LEGACY_JOINED_AT, faction="player", wipeExisting=False)
    B.ticks(3)
    B.ap("set:autoLink=True")
    pos = {(a.get("x"), a.get("z")): a.get("id") for a in B.ap("census").get("anchors") or []}
    partner_at = ROW_G[3]
    verdict = B.ap("link:%s,%s" % (pos.get(LEGACY_JOINED_AT), pos.get(partner_at))).get("verdict")
    B.ap("cprocess")
    B.ticks(2)
    bp = _by_pos(B.ap("styles"))
    stored, partner = (bp.get(LEGACY_JOINED_AT) or {}).get("rawStyle"), (bp.get(partner_at) or {}).get("rawStyle")
    joined = verdict in ("Ok", "Linked", "Success") and partner is not None
    V.row(rows, "S8b_legacy_joined_to_styled_stores_look", ("PASS" if stored == partner else "FAIL") if joined else "UNMEASURED",
          "MOD" if joined else "SITE", {"verdict": verdict, "stored": stored, "partner": partner,
                                        "meaning": "PASS = strung to a styled run, an unstyled mast stores that run's look"})

    # ---------------------------------------------------------------- S6: spans draw in their poles' look
    bad, mixed, same = [], 0, 0
    for a in st.get("anchors") or []:
        for s in a.get("spans") or []:
            o = next((b for b in st["anchors"] if b["id"] == s["other"]), {})
            la, lb = _look_of(a.get("style")), _look_of(o.get("style"))
            expect = la if la == lb else (la if a["id"] <= o["id"] else lb)
            if la == lb:
                same += 1
            else:
                mixed += 1
            if s.get("look") != expect:
                bad.append((a["id"], o.get("id"), la, lb, s.get("look")))
        for s in a.get("spans") or []:
            ls = (st.get("lookSpans") or {}).get(s.get("look")) or {}
            if s.get("spanTex") != ls.get("tex") or abs((s.get("width") or 0) - (ls.get("width") or 0)) > 1e-3:
                bad.append(("tex/width", a["id"], s))
    spans = same + mixed
    # stage 2 (design 2.3): auto-link only links a pole to a run of the SAME look, so no mixed span forms here any more;
    # a span's look is its run's (ConduitStyles.SpanLook: larger run wins, tie older) -- "expect" above is that tie case
    V.row(rows, "S6_spans_in_pole_look", "PASS" if spans >= 1 and same >= 1 and mixed == 0 and not bad else "FAIL", "MOD",
          {"spans": spans, "sameLook": same, "mixedLook": mixed, "bad": bad[:8], "lookSpans": st.get("lookSpans"),
           "meaning": "PASS = a same-look span draws that look's cable, and auto-link strung no span between two looks (stage 2)"})
    res["styles_before"] = st

    # ---------------------------------------------------------------- stage 2: S9 runs, S10 legacy
    s9 = s9_runs(B, rows, res)
    s10 = s10_legacy(B, rows, res)
    s11_lamp_master_off(B, rows)
    s12_style_run_suspects(B, rows)

    # ---------------------------------------------------------------- S7: save / load (stage 1 masts, then S9's read)
    if args.save:
        # LEARNED live 2026-10-04: S9's site clear destroys anchors that stood in SITE2 (e.g. at 63,154 and 79,154), so
        # comparing against the stage-1 read taken BEFORE S9 reported them as "changed by the load". Read again just
        # before saving: the comparison is then load-only.
        d4_built = s12d_stage(B)
        pre_save = _cst(B)      # review 9.1: S9e's before-set is read HERE, after every SITE2 build (s12 D1/D7 included)
        res["save"] = _save_load(B, rows, args.save, B.ap("styles"), stage=d4_built)
        after_load_checks(B, rows, res["save"], s9, s10, pre_save, d4_built)
    elif not V.SHARED:               # SHARED: S7 + S9e are proof_all's SL3 over the session's one save (doc section 2)
        V.row(rows, "S7_save_load_styles", "UNMEASURED", "HARNESS", "run with --save NAME to include save/load")
        V.row(rows, "S9e_runs_save_load", "UNMEASURED", "HARNESS", "run with --save NAME to include save/load")
        V.row(rows, "S12d_D4_pending_queue_save", "UNMEASURED", "HARNESS", "run with --save NAME to include save/load")
    else:
        V.row(rows, "S12d_D4_pending_queue_save", "UNMEASURED", "HARNESS",
              "SHARED: proof_all's one save is a plain rimworld/save_game after a zero-tick BEFORE census; a member staged pending "
              "in it would change S7/S9e's sets. Measured by validation_style.py --live --save NAME (csavenow)")
    return res


# ============================================================================ stage 2 (conduit runs)
SITE2 = (X0, Z0 + 26, 30, 12)                       # clear of stage 1's site (z up to Z0+21)
ZR = Z0 + 29                                         # the two-runs row
RUN_A = [(X0 + 2 + i, ZR) for i in range(6)]         # Industrial, 6 conduit cells
BRIDGE = (X0 + 8, ZR)                                # the gap; a Futuristic cell placed here joins A and B
RUN_B = [(X0 + 9 + i, ZR) for i in range(3)]         # Modern orange, 3 conduit cells
SWITCH = (X0 + 12, ZR)                               # a Modern switch at the end of run B
SPLIT = (X0 + 5, ZR)                                 # deconstructed: halves X0+2..4 and X0+6..12
ZF = Z0 + 32
LINE_F = [(X0 + 2 + i, ZF) for i in range(4)]        # a build-mode Futuristic line (blueprint -> frame -> building)
MIX_SPUR = [(X0 + 9, ZR + 1 + i) for i in range(3)]  # S9d round 5: a 3-cell Modern mix spur off the right half -> a T node,
                                                     # so the mix run has >= 3 node-to-node pieces (a 2-cell spur is pruned)
ZL = Z0 + 35
LEGACY = [(X0 + 2 + i, ZL) for i in range(8)]       # S10: unstyled, built outside the menu


# S12 (GSS_STYLE_RUN_PROVE_MIXED_LOOKS_SUSPECTED, GPT pre-release D1/D4/D5/D7): the suspected one-run-two-looks cases, each
# decided by a read of the stored styles. Rows on z = Z0+27 (free of S9/S10/S11).
Z12 = Z0 + 27
D1_RUN = [(X0 + 14 + i, Z12) for i in range(4)]       # unstyled (build_batch) conduit; the styled mast lands at its end
D1_MAST = (X0 + 18, Z12)
D7_A = [(X0 + 20 + i, Z12) for i in range(4)]         # N = 4 styled cells
D7_B = [(X0 + 20 + i, Z12 + 2) for i in range(8)]     # 2N = 8 styled cells


def _looks_of_run(mem, cells, default):
    return sorted({(mem.get(c) or {}).get("look") or default for c in cells if c in mem})


def s12_style_run_suspects(B, rows):
    # D1: default Scrapper; an unstyled run, then a STYLED (Industrial) mast built onto it; then the default changes to
    # Industrial. Every member must read ONE look, before and after the default change.
    B.probe("set:style=StarWarsJawa")
    try:
        bb = B.call("jawa/build_batch", ops=";".join("PowerConduit:%d,%d" % c for c in D1_RUN), faction="player", wipeExisting=False)
        m = B.ap("place:RM_AerialMast:Industrial:%d,%d:god" % D1_MAST)
        st1 = _cst(B)
        B.probe("set:style=StarWars")
        st2 = _cst(B)
    finally:
        B.probe("set:style=StarWarsJawa")
    one, missing = [], []
    for st in (st1, st2):
        mem = _members(st)
        # every run cell and the mast must be in the snapshot: a failed mast placement leaves an all-unstyled run that
        # reads one look too and would PASS without exercising D1 (Codex review 2026-11-09)
        missing.append([c for c in D1_RUN + [D1_MAST] if c not in mem])
        one.append(_looks_of_run(mem, D1_RUN + [D1_MAST], st.get("defaultLook")))
    ok = bb.get("success") and m.get("success") and not missing[0] and not missing[1] and len(one[0]) == 1 and len(one[1]) == 1
    V.row(rows, "S12a_D1_legacy_run_one_look", "PASS" if ok else "FAIL", "MOD",
          {"looksBefore": one[0], "looksAfterDefaultChange": one[1], "mast": m.get("success"), "missingCells": missing,
           "meaning": "PASS = a styled mast built onto an unstyled run leaves ONE look on the run, and a later default change cannot split it (D1 refuted); FAIL = D1 confirmed"})
    # D7: a bulk styled spawn: RunOf visits for N cells vs 2N cells (O(N) ~ 2x, O(N^2) ~ 4x)
    def visits():
        return (_cst(B).get("counters") or {}).get("runOfVisits") or 0
    v0 = visits()
    a = B.ap("cline:PowerConduit:Industrial:%d,%d:%d,%d:god" % (D7_A[0] + D7_A[-1]))
    v1 = visits()
    b = B.ap("cline:PowerConduit:Industrial:%d,%d:%d,%d:god" % (D7_B[0] + D7_B[-1]))
    v2 = visits()
    n1, n2 = v1 - v0, v2 - v1
    ratio = (n2 / n1) if n1 else None
    V.row(rows, "S12b_D7_bulk_spawn_cost", "PASS" if a.get("success") and b.get("success") and ratio is not None and ratio < 3.0 else "FAIL", "MOD",
          {"visitsN": n1, "visits2N": n2, "ratio": ratio,
           "meaning": "PASS = doubling a styled line about doubles RunOf visits (linear); ~4x = the suspected O(N^2) flood per placement (D7 confirmed)"})
    s12c_d5_multilink(B, rows)
    s12e_batched_links(B, rows)
    # D4 needs a save + reload; it rides the script's own save (run_live, --save NAME). proof_all's one save is a plain
    # rimworld/save_game after a zero-tick BEFORE census (S7/S9e compare it with the load), so a member staged in that
    # save would change those sets: SHARED leaves D4 to the standalone run.


# S12c (GPT D5): two identical scenes on z = Z0+33 (row Z0+34 left empty: the S11 lamps stand on Z0+35). Each: run A =
# Industrial mast, 2 Industrial conduits, Industrial mast (4 cells, two anchors); a gap; run B = Modern mast + 1 Modern
# conduit (2 cells, one anchor). The gizmo's spanning forest over the three anchors strings A2-B1 (and A1-A2), joining A and B.
Z12C = Z0 + 33
D5_RECT = (X0 + 14, Z12C, 16, 1)


def _d5_scene(x):
    return {"A": [(x + i, Z12C) for i in range(4)], "B": [(x + 5 + i, Z12C) for i in range(2)],
            "anchors": [(x, Z12C), (x + 3, Z12C), (x + 5, Z12C)]}


D5_MULTI, D5_CTRL = _d5_scene(X0 + 14), _d5_scene(X0 + 22)


def _d5_build(B, sc):
    ok = []
    (a1, a2, b1) = sc["anchors"]
    ok.append(B.ap("place:RM_AerialMast:Industrial:%d,%d:god" % a1).get("success"))
    ok.append(B.ap("cline:PowerConduit:Industrial:%d,%d:%d,%d:god" % (a1[0] + 1, a1[1], a2[0] - 1, a2[1])).get("success"))
    ok.append(B.ap("place:RM_AerialMast:Industrial:%d,%d:god" % a2).get("success"))
    ok.append(B.ap("place:RM_AerialMast:Modern:%d,%d:god" % b1).get("success"))
    ok.append(B.ap("cplace:PowerConduit:Modern_Orange:%d,%d:god" % sc["B"][1]).get("success"))
    return all(ok)


def s12c_d5_multilink(B, rows):
    """D5: 'Auto-link selected' over >= 3 anchors of two runs queues every link in ONE call (cmultilink: the gizmo's own
    action, no cprocess between); the control links the SAME planned pairs one per call with a cprocess after each.
    Decided on stored styles: the joined run must read ONE look, and the same look as the control's."""
    cells = lambda sc: ";".join("%d,%d" % c for c in sc["anchors"])
    # 0.4.0 (visit 1, 2026-12-10, SITE): "Auto-link selected" links by hand, and with wireWorkIsJob on (the shipped default) a
    # hand link is Planned until a colonist strings it, so the runs never joined and the row read two run ids. The batched
    # merge under test is the instant path; the job path is sc_wire_jobs_live's. Restored in the finally.
    B.ap("set:autoLink=False")          # build-time auto-link would string these masts (and S9's) before the action under test
    B.ap("set:wireWorkIsJob=False")
    try:
        built = all([_d5_build(B, D5_MULTI), _d5_build(B, D5_CTRL)])   # both, always (a short-circuit hid the control)
        st0 = _cst(B)
        mem0 = _members(st0)
        split = [_looks_of_run(mem0, sc["A"], st0.get("defaultLook")) + _looks_of_run(mem0, sc["B"], st0.get("defaultLook")) for sc in (D5_MULTI, D5_CTRL)]
        ml = B.ap("cmultilink:%s" % cells(D5_MULTI))
        plan = B.ap("cmultilink:%s:plan" % cells(D5_CTRL))
        ctrl = []
        for a, b in plan.get("pairs") or []:
            ctrl.append(B.ap("link:%d,%d" % (a, b)).get("verdict"))
            _cst(B)
        if os.environ.get("GSS_PLANT_S12") == "split":   # the known-bad state: one member of the joined run restyled alone
            B.ap("crestyleone:%d,%d:Futuristic" % D5_MULTI["A"][0])
        st = _cst(B)
    finally:
        B.ap("set:autoLink=True")
        B.ap("set:wireWorkIsJob=True")
    mem = _members(st)
    dl = st.get("defaultLook")
    cells_of = lambda sc: sc["A"] + sc["B"]
    looks_m, looks_c = _looks_of_run(mem, cells_of(D5_MULTI), dl), _looks_of_run(mem, cells_of(D5_CTRL), dl)
    runs_m = sorted({(mem.get(c) or {}).get("run") for c in cells_of(D5_MULTI)}, key=str)
    runs_c = sorted({(mem.get(c) or {}).get("run") for c in cells_of(D5_CTRL)}, key=str)
    joined = len(runs_m) == 1 and len(runs_c) == 1 and None not in runs_m + runs_c
    ev = {"built": built, "lookBefore": split, "multilink": {k: ml.get(k) for k in ("success", "error", "ids", "linked", "pendingBefore", "pendingAfter")},
          "planPairs": plan.get("pairs"), "controlVerdicts": ctrl, "looksMulti": looks_m, "looksControl": looks_c,
          "runsMulti": runs_m, "runsControl": runs_c,
          "meaning": "PASS = linking >= 3 anchors of two runs in ONE call leaves the joined run ONE look, the same as linking the planned "
                     "pairs one per cprocess (D5 refuted); FAIL = two looks on one run or a different winner (D5 confirmed)"}
    if not (built and ml.get("success") and plan.get("success")):
        V.row(rows, "S12c_D5_multilink_one_frame", "FAIL", "HARNESS", ev)
    elif not ml.get("linked") or not joined or len(set(split[0])) < 2:   # review: the two runs must have staged two DIFFERENT looks
        V.row(rows, "S12c_D5_multilink_one_frame", "UNMEASURED", "HARNESS",
              dict(ev, why="the scene did not stage two looks joined by the links (no link made, runs not joined, or one look before linking)"))
    else:
        V.row(rows, "S12c_D5_multilink_one_frame", "PASS" if len(looks_m) == 1 and looks_m == looks_c else "FAIL", "MOD", ev)
    B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % D5_RECT, categories="All")
    B.ticks(2)


# S12e (GSS_BATCHED_LINK_FIX_SKIPS_STYLE_MERGE): masts A and C already one Industrial run through a conduit line; B a Modern mast set back
# from the line's middle, nearer each than they are to each other. The gizmo's spanning forest strings A-B and B-C in one call: each
# new span's check could find the other end round through the other new span, and neither merged.
Z12E = Z0 + 40                                          # past SITE2's top; read and cleared on its own rect
E_A, E_C, E_B = (X0 + 14, Z12E), (X0 + 20, Z12E), (X0 + 17, Z12E + 2)
E_RECT = (X0 + 14, Z12E, 7, 3)


def _cst_e(B):
    B.ap("cprocess")
    B.ticks(2)
    return B.ap("cstyles:%d,%d,%d,%d" % E_RECT)


def s12e_batched_links(B, rows):
    if not prepare_site(B, E_RECT, rows, "S12e_site_ready"):
        V.row(rows, "S12e_batched_links_merge", "UNMEASURED", "SITE", "site not ready (terrain)")
        return
    # 0.4.0 (visit 1, 2026-12-10, SITE): "Auto-link selected" links by hand, and with wireWorkIsJob on (the shipped default) a
    # hand link is Planned until a colonist strings it, so the runs never joined and the row read two run ids. The batched
    # merge under test is the instant path; the job path is sc_wire_jobs_live's. Restored in the finally.
    B.ap("set:autoLink=False")
    B.ap("set:wireWorkIsJob=False")
    try:
        built = all([B.ap("place:RM_AerialMast:Industrial:%d,%d:god" % E_A).get("success"),
                     B.ap("cline:PowerConduit:Industrial:%d,%d:%d,%d:god" % (E_A[0] + 1, Z12E, E_C[0] - 1, Z12E)).get("success"),
                     B.ap("place:RM_AerialMast:Industrial:%d,%d:god" % E_C).get("success"),
                     B.ap("place:RM_AerialMast:Modern:%d,%d:god" % E_B).get("success")])
        st0 = _cst_e(B)
        cells = ";".join("%d,%d" % c for c in (E_A, E_B, E_C))
        plan = B.ap("cmultilink:%s:plan" % cells)
        ml = B.ap("cmultilink:%s" % cells)
        if os.environ.get("GSS_PLANT_S12") == "split":   # the known-bad state: the joined mast restyled alone, two looks on one run
            _cst_e(B)
            B.ap("crestyleone:%d,%d:Futuristic" % E_B)
        st = _cst_e(B)
        census = B.ap("census")
    finally:
        B.ap("set:autoLink=True")
        B.ap("set:wireWorkIsJob=True")
    dl = st.get("defaultLook")
    every = [E_A, E_C, E_B] + [(x, Z12E) for x in range(E_A[0] + 1, E_C[0])]
    before, after = _looks_of_run(_members(st0), every, st0.get("defaultLook")), _looks_of_run(_members(st), every, dl)
    runs = {(_members(st).get(c) or {}).get("run") for c in every}
    planned = {tuple(sorted(pair)) for pair in plan.get("pairs") or []}
    linked = {tuple(sorted(pair)) for pair in ml.get("linked") or []}
    up = {(a["id"], link["other"]) for a in census.get("anchors") or []
          for link in a.get("links") or [] if link.get("state") == "Up"}
    standing = {pair for pair in planned if pair in up and pair[::-1] in up}
    staged = all(r.get("success") for r in (plan, ml, census)) and len(planned) == 2 and planned == linked == standing
    ev = {"built": built, "planPairs": plan.get("pairs"), "linked": ml.get("linked"), "standingPairs": sorted(standing),
          "looksBefore": before, "looksAfter": after, "runs": sorted(runs, key=str),
          "meaning": "PASS = two spans strung in one call onto an already-joined pair leave ONE look on the run"}
    if not (built and staged) or len(set(before)) < 2:
        V.row(rows, "S12e_batched_links_merge", "UNMEASURED", "HARNESS", ev)
    else:
        V.row(rows, "S12e_batched_links_merge", "PASS" if len(after) == 1 and len(runs) == 1 and None not in runs else "FAIL", "MOD", ev)
    B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % E_RECT, categories="All")
    B.ticks(2)


# S12d (GPT D4): outside SITE and SITE2 (z Z0+22, 2 rows clear of SITE's top at Z0+19), so neither S7's anchors nor S9e's
# SITE2 members see it. Two identical Industrial runs of 3 cells; a Modern conduit joins each at its end. The control's is
# placed and processed (cprocess) before the save; the staged one is placed and saved in ONE call (csavenow), so it is
# still pending in the written save.
Z12D = Z0 + 22
D4_RECT = (X0 + 2, Z12D - 1, 16, 3)
D4_CTRL = [(X0 + 2 + i, Z12D) for i in range(4)]        # last cell = the Modern joiner
D4_STAGED = [(X0 + 10 + i, Z12D) for i in range(4)]


def s12d_stage(B):
    """Build both D4 scenes and the control's joiner (processed). Returns the arguments for csavenow."""
    B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % D4_RECT, categories="All")
    B.call("jawa/set_terrain_batch", ops="Soil:%d,%d,%d,%d" % D4_RECT)
    B.call("jawa/set_fog", action="unfog", rect="%d,%d,%d,%d" % D4_RECT)
    ok = []
    for sc in (D4_CTRL, D4_STAGED):
        ok.append(B.ap("cline:PowerConduit:Industrial:%d,%d:%d,%d:god" % (sc[0] + sc[2])).get("success"))
    B.ap("cprocess")
    B.ticks(2)
    ok.append(B.ap("cplace:PowerConduit:Modern_Orange:%d,%d:god" % D4_CTRL[3]).get("success"))
    B.ap("cprocess")
    B.ticks(2)
    return all(ok)


def _d4_read(B):
    st = B.ap("cstyles:%d,%d,%d,%d" % D4_RECT)          # a READ: cstyles no longer processes the queue (GS-6b)
    mem, dl = _members(st), st.get("defaultLook")
    return {"ctrl": _looks_of_run(mem, D4_CTRL, dl), "ctrlCells": len([c for c in D4_CTRL if c in mem]), "staged": _looks_of_run(mem, D4_STAGED, dl),
            "stagedCells": len([c for c in D4_STAGED if c in mem]), "pending": (st.get("counters") or {}).get("pending")}


LAMP_ON = (X0 + 20, ZL)                              # S11: a Modern floor lamp placed with the master on
LAMP_OFF = (X0 + 22, ZL)                             # S11: a Modern lamp placed while the master is off


def _lamp(st, c):
    return next((l for l in st.get("lamps") or [] if (l.get("x"), l.get("z")) == c), {})


def s11_lamp_master_off(B, rows):
    """GPT pre-release D3 (owner rule: each master switch brings the vanilla art back at once). A styled floor lamp draws
    its look's art with the cords master on, the def's own art the moment it is off (stored style kept), its look again
    when it is back on; a lamp placed while the master is off stores no GSS style."""
    a = B.ap("cplace:StandingLamp:Modern:%d,%d:god" % LAMP_ON)
    on1 = _lamp(_cst(B), LAMP_ON)
    B.probe("set:enabled=False")
    try:
        b = B.ap("cplace:StandingLamp:Modern:%d,%d:god" % LAMP_OFF)
        st = _cst(B)
        off, placed_off = _lamp(st, LAMP_ON), _lamp(st, LAMP_OFF)
    finally:
        B.probe("set:enabled=True")
    on2 = _lamp(_cst(B), LAMP_ON)
    ours = lambda l: "GimmeSomeSlack" in (l.get("drawnPath") or "")
    ok = a.get("success") and ours(on1) and off.get("rawStyle") == on1.get("rawStyle") and off.get("drawnPath") and not ours(off) and \
        ours(on2) and b.get("success") and bool(placed_off) and not (placed_off.get("rawStyle") or "").startswith("StandingLamp_")
    V.row(rows, "S11_lamp_master_off_vanilla", "PASS" if ok else "FAIL", "MOD",
          {"on": on1, "off": off, "onAgain": on2, "placedOff": placed_off, "place": [a.get("success"), b.get("success")],
           "meaning": "PASS = master off: the styled lamp draws vanilla art at once (style kept), master on: its look again; a lamp built while off gets no GSS style"})


def _members(st):
    return {(m["x"], m["z"]): m for m in st.get("members") or []}


def _cst(B):
    B.ap("cprocess")
    B.ticks(2)
    return B.ap("cstyles:%d,%d,%d,%d" % SITE2)


def _piece_look_bad(st):
    """Every cord piece owned on a styled cell must print its cell's run look; returns the offenders and the count checked."""
    mem = _members(st)
    bad, n = [], 0
    for p in st.get("pieces") or []:
        m = mem.get(tuple(p["owner"]))
        if not m or not m.get("look") or not p.get("strands"):
            continue
        n += 1
        if p.get("look") != m["look"] or p.get("legacy") or p.get("strandTex") not in ((st.get("lookStrands") or {}).get(m["look"]) or []):
            bad.append((p["owner"], m["look"], p.get("look"), p.get("strandTex")))
    return bad, n


def s9_runs(B, rows, res):
    B.ap("cclearpicks")
    B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % SITE2, categories="All")
    B.call("jawa/set_terrain_batch", ops="Soil:%d,%d,%d,%d" % SITE2)
    B.call("jawa/set_fog", action="unfog", rect="%d,%d,%d,%d" % SITE2)
    V.reveal(B, SITE2)
    V.frame_fit(B, SITE2)   # S9d reads the section meshes, which regenerate only on screen (audit 2026-10-10)
    B.ticks(2)
    time.sleep(1.0)
    out = {}
    # ---- S9a: two runs in two styles
    a = B.ap("cline:PowerConduit:Industrial:%d,%d:%d,%d:god" % (RUN_A[0] + RUN_A[-1]))
    b = B.ap("cline:PowerConduit:Modern_Orange:%d,%d:%d,%d:god" % (RUN_B[0] + RUN_B[-1]))
    sw = B.ap("cplace:PowerSwitch:Modern:%d,%d:god" % SWITCH)
    st = _cst(B)
    mem = _members(st)
    ok_a = all((mem.get(c) or {}).get("rawStyle") == "PowerConduit_Industrial" for c in RUN_A)
    ok_b = all((mem.get(c) or {}).get("rawStyle") == "PowerConduit_Modern_Orange" for c in RUN_B) and (mem.get(SWITCH) or {}).get("rawStyle") == "PowerSwitch_Modern"
    runs = {(mem.get(c) or {}).get("run") for c in RUN_A} | {(mem.get(c) or {}).get("run") for c in RUN_B}
    pb, pn = _piece_look_bad(st)
    V.row(rows, "S9a_two_runs_two_styles", "PASS" if a.get("success") and b.get("success") and sw.get("success") and ok_a and ok_b and len(runs) == 2 and pn >= 2 and not pb else "FAIL", "MOD",
          {"runs": len(runs), "piecesChecked": pn, "pieceBad": pb[:6], "switchDrawn": (mem.get(SWITCH) or {}).get("drawnTex"),
           "errors": [x.get("error") for x in (a, b, sw) if not x.get("success")],
           "meaning": "PASS = each run stores its picked style on every cell (the switch adopts its Modern run) and its cords print that look"})
    # ---- S9b: a Futuristic cell bridging them -> the 6-cell Industrial run wins, the 3-cell run + switch are repainted
    br = B.ap("cplace:PowerConduit:Futuristic:%d,%d:god" % BRIDGE)
    st = _cst(B)
    mem = _members(st)
    allc = RUN_A + [BRIDGE] + RUN_B
    wrong = [(c, (mem.get(c) or {}).get("rawStyle")) for c in allc if (mem.get(c) or {}).get("rawStyle") != "PowerConduit_Industrial"]
    swr = (mem.get(SWITCH) or {}).get("rawStyle")
    msg = st.get("lastMessage") or ""
    pb, pn = _piece_look_bad(st)
    V.row(rows, "S9b_bridge_largest_wins", "PASS" if br.get("success") and not wrong and swr == "PowerSwitch_Industrial" and "Modern" in msg and "Industrial" in msg
          and len({(mem.get(c) or {}).get("run") for c in allc}) == 1 and not pb else "FAIL", "MOD",
          {"wrong": wrong, "switch": swr, "switchDrawn": (mem.get(SWITCH) or {}).get("drawnTex"), "message": msg, "counters": st.get("counters"), "pieceBad": pb[:6],
           "meaning": "PASS = bridging Industrial(6) and Modern(3) with a Futuristic cell: one run, all Industrial incl. the switch, a message naming both"})
    # ---- S9c: split by deconstruction -> both halves keep Industrial
    dc = B.ap("cdeconstruct:%d,%d" % SPLIT)
    st = _cst(B)
    mem = _members(st)
    left = [c for c in allc if c[0] < SPLIT[0]]
    right = [c for c in allc if c[0] > SPLIT[0]] + [SWITCH]
    kept = all((mem.get(c) or {}).get("look") == "Industrial" for c in left + right) and SPLIT not in mem
    two = len({(mem.get(c) or {}).get("run") for c in left}) == 1 and len({(mem.get(c) or {}).get("run") for c in right}) == 1 and \
        (mem.get(left[0]) or {}).get("run") != (mem.get(right[0]) or {}).get("run")
    V.row(rows, "S9c_split_keeps_styles", "PASS" if dc.get("success") and kept and two else "FAIL", "MOD",
          {"deconstruct": dc, "left": [(mem.get(c) or {}).get("rawStyle") for c in left], "right": [(mem.get(c) or {}).get("rawStyle") for c in right],
           "meaning": "PASS = deconstructing the middle leaves two runs, each still Industrial"})
    # ---- S9d: restyle the right half to Modern random mix; the left half is untouched; a build-mode Futuristic line
    rs = B.ap("crestyle:%d,%d:Modern_Mix" % right[1])
    sp = B.ap("cline:PowerConduit:Modern_Mix:%d,%d:%d,%d:god" % (MIX_SPUR[0] + MIX_SPUR[-1]))
    fl = B.ap("cline:PowerConduit:Futuristic:%d,%d:%d,%d:build" % (LINE_F[0] + LINE_F[-1]))
    fb = B.ap("cfinishbuild")
    B.ticks(3)
    st = _cst(B)
    mem = _members(st)
    r_ok = all((mem.get(c) or {}).get("rawStyle") == ("PowerSwitch_Modern" if c == SWITCH else "PowerConduit_Modern_Mix") for c in right)
    l_ok = all((mem.get(c) or {}).get("rawStyle") == "PowerConduit_Industrial" for c in left)
    f_ok = all((mem.get(c) or {}).get("rawStyle") == "PowerConduit_Futuristic" for c in LINE_F)
    pb, pn = _piece_look_bad(st)
    # owner round 5 (2026-10-04, station 5): "Each run from one node to another stays a single color, but it varies through
    # the whole nodal array" -- REVERTS round 4's colour change along a cord. Each mix piece prints ONE strand colour; the
    # pieces of the mix run (with the spur: >= 3 pieces around a T node) show >= 2 colours between them
    mix_cells = set(right) | set(MIX_SPUR)
    right_pieces = [p for p in st.get("pieces") or [] if tuple(p["owner"]) in mix_cells and p.get("strands")]
    piece_tex = [p.get("strandTex") for p in right_pieces if p.get("mix")]
    right_tex = set(t for t in piece_tex if t)
    uniform = all(len(p.get("mixTex") or []) == 1 and p["mixTex"][0] == p.get("strandTex") for p in right_pieces if p.get("mix"))
    mix_flag = all(p.get("mix") for p in right_pieces if (mem.get(tuple(p["owner"])) or {}).get("def") != "PowerSwitch")
    sp_ok = all((mem.get(c) or {}).get("rawStyle") == "PowerConduit_Modern_Mix" for c in MIX_SPUR)
    printed = st.get("printedTex") or {}
    unprinted = sorted({p.get("strandTex") for p in st.get("pieces") or [] if p.get("strands")} - set(printed))
    # LEARNED live 2026-10-04: a straight run is ONE cord piece; this scene has the left Industrial half, the mix pieces and
    # the Futuristic line
    mixed_ok = len(piece_tex) >= 3 and len([t for t in right_tex if t.startswith("Strand_")]) >= 2 and uniform and mix_flag and sp_ok and \
        all(t in printed for t in right_tex)
    # far zoom: every mix piece colour also has its LOD mesh (the LOD strand is the piece's own single colour)
    lod_on = any(k.endswith("(lod)") for k in printed)
    lod_missing = sorted(t for t in right_tex if (t + "(lod)") not in printed) if lod_on else []
    mixed_ok = mixed_ok and not lod_missing
    V.row(rows, "S9d_restyle_and_materials", "PASS" if rs.get("success") and r_ok and l_ok and f_ok and pn >= 3 and not pb and not unprinted and mixed_ok else "FAIL", "MOD",
          {"restyle": rs, "build": {"line": fl.get("success"), "finish": fb}, "rightColours": sorted(x for x in right_tex if x), "pieceBad": pb[:6],
           "unprintedStrands": unprinted, "printedTex": printed, "switchDrawn": (mem.get(SWITCH) or {}).get("drawnTex"),
           "mixPieceTex": piece_tex, "spur": sp.get("success"),
           "conds": {"restyle": bool(rs.get("success")), "right": r_ok, "left": l_ok, "futuristic": f_ok, "piecesChecked": pn, "mixPieces": len(piece_tex),
                     "eachPieceOneColour": uniform, "spurMix": sp_ok, "mixed": mixed_ok, "lodMissing": lod_missing},
           "meaning": "PASS = Restyle repaints only its own run (Mix; switch Modern); each mix piece node to node is ONE colour and the run's >= 3 pieces show >= 2 colours (round 5), build mode keeps Futuristic, every piece prints its run's look and the section meshes hold every piece's strand"})
    out["st"] = st
    res["stage2_before"] = st
    return out


def s10_legacy(B, rows, res):
    before = _cst(B)
    mat0 = (before.get("counters") or {}).get("materialised")
    bb = B.call("jawa/build_batch", ops=";".join("PowerConduit:%d,%d" % c for c in LEGACY), faction="player", wipeExisting=False)
    B.ticks(3)
    st = _cst(B)
    mem = _members(st)
    raw = [(mem.get(c) or {}).get("rawStyle") for c in LEGACY]
    leg = [p for p in st.get("pieces") or [] if p["owner"][1] == ZL]
    same = [p for p in leg if p.get("legacy") and p.get("legacySameMaterials")]
    dl = st.get("defaultLook")
    in_default = all(p.get("strandTex") in ((st.get("lookStrands") or {}).get(dl) or []) for p in leg if p.get("strands"))
    V.row(rows, "S10_legacy_default_materials", "PASS" if bb.get("success") and isinstance(mat0, int) and len(mem.keys() & set(LEGACY)) == len(LEGACY) and all(r is None for r in raw) and leg and len(same) == len(leg)
          and in_default and (st.get("counters") or {}).get("materialised") == mat0 else "FAIL", "MOD",
          {"build": bb.get("success"), "rawStyles": raw, "pieces": len(leg), "sameMaterials": len(same), "defaultLook": dl, "defaultKey": st.get("defaultKey"),
           "materialisedBefore": mat0, "materialisedAfter": (st.get("counters") or {}).get("materialised"),
           "meaning": "PASS = an unstyled line stores nothing, processing writes nothing, and every piece chooses the SAME Material objects as the pre-stage-2 default-look set (older saves look unchanged)"})
    return {"st": st}


def _s9_snap(st):
    return (sorted((m["x"], m["z"], m["def"], m.get("rawStyle")) for m in st.get("members") or []),
            sorted((tuple(p["owner"]), p.get("key"), p.get("g"), p.get("strandTex"), p.get("legacy")) for p in st.get("pieces") or []))


def s9_before_state(s9, s10, pre_save=None):
    """S9e's baseline: the read taken just before the save. The stage-2 reads (s10, s9) pre-date s12's D1/D7 builds inside
    SITE2, so comparing against them reported those builds as 'changed by the load' (review 9.1)."""
    return pre_save if pre_save is not None else s10.get("st") or s9.get("st") or {}


def s9_after_load(B, rows, s9, s10, pre_save=None):
    before = s9_before_state(s9, s10, pre_save)
    st = {}
    t0 = time.time()
    while time.time() - t0 < 12.0:
        st = _cst(B)
        if len(st.get("members") or []) >= len(before.get("members") or []):
            break
        B.ticks(10)
        time.sleep(1.0)
    a, b = _s9_snap(before), _s9_snap(st)
    V.row(rows, "S9e_runs_save_load", "PASS" if a == b and a[0] else "FAIL", "MOD",
          {"members": len(a[0]), "pieces": len(a[1]), "membersDiffer": [x for x in a[0] if x not in b[0]][:6], "piecesDiffer": [x for x in a[1] if x not in b[1]][:6],
           "meaning": "PASS = after save/load every cell's stored style and every piece's material index and strand texture are identical (legacy cells still store nothing)"})


def _snapshot(st):
    return sorted((a["x"], a["z"], a.get("rawStyle"), a.get("graphicPath"), tuple(sorted((s.get("look"), s.get("spanTex"), s.get("width")) for s in a.get("spans") or [])))
                  for a in st.get("anchors") or [])


def after_load_checks(B, rows, saved, s9, s10, pre_save, d4_built):
    if saved.get("load_completed") is True:
        s9_after_load(B, rows, s9, s10, pre_save)
        s12d_after_load(B, rows, d4_built)
    else:
        for rid in ("S9e_runs_save_load", "S12d_D4_pending_queue_save"):
            V.row(rows, rid, "UNMEASURED", "HARNESS", "save/load did not complete; current map is not an after-load observation")


def _save_load(B, rows, name, before_st, stage=False):
    """stage=True: the save is written by csavenow (S12d), which places the D4 Modern joiner and saves in ONE call."""
    _D4_SAVE.clear()                        # review: never read a previous run's staging
    before = V._saves_stat()
    if name + ".rws" in before:
        V.row(rows, "S7_save_load_styles", "FAIL", "HARNESS", "%s.rws exists" % name)
        return {"load_completed": False}
    if stage:
        sv = B.ap("csavenow:PowerConduit:Modern_Orange:%d,%d:%s" % (D4_STAGED[3] + (name,)), wait_s=120.0)
        _D4_SAVE.clear()
        _D4_SAVE.update({k: sv.get(k) for k in ("success", "error", "pendingAtSave", "saved")})
        _D4_SAVE["before"] = _d4_read(B)        # the live session after the save (the queue drains on the next frame)
        if not sv.get("saved"):
            B.call("rimworld/save_game", saveName=name)
    else:
        B.call("rimworld/save_game", saveName=name)
    V._wait_saved(name)
    after = V._saves_stat()
    new = sorted(set(after) - set(before))
    changed = sorted(n for n in before if n in after and after[n] != before[n])
    if new != [name + ".rws"] or changed:
        V.row(rows, "S7_save_load_styles", "FAIL", "HARNESS", {"new": new, "changed": changed})
        return {"load_completed": False}
    load = B.call("rimworld/load_game", saveName=name)
    if load.get("success") is not True:
        V.row(rows, "S7_save_load_styles", "FAIL", "HARNESS", {"loadRefused": load})
        return {"load_completed": False}
    ok, waited = V._wait_playing(B)
    if not ok:
        V.row(rows, "S7_save_load_styles", "FAIL", "SITE", {"state": waited})
        return {"load_completed": False}
    B.call("rimworld/frame_cell_rect", x=SITE[0], z=SITE[1], width=SITE[2], height=SITE[3], paddingCells=1)
    st, t0 = {}, time.time()
    while time.time() - t0 < 12.0:          # anchors register a little after load (validation_aerial LEARNED)
        B.ticks(10)
        time.sleep(1.0)
        st = B.ap("styles")
        if len(st.get("anchors") or []) >= len(before_st.get("anchors") or []):
            break
    a, b = _snapshot(before_st), _snapshot(st)
    V.row(rows, "S7_save_load_styles", "PASS" if a == b and a else "FAIL", "MOD",
          {"anchors": len(a), "differs": [x for x in a if x not in b][:4], "loadSeconds": waited})
    return dict(st, load_completed=True)


_D4_SAVE = {}


def s12d_after_load(B, rows, built):
    sv = dict(_D4_SAVE)
    if not sv:
        V.row(rows, "S12d_D4_pending_queue_save", "UNMEASURED", "HARNESS", "the save/load did not reach the csavenow step")
        return
    rd, t0 = {}, time.time()
    while time.time() - t0 < 12.0:
        rd = _d4_read(B)
        if rd["stagedCells"] >= 4:
            break
        B.ticks(10)
        time.sleep(1.0)
    ev = {"built": built, "csavenow": {k: sv.get(k) for k in ("success", "error", "pendingAtSave", "saved")}, "liveAfterSave": sv.get("before"),
          "afterLoad": rd,
          "meaning": "PASS = a member saved while still in the run rule's pending queue reads, after reload, ONE look on its run and the "
                     "same looks as the control processed before the save (D4 refuted); FAIL = the pending resolution was lost (D4 confirmed)"}
    if not (built and sv.get("saved")):
        V.row(rows, "S12d_D4_pending_queue_save", "FAIL", "HARNESS", ev)
    elif not sv.get("pendingAtSave"):
        V.row(rows, "S12d_D4_pending_queue_save", "UNMEASURED", "HARNESS", dict(ev, why="nothing was pending when the save was written"))
    elif rd.get("stagedCells") != 4 or rd.get("ctrlCells") != 4 or not rd.get("ctrl"):
        V.row(rows, "S12d_D4_pending_queue_save", "FAIL", "HARNESS", dict(ev, why="the D4 cells did not all read back after the load"))
    else:
        V.row(rows, "S12d_D4_pending_queue_save", "PASS" if len(rd["staged"]) == 1 and rd["staged"] == rd["ctrl"] else "FAIL", "MOD", ev)
    B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % D4_RECT, categories="All")


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--save", default=None, metavar="NAME", help="also save and reload as NAME (a NEW save file)")
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    if a.offline:
        rows = []
        s0_offline(rows)
        return 0 if all(r["status"] == "PASS" for r in rows) else 1
    if not a.live:
        ap.print_help()
        return 2
    res = run_live(a)
    os.makedirs(os.path.join(HERE, "northstar"), exist_ok=True)
    out = a.out or os.path.join(HERE, "northstar", "validation_style_%s_%s.json" % (res["mode"], time.strftime("%Y%m%dT%H%M%S")))
    with open(out, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1, default=str)
    t = {}
    for r in res["rows"]:
        t[r["status"]] = t.get(r["status"], 0) + 1
    print("style %s: %s -> %s" % (res["mode"], t, out))
    return 0 if not res.get("aborted") and not t.get("FAIL") else 1


if __name__ == "__main__":
    sys.exit(main())
