# Quota-aware work router

- **Name:** Quota-aware work router
- **Kind:** tool
- **Gets:** the user never sets an account line, probes a meter or asks "may we use Steven's account" by hand: one program sends each piece of work to the model account whose allowance would otherwise expire, and no allowance expires unused while work waits.
- **Added:** 2026-12-01
- **From ticket:** none
- **Code:** parts exist, read 2026-12-01 from the tools named here. The account plan (`./acct`, `src/RimMandrake/Utils/account_plan.py`) picks which Claude account is live, forecasts the week and switches at a line. Burn Mode (`./acct burn-mode`) names the points that a reset would erase, as advice only. The Codex lane (`src/RimMandrake/rimflow/codex_lane.py`) sends list tickets to Codex. The outside reviewer (`src/RimMandrake/rimflow/roles/outside_reviewer.md`) is a Gemini agent on the Work Desktop that reads review tickets. Augur (`~/dev/MandrakeWorkflows/augur/bin/accounts.py`) reads every account on a machine for every project. No program joins them.
- **Last offered:** never
- **His answer:** none yet

## His words

- 2026-12-01, about 9:38 AM PST, in the Conductor window: "Seems like maybe a system CODEX could make for us would be an intelligent account management system... this is all very manual and clumsy."
- 2026-12-01, about 9:24 AM PST, by card: "For CODEX, BURN BABY BURN! We should have been using it harder. Let's eat it up! Max priority!"
- 2026-12-01, about 9:24 AM PST, by card, on Steven's account: "This doesn't mean switch right away to Steve's account, these are just how "available" should be read. The decision to switch should be handled by the account system and what makes sense, what will kill/lose work, etc."

## What was manual on the morning of 2026-12-01 (measured)

- The Codex lane sent nothing from about 1:54 AM PST to 9:27 AM PST. Its level reading was stale, and its probe fired only when a ticket was about to go while the Claude accounts were short. The Conductor probed by hand. Codex had 56% of its week left, 4 hours before its reset.
- After the Conductor opened Steven's account to the plan, the Codex lane stopped again: the lane sends only while no other Claude account can take over.
- His ruling on Steven's account (a reserved level by weekday) took two hand writes to the plan. The first write, `./acct step set steven --when "..."`, printed DONE and changed nothing: a step's fields are positional.
- The weekly question "may the fleet draw Steven's account down" was a card to him each Tuesday, until his ruling of 2026-12-01 made it a schedule.
- Operations wrote three times in a day that Codex Burn Mode is advice only and that no program sends Codex work.
- The Gemini agent on the Work Desktop is reached only through the repo. Nothing on Archmagi knows if it is working or how much allowance it has.

## The Conductor's reading of the idea (2026-12-01)

- The switching of Claude accounts is already automatic. The gap is one level up: nothing routes WORK across providers by the allowance that is about to expire. Today each provider has its own door with its own stop rule, and a person notices the idle one.
- The aim of the router, in one sentence: no point expires unused while eligible work waits, no run is killed for a switch, and each kind of work goes to a model that can do it.
- Its inputs exist: the meter of each account (left, reset time, age of the reading), the list of work with a check (`list_home.py offer`), which model can do which kind of work, and the machine load line.
- A smaller first version: Burn Mode acts. When any account has points that its reset would erase, the router sends eligible work there until the points are used or the work ends. That version would have kept Codex busy on 2026-12-01.
- The home is a question. The accounts serve every project of his, not only RimMandrake, and Augur already reads them for every project. A router that lives in RimMandrake would have to be built again elsewhere.
- Risk: a fault in live account steering kills runs (the hand switch of 2026-11-18 killed 9 runs). The control-store migration of the account plan is planned for after the reset of 2026-12-02. A third rebuild of this machinery in one month is itself a cost.
- Offline simulation: yes. The plan keeps its history (`~/.local/state/rimmandrake/account_plan/history.jsonl`) and ops_watch keeps each meter series. A replay of a past week against the router's rules shows the points that would have expired and the switches made, before any live act. Codex can build against that replay with no access to live steering.
- Who builds it: his thought is Codex. Codex built the census of older rulings well, writes its own brief and check for a whole job (his word of 2026-11-30), and its own allowance is the one that went unused.
