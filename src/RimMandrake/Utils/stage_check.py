#!/usr/bin/env python3
"""stage_check.py - THE OFFLINE STAGE CHECK: a mod's scenes read against the def data, the bridge tools and the scene
library, with no game. Page: design/specs/2026-12-13-offline-stage-check/boundary.md.

    python3 src/RimMandrake/Utils/stage_check.py run <Mod> [--write]   read every scene source; exit 0 GREEN, 1 RED,
                                                                     2 COULD NOT LOOK; --write lands the record that
                                                                     the live gate reads
    python3 src/RimMandrake/Utils/stage_check.py read <Mod> [--no-run]   the gate's reading of the build of now: GREEN,
                                                                     RED or COULD NOT LOOK; a record of another build
                                                                     runs the check here (seconds); --no-run reads
                                                                     STALE or NOT RUN instead
    python3 src/RimMandrake/Utils/stage_check.py facts --dump <defs.sqlite>   rebuild the committed def facts

A scene source is a mod-owned Python file that a live scene runs: each range scene module of range.json, each file that
an in-game (stage 6) check of the test table names, and every mod-owned file they import. The library (Utils/, rimflow/)
is not a scene source. Each rule reads the source text and the committed data and names a fault with its file and line;
no rule runs the scene. What no rule can see (a reply's shape, a computed cell, the engine's own behaviour) needs the game.

The rules (each names the LeaningScrub visit 1 fault it was made from):
  def_in_game        a def named where a def is read (a kind=, thing=, jobDef=, ops 'Def:...' ...) is in the game after
                     Cherry Picker (Apparel_PowerArmor and Cat cut, Gun_HuntingRifle no ThingDef)
  def_cut_literal    any text that names only defs the game does not have (a cut kind in a tuple of kinds)
  tool_unknown       a bridge tool name no catalogue holds
  tool_arg_unknown   an argument the tool does not take (the bridge drops it unread)
  tool_arg_range     a literal argument outside the range the tool's C# refuses (pen_pin ticks 2,000,000 > 600,000)
  def_field_unknown  a jawa/get_defs field that the def's class does not have (hidden on ThingDef: '(no such field)')
  stage_args         a scene-library stage() argument the library refuses (a list cell, an alias that is not letters,
                     digits and _, an alias built from a negative number)
  plant_ground       a plant sown by a scene that never lays the ground it needs (RM_Grellspine needs polluted ground,
                     RM_Fuzz refused on Sand, edge cells of natural granite)
  cast_random        a humanlike pawn spawned raw that never receives the fixed cast (scene_cast.fix): a random
                     colonist's backstory or age can disable the work the scene orders
"""
import argparse
import ast
import gzip
import hashlib
import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
REPO = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
PROGRAM = 'src/RimMandrake/Utils/stage_check.py'
FACTS = 'infrastructure/state/dumps/stage_check/facts.json.gz'
TOOL_DIR = 'src/RimMandrake/bridgetools/JawaBench.BridgeTools'
TOOL_SCHEMAS = 'src/RimMandrake/Utils/northstar_driver/tool_schemas.json'
SHIP = 'infrastructure/state/cherrypicker/CherryPicker.SHIP.xml'
DEF_INDEX = 'infrastructure/state/dumps/def_index/full_list_defs.tsv.gz'
LIBRARY_DIRS = ('src/RimMandrake/Utils/', 'src/RimMandrake/rimflow/', 'src/RimMandrake/bridgetools/')
GREEN, RED, STALE, NOT_RUN, CNL = 'GREEN', 'RED', 'STALE', 'NOT RUN', 'COULD NOT LOOK'
TOOL_NAME = re.compile(r'^(?:jawa|rimworld|deepfire|rimbridge|jawabench)/[a-z0-9_]+$')
ALIAS = re.compile(r'^[A-Za-z0-9_]+$')
# Arguments whose value is a def: name -> def type. A name ending in Def is read by its stem (plantDef -> ThingDef).
DEF_ARGS = {'def': 'ThingDef', 'defName': 'ThingDef', 'kind': 'PawnKindDef', 'kindDef': 'PawnKindDef', 'pawnKind': 'PawnKindDef', 'pawnKindDef': 'PawnKindDef',
            'thing': 'ThingDef', 'thingDef': 'ThingDef', 'stuff': 'ThingDef', 'plant': 'ThingDef', 'plantDef': 'ThingDef',
            'race': 'ThingDef', 'jobDef': 'JobDef', 'terrain': 'TerrainDef', 'terrainDef': 'TerrainDef',
            'weather': 'WeatherDef', 'weatherDef': 'WeatherDef', 'hediff': 'HediffDef', 'hediffDef': 'HediffDef',
            'biome': 'BiomeDef', 'childhood': 'BackstoryDef', 'adulthood': 'BackstoryDef', 'workType': 'WorkTypeDef',
            'trait': 'TraitDef', 'recipe': 'RecipeDef', 'recipeDef': 'RecipeDef', 'research': 'ResearchProjectDef'}
# Tools whose ops= text is 'Def:cells;Def:cells': the def type of the ops.
OPS_DEFS = {'jawa/set_plants': 'ThingDef', 'jawa/spawn_batch': 'ThingDef', 'jawa/build_batch': 'ThingDef',
            'jawa/set_terrain_batch': 'TerrainDef'}
OPS_WORDS = {'jawa/set_plants': {'CLEAR'}}      # words of the tool in the place of a def ('CLEAR:x,z,w,h' clears plants)
SOW = {'jawa/set_plants', 'jawa/spawn_batch'}
TERRAIN_TOOLS = {'jawa/set_terrain_batch'}
POLLUTION_TOOLS = {'jawa/set_pollution'}
WEATHER_WORDS = {'Clear'}       # values that are a word of the tool, not a def (weather_set weather='Clear' is a WeatherDef too)
# An argument that DEF_ARGS reads as a def but that one tool reads as its own word: jawa/thing_set_sample's kind= is its mode
# (JawaBenchWreckTools.cs), and WreckedMachines' kind='list' read RED as 'PawnKindDef list' (2026-12-13).
TOOL_ARG_WORDS = {('jawa/thing_set_sample', 'kind'): {'list', 'thingSetMaker', 'trader'}}
NOT_TOOL_CALLS = {'startswith', 'endswith', 'append', 'count', 'index', 'get', 'add', 'format', 'join', 'need', 'split',
                  'replace', 'print', 'str', 'repr', 'len', 'setdefault', 'remove', 'discard', 'extend', 'insert', 'pop'}


class CouldNotLook(Exception):
    pass


