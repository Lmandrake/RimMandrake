#!/usr/bin/env python3
"""Land one low-risk mod delta with its offline evidence and no inline blind read."""
import argparse
import ast
from contextlib import contextmanager, closing
from dataclasses import dataclass, replace
from datetime import datetime, timezone
import fcntl
from hashlib import sha256
from functools import cache
from fnmatch import fnmatch
import json
import os
from pathlib import Path
import re
import shlex
import site
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from decimal import Decimal, InvalidOperation

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
UTILS = HERE.parent / "Utils"
sys.path.insert(0, str(UTILS))

import control as C
import game_names
import fresh_read_beside as FRB
import judge_certificate as JC
import land_door
import mod_owner_hold as H
import publish as P
import rerun_relation as RR
import selftest_settings_screens as settings_screens
import selftest_static_game_state as static_game_state
import shared_lists
import time_budget


class Refused(Exception):
    """The candidate has no passing Tweak receipt."""


OWNER_WALK = "owner walk"     # the command text of a mod's LOOK_STAGE8 row (the user's walk at Stage 8)


def full(why):
    raise Refused(f"{why}. Use the full pipeline.")


def git(root, *args, data=None, env=None, missing=False):
    result = subprocess.run(["git", "-C", str(root), *args], input=data, env=env, capture_output=True,
                            timeout=time_budget.CALL_S)
    if result.returncode:
        if missing:
            return None
        raise Refused(f"git {args[0]}: {result.stderr.decode(errors='replace').strip()}")
    return result.stdout


def rev(root, name):
    return git(root, "rev-parse", "--verify", name).decode().strip()


def changes(root, before, after, *paths):
    raw = git(root, "diff", "--name-only", "-z", "--no-renames", before, after, "--", *paths)
    return [os.fsdecode(p) for p in raw.split(b"\0") if p]


def blob(root, commit, path):
    return git(root, "show", f"{commit}:{path}", missing=True)


def read_json(root, commit, path):
    raw = blob(root, commit, path)
    if raw is None:
        raise Refused(f"{path} could not be read at {commit[:12]}")
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise Refused(f"{path} needs a JSON object")
    return value


def concept(mod):
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", mod):
        raise Refused("Name the mod by its exact folder name")
    return f"design/concepts/{mod}"


def receipt_path(mod, ident):
    return f"{concept(mod)}/version/tweaks/{ident}.json"


def standalone(mod, path):
    return bool(re.fullmatch(re.escape(concept(mod)) + r"/checks/selftest_[a-z0-9_]+\.py", path))


def refuse_pipeline(paths, cfg):
    if cfg is None:
        raise Refused("The pipeline path list is missing. Use ./publish after repairing it")
    hits = land_door.pipeline_hits(paths, cfg)
    hits = [p for p in hits if not (p.startswith("infrastructure/state/art/events/") and p.endswith(".jsonl"))]
    # This mod's class guard is also run by the scoped door below. Its any-change
    # row must not classify every mod input as pipeline implementation.
    hits = [p for p in hits if not (
        flowworks_guard_input(p)
        and not any(fnmatch(p, g) for g in cfg.get("pipeline_files", ()))
        and all(c.get("test") == "src/RimMandrake/Utils/selftest_flowworks_source_patterns.py"
                for c in cfg.get("tests", ()) if c.get("any_change")
                and any(fnmatch(p, g) for g in c.get("inputs", ()))))]
    if hits:
        raise Refused(f"Pipeline paths: {', '.join(hits)}. Land them with ./publish -m \"<change>\" <paths>")


def pipeline_at(root, commit):
    return shared_lists.read_pipeline_tests_at(lambda *args: P.run(str(root), *args, check=False), commit)


def png_size(data):
    if len(data) < 33 or data[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR":
        raise Refused("Art must have a readable PNG header")
    return struct.unpack(">II", data[16:24])


def scalar_shape(data):
    def node(e):
        text = (e.text or "").strip()
        if not len(e):
            try:
                if text.startswith("(") and text.endswith(")"):
                    parts = text[1:-1].split(",")
                    if len(parts) in (2, 3) and all(Decimal(v.strip()).is_finite() for v in parts):
                        text = "<finite vector %d>" % len(parts)
                elif Decimal(text).is_finite():
                    text = "<finite scalar>"
            except InvalidOperation:
                pass
        return (e.tag, e.attrib, text, (e.tail or "").strip(), tuple(node(c) for c in e))

    return node(ET.fromstring(data))


def directional_art_shape(before, after):
    """Ignore only the visual conversion and a quarter-turn of the same footprint."""
    old, new = (ET.fromstring(data) for data in (before, after))
    if len(old) != len(new):
        return False
    converted = False
    allowed = {"texPath", "graphicClass", "drawSize", "drawOffset", "drawOffsetNorth", "drawOffsetEast",
               "drawOffsetSouth", "drawOffsetWest", "shaderType"}
    for a, b in zip(old, new):
        ga, gb = a.find("graphicData"), b.find("graphicData")
        if ga is None or gb is None or ET.tostring(ga) == ET.tostring(gb):
            continue
        if a.tag != "ThingDef" or ga.findtext("graphicClass") != "Graphic_Single" or gb.findtext("graphicClass") != "Graphic_Multi":
            return False
        if ga.attrib != gb.attrib or any(e.tag not in allowed for e in [*ga, *gb]):
            return False
        if ga.findtext("texPath") != gb.findtext("texPath") or ga.findtext("shaderType") != gb.findtext("shaderType"):
            return False
        try:
            draw = [Decimal(v.strip()) for v in gb.findtext("drawSize", "").strip("() ").split(",")]
            if len(draw) != 2 or draw[0] != draw[1] or not draw[0].is_finite() or draw[0] <= 0:
                return False
            for e in gb:
                if e.tag.startswith("drawOffset"):
                    values = [Decimal(v.strip()) for v in (e.text or "").strip("() ").split(",")]
                    if len(values) != 3 or not all(v.is_finite() for v in values):
                        return False
            sa, sb = a.find("size"), b.find("size")
            if sa is not None and sb is not None:
                sizes = [sorted(int(v.strip()) for v in s.text.strip("() ").split(",")) for s in (sa, sb)]
                if sizes[0] != sizes[1]:
                    return False
                sb.text = sa.text
        except (InvalidOperation, ValueError, AttributeError):
            return False
        b.remove(gb)
        replacement = ET.fromstring(ET.tostring(ga))
        replacement.tail = ga.tail
        b.insert(list(a).index(ga), replacement)
        converted = True
    return converted and ET.tostring(old) == ET.tostring(new)


@cache
def directional_art_paths(root, mod, base, candidate):
    """New files are eligible only as a complete four-view replacement in this delta."""
    src = RR.mod_root(mod)
    paths = set()
    for path in changes(root, base, candidate, src + "/Defs"):
        before, after = (blob(root, commit, path) for commit in (base, candidate))
        if not before or not after or not path.endswith(".xml") or not directional_art_shape(before, after):
            continue
        old, new = (ET.fromstring(data) for data in (before, after))
        complete, views_for_file = True, set()
        for a, b in zip(old, new):
            if a.findtext("graphicData/graphicClass") != "Graphic_Single" or b.findtext("graphicData/graphicClass") != "Graphic_Multi":
                continue
            stem = src + "/Textures/" + b.findtext("graphicData/texPath")
            views = [stem + "_" + side + ".png" for side in ("north", "east", "south", "west")]
            data = [blob(root, candidate, view) for view in views]
            if all(data) and len({png_size(d) for d in data}) == 1:
                views_for_file.update(views)
            else:
                complete = False
        if complete and views_for_file:
            paths.update(views_for_file)
            paths.add(path)
    return frozenset(paths)


def small_python(before, after):
    old = ast.parse(before)
    new = ast.parse(after)
    if len(old.body) != len(new.body):
        return False
    changed = [(a, b) for a, b in zip(old.body, new.body) if ast.dump(a) != ast.dump(b)]
    if len(changed) != 1 or not all(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) for n in changed[0]):
        return False
    a, b = changed[0]
    a.body = []
    b.body = []
    return ast.dump(a) == ast.dump(b)


def small_csharp(before, after):
    old, new = (RR.cs_units(data.decode("utf-8-sig")) for data in (before, after))
    if old is None or new is None or old.keys() != new.keys():
        return False
    delta = RR.cs_changed(old, new)
    if len(delta) != 1:
        return False
    return old[delta.pop()].kind in ("member", "method", "field")


def added_check(path, source):
    """Read the literal input declaration without importing the candidate check."""
    tree = ast.parse(source)
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "READS" for t in node.targets):
            reads = ast.literal_eval(node.value)
            if isinstance(reads, (list, tuple)) and reads and all(
                    isinstance(p, str) and RR.in_repo(p) and p.startswith(("src/", "design/")) for p in reads):
                return {"kind": "offline", "reads": list(reads), "file": path,
                        "command": "python3 " + shlex.quote(path)}
    full(f"{path} needs a literal READS list naming the files its offline check reads")


def removes_polish_entries(old, new):
    remaining = iter(new.splitlines(keepends=True))
    next_line = next(remaining, None)
    for line in old.splitlines(keepends=True):
        if line == next_line:
            next_line = next(remaining, None)
        elif not line.lstrip(b" \t").startswith(b"- "):
            return False
    return next_line is None


