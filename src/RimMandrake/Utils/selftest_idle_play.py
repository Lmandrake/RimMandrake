#!/usr/bin/env python3
"""Tests of idle_play/, one or more for each promise of design/specs/2026-12-27-idle-play/boundary.md. No game, no other machine."""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import traceback
import types
import unittest
import unittest.mock

UTILS = os.path.dirname(os.path.abspath(__file__))
os.environ["HANSOLO_RM_TOOLS"] = os.path.abspath(os.path.join(UTILS, "..", "..", ".."))      # this tree's own tools stand in for the frozen ones
sys.path.insert(0, os.path.join(UTILS, "idle_play"))
import builds as B  # noqa: E402
import fill as F  # noqa: E402
import game as G  # noqa: E402
import owners as O  # noqa: E402
import plan as P  # noqa: E402
import play as Y  # noqa: E402

ABOUT = "<ModMetaData><packageId>%s</packageId><modVersion>%s</modVersion><supportedVersions><li>1.6</li></supportedVersions></ModMetaData>"


def git(d, *a):
    return subprocess.run(["git", "-C", d, "-c", "user.name=t", "-c", "user.email=t@example.invalid", *a], check=True, capture_output=True, text=True).stdout


def put(root, path, text):
    p = os.path.join(root, path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as fh:
        fh.write(text)


def b(folder, pid=None, tree="t1", run="main", deps=(), after=(), before=()):
    return {"folder": folder, "pid": pid or "x." + folder.lower(), "tree": tree, "run": run, "deps": list(deps), "after": list(after),
            "before": list(before), "version": "1"}


def error(sig, days=(3,), count=1, ours=False, kind="Error"):
    return {"kind": kind, "sig": sig, "text": sig, "days": list(days), "count": count, "ours": ours, "frames": ["X.Y"], "stack": sig}


def row(c, messages=(), ended="whole", **more):
    return dict({"key": c["key"], "kind": c["kind"], "biome": c["biome"], "name": c["name"], "ended": ended, "messages": list(messages), "at": "2026",
                 "days": 9.75}, **more)


ALONE = [{"name": "A", "units": ["A"], "trees": [("A", "t1"), ("Lib", "t1")], "biomes": ["RM_A"], "without": [("Lib", "t1")]},
         {"name": "B", "units": ["B"], "trees": [("B", "t1")], "biomes": [], "without": []}]


def trees_of(units):
    return [(u, "t1") for u in units]


def cells(rows=(), alone=ALONE, pairs=(), units=("A", "B")):
    return P.cells(list(units), alone, list(pairs), list(rows), trees_of)


def t_a_build_is_a_commit(self):
    with tempfile.TemporaryDirectory() as d:
        root = os.path.join(d, "h")
        os.makedirs(root)
        git(d, "init", "-q", root)
        run = "runs/Demo-20261201T000000Z"
        put(root, run + "/mod/Demo/About/About.xml", ABOUT % ("x.demo", "1.0"))
        put(root, run + "/mod/Demo/Defs/a.xml", "<Defs/>")
        put(root, "runs/Never-20261201T000000Z/mod/Never/About/About.xml", ABOUT % ("x.never", "1.0"))
        put(root, run + "/DONE", "")
        git(root, "add", "-A")
        git(root, "commit", "-qm", "done")
        os.remove(os.path.join(root, run, "DONE"))
        put(root, run + "/mod/Demo/About/About.xml", ABOUT % ("x.demo", "1.1"))
        git(root, "commit", "-qam", "goes on")
        put(root, run + "/mod/Demo/Defs/a.xml", "<Defs>live edit</Defs>")
        rm = os.path.join(d, "rm")
        os.makedirs(rm)
        git(d, "init", "-q", rm)
        put(rm, "src/RimMandrake/Main/About/About.xml", ABOUT % ("x.main", "3"))
        git(rm, "add", "-A")
        git(rm, "commit", "-qm", "m")
        git(rm, "update-ref", "refs/remotes/origin/main", "HEAD")
        inv = B.inventory(root, rm)
        self.assertEqual(inv["none"], ["Never-20261201T000000Z"])
        got = inv["runs"]["Demo"]["folders"]["Demo"]
        self.assertEqual((got["version"], inv["runs"]["Demo"]["live"]), ("1.0", True))
        to = B.export(got, os.path.join(d, "store"))
        with open(os.path.join(to, "Defs", "a.xml")) as fh:
            self.assertEqual(fh.read(), "<Defs/>")
        with open(os.path.join(to, "About", "About.xml")) as fh:
            self.assertIn("<li>1.7</li>", fh.read())


def t_together_plays_the_newest_copy(self):
    inv = {"runs": {"SharedBiomeEngine": {"folders": {"HugeThings": b("HugeThings", tree="engine")}},
                    "Demo": {"folders": {"Demo": b("Demo", tree="own"), "HugeThings": b("HugeThings", tree="new"), "Tool": b("Tool", tree="t9")}},
                    "Old": {"folders": {"Tool": b("Tool", tree="t5"), "Demo": b("Demo", tree="carried")}}},
           "main": {"Demo": b("Demo", tree="landed"), "Tool": b("Tool", tree="t7"), "HugeThings": b("HugeThings", tree="m")}}
    age = {"engine": 1, "own": 5, "landed": 6, "carried": 99, "new": 99, "t5": 5, "t7": 7, "t9": 9, "m": 99}
    one = B.one_copy(inv, when=lambda x: age[x["tree"]])
    self.assertEqual({k: v["tree"] for k, v in one.items()}, {"HugeThings": "engine", "Demo": "landed", "Tool": "t9"})
    age["own"] = 7
    self.assertEqual(B.one_copy(inv, when=lambda x: age[x["tree"]])["Demo"]["tree"], "own")
    # a picture put into main's old copy is no landing of the finished build
    own, landed = inv["runs"]["Demo"]["folders"]["Demo"], inv["main"]["Demo"]
    for mine, mains, wins in (("0.2.0", "", "own"), ("0.10.0", "0.9.9", "own"), ("0.4.2", "1.0.0", "landed"), ("1.0", "1.0", "landed")):
        own["version"], landed["version"] = mine, mains
        age["own"] = 5
        self.assertEqual(B.one_copy(inv, when=lambda x: age[x["tree"]])["Demo"]["tree"], wins, (mine, mains))


def t_concurrent_export_keeps_published_build(self):
    with tempfile.TemporaryDirectory() as d:
        git(d, "init", "-q")
        about = ABOUT % ("x.demo", "1.0")
        put(d, "Demo/About/About.xml", about)
        git(d, "add", "-A")
        git(d, "commit", "-qm", "build")
        build = B.build(d, "HEAD", "Demo", "main")
        store = os.path.join(d, "store")
        published = os.path.join(store, "Demo@" + build["tree"])
        shipped_parts = B.shipped_parts

        def competing_export(*args):
            put(published, "About/About.xml", about)
            put(published, "Defs/winner.xml", "<Defs/>")
            return shipped_parts(*args)

        with unittest.mock.patch.object(B, "shipped_parts", competing_export):
            self.assertEqual(B.export(build, store), published)
        self.assertTrue(os.path.isfile(os.path.join(published, "Defs", "winner.xml")))
        self.assertEqual(os.listdir(store), [os.path.basename(published)])


def t_the_load_order_keeps_what_the_mods_ask(self):
    ids = [x["pid"] for x in B.order([b("Beast", after=["x.plants"]), b("Plants", deps=["x.lib"]), b("Lib"), b("First", before=["x.lib"])])]
    self.assertEqual(ids, ["x.first", "x.lib", "x.plants", "x.beast"])
    # c and d ask to load after each other; what stands after the ring still stands after both
    ring = [x["pid"] for x in B.order([b("After", after=["x.c", "x.d"]), b("C", after=["x.d"]), b("D", after=["x.c"], deps=["x.lib"]), b("Lib", after=["x.c"])])]
    self.assertEqual(ring[-1], "x.after")
    self.assertLess(ring.index("x.lib"), ring.index("x.d"))


def t_biomes_stands_after_its_parts(self):
    with tempfile.TemporaryDirectory() as d:
        text = json.dumps({"compose_wave": 1, "entries": [{"source": "Stillsand", "wave": 1}, {"source": "Later", "wave": 2}]})
        with unittest.mock.patch.object(B, "git", lambda *a, **k: text):
            lst = [b("Beast", after=[B.BIOMES]), b("Later"), b("Stillsand")]
            got = [x["pid"] for x in B.order(B.biomes_stub(lst, d))]
            self.assertEqual(B.biomes_stub([b("Beast")], d), [b("Beast")])
        self.assertLess(got.index("x.stillsand"), got.index(B.BIOMES))
        self.assertLess(got.index(B.BIOMES), got.index("x.beast"))
        with open(os.path.join(d, B.STUB, "About", "About.xml"), "rb") as fh:
            self.assertEqual(B.read_about(fh.read())["pid"], B.BIOMES)


def t_the_next_missing_cell_plays(self):
    cs = cells(pairs=[(9, "A", "B", ["x"])])
    self.assertEqual([c["kind"] for c in cs], ["without", "without", "alone", "alone", "together", "together", "together", "pair"])
    cs = [c for c in cs if c["kind"] == "alone"]
    self.assertEqual((cs[0]["biome"], cs[1]["biome"]), ("RM_A", P.PLAIN))
    self.assertNotIn(cs[0]["key"], [c["key"] for c in cells([row(cs[0])])])
    fault = row(cs[0], ended="FAULT: the bridge")
    self.assertIn(cs[0]["key"], [c["key"] for c in cells([fault])])
    self.assertNotIn(cs[0]["key"], [c["key"] for c in cells([fault, fault])])
    back = row(cs[0], ended="GIVEN BACK on day 2")
    self.assertIn(cs[0]["key"], [c["key"] for c in cells([back] * 5)])
    newer = [dict(ALONE[0], trees=[("A", "t2"), ("Lib", "t1")]), ALONE[1]]
    self.assertEqual([c["name"] for c in cells([row(cs[0]), row(cs[1])], alone=newer) if c["kind"] == "alone"], ["A"])


def t_again_replays_original_builds(self):
    original = b("A", tree="original", run="A-run", deps=["x.lib"])
    lib = b("Lib", run="A-run")
    other_lib = b("Lib", tree="other", run="Lib-run")
    newest = b("A", tree="newest")
    inv = {"runs": {"A": {"folders": {"A": original, "Lib": lib}},
                    "Lib": {"folders": {"Lib": other_lib}}}, "main": {"A": newest}}
    with unittest.mock.patch.object(B, "one_copy", return_value={"A": newest, "Lib": other_lib}), \
            unittest.mock.patch.object(B, "workshop", return_value={}):
        lists = F.Lists(inv)
    again = P.cell("again", "A", ["A"], [("A", "original"), ("Lib", "t1")], P.PLAIN)
    self.assertEqual(lists.lst(again), ([lib, original], [], [lib, original]))


def t_a_list_that_starts_no_game_is_a_reading(self):
    c = cells()[0]
    self.assertNotIn(c["key"], [x["key"] for x in cells([row(c, ended="NO NEW GAME: NullReferenceException")])])

    class Dead:
        """A game whose new games fail with an exception, but for the ones that `good` names; with no `boom` it only stays dead."""
        def __init__(self, good=(), boom=True):
            self.good, self.boom, self.n = good, boom, 0

        def log(self):
            return "/nowhere"

        def sc(self, *_a):
            return {"success": True}

        def call(self, tool, **_k):
            if tool == "jawa/drain_log":
                return {"success": True, "messages": [{"type": "Error", "text": "Exception from asynchronous event: " + ("other" if self.n == 3 else "null"), "repeats": 1}] if self.n and self.boom else []}
            if tool == "rimworld/start_debug_game_ready":
                self.n += 1
                return {"success": self.n in self.good}
            return {"status": "entry"}
    g, r = Dead(), {}
    Y.play(g, "RM_A", days=10, row=r)
    self.assertTrue(r["ended"].startswith("NO NEW GAME: Exception from asynchronous"))
    self.assertEqual((g.n, len(r["messages"]), r["messages"][0]["count"]), (8, 2, 7))
    self.assertEqual(r["did"]["failedStarts"],
                     ["Exception from asynchronous event: " + ("other" if i == 3 else "null")
                      for i in range(1, 9)])
    self.assertEqual(r["ended"], "NO NEW GAME: Exception from asynchronous event: null")
    g, r = Dead(good=[3]), {}                           # chance let the third start through: the play goes on, and the row keeps the two
    with unittest.mock.patch.object(Y, "days_of", lambda *a, **_k: a[4]):
        Y.play(g, "RM_A", days=10, row=r)
    self.assertEqual((len(r["did"]["failedStarts"]), r["ended"]), (2, None))
    with unittest.mock.patch.object(Y.time, "sleep", lambda _s: None):      # no exception of the list: the machine's fault, to be tried again
        self.assertRaises(G.Fault, Y.play, Dead(boom=False), "RM_A", days=10, row=r)


def t_a_fault_is_proved_twice(self):
    cs = [c for c in cells() if c["kind"] == "alone"]
    one = row(cs[0], [error("boom"), error("from the lib"), error("mine", ours=True)])
    base = row([c for c in cells() if c["kind"] == "without" and c["name"] == "A"][0], [error("from the lib")])
    again = [c for c in cells([one, base]) if c["kind"] == "again"]
    self.assertEqual([c["name"] for c in again], ["A"])
    self.assertEqual(P.proved(ALONE[0], P.done([one, base])), [])
    interrupted = row(again[0], [error("boom")], ended="FAULT: the bridge")
    self.assertEqual(P.proved(ALONE[0], P.done([one, base, interrupted])), [])
    two = row(again[0], [error("boom"), error("once only")])
    self.assertEqual([x[0] for x in P.proved(ALONE[0], P.done([one, base, two]))], ["boom"])
    load = row(cs[0], [error("a def has no class", days=["start"])])
    self.assertEqual([c for c in cells([load]) if c["kind"] == "again"], [])
    self.assertEqual(P.proved(ALONE[0], P.done([load])), [])       # nobody has seen the list without the mod yet
    self.assertEqual([x[0] for x in P.proved(ALONE[0], P.done([load, base]))], ["a def has no class"])


def t_the_mods_behind_a_shared_fault_are_found(self):
    units = ["m%02d" % i for i in range(23)]
    for guilty in ({"m03", "m17"}, {"m08"}, {"m00", "m11", "m22"}):
        seen, steps = {}, 0
        while True:
            state, s = P.ddmin_next(units, seen.get)
            if state == "found":
                break
            seen[s] = guilty <= s
            steps += 1
            self.assertLess(steps, 120)
        self.assertEqual(set(s), guilty)


def t_a_new_fault_of_the_whole_list_asks_for_a_part(self):
    c = [c for c in cells() if c["kind"] == "together"][0]
    known = row([c for c in cells() if c["kind"] == "alone"][0], [error("alone too")])
    got = [x for x in cells([known, row(c, [error("alone too"), error("only together", days=[2])], trees=["A@t1", "B@t1"])]) if x["kind"] == "part"]
    self.assertEqual([(x["target"], x["days"]) for x in got], [("only together", 3)])


def t_the_games_own_list_names_the_double_owners(self):
    with tempfile.TemporaryDirectory() as d:
        for n in "AB":
            put(d, "%s/Assemblies/Asm%s.dll" % (n, n), "")
            put(d, "%s.cs/x.cs" % n, "")
        put(d, "A.cs/x.cs", '[HarmonyPatch(typeof(Pawn), "Kill")] class P { static bool Prefix() { return false; } }')
        put(d, "B.cs/x.cs", '[HarmonyPatch(typeof(Plant), "Print")] class Q { static void Postfix() { } }')      # its class never applies it
        by = [{"kind": "prefix", "assembly": "AsmA", "patch": "P.Prefix", "priority": 400}, {"kind": "postfix", "assembly": "AsmB", "patch": "Q.Dyn", "priority": 400},
              {"kind": "postfix", "assembly": "VEF", "patch": "V.P", "priority": 400}]
        with unittest.mock.patch.object(O, "twins", lambda _f: []):
            found, _ = O.look({n: os.path.join(d, n) for n in "AB"}, {n: os.path.join(d, n + ".cs") for n in "AB"}, {"A": "A", "B": "B"},
                              [{"type": "Verse.Pawn", "method": "Kill", "by": by}])
        self.assertEqual([(r["what"], sorted(r["by"]), r["weight"]) for r in found], [("Pawn.Kill", ["A", "B"], 4)])
        self.assertEqual(O.pairs(found, {"A": "A", "B": "B"}), [(4, "A", "B", ["Pawn.Kill"])])


def t_the_twins_are_found_by_a_python_with_no_lxml(self):
    with tempfile.TemporaryDirectory() as d:
        put(d, "harness/def_twins.py", "import lxml.etree\ndef twins(mods):\n    return [('ThingDef', 'RM_X', [(m, f, ('ThingDef', f)) for m, f in sorted(mods.items())])]\n")
        put(d, "harness/run_tools/x.py", "")
        with unittest.mock.patch.object(O.B, "HANSOLO", d), unittest.mock.patch.dict(sys.modules, {"lxml": None, "lxml.etree": None}):
            sys.modules.pop("def_twins", None)
            (kind, name, at), = O.twins({"A": "/a", "B": "/b"})
            self.assertEqual((kind, name, [m for m, _, _ in at], len({c for _, _, c in at})), ("ThingDef", "RM_X", ["A", "B"], 2))
            put(d, "harness/def_twins.py", "raise OSError('no such tree')\n")
            with self.assertRaisesRegex(RuntimeError, "(?s)could not look.*no such tree"):
                O.twins({"A": "/a"})


def t_harmony_overloads_have_separate_owners(self):
    class Bridge:
        def sc(self, *_args):
            return {"result": "(3 total)"}

        def call(self, *_args, **_kwargs):
            return {"methods": [
                {"declaringType": "Verse.Pawn", "method": "Foo", "prefixes": [
                    {"patchAssembly": assembly, "patchMethod": assembly + ".Prefix", "priority": 400}]}
                for assembly in ("AsmA", "AsmB")] + [
                {"declaringType": "Verse.Pawn", "method": "Bar", "prefixes": [
                    {"patchAssembly": assembly, "patchMethod": assembly + ".BarPrefix", "priority": 400}
                    for assembly in ("AsmA", "AsmB")]}]}

    recorded = F.patches(Bridge(), ["Pawn"])
    with tempfile.TemporaryDirectory() as d:
        for n in "AB":
            put(d, "%s/Assemblies/Asm%s.dll" % (n, n), "")
        folders = {n: os.path.join(d, n) for n in "AB"}
        with unittest.mock.patch.object(O, "twins", return_value=[]):
            found, _ = O.look(folders, folders, {"A": "A", "B": "B"}, recorded["methods"])
    self.assertEqual(recorded["read"], 3)
    self.assertEqual([(r["what"], sorted(r["by"])) for r in found], [("Pawn.Bar", ["A", "B"])])


def t_the_log_file_gives_every_message(self):
    text = ("=== Waylith log ===\n2026-12-28 05:10:07.450 ERROR [Verse] Boom 12\n[Ref 1]\n   at A.B.C()\n    at Verse.Log.Error(String text) [0x71]\n"
            "2026-12-28 05:10:07.510  INFO [Verse] fine\n    at X.Y() [0x0]\n2026-12-28 05:10:07.600  WARN [Verse] careful\n    at X.Y() [0x0]\n")
    self.assertEqual([(k, t.split("\n")[0]) for k, t, _n, _s in Y.file_messages(text)], [("Error", "Boom 12"), ("Warning", "careful")])
    self.assertIn("A.B.C", Y.file_messages(text)[0][3])
    tick = "Exception ticking %s (at (123, 0, 127)): System.NullReferenceException: Object reference.\n[Ref 1]\n   at RimWorld.%s() in A.dll:token 0x1+0x37"
    self.assertEqual(Y.signature(tick % ("Tzaeru", "Plant.TickLong")), "Exception ticking a thing in RimWorld.Plant.TickLong: System.NullReferenceException: Object reference.")
    self.assertEqual(Y.signature(tick % ("Shen", "Plant.TickLong")), Y.signature(tick % ("Old Lumi", "Plant.TickLong")))
    self.assertNotEqual(Y.signature(tick % ("Shen", "Plant.TickLong")), Y.signature(tick % ("Shen", "Pawn.Tick")))


def t_a_tick_that_the_bridge_drives_is_the_mods(self):
    foot = "\n  at JawaBench.Advance.Step ()\n  at RimBridgeServer.X.Y ()"
    self.assertTrue(Y.of_the_bridge("  at Verse.GenSpawn.Spawn ()" + foot))
    self.assertFalse(Y.of_the_bridge("  at Verse.Pawn.Tick ()\n  at Verse.TickManager.DoSingleTick ()" + foot))
    self.assertFalse(Y.of_the_bridge("  at MyMod.Comp.PostSpawnSetup ()" + foot))


def t_no_play_passes_ten_days(self):
    self.assertRaises(ValueError, Y.play, None, "RM_A", days=11)
    self.assertLess((Y.MAX_DAYS - 1) * Y.DAY + Y.LAST + 3000, 10 * Y.DAY)
    self.assertLessEqual(max(c["days"] for c in cells(pairs=[(9, "A", "B", ["x"])])), Y.MAX_DAYS)

    advances, timings = [], []
    r = quiet_play(advances, timings)
    self.assertEqual(r["ended"], "whole")
    self.assertEqual(len(r["daily"]), 10)
    self.assertGreater(sum(advances), 9 * Y.DAY)
    self.assertLessEqual(sum(advances), 9.75 * Y.DAY)
    self.assertLess(sum(advances) + sum(timings), 10 * Y.DAY)


def quiet_play(advances, timings, **how):
    def advance(_g, n):
        advances.append(n)
        return {"executed": n, "state": "done", "stepMs": 1, "maxFrameMs": 1}

    calm = {"advance": advance, "heap": lambda _g: {"usedMB": 1},
            "pawns": lambda _g: {"colonists": 5, "all": 5, "downed": 0, "jobs": []}, "fresh": lambda *_a: [],
            "site": lambda *_a: {}, "settle": lambda _g: {}, "save_load": lambda *_a: {}}

    class Quiet:
        def log(self):
            return "/nowhere"

        def sc(self, *_a):
            return {}

        def call(self, _tool, **kwargs):
            if "ticks" in kwargs:
                timings.append(kwargs["ticks"])
            return {"success": True, "messages": []}

    with contextlib.ExitStack() as st:
        for n, f in calm.items():
            st.enter_context(unittest.mock.patch.object(Y, n, f))
        return Y.play(Quiet(), "RM_A", days=10, say=lambda _x: None, **how)


def t_a_waiting_run_gets_the_game(self):
    asked = iter([False, True])
    r = quiet_play([], [], stop=lambda: next(asked))
    self.assertEqual((r["days"], r["ended"][:19]), (2.0, "GIVEN BACK on day 2"))
    self.assertFalse(P.whole(r))


def t_a_held_game_is_never_taken(self):
    state = {"NomadH3": "HELD", "NomadH4": "FREE", "NomadH5": "FREE", "NomadH6": "FREE"}
    lock = types.SimpleNamespace(check_game=lambda n: n, query=lambda n: {"state": state[n]}, lock_path=lambda n: n)
    wait = types.SimpleNamespace(live_tickets=lambda p: ["someone"] if p == "NomadH4" else [])
    with unittest.mock.patch.dict(sys.modules, game_lock=lock, game_wait=wait), unittest.mock.patch.object(F, "running", lambda n: n == "NomadH5"):
        self.assertEqual(F.free(F.NOMAD), ["NomadH6"])
    for n in F.NOMAD + F.GUARDIAN:
        self.assertIn("H", n)                       # headless games only: never ArchBig, ArchSmall or a game with a picture


def t_his_laptop_comes_first(self):
    text = "{ 3.1 %s 4.0 }\n/dev/disk3s5 926 864 %d 97%% 7 3 2%% /System/Volumes/Data\n  \"HIDIdleTime\" = %d\n"
    away, here = 4000 * 10**9, 5 * 10**9
    self.assertIsNone(F.room(F.read_nomad(text % ("5.2", 36, away)), 3))
    self.assertIn("load", F.room(F.read_nomad(text % ("10.0", 36, away)), 0))
    self.assertIn("GB free", F.room(F.read_nomad(text % ("5.2", 15, away)), 0))
    self.assertIsNone(F.room(F.read_nomad(text % ("5.2", 36, here)), 0))
    self.assertIn("he uses", F.room(F.read_nomad(text % ("5.2", 36, here)), 1))


def t_a_look_that_failed_says_so(self):
    dead = types.SimpleNamespace(returncode=255, stdout="", stderr="no route")
    self.assertIn("COULD NOT LOOK", F.room(F.nomad(run=lambda *_a, **_k: dead), 0))
    self.assertIn("COULD NOT LOOK", F.room(F.read_nomad("nonsense"), 0))
    self.assertIn("COULD NOT LOOK", F.fetch(run=lambda *_a, **_k: dead))
    with unittest.mock.patch.object(F, "off", lambda: "COULD NOT LOOK at the control store: x"), contextlib.redirect_stdout(io.StringIO()) as said:
        self.assertEqual(F.tick(), 1)
    self.assertIn("no lane starts", said.getvalue())


def t_only_new_rows_come_over(self):
    sent = []

    def ran(argv, input=None, **_k):          # the far shell is this one: the command runs as Guardian would run it
        p = subprocess.run(["sh", "-c", argv[-1]], capture_output=True, text=True)
        sent.append((argv, p.stdout))
        return p
    with tempfile.TemporaryDirectory() as there, tempfile.TemporaryDirectory() as here, \
            unittest.mock.patch.dict(os.environ, IDLE_PLAY_HOME=here), unittest.mock.patch.dict(F.GUARDIAN_ENV, IDLE_PLAY_HOME=there):
        far, near = os.path.join(there, "rows.jsonl"), os.path.join(here, "rows.guardian.jsonl")

        def read():
            self.assertIsNone(F.fetch(run=ran))
            with open(near) as fh:
                return fh.read()
        self.assertEqual(read(), "")                                                   # no far file yet
        put(there, "rows.jsonl", '{"n": "FIRSTROW"}\n')
        self.assertEqual(read(), '{"n": "FIRSTROW"}\n')
        with open(far, "a") as fh:
            fh.write('{"n": "SECONDROW"}\n{"n": "HALF')                                # a row that is still being written
        self.assertEqual(read(), '{"n": "FIRSTROW"}\n{"n": "SECONDROW"}\n')
        self.assertNotIn("FIRSTROW", sent[-1][1])                                      # a row that is here does not cross again
        put(there, "rows.jsonl", '{"n": "OTHERFILE"}\n{"n": "AFTERVOID"}\n{"n": "AND ONE MORE ROW"}\n')     # voided and begun anew
        self.assertEqual(read(), '{"n": "OTHERFILE"}\n{"n": "AFTERVOID"}\n{"n": "AND ONE MORE ROW"}\n')
        self.assertIn("Compression=yes", sent[-1][0])


def t_the_off_switch_stops_the_tick(self):
    class Unreadable(Exception):
        pass
    asked = []
    control = types.SimpleNamespace(Unreadable=Unreadable, blocked=lambda spec: asked.append(spec) or "off by the Conductor")
    with unittest.mock.patch.dict(sys.modules, control=control), contextlib.redirect_stdout(io.StringIO()) as said:
        self.assertEqual(F.tick(), 0)
    self.assertEqual((asked, said.getvalue()), ([{"family": "idle_play"}], "no lane starts: off by the Conductor\n"))


def t_both_machines_play_different_cells(self):
    cs = cells(pairs=[(9, "A", "B", ["x"])])
    sent = {}

    def ran(argv, input=None, **_k):
        sent["cells"] = json.loads(input)
        return types.SimpleNamespace(returncode=sent["rc"], stdout="said", stderr="")
    switch = types.SimpleNamespace(switched=lambda _h: None)
    with tempfile.TemporaryDirectory() as d, unittest.mock.patch.dict(os.environ, IDLE_PLAY_HOME=d), \
            unittest.mock.patch.dict(sys.modules, host_work_switch=switch), contextlib.redirect_stdout(io.StringIO()):
        sent["rc"] = F.TAKEN_NOT
        self.assertEqual(F.guardian_part(cs, run=ran, now=1000.0), 0)
        self.assertEqual(len(F.free_cells(cs, now=1001.0)), len(cs))
        sent["rc"] = 0
        F.guardian_part(cs, run=ran, now=1000.0)
        keys = {c["key"] for c in sent["cells"]}
        self.assertNotIn("together", {c["kind"] for c in sent["cells"]})
        self.assertFalse(keys & {c["key"] for c in F.free_cells(cs, now=1001.0)})
        self.assertEqual(len(F.free_cells(cs, now=1000.0 + F.GIVEN_S + 1)), len(cs))


def t_the_game_goes_back_as_it_was(self):
    with tempfile.TemporaryDirectory() as d:
        g = G.Game.__new__(G.Game)
        g.name, g.mods, g.room, g.cfg = "T", os.path.join(d, "Mods"), os.path.join(d, "room"), os.path.join(d, "Config", "ModsConfig.xml")
        before = "<ModsConfigData><activeMods>\n<li>ludeon.rimworld</li></activeMods></ModsConfigData>"
        put(d, "Config/ModsConfig.xml", before)
        put(d, "Mods/Demo/About/About.xml", ABOUT % ("x.demo", "another run's"))
        put(d, "Mods/123/About/About.xml", ABOUT % ("x.lib", "steam"))
        put(d, "src/Demo/About/About.xml", ABOUT % ("x.demo", "ours"))
        put(d, "src/Lib/About/About.xml", ABOUT % ("x.lib", "ours"))
        g.put_mods({"Demo": (os.path.join(d, "src", "Demo"), "t1"), "Lib": (os.path.join(d, "src", "Lib"), "t1")})
        g.put_list(["ludeon.rimworld", "x.demo"])
        g.put_list(["ludeon.rimworld", "x.lib"])
        self.assertEqual((sorted(os.listdir(g.mods)), g.active()), (["Demo", "Lib"], ["ludeon.rimworld", "x.lib"]))
        g.restore()
        with open(g.cfg) as fh:
            self.assertEqual(fh.read(), before)
        self.assertEqual(sorted(os.listdir(g.mods)), ["123", "Demo"])
        with open(os.path.join(g.mods, "Demo", "About", "About.xml")) as fh:
            self.assertIn("another run's", fh.read())
        # a lane that died (the crash of 2026-12-27) gives no old list to a run that wrote its own since
        g.put_list(["ludeon.rimworld", "x.demo"])
        theirs = before.replace("ludeon.rimworld", "their.mod")
        put(d, "Config/ModsConfig.xml", theirs)
        g.put_list(["ludeon.rimworld", "x.lib"])
        with open(g.cfg) as fh:
            text = fh.read()
        put(d, "Config/ModsConfig.xml", text.replace("\n", "\r\n"))    # the game's own writing of the same list
        g.restore()
        with open(g.cfg) as fh:
            self.assertEqual(fh.read(), theirs)
        g.put_list(["ludeon.rimworld", "x.demo"])
        put(d, "Config/ModsConfig.xml", theirs)
        g.restore()
        with open(g.cfg) as fh:
            self.assertEqual(fh.read(), theirs)
        self.assertEqual(os.listdir(os.path.join(d, "Config")), ["ModsConfig.xml"])


def t_stop_failure_blocks_mod_changes(self):
    g = G.Game.__new__(G.Game)
    g.name, g.letter, g.rb = "SteveH1", "x", None
    g._gi = unittest.mock.Mock(return_value=(1, "stop refused"))
    with self.assertRaisesRegex(G.Fault, "stop refused"):
        g.down()
    g._gi.assert_called_once_with("stop", "--instance", "x")


def t_a_page_is_in_the_form_of_a_fix_pass(self):
    c = cells()[0]
    r1, r2 = row(c, [error("boom #1. (x)", count=40)]), row(c, [error("boom #1. (x)", count=3)])
    text = F.page("A", "A 1.0", [("boom #1. (x)", r1["messages"][0], [r1, r2])])
    self.assertRegex(text, r"(?m)^## F1\. boom")
    self.assertIn("40 times", text)
    self.assertIn(c["key"], text)
    # one bad patch gives many red lines at the start: one finding
    r1 = row(c, [error("no gun #", ("start",)), error("no hat", ("start",)), error("boom", count=2)])
    text = F.page("A", "A 1.0", [(m["sig"], m, [r1]) for m in r1["messages"]])
    self.assertRegex(text, r"(?m)^## F1\. 2 red lines while the list loads, the first: no gun $")
    self.assertRegex(text, r"(?m)^## F2\. boom$")
    self.assertRegex(text, r"(?m)^  - `no hat`$")


def t_the_size_of_a_save_is_asked_of_the_disk(self):
    with tempfile.TemporaryDirectory() as d:
        put(d, "Saves/idle_play.rws", "12345")

        class Here:
            data, far = d, False

            def call(self, *_a, **_k):
                raise AssertionError("the bridge reads every save of the folder")
        self.assertEqual((Y.save_size(Here(), "idle_play"), Y.save_size(Here(), "none")), (5, None))


def t_a_page_reaches_its_run(self):
    r1 = row(cells()[0], [error("boom #1. (x)", count=40)])
    text = F.page("A", "A 1.0", [("boom #1. (x)", r1["messages"][0], [r1])])
    with tempfile.TemporaryDirectory() as d, unittest.mock.patch.object(B, "HANSOLO", d):
        box = os.path.join(d, "runs", "A-1", "inbox")
        self.assertFalse(F.deliver("A-1", text))            # a run whose folder is gone gets none
        put(d, "runs/A-1/inbox/read/20260101T000000Z_findings_idle_play.md", "Build: older")
        put(d, "runs/A-1/inbox/20260102T000000Z_findings_idle_play.md", "last week's page")
        put(d, "runs/A-1/inbox/20260102T000000Z_findings_review_001.md", "a review")
        self.assertTrue(F.deliver("A-1", text))
        self.assertFalse(F.deliver("A-1", text.replace("40 times", "41 times")))
        left = sorted(x for x in os.listdir(box) if x.endswith(".md"))
        self.assertEqual([x.partition("_")[2] for x in left], ["findings_review_001.md", "findings_idle_play.md"])
        self.assertFalse(F.deliver("A-1", "Build: older"))     # it was read


def t_a_page_is_written_to_outbox_and_inbox(self):
    planned = {c["kind"]: c for c in cells(alone=ALONE[:1], units=("A",)) if c["name"] == "A"}
    alone = planned["alone"]
    again = P.cell("again", alone["name"], ALONE[0]["units"], ALONE[0]["trees"], alone["biome"])
    played = [row(planned["without"]), row(alone, [error("boom")]), row(again, [error("boom")])]
    lists = types.SimpleNamespace(alone=lambda: ALONE[:1],
                                  inv={"runs": {"A": {"run": "A-1", "folders": {"A": b("A")}}}})
    with tempfile.TemporaryDirectory() as d, unittest.mock.patch.object(B, "HANSOLO", d), \
            unittest.mock.patch.dict(os.environ, IDLE_PLAY_HOME=os.path.join(d, "idle")):
        inbox = os.path.join(d, "runs", "A-1", "inbox")
        os.makedirs(inbox)
        F.pages(lists, played)
        with open(os.path.join(d, "idle", "outbox", "findings", "A.md"), encoding="utf-8") as fh:
            outbox_page = fh.read()
        delivered, = os.listdir(inbox)
        with open(os.path.join(inbox, delivered), encoding="utf-8") as fh:
            self.assertEqual(outbox_page, fh.read())
        self.assertIn("## F1. boom", outbox_page)


def t_the_table_reads_a_row_of_any_end(self):
    self.assertEqual(F.flat(row(cells()[0], ended="FAULT: x"))["ended"], "FAULT: x")
    self.assertEqual(set(F.flat(row(cells()[0]))), set(F.COLUMNS))


def main():
    bad = 0
    for f in (t_a_build_is_a_commit,
              t_together_plays_the_newest_copy,
              t_concurrent_export_keeps_published_build,
              t_the_load_order_keeps_what_the_mods_ask,
              t_biomes_stands_after_its_parts,
              t_the_next_missing_cell_plays,
              t_again_replays_original_builds,
              t_a_list_that_starts_no_game_is_a_reading,
              t_a_fault_is_proved_twice,
              t_the_mods_behind_a_shared_fault_are_found,
              t_a_new_fault_of_the_whole_list_asks_for_a_part,
              t_the_games_own_list_names_the_double_owners,
              t_harmony_overloads_have_separate_owners,
              t_the_twins_are_found_by_a_python_with_no_lxml,
              t_the_log_file_gives_every_message,
              t_a_tick_that_the_bridge_drives_is_the_mods,
              t_no_play_passes_ten_days,
              t_a_waiting_run_gets_the_game,
              t_a_held_game_is_never_taken,
              t_his_laptop_comes_first,
              t_a_look_that_failed_says_so,
              t_only_new_rows_come_over,
              t_the_off_switch_stops_the_tick,
              t_both_machines_play_different_cells,
              t_the_game_goes_back_as_it_was,
              t_stop_failure_blocks_mod_changes,
              t_a_page_is_in_the_form_of_a_fix_pass,
              t_a_page_reaches_its_run,
              t_a_page_is_written_to_outbox_and_inbox,
              t_the_size_of_a_save_is_asked_of_the_disk,
              t_the_table_reads_a_row_of_any_end,):
        c = unittest.TestCase()
        try:
            f(c)
            print("PASS " + f.__name__)
        except Exception:  # noqa: BLE001 - one red test does not hide the others
            bad += 1
            print("FAIL " + f.__name__ + "\n" + traceback.format_exc())
        finally:
            c.doCleanups()
    print("%d failed" % bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