# ------------------------------------------------------------------ the def facts (committed, built from a def dump)
def build_facts(dump):
    """-> the facts the rules read, from a RimDefDump sqlite (measure/dumpdb.py). The dump holds every field of each def
    class, defaults included, so a field name absent from every def of a type is a field the type does not have."""
    import sqlite3
    con = sqlite3.connect('file:%s?mode=ro' % dump, uri=True)
    prov = dict(con.execute('select key, value from provenance'))
    fields, plants, terrain, races, kinds, stories = {}, {}, {}, {}, {}, {}
    for name, dtype, text in con.execute('select def_name, def_type, json from defs'):
        try:
            f = json.loads(text).get('fields') or {}
        except ValueError:
            continue
        fields.setdefault(dtype, set()).update(f)
        if dtype == 'ThingDef':
            p = f.get('plant')
            if isinstance(p, dict):
                plants[name] = dict(pollution=p.get('pollution'), fertilityMin=p.get('fertilityMin'))
            r = f.get('race')
            if isinstance(r, dict):
                races[name] = dict(intelligence=r.get('intelligence'), fleshType=r.get('fleshType'))
        elif dtype == 'TerrainDef':
            terrain[name] = f.get('fertility')
        elif dtype == 'PawnKindDef':
            kinds[name] = f.get('race')
        elif dtype == 'BackstoryDef':
            stories[name] = dict(workDisables=f.get('workDisables'), disabled=f.get('cachedDisabledWorkTypes') or [])
    return dict(schema=1, provenance=dict(dump=os.path.basename(dump), captured_utc=prov.get('captured_utc'),
                                          defs_total=prov.get('defs_total'), builder=PROGRAM + ' facts'),
                fields={t: sorted(v) for t, v in sorted(fields.items())}, plants=plants, terrain=terrain, races=races,
                kinds=kinds, backstories=stories)


def _merge_xml(elem, parent):
    """A child def over its ParentName: the child's elements win; <plant> and <race> merge one level down."""
    out = {c.tag: c for c in parent} if parent is not None else {}
    for c in elem:
        if c.tag in ('plant', 'race') and c.tag in out:
            merged = ET.Element(c.tag)
            seen = {x.tag: x for x in out[c.tag]}
            seen.update({x.tag: x for x in c})
            merged.extend(seen.values())
            out[c.tag] = merged
        else:
            out[c.tag] = c
    node = ET.Element(elem.tag, elem.attrib)
    node.extend(out.values())
    return node


def ours(root):
    """-> facts of our own source defs (src/<tier>/<Mod>/Defs/**.xml), ParentName resolved within our source: plants,
    terrain fertility, races and kinds. Our XML is read at each run, so a def changed since the dump reads as it is now."""
    named, defs = {}, []
    for tier in sorted(os.listdir(os.path.join(root, 'src'))):
        tdir = os.path.join(root, 'src', tier)
        if not os.path.isdir(tdir):
            continue
        for mod in sorted(os.listdir(tdir)):
            ddir = os.path.join(tdir, mod, 'Defs')
            for dp, dn, fn in os.walk(ddir):
                for f in fn:
                    if not f.lower().endswith('.xml'):
                        continue
                    try:
                        top = ET.parse(os.path.join(dp, f)).getroot()
                    except (ET.ParseError, OSError):
                        continue
                    for e in top:
                        if not isinstance(e.tag, str):
                            continue
                        if e.get('Name'):
                            named[(e.tag, e.get('Name'))] = e
                        if (e.findtext('defName') or '').strip():
                            defs.append(e)

    def resolved(e, depth=0):
        parent = named.get((e.tag, e.get('ParentName'))) if e.get('ParentName') else None
        if parent is None or depth > 20:
            return _merge_xml(e, None)
        return _merge_xml(e, resolved(parent, depth + 1))

    def num(text):
        try:
            return float(text)
        except (TypeError, ValueError):
            return None
    out = dict(plants={}, terrain={}, races={}, kinds={})
    for e in defs:
        name = e.findtext('defName').strip()
        r = resolved(e)
        if e.tag == 'ThingDef':
            p = r.find('plant')
            if p is not None:
                out['plants'][name] = dict(pollution=(p.findtext('pollution') or 'Any').strip(),
                                           fertilityMin=num(p.findtext('fertilityMin')) if p.find('fertilityMin') is not None else 0.7)
            race = r.find('race')
            if race is not None:
                out['races'][name] = dict(intelligence=(race.findtext('intelligence') or 'Animal').strip(),
                                          fleshType=(race.findtext('fleshType') or 'Normal').strip())
        elif e.tag == 'TerrainDef':
            out['terrain'][name] = num(r.findtext('fertility')) or 0.0
        elif e.tag == 'PawnKindDef':
            out['kinds'][name] = (r.findtext('race') or '').strip() or None
    return out


def load_facts(root):
    """-> the committed dump facts with our own source defs over them. CouldNotLook when the facts file is unreadable."""
    try:
        with gzip.open(os.path.join(root, FACTS), 'rt', encoding='utf-8') as fh:
            facts = json.load(fh)
    except (OSError, ValueError) as e:
        raise CouldNotLook('the def facts %s could not be read (%s); rebuild: python3 %s facts --dump <defs.sqlite>'
                           % (FACTS, e, PROGRAM))
    own = ours(root)
    for key in ('plants', 'terrain', 'races', 'kinds'):
        facts[key].update(own[key])
    return facts


# ------------------------------------------------------------------ the bridge tool catalogue (C# and the schema record)
_TOOL = re.compile(r'\[Tool\(\s*"([a-z_]+/[a-z0-9_]+)"')
_PARAM = re.compile(r'(?:\[[^\]]*\]\s*)*([A-Za-z_][\w<>\[\],.? ]*?)\s+([A-Za-z_]\w*)\s*(?:=\s*([^,]+))?$')
_RANGE = re.compile(r'if\s*\(\s*(\w+)\s*<\s*(-?\d+)\s*\|\|\s*\1\s*>\s*(-?\d+)\s*\)')


def _signature(text, at):
    """-> the parameter text of the method that follows a [Tool(...)] at `at`."""
    m = re.compile(r'public\s+(?:static\s+)?(?:async\s+)?[\w<>\[\],. ]+\s+\w+\s*\(').search(text, at)
    if not m:
        return '', len(text)
    depth, i = 1, m.end()
    while i < len(text) and depth:
        depth += {'(': 1, ')': -1}.get(text[i], 0)
        i += 1
    return text[m.end():i - 1], i


def _split_params(sig):
    out, depth, cur = [], 0, ''
    for ch in sig:
        if ch in '([<{':
            depth += 1
        elif ch in ')]>}':
            depth -= 1
        if ch == ',' and depth == 0:
            out.append(cur)
            cur = ''
        else:
            cur += ch
    return out + ([cur] if cur.strip() else [])


