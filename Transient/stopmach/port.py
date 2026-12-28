import re
b=open('/tmp/back.py').read()
def fn(k):
    m=re.search(r'(?m)^def %s\(.*?(?=^def |\Z)'%k,b,re.S); return m.group(0).split("\n# Each remaining promise")[0].rstrip()+'\n\n\n'
def cut(t,a,z):
    i=t.index(a); j=t.index(z,i+1); return t[:i]+t[j:]
def norm(t):
    t=re.sub(r',\s*resources=\[\{"resource": C\.LOOK, "win": "\w+",\s*"base": \d\}\]','',t)
    return t
R=[]
t=fn('t_stop_review_fixes')
t=cut(t,'    vf = os.path.join','    init_tmp = '); t=t.replace('recorded killed (its clone kept); a stopped run is\n    voided in the dispatch books too; `pipe init`','recorded killed (its clone kept); `pipe\n    init`'); R.append(t)
t=fn('t_crash')
t=t.replace("""'mod': 'Graffiti', "
             "'resources': [{'resource': C.LOOK, 'win': 'wc', 'base': 1}]}); os""","""'mod': 'Graffiti'}); os""")
t=t.replace('''    check(C.account("Graffiti", C.LOOK, "wc", 1)["held"] == 1, "a launcher that died after admit left its intent "
                                                                 "admitted and held")
''','').replace('''    a = C.account("Graffiti", C.LOOK, "wc", 1)
    check(gone == ["rm-probe-crash1"] and a["held"] == 0 and a["charged"] == 0, "reconcile abandons it: no run, no "
                                                                                 "charge", (gone, a))
''','''    check(gone == ["rm-probe-crash1"], "a launcher that died after admit: reconcile abandons its run", gone)
''').replace(''', 'resources': [{'resource': "
              "C.LOOK, 'win': 'wc2', 'base': 1}]}, runner''','''}, "
              "runner''').replace('''    a = C.account("Graffiti", C.LOOK, "wc2", 1)\n''','').replace('''    check(a["charged"] == 0 and a["held"] == 0, "and no charge (it never settled: released)", a)\n''','')
R.append(t)
t=fn('t_his_hold_refuses_launch'); t=t.replace('    nov = os.path.join(TMP, "novoids.jsonl")\n','').replace('C.import_live(DB, hold_file=hf, concepts=[], voids_file=nov)','OH_import(hf)')
t=t.replace('''    def write(said):''','''    def OH_import(path):
        with open(path, encoding="utf-8") as f:
            C.import_owner({h["mod"]: h for h in json.load(f)["holds"]}, p=DB)

    def write(said):'''); R.append(t)
t=fn('t_every_change_is_an_act')
t=t.replace(" `before` is the state the change replaced: the OFF\n    row a second off overwrote (its why and act), the account before a grant, the limit before a new limit."," `before` is the OFF row a second off\n    overwrote (its why and act).")
t=cut(t,'    g = C.grant(','    rows = [act('); t=t.replace('(o1, o2, on, g, l1, l2, s)','(o1, o2, on)').replace('acts")) == 7, "seven changes are seven acts"','acts")) == 3, "three changes are three acts"')
t=cut(t,'    check((b[3] or {})','    af = [')
t=t.replace('''    check(af[1].get("why") == "second off" and af[3] == {"grant": 2} and af[5] == {"limit": 7},
          "and their after is what they wrote", af)''','''    check(af[1].get("why") == "second off", "and their after is what they wrote", af)''')
i=t.index('    u = C.undo(l1["id"]'); t=t[:i]+'''    a1 = C.switch("mod:Pyrelands", True, "one")["act"]
    a2 = C.switch("mod:Pyrelands", True, "two")["act"]
    u = C.undo(a1["id"], "undo the first")
    check(not u["ok"] and a2["id"] in u["why"], "undo refuses an act with a later act in its way, naming it", u)


'''; R.append(t)
t=fn('t_before_is_read'); i=t.index('    l1 = C.set_limit'); t=t[:i]+'\n\n'; t=t.replace('ON; a lone OFF undoes to ON; a limit undoes by a compensating act','ON; a lone OFF undoes to ON').replace('not ON; a lone OFF undoes to ON; a limit undoes by a compensating act','not ON; a lone OFF undoes to ON'); R.append(t)
t=fn('t_same_command_twice'); t=cut(t,'    C.grant("Graffiti", C.LOOK, 1,','    a = C.admit('); i=t.index('    C.grant("Graffiti", C.LOOK, 0'); t=t[:i]+'''    C.void("run_twice", "void")
    C.void("run_twice", "void again")
    check(C._q("SELECT COUNT(*) n FROM voids WHERE run='run_twice'", one=True)["n"] == 1, "a void sent twice is one void")


'''
t=t.replace('A void, a settlement or a keyed command sent twice has the effect of once (the import\'s twice is\n    t_owner_import\'s): the keyed ones by their --idem key,','A void or a keyed command sent twice has the effect of once: the keyed ones by their --idem key,'); R.append(t)
t=fn('t_permit_never_ghosts'); i=t.index('    if not systemd_ok():'); t=t[:i].rstrip()+'\n\n\n'; R.append(t)
t=norm(fn('t_review_claims_eight'))
t=t.replace('real_sc, real_alarm = C._systemctl, C._fault_alarm','real_sc = C._systemctl')
t=t.replace(''' and C.account("Graffiti", C.LOOK, "w3", 1)["held"] == 0,''',',').replace('refused at start, its trial released','refused at start').replace(', fault=True)',')').replace(''' and C.account("Graffiti", C.LOOK, "w5", 2)["held"] == 1,''',',').replace('run with a released reservation is','run is').replace('a failed launch with a reservation can','a failed launch can')
t=cut(t,'    # 7. every fault-metered','    # 8. a unit skipped')
t=t.replace('''    nf = C._q("SELECT COUNT(*) n FROM faults WHERE run=?", (a["run"],), one=True)["n"]\n''','').replace(''' and C.account("Graffiti", C.LOOK, "w8", 1)["held"] == 0 and nf == 1,
          "claim 8: a unit skipped unreadable then ended reads refused, its trial released as one fault (twice ended: "
          "still one)", (code, st, nf))''',''',
          "claim 8: a unit skipped unreadable then ended reads refused", (code, st))'''); R.append(t)
t=norm(fn('t_review_claims_round_two')); t=t.replace(', fault=True)',')')
t=cut(t,'    fresh()\n    s = spec("rm-probe-r2c1b"','    # 2. the unit launched'); R.append(t)
out=''.join(R)
p='src/RimMandrake/rimflow/selftest_control.py'; s=open(p).read()
s=re.sub(r'"at_pacific": "2026-11-26 10:45:18 PM PST",\s*"design_ok": True','"at_pacific": "2026-11-26 10:45:18 PM PST"',s)
j=s.index("# Each remaining promise's name"); s=s[:j]+out+s[j:]
names=re.findall(r'(?m)^def (t_\w+)',out)
s=s.replace('for t in (t_race, ','for t in (t_race, '+', '.join(names[:5])+',\n              '+', '.join(names[5:])+',\n              ',1)
open(p,'w').write(s)
for x in ('C.LOOK','C.account','faults','grant(','resources'): print(x,out.count(x))
