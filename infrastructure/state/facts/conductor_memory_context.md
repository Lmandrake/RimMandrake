# Context retained from the Conductor's auto-memory

The source was the live Archmagi memory folder read on 2026-12-15. The entries are
historical facts and source words, not new holds, current settings or extra gates.
The active notes now point to repo sources. Present rules take precedence over
old session instructions and the Conductor's former interpretations.

## Preference sources

| Topic | Source words recorded in the original memory |
|---|---|
| Address | 2026-10-30: "Refer to me as Mandrake, not Lukas." |
| Accounts | `owner-identity-connected-accounts-are-stevens.md` records that the Claude account and its connected services belonged to Steven, not Lukas Mandrake (2026-09-29). This is not a claim about every future connector. |
| Browser | 2026-11-19: "OMG you used Edge?! never. Chrome please." |
| Markdown | 2026-11-11: "Always prefer Typora for opening markdown files." |
| Files | 2026-11-12: "In the future when you want me to look at something, please just open it as well as always refer to full Windows-style paths." |
| Phone spelling | 2026-11-03: "Please don't learn my speech patterns from my phone typos." |
| Technology | 2026-09-30: "I like powerful tech. Don't be afraid of making good ideas broadly useful and powerful (like the aerosol shield). There are many other ways to normalize it." |
| Visual reference | 2026-12-15: "Providing you with a realistic image and my expected physics did really well. ... Let's capture that in our workflows. You may ask for this in the future on hard asks. Well done." This is permission, not a required question before every visual task. |
| Sitting clock | 2026-11-08: "Please stop unpausing" during the Pyrelands sitting. |
| Machine name | 2026-12-22: "Please refer to SteveDesktop as Guardian from now on. We have named all the computers." (Before, 2026-11-07: "please call it SteveDesktop, not Steve, it's confusing".) |
| Load | 2026-12-10: "Please quote Load in terms of Load/CPU, so that 1.0 is meaningful without memorizing the number of CPU's each machine has." |

## Page palette

The recorded page colours were ground `#171310`, panel `#211b16`, ink `#efe7d9`,
line `#332a20`, accent `#e0803a`.
The scale colours were `#7d7565`, `#c98536`,
`#c96634`, `#8aa24a`, `#4f9147`, `#c9a44a`, `#5390c4`, `#3a6ea0`.
The page convention is in `design/RimMandrake/art_judge_brief.md` §What reaches the owner.

## Steam captures

The original note recorded F10 and Archmagi's directory
`/mnt/c/Program Files (x86)/Steam/userdata/40784075/760/remote/294100/screenshots/`.
Files were `YYYYMMDDHHMMSS_1.jpg`, with a `thumbnails/` subfolder.
The bridge used RimWorld's own screenshot folder. An empty recursive search once
missed recent Steam captures. The paths are historical records, not a current directory census.

## Archmagi paths

The original note recorded the RimWorld data directory as
`C:\Program Files (x86)\Steam\steamapps\common\RimWorld\Data`, Workshop as
`C:\Program Files (x86)\Steam\steamapps\workshop\content\294100`, and user data as
`C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios`.
Current-path discipline lives in `standing_rulings.md` §Facts you cannot guess.

## Artist console

The Artist terminal tile was deliberately the Python art daemon, not a Claude
seat (`62e60697`). The 2026-09-09 conversion to a seat was reverted (`3c5a1cc2`).
The lesson was to read the creating design before normalizing a deliberate difference.

## Local world features

2026-08-23: "Do not paint 500 tiles, this should be a small change. The world should still stay
mostly desert. These are local, regional differences. Hence the settlement."
Mistfoot's settlement-scale cenotes and broken scrub halo were the example;
region-wide repaints were the counterexample. The authored world definition is
`design/Jawa/worldbuilding/ASHKARR_WORLD_DEFINITION.md`.

## Sun and the exported map

The original biome exploration used sun elevation `90 − arc` on the tidally
locked world. The export's `river_dist` field once used zero for unset; a count
of nearby rivers based on that field was false. The old table was an export
measurement, not current planet truth. The current rule is in
`standing_rulings.md` §Direct Sun — one model, a pure function of geometry.

