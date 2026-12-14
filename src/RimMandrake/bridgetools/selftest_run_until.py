#!/usr/bin/env python3
"""Selftest: the generic hands of BRIDGE v2.0 (JawaBenchPathCore.cs, JawaBenchHandsCore.cs and the run they start). Page:
design/specs/2026-11-23-bridge-v2-hands/boundary.md; one test per promise: the 18 checks of the item, and 2 for the acts inside a
run. Each plant breaks one rule of a copy of a core and must turn its named check red (the item's plants are marked *). No game,
no bridge. Without dotnet.exe it FAILS as UNMEASURED.
Run: python3 src/RimMandrake/bridgetools/selftest_run_until.py [--no-plants]"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
import selftest_scene_tick_wiring as SLICE  # noqa: E402

CS = os.path.join(HERE, "JawaBench.BridgeTools")
CORES = ["JawaBenchCondCore.cs", "JawaBenchSceneTickCore.cs", "JawaBenchPathCore.cs", "JawaBenchHandsCore.cs"]
HANDS = os.path.join(CS, "JawaBenchHands.cs")
PROJ = os.path.join(HERE, "RunUntilSelfTest", "RunUntilSelfTest.csproj")
N_UNITS = 30                    # fewer printed = the harness did not run whole


class Unmeasured(Exception):
    pass


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def host_wiring(hands):
    """Compile the production alias branch and reader against a small fake game."""
    alias = re.search(
        r"else if \(of\.IndexOf\(':'\).*?\n                else\s*\{(.*?)\n                }",
        hands, re.S,
    )
    reader = re.search(r"public bool Reader\(object owner,.*?\n            }", hands, re.S)
    binder = re.search(r"HandsIdIndex<Thing> _index;.*?\n            public void Unbind\(string alias\)[^\n]*",
                       hands, re.S)
    cancel = re.search(r'public static Dictionary<string, object> RunUntil\(.*?\n        \{(.*?)\n            if \(a != "start"\)', hands, re.S)
    if not cancel:
        raise Unmeasured("could not extract the production run_until dispatch before start")
    if not alias or not reader or not binder:
        raise Unmeasured("could not extract the production alias branch, reader and bind methods")
    return """
namespace JawaBench.BridgeTools
{
    using P = JawaBenchPathCore;

    internal sealed class HostWiring : IPathHost
    {
        private sealed class Thing
        {
            public int hp = 100;
            public string ThingID;
            public bool Destroyed;
        }

        private static class Time
        {
            public static int frameCount;
        }

        private static class Verse
        {
            internal static class Find
            {
                public static int Walks;
                public static readonly Thing[] Things = { new Thing { ThingID = "A" }, new Thing { ThingID = "B" } };
                public static IEnumerable<Map> Maps
                {
                    get { Walks++; foreach (var thing in Things) yield return new Map(thing); }
                }
            }

            internal sealed class Map
            {
                public readonly Lister listerThings;
                public Map(Thing thing) { listerThings = new Lister(thing); }
            }

            internal sealed class Lister
            {
                public readonly Thing[] AllThings;
                public Lister(Thing thing) { AllThings = new[] { thing }; }
            }
        }

        private static class JawaBenchTerrainTools
        {
            public static Thing HandsFindThing(string id)
            {
                var bare = id.Trim();
                if (bare.StartsWith("Thing_", StringComparison.OrdinalIgnoreCase)) bare = bare.Substring(6);
                foreach (var map in Verse.Find.Maps)
                    foreach (var thing in map.listerThings.AllThings)
                        if (thing.ThingID == bare && !thing.Destroyed) return thing;
                return null;
            }
        }

""" + binder[0] + """
        private sealed class Picture { public string path = "Things/Building/P"; }
        private sealed class RoomSnap { public double id = 7, cellCount = 25, temperature = 25.0; public bool outdoors = false, properRoom = true, usesOutdoorTemperature = false; }
        private static class Drawn
        {
            public static object Of(Thing t, out string why) { why = null; return new Picture(); }
        }
        private static class AmbientTemp
        {
            public static object Of(Thing t, out string why) { why = null; return -25.0; }
        }
        private static class InspectText
        {
            public static object Of(Thing t, out string why) { why = null; return "Chill: -25 C (set -25 C)"; }
        }
        private static class RoomRead
        {
            public static object Of(Thing t, out string why) { why = null; return new RoomSnap(); }
        }

