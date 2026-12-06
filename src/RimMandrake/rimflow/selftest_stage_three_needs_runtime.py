#!/usr/bin/env python3
"""selftest_stage_three_needs_runtime.py: the Stage 3 exit refuses a mod with no loadable game-side build, and the
Dispatch step's Stage 3 run is told to build the mod itself (item RIMMANDRAKE_FIX_STAGE_THREE_EXIT_PASSES_WITH_NO_RUNTIME).

Ignition 0.1.0 (2026-12-02): the Stage 3 run built kernels, settings and 19 scenes, all UNRUN because the mod had no
DLL; the exit passed by program and the mod went to the blind round with nothing a game could load. Cases:

  T_GAME_BUILD_READING    maturation.game_build reads a source folder: a C# project that builds into the mod's
                          Assemblies with no DLL there is no build; with the DLL it is; a content mod with Defs or Patches
                          XML is; About.xml alone, or no folder in any tier, is not.
  T_EXIT_REFUSES          evaluate(offline_build -> blind_challenge) refuses `game_side_build` and names the missing
                          piece; the same mod with its DLL passes that clause.
  T_OWED_IS_BUILD         build_facts reads the refusal as build work (owed "build", "game_side_build" in refused_ids),
                          so the Dispatch step launches a Stage 3 run on it instead of moving it.
  T_BRIEF_BUILDS_THE_MOD  the Stage 3 brief tells the run to build the mod (code, defs, DLL) with its checks, and keeps
                          the report-card rule (the same run goes on across the cards); the Dispatch item title says so.
  T_CARD_REREAD           report_cards.reread_met on the Offline build card reads not met while the build is missing.

Offline, no tokens, a scratch root per case."""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
os.environ.setdefault("RM_REFUSAL_DIR", tempfile.mkdtemp(prefix="st3_ref_"))
os.environ.setdefault("RM_OPS_WATCH_DIR", tempfile.mkdtemp(prefix="st3_ops_"))
os.environ.setdefault("RM_DISPATCHER_STATE", tempfile.mkdtemp(prefix="st3_disp_"))

import maturation as M  # noqa: E402

FAILS = []
MOD = "Ignition"
CSPROJ = ('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputPath>..\\Assemblies\\</OutputPath>'
          '</PropertyGroup></Project>\n')


def ok(cond, what):
    print("%s  %s" % ("PASS" if cond else "FAIL", what))
    if not cond:
        FAILS.append(what)


def write(root, rel, text="x"):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


def code_mod(root, mod=MOD, dll=False, tier="RimMandrake"):
    """A mod folder like Ignition's on 2026-12-02: About.xml, a C# project that builds into ../Assemblies, no Defs."""
    d = "src/%s/%s" % (tier, mod)
    write(root, d + "/About/About.xml", "<ModMetaData><packageId>mandrake.rm.x</packageId></ModMetaData>\n")
    write(root, d + "/Source/RM_X.csproj", CSPROJ)
    write(root, d + "/Source/SelfTest/RM_X.SelfTest.csproj", '<Project Sdk="Microsoft.NET.Sdk"></Project>\n')
    write(root, d + "/Source/RM_XMod.cs", "class X {}\n")
    if dll:
        write(root, d + "/Assemblies/RM_X.dll", "MZ")


def concept_root(stage="offline_build"):
    """A scratch root holding the repo's Ignition concept (its table normalized to 0 bars not runnable), its record at `stage`."""
    root = tempfile.mkdtemp(prefix="st3_")
    shutil.copytree(os.path.join(REPO, "design", "concepts", MOD), os.path.join(root, "design", "concepts", MOD))
    cdir = os.path.join(root, "design", "concepts", MOD)
    rp = os.path.join(cdir, M.RECORD)
    rec = json.load(open(rp))
    rec["stage"] = stage
    rec["cycles"] = {}      # the record as it stood at Stage 3: no blind round opened yet (one_round reads it)
    with open(rp, "w") as f:
        json.dump(rec, f)
    # Isolate the fixture from an open next version's newly-named unbuilt bars so Stage 3 exit tests read only game_side_build/mod_built.
    tp = os.path.join(cdir, "version", "test_table.json")
    tt = json.load(open(tp))
    tt["version"] = rec["version"]
    for b in tt.get("bars") or []:
        b["every_decider_runnable_today"] = True
        b["any_test_runnable_today"] = True
        b["any_decider_runnable_today"] = True
        b["offline_decides"] = []
    with open(tp, "w") as f:
        json.dump(tt, f)
    lp = os.path.join(cdir, "version", "locked_bars.json")
    lb = json.load(open(lp))
    lb["version"] = rec["version"]
    lb["ids"] = [b["id"] for b in tt.get("bars") or []]
    with open(lp, "w") as f:
        json.dump(lb, f)
    return root


