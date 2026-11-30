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