        internal static Dictionary<string, object> CancelRun(World world, string action, string driver, string request)
        {
            var Core = world.Hands;
            Dictionary<string, object> More(Dictionary<string, object> response) => response;
""" + cancel[1] + """
            throw new Exception("the cancel request fell through the dispatcher");
        }

        private readonly World world = new World();
        private JawaBenchHandsCore.Hands Core => world.Hands;
        private readonly Dictionary<string, Thing[]> _bound =
            new Dictionary<string, Thing[]> { { "p", new[] { new Thing() } } };

        private static void Live(Thing t, out object root, out PathValue bad)
        {
            root = t;
            bad = default;
        }

        public bool Root(string of, out object root, out Type staticOf, out PathValue bad)
        {
            staticOf = null;
            root = null;
            bad = default;
            if (of == "thing:P") root = _bound["p"][0];
            else
            {
""" + alias[1] + """
            }
            return root != null;
        }

""" + reader[0] + r"""

        public string ReaderNames(object owner) => "drawn, ambientTemp, inspectString, room";
        public object Comp(object owner, string cls, out string why) { why = ""; return null; }
        public object Leaf(object v, out bool known) { known = false; return null; }
        public int CellIndex(int x, int z, int length, out string why) { why = ""; return -1; }

        [System.Runtime.CompilerServices.ModuleInitializer]
        internal static void CheckHost()
        {
            Program.Check("the_production_cancel_ends_the_drivers_run", () =>
            {
                var h = new HostWiring();
                var w = h.world;
                w.Hands.Open("drv", 600);
                var reply = w.Run("drv", "a", "{\"cmp\":[{\"p\":\"game.tick\"},\">=\",1010]}");
                if (!Equals(reply["success"], true)) throw new Exception("run did not start");
                var cancelled = CancelRun(w, "cancel", "drv", "a");
                if (!cancelled.TryGetValue("why", out var why) || !Equals(why, "cancelled"))
                    throw new Exception("production cancel did not cancel the driver's run");
            });
            Program.Check("the_production_bind_walks_maps_once", () =>
            {
                var h = new HostWiring();
                Verse.Find.Walks = 0;
                Time.frameCount = 1;
                h.world.BindOverride = h.Bind;
                h.world.UnbindOverride = h.Unbind;
                h.Core.Open("drv", 600);
                var reply = h.Core.Bind("drv", "{\"vines\":[\" Thing_A \",\"B\"],\"single\":\"A\"}");
                if (!Equals(reply["success"], true)) throw new Exception("bind refused");
                if (Verse.Find.Walks != 1)
                    throw new Exception("bind walked the maps " + Verse.Find.Walks + " times, expected once");
                if (!ReferenceEquals(h._bound["vines"][0], Verse.Find.Things[0]) ||
                    !ReferenceEquals(h._bound["vines"][1], Verse.Find.Things[1]) ||
                    !ReferenceEquals(h._bound["single"][0], Verse.Find.Things[0]))
                    throw new Exception("bind installed the wrong things");
                Time.frameCount++;
                h.Core.Bind("drv", "{\"single\":\"B\"}");
                if (Verse.Find.Walks != 2 || !ReferenceEquals(h._bound["single"][0], Verse.Find.Things[1]))
                    throw new Exception("bind on the next frame did not refresh the index");
            });
            Program.Check("an_alias_with_no_session_is_unbound", () =>
            {
                var h = new HostWiring();
                h.Core.Open("drv", 600);
                if (P.Read(h, "p", "hp").State != "ok")
                    throw new Exception("the active alias did not resolve");
                h.Core.Finish("drv", false);
                h.world.Play(5);
                if (h.Core.Busy) throw new Exception("the session did not close");
                var r = P.Read(h, "p", "hp");
                if (r.State != "unbound") throw new Exception("closed alias read " + r.State);
            });
            Program.Check("the_production_host_reads_drawn", () =>
            {
                var r = P.Read(new HostWiring(), "thing:P", "drawn.path");
                if (r.State != "ok" || !Equals(r.V, "Things/Building/P"))
                    throw new Exception("drawn.path returned " + r.State + " (" + r.Detail + ")");
            });
            Program.Check("the_production_host_reads_ambient_temp", () =>
            {
                var r = P.Read(new HostWiring(), "thing:P", "ambientTemp");
                if (r.State != "ok" || !Equals(r.V, -25.0))
                    throw new Exception("ambientTemp returned " + r.State + " (" + r.Detail + ")");
            });
            Program.Check("the_production_host_reads_inspect_string", () =>
            {
                var r = P.Read(new HostWiring(), "thing:P", "inspectString");
                if (r.State != "ok" || !Equals(r.V, "Chill: -25 C (set -25 C)"))
                    throw new Exception("inspectString returned " + r.State + " (" + r.Detail + ")");
            });
            Program.Check("the_production_host_reads_room", () =>
            {
                var r = P.Read(new HostWiring(), "thing:P", "room.cellCount");
                if (r.State != "ok" || !Equals(r.V, 25.0))
                    throw new Exception("room.cellCount returned " + r.State + " (" + r.Detail + ")");
            });
        }
    }
}
"""


def units(texts):
    """Build the harness with these core texts, run it -> {unit: "ok" | "FAIL why"}."""
    import winbuild
    d = tempfile.mkdtemp(prefix="RunUntilCore_", dir=winbuild.BUILD_ROOT)
    log = os.path.join(winbuild.BUILD_ROOT, "selftest_run_until.log")
    try:
        for n in CORES:
            with open(os.path.join(d, n), "w", encoding="utf-8") as f:
                f.write(texts[n])
                if n == "JawaBenchPathCore.cs":
                    f.write(host_wiring(texts.get("JawaBenchHands.cs") or read(HANDS)))
        with open(log, "w") as lf:
            sys.stdout.flush()
            saved = os.dup(1)
            os.dup2(lf.fileno(), 1)
            try:
                rc, rec = winbuild.stage_build(PROJ, stage_name="RunUntilSelfTest", extra=("-p:CoreDir=" + winbuild.win(d) + "\\",))
            finally:
                sys.stdout.flush()
                os.dup2(saved, 1)
                os.close(saved)
    except (OSError, SystemExit) as e:
        raise Unmeasured("the harness could not be built: %s" % e)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    if rc:
        raise Unmeasured("the harness build failed (rc %s), log %s" % (rc, log))
    dll = winbuild.staged_win(rec, os.path.dirname(PROJ)) + "\\bin\\Release\\net8.0\\RunUntilSelfTest.dll"
    pr = winbuild.run_interop_captured([winbuild.dotnet_exe(), dll], capture_output=True, text=True, cwd="/mnt/d/Luke/dev", timeout=180)
    out = {}
    for ln in pr.stdout.splitlines():
        if ln.startswith("U "):
            name, _, rest = ln[2:].strip().partition(" ")
            out[name] = rest
    if "U-count %d" % N_UNITS not in pr.stdout or len(out) != N_UNITS:
        raise Unmeasured("the harness printed %d units, want %d: %s" % (len(out), N_UNITS, pr.stderr[-400:]))
    return out


_CLEAN = [None]


def unit(name):
    if _CLEAN[0] is None:
        _CLEAN[0] = units({n: read(os.path.join(CS, n)) for n in CORES})
    return _CLEAN[0].get(name, "FAIL did not run")


def code(path, keep_strings=()):
    """The C# of a file with its comments and its strings blanked: what is wired, not what is described."""
    s = re.sub(r'@"(?:[^"]|"")*"|"(?:\\.|[^"\\\n])*"', lambda m: m[0] if m[0] in keep_strings else '""', read(path))
    return re.sub(r"//[^\n]*", "", re.sub(r"/\*.*?\*/", "", s, flags=re.S))