def t_game_build_reading():
    r = tempfile.mkdtemp(prefix="st3_gb_")
    try:
        g = M.game_build(r, MOD)
        ok(g["state"] == "none" and "no source folder" in g["why"], "no folder in any tier is no build (%s)" % g)
        code_mod(r)
        g = M.game_build(r, MOD)
        ok(g["state"] == "none" and "Assemblies" in g["why"] and "DLL" in g["why"],
           "a C# project building into Assemblies with no DLL there is no build, named (%s)" % g["why"])
        was = os.getcwd()
        try:        # the tick reads the repo as "." : a relative root must read the C# project the same way
            os.chdir(r)
            g = M.game_build(".", MOD)
        finally:
            os.chdir(was)
        ok(g["state"] == "none" and "C# project" in g["why"], "a relative root reads the same project (%s)" % g["why"])
        write(r, "src/RimMandrake/%s/Assemblies/RM_X.dll" % MOD, "MZ")
        g = M.game_build(r, MOD)
        ok(g["state"] == "built", "the same mod with its DLL is a build (%s)" % g)
        # a content mod: no C# project, Defs XML
        write(r, "src/RimMandrake/Content/About/About.xml", "<ModMetaData/>\n")
        g = M.game_build(r, "Content")
        ok(g["state"] == "none", "About.xml alone is no build (%s)" % g)
        write(r, "src/RimMandrake/Content/Defs/ThingDefs/x.xml", "<Defs/>\n")
        ok(M.game_build(r, "Content")["state"] == "built", "a content mod with Defs XML is a build")
        write(r, "src/RimMandrake/Patcher/About/About.xml", "<ModMetaData/>\n")
        write(r, "src/RimMandrake/Patcher/1.6/Patches/x.xml", "<Patch/>\n")
        ok(M.game_build(r, "Patcher")["state"] == "built", "Patches XML in a version folder is a build")
        # another tier
        code_mod(r, "Utin", dll=True, tier="RimUtinni")
        ok(M.game_build(r, "Utin")["state"] == "built", "a mod in the RimUtinni tier is found and read")
        # a version-folder output
        write(r, "src/RimMandrake/Ver/About/About.xml", "<ModMetaData/>\n")
        write(r, "src/RimMandrake/Ver/Source/V.csproj", CSPROJ.replace("..\\Assemblies", "..\\1.6\\Assemblies"))
        write(r, "src/RimMandrake/Ver/Defs/x.xml", "<Defs/>\n")
        g = M.game_build(r, "Ver")
        ok(g["state"] == "none" and "1.6/Assemblies" in g["why"],
           "defs do not stand in for the DLL a C# project owes (%s)" % g["why"])
        write(r, "src/RimMandrake/Ver/1.6/Assemblies/V.dll", "MZ")
        ok(M.game_build(r, "Ver")["state"] == "built", "the DLL in the version folder is a build")
        # a mod built inside other mods' folders: design/concepts/<Mod>/code_home.json names them, each read
        # (item RIMMANDRAKE_READ_MOD_CODE_HOME_DIRECTSUN_HAS_NO_FOLDER)
        write(r, "design/concepts/Sunny/code_home.json", json.dumps({"homes": [
            {"folder": "src/RimMandrake/%s" % MOD}, {"folder": "src/RimMandrake/Content"}]}))
        g = M.game_build(r, "Sunny")
        ok(g["state"] == "built" and "src/RimMandrake/Content" in g["why"],
           "a mod whose code_home names two built folders is a build, both named (%s)" % g)
        os.remove(os.path.join(r, "src/RimMandrake/%s/Assemblies/RM_X.dll" % MOD))
        g = M.game_build(r, "Sunny")
        ok(g["state"] == "none" and "src/RimMandrake/%s" % MOD in g["why"],
           "one home with no DLL makes the mod no build, named (%s)" % g)
        write(r, "design/concepts/Sunny/code_home.json", json.dumps({"homes": [{"folder": "src/RimMandrake/Gone"}]}))
        g = M.game_build(r, "Sunny")
        ok(g["state"] == "none" and "code_home.json" in g["why"], "a home that is absent is no build, named (%s)" % g)
    finally:
        shutil.rmtree(r, ignore_errors=True)


def refusal(res, cid):
    return next((x for x in res["verdict"]["refusals"] if x["clause"] == cid), None)


