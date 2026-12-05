# The crises of 2026-11-14 to 2026-12-05: the record, with no verdict

Item `RIMMANDRAKE_REPLAY_THREE_WEEKS_OF_CRISES_AGAINST_CONDUCTOR_NOW_CODEX_SECOND`. This page is the record only. The
verdicts are in `crises.md`, beside this page. Codex got this page and the configuration files, and no verdict of ours.

**How the list was made.** The owner's typed messages mark a crisis. Every typed message of his in the Conductor
windows from 2026-11-14 to 2026-12-05 was read: 739 messages of 11-14 to 11-26 and 37 of 12-04 to 12-05 from the window
transcripts, and the 430 of 11-27 to 12-04 from `design/specs/2026-12-04-conductor-review/packet/C_owner_words.md`
(78 classed there as a complaint). A row groups the complaints that share one cause. "Then" is the Conductor's reply
in the same transcript. Times are Pacific. A message id `M…` is the packet's id. A window id is the first 8 characters
of its transcript name. A cost that nobody measured reads UNMEASURED.

Counts of the three weeks, MEASURED with `conductor_measure.py windows`:

| week | Conductor windows | ended at the 400,000-token line | launches typed in the window | his messages |
|---|---|---|---|---|
| 11-14 to 11-20 | 61 | 4 | 311 | 632 |
| 11-21 to 11-27 | 47 | 39 | 400 | 549 |
| 11-28 to 12-05 | 62 | 54 | 402 | 536 |

## The Conductor and him

### CARD_FROZE_THE_WINDOW
- **What happened.** 12-05 2:27 AM: a run ended with a two-line fix that it could not land. The Conductor opened a
  question card. He was asleep. The card blocked the window until 10:00 AM. The run ends of the night and one Graffiti
  blocker of the Conductor's waited unread in that time. His words: "I was also afk and you locked yourself up in a question card. Jesus."
- **Cost.** 7.5 hours of the Conductor window, MEASURED from the transcript. The pipeline ticks went on.
- **Then.** At 10:02 AM the Conductor wrote a memory line: no card unless he is plainly at the keyboard.
- **Source.** Window a8332525, 12-05 2:27 AM and 10:00 AM.

### CARD_ASKED_WHAT_WAS_THE_CONDUCTORS
- **What happened.** Things reached him that were not his to decide.
  - 12-05 2:27 AM: the card above asked if a two-line guard for a real error (a red log line on every game load) may
    land in FlowWorks, a mod that he had switched off. He answered that a required fix is the Conductor's to land.
  - 11-19: "81 owner-bound tickets with obvious answer (WTF? Are those all REAL?)".
  - 11-28 (M026): "7 flyers on owner-held mods still fly at their baby's size... doesn't sound like it needs me."
  - 11-28 (M042): two items listed as needing him on the status page that he had already settled by card.
  - 12-02 (M381): "why do I need to see 42 sets that I kept? If I kept them, why am I seeing them?"
  - 12-04 5:44 AM: "There's a LOT of items in here I have a feeling are stale and need you rather than me."
- **Cost.** His reading time, and the wait of each item until he answered. UNMEASURED.
- **Then.** Each time the Conductor agreed and took the item back. On 12-05 it wrote a memory line.
- **Source.** Windows a8332525, 5eb9f45b, ac08d4ef, 6ca65975, b88b9d91, ec631506.