def tool_catalogue(root):
    """-> {tool: {'params': {name: type} or None (not known), 'ranges': {name: (lo, hi)}}} from the JawaBench C# and the
    committed schema record of the other bridge tools."""
    out = {}
    try:
        with open(os.path.join(root, TOOL_SCHEMAS), encoding='utf-8') as fh:
            for name, row in json.load(fh)['tools'].items():
                params = row.get('parameters') if isinstance(row, dict) else None
                out[name] = dict(params={p: None for p in params} if isinstance(params, list) else None, ranges={})
    except (OSError, ValueError, KeyError) as e:
        raise CouldNotLook('the tool schema record %s could not be read: %s' % (TOOL_SCHEMAS, e))
    top = os.path.join(root, TOOL_DIR)
    for f in sorted(os.listdir(top)):
        if not f.endswith('.cs'):
            continue
        with open(os.path.join(top, f), encoding='utf-8', errors='replace') as fh:
            text = fh.read()
        marks = list(_TOOL.finditer(text))
        # Every string literal blanked to spaces of its own length (a description holds commas, brackets and
        # parentheses), so positions stay those of the text.
        bare = re.sub(r'@"(?:[^"]|"")*"|"(?:[^"\\\n]|\\.)*"', lambda q: '"' + ' ' * (len(q.group(0)) - 2) + '"', text)
        for k, m in enumerate(marks):
            sig, end = _signature(bare, m.end())
            body = bare[end:marks[k + 1].start() if k + 1 < len(marks) else len(bare)]
            params = {}
            sig = re.sub(r'\[[^\]]*\]', '', sig)
            for p in _split_params(sig):
                p = p.strip()
                pm = _PARAM.match(p)
                if pm and pm.group(1).split('.')[-1] not in ('IRimBridgeContext', 'CancellationToken'):
                    params[pm.group(2)] = pm.group(1).strip()
            ranges = {r.group(1): (int(r.group(2)), int(r.group(3))) for r in _RANGE.finditer(body) if r.group(1) in params}
            out[m.group(1)] = dict(params=params, ranges=ranges)
    return out


# ------------------------------------------------------------------ the scene sources of a mod
def _rel(root, path):
    return os.path.relpath(os.path.abspath(path), root).replace(os.sep, '/')


def _named_files(command):
    """-> repo files (.py) that a test-table command names: its script and a --plan file, before any usage notes."""
    out = []
    for word in re.split(r'[\s,]+', str(command or '').split(' (', 1)[0]):
        word = word.strip('"\'').replace('\\', '/')
        if word.endswith('.py'):
            out.append(word)
    return out


def scene_sources(root, mod):
    """-> (sorted repo paths of the mod's scene sources, notes). CouldNotLook when neither a range nor a test table is
    readable."""
    import scene
    entries, notes = set(), []
    base = os.path.join(root, 'design', 'concepts', mod, 'version')
    try:
        with open(os.path.join(base, 'range.json'), encoding='utf-8') as fh:
            spec = json.load(fh)
        entries.update(s['module'] for s in spec.get('scenes', []) if s.get('module'))
        if isinstance(spec.get('preparation'), dict) and spec['preparation'].get('module'):
            entries.add(spec['preparation']['module'])
    except FileNotFoundError:
        spec = None
    except (OSError, ValueError) as e:
        raise CouldNotLook('range.json of %s could not be read: %s' % (mod, e))
    try:
        with open(os.path.join(base, 'test_table.json'), encoding='utf-8') as fh:
            table = json.load(fh)
        tests = table.get('tests') or {}
        rows = tests.values() if isinstance(tests, dict) else tests
        for row in rows:
            if str(row.get('stage')) == '6':
                entries.update(_named_files(row.get('command')))
    except FileNotFoundError:
        if spec is None:
            raise CouldNotLook('%s has neither a range.json nor a test_table.json: no scene to read' % mod)
    except (OSError, ValueError) as e:
        raise CouldNotLook('test_table.json of %s could not be read: %s' % (mod, e))
    files = set()
    for rel in sorted(entries):
        path = os.path.join(root, rel)
        if not os.path.isfile(path):
            raise CouldNotLook('named scene source is absent or unreadable: ' + rel)
        seen, _old, unreadable = scene.scene_imports(path, root)
        notes.extend('unreadable import: ' + u for u in unreadable)
        files.update(_rel(root, p) for p in seen)
    own = sorted(f for f in files if f.endswith('.py') and not f.startswith(LIBRARY_DIRS)
                 and not os.path.basename(f).startswith(('selftest_', 'test_')))
    return own, notes


# ------------------------------------------------------------------ constant reading
class Consts(object):
    """Module-level names bound once to a literal, and the loop variables of each function bound to literal values."""

    def __init__(self, tree):
        self.names = {}
        counts = {}
        for node in ast.walk(tree):
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                for t in (node.targets if isinstance(node, ast.Assign) else [node.target]):
                    if isinstance(t, ast.Name):
                        counts[t.id] = counts.get(t.id, 0) + 1
                    elif isinstance(t, ast.Subscript) and isinstance(t.value, ast.Name):    # x[k] = v grows x
                        counts[t.value.id] = counts.get(t.value.id, 0) + 2
            elif isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name):    # x += [...]
                counts[node.target.id] = counts.get(node.target.id, 0) + 2
            elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                  and isinstance(node.func.value, ast.Name)
                  and node.func.attr in ('append', 'extend', 'insert', 'update', 'add', 'setdefault')):
                # a list bound once to [] then appended is not the empty literal (sc_fire_start_mark's grass read [])
                counts[node.func.value.id] = counts.get(node.func.value.id, 0) + 2
        for node in ast.walk(tree):     # a name bound once in the whole file, at any depth (HOT_HERDS inside a scene)
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                name = node.targets[0].id
                if counts.get(name) == 1:
                    ok, value = self.value(node.value)
                    if ok:
                        self.names[name] = value

    def value(self, node, local=None):
        """-> (True, the value) when the node is a literal, a name bound to one, dict(...) of literals, or a tuple/list/
        dict of those; else (False, None)."""
        local = local or {}
        if isinstance(node, ast.Constant):
            return True, node.value
        if isinstance(node, ast.Name):
            if node.id in local:
                return True, local[node.id]
            if node.id in self.names:
                return True, self.names[node.id]
            return False, None
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            ok, v = self.value(node.operand, local)
            return (True, -v) if ok and isinstance(v, (int, float)) else (False, None)
        if isinstance(node, (ast.Tuple, ast.List)):
            vals = [self.value(e, local) for e in node.elts]
            if all(ok for ok, _ in vals):
                seq = [v for _, v in vals]
                return True, tuple(seq) if isinstance(node, ast.Tuple) else seq
            return False, None
        if isinstance(node, ast.Dict):
            if any(k is None for k in node.keys):
                return False, None
            ks = [self.value(k, local) for k in node.keys]
            vs = [self.value(v, local) for v in node.values]
            if all(ok for ok, _ in ks + vs):
                return True, {k: v for (_, k), (_, v) in zip(ks, vs)}
            return False, None
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'dict' and not node.args:
            vs = [(kw.arg, self.value(kw.value, local)) for kw in node.keywords]
            if all(k is not None and ok for k, (ok, _) in vs):
                return True, {k: v for k, (_, v) in vs}
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            a, b = self.value(node.left, local), self.value(node.right, local)
            if a[0] and b[0] and isinstance(a[1], str) and isinstance(b[1], str):
                return True, a[1] + b[1]
        return False, None

    def prefix(self, node):
        """-> the leading literal text of a string expression ('' when none): 'RM_Fuzz:' of f'RM_Fuzz:{rect}'."""
        ok, v = self.value(node)
        if ok and isinstance(v, str):
            return v
        if isinstance(node, ast.JoinedStr) and node.values and isinstance(node.values[0], ast.Constant):
            return str(node.values[0].value)
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Mod)):
            return self.prefix(node.left)
        return ''


def _func_name(call):
    f = call.func
    return f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else ''


def _enclosing(tree):
    """-> {id(node): the innermost function node (or the module) that holds it}."""
    owner = {}

    def walk(node, fn):
        for child in ast.iter_child_nodes(node):
            inner = child if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)) else fn
            owner[id(child)] = inner
            walk(child, inner)
    walk(tree, tree)
    return owner


