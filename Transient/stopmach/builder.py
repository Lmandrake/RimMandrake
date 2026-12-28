import re
F='src/RimMandrake/rimflow/roles/builder.md'
s=open(F,encoding='utf-8').read()
def r(a,b,n=1):
    global s
    assert s.count(a)>=1,a[:90]; s=s.replace(a,b)
def dl(pre):      # delete a whole line (bullet) by its start
    global s
    m=re.findall(r'(?m)^'+re.escape(pre)+r'.*\n',s); assert len(m)==1,(pre,len(m)); s=s.replace(m[0],'')
def sect(h,new):
    global s
    m=re.search(r'(?ms)^'+re.escape(h)+r'\n.*?(?=^## |\Z)',s); assert m,h; s=s[:m.start()]+new+s[m.end():]
r('dense live plan, then the live pass.**','dense set of live scenes, then the live pass.**')
r("| setting | Work Bundle | Rescue | Sitting |\n|---|---|---|---|\n","| setting | Rescue | Sitting |\n|---|---|---|\n")
r("| scope | all ready tickets of one system | one stuck mod, whole: its open tickets for its current version, and each failure of its latest in-game visit |","| scope | one stuck mod, whole: its open tickets for its current version, and each failure of its latest live pass |")
r("| model | Opus | Fable","| model | Fable")
r("| launcher | `work_bundle.py` (env `RM_WORK_BUNDLE`) | the Conductor, with `detached_helper.py launch`; `maturation_rescue.py` only proposes |","| launcher | the Conductor, with `detached_helper.py launch` |")
r("| your state | the bundle's state file | the","| your state | the")
r('| you start at | "The work", step 1 | "When','| you start at | "When')
r("| you end with | each member's outcome | the rescue sheet, a green certificate, the port's live pass |","| you end with | the rescue sheet, green offline tests, the port's live pass |")
r('A Work Bundle goes stuck when its fix does not come after a real attempt. Then the Work Bundle takes "When you are stuck" too.\n','\nA run with no setting in its brief starts at "The work". It is stuck when its fix does not come after a real attempt; then it takes "When you are stuck" too.\n')
r("`CLAUDE.md` §Touching code has a cost and §After a change, only the checks that the change touches run again;\n  `design/RimMandrake/maturation_context.md` §A live test declares its kind.","`CLAUDE.md` §Touching code has a cost and §After a change, only the checks that the change touches run again;\n  `design/RimMandrake/standing_rulings.md` §Live tests have three kinds.")
dl("- A run that edits a deciding test of a mod records its red run")
r("**The live plan, then one live pass.**","**The live scenes, then one live pass.**")
s=re.sub(r'(?m)^<!-- (offline-model|fresh-judge).*?-->\n','',s)
dl("- Edit the offline-model block, never a copy.")
sect("## The census beside the build","")
sect("## The live plan","""## The live scenes

- Before any live test of a mod version, design the live scenes as one set. Read `skills/live-debugging-proof-harness/SKILL.md` and `skills/rimworld-load-round/SKILL.md` first.
- Make the scenes dense, overlapping and minimal. One scene stages one place where many bars act at the same time, and decides each of them: a fire front, its wind, its smoke, the pawns that flee it and the settings that switch it, on one map. At least one scene decides each bar. Leave out a scene whose bars other scenes all decide.
- Write the readings that mean PASS and FAIL for each scene before the run.
- Build the scenes on the scene library (`python3 src/RimMandrake/Utils/scene.py help`), and test the staging code offline first.

Enforcement: none, no program reads this section's requirements; the run that takes the role or reads the rule applies them

""")
r("(`design/RimMandrake/maturation_context.md` §The test is built with the item; the live tests come last). No program runs the UNRUN checks later: the pipeline's in-game stage is retired (`CLAUDE.md` §The Maturation Pipeline is retired).","(`standing_rulings.md` §The test is built with the item; the live tests come last). No program runs the UNRUN checks later.")
r(" A scene staged for a judge (`judge_beside.py`) is not given back before the judge decides."," A scene staged for a judge is not given back before the judge decides.")
dl("- Record each run with `maturation.py live-row`.")
r(" (`cheaper_why` in the test table)","")
a=s.index("**The fresh judge beside the game**"); z=s.index("- **The game is the instrument.**")
s=s[:a]+"""**The fresh judge beside the game**

- When you hold a game with a scene staged, and your work has a thing in it to judge (a look, a behaviour, the
  experience of a bar), start a fresh judge now (Agent tool, `rm-judge`). Do not reload the game. Do not stage the
  scene again. Release the game when the last judge has decided.
- Give the judge the captures, the state reads and the bar. Never give it your reasoning, your theory or your verdict,
  and answer nothing before it writes its decision.
- The judge decides PASS or REFUSED for each thing, and quotes the bar for each refusal. A refusal stands only when the
  bar's own stated experience is not there, or when the evidence shows a fault a player would notice and mind in play.
  Any other NO is a note and decides nothing (`standing_rulings.md` §A judge says NO only for the bar's words or a
  fault a player minds). Ask the judge for the bar's experience, never for a colour, shade or style that the bar does
  not state.
- After its decision, a judge that refused may make the fix in the same game, test first. Or you make the fix that it
  names, test first. A new fresh judge checks each repair on the same condition.
- Stop when a judge passes, or on a circle (a fix breaks an earlier fix, or the same fault returns). What stops on a
  circle goes to the Conductor with the record of rounds.
- Write each decision on the row that it judged, with the path of the judge's record.

"""+s[z:]
dl("- Before every reload, run `python3 src/RimMandrake/rimflow/testpilot_reload.py")
r("(./publish and the nightly)","(./publish)")
r(" (`src/RimMandrake/rimflow/bar_rule.py`)","")
r("the full offline tests, `maturation.py certificate <Mod> --run`, renders","the full offline tests, renders")
r("- A Work Bundle does not climb this ladder. A Work Bundle restarts from its state file (\"Your context\", below).\n","")
r("- All three settings take it: a Rescue and a Sitting start here, and a Work Bundle comes here when its fix does not come.\n","")
r("the Conductor launches a Rescue. No tick proposes one now (`CLAUDE.md` §The Maturation Pipeline is retired; `src/RimMandrake/rimflow/maturation_rescue.py` holds the old proposals).","the Conductor launches a Rescue.")
dl("- Add no conflict stage, no new gate")
r("- **Waiting warm.** To wait for a look, run `report_cards.py wait --mod <Mod>` in the foreground. The command returns within 50 minutes with `still waiting`, so your prompt cache stays warm. To wait for a free game,","- To wait for a free game,")
for p in ("- In Work Bundle, run `python3","- On `SAVE AND RESTART`","- On `UNMEASURED`, go on."): dl(p)
r("When a run would stop working a ticket in the bundle, the run does one of two things. It restarts and keeps fixing, or it refuses the ticket with a reason and says so. Without a reason, the bundle keeps going.","When a run would stop working a ticket of its scope, the run does one of two things. It restarts and keeps fixing, or it refuses the ticket with a reason and says so.")
r("- Record the refusal with `python3 src/RimMandrake/rimflow/work_bundle.py refuse <item> --reason <class> --evidence \"<what you tried or what must happen next>\"`. The class","- Record the refusal as a note on the ticket: `rimflow note <ID> --text \"REFUSED <class>: <what you tried or what must happen next>\"`. The class")
r("Tests and the certificate are green.","Tests are green.")
dl("- When your last message closes a Work Bundle")
r("- When your last message closes a Rescue,","- When you close a list of tickets, keep it under 300 words: the unit; one table of tickets with outcome, commit and live reading; what you fixed that had no ticket; each refusal with its reason; what is not tested, with its command.\n- When your last message closes a Rescue,")
sect("## The commands of a Work Bundle (work_bundle.py)","")
s=re.sub(r'\n{3,}','\n\n',s).rstrip()+'\n'
open(F,'w',encoding='utf-8').write(s)