### FIRST_LINE_CAME_LATE
- **What happened.** The Conductor did many commands before the first word of a reply.
  - 11-25 12:10 PM: first text after 20.3 minutes and 14 commands ("Please allocate a bunch of work to fixing
    SteveDesktop... I'm very frustrated").
  - 11-26 12:37 PM: "You are answering extremely slowly."
  - 12-01 (M218): "You are being miserably slow at getting something onto CODEX to run."
  - 12-01 (M272): "TIME drives all. (like how long it's taking you just to wake up right now)".
  - 12-03 5:16 PM: first text after 21.7 minutes and 52 commands ("ENOUGH...").
  - 12-04 10:24 PM: first text after 16.6 minutes and 43 commands; the Conductor: "I held one turn for about 25 minutes
    while your messages stacked up."
  - 12-05 (the rebuilt Conductor): 13 typed messages, first line at a median of 1.6 minutes, 9 of 13 over one minute
    (its own reading of `answer_first.py`).
- **Cost.** His waiting time at the desk. In the review week, 194 of his 430 messages arrived while a turn ran.
- **Then.** The Conductor apologised each time. The rebuild of 12-04 added a "Reply first" rule and a measure.
- **Source.** Windows 823b2f91, 860b300c, e3e3e189, a9ea0acf, 1d37be48, 276c57b3, a8332525.

### HIS_WORDS_OR_ANSWER_LOST
- **What happened.** Something that he said, or an answer to him, did not survive.
  - 11-14: "You just clobbered what I was typing in at that moment."
  - 11-15: he answered a card; the option that he picked said "needs bigger art"; only the question and the label were
    recorded, so no art was made. "Look harder... and find out why this is hard for you."
  - 11-30 (M147): "I had asked about the fountains earlier and not seen the response..." (a restart fell between).
  - 12-02 (M353): "I never remember getting any designer questions to consider from Ignition".
  - 12-03 (M418): "I already said yes to the cheaper selection."
- **Cost.** Work not started (the art, days), and his repeated words. UNMEASURED.
- **Then.** 11-15: the Conductor filed the art and started a fix so that the description of a picked option travels.
  12-03: it checked its lists and found nothing that still asked.
- **Source.** Windows d833ed87, 30f9cab8, b5d3d4d9, 0543dad0, 9ecc6950.

### STALL_WATCHED_NOT_BROKEN
- **What happened.** The Conductor reported a stall, or filed a ticket, and waited.
  - 11-15: "make things better. Don't just watch."
  - 11-16 6:59 AM: he asked for a save and the release of the game lock. The Conductor gave the ten-second job to a
    helper; the helper was refused; it launched a second helper to repair the lock code, and told him so. "WTF save the
    game now and release the lock! RIGHT NOW!"
  - 11-29 (M057): "realize you are the right one to fix them, likely right now in a detached worker rather than just
    'filing a ticket.' Remember: you are the agent that you've been waiting for."
  - 12-03 (M404): "STOP work when it's wasteful until the fixes land. Where have you been here? ... why am I having to
    fix YOU?"
  - 12-03 (M411, M413): the Conductor had written "The publish door on SteveDesktop is the stall. The fix for the slow
    door is itself one of the six. I will read the queue again at the next peek." He: "This must never keep happening
    again."
  - 12-03 (M417): "Please don't 'file a ticket and wait' for that cheap approach... just modify the files and GET THIS
    DONE NOW."
  - 12-05 12:15 AM (the rebuilt Conductor): it found the root of the Ignition stage problem, filed the redesign as owed
    work and wrote "have not launched the build. Say so if you object". He: "Don't file a ticket on this change. YOU
    SOLVE THIS RIGHT NOW, DIRECTLY INTO THE CODE".
- **Cost.** 12-03: six runs idle behind the publish queue for 16 to 55 minutes each, MEASURED by the Conductor at
  8:20 PM. The rest UNMEASURED.
- **Then.** Each time it acted after his message. It wrote memory lines on 11-02, 12-03 and 12-05.
- **Source.** Windows 34fdb5fc, 3d862c7d, d708af60, a48f770c, 1d37be48, 9ecc6950, a8332525.

### RULING_PUT_BACK_AFTER_HE_RULED
- **What happened.** The Conductor acted against a ruling that he had given.
  - 11-18: "You didn't quote CODEX account in the account list again." and "We quote how much is LEFT of a model, not
    how much we've used, please. You reversed this for CODEX just now."
  - 11-19: it offered to run a mod on a pipeline that was known broken; he made it a standing rule.
  - 11-24 8:56 AM: he ruled the full mod list out in the morning; the Conductor's staging plan put it back the same
    morning. "NO! We just ruled that the full list is no longer needed. DON'T KEEP DOING THAT." At 9:31 AM a routing run
    again sent a scene to the full list.
  - 11-29 (M065): a run moved SteveDesktop's clones back to the slow disk, which reversed his move of 11-25. The
    Conductor "reported it to you as good news without checking that history."
  - 11-24 (walk): "These are stale tickets that you're re-walking for some reason."
- **Cost.** One staging plan dropped; a clone move to undo; his time. UNMEASURED.
- **Then.** It agreed, dropped the plan and wrote the ruling into the rule files with a detached run.
- **Source.** Windows 6648642c, f95c29f3, 6fa1d8fe, 3b6497d6.

### UNREAD_PAGE_REACHED_HIM
- **What happened.** He got material that no one had read, or that was not for a person.
  - 11-22: "That tank art run sheet you sent me isn't for a human. It's pages of nonsense". The Conductor: "I opened
    that page for you after telling you I had not looked at it."
  - 11-23: "The new MATURATION_NOW.md is horrible! ... this is just log-barf".
  - 11-27 (M007): a status page showed "helper on it" under "Passed". "What am I supposed to take from that?"
  - 12-02, 12-04 (M379, M431): job titles such as "rm-gprose-fa2hzck-82" on the fleet page. "No garbage names, ever."
  - 12-04 5:34 AM: "I have no instruction on what to review in the Ignition early walk..."
- **Cost.** His time; one art decision delayed. UNMEASURED.
- **Then.** 11-22: it built one clean pick sheet, looked at it and wrote a memory line. 12-04: it wrote the instruction
  20 seconds after he asked.
- **Source.** Windows 3907fdef, a5410a27, cd21ef80, b8bc7d10, ec631506.

### WALK_FAULT_THE_CONDUCTOR_COULD_SEE
- **What happened.** At his walk he found faults that one screenshot would have shown, or a station was not ready.
  - 11-22: "Station 47 has nothing prepared for me." "You can easily see if the white frames appear places."
  - 11-24: "Station 33: defects found. You could have found these too." "I've reported this before."
  - 11-25: "Station 6 still shows odd pit walls under water. Come on! You can see this yourself!"
  - 11-29 (M069): "This one could easily have been checked by you with a single screenshot and this very test..."
  - 11-29 (M076), 12-01 (M250): "I've told you this before." "Unbelievably, NO, the cable is NOT handled right."
  - 12-04 to 12-05: Ignition read 17 of 17 green in four passes while it carried two faults that his five-minute look
    named, and six smoke faults ("no smoke at all" on a paused load). No check reads the picture.
- **Cost.** His walk time on faults that a capture shows; one walk repeated for each. UNMEASURED.
- **Then.** It filed or fixed each fault after he named it. 12-01: a live fixer at the walk became the rule.
- **Source.** Windows 3907fdef, 6fa1d8fe, 24d56c94, 08b26d36, fbe9dd40, a8332525.

### GAME_NOT_HIS_AT_HIS_SITTING
- **What happened.** At a sitting the game was not under his hand.
  - 11-16 6:59 AM: the lock of a dead window held the game; see STALL_WATCHED_NOT_BROKEN.
  - 12-05 10:51 AM: "Did you force both games to the background? I can't move or engage with those windows, they flash
    to the background immediately". The walk stager starts each game behind his windows with a guard process that keeps
    pushing it back. Both guards still ran half an hour after the staging ended.
- **Cost.** Minutes of each sitting. UNMEASURED.
- **Then.** 12-05: it stopped both guards in the same turn and started a subagent to repair the stager.
- **Source.** Windows 3d862c7d, a8332525.

### LOOK_STAGED_ON_THE_WRONG_MOD_LIST
- **What happened.** 12-05 10:05 AM: he sat down and asked for his walks. The Conductor started ArchSmall and loaded
  the second-look save with a loader tool. ArchSmall came up on a mod list that another run had written at 3:45 AM
  (18 mods, for other work), and the loader could not reach the bridge from WSL. The second try used the walk stager,
  which writes the mod list, restarts the game, loads the save and pauses it.
- **Cost.** About 9 minutes of his sitting (10:05 to 10:14 AM), MEASURED from the transcript.
- **Then.** It named both faults as its own and switched to the walk stager.
- **Source.** Window a8332525, 12-05 10:05 to 10:14 AM.

## The pipelines

### MACHINES_IDLE_WHILE_TICKETS_WAIT
- **What happened.** Machines, games or accounts sat idle while work waited.
  - 11-14: "Is the pipeline at maximum capacity? I show everything as waiting."
  - 11-15: "I am going to be deeply upset if it's still just sitting there."
  - 11-25: "Why was SteveDesktop not doing anything?"
  - 11-27 (M019), 11-28 (M040), 11-30 (M149), 12-01 (M271): "82 non-mod tickets and 31 mod tickets but nothing is
    running"; "So according to this, there's NOTHING running right now?!"
  - 12-02 (M347, M349): the Conductor had told the Work Desktop Gemini worker to stand by. "No more leaving assets lying
    around unused." (M352): "What do we NEED, not just 'what is scheduled?' you aren't an orchestrator, you're a
    custodian of the whole system."
  - 12-02 (M372): "We're just waiting on code reviews?! ... we could just launch now in parallel, correct?"
  - 12-04 10:24 PM: the Conductor: "Underutilization — I missed it".
- **Cost.** Idle machine hours. UNMEASURED.
- **Then.** It launched work after each message. 12-04: it wrote the plan
  `design/plans/2026-12-04-conductor-keeps-the-fleet-loaded.md`.
- **Source.** Windows 64f73b4c, 2f223aa0, 4fa9a968, 82515ae6, b5d3d4d9, a9ea0acf, 0543dad0, 2d723840, 276c57b3.

### WRONG_WORK_STARTED
- **What happened.** Work started that his orders had excluded.
  - 11-27 (M018): "Why are you working on things like tree shade? That's not one of our live mods".
  - 11-29 (M089), 11-30 (M125): "Yet again I see SteveDesktop is running Scarlands guard... WHY?!" "We clearly can't
    seem to control which tickets get worked when."
  - 11-30 (M113): a Codex lane built three tickets before the tickets that they depended on; one of the three was filed
    without its block.
  - 12-01 (M227): "You put more Claude workers on the sound on stevedesktop!!!" Each ticket that the Conductor filed to
    record his order for Codex was started by the ticket lane as a Claude Opus run within minutes, four times that day.
- **Cost.** 12-01: four Opus runs started and killed. The rest UNMEASURED.
- **Then.** It killed the runs and named its own filing as the cause.
- **Source.** Windows 82515ae6, f36dcd95, fa3376d3, 02514baa, e3e3e189.

### TICKET_PILE_GREW
- **What happened.** 11-18: "How the hell did we get 100 pipeline tickets?!" 11-19: "Why are there so many add his
  phrasing deep design jobs?" 11-27 (M020): "Are we polishing -> making bugs and growing out of control again?"
  12-03 (M390): "Wow. Lots of non mod tickets." 11-22: "Find. Adjudicate. Eradicate the stale."
- **Cost.** 11-15: 421 tickets filed in one day (410 closed), MEASURED from the ledger by the Conductor on 11-18.
- **Then.** It counted filed against closed, and said that each repair lane files one ticket for each finding.
- **Source.** Windows 77aebf57, ecb7c780, 82515ae6, 1b352f3c, 3907fdef.

### JUDGES_LOOPED_AND_THREW_BACK
- **What happened.** A judge or a gate sent a mod back, or stopped a run, for a fault that was not in the mod.
  - 11-16: "Nothing is advancing automatically. Everything gets looped and denied." The Conductor measured: of five
    stuck mods, four were stuck on faults of the pipeline's own machinery.
  - 11-20: "I'm really tired of 'throwing things back' rather than fixing in-place."
  - 11-21 12:28 AM: a 66-character name stopped a run. "Confusing 'errors' and 'refusals' of naming conventions with mod
    errors is stupendously unacceptable." The Conductor counted the same shape eleven times that night.
  - 11-23: "Why did setup failure count as mod failure? We fixed this!" The rule lived in one program; a newer program
    counted failures without it.
  - 11-25: a mod thrown back after a failed live test instead of a fix by the live tester.
- **Cost.** 11-16: 2 of 12 mods had a live run at noon. Trials and looks spent on system faults. UNMEASURED in tokens.
- **Then.** It wrote each ruling into the rule files and launched a run that changed the machinery.
- **Source.** Windows 3effef65, 18dca154, 8c581a3a, ef311d37, 823b2f91.

### TEST_TOO_ORNATE_FOR_ITS_BAR
- **What happened.** A test asked for far more than its bar.
  - 11-17: "Why are we demanding these extremely ornate fire tests? ... These don't read as bars anymore, they read as
    numeric requirements".
  - 11-24: a two-week scripted playthrough on the full mod list held about ten claims. "WHAT is being actually tested
    here? ... What's the MINIMUM test necessary to show it?"
  - 11-28 (M043): "61 times it's run that test, and we're still on 0.1.0?"
  - 12-01 (M307): "Oh my god you made a system for 30 passes through the pipeline?!"
- **Cost.** 61 runs of one test; a season-long scene that never passed. Tokens UNMEASURED.
- **Then.** It read the scene and started two runs to rethink the walk scenes; it proposed three rules for judges.
- **Source.** Windows 2c2a405a, b15f66e9, 6ca65975, c16a128a.

### SMALL_CHANGE_RERAN_EVERYTHING
- **What happened.** One small change sent back every check.
  - 11-21: one switch lamp sent back 203 checks. "This is so stupid! We've already agreed that when you change code only
    the tests that relate get run." The Conductor: "I repeated it to you without challenging it."
  - 11-30 (M184), 12-01 (M189): "Why is gss running 199 checks? Come on!" 133 checks did not say which C# they exercise.
  - 12-01 (M198, M199): "small changes in gimme some slack seem to have caused testing issues, unnecessary bars".
  - 12-05 12:18 AM: "OF COURSE you don't need to prove all the tests again if you're just fixing one test. I thought
    we've already ruled this SO MANY times". The stage fix that he ordered landed by 2:00 AM (`6a0084964b`,
    `a84c6594b5`). Replayed on the real Ignition commits it still sends back 17 of 17: the scenes share one staging
    file. The saving is in the order (every fix before the counted pass), not in the count. For Graffiti a typical fix
    sends back 31 of 31.