def _loop_values(fn, consts):
    """-> {variable: [values]} of the for loops and comprehensions inside fn whose iterable is a literal or range()."""
    out = {}

    def bind(target, it):
        vals = None
        ok, v = consts.value(it)
        if ok and isinstance(v, (list, tuple)):
            vals = list(v)
        elif isinstance(it, ast.Call) and _func_name(it) == 'range':
            args = [consts.value(a) for a in it.args]
            if all(ok for ok, _ in args) and all(isinstance(x, int) for _, x in args) and args:
                # A range of more than 10000 values is not an alias offset; danger: expanding it whole holds the check.
                import itertools
                vals = list(itertools.islice(range(*[x for _, x in args]), 10000))
        if vals is None:
            return
        if isinstance(target, ast.Name):
            out.setdefault(target.id, []).extend(vals)
        elif isinstance(target, (ast.Tuple, ast.List)):
            for k, el in enumerate(target.elts):
                if isinstance(el, ast.Name):
                    out.setdefault(el.id, []).extend(v[k] for v in vals if isinstance(v, (tuple, list)) and len(v) > k)
    for node in ast.walk(fn):
        if isinstance(node, (ast.For, ast.AsyncFor)):
            bind(node.target, node.iter)
        elif isinstance(node, ast.comprehension):
            bind(node.target, node.iter)
    return out


def _alias_parts(node):
    """-> the parts of an alias expression: the literal parts and the computed parts of an f-string or a + chain."""
    if isinstance(node, ast.JoinedStr):
        return [p.value if isinstance(p, ast.FormattedValue) else p for p in node.values]
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _alias_parts(node.left) + _alias_parts(node.right)
    return [node]


_SAFE_CALLS = {'str': str, 'abs': abs, 'int': int}


def _possible(expr, loops, limit=4096):
    """-> the values `expr` takes over every combination of the literal values of its loop variables, or None when a
    name in it has no literal values or the expression is not plain arithmetic, str(), abs() or int()."""
    import itertools
    names = sorted({n.id for n in ast.walk(expr) if isinstance(n, ast.Name) and n.id not in _SAFE_CALLS})
    if not names or any(not loops.get(n) for n in names):
        return None
    allowed = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Name, ast.Constant, ast.Load, ast.Add, ast.Sub, ast.Mult,
               ast.FloorDiv, ast.Mod, ast.USub, ast.UAdd, ast.Call)
    tree = ast.Expression(expr)
    for n in ast.walk(tree):
        if not isinstance(n, allowed) or (isinstance(n, ast.Call) and not (isinstance(n.func, ast.Name) and n.func.id in _SAFE_CALLS)):
            return None
    code = compile(ast.fix_missing_locations(tree), '<alias>', 'eval')
    out = []
    for combo in itertools.islice(itertools.product(*[sorted(set(loops[n]), key=repr) for n in names]), limit):
        try:
            out.append(eval(code, {'__builtins__': {}}, dict(_SAFE_CALLS, **dict(zip(names, combo)))))  # noqa: S307 - only the node kinds above
        except Exception:      # noqa: BLE001 - a value that cannot be computed is not known
            return None
    return out