def wired(*needles):
    """None when the Verse half holds each of these calls, else what is missing: a rule of the core that no tool calls proves nothing."""
    s = re.sub(r"\s+", " ", code(HANDS))
    for n in needles:
        if n not in s:
            return "FAIL JawaBenchHands.cs does not hold: " + n
    return None


# ------------------------------------------------------------------------------------------------ the item's 18 checks
def t_the_slice_promises_hold_in_a_session():
    try:
        u = SLICE.units(read(SLICE.CORE), "session")
    except SLICE.Unmeasured as e:
        raise Unmeasured(str(e))
    red = sorted("%s: %s" % kv for kv in u.items() if kv[1] != "ok")
    acts = wired("new T.SceneRun(")
    body = code(HANDS)
    if acts is None and re.search(r"\bTakeDamage\(|FindPawn\(", body[body.index("> RunUntil("):body.index("> ReadPaths(")]):
        acts = "FAIL jawa/run_until holds an act or a pawn of its own"
    return "ok" if not red and acts is None else (acts or "FAIL " + "; ".join(red))


def t_one_session_one_trace_no_gap():
    return unit("one_session_one_trace_no_gap")


def t_true_at_start_plays_no_tick():
    return unit("true_at_start_plays_no_tick")


def t_hit_wins_over_limit():
    return unit("hit_wins_over_limit")


