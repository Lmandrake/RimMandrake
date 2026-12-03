#!/usr/bin/env python3
"""skin_tint_live.py -- do the Togruta and Dathomirian heads and the Togruta montrals take the pawn's skin colour in game?

Item SPECIES_HEADS_REDRAW_GREY_FOR_TINT (def change c6577a4d22): the heads under RimMandrake_TogrutaHeadBase and
RimMandrake_DathomirianHeadBase no longer ask Tabula Rasa for useSkinShader=false + CutoutComplex with _m masks, and the
gene RSW_TogrutaMontrals draws colorType Skin with the skin shader. This reads what the running game draws.

  1. stage_xenotype_grid.py spawns two stripped, drafted, south-facing pawns each of RSW_RimMandrakeTogruta and
     RSW_RimMandrakeDathomirian (subjects = the pawns new since the call);
  2. per species, the first pawn gets xenogene Skin_Blue, the second Skin_Orange (vanilla Biotech skin genes; a xenogene
     overrides the inheritable xenotype's endogene skin), so each species shows two clearly different skins;
  3. after a few ticks with the camera on them, per pawn: jawa/pawn_render_nodes (each draw request's material shader)
     and jawa/read_paths (story skin colour; per request node.primaryGraphic.path and .color -- the colour MaterialPool
     gives the material);
  4. a framed screenshot and one 256 px south portrait per pawn, copied to D:\\ClaudeWork\\rimmandrake\\Transient\\species_tint_<ts>.

The reference is the pawn's own BODY draw request: vanilla draws the body with the skin shader and the skin colour, so
it is also the sanity probe (a body that reads no "Skin" shader, or two skins that do not differ, is an instrument that
cannot see: UNMEASURED). Per species, PASS needs every head request (graphic path under Heads/<Species>/) to use the
body's shader (never CutoutComplex) and the body's colour, and the two pawns' head colours to differ. Item 2: every
Togruta carries RSW_TogrutaMontrals and draws a Headbone/Montrals request with the body's shader and colour.
A planted fault (the old Tabula Rasa extension back) reads head shader Custom/CutoutComplex != the body's skin shader,
and the head colour stays at the graphic's own colour while the body's changes: FAIL.

Exit 0 PASS, 1 FAIL, 2 UNMEASURED. Every verdict prints its worst value, its limit and the cases read.
    python.exe src/RimStarWars/StarWarsRaces/skin_tint_live.py --live     (the bridge binds Windows loopback)
    python3   src/RimStarWars/StarWarsRaces/skin_tint_live.py --selftest
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
NEEDED_MODS = ("mandrake.rsw.starwarsraces", "neronix17.toolbox")
SPECIES = {"Togruta": "RSW_RimMandrakeTogruta", "Dathomirian": "RSW_RimMandrakeDathomirian"}
FORCED = ("Skin_Blue", "Skin_Orange")       # vanilla Biotech skin genes, read from Core/Biotech GeneDefs
MONTRALS_GENE = "RSW_TogrutaMontrals"
MONTRALS_PATH = "Headbone/Montrals"
# Our own rule, not the owner's: the colour travels as floats from the pawn to the graphic unchanged (MaterialPool copies
# it), so a head that follows the skin reads ~0 difference; 0.02 (~5/255) is headroom for rounding only.
TOL = 0.02
# Our own rule: "two clearly different skin colours" = some channel differs by at least 0.2 (~51/255). Skin_Blue and
# Skin_Orange differ by far more; a smaller difference means the forcing did not take, and nothing can be judged.
SKIN_MIN = 0.2
for _s in (sys.stdout, sys.stderr):      # the lane's pipe is cp1252 on Windows; the staging log carries emoji (measured)
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
WORK = os.environ.get("RM_CLAUDEWORK", r"D:\ClaudeWork\rimmandrake" if os.name == "nt" else "/mnt/d/ClaudeWork/rimmandrake")


def color(v):
    """A read_paths Color leaf ("r,g,b,a", a dict or a list) -> (r, g, b, a) floats, or None."""
    if isinstance(v, dict):
        v = [v.get(k) for k in ("r", "g", "b", "a")]
    if isinstance(v, str):
        v = v.strip("() ").replace("RGBA", "").strip("() ").split(",")
    try:
        t = tuple(float(x) for x in v)
    except (TypeError, ValueError):
        return None
    return t if len(t) in (3, 4) else None


def diff(a, b):
    """Largest RGB channel difference (alpha ignored); None when either is unread."""
    if a is None or b is None:
        return None
    return max(abs(a[i] - b[i]) for i in range(3))


def species_of(path):
    for s in SPECIES:
        if ("Heads/%s/" % s) in (path or ""):
            return s
    return None


def judge(subjects):
    """subjects: [{id, species, forced, genes[], skin, requests: [{path, shader, color}]}] -> (code, lines, worst)."""
    lines, unmeasured, fails = [], [], []
    worst = {"head_dev": 0.0, "montrals_dev": 0.0, "skin_gap_min": None, "head_gap_min": None, "heads": 0, "montrals": 0}
    for s in subjects:
        body = [r for r in s.get("requests") or [] if r.get("tag") == "Body" and r.get("shader")]
        s["body"] = body[0] if body else None
        b = s["body"]
        if not b or "Skin" not in (b.get("shader") or "") or color(b.get("color")) is None:
            unmeasured.append("%s: body request unread or not skin-shaded (%s): the instrument cannot see the skin draw"
                              % (s.get("id"), b and (b.get("shader"), b.get("color"))))
    for sp in SPECIES:
        mine = [s for s in subjects if s.get("species") == sp and s.get("body")]
        if len(mine) < 2:
            unmeasured.append("%s: %d subjects read, 2 needed" % (sp, len(mine)))
            continue
        bodies = [color((s.get("body") or {}).get("color")) for s in mine[:2]]
        gap = diff(*bodies)
        if gap is None or gap < SKIN_MIN:
            unmeasured.append("%s: the two body colours differ by %s < %.2f: the forced skins did not take" % (sp, gap, SKIN_MIN))
            continue
        worst["skin_gap_min"] = gap if worst["skin_gap_min"] is None else min(worst["skin_gap_min"], gap)
        head_cols = []
        for s in mine[:2]:
            b = s["body"]
            heads = [r for r in s.get("requests") or [] if species_of(r.get("path")) == sp and r.get("shader")]
            if not heads:
                fails.append("item1 %s %s: no drawn request under Heads/%s/" % (sp, s.get("id"), sp))
                continue
            for h in heads:
                worst["heads"] += 1
                dev = diff(color(h.get("color")), color(b.get("color")))
                if h.get("shader") != b.get("shader") or "CutoutComplex" in (h.get("shader") or ""):
                    fails.append("item1 %s %s: head shader %s, body (skin) shader %s" % (sp, s.get("id"), h.get("shader"), b.get("shader")))
                if dev is None or dev > TOL:
                    fails.append("item1 %s %s: head colour %s vs body colour %s: diff %s > %.2f"
                                 % (sp, s.get("id"), h.get("color"), b.get("color"), dev, TOL))
                else:
                    worst["head_dev"] = max(worst["head_dev"], dev)
            head_cols.append(color(heads[0].get("color")))
        if len(head_cols) == 2:
            hg = diff(*head_cols)
            worst["head_gap_min"] = hg if worst["head_gap_min"] is None else min(worst["head_gap_min"], hg or 0.0)
            if hg is None or hg < SKIN_MIN - 2 * TOL:
                fails.append("item1 %s: the two head colours differ by %s, the skins by %.3f" % (sp, hg, gap))
    for s in subjects:
        if s.get("species") != "Togruta" or not s.get("body"):
            continue
        if MONTRALS_GENE not in (s.get("genes") or []):
            fails.append("item2 %s: gene %s not on the pawn (genes %d read)" % (s.get("id"), MONTRALS_GENE, len(s.get("genes") or [])))
        mons = [r for r in s.get("requests") or [] if MONTRALS_PATH in (r.get("path") or "") and r.get("shader")]
        if not mons:
            fails.append("item2 %s: no drawn request with graphic path under %s" % (s.get("id"), MONTRALS_PATH))
        for m in mons:
            worst["montrals"] += 1
            dev = diff(color(m.get("color")), color(s["body"].get("color")))
            if m.get("shader") != s["body"].get("shader"):
                fails.append("item2 %s: montrals shader %s, body (skin) shader %s" % (s.get("id"), m.get("shader"), s["body"].get("shader")))
            if dev is None or dev > TOL:
                fails.append("item2 %s: montrals colour %s vs body %s: diff %s > %.2f" % (s.get("id"), m.get("color"), s["body"].get("color"), dev, TOL))
            else:
                worst["montrals_dev"] = max(worst["montrals_dev"], dev)
    code = 2 if unmeasured else (1 if fails else 0)
    lines += ["UNMEASURED " + u for u in unmeasured] + ["FAIL " + f for f in fails]
    lines.append("worst head colour diff %.4f (limit %.2f) over %d head requests; worst montrals diff %.4f (limit %.2f) over %d "
                 "montrals requests; smallest skin gap %s, smallest head gap %s (limit %.2f); %d subjects"
                 % (worst["head_dev"], TOL, worst["heads"], worst["montrals_dev"], TOL, worst["montrals"],
                    worst["skin_gap_min"], worst["head_gap_min"], SKIN_MIN, len(subjects)))
    return code, lines, worst


def win_path(p):
    if os.name == "nt":
        return p
    return subprocess.run(["wslpath", "-w", p], capture_output=True, text=True, check=True).stdout.strip()


def run_live(out_dir, log=print):
    sys.path.insert(0, UTILS)
    import validation_core as vc
    import live_def_check
    B = vc.Bridge()
    running = live_def_check.running_ids(B.call("jawa/running_mods", details=False, assembly=""))
    gap = [m for m in NEEDED_MODS if m not in {str(x).lower() for x in (running or ())}]
    if gap:
        return 2, ["UNMEASURED: not running: %s" % ", ".join(gap)], []
    before = {p.get("id") for p in (B.call("jawa/list_pawns").get("pawns") or [])}
    stage = [sys.executable, os.path.join(UTILS, "stage_xenotype_grid.py"), "--xenotypes", ",".join(SPECIES.values()),
             "--per", "2", "--cols", "2", "--spread", "4", "--shot", "species_tint_grid"]
    rc_ = subprocess.run(stage, timeout=300, capture_output=True, text=True, encoding="utf-8", errors="replace",
                         env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    log("staging exit %d: %s" % (rc_.returncode, (rc_.stdout or "").strip().splitlines()[-3:]))
    if rc_.returncode != 0:
        return 2, ["UNMEASURED: staging exited %d: %s" % (rc_.returncode, (rc_.stderr or rc_.stdout or "")[-300:])], []
    pawns = [p for p in (B.call("jawa/list_pawns").get("pawns") or []) if p.get("id") not in before and not p.get("dead")]
    subjects = []
    for sp, xeno in SPECIES.items():
        for i, p in enumerate([p for p in pawns if p.get("xenotype") == xeno][:2]):
            g = B.call("jawa/pawn_genes", pawn=str(p["id"]), action="add", gene=FORCED[i], xenogene=True)
            subjects.append({"id": p["id"], "species": sp, "forced": FORCED[i], "cell": [p.get("x"), p.get("z")],
                             "gene_add": bool(g.get("success")), "gene_msg": None if g.get("success") else str(g)[:200]})
    if not subjects:
        return 2, ["UNMEASURED: no new Togruta or Dathomirian pawn after staging (%d new pawns)" % len(pawns)], []
    ids = ",".join(str(s["id"]) for s in subjects)
    B.call("rimworld/step_game_ticks", ticks=60)
    B.call("jawa/set_pawn_rotation", pawnId=ids, dir="south")
    xs, zs = [s["cell"][0] for s in subjects], [s["cell"][1] for s in subjects]
    B.call("rimworld/frame_cell_rect", x=min(xs) - 1, z=min(zs) - 1, width=max(xs) - min(xs) + 3,
           height=max(zs) - min(zs) + 3, paddingCells=0)
    B.call("jawa/clear_ui")
    time.sleep(1.0)                                       # let frames draw: the requests are the last frame's
    for s in subjects:
        pid = str(s["id"])
        rn = B.call("jawa/pawn_render_nodes", pawnId=pid)
        reqs = rn.get("requests") or []
        s["drawPath"], s["cameraRootSize"] = rn.get("drawPath"), rn.get("cameraRootSize")
        gl = B.call("jawa/pawn_genes", pawn=pid, action="list")
        s["genes"] = [x if isinstance(x, str) else (x or {}).get("defName") for x in
                      (gl.get("endogenes") or []) + (gl.get("xenogenes") or [])]
        pg = (B.call("jawa/pawn_get", pawn=pid).get("pawns") or [{}])[0]
        s["headType"], s["xenotype"] = pg.get("headType"), pg.get("xenotype")
        base = "drawer.renderer.renderTree.drawRequests[%d].node.%s"
        reads = [{"of": "thing:" + pid, "path": p} for p in ("story.skinColorOverride", "story.skinColorBase")]
        for i in range(len(reqs)):
            reads += [{"of": "thing:" + pid, "path": base % (i, f)}
                      for f in ("primaryGraphic.path", "primaryGraphic.color", "props.tagDef.defName")]
        vals = B.call("jawa/read_paths", reads=json.dumps(reads)).get("values") or []
        v = {(x.get("path")): (x.get("v") if x.get("state") == "ok" else None) for x in vals}
        s["skin"] = v.get("story.skinColorOverride") or v.get("story.skinColorBase")
        s["requests"] = []
        for i, q in enumerate(reqs):
            tag_read = v.get(base % (i, "props.tagDef.defName"))
            s["requests"].append({"i": i, "node": q.get("node"), "tag": q.get("tag"), "material": q.get("material"),
                                  "shader": q.get("shader"), "path": v.get(base % (i, "primaryGraphic.path")),
                                  "color": v.get(base % (i, "primaryGraphic.color")),
                                  "aligned": tag_read == q.get("tag")})
        s["misaligned"] = sum(1 for r in s["requests"] if not r["aligned"])
    os.makedirs(out_dir, exist_ok=True)
    t_shot = time.time() - 1.0      # 1 s slack for the filesystem's mtime rounding (a fact of NTFS/drvfs, not a bar)
    shot = B.call("jawa/take_screenshot", fileName="species_tint_close")
    src = shot.get("filePath")
    # The game writes the PNG at end of frame, after the call returns; the same name from an earlier run sat there and
    # was copied as this run's capture once (job J20261203T041612Z-335732 copied job 2's old-def shot). Copy only a file
    # newer than the call whose size has settled; 20 s bounds the wait (the shot landed within ~1 s on SteveDesktop).
    fresh, last = False, -1
    for _ in range(40):
        if src and os.path.isfile(src) and os.path.getmtime(src) >= t_shot:
            size = os.path.getsize(src)
            if size == last and size > 0:
                fresh = True
                break
            last = size
        time.sleep(0.5)
    if fresh:
        shutil.copy2(src, os.path.join(out_dir, "species_tint_close.png"))
    else:
        src = "NOT COPIED (no fresh file at %s within 20 s)" % src
    for s in subjects:
        name = "portrait_%s_%s_%s.png" % (s["species"], s["forced"], s["id"])
        B.call("jawa/pawn_portrait", pawn=str(s["id"]), path=os.path.join(win_path(out_dir), name), width=256, height=256,
               rotation="south", renderHeadgear=False, forceDirty=True)
    code, lines, worst = judge(subjects)
    bad = [s["id"] for s in subjects if s.get("misaligned")]
    if bad:       # the two tools must name the same request at each index, or a colour is pinned to the wrong shader
        code, lines = 2, lines + ["UNMEASURED request index misaligned between pawn_render_nodes and read_paths on %s" % bad]
    lines.append("shot %s; drawPaths %s" % (src, sorted({str(s.get("drawPath")) for s in subjects})))
    return code, lines, subjects


def selftest():
    def req(tag, path, shader, col):
        return {"tag": tag, "path": path, "shader": shader, "color": col}

    def pawn(sp, skin, head_shader="Custom/CutoutSkin", head_col=None, montrals=True, gene=True):
        body = req("Body", "Things/Pawn/Humanlike/Bodies/Naked_Male", "Custom/CutoutSkin", skin)
        head = req("Head", "RimMandrakeSW/OR/Things/Pawn/Humanlike/Heads/%s/Female0" % sp, head_shader, head_col or skin)
        rs = [body, head]
        if sp == "Togruta" and montrals:
            rs.append(req(None, "RimMandrakeSW/OR/OuterRim/Genes/Headbone/Montrals", "Custom/CutoutSkin", skin))
        return {"id": sp + skin, "species": sp, "genes": [MONTRALS_GENE] if gene else [], "requests": rs}
    blue, orange = "0.2,0.3,0.9,1", "0.9,0.5,0.1,1"
    good = [pawn("Togruta", blue), pawn("Togruta", orange), pawn("Dathomirian", blue), pawn("Dathomirian", orange)]
    assert judge(good)[0] == 0, judge(good)[1]
    # planted fault: the old extension back -- CutoutComplex head with its own fixed colour
    old = [pawn("Togruta", blue, "Custom/CutoutComplex", "1,1,1,1"), pawn("Togruta", orange, "Custom/CutoutComplex", "1,1,1,1")]
    assert judge(old + good[2:])[0] == 1
    assert judge([pawn("Togruta", blue, head_col="0.5,0.5,0.5,1")] + good[1:])[0] == 1        # skin shader, colour not following
    assert judge([pawn("Togruta", blue, montrals=False)] + good[1:])[0] == 1                 # no montrals drawn
    assert judge([pawn("Togruta", blue, gene=False)] + good[1:])[0] == 1                      # gene missing
    mon_bad = pawn("Togruta", blue)
    mon_bad["requests"][2]["shader"] = "Custom/CutoutComplex"
    assert judge([mon_bad] + good[1:])[0] == 1
    assert judge([pawn("Togruta", blue), pawn("Togruta", blue)] + good[2:])[0] == 2          # forcing did not take
    assert judge(good[1:])[0] == 2                                                           # one subject short
    blind = pawn("Dathomirian", orange)
    blind["requests"][0]["shader"] = "Custom/Cutout"
    assert judge(good[:3] + [blind])[0] == 2                                                 # body not skin-shaded
    nohead = pawn("Dathomirian", orange)
    nohead["requests"][1]["path"] = "Things/Pawn/Humanlike/Heads/Male/Male_Average_Normal"
    assert judge(good[:3] + [nohead])[0] == 1                                                # vanilla head drawn
    assert color("0.1,0.2,0.3,1") == (0.1, 0.2, 0.3, 1.0) and color({"r": 1, "g": 0, "b": 0, "a": 1}) == (1.0, 0.0, 0.0, 1.0)
    assert color("RGBA(0.100, 0.200, 0.300, 1.000)") == (0.1, 0.2, 0.3, 1.0) and color(None) is None
    print("selftest PASS: 10 planted cases judged (1 pass, 6 fail, 3 unmeasured), 4 colour parses")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest or not a.live:
        return selftest()
    out = os.path.join(WORK, "Transient", "species_tint_%s" % time.strftime("%Y%m%d_%H%M%S"))
    try:
        code, lines, rows = run_live(out)
    except Exception as e:  # noqa: BLE001
        code, lines, rows = 2, ["UNMEASURED: %s: %s" % (type(e).__name__, str(e)[:300])], []
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "results.json"), "w", encoding="utf-8") as fh:
        json.dump({"exit": code, "verdict": lines, "subjects": rows}, fh, indent=1)
    for ln in lines:
        print(ln)
    for s in rows:
        hd = [(r.get("shader"), r.get("color")) for r in s.get("requests") or [] if species_of(r.get("path"))]
        mo = [(r.get("shader"), r.get("color")) for r in s.get("requests") or [] if MONTRALS_PATH in (r.get("path") or "")]
        print("  %s %s +%s skin=%s body=%s head=%s montrals=%s headType=%s" % (
            s.get("id"), s.get("species"), s.get("forced"), s.get("skin"),
            (s.get("body") or {}).get("shader"), hd, mo, s.get("headType")))
    print("%s: %d subjects; results %s" % (["PASS", "FAIL", "UNMEASURED"][code], len(rows), os.path.join(out, "results.json")))
    return code


if __name__ == "__main__":
    sys.exit(main())
