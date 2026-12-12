#!/usr/bin/env python3
"""Selftest: the text the companion's reflective reads write of a value (JawaBenchRenderCore.cs), and jawa/map_comp_read's use of it.

Item RIMMANDRAKE_READ_SHOCK_CELLS_INTO_FALLEN_WIRE_LOOK (2026-12-12). Danger guarded: a live judge of GimmeSomeSlack's
sc_fallen_wire_curve_look (look LOOK-GimmeSomeSlack-live_game-1-57d6d5) could not look, because no read-only read reached the map
component's 38 shock cells (jawa/map_comp_read wrote 12) or the points of the drawn fallen wires (a list of objects in a dictionary,
written as type names). A read that cuts a collection and does not say so would hand a judge part of the evidence as the whole.

Checks, one test per promise of design/specs/2026-12-12-whole-component-read/boundary.md: (1) every unit of RenderCoreSelfTest passes on the production core: the default writes what the tools wrote before (12
entries, nested values by their ToString), a larger limit writes whole collections, depth writes nested lists and objects' fields,
and every cut is said; (2) each planted fault (one rule broken in a copy of the core) turns its named unit red; (3) jawa/map_comp_read
takes `limit` and `depth`, refuses them through the core's Refusal, renders through the core, and names every cut member in `cut`;
comp_read and thing_read keep the default render. No game, no bridge. Without dotnet.exe it FAILS as UNMEASURED.
Run: python3 src/RimMandrake/bridgetools/selftest_render_core.py [--no-plants]"""
from contextlib import redirect_stdout
from io import StringIO
import os
import re
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
CS = os.path.join(HERE, "JawaBench.BridgeTools")
CORE = "JawaBenchRenderCore.cs"
PROJ = os.path.join(HERE, "RenderCoreSelfTest", "RenderCoreSelfTest.csproj")
N_UNITS = 14

# (planted fault: old -> new in the core, the unit that must go red)
PLANTS = [
    ("internal const int DefaultLimit = 12;", "internal const int DefaultLimit = 13;", "default_cuts_at_twelve_as_before"),
    ("if (n > limit && cut != null) cut.Any = true;", "", "limit_cut_is_said"),
    ("if (n > limit && cut != null) cut.Any = true;", "if (n > limit && cut != null && depth == 0) cut.Any = true;", "nested_cut_is_said"),
    ("if (maxDepth > 1 && t.IsGenericType", "if (maxDepth > 2 && t.IsGenericType", "whole_collection_within_limit_not_cut"),
    ("if (maxDepth > 1 && !OwnToString(t))", "if (false)", "deep_reads_the_drawn_points"),
    ("if (depth < maxDepth)\n", "if (depth <= maxDepth)\n", "depth_bounds_the_walk"),
    ("if (maxDepth > 1 && t.IsGenericType", "if (t.IsGenericType", "default_writes_pairs_by_their_tostring"),
    ("if (maxDepth > 1 && !OwnToString(t))", "if (!OwnToString(t))", "default_writes_objects_by_their_tostring"),
    ("if (v is IEnumerable en)", "if (v is IEnumerable en && (depth < 1 || maxDepth > 1))", None),   # equivalent: must stay green
    ("string l = leaf?.Invoke(v);\n            if (l != null) return l;", "string l = null;", "leaf_comes_first"),
    ("if (limit < 1) return", "if (limit < 0) return", "refuses_limit_below_one"),
    ("internal const int MaxDepth = 4;", "internal const int MaxDepth = 5;", "refuses_depth_outside_bounds"),
    ('string name = seen.Add(fi.Name) ? fi.Name : tt.FullName + "." + fi.Name;',
     "if (!seen.Add(fi.Name)) continue; string name = fi.Name;", "deep_reads_hidden_base_fields"),
    ("type = type.BaseType", "type = null", "reads_private_base_property"),
    ("depth > MaxDepth) return", "depth > MaxDepth + 1) return", "refuses_depth_outside_bounds"),
]

