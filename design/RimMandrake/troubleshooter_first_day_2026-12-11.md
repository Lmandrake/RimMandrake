# The Troubleshooter's first day: what worked, what was difficult, what changes

This page is the evidence for the card `src/RimMandrake/rimflow/roles/conductor_cards/troubleshooter.md`. The card
holds the rules. This page holds the day they came from. The period is from 8:55 PM PST 2026-12-10, when the
Conductor window became the Troubleshooter, to 4:45 PM PST 2026-12-11. The sources are the 65 Conductor records of
that period (`python3 src/RimMandrake/rimflow/conductor_record.py list -n 70`) and the commits on `origin/main`.

## The question

The first design gave the Conductor two jobs: design with the user, and act in an emergency. The pipeline did
everything else. The user's question on 2026-12-11: since the window became the Troubleshooter, mods move again; is
a Troubleshooter that never ends a part of the pipeline's function?

## The answer

Yes, with two changes to the definition.

- **The Troubleshooter is a standing role.** The pipeline does the routine work. A mod meets a case that no program
  has a route for several times each day. Somebody must read the real state, decide, and repair. A program that
  waits for a ticket did not do this; a window that is prodded every 15 minutes did.
- **Change 1: the role has its own measure of success.** A standing fixer can hide the defects of the pipeline: it
  does by hand, each day, what a program should do. So the role counts its hand acts, and a hand act of one kind
  done twice becomes a route in the pipeline. The count of hand acts for each stage that a mod gains must go down
  from week to week. If the count stays level, the role is a crutch.
- **Change 2: the emergency switches do not belong to a standing role.** On the first night the mode switched the
  ticket lane off and made the window the only launcher. That was right for one night of repair. It is wrong as a
  permanent state: the list of owed work does not move, and the switch broke other things (see below). The card
  now names these as emergency switches that have an end.

## What moved

Counted from the commit subjects on `origin/main` that record a stage move, an assertion or a pass:

| period | stage moves and passes |
|---|---|
| 6:00 PM PST 2026-12-09 to 6:00 PM PST 2026-12-10 (before the mode) | 3 |
| 8:55 PM PST 2026-12-10 to 4:45 PM PST 2026-12-11 (the mode) | 14 |

In the mode's period: the user passed UtilityCreatures 0.1.0 at its walk; FlowWorks 0.2.0 and Ignition 0.2.0
reached the user's walk; DirectSun and ExplosiveKnockback passed the blind challenge to the in-game stage.

The two periods are not a fair trial. The pipeline repairs of the days before also landed in the second period, and
the user was at the keyboard for much of it. The count shows that mods moved. It does not prove how much of the
movement the role caused.

## What worked

1. **The measure was a mod, not a fix.** Each wake began with one question: did a mod get a real verdict, a passed
   check in a game, or a stage? This kept the window off repairs that led to nothing.
2. **Small fixes by hand, test first.** Examples: a judge loop that ended `validated` was read as STOPPED
   (`d21ed618e0fb`); a fixer's second line item was refused for an overlap with its own first (`d21b3749d3`); main
   was red on one selftest and held the verified pointer (`cebf519ddd`); hand launches pinned to SteveDesktop were
   refused (`1219dee3fde9`). Each took one wake. A ticket for each would have waited behind the same faults.
3. **The step "confirm the fix of the wake before".** It caught fixes that had landed and did nothing. The switch
   fix `a50812467b93` was in the running code and never acted; two wakes later it was found to be half a fix.
4. **The prod from outside the window.** At 12:29 AM PST 2026-12-11 the window had forgotten the role, and the user
   wrote "You forgot you are the troubleshooter!". The timer `rm-troubleshooter-prod.timer` ended that. A role that
   depends on the window's memory is lost at each restart; a role that a timer states again is not.
5. **Decisions on evidence, made in the window.** The Conductor asserted passed checks again, advanced mods past a
   gate when the sealed verdicts showed a pass, and rewrote bar texts that were older than the user's later cards.
   None of these waited for the user.
6. **The record for the next window.** The window reached its context limit several times in the period. Each new
   window read the newest Conductor records and went on. Without the records, each restart would have begun again.

## What was difficult

1. **The mode's own switch broke the pipeline for 14 hours.** The switch `pipe off family:list_dispatch` was meant
   to stop new ticket launches. It also refused each Codex build or repair that the Maturation tick sends, from
   8:53 PM PST 2026-12-10 until it was found at 10:50 AM PST 2026-12-11. Later the same day a waste fix that read
   the same switch refused each hand launch pinned to SteveDesktop. Nobody had read which programs read the switch.
