# The work router

One program gives each ready job a machine, a provider and an account. One small page shows the allowance by
account and day. It also shows where each job went, why it went there and what is waiting.

## How it works

- **Machine.** Archmagi and SteveDesktop share eligible offline work. Each machine reports its tools and room.
  A live game or saved agent session keeps its machine. Gemini runs on the Work Desktop.
- **Provider.** Codex gets first call on eligible tickets with a test or a blind code review. Claude keeps
  game work, its pipeline roles and the checks that land Codex results. Gemini starts with independent reads.
  Then it tries new-code reviews, rulings digests and XML audits, each with a check.
- **Account.** The account plan still decides which Claude login is live on each machine and when it changes.
  The router reads each account's leave line, meter and reset. It favors allowance that may expire when
  several routes fit. It keeps the reserve on Steven's account and lets the account plan manage live runs.

The page shows today's allowed room, tomorrow's rules, the next reset, the meter age and recent routes.
The weekly account pool carries across midnight. A measured spend figure uses weighted tokens. An unknown
reading says UNMEASURED. A stale reading, a full account or a down machine can send an unclaimed job elsewhere.
If a run may already have started, the router waits for proof of its state.

The Work Desktop will pull a job from the private repo and send back a receipt and result. The current
review landing checks still apply. Gemini finished fresh reads overnight. We still need to test its meter
and the new work kinds before they can take routine work.

Codex can build the planner, replay and page from test data first. Replay the morning when Codex sat idle.
Then try a small set of Workshop jobs and one Gemini fresh read. Add the other job kinds after their checks
pass. Gemini reads the design next. Fable 5.2 reads it after Gemini.

## Choices for you

1. **What should each day's allowance mean?**

   Show the room the weekly plan permits each day (recommended), or set a hard daily slice for each account.
   Should unused room carry forward if you choose a slice? Should the slice lift near reset?
2. **Where should the router and its page live?**

   Start the router in RimMandrake with its page in Augur (recommended). Or put both in Augur from the start.
   The Augur view can be its own small page or a block on the existing fleet page.
3. **How much of Gemini's account may we use?**

   Use the verified allowance and keep a reserve you name (recommended). Or use named trials until you see
   the readings. The Work Desktop allowance is UNMEASURED in this clone.