# what jawa/map_comp_read must do, read in its tool body (comments stripped)
WIRING = [
    (r"int limit = JawaBenchRenderCore\.DefaultLimit", "takes limit, defaulting to the old 12"),
    (r"int depth = 1\b", "takes depth, defaulting to the old one level"),
    (r"JawaBenchRenderCore\.Refusal\(limit, depth\)", "refuses a limit or depth through the core"),
    (r"ProbeRenderOwner\([^;]*limit, depth, cut\)", "renders each member through the core with the caller's limit and depth"),
    (r"fi == null \? JawaBenchRenderCore\.FindReadableProperty\(ct, name\)", "looks up named properties through the component hierarchy"),
    (r"cut = cutMembers", "names every cut member in the reply"),
]


class Unmeasured(Exception):
    pass


def read(path):
    with open(path, encoding="utf-8-sig") as f:
        return f.read()


def units(core_text):
    """Build the harness with this core text and run it -> {unit: "ok" | "FAIL why"}."""
    import winbuild
    d = tempfile.mkdtemp(prefix="RenderCore_", dir=winbuild.BUILD_ROOT)
    log = os.path.join(winbuild.BUILD_ROOT, "selftest_render_core.log")
    try:
        with open(os.path.join(d, CORE), "w", encoding="utf-8") as f:
            f.write(core_text)
        with open(log, "w") as lf:
            sys.stdout.flush()
            saved = os.dup(1)
            os.dup2(lf.fileno(), 1)
            try:
                rc, rec = winbuild.stage_build(PROJ, stage_name="RenderCoreSelfTest", extra=("-p:CoreDir=" + winbuild.win(d) + "\\",))
            finally:
                sys.stdout.flush()
                os.dup2(saved, 1)
                os.close(saved)
        if rc:
            raise Unmeasured("the harness build failed (rc %s), log %s" % (rc, log))
        dll = winbuild.staged_win(rec, os.path.dirname(PROJ)) + "\\bin\\Release\\net8.0\\RenderCoreSelfTest.dll"
        # hang guard: a planted core may walk a cycle; the wreck-reads harness of the same shape runs in under a second
        # (measured 2026-11-27), so 180 s is far past any real run
        pr = winbuild.run_interop_captured([winbuild.dotnet_exe(), dll], capture_output=True, text=True,
                                           cwd="/mnt/d/Luke/dev" if os.path.isdir("/mnt/d/Luke/dev") else None, timeout=180)
    except (OSError, SystemExit, subprocess.TimeoutExpired) as e:
        raise Unmeasured("the harness could not be built or run: %s" % e)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    if pr.returncode:
        raise Unmeasured("the harness exited %d: %s" % (pr.returncode, pr.stderr[-300:]))
    out = {}
    for ln in pr.stdout.splitlines():
        if ln.startswith("U ") and not ln.startswith("U-count"):
            name, _, rest = ln[2:].strip().partition(" ")
            out[name] = rest
    if "U-count %d" % N_UNITS not in pr.stdout or len(out) != N_UNITS:
        raise Unmeasured("the harness printed %d units, want %d: %s %s" % (len(out), N_UNITS, pr.stdout[-300:], pr.stderr[-300:]))
    return out


def nocomment(s):
    return re.sub(r"//[^\n]*", "", s)


def tool_body(text, tool):
    s = nocomment(text)
    i = s.find('"%s"' % tool)
    j = s.find("[Tool(", i + 1) if i >= 0 else -1
    return s[i:j if j > i else len(s)] if i >= 0 else ""


def wiring():
    """-> the faults of the tools' use of the core ([] when wired)."""
    fails = []
    body = tool_body(read(os.path.join(CS, "JawaBenchProofHookTools.cs")), "jawa/map_comp_read")
    if not body:
        return ["jawa/map_comp_read not found in JawaBenchProofHookTools.cs"]
    for pat, what in WIRING:
        if not re.search(pat, body):
            fails.append("jawa/map_comp_read does not %s (/%s/)" % (what, pat))
    probe = nocomment(read(os.path.join(CS, "JawaBenchCompanionProbeTools.cs")))
    if not re.search(r"JawaBenchRenderCore\.Render\(", probe):
        fails.append("ProbeRender does not render through JawaBenchRenderCore")
    return fails


_BASE = {}