def path_kind(root, mod, base, candidate, path):
    old, new = (blob(root, commit, path) for commit in (base, candidate))
    mode = git(root, "ls-tree", candidate, "--", path).split(b" ", 1)[0]
    if new is None or mode not in (b"100644", b"100755"):
        full(f"{path} is deleted or is outside the supported file types")
    if old is not None and git(root, "ls-tree", base, "--", path).split(b" ", 1)[0] != mode:
        full(f"{path} changes file mode")
    if path.startswith("infrastructure/state/art/events/") and path.endswith(".jsonl"):
        if old and not new.startswith(old):
            full(f"{path} rewrites an art record")
        try:
            rows = [json.loads(line) for line in new[len(old or b""):].splitlines() if line.strip()]
            if not rows or any(e.get("type") not in ("variant", "live", "ruling") or
                               (e.get("type") != "ruling" and e.get("mod") != RR.mod_root(mod)) for e in rows):
                full(f"{path} is not this mod's install art record")
        except (ValueError, AttributeError):
            full(f"{path} has an unreadable art record")
        return "art_record"
    if standalone(mod, path) and old is None:
        added_check(path, new)
        return "test"
    if path == concept(mod) + "/version/polish.md":
        if old is not None and removes_polish_entries(old, new):
            return "polish"
        raise Refused(f"{path} can only remove list entries in a Tweak. Restore the other text and rerun")
    if path.startswith(concept(mod) + "/"):
        if path.endswith("/locked_bars.json") and old:
            # Identify the neighbouring route from the actual locked bar IDs.
            a, b = (json.loads(x).get("ids", []) for x in (old, new))
            if isinstance(a, list) and isinstance(b, list) and len(b) == len(a) + 1 and all(x in b for x in a):
                raise Refused(f"{path} adds a locked bar. Use fast_add.py open for an eligible owner idea on a locked version")
        full(f"{path} changes the concept, evidence or an existing check")
    src = RR.mod_root(mod) + "/"
    if path.startswith(src) and path in directional_art_paths(root, mod, base, candidate):
        return "visual" if path.endswith(".xml") else "art"
    if not path.startswith(src) or old is None:
        full(f"{path} is outside this mod's existing files")
    relative = path.removeprefix(src)
    if relative.startswith("Textures/") and path.endswith(".png") and png_size(old) == png_size(new):
        return "art"
    if relative.startswith(("Defs/", "Patches/")) and path.endswith(".xml") and scalar_shape(old) == scalar_shape(new):
        return "tune"
    if relative.startswith(("Source/", "Tools/", "tools/")) and relative.endswith(".py") and small_python(old, new):
        return "fix"
    if relative.startswith("Source/") and relative.endswith(".cs") and small_csharp(old, new):
        return "csharp"
    if relative.startswith(("Assemblies/", "1.6/Assemblies/")) and RR.derived(path):
        return "derived"
    full(f"{path} changes file shape, test logic or a shared interface")


@dataclass
class Plan:
    mod: str
    version: str
    stage: str
    base: str
    candidate: str
    paths: list
    kinds: dict
    checks: dict
    watch: set
    promises: list
    measured: dict | None = None


def check_paths(mod, test):
    names, whole = RR.declared(test, mod)
    roots = {p.split("::", 1)[0] for p in names if RR.in_repo(p)}
    if whole:
        roots.add(RR.mod_root(mod))
    return roots


def matching_other_checks(root, mod, candidate, paths):
    selected = {}
    tables = git(root, "ls-tree", "-r", "--name-only", "-z", candidate, "--", "design/concepts")
    for name in os.fsdecode(tables).split("\0"):
        fields = name.split("/")
        if len(fields) != 5 or fields[2] == mod or fields[3:] != ["version", "test_table.json"]:
            continue
        data = read_json(root, candidate, name)
        tests = data.get("tests") or {}
        if not isinstance(tests, dict):
            continue
        for check, spec in tests.items():
            if isinstance(spec, dict) and any(RR.covers(dep, path) for dep in check_paths(fields[2], spec) for path in paths):
                if spec.get("kind") != "offline" or not spec.get("command") or spec.get("known_red"):
                    full(f"{name} check {check} also reads the changed input")
                stamp = spec.get("runs_today") or {}
                if stamp.get("ran") and stamp.get("rc") != 0:
                    full(f"{name} check {check} already has failed evidence")
                selected[fields[2] + "::" + check] = spec
    return selected


def certificate_changed(spec, paths):
    # The certificate fingerprints whole files and directories. Its stamp can move
    # even when the symbol-level relation proves that a particular part did not.
    reads = spec.get("reads") or []
    reads = [reads] if isinstance(reads, str) else reads
    inputs = [p for p in [*reads, spec.get("file")] if p and RR.in_repo(p)]
    return any(RR.covers(p, path) for p in inputs if not p.startswith(JC.APPEND_ONLY) for path in paths)


def runner_inputs():
    return {shared_lists.PIPELINE_DIR,
            *(f"src/RimMandrake/rimflow/{name}.py" for name in
              ("tweak", "mod_owner_hold", "rerun_relation", "judge_certificate", "control", "control_settings", "game_names")),
            *(f"src/RimMandrake/Utils/{name}.py" for name in
              ("publish", "land_door", "shared_lists", "time_budget"))}


def plan(root, mod, base, candidate):
    loc = concept(mod)
    paths = changes(root, base, candidate)
    if not paths:
        raise Refused("No changed bytes. Edit the mod and name the edited paths")
    kinds = {p: path_kind(root, mod, base, candidate, p) for p in paths}
    if set(kinds.values()) == {"polish"}:
        raise Refused(f"{paths[0]} needs an eligible Tweak alongside it. Include the change or use ./publish for list cleanup")
    if list(kinds.values()).count("test") > 1:
        full("The patch adds several independent checks")
    if ("derived" in kinds.values()) != ("csharp" in kinds.values()):
        full("A C# fix must carry its rebuilt assembly and matching source stamp")
    if "csharp" in kinds.values() and not all(any(p.endswith(ext) for p in paths) for ext in (".dll", ".srchash")):
        full("The C# fix needs the rebuilt DLL and its source stamp")
    ver = read_json(root, base, loc + "/version/VERSION.json")
    rec = read_json(root, base, loc + "/version/stage_record.json")
    stage = rec.get("stage")
    if not ver.get("version") or not (str(ver.get("state")).startswith(("locked", "passed")) and
                                       stage in ("offline_build", "blind_challenge", "in_game", "pre_human", "his_walk", "passed")):
        full(f"{mod} has no locked or passed build at its current stage ({stage})")
    table = read_json(root, base, loc + "/version/test_table.json")
    tests, bars = table.get("tests"), table.get("bars")
    if not isinstance(tests, dict) or not isinstance(bars, list) or not all(isinstance(x, dict) for x in tests.values()):
        full("The test table is unreadable")
    foreign = matching_other_checks(root, mod, candidate, paths)
    relation = RR.relate(str(root), mod, tests, {tid: {"mod_sha": base} for tid in tests}, new=candidate)
    deciders = {tid for bar in bars if isinstance(bar, dict) for tid in (bar.get("offline_decides") or [])}
    selected = {}
    watch = {*paths, loc + "/checks", loc + "/exam.json",
             loc + "/version/VERSION.json", loc + "/version/stage_record.json",
             RR.mod_root(mod), *runner_inputs()}
    for tid, spec in foreign.items():
        selected[tid] = spec
        watch.update(check_paths(mod, spec))
    for tid, spec in tests.items():
        row = relation["rows"][tid]
        touched = row["state"] != "untouched"
        offline = spec.get("kind") == "offline" or tid in deciders
        if not offline:
            # The row of the user's own walk declares nothing by design: no program runs it, and the user's next look
            # decides it. Read as a live row it refused each Tweak of each mod that has it (seen 2026-12-11).
            if spec.get("command") == OWNER_WALK:
                continue
            if str(spec.get("kind", "")).startswith(("live", "look")) and touched:
                # A four-view installation changes no bar or mechanic. Its caller gathers
                # the visual evidence after landing; this receipt grants no live verdict.
                if "visual" in kinds.values() and set(kinds.values()) <= {"art", "visual", "art_record", "test", "tune", "csharp", "derived"}:
                    continue
                full(f"{tid} needs live or visual evidence: {row['why']}")
            continue
        if not touched and not certificate_changed(spec, paths):
            continue
        if not spec.get("command"):
            # A specified support check remains work on its named ticket. It is
            # no passing evidence, and cannot stand in for a runnable decider.
            if tid not in deciders and spec.get("owed_under") and (spec.get("runs_today") or {}).get("ran") is False:
                continue
            full(f"{tid} has no runnable offline command")
        deps = check_paths(mod, spec)
        if any(p in deps and kinds[p] == "fix" and p == spec.get("file") for p in paths):
            full(f"{tid} changes its existing check")
        stamp = spec.get("runs_today") or {}
        if spec.get("known_red") or (stamp.get("ran") and stamp.get("rc") != 0):
            full(f"{tid} already has failed evidence")
        selected[tid] = spec
        watch.update(deps)
    checks_dir = loc + "/checks"
    existing = git(root, "ls-tree", "-r", "--name-only", "-z", candidate, "--", checks_dir)
    for p in os.fsdecode(existing).split("\0"):
        if not standalone(mod, p):
            continue
        spec = added_check(p, blob(root, candidate, p))
        if p in kinds or certificate_changed(spec, paths):
            selected[p] = spec
            watch.update(spec["reads"])
    for path, kind in kinds.items():
        if kind not in ("tune", "fix", "csharp"):
            continue
        if not any(path in relation["rows"][tid]["files"] if tid in relation["rows"] else certificate_changed(spec, [path])
                   for tid, spec in selected.items()):
            full(f"{path} has no offline check that reads the change")
    relevant = [b for b in bars if isinstance(b, dict) and set(b.get("offline_decides") or []).intersection(selected)]
    promises = [{k: b[k] for k in ("id", "bar", "claim", "promise", "text") if k in b} for b in relevant]
    draft = Plan(mod, ver["version"], stage, base, candidate, paths, kinds, selected, watch, promises)
    return draft