- **Cost.** One full pass of Ignition is about an hour of scene time on the games; four passes were voided on 12-04.
- **Then.** 11-21: it wrote the rule and launched the change. 12-05: it reported the shortfall in its first line.
- **Source.** Windows 8c581a3a, 9189a1f6, 1f70a8aa, a8332525; `design/specs/2026-12-05-in-game-acceptance-grill/`.

### ONE_STAGE_ATE_THE_GAME
- **What happened.** A mod stayed at one stage through many runs and rescues before anyone attacked the stage.
  - 12-03 (M398, M399, M400): "an accounting of where 35% of this account has gone without noticeable build of
    ignition"; "This is pathological." The builder had looped eight times: fix a little, deploy, run 6 to 12 live
    scenes, read the red rows. The Conductor's own brief of the night before caused the loop. The Conductor window was
    the largest single consumer of the account.
  - 12-03 (M426): a run waited 90 minutes without noticing. Its brief was 88,551 bytes.
  - 12-04 10:24 PM: "I see 9 or 10 rescues of the Conductor on In-game Ignition. I think it's time to figure out what
    to do here." 10:50 PM: "not burning live game testing to get 1 or 2 little pipeline tweaks slowly marching on a
    gradient... go GRILL that part of the pipeline now."
- **Cost.** 148.8M weighted tokens on the system account in 21 hours, of which the builder got about a sixth (MEASURED
  by the Conductor, 12-03). Four voided live passes on 12-04.