## Map representation

The 2026-09-07 Scald ruling distinguished the perched ocean in the fiction from
the below-zero altitude required to draw an ocean in RimWorld. The painted
river direction was also constrained by the engine. A rendered representation
was not evidence that the fiction had changed.

## Geometry exploration

2026-10-24: "You can explore these geometric requirements without the game being up.
Write python to explore these arrangements rather than slowly waste time during the game,
solve the problem completely, then implement, ok?"
The note's universal requirement to sweep all geometry and plot every region was
the Conductor's extension, not these words. Current simulation and test selection
rules remain in `standing_rulings.md` and the CHARTER.

## Campaign bridge record

The 2026-10-10 card kept bridge authoring available during campaign play and
removed monitoring/debug cost. Its performance allowance and the old full-list
count were session evidence, not current operational settings. The same card
accepted recording and removing harmless visitors without unnecessary repeats.

## Old dashboard hub

The historical hub URL was
`https://claude.ai/code/artifact/ec893765-f01c-4cd8-a0b2-58e5b0bf2257`.
Its per-tab data contract used `generatedAt` and a source fingerprint. The old
Codex/Gemini spend and provider restrictions in that note do not describe today's
account plan. The current page inventory is `src/RimMandrake/Utils/pages_index.py`.

## Static status pages

The recorded mod page was `D:\ClaudeWork\rimmandrake\conductor\MATURATION_NOW.md`;
the fleet page was Augur's `D:\ClaudeWork\augur\dashboard\FLEET_NOW.md`.
RimMandrake's former FLEET_NOW.html and RELENTLESS_NOW.md were removed.
The present inventory is `src/RimMandrake/Utils/pages_index.py`.

## Subscription transports

The original note corrected two false conclusions that a consumer subscription
could not support a scripted workflow. First-party CLIs supplied routes that an
API-credit comparison missed. Old product quotas and availability in that note
were not remeasured and do not decide today's provider choice.

## Empire identity

2026-08-28: "Our Star Wars empire IS the re-skinned Empire."
The note distinguished vanilla Royalty's `Empire` faction from
`OuterRim_GalacticEmpire`, and distinguished excluding that faction from removing
the donor mod. The authored decisions are in `infrastructure/state/canon.yml`.

## Old mod priority

The 2026-10-11 GimmeSomeSlack/FlowWorks priority was a dated focus instruction.
Current work order comes from the control store and ledger.
The memory no longer supplies an independent scheduling priority.

## Local image generation record

The 2026-09-05 local hardware graphics exploration was stopped. At that time,
ComfyUI, its environment, weights and nodes were downloaded but no render had
been proven. This page neither restarts the work nor turns an old session stop
into an indefinite hold. Current stops are read through `control.py hook`.

## SteveDesktop provider record

2026-12-23: "I also note Guardian has low CPU load, so it has room to do more. We
should do more. Remember we have Gemini too. If Gemini isn't installed on Guardian,
it should be made to be."
agy (Gemini, and its Claude models) is installed and signed in on Guardian (the
machine's old name: SteveDesktop) from 2026-12-23, on the same account as Archmagi.
These words replace the user's order of 2026-12-02 that kept SteveDesktop for Codex.
Current routing uses `infrastructure/agents/Agent_Policy.md` and the router, subject
to recorded stops.

## Debug-save conversion

2026-11-08: "There is no old saved loose ash... don't maintain code that converts
previous debug versions. There are no official savegames yet."
The source concerned debug-version compatibility. Present save protection is
defined in `standing_rulings.md` §Nobody plays during development; only the canonical world saves are protected.

## Collateral changes

Two 2026-08-26 coastal mutators passed their own checks while displacing protected
island and oasis tiles. A separate checklist passed an overwrite of tuned combat
weights. The lesson was to inspect the losses as well as the intended gains.
The CHARTER's evidence and test-strictness rules govern present verification.

## Worldmap document sitting

2026-08-25: "at the end of worldmap creation we need to update the canonical docs
thoroughly through interaction with you and I."
This records the requested joint sitting; this consolidation did not perform it
or declare that the owed work was complete. Open-work authority is the rimflow
ledger, not this historical record.