def t_an_unreadable_value_ends_as_unknown_and_is_named():
    return unit("an_unreadable_value_ends_as_unknown_and_is_named")


def t_a_group_is_frozen():
    return unit("a_group_is_frozen")


def t_private_fields_and_statics_are_read():
    return wired("P.Read(") or unit("private_fields_and_statics_are_read")


def t_a_native_array_is_read_by_cell_through_its_reviewed_indexer():
    """vanilla 1.6 keeps map grids in Unity NativeArrays (SandGrid.depthGrid), which are no IList: the walk indexes one through its
    reviewed indexer (the cell's index from the host), and never calls an indexer that no person reviewed"""
    return unit("a_native_array_is_read_by_cell_through_its_reviewed_indexer")


def t_a_wrong_field_is_an_error_with_the_fields():
    return unit("a_wrong_field_is_an_error_with_the_fields")


def t_a_host_reader_is_read_where_no_member_is():
    for name in ("a_host_reader_is_read_where_no_member_is", "the_production_host_reads_drawn",
                 "the_production_host_reads_ambient_temp", "the_production_host_reads_inspect_string",
                 "the_production_host_reads_room"):
        result = unit(name)
        if result != "ok":
            return result
    return "ok"


def t_an_unreviewed_method_is_refused_by_name():
    return unit("an_unreviewed_method_is_refused_by_name")


def t_a_thousand_reads_change_nothing():
    return unit("a_thousand_reads_change_nothing")


def slice_status_is_available(s):
    # Status must return before either session guard, including while Busy covers closing.
    _, _, body = s.partition("> SceneTickSlice(")
    return re.search(
        r"OnMain<object>\(\(\) =>\s*\{\s*"
        r"cancellationToken\.ThrowIfCancellationRequested\(\);\s*"
        r'string a = \(action \?\? ""\)\.Trim\(\)\.ToLowerInvariant\(\);\s*'
        r'if \(a == "status"\) return SceneTickStatus\(\);',
        body,
    ) is not None


def wired_cancel(hands):
    _, _, body = hands.partition("public static async Task<object> HandsRunUntil(")
    return re.search(
        r"return await ctx\.OnMain<object>\(\(\) =>\s*\{\s*"
        r"cancellationToken\.ThrowIfCancellationRequested\(\);\s*"
        r"return JawaBenchHands\.RunUntil\(action, driver, request, until, limit, speed, record, acts, tickBudgetMs, randState\);",
        body.split("[Tool(", 1)[0],
    ) is not None


def t_only_the_driver_drives_an_open_session():
    if not wired_cancel(read(HANDS)):
        return "FAIL jawa/run_until must send the caller's cancel request to the hands"
    s = code(os.path.join(CS, "JawaBenchSceneTick.cs"), keep_strings=('"status"',))
    if not slice_status_is_available(s):
        return "FAIL jawa/scene_slice status must return before the session guards"
    cancel = re.search(r'if \(a == ""\)\s*\{([^{}]*r\.Force\([^{}]*)\}', s)
    if not cancel or not re.search(r'if \(JawaBenchHands\.Busy\) return Fail\(""\);.*r\.Force\(', cancel[1], re.S):
        return "FAIL jawa/scene_slice can reach Force while a session is open"
    if not re.search(r'if \(a != ""\) return Fail\([^;]*\);\s*if \(JawaBenchHands\.Busy\) return Fail\(""\);', s):
        return "FAIL jawa/scene_slice can start a run while a session is open"
    result = unit("only_the_driver_drives_an_open_session")
    return result if result != "ok" else unit("the_production_cancel_ends_the_drivers_run")