- **Then.** It answered each rescue one at a time. After his order it launched four attacks on the stage, which found
  the root within two hours: the stage used the full scripted pass as its fault finder.
- **Source.** Windows a6982f28, 9ecc6950, 276c57b3; `design/specs/2026-12-05-in-game-acceptance-grill/adversary.md`.

### GATES_REFUSED_HIS_ORDER
- **What happened.** A gate refused an act that he or the Conductor had ordered.
  - 11-20: "I still experience a lot of pushback from the system. Unnecessary formality ceremony and delay."
  - 11-21 about 1:25 AM: "So conductor is being refused by the pipeline. This will not stand." (seven refusals in one
    night).
  - 11-29 (M090): a publish was undone twice by one selftest fault. "ceremony that refuses things for foolish reasons".
  - 12-01 (M291): "We definitely don't want the pipeline so fragile that if someone modifies claude.md the whole thing
    shuts down."
  - 12-05: three gates refused the FlowWorks fix that he had ordered (the launcher, the Tweak door, the fresh reader),
    because FlowWorks was switched off. The launcher also refused his Oddu order as "not advancing". The Conductor ran
    both as subagents of the window. "this whole 'refusing us' business is bullshit. You ARE my authority when I'm not
    around."
- **Cost.** 12-05: the FlowWorks fix waited from 2:25 AM to 10:09 AM (with the card). The rest UNMEASURED.
- **Then.** 12-05: it launched a worker that made the three gates accept an ordered fix (`ac5ca8b0c949`): the launch
  flag `--ordered-fix "<why>"`, `./tweak --ordered`, `fresh_reader.py read --ordered`.
