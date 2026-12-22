#!/usr/bin/env python3
"""selftest_game_defs.py - one def list after Cherry Picker: the accessor, the swept cut list, Cherry Picker on every
list, and the lint. Each test has the name of a promise of design/specs/2026-12-03-one-def-list-after-cherry-picker/
boundary.md. Offline: planted files in a temp folder, and the committed index and SHIP list where a promise names them.

    python3 src/RimMandrake/Utils/selftest_game_defs.py        exit 0 all pass, 1 a failure
"""
import contextlib
import gzip
import io
import json
import os
import subprocess
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
import cherrypicker as CP  # noqa: E402
import game_defs as G  # noqa: E402

BAD, N = [], [0]


def check(ok, name):
    N[0] += 1
    if not ok:
        BAD.append(name)
    print("%s  %s" % ("ok   " if ok else "FAIL ", name))


def write(path, text, gz=False):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with (gzip.open(path, "wt", encoding="utf-8") if gz else open(path, "w", encoding="utf-8")) as f:
        f.write(text)
    return path


def ship(keys):
    return ('<?xml version="1.0" encoding="utf-8"?>\n<SettingsBlock>\n\t<ModSettings Class="CherryPicker.ModSettings_CherryPicker">'
            "\n\t\t<keys>\n%s\t\t</keys>\n\t</ModSettings>\n</SettingsBlock>\n" % "".join("\t\t\t<li>%s</li>\n" % k for k in keys))


def modsconfig(ids):
    return "<ModsConfigData><activeMods>%s</activeMods></ModsConfigData>" % "".join("<li>%s</li>" % i for i in ids)


def planted(rows, cuts, full, seen=None, ours=None):
    """-> a GameDefs over planted files: rows [(type, name, pid, sources)], cut keys, the full list, the mods the index saw,
    and our source {relpath: xml}."""
    d = tempfile.mkdtemp(prefix="game_defs_")
    seen = full if seen is None else seen
    write(os.path.join(d, "idx.tsv.gz"), "# full_list: %s\n" % ",".join(sorted(seen)) +
          "".join("%s\t%s\t%s\t%s\n" % r for r in rows), gz=True)
    write(os.path.join(d, "SHIP.xml"), ship(cuts))
    write(os.path.join(d, "full.xml"), modsconfig(full))
    for rel, txt in (ours or {}).items():
        write(os.path.join(d, "src", rel), txt)
    os.makedirs(os.path.join(d, "src"), exist_ok=True)
    return G.GameDefs(index=os.path.join(d, "idx.tsv.gz"), cuts=CP.Cuts(cuts, os.path.join(d, "SHIP.xml"), "planted"),
                      full_list=os.path.join(d, "full.xml"), src=os.path.join(d, "src"))


ROWS = [("ThingDef", "Hat", "core", "FCX"), ("ResearchProjectDef", "Hat", "core", "FX"), ("ThingDef", "Dino", "gone.mod", "F"),
        ("ThingDef", "Corpse_Hat", "", "C"), ("AbilityDef", "OldGen", "", "F")]


# ------------------------------------------------------------------ the accessor
def t_a_cut_def_is_not_in_the_game():
    a = G.in_game("ThingDef", "Apparel_GasMask")
    check(a.verdict == "CUT" and not a.yes, "a-cut-def-is-not-in-the-game (real: %s)" % (a,))
    check(planted(ROWS, ["ThingDef/Hat"], ["core"]).ask("ThingDef", "Hat").verdict == "CUT", "...and planted")


def t_a_kept_def_is_in_the_game():
    a = G.in_game("ThingDef", "Apparel_VacsuitHelmet")
    check(a.verdict == "IN_GAME" and a.yes, "a-kept-def-is-in-the-game (real: %s)" % (a,))
    g = planted(ROWS, [], ["core"])
    check(g.ask("ThingDef", "Hat").yes and g.ask("ThingDef", "Corpse_Hat").yes, "...and planted, a C#-made def of the full load too")