def green_evidence_refresh(root, before, after, path):
    try:
        old, new = (read_json(root, sha, path) for sha in (before, after))
        if not isinstance(old.get("tests"), dict) or old["tests"].keys() != new.get("tests", {}).keys():
            return False
        for tid, spec in old["tests"].items():
            previous, current = spec.get("runs_today"), new["tests"][tid].get("runs_today")
            if previous == current:
                continue
            if not all(isinstance(run, dict) and run.get("ran") is True and type(run.get("rc")) is int and run.get("rc") == 0
                       and run.get("result") == "PASS" for run in (previous, current)):
                return False
            del spec["runs_today"]
            del new["tests"][tid]["runs_today"]
        return old == new
    except (Refused, ValueError, AttributeError, TypeError):
        return False


def python_code_closure(root, before, after, paths, mods):
    paths = set(paths)
    relations = [RR.Relation(str(root), mod, {}, new=after) for mod in sorted(mods)]
    while True:
        previous = set(paths)
        for relation in relations:
            paths.update(relation.py_closure(paths, before))
        if paths == previous:
            return paths


def imported_check_code(root, draft):
    paths = {spec["file"] for spec in draft.checks.values() if spec.get("file", "").endswith(".py")}
    mods = {draft.mod, "Utils", "rimflow"} | {name.split("::")[0] for name in draft.checks if "::" in name}
    return python_code_closure(root, draft.base, draft.candidate, paths, mods)


def changed_python_inputs(root, draft, upstream, names, moved):
    """Use the relation's symbol and setup rules once for all selected Python checks."""
    specs = list(draft.checks.items()) + [(name, {"file": "src/RimMandrake/Utils/" + DOOR_CHECKS[name],
              "command": "python3 src/RimMandrake/Utils/" + DOOR_CHECKS[name]}) for name in names]
    roots = {p for _, spec in specs for p in check_paths(draft.mod, spec) if p.endswith(".py")}
    mods = {draft.mod, "Utils", "rimflow"} | {name.split("::")[0] for name in draft.checks if "::" in name}
    paths = python_code_closure(root, draft.candidate, upstream, roots, mods)
    changed = set(moved) & paths
    if not changed:
        return set()
    tables, reach, setup = [], [], set()
    parsed = {}
    for sha in (draft.candidate, upstream):
        table = {}
        for path in paths:
            data = blob(root, sha, path)
            # Added standalone checks exist in the candidate, not upstream yet.
            if path in draft.paths and data is None:
                data = blob(root, draft.candidate, path)
            if data not in parsed:
                parsed[data] = RR.py_symbols(data.decode("utf-8")) if data is not None else None
            table[path] = parsed[data]
        readable = {p: tab for p, tab in table.items() if tab is not None}
        seeds = {v for tid, spec in specs for v in (tid, spec.get("entry")) if v}
        own = set().union(*(RR.own_scripts(tid, spec, roots) for tid, spec in specs))
        # Module initialization may call helpers without exporting their names.
        initialized = set(roots)
        while True:
            reached = RR.py_reach({p: tab for p, tab in readable.items() if p in initialized}, seeds, own=own)
            next_initialized = RR.py_setup_files(readable, reached, roots)
            setup_refs = {("@%s.%s" % (Path(p).stem, ref) if ref in readable.get(p, {}) else ref)
                          for p in next_initialized for ref in readable.get(p, {}).get("<module>", ("", (), ()))[1]}
            if next_initialized == initialized and setup_refs <= seeds:
                break
            initialized = next_initialized
            seeds.update(setup_refs)
        tables.append(table)
        reach.append(reached)
        setup.update(initialized)
    touched = set()
    for path in changed & setup:
        got, fault = RR.py_file_touches(tables[0].get(path), tables[1].get(path),
                                       reach[0].get(path, set()) | reach[1].get(path, set()))
        if got or fault:
            touched.add(path)
    return touched


def watched_input_covers(draft, watched, path):
    if not RR.covers(watched, path):
        return False
    if watched != RR.mod_root(draft.mod):
        return True
    relative = path[len(watched) + 1:]
    if relative.startswith("Source/") or relative == ".hashignore" or relative.endswith((".csproj", ".props", ".targets")):
        return True  # Build inputs matter even though the deployer excludes Source.
    import deploy_custom_mods
    return deploy_custom_mods.shippable(relative)


def check_drift(root, draft, upstream, scoped_measured=True, proof_measured=True):
    moved = changes(root, draft.base, upstream)
    if not proof_measured:
        # The proof checkout is replanned on its current tip before executing anything.
        # Preserve the payload's parent and the runner; external proof inputs can refresh.
        declared = set().union(*(check_paths(draft.mod, spec) for spec in draft.checks.values()))
        protected = (draft.watch - declared) | set(draft.paths) | {RR.mod_root(draft.mod)} | runner_inputs()
        for path in moved:
            if any(watched_input_covers(draft, p, path) for p in protected):
                raise Refused(f"{path} changed before proof. Sync and rerun the same Tweak")
        return
    scoped = check_names(root, draft.base, draft.candidate, draft.paths) if scoped_measured else []
    python_moved = {p for p in moved if p.endswith(".py")}
    python_touched = (changed_python_inputs(root, draft, upstream, scoped, python_moved)
                      if python_moved and draft.measured is None else set())
    actual_touched = {p for p in moved if measured_input_changed(root, draft, upstream, p)} if draft.measured is not None else set()
    if draft.measured is not None and actual_touched - set(draft.measured["files"]):
        # Directory reads saw the supplied sparse tree, not every file on main.
        roots = {spec["file"] for spec in draft.checks.values() if spec.get("file", "").endswith(".py")}
        mods = {draft.mod, "Utils", "rimflow"} | {name.split("::")[0] for name in draft.checks if "::" in name}
        imported = python_code_closure(root, draft.candidate, upstream, roots, mods)
        actual_touched = {p for p in actual_touched if p in draft.measured["files"] or p in imported
                          or proof_inputs(draft, p) or bool(scoped and scoped_input(p, scoped))}
    for path in moved:
        if path.endswith("/test_table.json") and green_evidence_refresh(root, draft.base, upstream, path):
            continue
        table = path.startswith("design/concepts/") and path.endswith(("/test_table.json", "/exercises.json"))
        scoped_change = bool(scoped and scoped_input(path, scoped))
        if path.startswith(("src/RimMandrake/Utils/", "src/RimMandrake/rimflow/")):
            scoped_change = path in python_touched or (
                "drawn_art_ruled" in scoped and path == "src/RimMandrake/Utils/art/drawn_art_ruled_baseline.json")
        if table or any(watched_input_covers(draft, p, path) for p in draft.watch) or scoped_change or path in python_touched or path in actual_touched:
            raise Refused(f"{path} changed after this Tweak was measured. Sync and rerun the same Tweak")


def _advancing_in_conn(conn):
    import control_settings as S
    try:
        base = [C.key(m) for m in S.setting("mod_pipeline.advancing", conn=conn)]
    except S.SettingMissing as e:
        raise Refused(f"The advancing list could not be read ({e}). Set mod_pipeline.advancing first") from None
    rows = C._queue_rows(conn)
    return C._queue_order(rows, base) if rows else base


def control_read(root, mod, stage, conn, art_only=False, hand=None, env=None, record=False):
    """Refuse the Tweak while a stop, the one-mod rule or another live run holds `mod`. An ordered fix (the order its
    run's launch carries, or the Conductor window's --ordered WHY: control.gate_order) passes the mod's control off,
    `all`, family:tweak and the advancing list; his owner hold and a stage or role off still refuse. -> None, or
    {"order", "passed"} when the order passed something; `record` writes that pass as an ordered_fix act on `conn`
    (the landing fence's transaction). Item RIMMANDRAKE_LET_ORDERED_FIX_PASS_GATES_ON_SWITCHED_OFF_MOD."""
    scope = f"mod:{C.key(mod)}"
    try:
        order = C.gate_order(conn, [mod], hand=hand, env=env)
    except C.Refused as exc:
        raise Refused(str(exc)) from None
    spec = {"family": "tweak", "mod": mod, "ordered_fix": order}
    passed = []
    for row in C.blocking(conn, ["all", "family:tweak", scope, f"stage:{stage}", "role:Tweak"]):
        if C.provider_scoped(row):      # one provider's stop: that provider's own door refuses its calls, the Tweak goes on
            continue
        if not C.ordered_fix_passes(row, spec):
            gap = "" if order else C.order_gap(conn, [mod], env=env)
            raise Refused(C.describe(row) + ". Run the Tweak when that stop clears." + (gap or C.order_path(row, spec)))
        passed.append(row["scope"])
    if not art_only:
        listed = _advancing_in_conn(conn)
        if C.key(mod) not in {C.key(m) for m in listed}:
            why = (f"{mod} is not on the advancing list (mod_pipeline.advancing: {', '.join(listed) or 'none'}). "
                   f"Path to pass: ./pipe set mod_pipeline.advancing '[...]' --why \"...\" (the owner or the Conductor)")
            if not order:
                raise Refused(why + "." + C.ORDER_PATH)
            passed.append(why)
    mine = C.own_unit(env)
    for row in conn.execute("SELECT unit, mod, spec FROM runs WHERE state IN ('admitted', 'started')"):
        spec = json.loads(row["spec"])
        if row["unit"] == mine:     # the run this Tweak runs in does not hold the mod against its own Tweak
            continue
        if row["mod"] == C.key(mod) or C.key(mod) in [C.key(m) for m in spec.get("mods") or []]:
            raise Refused(f"{row['unit']} already holds {mod}. Run the Tweak after that run ends")
    if not passed:
        return None
    if record:
        C.record_order_pass(order, "tweak", passed, scope, c=conn)
    print(f"NOTE: ordered fix ({order['by']}: {order['why']}) passes {'; '.join(passed)}", file=sys.stderr)
    return {"order": order, "passed": passed}


