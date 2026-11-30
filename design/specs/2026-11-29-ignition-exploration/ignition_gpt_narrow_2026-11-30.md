# Ignition: the GPT critique of the narrowed plan (2026-11-30)

The owner narrowed the Ignition concept on 2026-11-30 (`design/pre_design_concepts/ignition.md`, section "Settled by him
on 2026-11-30"). His order of 2026-11-29: "Use GPT to critique, improve and review our plans as you go." The Conductor
asked GPT (through `gpt_consult.py`, at 7:17 AM PST) for the smallest first version, its three largest risks with the
cheapest experiment for each, gas in pipes, one chimney rule, and contradictions. The answer is below, word for word.
It decides nothing.

- Build the Whole Fire in narrow releases. The first release must prove a fight the player can win, with smoke that changes their decisions.
- Build 1: one wind reading, with a standalone fallback and support for another provider’s current direction and strength. Show an arrow; embed no planetary rules.
- Build 2: retain vanilla fire objects and firefighting jobs. Wind strengthens downwind spread; flanks advance slower; calm removes that boost. Fuel exhaustion, rain, beating and foam still work.
- Apply this to every vanilla fire. Add smoke emissions to tended hearths too; “every fire changes” must include the indoor campfire.
- Build 3: visibly lean flames and carry smoke downwind. New emissions follow a turn immediately; existing smoke travels onward rather than swivelling around its source.
- Use a few fuel smoke profiles. Show harmful exposure at pawn height distinctly from the tall column; a towering plume need not poison everything underneath.
- Build 4: coughing and eye irritation, then dangerous exposure, collapse and possible death. Warning letters must leave enough time to escape.
- Make gas masks meaningfully reduce exposure. Avoid filter durability, cartridges and a new equipment ladder.
- Build 5: exposed pawns interrupt ordinary work and retreat toward reachable cleaner air. Scatter means escape, with a short commitment that prevents constant job switching.
- Build 6: prove cleared fuel breaks, ordinary suppression and manual ignition. Move the tossed flame into Ignition; basic defence must work without FlowWorks.
- Build 7: add one standalone gas vent with visible advance signs, lethal exposure warnings, a cap and a controlled flare. No imported Cauldron or Pyrelands content is required.
- Add the simple chimney rule below. Then demonstrate the same barn threatened in calm, strong wind and a wind turn.
- Out initially: long-range ember spotting, new dryness simulation, wet-line persistence, automatic burn crews, room layers, crawling, permanent injuries, ash storms and industrial crafts.
- Oxygen, back-draught and flashover stay out. Ash ownership belongs to Ignition’s eventual scope; ash engineering need not delay this release.
- Keep Pyrelands intact until replacements pass its inherited checks. Coordinate FlowWorks’ dependency and toss handover in its next release.

- Risk 1: faster fire plus fleeing firefighters makes every defence collapse. A spectacular losing simulator does not deliver “fire you can fight.”
- Cheapest test: one grass strip, barn, cleared break and ordinary crew; repeat the same ignition in calm, wind and a turn. Prepared defence must succeed with manageable intervention.
- Risk 2: the plume misleads, or escape AI turns warned danger into unavoidable deaths.
- Cheapest test: one plume beside a wall and doorway; masked and unmasked pawns working, sleeping and retreating. Display exposure underneath the art; test a blocked exit. Reject unsafe retreat choices and warnings arriving too late.
- Risk 3: all-fire smoke and repeated escape searches become expensive during the exact disaster they must handle.
- Cheapest test: crude graphics, a large burn and many pawns at fast speed, including another loaded map. Measure simulation time, rendering and path-search spikes before polishing.

- Gas pipes: leave them out of the first release. Atmospheric gas already supplies danger, mitigation and spectacle.
- A cheap later form is plausible: one gas kind carried as counted units through existing FlowWorks pipes and tanks.
- It qualifies as cheap only if the existing transport already supports it without changes to pressure, compression, temperature, pipe sizing or network solving.
- First experiment: vent → existing pipe → existing tank → flare. Confirm extraction, storage, delivery and save/load preserve quantities. Stop if this requires a new transport model.
- FlowWorks owns transport; Ignition owns atmospheric release, exposure and burning. Ignition must never require FlowWorks.
- Use existing science-fiction utility infrastructure and sealed storage. New brass fittings, gauges, gas lamps and boiler industries are unnecessary.
- Without pipes, players lose moving vent fuel elsewhere, banking it and feeding remote consumers or deliberate releases. They retain capping, local flaring and the tactical gas cloud.
- Until there is a worthwhile remote consumer, pipes mostly add infrastructure to a problem the cap and flare already solve.

- Chimney rule: give rooms modest passive smoke clearance, enough for one ordinary wood campfire in a normal room; a working chimney adds substantial clearance.
- Sustained multiple hearths, dirty fuels or an uncontrolled fire exceed that allowance. Smoke then accumulates visibly before becoming dangerous.
- This gives chimneys capacity and safety value without making every existing indoor campfire a mandatory retrofit. Use one room smoke value; no draught simulation is needed.

- No unavoidable contradiction exists among the narrowed decisions.
- Standalone Ignition and FlowWorks requiring Ignition agree: the dependency runs one way. Requiring FlowWorks for basic suppression or gas would break that promise.
- “Every vanilla fire changes” and “nothing leaves Pyrelands yet” create a transition hazard: two spread or smoke systems could run together. Establish one active owner before enabling them together.
- “Calmed by calm” concerns fire spread; calm can still make smoke linger. Explain that distinction visibly.
- Lethal exposure and scattering coexist only if escape precedes incapacitation and warnings provide usable time.
- Whole Fire describes ownership and eventual scope. Treating it as a requirement to ship every explored feature together would contradict the narrowed first-version intent.
