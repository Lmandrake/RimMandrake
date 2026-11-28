#!/usr/bin/env python3
"""A live chain calls no row of a scene that left its mod's test table
(RIMMANDRAKE_DROP_OFF_TABLE_SCENE_ROWS_WITH_THEIR_TABLE).

Why: the SteveDesktop filler runs a mod's chains, not its test table. A scene taken out of
`design/concepts/<Mod>/version/test_table.json` whose rows a chain still calls keeps running: the rows fail again on
each run and file findings that the findings judge retires (week of 2026-11-21: Pyrelands `sc_ash_ground` in chain
`ground_deep_ash`, 7 retires; `sc_furnace_bed` in chain `furnace_sleep`, 3 retires;
infrastructure/state/facts/operations.md).

What it reads, per mod that has both `design/concepts/<Mod>/scenes.json` and `version/test_table.json`:
  - the scenes out of the table: every `id` in scenes.json `scenes` that is not a test id of the test table;
  - every non-selftest `.py` file in `src/RimMandrake/<Mod>/`: its `@<suite>.chain("<name>")` functions, and the
    functions each chain reaches by plain calls inside the same file;
  - a ROW of a scene is a reached function, other than the chain itself, whose docstring opens with the scene id
    (`sc_x: ...`, `sc_x (g4): ...` or `Scene sc_x ...`), the form the mods' scene-part helpers use.
A reached row of a scene out of the table is RED: take the call out of the chain, and delete the function (and the
selftest rows that assert it) when nothing else names it.

What it leaves alone, on purpose:
  - a chain function that is itself the entry point of a scene out of the table, and that no in-table test names (scenes.json `entry_point`): the designer stage requires
    that entry point to exist (designer_stage.entry_point_exists), so taking it out is a design change of scenes.json,
    not a row move. Such a chain is reported as a NOTE only; if it fails on the filler, write a polish line that
    names the chain (operations.md);
  - a call through another module (`mod.func(t)`): not followed. Today's scene-part helpers are all same-file.

Exit: 0 no row of a scene out of the table is called; 1 at least one is (each named with its repair);
2 could not look (a file it must read does not parse). The planted fixtures run first, on every call: a planted row
must read RED and a clean or unreached row must not, else exit 2 (the check is broken, not the mods).

  python3 src/RimMandrake/Utils/selftest_chain_rows_left_table.py [--mod <Mod>]
"""
import ast
import json
import os
import re
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ROW_DOC = re.compile(r"^(?:Scene\s+)?(sc_[A-Za-z0-9_]+)\b")


class CouldNotLook(Exception):
    pass


def _load_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        raise CouldNotLook("%s: %s" % (path, e))


def scenes_out_of_table(scenes_doc, table_doc):
    """-> ({scene id: scene} of scenes.json, {ids not in the table})."""
    scenes = scenes_doc.get("scenes") if isinstance(scenes_doc, dict) else scenes_doc
    by_id = {s["id"]: s for s in scenes or [] if isinstance(s, dict) and s.get("id")}
    tests = (table_doc or {}).get("tests") or {}
    in_table = set(tests) if isinstance(tests, dict) else set()
    if isinstance(tests, dict):
        in_table |= {v.get("id") for v in tests.values() if isinstance(v, dict) and v.get("id")}
    else:
        in_table |= {v.get("id") for v in tests if isinstance(v, dict) and v.get("id")}
    return by_id, {i for i in by_id if i not in in_table}


def chain_rows(source, path="<src>"):
    """-> [(chain name, chain function, row function, row line, scene id)] of every function a chain reaches by plain
    same-file calls whose docstring opens with a scene id. Raises CouldNotLook on a parse error."""
    try:
        tree = ast.parse(source, filename=path)
    except SyntaxError as e:
        raise CouldNotLook("%s: %s" % (path, e))
    funcs = {}
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            funcs.setdefault(n.name, n)
    chains = {}
    for n in funcs.values():
        for d in n.decorator_list:
            if (isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr == "chain" and d.args
                    and isinstance(d.args[0], ast.Constant) and isinstance(d.args[0].value, str)):
                chains[d.args[0].value] = n.name

    def callees(name):
        return {c.func.id for c in ast.walk(funcs[name])
                if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id in funcs}

    out = []
    for chain, fn in sorted(chains.items()):
        seen, stack = set(), [fn]
        while stack:
            f = stack.pop()
            if f in seen:
                continue
            seen.add(f)
            stack.extend(callees(f))
        for f in sorted(seen - {fn}):
            m = ROW_DOC.match(ast.get_docstring(funcs[f]) or "")
            if m:
                out.append((chain, fn, f, funcs[f].lineno, m.group(1)))
    return out, chains


