#!/usr/bin/env python3
"""could_not_look_census_2026-12-13.py - sort every COULD NOT LOOK row of every in-game visit by the words of its cause
(page design/RimMandrake/could_not_look_census_2026-12-13.md). Read-only; run from the repo root.

  python3 design/RimMandrake/could_not_look_census_2026-12-13.py              the table by cause
  python3 design/RimMandrake/could_not_look_census_2026-12-13.py CAUSE [N]    and N rows of CAUSE
  python3 design/RimMandrake/could_not_look_census_2026-12-13.py --lane       the lane's numbers, from its done records
    (/mnt/d/ClaudeWork/rimmandrake/testq/done): chain visit jobs and their game hours, reruns of one check on one build,
    and how many reruns had nothing the check reads changed (the visit feed's new hold)
A row fits the first rule its cause text matches; `other` is a row no rule matched."""
import json,glob,collections,re,sys,os,importlib.util
from datetime import datetime, timezone
LANE='--lane' in sys.argv
if LANE: sys.argv.remove('--lane')
rows=[]
for f in sorted(glob.glob('design/concepts/*/version/in_game/visit_*/rows.jsonl')):
    mod=f.split('/')[2]; v=f.split('/')[5]
    for l in open(f):
        if not l.strip(): continue
        r=json.loads(l)
        if r.get('outcome')!='COULD NOT LOOK': continue
        r['_mod']=mod; r['_visit']=v; rows.append(r)
CAUSE=('detail','reading','error','why','observed','note','spoiled_by','unrepaired')
def text(r): return ' | '.join(str(r.get(k)) for k in CAUSE if r.get(k) not in (None,'','None'))


def row_time(row):
    try:
        value = datetime.fromisoformat(str(row.get("at")).replace("Z", "+00:00"))
    except ValueError:
        return float("-inf")
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.timestamp()


RULES=[
 ('chain_job', r"chain job runs on modcheck's own mod list"),
 ('no_cause', r"^$"),
 ('look_unjudged', r"blind judge reads|no fresh judge|naive judge|judge contract|judge_beside|_shot UNMEASURED|look owed|not judged|FW_look_judged UNMEASURED|_looks UNMEASURED|sc_look_menu_icons UNMEASURED|sc_pole_south_of_tree UNMEASURED|SC_wall_lamp_shot"),
 ('proof_no_row', r"the proof wrote no row of this name|=MISSING"),
 ('bridge_tool_refused', r"jawa/\w+ refused|rimworld/screenshot_cell_rect|rimworld/screenshot|static_call refused|destroy_batch refu|set_work_priority refu"),
 ('staging_assert', r"_staging UNMEASURED|rows not all PASS"),
 ('gsn_setting_site', r'"setting": "keepWiresOnGravship"'),
 ('no_player_log', r"no Player\.log"),
 ('modal_stuck', r"modal_stuck"),
 ('type_not_found', r"Type not found"),
 ('site_unusable', r"UNMEASURED SITE|could not make a \w+ site|SITE NOT USABLE|site not read|could not hold the site quiet|not a fresh map|site is not"),
 ('no_tick_ran', r"safe_advance ran 0 of|no game tick ran"),
 ('screenshot_timeout', r"Timed out waiting for RimWorld to finish writing the screenshot"),
 ('pawn_lost', r"pawn not in list_pawns"),
 ('surprise_stop', r"surprise: safe_advance|safe_advance stopped|did not finish within 60000"),
 ('save_missing', r"did not load .*does not exist|Save '.*' does not exist"),
 ('proof_part_unmeasured', r"=UNMEASURED|UNMEASURED: \{|UNMEASURED: [A-Za-z_]+=PASS"),
 ('wsl_receipt', r"Wsl/Service|WSL service timeout"),
 ('directsun_unreadable', r"camera state unreadable|grid unreadable|unreadable"),
 ('harness_proof_reads_nothing', r"reads no game state|ProofEverySwitchOff"),
 ('no_game_free', r"no Archmagi game could take|could take it|attached, not counted"),
 ('check_gone', r"no longer exists|no chain .* exists|was replaced"),
 ('stopped_by_driver', r"stopped by this driver"),
 ('restart_damage', r"RESTART|did not run earlier in this run|upstream failed"),
]
def cls(r):
    t=text(r)
    for n,p in RULES:
        if re.search(p,t): return n
    return 'other'
c=collections.defaultdict(list)
for r in rows: c[cls(r)].append(r)
print(len(rows))
for k,v in sorted(c.items(),key=lambda x:-len(x[1])):
    mods=collections.Counter(r['_mod'] for r in v)
    print(len(v), k, dict(mods), 'last', max(v, key=row_time).get('at', '')[:16], 'lane' if all(r.get('by')=='testq/visit_rows.py' for r in v) else collections.Counter(r.get('by','')[:20] for r in v))