def require_idle(root, mod, stage, db=None, art_only=False, hand=None, env=None):
    with closing(C.read(db)) as conn:
        return control_read(root, mod, stage, conn, art_only=art_only, hand=hand, env=env)


@contextmanager
def mod_lock(mod, directory=None):
    namespace = Path(directory) if directory is not None else Path(C.db_path()).parent
    with (namespace / f"tweak-{C.key(mod)}.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Refused(f"another Tweak holds {mod}. Run this one when it ends") from None
        yield


def receipt_at(root, mod, ident, ref):
    raw = blob(root, ref, receipt_path(mod, ident))
    if raw is None:
        return None
    row = json.loads(raw)
    if not valid_receipt(row, mod, ident):
        raise Refused(f"{receipt_path(mod, ident)} is malformed")
    return row


def unread_csharp_paths(paths):
    """Sorted C# paths in `paths` that a Tweak marks unread on its receipt for the unread-code scan."""
    return sorted(p for p in paths if str(p).lower().endswith(".cs"))


def valid_receipt(row, mod, ident):
    if not (isinstance(row, dict) and row.get("schema") == 1 and row.get("mod") == mod and row.get("id") == ident
            and isinstance(row.get("subject"), str) and isinstance(row.get("paths"), list)
            and isinstance(row.get("offline"), dict)):
        return False
    readers = row.get("reads")
    if not (isinstance(readers, list) and len(readers) in (0, 1, 2) and all(r in READERS for r in readers)):
        return False
    maker = row.get("maker")
    if maker is not None and maker in readers:
        return False
    if "unread" in row:
        unread = row["unread"]
        if not (isinstance(unread, list) and all(
                isinstance(p, str) and p.lower().endswith(".cs") and p in row["paths"] for p in unread)):
            return False
    if "fresh_read" not in row:
        return True
    fresh = row["fresh_read"]
    return (len(readers) == 2 and FRB.sealed(fresh)
            and fresh.get("provider") == readers[-1] and fresh.get("decision") == "pass")


def receipts(root, mod):
    directory = Path(root, concept(mod), "version", "tweaks")
    if not directory.exists():
        return []
    result = []
    for path in sorted(directory.glob("*.json")):
        row = json.loads(path.read_bytes())
        if not valid_receipt(row, mod, path.stem):
            raise Refused(f"{path} is malformed")
        result.append(row)
    return sorted(result, key=lambda r: (r.get("at", ""), r["id"]))


def certificate_stamp(root, mod, tid, spec, build):
    # Certificate callers are already reading the checked-out version. The stamp
    # renews only its measured input fingerprint and its exact command.
    for rec in reversed(receipts(root, mod)):
        stamp = rec["offline"].get(tid)
        if (isinstance(stamp, dict) and stamp.get("ran") and stamp.get("rc") == 0
                and stamp.get("result") == "PASS" and stamp.get("build") == build
                and stamp.get("command") == spec.get("command")):
            return stamp
    return None


def visual_offers(root, mod, rows):
    path = Path(root, concept(mod), "version", "VERSION.json")
    if not path.is_file():
        return []
    version = json.loads(path.read_bytes()).get("version")
    visual = [r for r in rows if r.get("visual") and r["version"] == version]
    return visual if len(visual) >= 2 else []


def walk_lines(root, mod):
    rows = visual_offers(root, mod, receipts(root, mod))
    if not rows:
        return []
    import walk_stage
    cfg = walk_stage.load_config(mod, root=root)
    stations = ", ".join(str(row["n"]) for row in walk_stage.grid_key([(mod, cfg)]))
    return [f"{mod} · existing stations {stations} · optional look",
            *[f"{r['subject']} ({', '.join(r['paths'])})" for r in rows]]


def page_lines(root, mod):
    rows = receipts(root, mod)
    lines = [f"Tweak {r['version']} {r['id'][:10]} · {r['subject']}" for r in rows]
    visual = visual_offers(root, mod, rows)
    if visual and Path(root, concept(mod), "version", "walk_stage.json").is_file():
        lines.append(f"{len(visual)} visual Tweaks · optional look at existing walk stations")
    return lines


def reviewed_commit(root, mod, sha, path=None):
    """The old Stage 7/8 scan can count the inline review of this exact commit."""
    paths = changes(root, sha + "^", sha)
    prefix = f"{concept(mod)}/version/tweaks/"
    records = [p for p in paths if p.startswith(prefix) and p.endswith(".json")]
    if len(records) != 1:
        return False
    row = receipt_at(root, mod, Path(records[0]).stem, sha)
    return bool(row and row.get("reads") and set(row["paths"]) == set(paths) - set(records)
                and (path is None or path in row["paths"]))


READERS = ("codex", "gemini", "claude")
TWEAK_SEALED_READERS = ("codex", "gemini")    # Claude reads a tweak through its own call below (role tweak-reader), not the fresh reader's
CLAUDE_READER_ROLE = "tweak-reader"    # the Claude reader's model and effort: ./pipe model tweak-reader (role_models.py)
reader_process = subprocess.run


def provider_allowed(provider):
    """Ask the account plan whether `provider` may read now. -> (allowed, reason)."""
    import account_plan as AP
    try:
        if provider == "codex":
            rc, line = AP.meter_answer("codex", slow=True)
        elif provider == "gemini":
            rc, line = AP.meter_answer(AP.AGY)
        elif provider == "claude":
            rc, line, _role = AP.launch_gate()
        else:
            return False, f"COULD NOT LOOK: unknown reader provider {provider}"
    except Exception as exc:  # noqa: BLE001  an unreadable account plan is could not look, never a pass
        return False, f"COULD NOT LOOK: account plan check failed ({type(exc).__name__}: {exc})"
    return rc == AP.OK, line


def pick_reader(maker, *, repairer=None, allowed=None, retry=None):
    """Pick the first allowed provider in READERS that did not make the change.
    For a second read after a repair by `repairer`, prefer a provider that made neither
    the change nor the repair, falling back to `repairer` (never `maker`) only when none
    of those is allowed. Raises Refused naming each provider and its reason when none is
    allowed."""
    check = provider_allowed if allowed is None else allowed
    reasons = {}
    if maker in READERS:
        reasons[maker] = "made the change (blind reader cannot be the maker)"
    order = [p for p in READERS if p != maker and p != repairer]
    if repairer and repairer != maker and repairer in READERS:
        order.append(repairer)
    for provider in order:
        ok, why = check(provider)
        if ok:
            return provider
        reasons[provider] = str(why).strip() or "COULD NOT LOOK: account plan returned no reason"
    detail = "; ".join(f"{p}: {reasons[p]}" for p in READERS if p in reasons)
    cmd = retry or "./tweak <mod> -m <subject> <paths>"
    raise Refused(
        f"No blind reader is allowed by the account plan now ({detail}). "
        f"Run when a provider is open: {cmd}"
    )


def review(maker, packet, read, repair, flag=None, *, allowed=None, retry=None):
    seen = []
    repairer = None
    for index in range(2):
        provider = pick_reader(maker, repairer=repairer, allowed=allowed, retry=retry)
        seen.append(provider)
        verdict = read(provider, packet)
        if verdict.get("decision") == "pass":
            return seen
        if verdict.get("decision") == "refuse":
            full(f"{provider}: {verdict.get('case', 'the edit needs a wider review')}")
        if verdict.get("decision") != "fix" or not all(
                isinstance(verdict.get(k), str) and verdict[k].strip() for k in ("repair", "plant", "check", "case")):
            raise Refused("Reader returned no usable verdict. Run again when the reader can finish")
        packet = repair(verdict)
        repairer = provider
        if index:
            if flag is not None:
                flag(verdict["case"])
            full("The second reader found and repaired another significant case. Flagged for examination, with no third read")


REVIEW_RULE = """A significant finding has a concrete input and a wrong result that breaks a promise or causes failure.
Stop when the files in scope meet those promises. Fix a significant finding yourself, test first. Do the polish in changed
files in this edit when it is part of a significant repair. Any other nit is a note for the existing polish list.
No ticket or extra review. You may include deferred later-check notes in the array "deferred". You have no repo to read. Return a single plain JSON object. If there is no significant
finding return {"decision":"pass"}. If you find one return decision "fix", concrete "case", unified "plant" patch that
makes an approved offline check fail, unified "repair" patch restoring correctness and keeping a regression check
where appropriate, and the name of that "check". Use only the files in scope and a new mod-local standalone test if
needed. If the patch needs a different lane return {"decision":"refuse","case":"the concrete reason"}.
"""


def provider_read(provider, packet):
    if isinstance(packet, dict):
        brief = "Read only the fixed files in the snapshot against their promises and tests. No tools.\n" + REVIEW_RULE
        if provider in TWEAK_SEALED_READERS:
            _, value = FRB.read_sealed(FRB.record_store(), packet, provider=provider, brief=brief,
                                       name=FRB.job_name("Tweak review", packet.get("requested") or ()))
            return review_value(provider, value)
        prompt_text = brief + "\nRead the following snapshot. Return only the JSON verdict requested in your brief.\n" + json.dumps(packet)
    else:
        prompt_text = "Review only the changed patch below against the named promises.\n" + REVIEW_RULE + packet
    with tempfile.TemporaryDirectory(prefix="rm-tweak-review-") as room:
        env = None
        if provider == "gemini":
            import job_title as JT
            import role_models as RM
            from agy_transport import command_env
            env = command_env()
            argv = ["agy", "--print", JT.titled(prompt_text, "Tweak review", "blind read of one changed patch"),
                    "--model", RM.model("gemini-lane"), "--mode", "plan", "--sandbox"]
            prompt = None
        elif provider == "claude":
            import effort as EF
            import job_title as JT
            claude = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "Utils", "claude_routed.sh")  # the plan's account route (claude_routed.sh)
            import role_models as RM
            cur = RM.read(CLAUDE_READER_ROLE)
            argv = [claude, "-p", "--model", cur["model"], "--tools", "",
                    *JT.title_args("Tweak review", "blind read"),
                    *EF.effort_args(cur["model"], cur["effort"])]
            prompt = prompt_text
            env = FRB.judge.clean_env()
        elif provider == "codex":
            allowed, why = provider_allowed("codex")     # Codex's leave line, asked at the call (codex_starters census)
            if not allowed:
                raise Refused(f"codex reader not started: {why}")
            # -m is required: a Codex call with no -m runs on the CLI default (GPT-6.3 Astra, 2026-12-20), too strong for review
            argv = ["codex", "exec", "--ephemeral", "-m", FRB._reader_model(), "--skip-git-repo-check",
                    "--sandbox", "read-only", "-"]
            prompt = prompt_text
        else:
            raise Refused(f"Unknown reader provider: {provider}")
        result = reader_process(argv, cwd=room, input=prompt, env=env, capture_output=True, text=True,
                                timeout=time_budget.JUDGE_S)
    if result.returncode:
        detail = JC._last_line(result.stderr or result.stdout)
        raise Refused(f"{provider} reader exited {result.returncode}: {detail}")
    answer = result.stdout.strip()
    if answer.startswith("```") and answer.endswith("```"):
        answer = answer.partition("\n")[2][:-3].strip()
    return review_value(provider, json.loads(answer))


