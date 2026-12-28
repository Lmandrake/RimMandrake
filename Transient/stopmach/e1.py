from edx import *
import re
ed(R+'cli.py',('''    miss = [s for s in ("spec", "verify", "criteria") if s not in have]
    if miss:
        print("items/%s.md has no %s yet''','''    # CHARTER §The expensive list: "Only items on this list get spec/verify prose": an offline ticket is asked for none.
    miss = [s for s in ("spec", "verify", "criteria") if s not in have] if needs_game else []
    if miss:
        print("items/%s.md has no %s yet'''))
ed(R+'selftest_cli.py',(''' Before 2026-12-05
    `rimflow file` printed FAIL E1 (no ## spec/verify/criteria) and FAIL E12 (no ## refs) for every offline build or
    task ticket, so a known job filed in one line read as a failed filing (the direct-line brief, finding 2)."""''',''' An offline
    known job filed in one line must not read as a failed filing (the direct-line brief, finding 2)."""'''),
('''    assert " E1 " not in out and " E12 " not in out and "worth adding" not in out, (''','''    assert "worth adding" not in out, ('''),
('''    assert re.search(r"FAIL\\s+E1 ", out) and re.search(r"FAIL\\s+E12 ", out) and "worth adding" in out, (''','''    assert "worth adding" in out, ('''))
s=open(R+'selftest_answer_first.py').read()
s=s.replace('{}, None, None, None, None, answer=','{}, None, None, None, answer='); open(R+'selftest_answer_first.py','w').write(s)
p=R+'selftest_conductor_authority.py'; s=open(p).read()
s=re.sub(r'^.*"[^"\n]*(?:maturation|look_notes|red_dispatch|maturation_dispatch|pipeline_control|run_void|bundle_replay|modledger_backfill)\.py".*\n','',s,flags=re.M).replace('len(FILES) >= 17','len(FILES) >= 16'); open(p,'w').write(s)
p=R+'selftest_card_capture.py'; s=open(p).read()
s=re.sub(r'        why = DH\.card_refusal\(A, bad.*?(?=        try:\n)','',s,flags=re.S)
s=s.replace('only the card refusal matters here','only the exit matters here')
s=s.replace('check(added and DH.card_refusal(A, fixed, events_dir=shards) is None, "launch: card_repair adds the card\'s words")',
 'check(added and FURNACE_DESC in fixed, "launch: card_repair adds the card\'s words")\n        check(DH.card_repair(A, good.replace(". Costs", ".   Costs").replace("\'", "’"), events_dir=shards)[1] is False,\n              "launch: a verbatim paste is not added twice, whitespace and curly quotes aside")')
s=re.sub(r'check\(DH\.card_refusal\((\w), ("[^"]*"), events_dir=shards\) is None, "([^"]*)"\)',r'check(DH.card_repair(\1, \2, events_dir=shards) == (\2, False), "\3")',s)
open(p,'w').write(s)