def t_the_answer_is_typed():
    r, t = G.in_game("ResearchProjectDef", "Harp"), G.in_game("ThingDef", "Harp")
    check(r.verdict == "CUT" and t.verdict == "IN_GAME", "the-answer-is-typed (real Harp: %s | %s)" % (r.verdict, t.verdict))
    g = planted(ROWS, ["ResearchProjectDef/Hat"], ["core"])
    check(g.ask("ResearchProjectDef", "Hat").verdict == "CUT" and g.ask("ThingDef", "Hat").yes, "...and planted")
    check(g.ask("HediffDef", "Hat").verdict == "ABSENT" and "exists as" in g.ask("HediffDef", "Hat").why,
          "...a type that does not define the name reads ABSENT and names the types that do")


def t_a_def_of_a_retired_mod_is_not_in_the_game():
    g = planted(ROWS, [], ["core"])
    a = g.ask("ThingDef", "Dino")
    check(a.verdict == "RETIRED" and "gone.mod" in a.why, "a-def-of-a-retired-mod-is-not-in-the-game (%s)" % (a,))
    check(g.ask("AbilityDef", "OldGen").verdict == "RETIRED", "...and a C#-made def of the frozen load only")


def t_a_def_that_no_mod_defines_is_absent():
    a = planted(ROWS, [], ["core"]).ask("ThingDef", "Nothing_Here")
    check(a.verdict == "ABSENT" and not a.yes, "a-def-that-no-mod-defines-is-absent (%s)" % (a,))


def t_a_def_of_our_source_is_in_the_game():
    g = planted(ROWS, [], ["core"], ours={"RimMandrake/Ours/About/About.xml": "<ModMetaData><packageId>mandrake.rm.ours"
                                          "</packageId></ModMetaData>",
                                          "RimMandrake/Ours/Defs/x.xml": "<Defs><ThingDef><defName>RM_New</defName>"
                                          "</ThingDef></Defs>"})
    a = g.ask("ThingDef", "RM_New")
    check(a.verdict == "IN_GAME" and "Ours" in a.why, "a-def-of-our-source-is-in-the-game (%s)" % (a,))


def t_source_is_read_again_on_the_next_call():
    g = planted(ROWS, [], ["core"])
    with patch.object(G, "_DEFAULT", [g]):
        before = G.in_game("ThingDef", "RM_New")
        mod = os.path.join(g.src, "RimMandrake", "Ours")
        write(os.path.join(mod, "About", "About.xml"), "<ModMetaData><packageId>our.mod</packageId></ModMetaData>")
        write(os.path.join(mod, "Defs", "new.xml"), "<Defs><ThingDef><defName>RM_New</defName></ThingDef></Defs>")
        after = G.in_game("ThingDef", "RM_New")
    check(before.verdict == "ABSENT" and after.yes, "source refreshed between public calls (%s -> %s)" % (before, after))


def t_index_keeps_capture_package_ids():
    import def_index_build as B
    with tempfile.TemporaryDirectory() as d:
        for cap, pid in (("frozen", "old.mod"), ("current", "new.mod")):
            write(os.path.join(d, cap, "defs", "ThingDef.json"),
                  json.dumps({"defs": [{"defName": "Hat", "packageId": pid}]}))
            write(os.path.join(d, cap, "manifest.json"), json.dumps({"mods": [{"packageId": pid}]}))
        full = write(os.path.join(d, "full.xml"), modsconfig(["new.mod"]))
        rows, _head = B.build(os.path.join(d, "frozen"), os.path.join(d, "current"), full, [d])
        index = write(os.path.join(d, "index.gz"), rows, gz=True)
        got = G.GameDefs(index=index, cuts=CP.Cuts([], None, "planted"), full_list=full, src=d).ask("ThingDef", "Hat")
        check(got.yes and "new.mod" in got.why, "current capture keeps its package attribution (%s)" % (got,))