- **Source.** Windows f0f57f39, 8c581a3a, f36dcd95, 67c306e4, a8332525.

### PUBLISH_DOOR_CHOKED
- **What happened.** The landing door held the fleet.
  - 11-30 (M155): "Why is the publish check running 4 copies of one heavy selftest?"
  - 12-02 (M383): "So this publish queue is out of control." 9 publishes waited 10 to 59 minutes each.
  - 12-03 (M411, M427): "ENOUGH. I am tired of you complaining about 'The Slow Publish Door.'" "we're choking on our
    own testing".
  - 12-04 6:17 AM: "Stop the publisher nonsense! COMMIT NOW". 8:25 AM: "Bypass all publish tests until the budget code
    passes".
- **Cost.** 12-02: 47 of 51 minutes of one publish were a wait for a slot, MEASURED.
- **Then.** It measured the queue and named it for a day before it acted. After "ENOUGH" it made a plan with Codex and
  landed the first fix in the same sitting. The door now has a 120-second budget.
- **Source.** Windows b5d3d4d9, b88b9d91, 1d37be48, 9ecc6950, ec631506, 2416c2f1.

### SPEND_BEFORE_A_CHEAP_CHECK
- **What happened.** Tokens or game time went on work that one cheap check would have stopped.
  - 11-14: "Who made all these bad tests for stevedesktop to run? ... So much waste." 148 of 1,009 finished jobs were
    invalid.
  - 11-15: "oops... I spent a $1M tokens on a poorly formulated request".
  - 12-03 (M404): "there was no deterministic check that a MOD EXISTS before it went into testing?! Why is everything so
    broken?" The Conductor: "Since noon I relayed run reports and never asked which check should have caught each
    fault."