def review_value(provider, value):
    if not isinstance(value, dict):
        raise Refused(f"{provider} returned no review object")
    return value


def read_repair(work, provider, packet):
    verdict = provider_read(provider, packet)
    receipt = FRB.write_record(work / ".git" / "tweak-fresh-read.json", {
        "provider": provider, "decision": verdict.get("decision"), "packet_sha256": FRB.digest(packet),
    })
    return verdict, receipt


def packet(root, draft, base, candidate):
    textual = [p for p in changes(root, base, candidate) if draft.kinds[p] not in ("art", "derived")]
    patch = git(root, "diff", "--no-ext-diff", "--no-textconv", "--no-color", "-U0", base, candidate, "--", *textual) \
        if textual else b""
    assets = [p for p in draft.paths if draft.kinds[p] == "art"]
    return (f"Mod {draft.mod}. Checks: {list(draft.checks)}. Promises: {json.dumps(draft.promises)}.\n"
            f"Same-size art already installed through its art ruling: {assets}\n" + patch.decode("utf-8"))


def read_trace(path):
    """File probes from the sandbox and every child; failed lookups protect future additions."""
    try:
        text = path.read_text()
    except OSError as exc:
        raise Refused(f"Cannot read the offline file trace: {exc}") from exc
    if not re.search(r"\+\+\+ (?:exited with \d+|killed by [^\n]+) \+\+\+\s*$", text):
        raise Refused("The offline file trace has no completed process footer")
    files, directories, opaque = set(), set(), set()
    cwd = {}
    quoted = r'"(?:[^"\\]|\\.)*"'
    queries = {"open", "openat", "openat2", "newfstatat", "stat", "lstat", "statx", "access",
               "faccessat", "faccessat2", "readlink", "readlinkat", "execve", "execveat"}
    for line in text.splitlines():
        pid = line.split()[0]
        at_cwd = re.search(r"AT_FDCWD<([^>]+)>", line)
        if at_cwd:
            cwd.setdefault(pid, [at_cwd[1]])[0] = at_cwd[1]
        fork = re.search(r"(?:clone3?|fork|vfork)(?:\(| resumed>).*?= (\d+)\s*$", line)
        if fork and pid in cwd and fork[1] not in cwd:
            cwd[fork[1]] = cwd[pid] if "CLONE_FS" in line else list(cwd[pid])
        call = re.search(r"\b(\w+)\(", line)
        if not call:
            continue
        strings = re.findall(quoted, line[call.end():])
        if call[1] in {"chdir", "fchdir", "getcwd"} and re.search(r"= [0-9]+\s*$", line):
            paths = re.findall(r"<(/[^>]+)>", line)
            name = ast.literal_eval(strings[0]) if strings else paths[0] if paths else None
            if name is not None:
                if not name.startswith("/"):
                    if pid not in cwd:
                        raise Refused("Offline trace cannot resolve chdir: " + line)
                    name = os.path.normpath(cwd[pid][0] + "/" + name)
                cwd.setdefault(pid, [name])[0] = name
        if call[1] not in queries:
            continue
        if not strings:
            continue
        try:
            name = ast.literal_eval(strings[0])
        except (SyntaxError, ValueError) as exc:
            raise Refused(f"Unreadable offline path in trace: {line}") from exc
        paths = set(re.findall(r"<(/repo(?:/[^>]*)?)>", line))
        if name.startswith("/"):
            paths.add(name)
        elif name:
            at = re.search(r"\((?:AT_FDCWD|\d+)<([^>]+)>,", line)
            if at:
                paths.add(os.path.normpath(at[1] + "/" + name))
            elif pid in cwd:
                paths.add(os.path.normpath(cwd[pid][0] + "/" + name))
            elif not paths and "EBADF" not in line:
                raise Refused(f"Offline trace cannot resolve a relative path: {line}")
        for absolute in paths:
            absolute = os.path.normpath(absolute)
            if absolute == "/repo" or absolute.startswith("/repo/"):
                rel = absolute[6:] if absolute.startswith("/repo/") else ""
                files.add(rel)
                if "O_DIRECTORY" in line:
                    directories.add(rel)
        if call[1] in {"execve", "execveat"} and Path(name).name == "git":
            args = [ast.literal_eval(v) for v in strings]
            if "ls-files" not in args and "--version" not in args:
                opaque.add("Git object input: " + " ".join(args))
    return {"files": sorted(files), "directories": sorted(directories), "opaque": sorted(opaque)}


def measured_inputs(rows):
    inputs = [row.get("inputs") for row in rows]
    if any(value is None or value.get("opaque") for value in inputs):
        return None  # Logical Git reads retain the conservative relation.
    return {key: sorted({p for value in inputs for p in value[key]}) for key in ("files", "directories")}


def measured_input_changed(root, draft, upstream, path):
    if path in draft.measured["files"]:
        return True
    # Reading directory names depends on entry presence, not an unread file's content.
    for directory in draft.measured["directories"]:
        if directory and not RR.covers(directory, path):
            continue
        suffix = path[len(directory) + 1:] if directory else path
        entry = (directory + "/" if directory else "") + suffix.split("/", 1)[0]
        if (blob(root, draft.candidate, entry) is None) != (blob(root, upstream, entry) is None):
            return True
    return False


def run_one(root, name, spec, *, red=False, output=None):
    command = spec["command"]
    # Offline commands can write temporary fixtures. The bound checkout and the
    # absence of any host game, service socket or network keep them offline.
    argv = ["bwrap", "--unshare-all", "--die-with-parent", "--clearenv",
            "--ro-bind", "/usr", "/usr", "--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib",
            "--symlink", "usr/lib64", "/lib64", "--ro-bind", "/etc", "/etc",
            "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--dir", "/tmp/home",
            "--setenv", "PATH", "/usr/bin:/bin", "--setenv", "HOME", "/tmp/home",
            "--setenv", "PYTHONDONTWRITEBYTECODE", "1", "--ro-bind", str(root), "/repo", "--chdir", "/repo"]
    sdk = Path.home() / ".dotnet"
    if (sdk / "dotnet").is_file():
        argv += ["--ro-bind", str(sdk), "/dotnet", "--setenv", "RM_NATIVE_DOTNET", "/dotnet/dotnet",
                 "--setenv", "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT", "1", "--setenv", "DOTNET_ROLL_FORWARD", "Major",
                 "--setenv", "DOTNET_CLI_TELEMETRY_OPTOUT", "1", "--setenv", "DOTNET_CLI_HOME", "/tmp/home",
                 "--setenv", "RM_DATA_ROOT", "/tmp/rm"]
    packages = Path.home() / ".nuget/packages"
    if packages.is_dir():
        argv += ["--ro-bind", str(packages), "/nuget", "--setenv", "NUGET_PACKAGES", "/nuget"]
    user_packages = Path(site.getusersitepackages())
    packages = [(name, libs) for name, libs in (("numpy", "numpy.libs"), ("PIL", "pillow.libs"))
                if (user_packages / name).is_dir()]
    if packages:
        argv += ["--dir", "/offline-python", "--setenv", "PYTHONPATH", "/offline-python"]
        for package_name, libraries in packages:
            argv += ["--ro-bind", str(user_packages / package_name), "/offline-python/" + package_name]
            if (user_packages / libraries).is_dir():
                argv += ["--ro-bind", str(user_packages / libraries), "/offline-python/" + libraries]
    argv += ["/bin/sh", "-c", command]
    start = time.monotonic()
    tracer = shutil.which("strace")
    if tracer is None:
        raise Refused("Install strace beside bwrap before running an offline Tweak")
    with tempfile.TemporaryDirectory(prefix="rm-tweak-reads-") as room:
        trace = Path(room) / "files.log"
        result = subprocess.run([tracer, "--seccomp-bpf", "-f", "-yy", "-q", "-s", "4096", "-e", "trace=%file,%process",
                                 "-o", str(trace), *argv], capture_output=True, text=True,
                                timeout=JC.RUN_TIMEOUT_S, stdin=subprocess.DEVNULL)
        inputs = read_trace(trace)
    if output is not None:
        output.update(stdout=result.stdout, stderr=result.stderr)
    last = JC._last_line(result.stdout, result.stderr)
    if red:
        if result.returncode != 1 or not re.search(r"AssertionError|^FAIL\b", result.stdout + result.stderr, re.M):
            raise Refused(f"{name}: the planted fault did not produce a test failure ({last})")
    elif result.returncode:
        log = ROOT / "Transient" / "tweak_failures" / (sha256(command.encode()).hexdigest()[:16] + "-" + str(time.time_ns()) + ".log")
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(command + "\n\nSTDOUT\n" + result.stdout + "\nSTDERR\n" + result.stderr)
        faults = [line for line in (result.stdout + "\n" + result.stderr).splitlines()
                  if re.search(r"^\s*(FAIL|fail|bad|RED|[A-Za-z_.]+(?:Exception|Error)|Unhandled exception)\b|error (CS|MSB)", line)]
        detail = "; ".join(faults[:4]) if faults else last
        full(f"{name} did not pass offline (exit {result.returncode}: {detail}). Complete output: {log}")
    print(f"{'RED' if red else 'PASS'} {name}: {last}", flush=True)
    return {"ran": True, "result": "FAIL" if red else "PASS", "rc": result.returncode, "inputs": inputs,
            "last": last, "command": command, "build": JC.test_build(str(root), spec, as_run=True),
            "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "margins": JC.CM.parse(result.stdout),
            "seconds": round(time.monotonic() - start, 3)}