def t_malformed_ship_is_unmeasured():
    g = planted(ROWS, [], ["core"])
    ship_path = write(os.path.join(g.src, "SHIP.xml"), ship(["ThingDef/Hat"]).replace("</SettingsBlock>", ""))
    with patch.object(CP, "SHIP", ship_path):
        g._cuts = None
        got = g.ask("ThingDef", "Hat")
    check(got.verdict == "UNMEASURED" and "could not be read" in got.why, "malformed SHIP XML (%s)" % (got,))


def t_sweep_refuses_unmeasured_decisions():
    import cherrypick_build as CB
    g = planted(ROWS, ["ThingDef/Hat"], ["core", "new.mod"], seen=["core"])
    with tempfile.TemporaryDirectory() as d:
        config = ship(["ThingDef/Hat"])
        anchor = write(os.path.join(d, "ship.xml"), config)
        freeze = write(os.path.join(d, "freeze.xml"), config)
        raw = json.dumps({"category": "items", "cut": ["NewHat"]})
        decisions = write(os.path.join(d, "decisions_items.json"), raw)
        with patch.multiple(CB, RATIFIED=anchor, FREEZE_COPY=freeze, DECISIONS=decisions):
            rc = CB.sweep(apply=True, g=g)
        with open(decisions, encoding="utf-8") as f:
            unchanged = f.read() == raw
        check(rc == 2 and unchanged, "sweep preserves unmeasured decisions (exit %s, unchanged %s)" % (rc, unchanged))


def t_an_unreadable_index_is_unmeasured():
    g = planted(ROWS, [], ["core"])
    g.index_path = os.path.join(tempfile.mkdtemp(), "missing.tsv.gz")
    a = g.ask("ThingDef", "Hat")
    check(a.verdict == "UNMEASURED" and "could not be read" in a.why, "an-unreadable-index-is-unmeasured (%s)" % (a,))
    g2 = planted(ROWS, [], ["core"])
    g2._cuts = None
    with patch.object(CP, "SHIP", os.path.join(tempfile.mkdtemp(), "missing_ship.xml")):
        a2 = g2.ask("ThingDef", "Hat")
    check(a2.verdict == "UNMEASURED" and "could not be read" in a2.why,
          "...and a missing cut list (%s)" % (a2,))


def t_a_mod_the_index_has_not_seen_makes_absence_unmeasured():
    g = planted(ROWS, [], ["core", "new.mod"], seen=["core"])
    a = g.ask("ThingDef", "Nothing_Here")
    check(a.verdict == "UNMEASURED" and "new.mod" in a.why, "a-mod-the-index-has-not-seen-makes-absence-unmeasured (%s)" % (a,))
    check(g.ask("ThingDef", "Hat").yes, "...and a def that it holds is still answered")
    g_ours = planted(ROWS, [], ["core", "mandrake.rm.ours", "rsw.ours"], seen=["core"], ours={
        "RimMandrake/Ours/About/About.xml": "<ModMetaData><packageId>mandrake.rm.ours</packageId></ModMetaData>",
        "RimStarWars/Ours/About/About.xml": "<ModMetaData><packageId>rsw.ours</packageId></ModMetaData>",
    })
    a_ours = g_ours.ask("ThingDef", "Nothing_Here")
    check(a_ours.verdict == "ABSENT", "...and an unseen mod of ours leaves absence ABSENT (%s)" % (a_ours,))


# ------------------------------------------------------------------ the sweep
def t_the_census_reads_zero_orphans():
    c = G.GameDefs().census()
    check(not c["orphans"] and not c["unmeasured"], "the-census-reads-zero-orphans (MEASURED %d keys, %d orphans, %d unmeasured)"
          % (c["keys"], len(c["orphans"]), len(c["unmeasured"])))


def t_the_census_counts_a_planted_orphan():
    c = planted(ROWS, ["ThingDef/Hat", "ThingDef/Dino", "ThingDef/Never"], ["core"]).census()
    check(sorted(c["orphans"]) == ["ThingDef/Dino", "ThingDef/Never"], "the-census-counts-a-planted-orphan (%s)" % c["orphans"])


