# The Conductor keeps the fleet loaded, and a trapped mod gets many hands

A plan for the owner's review. Written 2026-12-04, about 10:50 PM PST, by the Conductor window, after his words:
"I'm barely seeing anything running right now. Underutilization across the board. I want you to realize this and make a
plan about it that I can then review so you learn how to avoid this in the future." His hint: "22 non-mod tickets, 9 mod
tickets, 1 trapped mod slowly iterating away by itself 9-10 times... what do you do?"

Each number below has its word: MEASURED (a reading taken tonight), or GUESS with a percent.

## 1. What was true at 10:27 PM PST

- Runs: 2 Claude runs were live (the Ignition Test Pilot sitting, one art worker). MEASURED.
- Machine: Archmagi load 4.2 on 14 cores. MEASURED. The Windows host booted at 4:30 AM PST today; memory and disks
  are healthy. The machine was slow because nothing was started on it.
- Games: ArchSmall in use. ArchBig stopped. Steve1 and Steve2 with no job. MEASURED.
- Accounts, what is left: lukas 94%, steven 82%, Codex 53%, the agy Claude pool 100% of its 5-hour window. MEASURED.
- Work: the Maturation page read "Ready to start now: 0" and "31 open tickets nobody is on: non-mod 22, mod 9".
  MEASURED.
- Ignition: 11 runs at in-game acceptance since 12:54 PM PST, one after the other, on one game. MEASURED. The page
  shows 10, because it counts each run after the first.

## 2. Why it happened

1. **A pause outlived its reason, and no step read it again.** At 8 AM PST the Conductor stopped new Workshop Claude
   starts, because the system account had 16% left. At 6:33 PM PST the fleet switched to the lukas account. The pause
   stayed on for four hours. About 26 tickets waited behind it. Its text said "the Conductor lifts it when the pace
   allows". Nothing made the Conductor read it at the switch.
2. **The Conductor worked events in the order that they arrived.** From 6:33 PM to 10:30 PM this window relaunched two
   killed runs, answered the publish question and ran three rounds of eye pictures. It took no reading of idle assets
   against waiting work. The rule exists ("an idle game, machine or account with eligible work waiting is a fault to
   diagnose"). No program prints that reading, so the rule depends on the Conductor's attention.
3. **The pipelines work in series where the work is parallel.** One mod advances. That mod uses one game. One run at a
   time works that mod. When that one mod is trapped, three games and three accounts wait behind it.
4. **A trapped mod got more turns, not more hands.** Each of the 11 runs was a correct next step. Nobody asked, at
   run 3, why the stage needed a third run.
5. **Effort level.** The window ran at low effort. Low effort made cause 2 worse. It is not the root: a reading that a
   program prints does not depend on effort.

## 3. Why Ignition is trapped at in-game acceptance

- **Finding is cheap, proof is dear, and proof ran first.** The owner's five-minute look at 5:41 AM PST named the two
  real faults: the red sky, and smoke that was pale, stopped and shrank to a circle. The rule for an early look says
  that its findings move no stage. So two full passes of all 17 checks ran on a build with a fault that he had already
  named. Visit 2 found no fault of the mod. MEASURED from its summary.
- **The smoke fault had a cause that a state read shows.** The Test Pilot sitting found it tonight: the fire's own
  inflow trapped its smoke. Its new row reads 0.002 on the old build and 0.69 on the fix. MEASURED by that run. No
  check before tonight read that number.
- **Each fix voids every pass.** The 17 checks declare the shared smoke and wind files whole. After tonight's smoke
  fix, the build match reads 17 of 17 checks to run again. MEASURED.
- **The passes ran on the wrong game version.** Every counted row came from ArchSmall on RimWorld 1.6. He ruled 1.7
  for every game. Each row must be earned again on 1.7. Nobody had loaded Ignition on 1.7.
- **Eight of the 11 runs repaired or worked around the pipeline, not the mod.** GUESS 80%: classed from the item names
  and run notes, not from a full read of each run.

## 4. What the Conductor did tonight

- Lifted the Claude start pause and published it (cf7e9eba018a), 10:36 PM PST.
- Launched one run that brings Ignition up on RimWorld 1.7 on ArchBig and then runs the ten scenarios on ArchBig,
  Steve1 and Steve2 at the same time (item RIMMANDRAKE_RUN_IGNITION_ON_ONE_SEVEN_ACROSS_THREE_GAMES).
- Left the Test Pilot sitting to finish the smoke repair on ArchSmall.

## 5. The plan

### A. Finish Ignition (starts now)

1. The smoke repair ends tonight on ArchSmall. The three-game run reads Ignition on 1.7 at the same time.
2. No counted pass runs until the pictures are right. A fresh judge looks at each bar that the player sees, on a
   staged game. The faults go into one batch. The batch is fixed once.
3. The owner looks a second time, five to ten minutes, on a save staged at midday. His look comes before the proof,
   because it found more than both passes.
4. Then one counted pass of the 17 checks, on 1.7, on three games at the same time. Then the walk save. Then his walk.
5. His other words from the first look go into the same batch or onto the next version, by the Conductor's call: the
   smoke thins out and does not shrink to a circle; a label when the cursor is over smoke.

### B. A program prints idle against waiting (pipeline ticket, test first)

- One line at the top of `./now` and of the wake screen: each game, each machine and each account, idle or busy, and
  the count of tickets that it could take now.
- One alarm with a fixed item: an asset idle for 20 minutes while a ticket that it could take waits. The alarm names
  the pause, hold or limit that keeps the ticket from the asset.
- The Conductor's start of turn reads that line first, before it answers an event.

### C. A pause names the reading that ends it (pipeline ticket, test first)

- Each pause of the Conductor carries an end condition that a program reads, as `pipe off --end` does.
- The account switch step reads every pause again. A pause whose reason names another account ends there, with a note
  in his digest.

### D. A trapped mod gets many hands (rule, then pipeline ticket)

- The third run of one mod at one stage is the signal. The Conductor then does four things at once:
  1. one holder keeps the mod until the stage is done;
  2. every free game takes a part of the live work;
  3. looks come before counted passes;
  4. a second model (Codex) reads the history of the stage and names the common cause.
- The Maturation page shows the count of runs at a stage with who started each one and why. A count without a cause
  hides the trap.

### E. One mod does not hold all other work (needs his word, section 6)

## 6. Decisions that are his

1. **A second mod advances beside Ignition.** His ruling of 2026-12-02 lets one mod advance, and holds 37 game tickets.
   The reason then was a short account. Tonight three accounts have room and three games stand free. The Conductor
   recommends a second mod now (FlowWorks 0.2.0, which is locked and stands at preflight): a fault that both mods meet
   is a fault of the pipeline, and two mods show it in half the time.
2. **A finding of his early look on a locked bar holds the counted pass.** Today the rule says that the look moves no
   stage. The Conductor recommends the change: his named fault is fixed before any pass is counted.
3. **His second look at Ignition**, when the smoke is right: yes or no, and when.

## 7. What is not measured

- How many of the 31 unstaffed tickets the lifted pause frees. The next lane tick shows it.
- If the publish checks and the tip check fill the processor so that the load limit refuses launches. Load read 21 on
  14 cores at 10:38 PM PST with three Claude runs live. GUESS 50% that this limits starts.
- If Ignition loads on RimWorld 1.7.