def candidate_commit(root, parent, paths, scratch, message="Tweak candidate"):
    with tempfile.TemporaryDirectory(prefix="rm-tweak-index-", dir=scratch) as temp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(temp, "index")))
        git(root, "read-tree", parent, env=env)
        git(root, "--literal-pathspecs", "add", "--sparse", "--", *paths, env=env)
        tree = git(root, "write-tree", env=env).decode().strip()
        message = P.with_maker_trailers(str(root), message) if message != "Tweak candidate" else message
        return git(root, "commit-tree", tree, "-p", parent, "-m", message, env=env).decode().strip()


@contextmanager
def input_checkout(root, commit, includes):
    """Materialize only named inputs, with the candidate's Git index for tracked-file checks."""
    with tempfile.TemporaryDirectory(prefix="rm-tweak-inputs-", dir=root / ".git") as room:
        target = Path(room, "tree")
        git(root, "clone", "-q", "--shared", "--no-checkout", str(root), str(target))
        git(target, "update-ref", "--no-deref", "HEAD", commit)
        git(target, "read-tree", commit)
        tracked = git(target, "ls-files", "-z").split(b"\0")
        needed = b"".join(p + b"\0" for p in tracked if p and includes(os.fsdecode(p)))
        git(target, "checkout-index", "-z", "--stdin", data=needed)
        yield target


def proof_inputs(draft, path):
    if any(Path(STOCK_CHECK).name in spec.get("command", "") for spec in draft.checks.values()):
        if path.startswith("src/") and path.endswith((".cs", ".csproj", ".targets", ".props")):
            return True  # Compile inputs; --only still runs just the deciding cases.
    return path in draft.paths or any(RR.covers(dep, path) for spec in draft.checks.values()
                                      for dep in check_paths(draft.mod, spec))


STOCK_CHECK = "src/RimMandrake/FlowWorks/selftest_flowworks_stock.py"


def stock_patterns(spec):
    split = JC._only_split(spec.get("command", ""))
    bases = (("python3", STOCK_CHECK, "--only", "\0"), ("python3", STOCK_CHECK, "--only=\0"))
    return [p.strip() for p in split[1].split(",") if p.strip()] if split and split[0] in bases else None


def compiled_rows(root, checks):
    rows = {}
    for command, members in JC._batches([(name, spec, None) for name, spec in checks.items()]):
        output = {}
        row = run_one(root, "compiled groups", {"file": STOCK_CHECK, "command": command}, output=output)
        segments, start = [], 0
        for match in re.finditer(r"(?m)^ok[ \t]+(.+?)\r?$", output.get("stdout", "")):
            segments.append((match.group(1), output["stdout"][start:match.end()]))
            start = match.end()
        for name, spec, _ in members:
            selected = [text for case, text in segments if any(fnmatch(case, p) for p in stock_patterns(spec))]
            if not selected:
                rows[name] = run_one(root, name, spec)
                continue
            text = "\n".join(selected)
            rows[name] = dict(row, command=spec["command"], batch=command,
                              build=JC.test_build(str(root), spec, as_run=True),
                              last=JC._last_line(text, ""), margins=JC.CM.parse(text))
    for name, spec in checks.items():
        if name not in rows:
            rows[name] = run_one(root, name, spec)
    return rows


def proof_runs(root, draft):
    if not draft.checks:
        draft.measured = measured_inputs([])
        return {}
    imported = imported_check_code(root, draft)
    with input_checkout(root, draft.candidate, lambda p: p in imported or proof_inputs(draft, p)) as checkout:
        compiled = {name: spec for name, spec in draft.checks.items() if stock_patterns(spec)}
        rows = {name: run_one(checkout, name, spec) for name, spec in draft.checks.items() if name not in compiled}
        opaque = {name: row["inputs"]["opaque"] for name, row in rows.items()
                  if row.get("inputs", {}).get("opaque")}
        if opaque:
            print("NOTE conservative input relation: " + json.dumps(opaque), flush=True)
        if compiled:
            rows.update(compiled_rows(checkout, compiled))
        draft.measured = measured_inputs(rows.values())
        if draft.measured is not None:
            print(f"PASS measured proof inputs: {len(draft.measured['files'])} file probes, "
                  f"{len(draft.measured['directories'])} directory enumerations", flush=True)
        return {name: rows[name] for name in draft.checks}


DOOR_CHECKS = {
    "flowworks_source_patterns": "selftest_flowworks_source_patterns.py",
    "static_game_state": "selftest_static_game_state.py",
    "settings_screens": "selftest_settings_screens.py",
    "launch_gate": "modcheck/selftest_launch_gate.py",
    "standin_shadowed": "art/selftest_standin_shadowed.py",
    "drawn_art_ruled": "art/selftest_drawn_art_ruled.py",
}
SETTINGS = {(mod.split("#")[0], row[0]) for mod, row in settings_screens.MODS.items()}
SETTINGS.update({("FlowWorks", "RimMandrakeFlowWorksMod.cs"), ("BiomesShell", "RM_BiomesMod.cs")})
STATIC_REGRESSIONS = {row[0] for row in static_game_state.REGRESSIONS}


def flowworks_guard_input(path):
    return path.startswith(("src/RimMandrake/FlowWorks/Source/", "src/RimMandrake/FlowWorks/Defs/",
                            "src/RimMandrake/FlowWorks/Patches/")) and path.endswith((".cs", ".csproj", ".xml"))


def check_names(root, base, tip, paths):
    cs = [p for p in paths if p.endswith(".cs")]
    names = []
    if any(flowworks_guard_input(p) for p in paths):
        names.append("flowworks_source_patterns")
    if any(p in STATIC_REGRESSIONS or (
            any(p.startswith(d + "/") for d in static_game_state.ROOTS)
            and not static_game_state.SKIP_DIRS.intersection(p.split("/")[:-1])) for p in cs):
        names.append("static_game_state")
    if any(len(parts) >= 5 and parts[0] == "src" and parts[3] == "Source"
           and (parts[2], "/".join(parts[4:])) in SETTINGS for parts in (p.split("/") for p in cs)):
        names.append("settings_screens")
    census = [p for p in cs if p.startswith("src/") and "selftest" not in p.lower()
              and not {"obj", "tests", "Scenario"}.intersection(p.split("/")[:-1])]
    if census:
        patch = git(root, "--literal-pathspecs", "diff", "--no-ext-diff", "--no-textconv", "--no-color",
                    "-U0", base, tip, "--", *census)
        if re.search(rb"(?m)^[+-]\s*namespace\s+[A-Za-z_]\w*", patch):
            names.append("launch_gate")
    if any("/Textures/" in p and p.lower().endswith(".png") for p in paths):
        names.extend(("standin_shadowed", "drawn_art_ruled"))
    return names


def scoped_input(path, names):
    if path.startswith(("src/RimMandrake/Utils/", "src/RimMandrake/rimflow/")):
        return True
    if not path.startswith("src/"):
        return "drawn_art_ruled" in names and path.startswith(
            ("infrastructure/state/art/", "infrastructure/state/delegated/"))
    if "flowworks_source_patterns" in names and path.endswith((".cs", ".xml", ".csproj")):
        return True
    if "static_game_state" in names and (
            path in STATIC_REGRESSIONS or (path.endswith(".cs") and
                                          any(path.startswith(d + "/") for d in static_game_state.ROOTS))):
        return True
    if "settings_screens" in names and (path.endswith((".cs", ".csproj")) or
                                         "/Languages/English/Keyed/" in path and path.endswith(".xml")):
        return True
    if "launch_gate" in names and path.endswith(".cs"):
        return True
    return "standin_shadowed" in names and (
        path.endswith((".cs", ".xml")) or "/Textures/" in path and path.lower().endswith(".png"))