def t_the_three_sources_agree():
    import cherrypick_build as CB
    shipped = CP.load("ship")
    check(os.path.samefile(CB.RATIFIED, CP.SHIP), "the-three-sources-agree: cherrypick_build anchors on the SHIP list")
    frozen = set(CP._parse_settings(CP.RATIFIED))
    check(frozen == set(shipped.keys), "...the v1_freeze copy holds the SHIP keys (%d extra, %d short)"
          % (len(frozen - shipped.keys), len(shipped.keys - frozen)))
    stray = [k for k in CB.KEYS if k not in shipped.keys and k.split("/", 1)[1] not in CB.OWNER_EXCLUDE]
    check(not stray, "...KEYS names no key outside the SHIP list (%s)" % stray[:4])
    g = G.GameDefs()
    dec = CB.load_decisions()
    gone = sorted(n for n in dec if not any(g.defined(t, n)[0] == "IN_GAME" for t in
                                             {CB.CATEGORY_TYPE.get(dec[n]["category"], "ThingDef"), "ThingDef", "PawnKindDef"}))
    check(not gone, "...the decisions files name no def that no full-list mod defines (%d: %s)" % (len(gone), gone[:4]))
    names = {k.split("/", 1)[1] for k in shipped.keys}
    off = sorted(n for n in dec if n not in names and n not in CB.OWNER_EXCLUDE and n not in CB.SHIP_KEEPS)
    check(not off, "...each cut of the decisions files is on the SHIP list, held back, or named kept (%d: %s)" % (len(off), off[:4]))


# ------------------------------------------------------------------ every list
def t_every_tier_loads_cherry_picker():
    import modset_builder as MB
    inst = {p: {"packageId": p, "name": p, "deps": [], "after": [], "before": [], "dir": "/x/" + p}
            for p in [MB.CORE, MB.HARMONY, MB.BRIDGE, MB.ZOOM, MB.CHARACTER_EDITOR, MB.CHERRY, "mandrake.rm.gimmesomeslack"]
            + list(MB.DLC_IDS)}
    flagged = sorted(n for n, t in MB.TIERS.items() if any(k.startswith("no_cherry") for k in t))
    check(not flagged, "every-tier-loads-cherry-picker: no tier carries no_cherry (%s)" % flagged)
    bare = sorted(t for t in MB.TIERS if MB.CHERRY not in MB.resolve_tier(t, inst)[0])
    check(not bare, "...every tier of modset_builder resolves with Cherry Picker (%d tiers; bare=%s)" % (len(MB.TIERS), bare[:5]))
    check(MB.CHERRY in MB.resolve_tier("mods__mandrake_rm_gimmesomeslack", inst)[0],
          "...and a mods__ tier built from its name resolves with Cherry Picker")
    MB.TIERS["_selftest_nc"] = {"why": "selftest", "want": [MB.BRIDGE], "dlc": True, "no_cherry": True}
    try:
        check(MB.CHERRY in MB.resolve_tier("_selftest_nc", inst)[0], "...a tier that still says no_cherry gets it anyway")
    finally:
        MB.TIERS.pop("_selftest_nc", None)


def t_a_small_list_without_cherry_picker_fails():
    import small_list as SL
    base = ["ludeon.rimworld", *SL.DLC, "ray1203.simplecamerasetting", SL.CHARACTER_EDITOR, *SL.every_list_mods.EVERY, "our.mod"]
    f, _o = SL.judge({}, None, base, {}, set(), frozenset())
    check(len(f) == 1 and "owlchemist.cherrypicker" in f[0] and "want" in f[0],
          "a-small-list-without-cherry-picker-fails, with the repair (%s)" % f)
    check(not SL.judge({}, None, base + ["owlchemist.cherrypicker"], {}, set(), frozenset())[0], "...and with it, passes")


