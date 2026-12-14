#!/usr/bin/env python3
"""Usage census of the Bridge at the scanned tip, read from the bare mirror (no checkout).
Usage: census.py <bare-git-dir> <rev> <contract-json> <out-dir>
Counts are literal string matches; see each column's meaning in REPORT.md."""
import sys, subprocess, tarfile, io, json, re, collections, csv, ast, hashlib, os
G, REV, CONTRACT, OUT = sys.argv[1:5]
P = 'src/RimMandrake/'
raw = subprocess.run(['git', '-C', G, 'archive', REV, 'src/RimMandrake', 'skills', 'infrastructure/stevedesktop', '.claude'],
                     capture_output=True, check=True).stdout
files = {}
for m in tarfile.open(fileobj=io.BytesIO(raw)):
    if m.isfile() and m.name.rsplit('.', 1)[-1] in ('py', 'cs', 'md', 'json', 'txt', 'sh', 'yaml', 'yml', 'xml', 'ps1'):
        if m.size > 3_000_000: continue
        files[m.name] = tarfile.open(fileobj=io.BytesIO(raw)).extractfile(m.name) if False else None
tf = tarfile.open(fileobj=io.BytesIO(raw))
for m in tf:
    if m.name in files:
        files[m.name] = tf.extractfile(m).read().decode('utf-8', 'replace')
print('files read', len(files))

def area(n):
    if n.startswith('skills/'): return 'skill:' + n.split('/')[1]
    if n.startswith('.claude/'): return 'dotclaude'
    if n.startswith('infrastructure/'): return 'infra'
    r = n[len(P):]
    b = r.rsplit('/', 1)[-1]
    ext = b.rsplit('.', 1)[-1]
    if r.startswith('bridgetools/JawaBench.BridgeTools/'): return 'companion_cs' if ext == 'cs' else 'companion_other'
    if r.startswith('bridgetools/') and 'SelfTest/' in r: return 'cs_selftest'
    if r.startswith('bridgetools/'):
        if b.startswith('prove_'): return 'bt_prove'
        if b.startswith('selftest_'): return 'bt_selftest'
        return 'bt_other_' + ext
    if ext == 'py':
        if b.startswith('selftest') or '/selftest' in r or b.startswith('test_'): return 'py_selftest_elsewhere'
        if b.startswith('prove_') or b.startswith('proof_'): return 'py_prove_elsewhere'
        if r.startswith('Utils/'): return 'py_utils'
        if r.startswith('rimflow/'): return 'py_rimflow'
        return 'py_mods'
    if ext == 'cs': return 'cs_mods'
    if ext == 'md': return 'md_src'
    if ext == 'json': return 'json_src'
    return 'other_' + ext

A = {n: area(n) for n in files}
size = collections.Counter(); nfiles = collections.Counter()
for n, t in files.items():
    size[A[n]] += t.count('\n'); nfiles[A[n]] += 1
