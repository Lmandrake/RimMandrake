import re
F='design/RimMandrake/standing_rulings.md'
s=open(F,encoding='utf-8').read()
L=s.split('\n')
heads=[i for i,l in enumerate(L) if re.match(r'#{1,3} ',l)]+[len(L)]
secs=[]                       # [heading, body lines]
for a,b in zip(heads,heads[1:]): secs.append([L[a],L[a+1:b]])
def find(h,lev='## '):
    r=[i for i,(x,_) in enumerate(secs) if x.startswith(lev+h)]
    assert len(r)==1,(h,r); return r[0]
def drop(h,lev='## '):
    i=find(h,lev); j=i+1
    if lev=='## ':
        while j<len(secs) and secs[j][0].startswith('### '): j+=1
    del secs[i:j]
for h in ["The pipeline proposes a Fable Rescue","A cleansed design passes all three checks","The Conductor may assert that a passed check",
          "No mod runs forward on a broken pipeline","The nightly checks finished mods only","The pipeline's pause switch and its",
          "A fast add takes one small idea","One blind round per mod version","A fresh judge beside the live game","The opportunistic early look",
          "A stage is a report card","A small change can land after","The Conductor advances past gates","Resetting a test scene is harness",
          "Retest only after a code change"]:
    drop(h)
NONE="Enforcement: none, no program reads this section's requirements; the run that reads the rule applies them"
def body(h,text,lev='## ',head=None):
    i=find(h,lev)
    if head: secs[i][0]=lev+head
    secs[i][1]=['']+text.strip('\n').split('\n')+['']
def lines(h,lev='## '): return secs[find(h,lev)][1]
def cut(h,*pre,lev='## '):
    b=lines(h,lev)
    for p in pre:
        r=[i for i,l in enumerate(b) if l.strip().startswith(p)]
        assert len(r)==1,(h,p,r); i=r[0]; ind=len(b[i])-len(b[i].lstrip()); j=i+1
        while j<len(b) and b[j].strip() and len(b[j])-len(b[j].lstrip())>ind: j+=1
        del b[i:j]
def rep(h,a,b_,lev='## '):
    i=find(h,lev); t='\n'.join(secs[i][1]); assert a in t,(h,a[:60]); secs[i][1]=t.replace(a,b_).split('\n')