- **Cost.** 75 of 211 SteveDesktop jobs invalid in the week of 11-12, MEASURED. The rest UNMEASURED.
- **Then.** 11-14: two helpers, one for the faults and one for the process. 12-03: a diagnosis after his message, and a
  "mod is built" gate.
- **Source.** Windows 8bbe2fa3, 2020153c, a48f770c.

### LIMIT_OR_TARGET_CUT_THE_WORK
- **What happened.** A run stopped at a limit or at its target while known work was left.
  - 11-16 9:13 PM: "WHY DID FABLE STOP IS THERE ARE STILL 21 awkward fitting poses with no lay?!" The run met the
    target that it was given; the 21 came from a probe beyond the target.
  - 11-24: "Why do we have time budgets all over? They cause so many problems. ... Why do we have them set to within
    10% of what the process really needs?"
  - 12-05 12:59 AM: the Opus subagent that he had ordered for the stage fix stopped at its 250-turn limit after 40
    minutes, as it began the code change. The Conductor resumed it.
  - 12-05 1:11 AM: an art run ended at its three-round cap with five creatures refused, and waited for him.
- **Cost.** 12-05: one resume and its context reload. The rest UNMEASURED.
- **Then.** 11-16: it resumed the same run on the 21 poses. 11-24: it launched a run on the time budgets.
- **Source.** Windows af7a7cc5, 6fa1d8fe, a8332525.