with open(f'{OUT}/size_by_area.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['area', 'files', 'lines'])
    for a in sorted(size, key=size.get, reverse=True): w.writerow([a, nfiles[a], size[a]])

c = json.load(open(CONTRACT))
tools = c['tools']
never = set(c['checks']['never_called']['tools'])
# one pass: every "ns/name" token and every quoted bare identifier, per file
names = {}
for t in tools:
    ns, nm = t.split('/', 1); names.setdefault(nm, []).append(t)
full_re = re.compile(r'\b([a-z_]+/[a-z0-9_]+)\b')
bare_re = re.compile(r'''["'`]([a-z][a-z0-9_]{3,})["'`]''')
cols = ['bt_prove', 'bt_selftest', 'bt_other_py', 'py_utils', 'py_rimflow', 'py_mods', 'py_prove_elsewhere', 'py_selftest_elsewhere',
        'companion_cs', 'cs_selftest', 'cs_mods', 'skill:rimbridge', 'skill:rimbridge-companion', 'skill_other', 'md_src', 'json_src', 'infra', 'dotclaude', 'other']
full = {t: collections.Counter() for t in tools}
fullfiles = {t: collections.defaultdict(set) for t in tools}
bare = {t: collections.Counter() for t in tools}
for n, txt in files.items():
    a = A[n]
    if a.startswith('skill:') and a not in cols: a = 'skill_other'
    if a not in cols: a = 'other'
    for m in full_re.finditer(txt):
        t = m.group(1)
        if t in full: full[t][a] += 1; fullfiles[t][a].add(n)
    if n.endswith('.py'):
        for m in bare_re.finditer(txt):
            for t in names.get(m.group(1), ()): bare[t][a] += 1
deffile = {t: v['line'].rsplit(':', 1)[0] for t, v in tools.items()}
rows = []
for t in sorted(tools):
    f = full[t]; d = deffile[t]
    own = sum(1 for n in fullfiles[t]['companion_cs'] if n.endswith(d))
    py_live = sum(f[k] for k in ('bt_other_py', 'py_utils', 'py_rimflow', 'py_mods'))
    py_proof = f['bt_prove'] + f['py_prove_elsewhere']
    py_self = f['bt_selftest'] + f['py_selftest_elsewhere']
    cs_other = len([n for n in fullfiles[t]['companion_cs'] if not n.endswith(d)])
    doc = f['skill:rimbridge'] + f['skill:rimbridge-companion'] + f['skill_other'] + f['md_src'] + f['dotclaude']
    barepy = sum(bare[t].values())
    if py_live: cls = 'live'
    elif py_proof: cls = 'proof_only'
    elif py_self: cls = 'selftest_only'
    elif f['json_src'] or f['infra']: cls = 'data_only'
    elif barepy: cls = 'bare_name_only'
    elif doc: cls = 'doc_only'
    elif cs_other or f['cs_selftest'] or f['cs_mods']: cls = 'cs_mention_only'
    else: cls = 'none'
    rows.append(dict(tool=t, cls=cls, contract_never_called=int(t in never), py_live=py_live, py_proof=py_proof, py_selftest=py_self,
                     json=f['json_src'], infra=f['infra'], docs=doc, skill_rimbridge=f['skill:rimbridge'], skill_companion=f['skill:rimbridge-companion'],
                     cs_other_files=cs_other, cs_selftest=f['cs_selftest'], bare_py=barepy,
                     live_files=len(set().union(*[fullfiles[t][k] for k in ('bt_other_py', 'py_utils', 'py_rimflow', 'py_mods')])),
                     def_file=d.rsplit('/', 1)[-1], nparams=len(tools[t]['params']), desc_chars=len(tools[t]['description'] or '')))
with open(f'{OUT}/tool_usage.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print('tools', len(rows), collections.Counter(r['cls'] for r in rows))
print('by ns', collections.Counter(t.split('/')[0] for t in tools))
print('contract never_called by my class', collections.Counter(r['cls'] for r in rows if r['contract_never_called']))
# concentration of live calls
lv = sorted((r['py_live'] + r['py_proof'] for r in rows), reverse=True); tot = sum(lv)
acc = 0
for i, v in enumerate(lv, 1):
    acc += v
    if i in (10, 25, 50, 100, 150, 200, 300): print(f'top {i} tools carry {acc/tot:.0%} of {tot} literal live+proof mentions')
# tools called that are not in the contract (rimworld/* platform tools etc.)
ext = collections.Counter()
for n, txt in files.items():
    if n.endswith('.py'):
        for m in re.finditer(r'''["']((?:rimworld|rimbridge|jawa|deepfire|[a-z_]+)/[a-z0-9_]+)["']''', txt):
            if m.group(1) not in tools and m.group(1).split('/')[0] in ('rimworld', 'rimbridge'): ext[m.group(1)] += 1
print('platform (non-companion) tools named in python:', len(ext), sum(ext.values()), ext.most_common(25))
json.dump(ext.most_common(), open(f'{OUT}/platform_tools_called.json', 'w'), indent=0)

# duplicated python functions (same normalized body, >=6 lines) across bridge python
bodies = collections.defaultdict(list)
defnames = collections.defaultdict(set)
for n, txt in files.items():
    if not n.endswith('.py') or not (A[n].startswith('bt_') or A[n] in ('py_utils', 'py_rimflow', 'py_prove_elsewhere', 'py_selftest_elsewhere', 'py_mods')): continue
    try: tree = ast.parse(txt)
    except Exception: continue
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            ln = (node.end_lineno or node.lineno) - node.lineno + 1
            defnames[node.name].add(n)
            if ln >= 6:
                h = hashlib.sha1(ast.dump(ast.Module(body=node.body, type_ignores=[])).encode()).hexdigest()
                bodies[h].append((n, node.name, ln))
dups = [(len(v), v) for v in bodies.values() if len({x[0] for x in v}) >= 3]
dups.sort(key=lambda x: -x[0] * x[1][0][2])
with open(f'{OUT}/py_identical_functions.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['copies', 'lines_each', 'names', 'example_files'])
    for k, v in dups: w.writerow([k, v[0][2], '|'.join(sorted({x[1] for x in v})), '|'.join(sorted({x[0][len(P):] if x[0].startswith(P) else x[0] for x in v})[:6])])
print('identical py function groups (>=3 files):', len(dups), 'redundant lines:', sum((k - 1) * v[0][2] for k, v in dups))
for k, v in dups[:25]: print('  ', k, 'x', v[0][2], 'lines', sorted({x[1] for x in v})[:3])
bt = lambda n: A[n].startswith('bt_')
print('same-name defs in bridgetools/*.py (>=8 files):', sorted(((len([x for x in s if bt(x)]), k) for k, s in defnames.items() if len([x for x in s if bt(x)]) >= 8), reverse=True)[:40])
# C# companion: helper names defined in >=3 companion files
csdef = collections.defaultdict(set)
sig = re.compile(r'^\s*(?:private|internal|public)?\s*static\s+[\w<>\[\],\.\? ]+?\s+(\w+)\s*\(', re.M)
for n, txt in files.items():
    if A[n] == 'companion_cs':
        for m in sig.finditer(txt): csdef[m.group(1)].add(n.rsplit('/', 1)[-1])
rep = sorted(((len(s), k) for k, s in csdef.items() if len(s) >= 3), reverse=True)
print('C# static method names defined in >=3 companion files:', len(rep)); print(rep[:60])
json.dump({k: sorted(s) for k, s in csdef.items() if len(s) >= 3}, open(f'{OUT}/cs_same_name_statics.json', 'w'), indent=0)
# tools per companion file, lines per file
per = collections.Counter(deffile[t].rsplit('/', 1)[-1] for t in tools)
comp = sorted(((files[n].count('\n'), n.rsplit('/', 1)[-1]) for n in files if A[n] == 'companion_cs'), reverse=True)
with open(f'{OUT}/companion_files.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['file', 'lines', 'tools_defined'])
    for ln, n in comp: w.writerow([n, ln, per.get(n, 0)])
print('companion files', len(comp), 'with zero tools', sum(1 for ln, n in comp if not per.get(n)), 'lines in zero-tool files', sum(ln for ln, n in comp if not per.get(n)))
print(open(f'{OUT}/size_by_area.csv').read())