def t_exit_refuses():
    root = concept_root()
    try:
        code_mod(root)
        res = M.evaluate(root, MOD, "blind_challenge", by="selftest", why="the Stage 3 exit")
        r = refusal(res, "game_side_build")
        ok(r is not None and not res["ok"], "the Stage 3 exit refuses a mod with no loadable game-side build")
        ok(r is not None and "DLL" in str(r["observed"]) and "src/RimMandrake/%s" % MOD in str(r["observed"]),
           "the refusal names the missing piece and the folder (%s)" % (r or {}).get("observed"))
        ok(r is not None and "build" in str(r["smallest_fix"]["what"]).lower(), "the refusal names its path to pass")
        write(root, "src/RimMandrake/%s/Assemblies/RM_X.dll" % MOD, "MZ")
        res = M.evaluate(root, MOD, "blind_challenge", by="selftest", why="the Stage 3 exit")
        ok(refusal(res, "game_side_build") is None, "with its DLL the mod passes the game_side_build clause")
        # the clause is the Stage 3 exit's: a record at the blind challenge is not read by it
        shutil.rmtree(os.path.join(root, "src"))
        rp = os.path.join(root, "design", "concepts", MOD, M.RECORD)
        rec = json.load(open(rp))
        rec["stage"] = "preflight"
        json.dump(rec, open(rp, "w"))
        res = M.evaluate(root, MOD, "offline_build", by="selftest", why="preflight exit")
        ok(refusal(res, "game_side_build") is None, "the preflight exit does not ask for the build (Stage 3 makes it)")
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_owed_is_build():
    root = concept_root()
    try:
        code_mod(root)
        f = M.build_facts(root, MOD)
        ok("game_side_build" in (f.get("build_refusals") or []), "build_facts counts game_side_build as build work")
        ok(f.get("owed") == "build", "owed is build work, not ready to advance (owed %s, other refusals %s)"
           % (f.get("owed"), f.get("other_refusals")))
        ids = M.refused_ids(f)
        ok(isinstance(ids, list) and "game_side_build" in ids,
           "refused_ids carries game_side_build, so the Dispatch step launches and judges progress on it (%s)" % ids)
        import maturation_dispatch as D

        ok(ids == ["game_side_build"], "the missing DLL is the only refusal in the Dispatch fixture")
        cfg = {"advancing": [MOD], "cap_tokens": 1000, "max_live": 1, D.MM.PINS_KEY: {}}
        st, started = {}, []
        now = 1796256000.0

        def launch(mod, cap, item, **kwargs):
            started.append(mod)
            return 0, "stubbed Stage 3 launch", "selftest-stage-three"

        rows, launches = D.decide(cfg, st, {MOD: dict(f, live_units=[])}, now)
        D.execute(root, cfg, st, rows, launches, now,
                  {"launch": launch, "known": set, "file": lambda *args: (True, "stubbed filing")})
        ok(started == [MOD] and rows[0]["decision"] == "launched"
           and st["mods"][MOD]["launches"][0]["stage"] == "offline_build",
           "Dispatch starts a Stage 3 builder for the missing DLL (%s)" % rows[0]["decision"])
        with open(os.path.join(root, "design", "concepts", MOD, M.RECORD)) as record:
            ok(json.load(record)["stage"] == "offline_build", "Dispatch leaves the mod at Stage 3")

        write(root, "src/RimMandrake/%s/Assemblies/RM_X.dll" % MOD, "MZ")
        f = M.build_facts(root, MOD)
        ok("game_side_build" not in (f.get("build_refusals") or []) and "game_side_build" not in (M.refused_ids(f) or [])
           and f.get("owed") != "build", "with the DLL nothing is owed for the build (owed %s)" % f.get("owed"))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_brief_builds_the_mod():
    root = concept_root()
    try:
        code_mod(root)
        text, f = M.brief_text(root, MOD)
        low = text.lower()
        ok("## the mod has no loadable game-side build" in low, "the Stage 3 brief has the build section")
        ok(all(w in low for w in ("code", "defs", "dll")), "the brief asks for code, defs and the DLL")
        ok("runtime_surface.md" in text, "the brief points at the runtime surface the checks read")
        steward = text.split("## Steward's decisions", 1)[-1].split("\n## ", 1)[0]
        ok("nothing else" not in steward and "build the mod itself" in steward,
           "the standing default asks for the build and does not forbid it ('nothing else')")
        import report_cards
        ok(report_cards.CARDS_RULE.splitlines()[0] in text, "the brief keeps the report-card rule (one run across cards)")
        import maturation_dispatch as D
        t = D.stage3_title(MOD, {"refused": 1, "refused_ids": ["game_side_build"]})
        ok("build the mod" in t and "Stage 3" in t, "the Dispatch item title says the run builds the mod (%s)" % t)
        t = D.stage3_title(MOD, {"refused": 3, "refused_ids": ["a", "b", "table_version"]})
        ok("build the checks for the 2 bars not runnable" in t and "build the mod" not in t,
           "a mod with a build keeps the old title (%s)" % t)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_card_reread():
    root = concept_root()
    try:
        code_mod(root)
        import report_cards
        r = report_cards.reread_met(root, MOD, "offline_build")
        ok(r.get("met") is False and "game-side build" in r.get("why", ""),
           "the Offline build card reads not met while the build is missing (%s)" % r)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def main():
    import selftest_maturation as SM
    SM.stub_built()     # the game-side build is what these cases read; the mod-built cases: selftest_mod_built.py
    for name, fn in (("T_GAME_BUILD_READING", t_game_build_reading), ("T_EXIT_REFUSES", t_exit_refuses),
                     ("T_OWED_IS_BUILD", t_owed_is_build), ("T_BRIEF_BUILDS_THE_MOD", t_brief_builds_the_mod),
                     ("T_CARD_REREAD", t_card_reread)):
        print("--- %s" % name)
        try:
            fn()
        except Exception as e:      # noqa: BLE001  a crash is a FAIL of its case, said, and the others still run
            ok(False, "%s crashed: %s: %s" % (name, type(e).__name__, e))
    print("STAGE_THREE_NEEDS_RUNTIME: %s (%d failed)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