def t_small_list_entry_points_refuse_missing_cherry():
    import small_list as SL
    base = ["ludeon.rimworld", *SL.DLC, SL.ZOOMS[0], SL.CHARACTER_EDITOR, *SL.every_list_mods.EVERY]
    with tempfile.TemporaryDirectory() as root:
        for mod in ("A", "B"):
            write(SL.spec_path(root, mod), json.dumps({"tier": mod.lower()}))
            write(os.path.join(root, "src", "RimMandrake", mod, "About", "About.xml"), "<ModMetaData/>")
        with patch.multiple(SL, resolve=lambda *_: (base, []), scan=lambda: {},
                            folded=lambda *_: set(), full_list=lambda *_: set(), REPO=root,
                            with_our_names=lambda *_: {}), patch.object(SL, "joint_tier", return_value="joint__a__b"):
            for args in (["check", "--mod", "A"], ["check-joint", "A", "B"]):
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    rc = SL.main(args)
                check(rc == 1 and SL.CHERRY in out.getvalue() and "want" in out.getvalue(),
                      "%s refuses a list without Cherry Picker (exit %s)" % (args[0], rc))


# ------------------------------------------------------------------ the callers
def t_the_scene_library_asks_the_accessor():
    import scene_names as SN
    from scene import Session
    from scene_core import Refused
    g = planted(ROWS, ["ThingDef/Hat"], ["core"])
    old = G._DEFAULT[:]
    G._DEFAULT[:] = [g]
    try:
        session = Session(None, "offline", None, None)
        attempts = {
            "s.stage": lambda: session.stage(things={"hat": {"thing": "Hat", "at": (1, 1)}}),
            "s.act.place": lambda: session.act.place("Hat", (1, 1)),
        }
        reached_game = Refused("UNEXPECTED_GAME_CALL", "the cut def reached the game operation")
        with patch.object(session, "_begin", side_effect=reached_game), patch.object(SN.Act, "_do", side_effect=reached_game):
            for entry, attempt in attempts.items():
                try:
                    attempt()
                except Refused as e:
                    check(e.name == "CUT_DEF" and "Hat" in str(e),
                          "the-scene-library-asks-the-accessor: %s refuses CUT_DEF (%s)" % (entry, e))
                else:
                    check(False, "the-scene-library-asks-the-accessor: %s accepted a cut Hat" % entry)
        SN._refuse_cut("ResearchProjectDef", "Hat", "place")
        SN._refuse_cut("ThingDef", "Nothing_Here", "place")
        check(True, "...a kept def, and a def it cannot place, are not refused at staging")
        looked = []
        for of, want in (("def:ThingDef/Hat", "CUT_DEF"), ("def:ThingDef/Dino", "UNKNOWN_DEF"), ("def:ThingDef/Nope", "UNKNOWN_DEF")):
            try:
                SN._check_def_target(of, looked)
                check(False, "...a contract that reads %s is refused %s" % (of, want))
            except Refused as e:
                check(e.name == want, "...a contract that reads %s is refused %s (%s)" % (of, want, e.name))
        SN._check_def_target("def:ResearchProjectDef/Hat", looked)
        g.index_path = os.path.join(tempfile.mkdtemp(), "missing.gz")
        g._index = g._index_err = None
        SN._check_def_target("def:ThingDef/Other", looked)
        check(any("UNMEASURED" in x or "could not" in x for x in looked), "...an UNMEASURED answer is written in looked (%s)" % looked)
    finally:
        G._DEFAULT[:] = old


def t_validate_patch_names_a_cut_target():
    d = tempfile.mkdtemp(prefix="vp_cut_")
    p = write(os.path.join(d, "Patches", "p.xml"), '<?xml version="1.0" encoding="utf-8"?>\n<Patch>\n'
              '  <Operation Class="PatchOperationReplace">\n    <xpath>/Defs/ThingDef[defName="Apparel_GasMask"]/label</xpath>\n'
              '    <value><label>mask</label></value>\n  </Operation>\n'
              '  <Operation Class="PatchOperationReplace">\n    <xpath>/Defs/ThingDef[defName="Apparel_VacsuitHelmet"]/label</xpath>\n'
              '    <value><label>helmet</label></value>\n  </Operation>\n</Patch>\n')
    vp = os.path.join(REPO, "skills", "rimworld-modding", "scripts", "validate_patch.py")
    r = subprocess.run([sys.executable, vp, p], capture_output=True, text=True, timeout=600)
    out = r.stdout + r.stderr
    hit = [ln for ln in out.splitlines() if "WARN" in ln and "Apparel_GasMask" in ln and "Cherry Picker" in ln]
    check(len(hit) == 1, "validate-patch-names-a-cut-target (%s)" % (hit or out[-400:]))
    check("Apparel_VacsuitHelmet" not in " ".join(ln for ln in out.splitlines() if "Cherry Picker" in ln),
          "...and names no kept def")