def t_a_taken_session_is_read_and_ended_never_played():
    return unit("a_taken_session_is_read_and_ended_never_played")


def t_a_session_past_its_lease_stays_open_and_paused():
    """Also: the session's clock is wired into the game's frame."""
    if "JawaBenchHands.Frame()" not in code(os.path.join(CS, "JawaBenchSceneTick.cs")):
        return "FAIL JawaBenchSceneTick.Frame does not call JawaBenchHands.Frame"
    return unit("a_session_past_its_lease_stays_open_and_paused")


def t_no_session_no_run():
    return unit("no_session_no_run")


def t_the_slice_tool_still_passes():
    p = subprocess.run([sys.executable, os.path.join(HERE, "selftest_scene_tick_wiring.py"), "--no-plants"], capture_output=True, text=True, timeout=600)
    tool = re.search(r'"jawa/scene_slice"', read(os.path.join(CS, "JawaBenchSceneTick.cs")))
    return "ok" if p.returncode == 0 and "11 of 11 checks passed" in p.stdout and tool else "FAIL exit %d: %s" % (p.returncode, p.stdout[-300:])


def t_no_frame_inside_a_batch():
    """Also: the tool makes its whole batch one hop, and a tool body inside it runs on this hop's own main thread."""
    return wired("JawaBenchHandsCore.OneHop(f => ctx.OnMain(f, cancellationToken)", "class InlineMainThread : IRimBridgeMainThread") or unit("no_frame_inside_a_batch")


def t_a_repeated_id_returns_the_first_reply():
    return unit("a_repeated_id_returns_the_first_reply")


def t_a_changed_repeat_is_refused():
    return unit("a_changed_repeat_is_refused")


def t_a_thrown_act_keeps_the_acts_before_it():
    return unit("a_thrown_act_keeps_the_acts_before_it")


def t_an_alias_with_no_session_is_unbound():
    return unit("an_alias_with_no_session_is_unbound")


def t_an_unreviewed_list_is_never_read():
    return unit("an_unreviewed_list_is_never_read")


def t_bind_index_walks_the_maps_once_and_never_differs():
    """The pure index holds its promise offline, and the game host's bind looks ids up through it."""
    v = unit("bind_index_walks_the_maps_once_and_never_differs")
    return v if v != "ok" else unit("the_production_bind_walks_maps_once")


# ------------------------------------------------------------------------------------------------ added by experiment A
def t_an_act_at_zero_shares_the_hop_that_starts_the_clock():
    return unit("an_act_at_zero_shares_the_hop_that_starts_the_clock")


def t_an_act_on_a_tick_is_any_tool_call():
    return unit("an_act_on_a_tick_is_any_tool_call")


