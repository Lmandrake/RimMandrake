#!/usr/bin/env python3
"""Installed-art review: agent suggestions stay navigable; redo/hold never mean removing a machine stage.
Runs the generated builder page scripts with the template's real transitions over the existing DOM harness.
"""
import json,re,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import art_sheet as A
import sheet_js_harness as H
import selftest_sheet_hotkey_keydown as K


def main():
    items=[K.ROW1,K.ROW2];cfg={'sheetId':'installed_review_test','title':'test','schema':2,'reviewInstalled':True,'media':True,'options':A.pick_options(8),'posture':{'mode':'pick-one','explain':'Review installed art; notes request revisions.'}}
    html=A._fill_template(cfg,items,'<script>'+H.render_script()+'</script>','test')
    scripts='\n'.join(re.findall(r'<script>(.*?)</script>',html,re.S))
    stub=K._stub().replace('if (p === \'getElementById\') return id => (id in __islands)',"if (p === 'getElementById') return id => (id in __capture) ? __capture[id] : (id in __islands)")
    pre='const __CFG='+json.dumps(cfg)+';const __ITEMS='+json.dumps(items)+";const __capture={progress:{innerHTML:''},posturePanel:{innerHTML:''},fstate:{value:'',addEventListener(){}}};\n"+stub
    drive=r'''
(__listeners['window:DOMContentLoaded']||[]).concat(__listeners['document:DOMContentLoaded']||[]).forEach(f=>f());
DEC={RM_Pod:{decision:'A',prefill:'A',note:''},RM_Bush:{decision:'A',prefill:'A',note:''}};
shown=ITEMS.slice();const o={};o.seededDecided=isDecided('RM_Pod');
__capture.fstate.value='__undecided';o.undecidedPass=passes(ITEMS[0]);__capture.fstate.value='__decided';o.decidedPass=passes(ITEMS[0]);__capture.fstate.value='';
paintCounts();o.initialCounts=__capture.progress.innerHTML;o.initialPosture=__capture.posturePanel.innerHTML;
const frames=[];window.artRepaint=id=>frames.push(JSON.parse(JSON.stringify((DEC[id].slots||{})['R/Grown']||{})));
window.setDecision('RM_Pod','A',{toggle:true});o.confirmedDecided=isDecided('RM_Pod');
__capture.fstate.value='__decided';o.confirmedDecidedPass=passes(ITEMS[0]);
__capture.fstate.value='__undecided';o.confirmedUndecidedPass=passes(ITEMS[0]);__capture.fstate.value='';
window.setDecision('RM_Pod','A',{toggle:true});o.secondClickCleared=!DEC.RM_Pod.decision&&!isDecided('RM_Pod');
window.setDecision('RM_Pod','A',{toggle:true});
window.setDecision('RM_Pod','redo');o.redoFrame=frames.at(-1);o.redoCounts=__capture.progress.innerHTML;
window.setDecision('RM_Pod','A');window.setDecision('RM_Pod','hold');o.holdFrame=frames.at(-1);o.holdCounts=__capture.progress.innerHTML;o.hisDecided=isDecided('RM_Pod');
DEC.RM_Pod={decision:'A',prefill:'A',carriedRuledAt:'T'};window.setDecision('RM_Pod','A',{toggle:true});o.carriedCleared=!DEC.RM_Pod.decision;
DEC.RM_Pod={decision:'A',at:'T'};window.setDecision('RM_Pod','A',{toggle:true});o.historicalCleared=!DEC.RM_Pod.decision;
console.log(JSON.stringify(o));
'''
    r=subprocess.run([H.node(),'-e',pre+scripts+'\n'+drive],capture_output=True,text=True,timeout=60)
    if r.returncode:raise RuntimeError(r.stderr[-1800:])
    o=json.loads(r.stdout.splitlines()[-1]);print(json.dumps(o,indent=1))
    assert not o['seededDecided'] and o['undecidedPass'] and not o['decidedPass'],'untouched A suggestions must remain undecided in actual navigation/filter predicates'
    assert o['confirmedDecided'] and o['confirmedDecidedPass'] and not o['confirmedUndecidedPass'], (
        'explicitly confirming the prefilled A must move the row to decided navigation and filters'
    )
    assert o['carriedCleared'] and o['historicalCleared'],'carried and historical human choices retain toggle-to-clear behavior'
    assert o['secondClickCleared'],'a second click must still clear the already confirmed choice'
    assert 'stripped' not in o['initialCounts']+o['initialPosture']+o['redoCounts']+o['holdCounts'],'installed redraw/hold cannot be described as stripping a stage'
    assert o['redoFrame'].get('state')=='redraw','final repaint must observe the new redo slot state'
    assert o['holdFrame'].get('state')!='pick' and o['hisDecided'],'hold clears stale slot pick and remains a human decision'
    assert 'redraw' in o['redoCounts'] and 'hold' in o['holdCounts'],'counts distinguish redraw requests and holds'
    print('PASS: actual generated-page suggestion filters, human decision provenance, redo/hold counts and final repaint')
    return 0
if __name__=='__main__':sys.exit(main())