def t_the_lint_refuses_a_new_direct_lookup():
    import lint_def_existence as L
    d = tempfile.mkdtemp(prefix="lint_de_")
    write(os.path.join(d, "src", "RimMandrake", "Utils", "new_lookup.py"),
          "from game_paths import DEF_DUMP\nimport os\nprint('Hat' in os.listdir(DEF_DUMP))\n")
    write(os.path.join(d, "src", "RimMandrake", "Utils", "asks.py"), "import game_defs\nfrom game_paths import DEF_DUMP\n"
          "print(game_defs.in_game('ThingDef', 'Hat').yes)\n")
    write(os.path.join(d, "src", "RimMandrake", "Utils", "unused.py"),
          "import game_defs\nfrom def_diff import iter_live_defs\n"
          "print(any(d['defName'] == 'Hat' for d in iter_live_defs('ThingDef.json')))\n")
    write(os.path.join(d, "src", "RimMandrake", "Utils", "old.py"), "x = 'defs.sqlite'\n")
    write(os.path.join(d, "src", "RimMandrake", "Utils", "plain.py"), "print('no dump here')\n")
    write(os.path.join(d, "src", "RimMandrake", "Utils", "broken.py"), "import game_defs\nDEF_DUMP = (\n")
    bl = write(os.path.join(d, "baseline.json"), json.dumps({"files": {"src/RimMandrake/Utils/old.py": "reads fields"}}))
    bad = L.lint(d, baseline=bl)
    got = dict(bad)
    check(sorted(got) == ["src/RimMandrake/Utils/broken.py", "src/RimMandrake/Utils/new_lookup.py",
                          "src/RimMandrake/Utils/unused.py"]
          and "game_defs" in got["src/RimMandrake/Utils/new_lookup.py"]
          and "does not parse" in got["src/RimMandrake/Utils/broken.py"],
          "the-lint-refuses-a-new-direct-lookup, with the repair; a file that does not parse is refused for that (%s)" % bad)


def t_the_lint_ignores_prose_mentions_of_the_dump():
    import lint_def_existence as L
    with tempfile.TemporaryDirectory(prefix="lint_de_prose_") as d:
        # Cases that only mention the dump in comments, docstrings, mod source paths, or prose must stay green.
        write(os.path.join(d, "src", "RimMandrake", "rimflow", "prose_brief.py"),
              'MSG = "and VFE Factory and DefDump captures are not here.\\n"\n')
        write(os.path.join(d, "src", "RimMandrake", "Utils", "comment_only.py"),
              "# reads DefDump/captures and defs.sqlite and DEF_DUMP\nx = 1\n")
        write(os.path.join(d, "src", "RimMandrake", "Utils", "docstring_only.py"),
              '"""Mentions DefDump/captures, defs.sqlite, DEF_DUMP, DUMP_ROOT, iter_live_defs, import defindex."""\n'
              'def f():\n    """DefDump/defs"""\n    return 1\n')
        write(os.path.join(d, "src", "RimMandrake", "Utils", "mod_source.py"),
              'SRC = "RimDefDump/Source/DefDumper.cs"\n')
        write(os.path.join(d, "src", "RimMandrake", "Utils", "prose_sqlite.py"),
              'MSG = "do not query defs.sqlite or DEF_DUMP directly"\n')
        # Cases that construct a dump path or import/read a dump symbol must still be refused.
        write(os.path.join(d, "src", "RimMandrake", "Utils", "path_join.py"),
              'import os\np = os.path.join("/tmp", "DefDump", "captures")\n')
        write(os.path.join(d, "src", "RimMandrake", "Utils", "path_fstring.py"),
              'root = "/tmp"\np = f"{root}/DefDump/defs/ThingDef.json"\n')
        write(os.path.join(d, "src", "RimMandrake", "Utils", "path_official.py"),
              'p = "observed/inventory/DefDump_OFFICIAL"\n')
        write(os.path.join(d, "src", "RimMandrake", "Utils", "sqlite_uri.py"),
              'root = "/tmp"\np = f"file:{root}/defs.sqlite?mode=ro"\n')
        write(os.path.join(d, "src", "RimMandrake", "Utils", "from_defindex.py"),
              'from Utils import defindex\n')
        write(os.path.join(d, "src", "RimMandrake", "Utils", "attr_dump.py"),
              'import game_paths\np = game_paths.DUMP_ROOT\n')
        bl = write(os.path.join(d, "baseline.json"), json.dumps({"files": {}}))
        bad = sorted(rel for rel, _why in L.lint(d, baseline=bl))
    want = [
        "src/RimMandrake/Utils/attr_dump.py",
        "src/RimMandrake/Utils/from_defindex.py",
        "src/RimMandrake/Utils/path_fstring.py",
        "src/RimMandrake/Utils/path_join.py",
        "src/RimMandrake/Utils/path_official.py",
        "src/RimMandrake/Utils/sqlite_uri.py",
    ]
    check(bad == want, "the-lint-ignores-prose-mentions-of-the-dump (got %s, want %s)" % (bad, want))