# ------------------------------------------------------------------ the reading of one source file
class Source(object):
    """The calls of one scene source that the rules read."""

    def __init__(self, root, rel):
        self.rel = rel
        with open(os.path.join(root, rel), encoding='utf-8') as fh:
            self.text = fh.read()
        self.tree = ast.parse(self.text, rel)
        self.consts = Consts(self.tree)
        self.owner = _enclosing(self.tree)
        self.docs = {id(n.body[0].value) for n in ast.walk(self.tree)
                     if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body
                     and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
        self.tool_calls = []    # (node, tool, {arg: node}, function)
        self.stage_calls = []   # (node, {cast/things/terrain: node}, function)
        self.fix_calls = set()  # the functions that call the fixed cast
        for node in ast.walk(self.tree):
            if not isinstance(node, ast.Call):
                continue
            name = _func_name(node)
            fn = self.owner.get(id(node), self.tree)
            if name == 'fix' or name.endswith('fixed_cast') or name == 'fix_cast':
                self.fix_calls.add(fn)
            if name == 'stage' and any(kw.arg in ('cast', 'things', 'terrain') for kw in node.keywords):
                self.stage_calls.append((node, {kw.arg: kw.value for kw in node.keywords if kw.arg}, fn))
                continue
            if name in NOT_TOOL_CALLS:
                continue
            tool, args = None, {}
            for k, a in enumerate(node.args):
                ok, v = self.consts.value(a)
                if ok and isinstance(v, str) and TOOL_NAME.match(v):
                    tool = v
                    rest = node.args[k + 1:]
                    if rest and isinstance(rest[0], (ast.Dict, ast.Call)):
                        ok2, d = self.consts.value(rest[0])
                        if isinstance(rest[0], ast.Dict):
                            args.update({kk.value: vv for kk, vv in zip(rest[0].keys, rest[0].values)
                                         if isinstance(kk, ast.Constant) and isinstance(kk.value, str)})
                        elif _func_name(rest[0]) == 'dict':
                            args.update({kw.arg: kw.value for kw in rest[0].keywords if kw.arg})
                    break
            for kw in node.keywords:
                if kw.arg is None and isinstance(kw.value, ast.Dict):     # **{'def': 'Gun_Revolver'}
                    args.update({k.value: v for k, v in zip(kw.value.keys, kw.value.values)
                                 if isinstance(k, ast.Constant) and isinstance(k.value, str)})
                elif kw.arg == 'tool':
                    ok, v = self.consts.value(kw.value)
                    if ok and isinstance(v, str) and TOOL_NAME.match(v):
                        tool = v
                elif kw.arg:
                    args[kw.arg] = kw.value
            if tool:
                if tool == 'jawa/set_pawn_backstory':
                    self.fix_calls.add(fn)
                self.tool_calls.append((node, tool, args, fn))

    def waiver(self, line):
        """-> the why of a `# stage-check-ok: <why>` comment on the line or the line above it, or None. A waiver says
        why the text is right as it stands (a negative control that asks for an absent def on purpose)."""
        lines = self.text.splitlines()
        for n in (line, line - 1):
            if 0 < n <= len(lines):
                m = re.search(r'#\s*stage-check-ok:\s*(\S.*)$', lines[n - 1])
                if m:
                    return m.group(1).strip()
        return None

    def tools_in(self, names):
        return [c for c in self.tool_calls if c[1] in names]


# ------------------------------------------------------------------ the rules
class Check(object):
    def __init__(self, root, facts, catalogue, defs=None, waivers=()):
        self.root, self.facts, self.cat = root, facts, catalogue
        self.waivers = list(waivers)     # the mod's stage_check_waivers.json: a waiver beside a source it must not touch
        if defs is None:
            import game_defs
            defs = game_defs.GameDefs(index=os.path.join(root, DEF_INDEX), src=os.path.join(root, 'src'))
        self.defs = defs
        self.faults, self.notes = [], []
        self._answers = {}

    def fault(self, rule, src, node, why, fix):
        line = getattr(node, 'lineno', 0)
        waiver = src.waiver(line) or next((w['why'] for w in self.waivers if w['file'] == src.rel and w['rule'] == rule
                                           and w['match'] in why), None)
        if waiver:
            self.notes.append('%s:%s %s waived (%s): %s' % (src.rel, line, rule, waiver, why))
            return
        self.faults.append(dict(rule=rule, file=src.rel, line=line, why=why, fix=fix))

    def answer(self, dtype, name):
        key = (dtype, name)
        if key not in self._answers:
            a = self.defs.ask(dtype, name, reuse_source=True)     # one run is one operation: our source is read once
            self._answers[key] = (a.verdict, a.why)
        return self._answers[key]

    def def_in_game(self, src, node, dtype, name, where):
        if not isinstance(name, str) or not name or name in ('none', 'None') or not re.match(r'^[A-Za-z_][\w]*$', name):
            return
        verdict, why = self.answer(dtype, name)
        if verdict in ('CUT', 'ABSENT', 'RETIRED'):
            self.fault('def_in_game', src, node, '%s reads %s %s, which the game does not have (%s: %s)' % (
                where, dtype, name, verdict, why), 'name a def that game_defs.py reads IN_GAME on the full list')
        elif verdict == 'IN_GAME' and dtype == 'PawnKindDef' and self.facts['kinds'].get(name):
            # A kind lives by its race: Cherry Picker cuts ThingDef Cat while PawnKindDef Cat stays (LeaningScrub visit 1).
            race = self.facts['kinds'][name]
            rv, rwhy = self.answer('ThingDef', race)
            if rv in ('CUT', 'ABSENT'):
                self.fault('def_in_game', src, node, '%s reads PawnKindDef %s, whose race ThingDef %s the game does not '
                           'have (%s: %s)' % (where, name, race, rv, rwhy), 'name a kind whose race is IN_GAME')
        elif verdict == 'UNMEASURED':
            self.notes.append('%s:%s %s %s UNMEASURED: %s' % (src.rel, getattr(node, 'lineno', 0), dtype, name, why))

    # def_in_game, def_cut_literal
    def defs_rule(self, src):
        for node, tool, args, fn in src.tool_calls:
            for arg, value in args.items():
                dtype = DEF_ARGS.get(arg)
                ok, v = src.consts.value(value)
                if dtype and ok and isinstance(v, str):
                    if dtype == 'WeatherDef' and v in WEATHER_WORDS or v in TOOL_ARG_WORDS.get((tool, arg), ()):
                        continue
                    self.def_in_game(src, value, dtype, v, '%s %s=' % (tool, arg))
            if tool in OPS_DEFS and 'ops' in args:
                for name in [n for n in self.ops_defs(src, args['ops']) if n not in OPS_WORDS.get(tool, ())]:
                    if name.lower() not in ('none', 'wall') or tool == 'jawa/build_batch':
                        self.def_in_game(src, args['ops'], OPS_DEFS[tool] if name.lower() != 'none' else 'TerrainDef',
                                         name, '%s ops' % tool)
            if tool == 'jawa/get_defs' and 'defs' in args:
                ok, v = src.consts.value(args['defs'])
                if ok and isinstance(v, str):
                    for part in v.split(';'):
                        if '/' in part:
                            t, n = part.split('/', 1)
                            self.def_in_game(src, args['defs'], t, n, 'jawa/get_defs defs=')
        for node, kws, fn in src.stage_calls:
            for group, value in kws.items():
                if group not in ('cast', 'things', 'terrain'):
                    continue
                for key, entry in self._entries(src, fn, value):
                    pairs = ([(kw.arg, kw.value) for kw in entry.keywords if kw.arg]
                             if isinstance(entry, ast.Call) and _func_name(entry) == 'dict' else
                             [(k.value, v) for k, v in zip(entry.keys, entry.values) if isinstance(k, ast.Constant)]
                             if isinstance(entry, ast.Dict) else [])
                    for k, v in pairs:
                        if k in ('kind', 'thing', 'stuff', 'terrain'):
                            ok, val = src.consts.value(v)
                            if ok and isinstance(val, str):
                                self.def_in_game(src, v, DEF_ARGS[k], val, 'stage %s %s=' % (group, k))
        for node in ast.walk(src.tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in src.docs:
                self.cut_literal(src, node)

    def cut_literal(self, src, node):
        name = node.value
        if not re.match(r'^[A-Z][A-Za-z0-9_]{2,}$', name):
            return
        idx = self.defs.index()
        rows = idx[1].get(name) if idx else None
        types = sorted({r[0] for r in rows or ()} | {t for t, _m in self.defs.ours()[0].get(name, ())})
        if not types:
            return
        verdicts = [self.lives(t, name) for t in types if t in ('ThingDef', 'PawnKindDef', 'TerrainDef', 'JobDef',
                                                                    'HediffDef', 'WeatherDef', 'BackstoryDef')]
        if verdicts and all(v[0] in ('CUT', 'RETIRED') for v in verdicts):
            self.fault('def_cut_literal', src, node, 'the text %r names only defs the game does not have (%s)' % (
                name, '; '.join(v[1] for v in verdicts)), 'name a def that game_defs.py reads IN_GAME, or drop it')

    def lives(self, dtype, name):
        """-> (verdict, why) of a def after Cherry Picker; a PawnKindDef whose race ThingDef is cut reads CUT."""
        verdict, why = self.answer(dtype, name)
        race = self.facts['kinds'].get(name) if dtype == 'PawnKindDef' and verdict == 'IN_GAME' else None
        if race:
            rv, rwhy = self.answer('ThingDef', race)
            if rv == 'CUT':
                return 'CUT', 'PawnKindDef %s stays, but its race %s is cut: %s' % (name, race, rwhy)
        return verdict, why

    def ops_defs(self, src, node):
        ok, v = src.consts.value(node)
        text = v if ok and isinstance(v, str) else src.consts.prefix(node)
        out = []
        for part in text.split(';'):
            if ':' in part:
                out.append(part.split(':', 1)[0].strip())
        return [n for n in out if re.match(r'^[A-Za-z_]\w*$', n)]

    def ops_known(self, src, node):
        """-> False when the ops text's defs are not all literal (a name formatted in at run time)."""
        ok, v = src.consts.value(node)
        text = v if ok and isinstance(v, str) else src.consts.prefix(node)
        parts = [p.split(':', 1)[0].strip() for p in text.split(';') if ':' in p]
        return bool(parts) and all(re.match(r'^[A-Za-z_]\w*$', p) for p in parts)

    # tool_unknown, tool_arg_unknown, tool_arg_range, def_field_unknown
    def tools_rule(self, src):
        for node, tool, args, fn in src.tool_calls:
            row = self.cat.get(tool)
            if row is None:
                self.fault('tool_unknown', src, node, 'no bridge tool %s in the C# or the schema record' % tool,
                           "find the tool: python3 src/RimMandrake/Utils/scene.py tools '<words>'")
                continue
            params = row['params']
            if params is not None:
                odd = sorted(a for a in args if not a.startswith('_') and a not in params)
                if odd:
                    self.fault('tool_arg_unknown', src, node, '%s does not take %s (it takes %s)' % (
                        tool, ', '.join(odd), ', '.join(sorted(params)) or 'nothing'), 'pass only the arguments the tool reads')
            for arg, (lo, hi) in row['ranges'].items():
                if arg in args:
                    ok, v = src.consts.value(args[arg])
                    if ok and isinstance(v, (int, float)) and not isinstance(v, bool) and not lo <= v <= hi:
                        self.fault('tool_arg_range', src, args[arg], '%s %s=%s is outside the %d..%d its C# accepts' % (
                            tool, arg, v, lo, hi), 'pass a value inside %d..%d' % (lo, hi))
            if tool == 'jawa/get_defs' and 'fields' in args:
                ok, v = src.consts.value(args['fields'])
                if not (ok and isinstance(v, str)):
                    continue
                types = set()
                okd, d = src.consts.value(args['defs']) if 'defs' in args else (False, None)
                if okd and isinstance(d, str):
                    types = {p.split('/', 1)[0] for p in d.split(';') if '/' in p}
                for field in [f.strip() for f in re.split(r'[,;]', v) if f.strip()]:
                    head = field.split('.', 1)[0]
                    if types:
                        missing = [t for t in sorted(types) if t in self.facts['fields'] and head not in self.facts['fields'][t]]
                    else:       # the defs are named at run time: a field that no def class has
                        missing = ['any def class'] if not any(head in f for f in self.facts['fields'].values()) else []
                    if missing:
                        self.fault('def_field_unknown', src, args['fields'], 'jawa/get_defs reads field %s, which %s '
                                   'does not have (the bridge answers "(no such field)")' % (head, '/'.join(missing)),
                                   'read a field of the def class (the def dump lists every field)')

    # stage_args
    def stage_rule(self, src):
        import scene_names
        for node, kws, fn in src.stage_calls:
            loops = _loop_values(fn, src.consts)
            for group, value in kws.items():
                if group not in ('cast', 'things', 'terrain'):
                    continue
                for key, entry in self._entries(src, fn, value):
                    self._alias(src, key, loops, group)
                    if isinstance(entry, ast.AST):
                        ok, d = src.consts.value(entry, {})
                        entry = d if ok else entry
                    if isinstance(entry, ast.Call) and _func_name(entry) == 'dict':
                        for kw in entry.keywords:
                            if kw.arg in ('at', 'rect') and isinstance(kw.value, ast.List):
                                self.fault('stage_args', src, kw.value, 'stage %s %s= is a list; the scene library takes '
                                           'cells and rects only as tuples' % (group, kw.arg), 'pass a tuple')
                    elif isinstance(entry, dict):
                        try:
                            stub = type('S', (), {'_aliases': {}})()
                            scene_names._plan_stage(stub, **{g: ({'a': entry} if g == group else None)
                                                            for g in ('cast', 'things', 'terrain')}, station=None)
                        except Exception as e:      # noqa: BLE001 - the library's own refusal is the finding
                            if 'CUT' not in str(e):
                                self.fault('stage_args', src, node, 'the scene library refuses stage %s: %s' % (group, e),
                                           'pass what `scene.py help stage` names')

    def _entries(self, src, fn, value):
        """-> [(alias node, entry node or value)] of a cast/things/terrain argument, following one local name."""
        if isinstance(value, ast.Name):
            for n in ast.walk(fn):
                if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == value.id for t in n.targets):
                    return self._entries(src, fn, n.value)
            return []
        if isinstance(value, ast.Dict):
            return [(k, v) for k, v in zip(value.keys, value.values) if k is not None]
        if isinstance(value, ast.DictComp):
            return [(value.key, value.value)]
        if isinstance(value, ast.Call) and _func_name(value) == 'dict':
            return [(ast.Constant(kw.arg), kw.value) for kw in value.keywords if kw.arg]
        return []

    def _alias(self, src, key, loops, group):
        ok, v = src.consts.value(key)
        if ok:
            if isinstance(v, str) and not ALIAS.match(v):
                self.fault('stage_args', src, key, 'stage %s alias %r is not letters, digits and _' % (group, v),
                           'name the alias with letters, digits and _ only')
            return
        # An alias built at run time (f'cage_{dx}', prefix+'cage_'+str(dx)): each literal part, and each computed part
        # evaluated over the literal values its loop variables take, must be letters, digits and _.
        for part in _alias_parts(key):
            if isinstance(part, ast.Constant):
                if not re.match(r'^[A-Za-z0-9_]*$', str(part.value)):
                    self.fault('stage_args', src, key, 'stage %s alias text %r holds a character that is not a letter, '
                               'digit or _' % (group, part.value), 'name the alias with letters, digits and _ only')
                continue
            values = _possible(part, loops)
            bad = sorted({str(x) for x in values or () if not re.match(r'^[A-Za-z0-9_]*$', str(x))})
            if bad:
                names = sorted({n.id for n in ast.walk(part) if isinstance(n, ast.Name)} & set(loops))
                self.fault('stage_args', src, key, 'stage %s alias is built from %s, which gives %s: not letters, digits '
                           'and _' % (group, ', '.join(names), ', '.join(repr(b) for b in bad[:4])),
                           'name the part by a non-negative number (an offset -1..1 as 0..2)')

    # plant_ground
    def ground_rule(self, src):
        sown, laid, polluted = [], [], bool(src.tools_in(POLLUTION_TOOLS))
        laid_unknown = False
        for node, tool, args, fn in src.tool_calls:
            if tool in SOW and 'ops' in args:
                sown += [(n, args['ops']) for n in self.ops_defs(src, args['ops']) if n in self.facts['plants']]
            if tool == 'jawa/ordered_job' and 'plantDef' in args:
                ok, v = src.consts.value(args['plantDef'])
                if ok and v in self.facts['plants']:
                    sown.append((v, args['plantDef']))
            if tool in TERRAIN_TOOLS and 'ops' in args:
                laid += [n for n in self.ops_defs(src, args['ops'])]
                if not self.ops_known(src, args['ops']):
                    laid_unknown = True
        for node, kws, fn in src.stage_calls:
            for group, value in kws.items():
                for key, entry in self._entries(src, fn, value):
                    ok, d = src.consts.value(entry) if isinstance(entry, ast.AST) else (True, entry)
                    pairs = d.items() if ok and isinstance(d, dict) else (
                        [(kw.arg, kw.value) for kw in entry.keywords] if isinstance(entry, ast.Call) else [])
                    for k, val in pairs:
                        okv, s = (True, val) if not isinstance(val, ast.AST) else src.consts.value(val)
                        if k == 'terrain' and group == 'terrain':
                            if okv:
                                laid.append(s)
                            else:
                                laid_unknown = True
                        if okv and k == 'thing' and s in self.facts['plants']:
                            sown.append((s, entry if isinstance(entry, ast.AST) else node))
        best = max([self.facts['terrain'].get(t) or 0.0 for t in laid] or [None], key=lambda x: -1 if x is None else x)
        seen = set()
        for plant, node in sown:
            if plant in seen:
                continue
            seen.add(plant)
            need = self.facts['plants'][plant]
            fmin = need.get('fertilityMin') or 0.0
            if need.get('pollution') == 'PollutedOnly' and not polluted:
                self.fault('plant_ground', src, node, '%s grows only on polluted ground, and this scene never pollutes the '
                           'ground it sows (jawa/set_pollution)' % plant, 'pollute the sown cells first')
            if need.get('pollution') == 'CleanOnly' and polluted:
                self.notes.append('%s:%s %s grows only on clean ground and this scene pollutes ground: keep the plots apart'
                                  % (src.rel, getattr(node, 'lineno', 0), plant))
            if fmin > 0 and (best is None or best < fmin) and laid_unknown:
                self.notes.append('%s:%s %s needs fertility %.2f; the ground this scene lays is named at run time, so the '
                                  'check cannot read it' % (src.rel, getattr(node, 'lineno', 0), plant, fmin))
            elif fmin > 0 and (best is None or best < fmin):
                self.fault('plant_ground', src, node, '%s needs fertility %.2f, and the ground this scene lays %s; a '
                           "generated map's natural ground (rock, sand) refuses it" % (
                               plant, fmin, 'reaches %.2f (%s)' % (best, ', '.join(sorted(set(map(str, laid)))))
                               if best is not None else 'is none'),
                           'lay ground of fertility >= %.2f (Soil 1.0) under every cell it sows' % fmin)

    # cast_random
    def cast_rule(self, src):
        for node, tool, args, fn in src.tool_calls:
            if tool != 'jawa/spawn_pawn':
                continue
            kind = args.get('kindDef') or args.get('kind')
            ok, v = src.consts.value(kind) if kind is not None else (False, None)
            kinds = [v] if ok else []
            if not ok and isinstance(kind, ast.Name):       # a loop over a literal tuple of kinds (HOT_HERDS)
                kinds = [k for k in _loop_values(fn, src.consts).get(kind.id, []) if isinstance(k, str)]
            races = [self.facts['kinds'].get(k) for k in kinds]
            known = bool(kinds) and all(races)
            human = any((self.facts['races'].get(r) or {}).get('intelligence') == 'Humanlike' for r in races) if known else None
            v = '/'.join(kinds) if kinds else v
            if human is False or fn in src.fix_calls:
                continue
            self.fault('cast_random', src, node, 'jawa/spawn_pawn spawns %s and the function never gives it the fixed '
                       'cast: a random backstory, trait or age can disable the work the scene orders' % (
                           'humanlike %s' % v if human else 'a pawn of a kind not known offline'),
                       'call scene_cast.fix(call, pawn) on each humanlike pawn it spawns')

    def fixed_cast_rule(self):
        import scene_cast
        for slot, name in scene_cast.KNOWN_GOOD.items():
            row = self.facts['backstories'].get(name)
            if row is None or row.get('workDisables') not in ('None', None) or row.get('disabled'):
                self.faults.append(dict(rule='cast_random', file='src/RimMandrake/Utils/scene_cast.py', line=0,
                                        why='the fixed %s backstory %s disables work (%s)' % (slot, name, row),
                                        fix='choose a backstory whose workDisables is None'))

    def run(self, sources):
        self.fixed_cast_rule()
        for rel in sources:
            try:
                src = Source(self.root, rel)
            except (OSError, SyntaxError, UnicodeError) as e:
                raise CouldNotLook('scene source %s could not be read: %s' % (rel, e))
            for rule in (self.defs_rule, self.tools_rule, self.stage_rule, self.ground_rule, self.cast_rule):
                rule(src)
        named = {(f['file'], f['line']) for f in self.faults if f['rule'] == 'def_in_game'}
        self.faults = [f for f in self.faults if not (f['rule'] == 'def_cut_literal' and (f['file'], f['line']) in named)]
        uniq = {}
        for f in self.faults:
            uniq.setdefault((f['rule'], f['file'], f['line'], f['why']), f)
        self.faults = sorted(uniq.values(), key=lambda f: (f['file'], f['line'], f['rule']))
        return self.faults


# ------------------------------------------------------------------ the record, its fingerprint and the gate's reading
WAIVERS = 'stage_check_waivers.json'


def load_waivers(root, mod):
    """-> the mod's waivers: [{file, rule, match, why}], each turning the faults of that rule in that file whose text
    holds `match` into notes. A waiver lives beside the mod instead of in a source when touching the source would
    reopen a completed check (a comment is a change to what the check reads). CouldNotLook when the file is malformed."""
    path = os.path.join(root, 'design', 'concepts', mod, 'version', WAIVERS)
    try:
        with open(path, encoding='utf-8') as fh:
            rows = json.load(fh)
    except FileNotFoundError:
        return []
    except (OSError, ValueError) as e:
        raise CouldNotLook('%s could not be read: %s' % (path, e))
    if not isinstance(rows, list) or any(not isinstance(w, dict) or set(w) != {'file', 'rule', 'match', 'why'}
                                         or any(not isinstance(w[k], str) or not w[k].strip() for k in w) for w in rows):
        raise CouldNotLook('%s: each waiver names its file, rule, match and why' % path)
    return rows


def record_path(root, mod):
    return os.path.join(root, 'design', 'concepts', mod, 'version', 'stage_check.json')


def _small_list_defs(root, mod):
    """-> our Defs/Patches XML of every local mod the mod's small list loads (the def answers read them)."""
    out = []
    for folder in sorted(set(_local_mod_dirs(root, mod))):
        for dp, dn, fn in os.walk(folder):
            rel = os.path.relpath(dp, folder).replace(os.sep, '/').split('/')
            if {'Defs', 'Patches'} & set(rel):
                out += [os.path.join(dp, f) for f in fn if f.lower().endswith('.xml')]
    return out


def _local_mod_dirs(root, mod):
    try:
        import range_live
        spec = {'scenes': []}
        try:
            with open(os.path.join(root, 'design', 'concepts', mod, 'version', 'range.json'), encoding='utf-8') as fh:
                spec = json.load(fh)
        except (OSError, ValueError):
            pass
        return [str(p) for p in range_live.local_mod_dirs(root, mod, spec)]
    except Exception:      # noqa: BLE001 - no small list: every mod of ours
        return [os.path.join(root, 'src', t, m) for t in ('RimMandrake', 'RimStarWars', 'RimUtinni')
                if os.path.isdir(os.path.join(root, 'src', t)) for m in os.listdir(os.path.join(root, 'src', t))]


def fingerprint(root, mod, sources):
    """-> sha256 over what the check reads: the scene sources, this program and its library inputs, the def facts, the
    def index, the Cherry Picker list, the tool C# and schema record, the mod's range/test table and the small-list XML."""
    paths = [os.path.join(root, s) for s in sources]
    paths += [os.path.join(root, p) for p in (PROGRAM, 'src/RimMandrake/Utils/scene_cast.py',
                                              'src/RimMandrake/Utils/scene_names.py', 'src/RimMandrake/Utils/game_defs.py',
                                              FACTS, DEF_INDEX, SHIP, TOOL_SCHEMAS)]
    paths += [os.path.join(root, TOOL_DIR, f) for f in os.listdir(os.path.join(root, TOOL_DIR)) if f.endswith('.cs')]
    base = os.path.join(root, 'design', 'concepts', mod, 'version')
    paths += [os.path.join(base, f) for f in ('range.json', 'test_table.json', 'small_list.json', WAIVERS)]
    paths += _small_list_defs(root, mod)
    h = hashlib.sha256()
    for p in sorted(set(paths)):
        h.update(_rel(root, p).encode())
        try:
            with open(p, 'rb') as fh:
                h.update(fh.read())
        except FileNotFoundError:
            h.update(b'(absent)')
    return h.hexdigest()


def run(root, mod, facts=None, catalogue=None, defs=None):
    """-> the record of one run: state GREEN, RED or COULD NOT LOOK, its faults, notes, sources and fingerprint."""
    started = time.time()
    try:
        sources, notes = scene_sources(root, mod)
        if not sources:
            raise CouldNotLook('%s names no scene source (no range scene module and no in-game check script)' % mod)
        facts = facts or load_facts(root)
        catalogue = catalogue or tool_catalogue(root)
        check = Check(root, facts, catalogue, defs, load_waivers(root, mod))
        faults = check.run(sources)
        state = RED if faults else GREEN
        out = dict(schema=1, mod=mod, state=state, faults=faults, notes=notes + check.notes, sources=sources,
                   fingerprint=fingerprint(root, mod, sources), facts=facts.get('provenance'))
    except CouldNotLook as e:
        out = dict(schema=1, mod=mod, state=CNL, why=str(e), faults=[], notes=[], sources=[])
    out.update(at=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), seconds=round(time.time() - started, 2),
               command='python3 %s run %s --write' % (PROGRAM, mod))
    return out