SC, PC, HC, CC = "JawaBenchSceneTickCore.cs", "JawaBenchPathCore.cs", "JawaBenchHandsCore.cs", "JawaBenchCondCore.cs"
PLANTS = [
    ("the production dispatcher refuses the driver's cancel", "the_production_cancel_ends_the_drivers_run", "JawaBenchHands.cs",
     [('if (a == "cancel") return More(Core.Cancel(driver, request));',
       'if (a == "cancel") return new Dictionary<string, object> { { "refused", "NOT_THE_DRIVER" } };')]),
    ("the production bind bypasses its index", "the_production_bind_walks_maps_once", "JawaBenchHands.cs",
     [("var t = _index.Find(id);", "var t = id == null ? _index.Find(id) : JawaBenchTerrainTools.HandsFindThing(id);")]),
    ("every IList can be read", "an_unreviewed_list_is_never_read", PC,
     [("return null;\n        }\n\n        /// <summary>One reading.", "return o as IList;\n        }\n\n        /// <summary>One reading.")]),
    ("the production host uses the wrong reader name", "the_production_host_reads_drawn", "JawaBenchHands.cs",
     [('name == "drawn"', 'name == "picture"')]),
    ("the production host uses the wrong ambientTemp reader name", "the_production_host_reads_ambient_temp", "JawaBenchHands.cs",
     [('name == "ambientTemp"', 'name == "temp"')]),
    ("the production host uses the wrong inspectString reader name", "the_production_host_reads_inspect_string", "JawaBenchHands.cs",
     [('name == "inspectString"', 'name == "inspect"')]),
    ("the production host uses the wrong room reader name", "the_production_host_reads_room", "JawaBenchHands.cs",
     [('name == "room"', 'name == "chamber"')]),
    ("the host's reader is never asked", "a_host_reader_is_read_where_no_member_is", PC,
     [("if (o != null && h.Reader(o, s.Name, out rv, out bad))", "if (o == null && h.Reader(o, s.Name, out rv, out bad))")]),
    ("the host's reader is asked before the members", "a_host_reader_is_read_where_no_member_is", PC,
     [("var a = Member(i == 0 && st != null ? st : o.GetType(), s.Name, i == 0 && st != null);",
       "object rv0; PathValue b0; if (o != null && h.Reader(o, s.Name, out rv0, out b0) && b0.State == null) { o = rv0; last = s.ToString(); continue; } "
       "var a = Member(i == 0 && st != null ? st : o.GetType(), s.Name, i == 0 && st != null);")]),
    ("* a second run starts a new trace", "one_session_one_trace_no_gap", HC,
     [("var run = make(runId, ticks, Cur.Trace);", "var run = make(runId, ticks, Cur.Runs.Count > 0 ? new T.Trace { Session = Cur.Id } : Cur.Trace);")]),
    ("* an unreadable condition value counted as false", "an_unreadable_value_ends_as_unknown_and_is_named", CC,
     [("else if (n.Optional) { v = false;", "else { v = false;")]),
    ("an unknown value with no name", "an_unreadable_value_ends_as_unknown_and_is_named", SC,
     [("d[\"value\"] = n != null && n.Probe != null ? n.Probe.Key : null;", "d[\"value\"] = \"\";")]),
    ("an optional node let through", "an_unreadable_value_ends_as_unknown_and_is_named", HC,
     [("if (d.TryGetValue(\"optional\", out opt) && !(opt is bool && !(bool)opt))", "if (d.TryGetValue(\"nothing\", out opt))")]),
    ("* a group that drops its dead member", "a_group_is_frozen", SC,
     [("t.Has = true; t.Last = r;", "if (r.Status == \"gone\") { _tracks.RemoveAt(i--); continue; } t.Has = true; t.Last = r;")]),
    ("* a read that returns 0 for a gone thing", "a_group_is_frozen", PC,
     [("if (!h.Root(of, out o, out st, out bad)) return bad;", "if (!h.Root(of, out o, out st, out bad)) return bad.State == \"gone\" ? PathValue.Ok(0.0) : bad;")]),
    ("private members not seen", "private_fields_and_statics_are_read", PC,
     [("BindingFlags.Instance | BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly", "BindingFlags.Instance | BindingFlags.Static | BindingFlags.Public | BindingFlags.DeclaredOnly")]),
    ("an error that does not list the fields", "a_wrong_field_is_an_error_with_the_fields", PC,
     [("+ t.FullName + \"; it has: \" + string.Join(\", \", Fields(t, isStatic).ToArray());", "+ t.FullName;")]),
    ("any property is called", "an_unreviewed_method_is_refused_by_name", PC,
     [("if (Reviewed.Contains(ListName(p))) { a.P = p; break; }", "a.P = p; break;")]),
    ("a read with an effect", "a_thousand_reads_change_nothing", PC,
     [("if (Reviewed.Contains(ListName(p))) { a.P = p; break; }", "a.P = p; break;")]),
    ("* a run lock that refuses the session's own driver", "only_the_driver_drives_an_open_session", HC,
     [("if (string.IsNullOrEmpty(driver) || driver != Cur.Driver)", "if (true)")]),
    ("a session that anyone drives", "only_the_driver_drives_an_open_session", HC,
     [("if (string.IsNullOrEmpty(driver) || driver != Cur.Driver)", "if (false)")]),
    ("a taken session may be played", "a_taken_session_is_read_and_ended_never_played", HC, [("return Cur.Taken ? Refusal(", "return false ? Refusal(")]),
    ("a live lease is taken with no name", "a_taken_session_is_read_and_ended_never_played", HC, [("if (!string.IsNullOrEmpty(from) ? from != old : !Cur.LeaseEnded)", "if (!string.IsNullOrEmpty(from) && from != old)")]),
    ("a take leaves the run playing", "a_taken_session_is_read_and_ended_never_played", HC, [("if (RunLive) Cur.Last.Run.Force(\"cancelled\", \"the session was taken over from", "if (false) Cur.Last.Run.Force(\"cancelled\", \"the session was taken over from")]),
    ("a lease that closes the session", "a_session_past_its_lease_stays_open_and_paused", HC,
     [("Cur.LeaseEnded = true;\n", "Cur.LeaseEnded = true; Cur.End = \"aborted\"; Cur.Stage = \"closing\";\n")]),
    ("a lease that pauses nothing", "a_session_past_its_lease_stays_open_and_paused", HC,
     [("Cur.Last.Run.Force(\"cancelled\", \"the driver's lease ended\", _h.Tick());\n                    bool p = _h.Pause();", "{ }\n                    bool p = true;")]),
    ("a run with no session", "no_session_no_run", HC,
     [("if (!IsOpen) return Refusal(\"NO_SESSION\",", "if (Cur == null) Open(driver, 600);\n                if (!IsOpen) return Refusal(\"NO_SESSION\",")]),
    ("a true start that plays", "true_at_start_plays_no_tick", SC,
     [("if (_cond.State != \"running\") End(tick, \"first\");", "")]),
    ("the limit wins over the hit", "hit_wins_over_limit", CC,
     [("                else if (hit) State = \"hit\";", "                else if (hit && k < _c.MaxTicks) State = \"hit\";")]),
    ("* a batch that hops once for each act", "no_frame_inside_a_batch", HC,
     [("ActOutcome o;\n                try { o = _h.Act(a.Tool, a.Args); }", "ActOutcome o = null;\n                try { Hop1(() => o = _h.Act(a.Tool, a.Args)); }"),
      ("            List<object> DoAll(", "            internal static Func<Func<object>, Task<object>> HopOf;\n            void Hop1(Func<object> f) { if (HopOf != null) HopOf(f); else f(); }\n            List<object> DoAll("),
      ("            return hop(body);", "            Hands.HopOf = hop; try { return hop(body); } finally { Hands.HopOf = null; }")]),
    ("* a repeated id done twice", "a_repeated_id_returns_the_first_reply", HC,
     [("if (Cur.Acts.TryGetValue(a.Id, out known))\n                    return new", "if (Cur.Acts.TryGetValue(a.Id, out known) && a.Id == \"\")\n                    return new")]),
    ("a run request played twice", "a_repeated_id_returns_the_first_reply", HC,
     [("if (Cur.Runs.TryGetValue(request, out known))", "if (Cur.Runs.TryGetValue(request + \"?\", out known))")]),
    ("a changed repeat answered with the first reply", "a_changed_repeat_is_refused", HC,
     [("Cur.Acts.TryGetValue(a.Id, out known) && known.Canon != a.Canon)", "Cur.Acts.TryGetValue(a.Id, out known) && false)")]),
    ("a batch that goes on after a thrown act", "a_thrown_act_keeps_the_acts_before_it", HC,
     [("if (!\"done\".Equals(r[\"state\"])) firstBad = a.Id;", "")]),
    ("a thrown act that loses the batch", "a_thrown_act_keeps_the_acts_before_it", HC,
     [("catch (Exception e) { o = new ActOutcome { State = \"failed\", Error = e.GetType().Name + \": \" + e.Message }; }", "finally { }")]),
    ("the clock starts before the act at zero", "an_act_at_zero_shares_the_hop_that_starts_the_clock", HC,
     [("                if (run.Running && starts.Count > 0)\n", "                if (run.Running && starts.Count > 0) go();\n                if (run.Running && starts.Count > 0)\n")]),
    ("the clock starts after a failed act", "an_act_at_zero_shares_the_hop_that_starts_the_clock", HC,
     [("if (bad != null) run.Force(", "if (false) run.Force(")]),
    ("an act on a tick with no record of its own", "an_act_on_a_tick_is_any_tool_call", HC,
     [("var r = DoOne(act, \"end_of_tick\");", "var r = new Dictionary<string, object> { { \"state\", _h.Act(act.Tool, act.Args).State }, { \"error\", null } };")]),
    ("a native array that is never indexed", "a_native_array_is_read_by_cell_through_its_reviewed_indexer", PC,
     [('"Unity.Collections.NativeArray`1.Item", ', '')]),
    ("any indexer is called", "a_native_array_is_read_by_cell_through_its_reviewed_indexer", PC,
     [("|| !Reviewed.Contains(ListName(length))) return false;", ") return false;"),
      ("p.GetGetMethod() != null && Reviewed.Contains(ListName(p))) { item = p; return true; }", "p.GetGetMethod() != null) { item = p; return true; }")]),
]