def check_mod(repo, mod):
    """-> (reds, notes) for one mod; ([], []) when the mod has no scenes.json or no test table."""
    cdir = os.path.join(repo, "design", "concepts", mod)
    sj, tt = os.path.join(cdir, "scenes.json"), os.path.join(cdir, "version", "test_table.json")
    if not (os.path.isfile(sj) and os.path.isfile(tt)):
        return [], []
    table = _load_json(tt)
    by_id, out = scenes_out_of_table(_load_json(sj), table)
    if not out:
        return [], []
    sdir = os.path.join(repo, "src", "RimMandrake", mod)
    reds, notes = [], []
    tests = table.get("tests") or {}
    named = set()   # chains an in-table test still runs: its chain is no NOTE (its out-of-table rows still are RED)
    for v in (tests.values() if isinstance(tests, dict) else tests):
        if isinstance(v, dict):
            named |= set((v.get("testq") or {}).get("chains") or []) | ({v["entry"]} if v.get("entry") else set())
    entry_chains = {}
    for sid in sorted(out):
        ep = str(by_id[sid].get("entry_point") or "")
        if "::" in ep:
            entry_chains.setdefault(ep.split("::", 1)[1], []).append(sid)
    for name in sorted(os.listdir(sdir)) if os.path.isdir(sdir) else []:
        if not name.endswith(".py") or name.startswith("selftest_"):
            continue
        path = os.path.join(sdir, name)
        with open(path, encoding="utf-8") as f:
            src = f.read()
        if ".chain(" not in src:
            continue
        rel = os.path.relpath(path, repo)
        rows, chains = chain_rows(src, rel)
        for chain, fn, row, line, sid in rows:
            if sid in out:
                reds.append("%s: chain `%s` (%s) calls `%s` (%s:%d), a row of %s, which is not in %s: take the call "
                            "out of the chain, and delete `%s` and the selftest rows that assert it when nothing else "
                            "names it" % (mod, chain, fn, row, rel, line, sid,
                                          os.path.relpath(tt, repo), row))
        for chain, fn in sorted(chains.items()):
            if chain in named:
                continue
            for sid in entry_chains.get(fn, []) + (entry_chains.get(chain, []) if chain != fn else []):
                notes.append("%s: chain `%s` is the entry point of %s, which is not in the test table (left alone: "
                             "scenes.json names it; a polish line names the chain if it fails on the filler)"
                             % (mod, chain, sid))
    return reds, sorted(set(notes))


def all_mods(repo):
    root = os.path.join(repo, "design", "concepts")
    return sorted(d for d in os.listdir(root) if os.path.isfile(os.path.join(root, d, "scenes.json")))


# ------------------------------------------------------------------ planted fixtures (the check checks itself)
FIX_SRC = '''
from modcheck import Suite
suite = Suite("Fix")

@suite.chain("alpha")
def alpha(t):
    """Scene sc_kept: the chain."""
    _kept_part(t)
    _gone_part(t)

@suite.chain("beta")
def beta(t):
    _inner(t)

def _inner(t):
    _gone_deep(t)

def _kept_part(t):
    """sc_kept: a part of a scene in the table."""

def _gone_part(t):
    """sc_gone: a part of a scene that left the table."""

def _gone_deep(t):
    """Scene sc_gone (g4): reached two calls down."""

def _gone_unreached(t):
    """sc_gone: defined, called by no chain."""
'''


def _fixture(tmp, in_table):
    c = os.path.join(tmp, "design", "concepts", "Fix", "version")
    s = os.path.join(tmp, "src", "RimMandrake", "Fix")
    os.makedirs(c)
    os.makedirs(s)
    with open(os.path.join(tmp, "design", "concepts", "Fix", "scenes.json"), "w") as f:
        json.dump({"scenes": [{"id": "sc_kept", "entry_point": "src/RimMandrake/Fix/validation.py::alpha"},
                              {"id": "sc_gone", "entry_point": "src/RimMandrake/Fix/validation.py::beta"}]}, f)
    with open(os.path.join(c, "test_table.json"), "w") as f:
        json.dump({"tests": {i: {"id": i} for i in in_table}}, f)
    with open(os.path.join(s, "validation.py"), "w") as f:
        f.write(FIX_SRC)


def fixtures():
    """-> [] when the check sees a planted row and stays quiet on a clean table, else the broken expectations."""
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        _fixture(tmp, ["sc_kept"])
        reds, notes = check_mod(tmp, "Fix")
        got = sorted(re.search(r"calls `(\w+)`", r).group(1) for r in reds)
        if got != ["_gone_deep", "_gone_part"]:
            bad.append("planted: expected RED on _gone_deep and _gone_part, got %r" % got)
        if any("_kept_part" in r or "_gone_unreached" in r for r in reds):
            bad.append("planted: a kept or unreached row read RED: %r" % reds)
        if not any("`beta`" in n and "sc_gone" in n for n in notes):
            bad.append("planted: the whole chain of sc_gone gave no NOTE: %r" % notes)
    with tempfile.TemporaryDirectory() as tmp:
        _fixture(tmp, ["sc_kept", "sc_gone"])
        reds, notes = check_mod(tmp, "Fix")
        if reds or notes:
            bad.append("clean: every scene in the table, yet RED %r NOTE %r" % (reds, notes))
    return bad


def main(argv):
    mods = None
    if "--mod" in argv:
        mods = [argv[argv.index("--mod") + 1]]
    broken = fixtures()
    if broken:
        for b in broken:
            print("BROKEN CHECK %s" % b)
        print("COULD NOT LOOK: the planted fixtures failed; the check is broken, not the mods")
        return 2
    print("ok   planted fixtures: a reached row of a scene out of the table reads RED; clean and unreached rows do not")
    reds, notes = [], []
    try:
        for mod in mods or all_mods(REPO):
            r, n = check_mod(REPO, mod)
            reds += r
            notes += n
    except CouldNotLook as e:
        print("COULD NOT LOOK: %s" % e)
        return 2
    for n in notes:
        print("NOTE %s" % n)
    for r in reds:
        print("FAIL %s" % r)
    print("%s: %d row(s) of scenes out of their test table still called by a live chain"
          % ("FAIL" if reds else "PASS", len(reds)))
    return 1 if reds else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
