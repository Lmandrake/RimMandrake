# RIMMANDRAKE_BRING_CONTROL_STORE_OPTIONS_AFTER_WALK_ONE_TRUTH

## What the card said

<!-- answered 2026-11-30T08:15:18Z; recorded by `note` (OWNER); written by rimflow, never by hand -->

**Question:** [owner-asked] You asked for one central authority for the settings of both pipelines, and for its design options. A steering act is one change of a setting, such as a pause or a limit. In 7 days there were 37 steering acts; 24 went through text files in git, and one order took 9 hours 16 minutes to bind. A small database already holds the on/off switches, and a change there binds at once. Three designs can make one store the single truth. GPT, asked blind, chose the same first design as our own pass. (Hard to read? Type STE, Binding or Both for a rewrite.) Which design do we build?
**Picked:** Extend the database (Recommended)
**Its description:** Why: it finishes instant steering at the lowest cost. Buys: a change binds at the next launch with no publish; one command shows every value, who set it and why. Costs: 21 to 43 million weighted tokens, 4 to 6 days (estimate); the truth is one file on Archmagi, with a copy of every act in git.
**Other options:** One settings file in git · A control service

**Question:** [owner-asked] The store can take the settings in groups. Group 1 is what you and the Conductor steer by hand: on/off, pauses, slots, your holds, the list of advancing mods. Group 2 is the limits and caps. Group 3 is the account plan (which account the fleet uses, and when it switches), the role schedule and the slot allocator. The account plan is five days old, and a fault in it stops the fleet. There are two courses: group 1 alone leaves the limits in text files, which is the fault you named. How far does the move go?
**Picked:** All three groups
**Its description:** Why: one store in the full sense. Buys: accounts and schedules are read and changed in the same place. Costs: about 3 to 5 more build runs (estimate), and it rewires the account plan that the whole fleet depends on.
**Other options:** Groups 1 and 2 (Recommended)

**Question:** [owner-asked] Archmagi would hold the store. Archmagi sends SteveDesktop one copy of all values at each change and at each minute. Sometimes Archmagi does not answer: it is off, or the network is down. There are two courses, because SteveDesktop either trusts an old copy or does not. What does SteveDesktop do when Archmagi does not answer?
**Picked:** Stop new work, say so (Recommended)
**Its description:** Why: one truth, so SteveDesktop never starts work that you stopped. Buys: a stop is a stop on both machines. Costs: SteveDesktop sits idle while Archmagi is off.
**Other options:** Keep last values for a set time

**Question:** [owner-asked] A steering act can bind the moment it is typed. Or some settings can take two steps: a draft that shows what changes, then a second command that makes it bind. Earlier you asked for instant response to a steering act. There are two courses, because an act either binds when typed or waits for a second step. Does a steering act bind at once?
**Picked:** At once, in your digest (Recommended)
**Its description:** Why: you asked for instant response. Buys: a stop or a change acts at the next launch, and each act reaches your daily digest with its undo. Costs: a wrong value also binds at once; the guard is a type and range check at the write.
**Other options:** Two steps for risky settings

## What the card said

<!-- answered 2026-12-08T17:45:08Z; recorded by `note` (OWNER); written by rimflow, never by hand -->

**Question:** You asked that the numbers that steer pipeline behaviour live in one place, the control store (the small database on Archmagi that every launch reads at its start, with who set each value and why). Today such numbers sit in four homes: the store, constants inside code files, settings files beside the code, and sentences in the guiding documents. Most code constants are technical, such as retries on a locked file or a guard against a hung call. A steering number is one you or the Conductor would want to turn, such as how many rounds a judge gets. (Hard to read? Type STE, Binding or Both for a rewrite.) Which numbers move into the store?
**Picked:** Steering numbers only (Recommended)
**Its description:** Why: the store stays a short list you can read and turn. Buys: judge rounds, repeat passes, context limits and fail behaviour in one home. Costs: someone must judge each number as steering or technical, and a wrong call leaves a knob buried in code. Recommended: it fixes the conflicts you named without burying them.
**Other options:** Steering plus settings files · Every limit, technical too

**Question:** Some numbers are your own rules and not pipeline knobs. The example is the away clock: after 20 minutes with no response from you, every rule treats you as away. A program enforces it, so it can live in the control store like any other number. Where do your own timing rules live?
**Picked:** In the store, like the rest (Recommended)
**Its description:** Why: a program reads it, so it follows the same rule as every other number. Buys: one home, changed in one command. Costs: the Conductor can change it too, with evidence, and tells you after. Recommended: one rule with no exceptions is easier to keep true.
**Other options:** In the store, locked to you · Stay in the guiding documents

**Question:** Some numbers are obeyed by an agent that reads its brief (the instruction text a run starts with), not by a program. Examples: one fresh read of a fix and never a third, or stop and hand over at about 150 thousand tokens of context. If such a number only moves to the control store, no agent sees it. A standing rule says no agent is told its spend. How do agents get these numbers?
**His words:** Look, there's a simple principle here. Are we going to want to modify these numbers more. frequently than a "software version?" If so, they go into the control store, so that when the user or Conductor needs to change them, it's quick, easy, and has an immediate effect. Everyone for those numbers should be POINTED to them in their briefs so they always read the current versions. If they don't change faster than a software version, then leave them with their software version as parameters in code or prose. Make sense? Use that as a determinant... and ask me more questions if you need to. Let's get this cleared up. I know there's way too much stuck in prose, code, or worse still conflicting multiple locations. That must be cleaned up.
**Other options:** Launcher writes them in (Recommended) · A program enforces from outside · Keep them in the role files
