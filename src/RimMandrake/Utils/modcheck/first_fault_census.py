#!/usr/bin/env python3
"""first_fault_census.py - how many live scenes stop at their first fault. Static (AST), no game.

Page: design/specs/2026-12-15-scene-telemetry/boundary.md (rule 4: a scene keeps testing after its first failed claim when
later claims do not depend on it). Re-run it as mods mark rows `independent=True`.
    python3 src/RimMandrake/Utils/modcheck/first_fault_census.py <repo root> [--mod <Mod>[,<Mod>...]] [--by-mod]

Suite chains: a @<suite>.chain function's rows, each a `with <t>.component(...)` or a `with <wrapper>(...)` where the
wrapper is a @contextmanager of the same file that opens `<t>.component(...)` (Pyrelands' `_comp(t, name, **kw)`: a
census that read only `.component` missed every such chain). After a FAIL every later row is UNMEASURED unless it says
independent=True. Range scenes: a scene module's read() that raises leaves every bar of the scene unread, unless the
module declares SPLIT_READ (the reason one read error stays on its own bars, or {scene: reason}; its selftest proves
it)."""
import ast, glob, json, os, sys


def independence(call):
    for keyword in call.keywords:
        if keyword.arg == "independent":
            return bool(keyword.value.value) if isinstance(keyword.value, ast.Constant) else None
    return False


def _called(call):
    f = call.func
    return f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else None


def _components(fn):
    return [i.context_expr for s in ast.walk(fn) if isinstance(s, ast.With) for i in s.items
            if isinstance(i.context_expr, ast.Call) and _called(i.context_expr) == "component"]


def _forwards(fn):
    """A wrapper that names `independent` as its own parameter and does not hand it to `.component(...)` keeps it:
    its rows still stop after an earlier FAIL (FeverWood's `_comp(t, name, independent=False, **kw)` reads it as "my
    own fault does not latch the chain", a different promise)."""
    own = {a.arg for a in fn.args.args + fn.args.kwonlyargs}
    return "independent" not in own or any(k.arg == "independent" for c in _components(fn) for k in c.keywords)


def _is_contextmanager(fn):
    return any((isinstance(d, ast.Name) and d.id == "contextmanager")
               or (isinstance(d, ast.Attribute) and d.attr == "contextmanager") for d in fn.decorator_list)


def _is_chain(fn):
    return any(isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr == "chain"
               for d in fn.decorator_list)


def mod_of(rel):
    parts = rel.split(os.sep)
    return parts[2] if len(parts) > 3 else parts[-1]


def chains_of(root):
    """-> [(path, chain, rows, [independence of each row after the first])]."""
    out = []
    for path in glob.glob(os.path.join(root, "src", "**", "*.py"), recursive=True):
        # judged below the root: run_selftests' TMPDIR is named selftest_run_*, and a root inside it read 0 mods
        if "/selftest" in "/" + os.path.relpath(path, root).replace(os.sep, "/"):
            continue
        try:
            tree = ast.parse(open(path, encoding="utf-8").read())
        except (SyntaxError, UnicodeDecodeError, ValueError):
            continue
        functions = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
        wrappers = {n.name: _forwards(n) for n in functions if _is_contextmanager(n) and not _is_chain(n) and _components(n)}
        for node in functions:
            if not _is_chain(node):
                continue
            rows = []
            for sub in ast.walk(node):
                if isinstance(sub, ast.With):
                    for item in sub.items:
                        c = item.context_expr
                        if isinstance(c, ast.Call) and (_called(c) == "component" or _called(c) in wrappers):
                            rows.append(c)
            # ast.walk visits breadth first. A conditional first row can precede a top-level row.
            rows.sort(key=lambda call: (call.lineno, call.col_offset))
            out.append((os.path.relpath(path, root), node.name, len(rows),
                        [independence(call) if wrappers.get(_called(call), True) else False for call in rows[1:]]))
    return out


# A shared scene core whose readers split by themselves, declared here because its mod is switched off (the user's
# order of 11:12 AM PST 2026-12-14): Ignition's dense.collect_all keeps one member's fault its own
# (src/RimMandrake/Ignition/selftest_ignition_scenes.py test_p3_a_member_that_raises_is_its_own).
KNOWN_SPLIT = {"src/RimMandrake/Ignition/scenes/range_scenes.py": "member by member (dense.collect_all)"}