def cache_path(mod):
    """-> the file where a run that the gate starts keeps its record, outside the repo (one per mod, the newest)."""
    import rmpaths
    return (rmpaths.rm_win if os.name == 'nt' else rmpaths.rm_str)('scratch', 'stage_check', mod + '.json')


def _verdict(rec, sources, how):
    if rec.get('state') == CNL:
        return dict(state=CNL, why='the offline stage check could not look: %s' % rec.get('why'),
                    path='python3 %s run %s --write' % (PROGRAM, rec.get('mod')))
    if rec.get('state') == GREEN:
        return dict(state=GREEN, why='the offline stage check reads GREEN on the build of now (%d sources; %s)' % (
            len(sources), how), path='')
    faults = rec.get('faults') or []
    first = '; '.join('%s %s:%s %s' % (f['rule'], f['file'], f['line'], f['why']) for f in faults[:3])
    return dict(state=RED, why='the offline stage check reads RED (%s): %d fault(s): %s%s' % (
        how, len(faults), first, ' ...' if len(faults) > 3 else ''),
        path='python3 %s run %s --write, then repair each fault it lists' % (PROGRAM, rec.get('mod')))


def read(root, mod, run_now=True):
    """-> {state, why, path}: the check of the build of now. The written record when its fingerprint is the build of
    now; else the record that an earlier read kept outside the repo for this build; else, with run_now, the check runs
    here (it takes seconds) and its record is kept for the next read. Without run_now, a record of another build reads
    STALE and no record reads NOT RUN. GREEN only for the build of now."""
    path = 'python3 %s run %s --write, then repair each fault it lists' % (PROGRAM, mod)
    try:
        sources, _notes = scene_sources(root, mod)
        now = fingerprint(root, mod, sources)
    except CouldNotLook as e:
        return dict(state=CNL, why=str(e), path=path)
    rec, why_not = None, 'the offline stage check of %s was never run' % mod
    try:
        with open(record_path(root, mod), encoding='utf-8') as fh:
            rec = json.load(fh)
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as e:
        return dict(state=CNL, why='the offline stage check record could not be read: %s' % e, path=path)
    if rec is not None and rec.get('fingerprint') == now and sorted(rec.get('sources') or []) == sorted(sources):
        return _verdict(rec, sources, 'its written record')
    if rec is not None:
        why_not = 'the offline stage check ran on another build (a scene source, the def data or a tool changed since %s)' % rec.get('at')
    if not run_now:
        return dict(state=STALE if rec is not None else NOT_RUN, why=why_not, path=path)
    try:
        with open(cache_path(mod), encoding='utf-8') as fh:
            kept = json.load(fh)
        if kept.get('fingerprint') == now and sorted(kept.get('sources') or []) == sorted(sources):
            return _verdict(kept, sources, 'run by an earlier read on this build')
    except (OSError, ValueError, ImportError):
        pass
    fresh = run(root, mod)
    if fresh.get('state') != CNL and fresh.get('fingerprint') == now:
        try:
            os.makedirs(os.path.dirname(cache_path(mod)), exist_ok=True)
            tmp = cache_path(mod) + '.tmp.%d' % os.getpid()
            with open(tmp, 'w', encoding='utf-8') as fh:
                json.dump(fresh, fh)
            os.replace(tmp, cache_path(mod))
        except (OSError, ImportError):
            pass        # the next read runs the check again
    return _verdict(fresh, fresh.get('sources') or sources, 'run now: %s' % why_not)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='verb', required=True)
    r = sub.add_parser('run')
    r.add_argument('mod')
    r.add_argument('--write', action='store_true')
    r.add_argument('--root', default=REPO)
    g = sub.add_parser('read')
    g.add_argument('mod')
    g.add_argument('--no-run', action='store_true', help='read the written record only: STALE or NOT RUN, never a run')
    g.add_argument('--root', default=REPO)
    f = sub.add_parser('facts')
    f.add_argument('--dump', required=True)
    f.add_argument('--root', default=REPO)
    a = ap.parse_args(argv)
    if a.verb == 'facts':
        facts = build_facts(a.dump)
        out = os.path.join(a.root, FACTS)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with gzip.open(out, 'wt', encoding='utf-8') as fh:
            json.dump(facts, fh, sort_keys=True, separators=(',', ':'))
        print('wrote %s: %d def types, %d plants, %d terrains, %d races, %d kinds, %d backstories (dump captured %s)' % (
            FACTS, len(facts['fields']), len(facts['plants']), len(facts['terrain']), len(facts['races']),
            len(facts['kinds']), len(facts['backstories']), facts['provenance']['captured_utc']))
        return 0
    if a.verb == 'read':
        out = read(a.root, a.mod, run_now=not a.no_run)
        print('%s offline stage check %s: %s%s' % (out['state'], a.mod, out['why'],
                                                   ('\npath to pass: ' + out['path']) if out['path'] else ''))
        return {GREEN: 0, CNL: 2}.get(out['state'], 1)
    rec = run(a.root, a.mod)
    if a.write:
        with open(record_path(a.root, a.mod), 'w', encoding='utf-8') as fh:
            json.dump(rec, fh, indent=1, sort_keys=True)
            fh.write('\n')
    print('%s offline stage check %s: %d source(s), %d fault(s), %.1f s%s' % (
        rec['state'], a.mod, len(rec['sources']), len(rec['faults']), rec['seconds'],
        (': ' + rec['why']) if rec.get('why') else ''))
    for f in rec['faults']:
        print('  %-18s %s:%s  %s\n  %-18s   fix: %s' % (f['rule'], f['file'], f['line'], f['why'], '', f['fix']))
    return {GREEN: 0, RED: 1}.get(rec['state'], 2)


if __name__ == '__main__':
    sys.exit(main())