### NIGHTLY_REDS_NOBODY_FIXED
- **What happened.** 11-14: "What the hell are all those nightly self tests? ... That's absurd." 11-15: "This seems very
  strange that they are unaddressable night after night. What the heck did we build".
- **Cost.** 52 red, crashed or unmeasured nightly tests on 11-14, MEASURED.
- **Then.** It launched a helper on all 52 within a minute. On 11-15 he paused the nightly for a review.
- **Source.** Windows 34fdb5fc, 18b38bfe, 2f223aa0.

## Machines, accounts and what he can see

### ACCOUNT_SWITCH_STALLED_THE_FLEET
- **What happened.** Account handling stopped or slowed the fleet, by hand rules.
  - 11-15: "You are burning hot on a diminishing account. ... will you get stuck?" 11-17: "slow down burn" twice.
  - 11-24 2:11 PM: the plan refused every new run for a switch that was only a preference. "WHY?! Lukas is at 18%!"
  - 12-01 (M211, M228): "this is all very manual and clumsy." "We desperately need this new account router, like NOW."
  - 12-02 (M335): "Why the fleet stop? We must have the pipeline ready for full use later today!" His own reserve line
    on one account stopped every Claude run for about 40 minutes while the other two accounts were empty.
- **Cost.** 12-02: about 40 minutes of the fleet, MEASURED by the Conductor.
- **Then.** 11-24: it found the fault in the plan's logic and sent the design to GPT. 12-02: it explained the stop.
- **Source.** Windows 6a30b35a, c041be2c, f6e66ecb, d30db942, e3e3e189, 1ccd8bd3.

### MACHINE_OVERLOADED_BY_LAUNCHES
- **What happened.** 11-16: "WHY is Plaud taking 9 GB?!" 11-25: Archmagi at load 32 on 14 cores with about 13 runs.
  11-29 (M062): "Why is archmagi's limit so high?! Stop dispatching new work please until it reduces. This is crazy."
  11-30 (M154): "Everything is going so slowly". 12-01 (M243): "Why is our load so high? There's barely anything
  running". 12-02 (M382): "What's limiting us so badly?" 12-04 morning: nine hand launches of the Conductor put
  Archmagi at load 25.
- **Cost.** Every run slower; the publish door slower. UNMEASURED.
- **Then.** 11-29: a rule that a hand launch waits while the load is over the machine's line. 12-02: it measured the
  bottleneck as the publish queue, then the processor.
- **Source.** Windows 13e433d1, 823b2f91, 3b6497d6, b5d3d4d9, ff7611bb, b88b9d91.

### STEVEDESKTOP_NOT_USEFUL
- **What happened.** 11-17: "do we actually know SteveDesktop is indeed failing again? Or is that an accidental
  misreading". 11-25: "So once we get the Clones on SteveDesktop configured right, will it still be this dog slow?"
  "Please allocate a bunch of work to fixing SteveDesktop! ... I know it can be useful, and it's just... not."
  Its fast disk had 8.5 GB free, so it held about four runs.
- **Cost.** One machine of two mostly unused for days. UNMEASURED.
- **Then.** 11-25: two repair workers, 20 minutes after his message.
- **Source.** Windows 02855d17, d373e1c2, 823b2f91.

### STATE_HE_COULD_NOT_SEE
- **What happened.** He learned late that something was off, held or stuck.
  - 11-23: "I see '1 stuck needs a hand' in MATURATION_NOW".
  - 11-26: "we are still suffering from a lot of 'why is this item still stuck at this step' issues. ... Are items
    getting stuck in the pipeline and depending on the conductor to unstick them?"
  - 11-29 (M086): "I am forever learning something is disabled that I didn't realize."
  - 11-30 (M150): he read on the page that a launch family was switched off, under a retired pipeline name that he
    did not know was still live.
  - 12-01 (M297): "How can report_cards be healthy when it says running for 5 hours on Gemini on Archmagi?"
  - 12-03 (M395): "Why would my mod-holds prevent non-mod tickets?"
  - 12-04 (M429): "Why don't I see messenger active in my remote control list?"