def _core_of(tree, module):
    """-> the repo path of the module whose `read` this scene module re-exports (`read = _core.read`), or None."""
    aliases = {a.asname or a.name: a.name for n in tree.body if isinstance(n, ast.Import) for a in n.names}
    for n in tree.body:
        if not isinstance(n, ast.Assign):
            continue
        values = n.value.elts if isinstance(n.value, ast.Tuple) else [n.value]
        for v in values:
            if isinstance(v, ast.Attribute) and v.attr == "read" and isinstance(v.value, ast.Name) \
                    and v.value.id in aliases:
                return os.path.join(os.path.dirname(module), aliases[v.value.id].replace(".", "/") + ".py")
    return None


def _split_declared(root, module, scene=None, _depth=0):
    if module in KNOWN_SPLIT:
        return True
    try:
        tree = ast.parse(open(os.path.join(root, module), encoding="utf-8").read())
    except (OSError, SyntaxError, UnicodeDecodeError, ValueError):
        return None
    for n in tree.body:
        if not isinstance(n, ast.Assign):
            continue
        for target in n.targets:
            names = target.elts if isinstance(target, ast.Tuple) else [target]
            if any(isinstance(t, ast.Name) and t.id == "SPLIT_READ" for t in names):
                # a reason in words, {scene: reason} for a module that reads several scenes, or the shared core's
                # (`SPLIT_READ = _core.SPLIT_READ`); an empty string says nothing
                if isinstance(n.value, ast.Dict):
                    return any(isinstance(k, ast.Constant) and k.value == scene for k in n.value.keys)
                return not (isinstance(n.value, ast.Constant) and not str(n.value.value).strip())
    core = _core_of(tree, module)
    return bool(core and _depth < 2 and _split_declared(root, core, scene, _depth + 1))


def scenes_of(root):
    """-> [(mod, scene, bars, split)] from each design/concepts/<Mod>/version/range.json; split None = module unread."""
    out = []
    for p in sorted(glob.glob(os.path.join(root, "design", "concepts", "*", "version", "range.json"))):
        try:
            spec = json.load(open(p))
        except ValueError:
            continue
        for s in spec.get("scenes") or []:
            out.append((p.split(os.sep)[-3], s.get("name"), len(s.get("bars") or []),
                        _split_declared(root, s.get("module") or "", s.get("name"))))
    return out


def main(argv):
    root = argv[0]
    only = set(argv[argv.index("--mod") + 1].split(",")) if "--mod" in argv else None
    chains = [c for c in chains_of(root) if only is None or mod_of(c[0]) in only]
    multi = [c for c in chains if c[2] >= 2]
    stop = [c for c in multi if all(value is False for value in c[3])]
    unknown = [c for c in multi if None in c[3] and True not in c[3]]
    mods = sorted({mod_of(c[0]) for c in chains})
    later = sum(c[2] - 1 for c in multi)
    kept = sum(sum(1 for v in c[3] if v is True) for c in multi)
    print("suite chains: %d in %d mods; with 2+ rows: %d; of those stop at the first FAIL (no independent row): %d"
          % (len(chains), len(mods), len(multi), len(stop)))
    print("  continuation after first-row FAIL unknown: %d" % len(unknown))
    print("  rows after the first row in those chains (left UNMEASURED by a first-row FAIL): %d"
          % sum(c[2] - 1 for c in stop))
    print("  rows after the first row, all chains with 2+ rows: %d; still scored after a first-row FAIL (independent): %d"
          % (later, kept))
    if "--by-mod" in argv:
        for mod in mods:
            mine = [c for c in multi if mod_of(c[0]) == mod]
            if mine:
                print("    %-24s chains %3d  later rows %4d  independent %4d"
                      % (mod, len(mine), sum(c[2] - 1 for c in mine), sum(sum(1 for v in c[3] if v is True) for c in mine)))
    sc = [s for s in scenes_of(root) if only is None or s[0] in only]
    multi_bar = [s for s in sc if s[2] >= 2]
    whole = [s for s in multi_bar if not s[3]]
    print("range scenes: %d in %d mods; with 2+ bars: %d; of those one raise in read() leaves all unread: %d"
          % (len(sc), len({s[0] for s in sc}), len(multi_bar), len(whole)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