def scoped_checks(root, draft):
    for path in draft.paths:
        if path.lower().endswith(".xml"):
            try:
                ET.fromstring(blob(root, draft.candidate, path))
            except ET.ParseError as exc:
                raise Refused(f"{path}: malformed XML ({exc}). Repair the XML and rerun ./tweak") from exc
            print(f"PASS XML {path}", flush=True)
    names = check_names(root, draft.base, draft.candidate, draft.paths)
    rows = []
    if names:
        with input_checkout(root, draft.candidate, lambda p: scoped_input(p, names)) as checkout:
            for name in names:
                path = "src/RimMandrake/Utils/" + DOOR_CHECKS[name]
                rows.append(run_one(checkout, name, {"file": path, "command": "python3 " + path}))
    if draft.measured is not None:
        draft.measured = measured_inputs([{"inputs": draft.measured}, *rows])


def apply_patch(root, patch, allowed):
    paths = git(root, "apply", "--numstat", "-z", data=patch.encode()).split(b"\0")
    for part in filter(None, paths):
        fields = part.split(b"\t", 2)
        if len(fields) != 3 or not allowed(os.fsdecode(fields[2])):
            full("The reader's repair or plant leaves the permitted paths")
    if not any(paths):
        raise Refused("The reader supplied an empty repair or plant")
    git(root, "apply", "--unidiff-zero", "-", data=patch.encode())


def verify_art(root, draft):
    arts = [p for p, kind in draft.kinds.items() if kind == "art"]
    if not arts:
        return
    sys.path.insert(0, str(UTILS / "art"))
    import artledger

    index = artledger.cached_index()
    for path in arts:
        relative = path.split("/Textures/", 1)[1]
        live = index.live.get((artledger.canonical_mod(draft.mod), artledger.canonical_rel(relative)), {})
        digest = sha256(blob(root, draft.candidate, path)).hexdigest()
        before = blob(root, draft.base, path)
        old = sha256(before).hexdigest() if before is not None else None
        authority = live.get("ruling_id") and index.protected(digest)
        if live.get("sha") != digest or (not authority and live.get("prev") not in (old, None)) or not (
                str(live.get("why", "")).startswith("delegated:") or authority):
            full(f"{path} needs the independently judged art install for these pixels")
        if index.protected(old) and not authority:
            raise Refused(f"{path} replaces owner-kept art. His recorded action is required")


def tweak_id(root, before, after, paths):
    h = sha256()
    for p in sorted(paths):
        h.update(json.dumps(p).encode() + b"\0")
        for commit in (before, after):
            data = blob(root, commit, p)
            h.update(sha256(data).digest() if data is not None else b"\0")
    return h.hexdigest()


def write_candidate(root, target, draft):
    for path in draft.paths:
        dest = target / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(blob(root, draft.candidate, path))
        mode = git(root, "ls-tree", draft.candidate, "--", path).split(b" ", 1)[0]
        dest.chmod(0o755 if mode == b"100755" else 0o644)


def scratch_checkout(mod):
    result = subprocess.run([sys.executable, str(UTILS / "scratch_clone.py"), "clone", f"Tweak {mod}",
                             "--name", f"tweak-{mod}-{os.getpid()}-{time.time_ns()}",
                             "--sparse", RR.mod_root(mod), concept(mod), "--fetch"],
                            capture_output=True, text=True, timeout=JC.RUN_TIMEOUT_S)
    if result.returncode:
        raise Refused(result.stderr.strip() or "Could not make the Tweak checkout")
    return Path(result.stdout.strip().splitlines()[-1])


def free_failed_proof(root, work):
    """A Tweak that did not land frees its proof checkout. The checkout holds only a copy of the candidate that the
    maker's own clone (root) still holds; left behind, its dirty files read as stranded work to the clone-pool alarm
    (2026-12-12: 8 tweak-FlowWorks clones, ring CLONE_POOL_BREACH). The diff goes to Transient/tweak_proof/ first;
    any doubt keeps the checkout and names it."""
    try:
        subprocess.run(["git", "-C", str(work), "add", "-A", "--", ".", ":!**/__pycache__/**"], check=True,
                       capture_output=True, timeout=time_budget.CALL_S)
        diff = subprocess.run(["git", "-C", str(work), "diff", "--cached", "--binary", "HEAD"], check=True,
                              capture_output=True, timeout=time_budget.CALL_S).stdout
        unpushed = git(work, "log", "origin/main..HEAD", "--oneline")
        if unpushed:
            raise RuntimeError("the checkout holds commits no remote has")
        out = Path(root) / "Transient" / "tweak_proof"
        out.mkdir(parents=True, exist_ok=True)
        patch = out / (Path(work).name + ".diff")
        patch.write_bytes(diff)
        shutil.rmtree(work)
        print(f"Tweak proof checkout freed; its candidate diff: {patch}", file=sys.stderr)
    except (OSError, RuntimeError, Refused, subprocess.SubprocessError) as exc:
        print(f"Tweak proof checkout: {work} (kept: {exc})", file=sys.stderr)


def copy_candidate_objects(root, work, candidate):
    git(work, "fetch", "-q", str(root), candidate)


def draft_repair(work, draft, verdict):
    allowed = lambda p: p in draft.paths or standalone(draft.mod, p)
    apply_patch(work, verdict["repair"], allowed)
    tracked = git(work, "status", "--porcelain=v1", "-z", "--untracked-files=all")
    paths = [os.fsdecode(row[3:]) for row in tracked.split(b"\0") if row]
    repaired = candidate_commit(work, draft.base, paths, work / ".git")
    git(work, "apply", "-R", "--unidiff-zero", "-", data=verdict["repair"].encode())
    new = plan(work, draft.mod, draft.base, repaired)
    check = verdict["check"]
    if check not in new.checks:
        full(f"The reader asks for an unapproved check {check}")
    with input_checkout(work, repaired, lambda p: proof_inputs(new, p)) as tree:
        apply_patch(tree, verdict["plant"], allowed)
        try:
            run_one(tree, check, new.checks[check], red=True)
        finally:
            git(tree, "apply", "-R", "--unidiff-zero", "-", data=verdict["plant"].encode())
    measured = proof_runs(work, new)
    apply_patch(work, verdict["repair"], allowed)
    fixed = changes(work, draft.candidate, repaired)
    sources = {path for path in fixed if new.kinds[path] not in ("art", "derived")}
    sources.update(row["file"] for row in new.checks.values() if row.get("file"))
    snapshot = {path: blob(work, repaired, path).decode("utf-8") for path in sorted(sources)}
    return new, measured, {"fixed": fixed, "files": snapshot, "promises": new.promises, "checks": list(new.checks)}


@contextmanager
def fence(root, work, draft, recpath, receipt, head, upstream, hand=None):
    check_drift(work, draft, upstream)
    expected = sorted([*draft.paths, recpath])
    if rev(work, head + "^") != upstream or sorted(changes(work, upstream, head)) != expected:
        raise Refused("The landing gained unrelated commits or paths. Sync and rerun the same Tweak")
    if any(blob(work, head, p) != blob(work, draft.candidate, p) for p in draft.paths):
        raise Refused("The landing bytes differ from the reviewed change. Sync and rerun the same Tweak")
    if blob(work, head, recpath) != receipt:
        raise Refused("The landing receipt differs from the completed proof")
    art_only = bool(draft.paths) and all(draft.kinds[p] == "art" for p in draft.paths)
    with C.txn() as conn:
        control_read(root, draft.mod, draft.stage, conn, art_only=art_only, hand=hand, record=True)
        yield


def refresh_scoped_candidate(work, draft, upstream):
    """Keep completed proof inputs fixed, then measure the census on the current tip."""
    check_drift(work, draft, upstream, False)
    if upstream == draft.base:
        return draft
    if any((work / p).read_bytes() != blob(work, draft.candidate, p) for p in draft.paths):
        raise Refused("The candidate changed after offline proof. Restore it and rerun the Tweak")
    candidate = candidate_commit(work, upstream, draft.paths, work / ".git")
    return replace(draft, base=upstream, candidate=candidate)


def land(root, work, draft, row, message, hand=None):
    recpath = receipt_path(draft.mod, row["id"])
    cfg = P.pipeline_cfg(str(work))
    refuse_pipeline([*draft.paths, recpath], cfg)
    git(work, "fetch", "-q", "origin", "main")
    draft = refresh_scoped_candidate(work, draft, rev(work, "refs/remotes/origin/main"))
    scoped_checks(work, draft)
    row["measured_inputs"] = draft.measured
    receipt = (json.dumps(row, indent=2, ensure_ascii=False) + "\n").encode()
    dest = work / recpath
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(receipt)
    paths = [*draft.paths, recpath]
    subject = message if message.startswith("polish:") else f"tweak: {message}"
    tip = candidate_commit(work, draft.base, paths, work / ".git", subject)
    # This checkout belongs to the Tweak alone. The temporary index supplied
    # the commit, so updating the branch and index leaves the reviewed files in place.
    git(work, "reset", "-q", "--mixed", tip)
    sha = P.land(str(work), push_fence=lambda head, up: fence(root, work, draft, recpath, receipt, head, up, hand=hand))
    print(f"PUBLISHED {sha}", flush=True)
    return sha


DEPLOY_TOOL = "src/RimMandrake/Utils/deploy_custom_mods.py"
DEPLOY_HOLDS = "src/DEPLOY_HOLD.txt"
BIOME_MANIFEST = "src/RimMandrake/Biomes.compose.json"
deploy_process = subprocess.run