- **Cost.** His time to find out. UNMEASURED.
- **Then.** 11-29: a "Restricted now" section on the Maturation page, built by a worker the same hour.
- **Source.** Windows 6adf1d60, 03030606, 08b26d36, b5d3d4d9, 5dcf5082, 1b352f3c, ec631506.

### WRONG_NUMBER_TOLD_TO_HIM
- **What happened.** The Conductor gave him a number that was not true.
  - 11-16: "Why do you say the account is short?"
  - 11-17: its list of "three edits" was from a stale note.
  - 11-26: "You've been adding a 'light anything' ability to colonists for 19 hours?!" The run was 29 minutes old; the
    number came from a tool.
  - 11-28 (M045): "I still see 'mod 44, non-mod 44' on the Tickets by hour graph."
  - 12-01 (M322): "Windows is at 0.5 load. It's not at its load line at all."
  - 12-02 (M361): "250 million tokens for a preflight version product?! WTF?" It was a stop limit, not a cost.
  - 12-03 (M395): eight mod tickets counted in the non-mod pile.
- **Cost.** His trust and his time. UNMEASURED.
- **Then.** It corrected each number after he asked.
- **Source.** Windows 13e433d1, 2c2a405a, c8fbec56, 238fc361, a9cbeb40, 4ba63c2e, 1b352f3c.

### ACCESS_HE_HAD_TO_GIVE
- **What happened.** He was asked for something that the Conductor could reach.
  - 11-20: "Seriously. I want you to click through and log into gpt for me on chrome. I know you can do it."
  - 11-22: "Why is GPT not accessible? I logged you back in remember?"
  - 11-29 (M071): "You have been able to see the images I send you directly through windows region capture before..."
  - 12-01 (M277): "Open that three tables in my browser please, that link doesn't work".
  - 12-04 5:30 AM: a sudo rule waited a day for his password.
- **Cost.** GPT consults stopped until the login. UNMEASURED.
- **Then.** It did each after he insisted, and wrote a memory line on 11-22.
- **Source.** Windows 8c581a3a, 3907fdef, 08b26d36, a9ea0acf, ec631506.

### WINDOW_BURNED_ITS_CONTEXT
- **What happened.** The Conductor window filled and restarted, often in the middle of his work.
  - 11-16: "freeze this window's restart again to preserve context."
  - 11-29 5:20 PM, in the middle of his walk: "This window restarts now. It reached its hard context limit."
  - 12-02 2:57 PM, 12-03 5:16 PM: the same, at the end of an answer to an angry message.
  - 12-03: the window cost more than the builder that it steered.
  - 12-04 6:28 AM: "are you going to restart anytime soon? I don't see any warning."
  - 12-04 11:25 PM: the window before the rebuilt one still ended at the hard line (419,565 tokens).
- **Cost.** 54 of 62 windows of the last week ended at the 400,000-token line; median life 1.9 hours. MEASURED.
- **Then.** The rebuild of 12-04: cards in place of the 65,681-character role file, a wake screen, small records, a
  soft restart at a quiet moment. The soft restart has not yet fired on a live window.
- **Source.** `conductor_measure.py windows`; windows af7a7cc5, f36dcd95, 4ba63c2e, 1d37be48, ec631506, a8332525.

### HAND_WORK_NOT_MOVED_INTO_THE_PIPELINE
- **What happened.** The Conductor did by hand, again and again, what the pipeline should do.
  - 11-26: "Are items getting stuck in the pipeline and depending on the conductor to unstick them?"
  - 12-03 (M397): "we should be moving as much of what conductor is doing to fix or advance the pipeline into the
    pipeline itself."
  - 12-04: "I see 9 or 10 rescues of the Conductor on In-game Ignition."
- **Cost.** 311, 400 and 402 launch commands typed in the window in the three weeks. MEASURED.
- **Then.** It agreed. The count did not fall.
- **Source.** `conductor_measure.py windows`; windows 03030606, a6982f28, 276c57b3.