def plants():
    good = True
    src = {n: read(os.path.join(CS, n)) for n in CORES}
    src["JawaBenchHands.cs"] = read(HANDS)
    for name, must, file, subs in PLANTS:
        texts = dict(src)
        for old, new in subs:
            if texts[file].count(old) != 1:
                print("FAIL plant %r: its text is in %s %d times, want 1: %r" % (name, file, texts[file].count(old), old[:70]))
                good = False
            texts[file] = texts[file].replace(old, new)
        red = sorted(u for u, v in units(texts).items() if v != "ok")
        hit = must in red
        good = good and hit
        print("%s plant %r turns red: %s" % ("ok  " if hit else "FAIL", name, red), flush=True)
    return good


def main(argv):
    item = [t_the_slice_promises_hold_in_a_session, t_one_session_one_trace_no_gap, t_true_at_start_plays_no_tick, t_hit_wins_over_limit,
            t_an_unreadable_value_ends_as_unknown_and_is_named, t_a_group_is_frozen, t_private_fields_and_statics_are_read,
            t_a_wrong_field_is_an_error_with_the_fields, t_an_unreviewed_method_is_refused_by_name, t_a_thousand_reads_change_nothing,
            t_only_the_driver_drives_an_open_session, t_a_taken_session_is_read_and_ended_never_played, t_a_session_past_its_lease_stays_open_and_paused, t_no_session_no_run,
            t_the_slice_tool_still_passes, t_no_frame_inside_a_batch, t_a_repeated_id_returns_the_first_reply, t_a_changed_repeat_is_refused,
            t_a_thrown_act_keeps_the_acts_before_it]
    added = [t_an_act_at_zero_shares_the_hop_that_starts_the_clock, t_an_act_on_a_tick_is_any_tool_call]
    readers = [t_a_host_reader_is_read_where_no_member_is, t_a_native_array_is_read_by_cell_through_its_reviewed_indexer]
    regressions = [t_an_alias_with_no_session_is_unbound, t_an_unreviewed_list_is_never_read, t_bind_index_walks_the_maps_once_and_never_differs]
    bad = {}
    try:
        for t in item + added + readers + regressions:
            v = t()
            bad[t] = v != "ok"
            print("%s %s%s" % ("ok  " if v == "ok" else "FAIL", t.__name__[2:], "" if v == "ok" else ": " + v), flush=True)
        good = True if "--no-plants" in argv else plants()
    except Unmeasured as e:
        print("FAIL run until UNMEASURED: %s" % e)
        return 1
    print("run until: %d of %d checks passed; acts inside a run: %d of %d; host readers: %d of %d; regressions: %d of %d%s" % (
        sum(not bad[t] for t in item), len(item), sum(not bad[t] for t in added), len(added), sum(not bad[t] for t in readers), len(readers),
        sum(not bad[t] for t in regressions), len(regressions),
        "" if "--no-plants" in argv else "; plants %s" % ("all red" if good else "NOT all red")))
    return 0 if not any(bad.values()) and good else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