def t_the_lint_passes_the_tree():
    import lint_def_existence as L
    bad = L.lint(REPO)
    check(not bad, "the-lint-passes-the-tree (%d: %s)" % (len(bad), [b[0] for b in bad][:4]))


def t_the_lint_runs_its_regex_only_on_files_that_name_the_dump():
    """The whole-tree run (publish tree check, tip check) reads about 5,750 files; the READS regex over all of them cost
    3.5 s of a 9 s run on the Work Desktop (waste read 142, 2026-12-16). A file that holds none of the dump's literal
    names cannot match, so the regex runs only on a file that holds one."""
    import lint_def_existence as L
    with tempfile.TemporaryDirectory(prefix="lint_de_pre_") as d:
        for i in range(5):
            write(os.path.join(d, "src", "RimMandrake", "Utils", "plain%d.py" % i), "print('no dump here')\n")
        write(os.path.join(d, "src", "RimMandrake", "Utils", "names.py"), "from game_paths import DEF_DUMP\n")
        calls = []
        real = L.READS

        class Counting:
            def search(self, text):
                calls.append(1)
                return real.search(text)
        L.READS = Counting()
        try:
            got = [rel for rel, _ in L.readers(d)]
        finally:
            L.READS = real
    check(got == ["src/RimMandrake/Utils/names.py"] and len(calls) == 1,
          "the-lint-runs-its-regex-only-on-files-that-name-the-dump (%d regex searches, want 1; readers %s)" % (len(calls), got))


def t_one_scene_process_reads_our_source_once():
    """The scene library asks the accessor once per staged def. Each read of our source walks every mod folder under src,
    about 25 s from the Windows python.exe that runs scenes over the WSL share (2026-12-03: three asks in one process took
    24.6, 25.4 and 26.6 s), so a re-read per ask held Ignition's dn_calm_air in its first staging for 64 min with the game
    paused (live pass 3). The scene library's asks are one operation: they read our source once per process. A plain
    public call still reads it again (source-is-read-again-on-the-next-call)."""
    import scene_names as SN
    from scene_core import Refused
    g = planted(ROWS, ["ThingDef/Hat"], ["core"])
    calls = []
    real = G.read_ours

    def counted(src):
        calls.append(src)
        return real(src)
    old = G._DEFAULT[:]
    G._DEFAULT[:] = [g]
    try:
        with patch.object(G, "read_ours", counted):
            for name in ("Dino", "Corpse_Hat", "Nothing_Here"):
                SN._refuse_cut("ThingDef", name, "place")
            try:
                SN._check_def_target("def:ThingDef/Dino", [])
            except Refused:
                pass
            staged = len(calls)
            G.in_game("ThingDef", "Dino")
            G.in_game("ThingDef", "Dino")
            public = len(calls) - staged
    finally:
        G._DEFAULT[:] = old
    check(staged == 1 and public == 2, "one-scene-process-reads-our-source-once: staging and contract asks read our source %d "
          "time(s) (want 1); two public calls read it %d time(s) (want 2)" % (staged, public))