if len(sys.argv)>1:
    for r in c[sys.argv[1]][:int(sys.argv[2]) if len(sys.argv)>2 else 30]:
        print(' -',r['_mod'],r['_visit'],r['test'],r.get('at','')[:16],text(r)[:400].replace('\n',' '))

# --- per cause: how many of its checks have a later row that counts in the same visit (repaired since) ---
allrows=collections.defaultdict(list)
for f in sorted(glob.glob('design/concepts/*/version/in_game/visit_*/rows.jsonl')):
    mod=f.split('/')[2]; v=f.split('/')[5]
    for l in open(f):
        if l.strip():
            r=json.loads(l); allrows[(mod,v,r.get('test'))].append(r)
print('\ncause | rows | checks | checks later counted | checks whose newest row is this cause')
for k,v in sorted(c.items(),key=lambda x:-len(x[1])):
    keys={(r['_mod'],r['_visit'],r['test']) for r in v}
    later=0; newest=0
    for key in keys:
        mine=max(row_time(r) for r in v if (r['_mod'],r['_visit'],r['test'])==key)
        rs=allrows[key]
        if any(row_time(r)>mine and r.get('outcome') in('SUCCESS','UNRESOLVED','MOD FAILURE') for r in rs): later+=1
        last=max(rs,key=row_time)
        if last.get('outcome')=='COULD NOT LOOK' and cls(dict(last,_mod=key[0]))==k: newest+=1
    print(k,len(v),len(keys),later,newest)


def lane_numbers(done='/mnt/d/ClaudeWork/rimmandrake/testq/done'):
    jobs, n, secs, mods = {}, 0, 0.0, collections.Counter()
    for f in glob.glob(os.path.join(done, '*.json')):
        try:
            d = json.load(open(f))
        except (OSError, ValueError):
            continue
        j, r = d.get('job') or {}, d.get('result') or {}
        if j.get('id'):
            jobs[j['id']] = j
        if j.get('visit') is not None and (j.get('selector') or {}).get('chains'):
            n += 1
            mods[j.get('mod')] += 1
            secs += sum(v for v in (r.get('phase_s') or {}).values() if isinstance(v, (int, float)))
    print('done records %d; chain visit jobs %d, %.1f game hours, %s' % (len(jobs), n, secs / 3600, dict(mods)))
    lane = [r for r in rows if r.get('by') == 'testq/visit_rows.py' and 'chain job' not in str(r.get('detail'))]
    g = collections.defaultdict(list)
    for r in lane:
        g[(r['_mod'], r['_visit'], r['test'], r.get('mod_sha'))].append(r)
    print('lane COULD NOT LOOK rows, not chain jobs: %d; the same check again on the same mod_sha: %d' % (
        len(lane), sum(len(v) - 1 for v in g.values() if len(v) > 1)))
    sys.path.insert(0, 'src/RimMandrake/Utils/testq')
    spec = importlib.util.spec_from_file_location('rg', 'src/RimMandrake/Utils/testq/repeat_guard.py')
    RG = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(RG)
    allr = collections.defaultdict(list)
    for f in sorted(glob.glob('design/concepts/*/version/in_game/visit_*/rows.jsonl')):
        for l in open(f):
            if l.strip():
                r = json.loads(l)
                if r.get('by') == 'testq/visit_rows.py' and r.get('job') and 'chain job' not in str(r.get('detail')):
                    allr[(f.split('/')[2], f.split('/')[5], r.get('test'))].append(r)
    held = ran = unk = 0
    memo = {}
    for k, rs in allr.items():
        rs.sort(key=row_time)
        for a, b in zip(rs, rs[1:]):
            if a.get('outcome') != 'COULD NOT LOOK':
                continue
            ja, jb = jobs.get(a['job']), jobs.get(b['job'])
            if not ja or not jb:
                unk += 1
                continue
            key = (k[0], ja.get('source_sha'), jb.get('source_sha'))
            if key not in memo:
                out = RG.git('diff', '--name-only', key[1], key[2], '--', *(RG.relevant(k[0], None, '.') + list(RG.DONE_READS)))
                memo[key] = None if out is None else bool([x for x in out.split('\n') if x.strip() and not RG.inert(x)])
            if memo[key] is None:
                unk += 1
            elif memo[key]:
                ran += 1
            else:
                held += 1
    print('reruns after a lane COULD NOT LOOK: %d; nothing the check reads changed (held now) %d; a change between %d; '
          'could not look %d' % (held + ran + unk, held, ran, unk))


if LANE:
    lane_numbers()