cut("North-star validation state","- The north-star `GREEN-MIN`")
C="Code is clean when its promises are tested"
cut(C,"- **Weekly examination of flagged","- **Standing quiet scan")
rep(C," (the weekly examination below decides only whether to unflag it)","")
rep(C," A fix that already has the sealed verdict of a `judge_beside.py` look needs no second read.","")
rep(C,"(never a ticket; picked up by the next Work Bundle touching that file)","(never a ticket)")
rep(C,", `src/RimMandrake/rimflow/fresh_reader.py`, and `src/RimMandrake/rimflow/quiet_scan.py`."," and `src/RimMandrake/rimflow/fresh_reader.py`.")
T="Touching code has a cost"
rep(T,"each worker in a run, the Conductor, and each program (the tick, the tip check, ops watch, Operations, the findings judge, sweeps)","each worker in a run, the Conductor, and each program (the tip check, ops watch, Operations, sweeps)")
rep(T,"A program (the tick, the tip check, ops watch, a sweep)","A program (the tip check, ops watch, a sweep)")
rep(T,": another pipeline takes it and makes a duplicate; nobody takes it and the filer waits; the pipeline that the ticket repairs is the one that must work it."," : a second worker takes it and makes a duplicate; nobody takes it and the filer waits.".replace(" :",":"))
rep(T," is a record, not a ticket: the lane launches nothing on it."," is a record, not a ticket.")
rep(T,"such a ticket has three dangers" if False else "Such a ticket has three dangers","Such a ticket has two dangers")
cut(T,"- A Work Bundle takes each open line","- When a line item fails after its report card","- Any run that edits a deciding test","- In the blind challenge, repairing")
rep(T,", `selftest_wrong_check_fixed_in_sitting.py`","")
rep(T,", validated beside the run by a fresh reader (prepared brief and rules; repeated mod repairs follow the report-card judge loop)",", validated by a fresh reader")
cut(T,"- **Which change gets a blind read")
i=find(T); b=secs[i][1]; k=[n for n,l in enumerate(b) if l.startswith("- Scope: every worker")][0]
b[k:k]=["- **Which change gets a blind read:** a known job on the direct line that changes code gets one fresh read, and one that changes only text, data, art or records gets none (`design/specs/2026-12-05-direct-line/boundary.md`). A non-code small change is checked on the spot (offline checks, a hash, a read or a single bridge call) and closed in one command: `rimflow close <ID> --sha <sha> --evidence \"<what ran and its result>\"`."]
G="There are several live games"
cut(G,"- `maturation_dispatch.pick_game`","- **A visit's model driver may hold")
rep(G,"any work: checks with no model via the Guardian test lane; an in-game visit's model driver, started on Guardian","any work; its runs start on Guardian")
rep(G,"Any tick line, brief, refusal, or status page claiming work needs a game while another game is free is a pipeline defect—fix it in the same run (§The pipeline fixes its own defects).","A program text that claims work needs a game while another game is free is a defect: fix it in the same run.")
rep(G,"tick routing, and status prose","and status prose")
P="A passing bar is an experience"
cut(P,"- `src/RimMandrake/rimflow/bar_rule.py` enforces")
rep(P,": captures and a fresh judge. While the run holds the game, the judge starts through `judge_beside.py`. After the run, the row spec of the in-game visit (one pass of the live tests over a mod version, in `design/concepts/<Mod>/version/in_game/visit_<N>/`) gives that judge's answer file a `judges` entry whose `replaces` names the UNDECIDED component.",": captures and a fresh judge.")
rep(P,"all Designer leaves (`src/RimMandrake/rimflow/roles/designer_write.md`), locked bars, and coverage judges","every passing bar and every judge of one")
rep(P,"`src/RimMandrake/rimflow/bar_rule.py` and `src/RimMandrake/rimflow/selftest_bar_rule_tuning_numbers.py`","`src/RimMandrake/Utils/selftest_two_readings.py`")
J="The judge refuses flaws"
body(J,"""- **Three reasons to refuse:** a judge may refuse only when (a) a stated promise is not kept, (b) nobody would notice if a promise broke (no test, or a test that cannot fail: the judge must describe the broken mod that would pass), or (c) the test or paperwork is itself wrong. Every refusal quotes the promise it rests on; anything else ("prove it more thoroughly", "test more cases", polish, tuning) is non-blocking advice.
- **Looks of a judge of pipeline code:** one full inspection, then one check of the repairs (only whether the listed problems were fixed, and a new problem only when a repair itself broke something); then the judge stops.
- **A refusal creates no new requirement:** a refusal binds only "close this hole". Numbers, day counts, bearings, and methods in a refusal are suggestions; a number binds only if the user stated it. Never alter a mod just to hit a test's number: raise that conflict to the user or Conductor (`delegation_policy.md` §2).
- **Only the user's promises must be proven:** a "must not read as" line that is neither the user's words nor the plain opposite of the promise is a tip for catching broken mods, never a separate requirement to test.
- A judge's refusal binds only when its brief's calibration status in `infrastructure/state/judge_calibration/` is `CALIBRATED` (§A refusal carries its path to pass).
- Scope: all mod and code-review judges.
- Checked by: `src/RimMandrake/rimflow/refusal_contract.py`.
- Root line: `CLAUDE.md` §Code is clean when its promises are tested.
""")
N="A judge says NO only for"
body(N,"""- **The rule:** a judge says NO (a refusal, a FAIL, a fault) only when (a) the bar's own stated experience is not there, or (b) the evidence shows a fault a player would notice and mind in play. Each NO names which ground it stands on: for (a) it quotes the bar's words that are not met, for (b) it says what the player sees.
- **A NO on neither ground is a NOTE:** a NO for a thing that no bar states and that no player would mind is recorded as a note and decides nothing.
- **Read the bar as a player reads it:** a word of colour or look in a bar names the experience ("green again" means the grass is back). A tint, dusting, shade, style or degree that the bar does not state is not a NO.
- **A judge's question asks for the experience:** whoever writes a judge's question asks what the bar states ("has grass grown back over most of the patch?"), never a colour, shade or style that the bar does not state.
- Measured on judge verdicts of 2026-12-07 to 2026-12-14: `design/RimMandrake/judge_pedantry_scan_2026-12-14.md`.
- Scope: every judge that refuses a mod's bar or check.

Enforcement: none, whether a player would mind is the judge's judgement.
""")
B="The test is built with the item"
i=find(B); j=i+1
while secs[j][0].startswith('### '): j+=1
secs[i+1:j]=[]
body(B,"""- The run that builds an item writes the item's offline test and states the PASS and FAIL readings of its bar before any live run.
- Build first, then run the offline tests, then run the live scenes. Make scenes dense: stage many bars together, and leave out a scene whose bars are already covered.
- Class and record every non-pass (`MOD`, `HARNESS`, `SITE`). Fix them as one batch after the pass; the next pass runs only the scenes whose inputs changed (§After a change, only the checks that the change touches run again).
- Record any live test that could not run as `UNRUN` with its exact command and who held each game.
- Enforcement: none, no program reads this section's requirements; the run that builds the item applies them.
""")
O="Each design answers"
rep(O,"; the cleanse pass carries models (`src/RimMandrake/rimflow/roles/designer_cleanse.md` §The models)","")
V="Live tests have three kinds"
rep(V,"The TO HIS EYE grant does not hold Stage 6, and does not pass the bar or version. His answer and pictures remain references for the next version. Command and evidence contract: `design/specs/2026-12-10-to-his-eye/boundary.md`.","The TO HIS EYE grant does not pass the bar or version. His answer and pictures remain references for the next version.",'### ') if False else None
i=find("2. A run ends in one of eight",'### '); t='\n'.join(secs[i][1])
t=t.replace("The TO HIS EYE grant does not hold Stage 6, and does not pass the bar or version.","The TO HIS EYE grant does not pass the bar or version.").replace(" Command and evidence contract: `design/specs/2026-12-10-to-his-eye/boundary.md`.","")
secs[i][1]=t.split('\n')
rep("3. The kind says how"," (`src/RimMandrake/rimflow/roles/designer_scene_contract.md`; `design/specs/2026-11-23-live-kinds-exit-reader/boundary.md`)","",'### ')
rep("4. Tags B and C","(or the Conductor, user, or a Fable rescue when missed)","(or the Conductor or user when missed)",'### ')
cut("8. Verdicts keep","- The first live pass runs every",lev='### ')
rep("8. Verdicts keep","all live acceptance scenes, Stage 6 exits, and intermittent hunts","all live acceptance scenes and intermittent hunts",'### ')
rep("8. Verdicts keep","`src/RimMandrake/rimflow/live_kinds.py`, `src/RimMandrake/rimflow/shortfall.py`, and `src/RimMandrake/rimflow/selftest_accept_x_of_y_mark.py`","`src/RimMandrake/rimflow/live_kinds.py`",'### ')
K="The cheapest test that decides"
rep(K,", no pipeline run stages a raid until the Bridge 2 scene library (`design/specs/2026-11-23-bridge-v2/`) can hold a raid still.",", no run stages a raid until the scene library (`src/RimMandrake/Utils/scene.py`) can hold a raid still.")
rep(K,"A raid-staging test declares `stages_raid` and `cheaper_why` in its test table, reads","A raid-staging test reads")
rep(K,", spends no trials/turns/looks/cycles, and does not pause its mod. The mod may go on to its walk brief, which names the open bar. The version",", and does not pause its mod. The version")
rep(K," (`src/RimMandrake/rimflow/scene_size.py`, `design/specs/2026-11-24-scene-size/boundary.md`)","")
rep(K,"all live scene designs, test tables, and Stage 6 runs","all live scene designs and test tables")
rep(K,"`src/RimMandrake/rimflow/scene_size.py`, `src/RimMandrake/rimflow/scene_size_tree_check.py`, and `src/RimMandrake/rimflow/raid_pause.py`","`src/RimMandrake/rimflow/raid_pause.py`")
Z="Season-long play"
rep(Z," (`design/specs/2026-11-13-maturation-pipeline.md` Stage 8)","")
rep(Z,"walk briefs, and Stage 8 preparations","and walk preparations")
rep(Z,"- Checked by: `src/RimMandrake/rimflow/scene_size.py`.","- Enforcement: none, no program reads a walk plan.")
M="Mod development runs on small lists"
rep(M,"; `./publish` refuses any test table that does (`src/RimMandrake/rimflow/scene_size.py`)","")
rep(M,"; Stage 6 exit reads that check and the walk savegame's list","")
rep(M," A visit already live when this rule took effect keeps its list.","")
rep(M,"`src/RimMandrake/Utils/small_list.py` and `src/RimMandrake/rimflow/scene_size.py`","`src/RimMandrake/Utils/small_list.py`")
W="One walk may cover several mods"
rep(W,"- Keep verdicts (`maturation.py joint-walk`) and build-match checks independent per mod: one mod's failure never fails or sends back another mod in the same walk. A fast add's station rides on its own mod.","- Keep verdicts independent per mod: one mod's failure never fails another mod in the same walk.")
rep(W,"no mod waits for another mod to reach `his_walk`; the pipeline offers a joint walk (`walk_stage.py joint-offer`) only when two or more mods stand at `his_walk` concurrently","no mod waits for another mod")
rep(W,"Stage 8 user walks","user walks")
rep(W,", `src/RimMandrake/Utils/small_list.py`, and `src/RimMandrake/rimflow/maturation.py`"," and `src/RimMandrake/Utils/small_list.py`")
D="Mod Design Versions use"
rep(D," The user's fast add (`design/specs/2026-11-28-fast-add-lane/boundary.md`) is the one exception by which a bar joins a locked current version.","")
cut(D,"- **New mod first version","- **Next-version scope review","- **Passed-version git tags")
rep(D,"in the Maturation Pipeline","")
i=find("A limit from before the Maturation"); 
S1="Stops that the work did not cause"
i=find(S1); j=i+1
while secs[j][0].startswith('### '): j+=1
secs[i:j]=[["## Stops that the work did not cause: system failures, pipeline defects and asks for the owner","""
- A run that died of a system cause (killed, timed out, no result, never started) or that the user or Conductor stopped spends no trial of its item. Keep "failed", "void", "zero", and "could not look" distinct in every record. `./pipe void <run> --why "..."` marks such a run by hand; never refuse to void a run because a record is append-only.
- A known defect in our own machinery (code, tools, records, tests, pages) is fixed by the one that finds it, test first, in the same run (§Touching code has a cost, Test 2). The Conductor starts one detached direct worker on it in the same turn. A workaround by hand without the permanent fix is not allowed.
- For the evidence that an ask for the user needs, read `design/RimMandrake/delegation_policy.md` §1 and §2.
- Scope: every run, program and helper.
- Enforced by: `src/RimMandrake/rimflow/control.py` (`./pipe void`), for the void.
- Root line: `CLAUDE.md` §Stops that the work did not cause.
""".split('\n')]]
R="A fault of form is repaired"
rep(R,"- **Program callers (the tick):** never resend refused input unchanged; apply the named repair or launch one small repair run (`repairing: <what>`). A fault of form never counts as a system fault, pauses a mod, voids a run, spends a trial, or waits for a hand. Form faults never make a run's verdict unknown (judge mods on the mod itself), and the fault loop counts substance only.","- **Program callers:** never resend refused input unchanged; apply the named repair. A fault of form never voids a run, spends a trial, or waits for a hand, and never makes a run's verdict unknown.")
rep(R,"gate, hook, tool, tick, brief, and pipeline agent","gate, hook, tool, brief and agent")
rep(R," and `src/RimMandrake/rimflow/selftest_report_cards.py`","")
X="A refusal carries its path to pass"
body(X,"""- **Structured refusal record (`refusal_contract.py check`):** every refusal carries its evidence, what the evidence shows, `would_pass`, `smallest_fix` (attainable and cost), and `criterion_verdict`. A malformed refusal does not count against the item or send it back.
- **Repairing wrong checks or criteria:** a judge repairs a wrong check or scene it finds, fairly, whether or not the evidence in hand then passes, and proves PASS and FAIL at relevant thresholds. No judge edits an owner bar (`## north star` or anything tagged `L4`, the level of the user's own review); changing an owner bar requires the user or Conductor (`delegation_policy.md` §2, naming `lost:` and `undo:` if looser).
- **Only a `CALIBRATED` brief's refusal binds (`infrastructure/state/judge_calibration/`, `design/specs/2026-12-07-keep-judge-authority/boundary.md`):** a brief keeps its last earned calibration status across nearby edits; only a `FAILED` calibration run removes it. An `UNTESTED` brief's refusal is stored and shown only.
- **Loop stops:** the third refusal of one clause triggers repair of the criterion; the fourth refused verdict on one item goes to the Conductor.
- Scope: all judges, refusal gates, and calibration records (`design/specs/2026-11-12-refusal-contract-for-judges-and-gates.md`).
- Enforced by: `src/RimMandrake/rimflow/refusal_contract.py` (the form of a refusal).
- Root line: `CLAUDE.md` §A fault of form is repaired where it is found.
""",'### ')
A="After a change, only the checks"
body(A,"""- **Applies everywhere:** `./publish`, offline tests, live scenes and manual live runs (`modcheck run <Mod> --item <ID>|--chains|--rows`, requiring `--full` for a full suite; never re-run a row merely because it shares a chain or precedes a needed row).
- A check runs again when a change touches anything it reads or exercises, or when the game build itself changes. A row from an earlier build stays valid while its inputs are untouched (`build_match.py`).
- **Declarations:** every check names the files and parts that it reads, never a whole folder, tree, suite or `"*"` unless genuinely whole-tree with `whole_why` (`design/specs/2026-12-04-tests-name-their-part/boundary.md`).
- **Named full pass only:** never tell the user all checks must rerun after a small change; list the touched checks.
- **`./publish` (`design/specs/2026-12-01-publish-door-delta/`, `design/specs/2026-12-01-door-form/`):** `./publish` selects only checks matching changed inputs (unknown reads stay in scope; pre-existing reds on origin alert without blocking unrelated landings; form faults repair or report in the same landing). There is no nightly run.
- **Accepted risk:** a change can affect an undeclared check; the user's walk and play guard that risk. Never add a full rerun to cover it.
- Scope: all offline, live and publish test runners.
- Enforced by: `src/RimMandrake/rimflow/tests_name_their_part.py` (the publish door) and `src/RimMandrake/rimflow/build_match.py`.
- Root line: `CLAUDE.md` §After a change, only the checks that the change touches run again.
""")
Q="Mods keep their own state"
i=find(Q); secs[i][0]="## Mods keep their own state; all other work goes in the one list"
rep(Q,"inside the mod's folder for the Maturation Pipeline","inside the mod's folder")
rep(Q," beside the unhomed-needs count (`src/RimMandrake/Utils/no_home.py`)","") if "beside the unhomed" in '\n'.join(lines(Q)) else None
rep(Q,", why pipeline recovery fell short,",", why the recovery fell short,")
i=find("The list's worker is a pipeline",'### '); secs[i][0]="### A set-down ticket waits until the Conductor starts it"
cut("A set-down ticket waits","- Never create a seat or role",lev='### ')
cut("Ideas that nobody has designed","- `MATURATION_NOW` displays",lev='### ')
rep("Ideas that nobody has designed","all owed work, mod state, Workshop Pipeline items, and Pre-Design Concepts","all owed work, mod state and Pre-Design Concepts",'### ')
Y="Spend in weighted tokens"
rep(Y,"(`DETACHED RUN ENDED`, `maturation_dispatch.py` status/pause/release/releases, status pages, `maturation_hands.py list`, Conductor chat)","(`DETACHED RUN ENDED`, status pages, Conductor chat)")
rep(Y,"stage ceilings, caps","caps")
rep(Y,"save staged looks (`*OWNER_LOOK*`, kept by in-game drivers), return the game to the tick, and re-stage from the save when the user returns. Stopping a live run to stage a look counts as a retriable kill (`maturation_dispatch.retriable`); lift an automatic end-stop with `maturation_dispatch.py clear`.","save staged looks (`*OWNER_LOOK*`), give the game back, and re-stage from the save when the user returns.")
rep(Y,"`src/RimMandrake/rimflow/role_launch.py` and `src/RimMandrake/rimflow/maturation_dispatch.py`","`src/RimMandrake/rimflow/role_launch.py`")
H="No launched agent is told its spend"
rep(H,"; `selftest_spend_blind_agents.py` sweeps the tree","")
rep(H,"`src/RimMandrake/rimflow/selftest_spend_blind_agents.py` and ","")
U="One control store and"
cut(U,"- **Consumables as reservations")
E_="A ban he states is a Temporary Stop"
i=find(E_); secs[i][0]="## A ban he states is a Temporary Stop"
rep(E_,"  writer of a control switch (`pipe stop` on a scope, `pipeline_control.py pause`) writes a Temporary Stop the same\n  way.","  writer of a control switch (`pipe stop` on a scope) writes a Temporary Stop the same way.")
rep(E_,"and the next Maturation tick\n  lifts it","and the next upkeep pass (`upkeep.py`, on the metronome)\n  lifts it")
t='\n'.join(lines(E_)); a=t.index("- **The count of mods at once**"); z=t.index("- **Stop orders on ended runs**"); secs[find(E_)][1]=(t[:a]+t[z:]).split('\n')
t='\n'.join(lines(E_)); a=t.index(" The user, 8:28 AM PST 2026-12-15, word for word:"); z=t.index('control parameter. Ok?"')+len('control parameter. Ok?"'); secs[find(E_)][1]=(t[:a]+t[z:]).split('\n')
rep(E_,"the age-out sweep in the tick","the age-out sweep in `upkeep.py`")
BP="A boundary page before pipeline code"
cut(BP,"- **Gemini unread-file scan")
rep(BP,"`src/RimMandrake/Utils/boundary_check.py`, `src/RimMandrake/Utils/selftest_boundary_check.py`, and `src/RimMandrake/rimflow/gemini_scan_census.py`","`src/RimMandrake/Utils/boundary_check.py` and `src/RimMandrake/Utils/selftest_boundary_check.py`")
HH="Owner hold"
cut(HH,"- **Effects of a hold")
rep(HH," A lifted mod still waits for a `READY` readiness list (§No mod runs forward on a broken pipeline).","")
rep(HH,"; faction work is open and Pyrelands is no longer the only biome mod that advances","; faction work is open")
rep(HH," (`design/specs/2026-12-01-stages-are-report-cards/boundary.md`, `a-design-pass-on-his-hold-leaves-a-text-run-alone`)","")
OLD="The pipelines before the Maturation Pipeline are retired"
i=find(OLD); secs[i][0]="## The old pipelines are retired"
rep(OLD if False else "The old pipelines are retired"," Route ops alarms to Operations, and run daily findings judgment and Friday memory sweeps on `rm-findings-judge.timer`."," Route ops alarms to Operations.")
rep("The old pipelines are retired","- The Maturation Pipeline is retired too, with its Designer passes: HanSolo runs build the mods (`CLAUDE.md` §The Maturation Pipeline is retired).","- The Maturation Pipeline, the Workshop Pipeline, the nightly test run and the Guardian test lane are retired, and their code is gone from main (`./old-pipeline` shows any part of it). HanSolo runs build the mods (`CLAUDE.md` §The Maturation Pipeline is retired).")
rep("The old pipelines are retired","`src/RimMandrake/rimflow/control.py` (`admit` refuses a start of the Maturation Pipeline), ","")
PV="Any provider can do any"
cut(PV,"- Leave a preference when its provider","- Lift the `provider` field of a left","- Keep the `provider` field in four cases","- The 24 hours guards against")
rep(PV,"`src/RimMandrake/rimflow/work_router.py`, `src/RimMandrake/rimflow/selftest_provider_order_leaves_out_provider.py` and component boundary pages","component boundary pages")
out='\n'.join(h+'\n'+'\n'.join(b) for h,b in secs)
out=re.sub(r'\n{3,}','\n\n',out).rstrip('\n')+'\n'
open(F,'w',encoding='utf-8').write(out)