def deploy_payload(root, sha, mod):
    import biomes_compose

    manifest = blob(root, sha, BIOME_MANIFEST)
    manifest = json.loads(manifest) if manifest else None
    members = biomes_compose.composed_entries(manifest) if manifest else []
    folded = any(entry["source"] == mod for entry in members)
    payload = {RR.mod_root(mod)}
    if folded:
        payload.update(RR.mod_root(entry["source"]) for entry in members)
        payload.add(RR.mod_root(manifest["shell"]["source"]))
    return (["--compose", "biomes"] if folded else ["--mod", mod]), payload


def deploy_inputs(root, sha, mod):
    options, payload = deploy_payload(root, sha, mod)

    def inputs(path):
        return (path.startswith(("src/RimMandrake/Utils/", "src/RimMandrake/rimflow/",
                                 "infrastructure/state/modlists/"))
                or path in (BIOME_MANIFEST, DEPLOY_HOLDS, "src/Directory.Build.props")
                or (path.startswith("src/") and path.endswith(".xml"))
                or any(RR.covers(folder, path) for folder in payload))

    return options, inputs


def deploy(root, sha, mod, game):
    options, inputs = deploy_inputs(root, sha, mod)
    with input_checkout(root, sha, inputs) as tree:
        argv = [sys.executable, DEPLOY_TOOL, "--instance", game, *options]
        plan_result = deploy_process(argv, cwd=tree, timeout=JC.RUN_TIMEOUT_S, capture_output=True, text=True)
        print(plan_result.stdout, end="", flush=True)
        if plan_result.stderr:
            print(plan_result.stderr, end="", file=sys.stderr)
        # The deploy tool returns 1 for a completed plan with files to copy.
        summary = {0: "Everything in sync.", 1: "Drift found. Re-run with --apply to deploy."}
        if (plan_result.returncode not in summary
                or not plan_result.stdout.rstrip().endswith(summary[plan_result.returncode])
                or "DEF GUARD: --apply of this plan would be REFUSED" in plan_result.stdout):
            raise Refused(f"{mod} already published at {sha}; {game} deploy plan failed")
        applied = deploy_process([*argv, "--apply"], cwd=tree, timeout=JC.RUN_TIMEOUT_S)
        if applied.returncode:
            raise Refused(f"{mod} already published at {sha}; {game} deploy apply failed")


def landed_tweak(root, mod, message, upstream, paths):
    """Recover the receipt when a sync already brought the reviewed bytes into this clone."""
    sha = git(root, "--literal-pathspecs", "log", "-1", "--format=%H", upstream, "--", *paths).decode().strip()
    if not sha:
        return None
    delta = changes(root, sha + "^", sha)
    extra = set(delta).difference(paths)
    if not set(paths).issubset(delta) or len(extra) != 1:
        return None
    ident = Path(next(iter(extra))).stem
    if not re.fullmatch(r"[0-9a-f]{64}", ident) or extra != {receipt_path(mod, ident)}:
        return None
    row = receipt_at(root, mod, ident, sha)
    return sha if row and row["subject"] == message and sorted(row["paths"]) == sorted(paths) else None


def resume_deploy(root, mod, game, sha, upstream, paths, hand=None):
    stage = read_json(root, upstream, concept(mod) + "/version/stage_record.json").get("stage")
    textures = RR.mod_root(mod) + "/Textures/"
    art_only = bool(paths) and all(
        path.startswith(textures) and path.endswith(".png")
        and path_kind(root, mod, sha + "^", sha, path) == "art" for path in paths
    )
    require_idle(root, mod, stage, art_only=art_only, hand=hand)
    _, payload = deploy_payload(root, sha, mod)
    if changes(root, sha, upstream, *sorted(payload), BIOME_MANIFEST, DEPLOY_HOLDS):
        raise Refused(f"{mod} already published at {sha}; deploy the current mod from a synced clone")
    deploy(root, sha, mod, game)


def retry_command(args, paths):
    parts = ["./tweak", args.mod, "-m", args.message]
    if args.maker != "codex":
        parts += ["--maker", args.maker]
    if args.deploy:
        parts += ["--deploy", args.deploy]
    if args.ordered:
        parts += ["--ordered", args.ordered]
    parts.extend(paths)
    return shlex.join(parts)


def run(root, args):
    start = time.monotonic()
    mod = args.mod
    concept(mod)
    if P.door_skips():
        raise Refused("Unset the publish door skip variables and run the same Tweak")
    if "\n" in args.message or not args.message.strip():
        raise Refused("Give the Tweak a one-line subject")
    paths = P.rel_paths(str(root), args.paths, os.getcwd())
    game = game_names.show(game_names.letter(args.deploy)) if args.deploy else None
    with mod_lock(mod):
        base = rev(root, "HEAD")
        if git(root, "diff", "--cached", "--name-only", "-z"):
            raise Refused("Supply unstaged paths from a clone with a clean index")
        for path in paths:
            target = root / path
            if not target.is_file() or target.is_symlink() or target.resolve() != target:
                full(f"{path} is absent or traverses a symlink")
        cand = candidate_commit(root, base, paths, root / ".git")
        ident = tweak_id(root, base, cand, paths)
        git(root, "fetch", "-q", "origin", "main")
        upstream = rev(root, "refs/remotes/origin/main")
        prior = receipt_at(root, mod, ident, upstream)
        if prior:
            print(f"Tweak {ident[:10]} already published for {mod}")
            if game:
                sha = git(root, "log", "-1", "--format=%H", upstream, "--", receipt_path(mod, ident)).decode().strip()
                resume_deploy(root, mod, game, sha, upstream, prior["paths"], hand=args.ordered)
            return
        if game and not changes(root, base, cand):
            sha = landed_tweak(root, mod, args.message, upstream, paths)
            if sha:
                print(f"PUBLISHED {sha} (recovered Tweak receipt for {mod})", flush=True)
                resume_deploy(root, mod, game, sha, upstream, paths, hand=args.ordered)
                return
        refuse_pipeline(paths, pipeline_at(root, upstream))
        if git(root, "merge-base", "--is-ancestor", base, upstream, missing=True) is None:
            raise Refused("This clone has unpublished commits. Publish those separately, then rerun the Tweak")
        stage = read_json(root, upstream, concept(mod) + "/version/stage_record.json").get("stage")
        draft = plan(root, mod, base, cand)
        art_only = bool(draft.paths) and all(draft.kinds[p] == "art" for p in draft.paths)
        require_idle(root, mod, stage, art_only=art_only, hand=args.ordered)
        check_drift(root, draft, upstream, False, False)
        verify_art(root, draft)
        work = scratch_checkout(mod)
        landed = False
        try:
            # The shared-store checkout does not have this clone's unreferenced
            # candidate object. Drift checks read that candidate before replay.
            copy_candidate_objects(root, work, draft.candidate)
            check_drift(work, draft, rev(work, "HEAD"), False, False)
            # The checkout can include new unrelated commits. Recreate the same
            # candidate on that exact parent and measure what will actually land.
            write_candidate(root, work, draft)
            base = rev(work, "HEAD")
            cand = candidate_commit(work, base, paths, work / ".git")
            draft = plan(work, mod, base, cand)
            art_only = bool(draft.paths) and all(draft.kinds[p] == "art" for p in draft.paths)
            ordered = require_idle(work, mod, draft.stage, art_only=art_only, hand=args.ordered)
            measured = proof_runs(work, draft)
            runs = len(measured)
            readers = []
            unread = unread_csharp_paths(draft.paths)
            row = {"schema": 1, "id": ident, "mod": mod, "version": draft.version, "subject": args.message,
                   "maker": args.maker, "paths": draft.paths, "reads": readers, "offline": {name: {k: v for k, v in proof.items() if k != "inputs"}
                                                  for name, proof in measured.items()},
                   "visual": "art" in draft.kinds.values(), "deferred": [],
                   "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
            if unread:
                row["unread"] = unread
            if ordered:     # who ordered the fix past the stop, and why: on the receipt as in the control act
                row["ordered_fix"] = {"by": ordered["order"]["by"], "why": ordered["order"]["why"],
                                      "unit": ordered["order"].get("unit"), "passed": ordered["passed"]}
            sha = land(root, work, draft, row, args.message, hand=args.ordered)
            landed = True
            print(f"TWEAK {ident[:10]} · {runs} offline check run(s) · {len(readers)} blind read(s) · "
                  f"1 publish · {time.monotonic() - start:.2f} s · {sha}", flush=True)
            if game:
                require_idle(work, mod, draft.stage, art_only=art_only, hand=args.ordered)
                deploy(work, sha, mod, game)
        finally:
            if landed and not git(work, "status", "--porcelain") and not git(work, "log", "origin/main..HEAD", "--oneline"):
                shutil.rmtree(work)
            else:
                free_failed_proof(root, work)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mod")
    parser.add_argument("-m", "--message", required=True)
    parser.add_argument("--maker", choices=READERS, default="codex")
    parser.add_argument("--deploy", metavar="GAME", help="plan and apply the landed change to the named game's Mods folder")
    parser.add_argument("--ordered", metavar="WHY",
                        help="the Conductor window's (or the owner's) order of this fix on a mod that `pipe off <Mod>` "
                             "or the one-mod rule stops: WHY passes those stops and is recorded; a launched run carries "
                             "its order from its launch (detached_helper.py launch --ordered-fix) and needs no flag")
    parser.add_argument("paths", nargs="+")
    args = parser.parse_intermixed_args(argv)
    P.install_term_handlers()
    try:
        run(Path(P.toplevel()), args)
    except (Refused, P.Refuse, C.Unreadable, C.Refused, H.Unreadable, FRB.CouldNotLook, OSError, ValueError, ET.ParseError,
            SyntaxError, subprocess.SubprocessError) as exc:
        print(f"TWEAK REFUSED: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