def t_our_source_reads_past_the_windows_path_limit():
    want = {r"\\wsl.localhost\Ubuntu\src": r"\\?\UNC\wsl.localhost\Ubuntu\src", r"D:\a\src": r"\\?\D:\a\src",
            r"\\?\D:\a\src": r"\\?\D:\a\src"}
    got = {k: G.long_path(k, nt=True) for k in want}
    check(got == want and G.long_path("/home/x/src", nt=False) == "/home/x/src",
          "our-source-reads-past-the-windows-path-limit: long_path gave %s" % got)
    temp_root = tempfile.gettempdir()
    with tempfile.TemporaryDirectory(dir=G.long_path(temp_root)) as d:
        src = os.path.join(temp_root, os.path.basename(d), "src")
        fixture_src = os.path.join(d, "src")
        if os.name != "nt":
            # Simulate a path conversion with a distinct destination on POSIX.
            os.makedirs(src)
            fixture_src = os.path.join(d, "extended-src")
        mod = os.path.join(fixture_src, "RimMandrake", "Ours")
        write(os.path.join(mod, "About", "About.xml"),
              "<ModMetaData><packageId>our.mod</packageId></ModMetaData>")
        xml = write(os.path.join(mod, "Defs", "a" * 125, "b" * 125, "long.xml"),
                    "<Defs><ThingDef><defName>RM_LongPath</defName></ThingDef></Defs>")
        if os.name == "nt":
            defs, _ = G.read_ours(src)
        else:
            with patch.object(G, "long_path", return_value=fixture_src):
                defs, _ = G.read_ours(src)
        check(len(os.path.relpath(xml, fixture_src)) + len(src) + 1 > 260
              and ("ThingDef", "RimMandrake/Ours") in defs.get("RM_LongPath", []),
              "our-source-reads-past-the-windows-path-limit: found the def in a long path (%s)" % defs)


def main():
    for t in [t_a_cut_def_is_not_in_the_game, t_a_kept_def_is_in_the_game, t_the_answer_is_typed,
              t_a_def_of_a_retired_mod_is_not_in_the_game, t_a_def_that_no_mod_defines_is_absent, t_a_def_of_our_source_is_in_the_game,
              t_source_is_read_again_on_the_next_call, t_index_keeps_capture_package_ids,
              t_malformed_ship_is_unmeasured, t_sweep_refuses_unmeasured_decisions,
              t_an_unreadable_index_is_unmeasured, t_a_mod_the_index_has_not_seen_makes_absence_unmeasured,
              t_the_census_reads_zero_orphans, t_the_census_counts_a_planted_orphan, t_the_three_sources_agree,
              t_every_tier_loads_cherry_picker, t_a_small_list_without_cherry_picker_fails, t_small_list_entry_points_refuse_missing_cherry, t_the_scene_library_asks_the_accessor,
              t_one_scene_process_reads_our_source_once, t_our_source_reads_past_the_windows_path_limit,
              t_validate_patch_names_a_cut_target, t_the_lint_refuses_a_new_direct_lookup,
              t_the_lint_ignores_prose_mentions_of_the_dump, t_the_lint_passes_the_tree,
              t_the_lint_runs_its_regex_only_on_files_that_name_the_dump]:
        try:
            t()
        except Exception as e:                    # a test that raises is a failure with its cause, never a silent skip
            check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    print("\n%s: %d check(s), %d failure(s)" % ("FAIL" if BAD else "PASS", N[0], len(BAD)))
    return 1 if BAD else 0


if __name__ == "__main__":
    with contextlib.suppress(BrokenPipeError):
        sys.exit(main())