2. **A judge verdict with no route stopped a mod, four times.** The tick had a route for PASS and for a refusal.
   It had none for a loop that ended `validated`, for BAR FLAWED, for a look that ended LATER STAGE on each clause,
   and for COULD NOT LOOK on a judge room without its files. Each time the mod read STOPPED, and the window cleared
   or advanced it by hand. Four hand acts of one kind are one missing route, and the route was started only after
   the fourth.
3. **Fixes made new faults.** Workers that repaired the pipeline landed commits that turned main red
   (`0eeb7e0fd8`, `9c1f6feefcff`, `d2435aac58ba`, which the tip check ejected). One fix changed what another
   program read. A worker's "landed" was often the start of the next fault.
4. **Acts on a reading that was old.** At 4:20 PM PST 2026-12-11 the window advanced ExplosiveKnockback by hand
   from a tick reading 10 minutes old; the program had moved the mod 3 minutes before. At 12:04 PM the window
   recorded that a piece of Ignition's code stays; at 12:16 PM it ran the check and reversed the record. In both
   cases the decision came before the reading.
5. **Long runs held a game.** A station builder held ArchBig for more than two hours while three mods waited for
   an in-game visit and ArchSmall was free. The window saw this and had no rule for it.
6. **The window's context.** One command that printed a whole settings table cost more context than a wake's
   work. The window restarts at its limit, and each restart costs the user's attention when a message is lost.
7. **Two machines, two sets of records.** A fresh read sealed on SteveDesktop was not readable on Archmagi, so a
   close asked for about 30 files to be read again. A switch written on one machine does not reach the other.
8. **The user's messages during a wake.** A wake that runs for 20 minutes answers the user late. The first line of
   the answer must come before the wake's work goes on.

## What changes in the card

| the difficulty | the new rule in the card |
|---|---|
| the mode's switch broke builds | Before a switch: read which programs read it. After a switch: within one wake, see one launch of each kind of work that must go on. Each switch has a stated end. |
| a verdict with no route, four times | The second hand act of one kind starts the route's fix in the same wake. |
| fixes made new faults | A worker's landing is the Troubleshooter's to confirm: the tip check's reading of that commit, then the running system. |
| acts on an old reading | Before a hand act on a mod: fetch, read the mod's stage on `origin/main`, read the time of the tick reading. Run the check before you record the decision. |
| long runs held a game | An idle game with mods waiting for two wakes is the worst thing of that wake. |
| the window's context | Print the one line you need. Never print a whole table, log or settings list. |
| two machines | (unchanged, and now with the fresh-read seals named as an open defect) |
| the user's messages | The user's message comes first, in the same turn, before the wake's steps. |
| a standing role can hide defects | The hand-act count, read each day against the stage moves. |

## Still open

- The ticket lane is off since the first night (`family:list_dispatch`). As a standing state this starves the list
  of owed work. The card names the switch as an emergency switch with an end; the user decides when it goes back on.
- Nothing counts hand acts yet. `maturation_hands.py` holds the hand acts on the pipeline and alarms on one with no
  follow-up within a day. The daily count against stage moves is not built.
- Whether the Conductor's identity file changes, so that the Troubleshooter is the Conductor's normal state and
  not a card that is "ON".

## The second day's addition (2026-12-12): ask why before you fix

The card's section "Ask why before you fix" comes from these cases of 2026-12-12.

| the case | the reading | the rule in the card |
|---|---|---|
| a kind of launch that only Claude can start | Found one kind at a time: the build (2026-12-06), the steward and fixer runs (2026-12-06), the blind cycle (LeaningScrub read slots_full for 303 min, 2026-12-12 8:23 PM PST), the in-game visit (three mods at slots_full beside a free ArchBig and an agy pool with 97% left, 10:43 PM PST). `CLAUDE.md` §Any provider can do any pipeline job already said it; no program checked it. | Fix the class, not the case. A rule that did not prevent the fault has no check. |
| the wait for the user's OneDrive sign-in on SteveDesktop | The reconfiguration stood for hours on an act of the user. The user's card answer of 2026-11-02 already ruled the folder ("Save the 66, then delete"), and a route that lost nothing existed (unlink, then delete). | Do not park on the user for an act that loses nothing. |
| "stage 2 is running" | The window told the user so at 10:30 PM PST; the job had run 26 s and gone back to queued on a load reading of 17.57 against a line of 17.5. | Say "running" only from a reading of the thing at work. |
| the slot count that flaps between 1 and 2 | Seen at 10:30 and 10:35 PM PST, written as NOT FIXED, with no pointer for the next wake. | Carry what you saw and did not fix. |