def base_units():
    """-> the units of the production core, built and run once for every test here. Raises Unmeasured."""
    if not _BASE:
        _BASE.update(units(read(os.path.join(CS, CORE))))
    return _BASE


def _units_green(names):
    got = base_units()
    bad = ["%s %s" % (n, got.get(n, "MISSING")) for n in names if got.get(n) != "ok"]
    for b in bad:
        print("FAIL unit " + b)
    return not bad


def t_a_default_read_writes_what_it_wrote_before():
    return _units_green(["default_cuts_at_twelve_as_before", "default_writes_pairs_by_their_tostring",
                         "default_writes_objects_by_their_tostring", "default_nested_list_by_tostring"])


def t_a_whole_read_names_every_cut():
    return _units_green(["whole_collection_within_limit_not_cut", "limit_cut_is_said", "nested_cut_is_said"])


def t_a_deep_read_reaches_the_fields_of_nested_objects():
    return _units_green(["deep_reads_the_drawn_points", "deep_reads_hidden_base_fields",
                         "depth_bounds_the_walk", "leaf_comes_first"])


def t_a_limit_or_depth_out_of_bounds_is_refused():
    return _units_green(["refuses_limit_below_one", "refuses_depth_outside_bounds"])


def t_map_comp_read_renders_through_the_core():
    fails = wiring()
    for f in fails:
        print("FAIL " + f)
    return not fails and _units_green(["reads_private_base_property"])


def plants_red():
    """Each planted fault turns its named unit red; the equivalent rewrite keeps every unit green."""
    core = read(os.path.join(CS, CORE))
    fails = []
    for old, new, unit in PLANTS:
        if old not in core:
            print("FAIL plant does not apply (the core changed): %r" % old)
            fails.append(old)
            continue
        try:
            got = units(core.replace(old, new, 1))
        except Unmeasured as e:
            print("FAIL plant %r UNMEASURED: %s" % (new, e))
            fails.append(new)
            continue
        if unit is None:
            red = [k for k, v in got.items() if v != "ok"]
            print(("ok   " if not red else "FAIL ") + "the equivalent rewrite %r keeps every unit green%s" % (new, "" if not red else ": " + ", ".join(red)))
            if red:
                fails.append(new)
        elif not got.get(unit, "").startswith("FAIL "):
            print("FAIL plant %r -> %r did not produce a failure in unit %s" % (old, new, unit))
            fails.append(unit)
        else:
            print("ok   plant -> %s red" % unit)
    return not fails


def t_a_plant_must_run_its_named_unit():
    with patch(__name__ + ".PLANTS", [("before", "after", "target")]), patch(__name__ + ".read", return_value="before"):
        with patch(__name__ + ".units", side_effect=Unmeasured("fixture staging failed")), redirect_stdout(StringIO()) as report:
            unmeasured = plants_red()
        with patch(__name__ + ".units", return_value={"target": "FAIL fixture assertion"}), redirect_stdout(StringIO()):
            measured = plants_red()
    if unmeasured or "UNMEASURED: fixture staging failed" not in report.getvalue() or not measured:
        print("FAIL an unmeasured plant and an explicit unit failure were not distinguished")
        return False
    return True


def main(argv):
    tests = [t_a_default_read_writes_what_it_wrote_before, t_a_whole_read_names_every_cut,
             t_a_deep_read_reaches_the_fields_of_nested_objects, t_a_limit_or_depth_out_of_bounds_is_refused,
             t_map_comp_read_renders_through_the_core, t_a_plant_must_run_its_named_unit]
    failed = 0
    for t in tests:
        try:
            good = t()
        except Unmeasured as e:
            print("FAIL %s UNMEASURED: %s" % (t.__name__, e))
            good = False
        print(("PASS  " if good else "FAIL  ") + t.__name__)
        failed += not good
    if "--no-plants" not in argv:
        try:
            good = plants_red()
        except Unmeasured as e:
            print("FAIL plants UNMEASURED: %s" % e)
            good = False
        print(("PASS  " if good else "FAIL  ") + "each planted fault turns its unit red")
        failed += not good
    print("render core: %s" % ("PASS" if not failed else "FAIL (%d)" % failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
