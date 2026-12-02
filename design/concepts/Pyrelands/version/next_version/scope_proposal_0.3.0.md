# Pyrelands 0.3.0 scope proposal

**His answer (about 9:53 PM PST 2026-11-30, ledger `OWNER:1796104415515303327`):** *"For Pyrelands, most of what the next
wave was going to be was about fire and wind, and that all seems like it belongs in Ignition now."* Pyrelands 0.3.0 is
not opened. The blocks of this page about fire, wind, smoke and ash (the upwind Burn, fire that grows in the wind, smoke
that the player can see and avoid, the ash storm) are input to the design of Ignition
(`design/pre_design_concepts/ignition.md`). The entries of this page that are not about fire and wind stay on the
next-version list of Pyrelands. His earlier ruling still binds: nothing leaves Pyrelands until Ignition is a sound home.

## Your decisions

- **Should this version make the burn a danger the player can see and act on?** Yes. Take the upwind Burn fix, fire tuning, visible smoke, and the ash storm together.\
  You gain a fire worth watching and preparing for. This costs a fire tuning pass and a live walk.
- **Should Pyrelands add local smoke while Ignition builds the shared air?** Yes. Show smoke weather and harmful grass-fire plumes on the conditions Pyrelands already serves.\
  You gain smoke you can see and avoid now. This costs drawing work and a small exposure rule that Ignition can inherit.
- **How much should the ash storm bury?** Take deep cover over open paths and loose supplies. Sweeping the ash should uncover supplies.\
  You gain a storm that changes the yard and gives you a way to clear it. This costs cover art and a check that supplies survive a reload.

## The version I recommend

- A small grass fire grows downwind into a front through standing grass.
- The Burn starts upwind and walks in from the edge.
- Smoke banks cross the screen during Choking smoke. Grass fires send up plumes that colonists can avoid.
- An ash storm covers paths and buries exposed supplies. Colonists can sweep the supplies clear.

The owner passed the current version. [Pass record](../passes/0.2.0.json) [VERSION.json](../VERSION.json)

The proposed version number follows the scope brief and the next-version ticket list. It awaits your recorded answer before it opens and its bars lock. [Next-version ticket list](tickets.md)

## Problems

### The Burn starts upwind

- **IN** A player who gets “The Burn is coming” can look upwind and see the front come in. It uses the wind at ignition and starts in burnable grass near the upwind edge. If that edge lacks a safe ignition site, the event waits. In calm air, it can use any edge with fuel. The letter points to the fire that actually took. Medium. The starting edge, fuel, and warning must agree at every wind angle. Needs only Pyrelands' current wind read. Take it because the owner watched the front go out on arrival. [Walk finding](README.md#L130)

  > It appeared at the edge of the map correctly. But it immediately was extinguished because the wind was blowing against it. So the Burn event needs to read the wind and have it approach from upwind or else it's a non-event, as a next version issue.

  `TryFindOrigin` can pick grass anywhere on the map. `IgniteLine` already turns the line across the wind. Apply the edge rule to the scheduled Burn. [PyrelandsFireFront.cs](../../../../../src/RimMandrake/Pyrelands/Source/PyrelandsFireFront.cs)

### Firefoam sprayer

- **IN** An automatic foam shot stops during aim when the player turns automatic foam off. Manual use still works. Small. Cancel the pending automatic shot through the sprayer's aim rule. Needs no other mod. The setting currently stops new casts and can leave a cast in progress. [Polish](../polish.md#L84)
- **IN** Keep a sleeping pawn from firing the automatic sprayer. Address the nearby code and settings nits when changing the automatic shot. Small. The current gate checks downed pawns and misses sleep. Needs no other mod. [Polish](../polish.md#L59)
- **IN** Tell the player that a shield belt blocks the sprayer. Its description omits the rule. Small. This needs text and the existing game rule. [Polish](../polish.md#L58)
- **DROPPED** A pawn can still step off a burning cell during a cooldown. This is the intended fire safety rule. [Polish](../polish.md#L57)

### The furnace-beast size setting

- **IN** Mod Settings says that changing giant size on restart also changes existing furnace-beasts. Small. Correct the text to match the shared animal definition. Needs no other mod. The current tooltip promises that existing beasts keep their size. [Polish](../polish.md#L82)

### Roofed grass that wilts and leaves dead grass

- **DROPPED** The old wilt redesign is complete. The grass now wilts and leaves dead grass. The owner saw it at his walk. [Old block](README.md#L35) [Filing](README.md#L38) [Earlier sort](README.md#L40) [Wither code](../../../../../src/RimMandrake/Pyrelands/Source/CompWithersUnderRoof.cs)
- **DROPPED** The old roofed grass exception is fixed. The wither now queues death outside the plant's own tick. [Old problem](README.md#L42) [Filing](README.md#L45) [Earlier sort](README.md#L47) [Wither code](../../../../../src/RimMandrake/Pyrelands/Source/CompWithersUnderRoof.cs)

> the grass just suddenly all dies at the same time. Kinda weird. And it doesn't turn into dead grass, just... barren nothing. You can't see grass health, so it was quite abrupt.

> But for this version, that's a pass.

## Divergent changes

### Smoke you can see and avoid

- **IN** Smoke banks move across the screen during Choking smoke. Roofs still shelter colonists from that weather. Outdoor grass fires show plumes that lean with the wind. The ground under thick smoke shows where a colonist can gain smoke in the lungs. A colonist can step clear, shelter under a roof, or wear a gas mask. Large. The plume needs a visible footprint that matches its harm. Needs no new mod. Use the existing exposure rule and wind read. Take this because the walked build applied smoke in the lungs without a visible warning. [Walk finding and RIMMANDRAKE_CENSUS_SMOKE_EVERY_PLACE_BEFORE_ENTITY_DESIGN](README.md#L133)

  > the next version must richly engage smoke. We need it all over. Tar in FlowWorks needs to produce smoke when it burns. Terrain fires should as well, with smoke plumes you don't want to breathe. Ambient smoke enters the screen during events like Choking smoke. So smoke as an entity needs to enter the game. I suspect it's all part of FlowWorks myself

  Use the existing front to supply plume sources. Smoke rises in place in calm air. Wind moves it over open ground. Let exposure fall when smoke thins or the fire goes out. Group plumes from adjacent fires and update only near active sources. The same footprint drives the picture and the dose. Keep weather and plume exposure under the same lung condition. Use the stronger exposure where they overlap. This keeps a roof useful until the shared indoor air rules arrive. The current weather rides a tinted fog layer and already applies a lung condition outdoors. [Smoke census](../../../../specs/2026-11-29-smoke-entity/census.md)
- **DROPPED** Building the original Choking smoke weather is complete. The weather rolls and applies its dose in the passed version. The visible smoke block above gives it a new look. [Old block](README.md#L21) [RIMMANDRAKE_BUILD_PYRE_SMOKE_WEATHER_ONLY_LONGSHADE_HAS_ONE](README.md#L23) [Deferral](README.md#L24) [Earlier sort](README.md#L26) [Weather definition](../../../../../src/RimMandrake/Pyrelands/Defs/WeatherDefs/Smoke.xml)

> the choking smoke that sometimes comes as its own weather

### An ash storm that buries the yard

- **IN** Wind drives thick ash across the map. Ash builds deep enough to cover paths and bury loose supplies outdoors. A mound marks buried supplies, and sweeping uncovers them. Roofed ground stays clear of falling ash. Medium. Extend existing ash depth, cover, and clearing with a storm weather and a readable buried state. It needs Odyssey's sand depth and Moving Dunes' buried cache, already in Baroque Biomes. Take it because the owner asked to see the land disappear under ash. [Walk finding](README.md#L140)

  > Next version I'd also like to watch an ash storm bury everything like snow.

  The storm adds ash to open ground that can hold it. Deep ash slows travel. Sweeping and black rain remove it. Use the ash depth already saved on the map to recover cover after a load. Let the buried cache hold supplies until the ash clears. Ordinary ash fall leaves standing grass readable (`grass_still_seen_under_ash` stays true for ordinary ash); under his 2026-12-01 ruling (`HIS-3`: *"3) Yes, it BEGINS to bury plants like water. Only very small plants get covered, or very deep ash."*), ash rises like water and covers only very small plants or low plants under very deep ash. Tall structures and pawns stay visible. Which grid and cover layer ash uses (shared `SandGrid` with a sand/ash ledger vs. Ignition's own ash grid) remains open between the two census readings, leaning toward one rising level that covers things like water; leave maps without ash idle. [Smoke and ash study](../../../../specs/2026-11-29-smoke-entity/census.md#7-the-ash-storm) [Ash code](../../../../../src/RimMandrake/Pyrelands/Source/PyrelandsAshSand.cs) [Buried cache](../../../../../src/RimMandrake/MovingDunes/Source/Thing_BuriedCache.cs) [Baroque Biomes package](../../../../../src/RimMandrake/Biomes.compose.json)

### Shared fire, smoke, and ash

- **LATER** Ignition gives the player the same wind, fire, smoke, and ash rules wherever their sources exist. Every vanilla fire will respond to wind and produce smoke. Large. It needs a working mod with its own build, saves, bars, and tests. Its move needs a Pyrelands scope decision after that proof. [Ignition ruling and boundary](../../../../pre_design_concepts/ignition.md)

  > Agreed, nothing leaves Pyrelands until there's a sound home to leave TO with its own infrastructure (and to inherit its testing bars, etc.).

  | Mechanic kept in Pyrelands for the passed version and this proposal | Later home |
  | --- | --- |
  | Wind-driven ground fire, fuel, ignition, carry and flank spread, and ember handling | Ignition owns the common fire and wind rules. |
  | Front tracking, burn history, and fire attribution | Ignition owns the common reads. Pyrelands declares its fire clock and the odds of a standing burn. |
  | Fire sense, the automatic firefoam path, and the firefoam sprayer | Ignition owns the common fire responses and the sprayer. FlowWorks keeps liquid delivery. |
  | Choking smoke dose, smoke in the lungs, plumes, and smoke drawing | Ignition owns the shared air, exposure, and drawing. Pyrelands declares the smoke weather and its source. |
  | Loose ash from fire and weather, ash buildup, drift, cover, dust, clearing, and rain wash | Ignition owns the ash rules and drawing. Pyrelands declares its ash weather and black rain. |
  | Fresh-burn soil bonus | Ignition owns the common burn history and bonus. Pyrelands keeps deep ash terrain and its watered fertility. |

  Pyrelands keeps its grass, scorch-fruit, animals, terrain, weather definitions and odds, and map generation. Its animals and scorch-fruit later read Ignition's fire signals. Moving Dunes keeps its burial engine. Creature Behaviors keeps tracks. Move the approved pictures with their code. Preserve saved names and state. Carry each moved bar and test into Ignition. Run a joint walk for the experiences the move touches. [Ownership by mechanic](../../../../specs/2026-11-29-ignition-exploration/ignition_boundary_table.md)

- **LATER** Burning tar gives off choking smoke. Large. FlowWorks owns the liquid fire and will require Ignition for the shared air. The tossed flame also moves to Ignition under the owner's ruling. Wait for their versions. [Ignition ruling](../../../../pre_design_concepts/ignition.md)

### Water, rites, and travel

- **LATER** Heavy rain fills open tanks and dug moats. Medium in FlowWorks. It needs FlowWorks to collect rain and move the water. Black rain already counts as rain. The owner gave rain collection to FlowWorks. [Old block](README.md#L14) [RIMMANDRAKE_BUILD_BLACK_RAIN_FILLS_MOATS_TANKS_STAY_DRY](README.md#L16) [Deferral](README.md#L17) [Earlier sort](README.md#L19)

  > a rare chance to fill your moat against the fire and fill your water tanks

  > Filling a moat is soundly a flowworks ticket not a pyrelands ticket. It should fill precisely the same as any heavy rain so there’s no special pyrelands code except to make sure they black rain is treated as rain in terms of making ground water and that the biomes are configured correctly for ground water level and porosity and other parameters like evaporation. Still all flowworks.

  [His scope answer](scope_proposal_0.2.0.md)
- **LATER** The Deep Desert Tribes can visit, harvest, defend fruit, trade, and take their share. Large. Their own mod needs a faction design and a walk. Their live Fire clock check waits with them. [His scope answer](../VERSION.json)

  > We are not ready to do faction work yet. The tribes sleep until we start faction work much later.

  > But then the Deep Tribes come: learning to watch rather than confront. Offer trade and leave them their share, and you'll be ok.

  [His trade words](scope_proposal_0.2.0.md)
- **LATER** A colonist can perform the Struck Glass rite. Medium. It needs the Rites mod to restore the cut rite. Wait with the other rites of the Nine. [Previous scope](scope_proposal_0.2.0.md)

  > Struck Glass. Make a ~ring of the lightning glass, and then during any lightning storm step on them violently to break them.

- **LATER** A colonist can burn a field for the fresh-burn soil bonus. Medium. It needs a burn order and a way to hold the edge. Wait for that design. [Previous scope](scope_proposal_0.2.0.md)
- **LATER** A furnace-beast keeps a caravan warm. Large. It needs a world-map warmth rule. Keep the owner's deferral. [Previous scope](scope_proposal_0.2.0.md)

> Keep all three later

- **DROPPED** The cut firebreak floor, lightning breakers, and fulgurite stay cut. The current cut check guards that decision. [Previous scope](scope_proposal_0.2.0.md) [Current test table](../test_table.md)

> Drop both

## Work that adds no bar

### Fire that grows in the wind

- **IN** A player sees a small fire gain ground downwind through dry standing grass. Medium. Tune the existing pace, then keep the front narrow and its brakes useful. Needs no other mod. Take this as polish, as the owner asked. [Walk finding](README.md#L126)

  > the fire is still lethargic and unimpressive. It burns out rather than growing, as though the grass is not very flammable. That's a polish adjustment and does not fail this run, it is a polish item. The note would be that fire should expand rather than contract on its own in the direction of the wind.

  Spent fuel, bare or paved ground, and firefighting stop the line. Black rain can put it out. Keep the existing checks on direction and width. Read the growth of a small unmanaged fire on a fresh map. This tunes the existing fire bar. [Current fire bar and tests](../test_table.md)
- **DROPPED** The old faster-fire build already shipped. The proposed wind tuning above follows the new walk. [Old block](README.md#L28) [Filing](README.md#L31) [Earlier sort](README.md#L33)

> The fire barely catches, to be honest. I had expected faster spread.

> Yes, slow fire is a pass for this version, next version puts more aggressive fire.

### Storm and fire checks

These small checks use the existing ash and fire scenes. They add no feature or mod dependency.

- **IN** In the first game visit, run `P_mapgen_log`, `sc_grass_seen_under_ash`, and `sc_smoke_weather_chokes`. Small. Reuse short checks on the Pyrelands list with the walked ash-cover fix. Record the map generation log and check grass and smoke again. [Walk follow-up](README.md#L142) [Walked build](../passes/0.2.0.json)
- **DROPPED** Black rain already has a matched clear-sky ash control. The current sky check reloads the site for each patch and compares the wash. [RIMMANDRAKE_SHARPEN_BLACK_RAIN_CONTROL_AGAINST_DRY_ASH_WEAR](../polish.md#L5)
- **IN** A failed ash placement should leave the rain check unmeasured. `wash_verdict` still treats missing rain-side ash as a failed wash. Check staging before reading the wash. [Polish](../polish.md#L96)
- **IN** Check the richer shore ring on a site with a pond. Read the ground along the shore. Show the check fail when the ring is missing. [Polish](../polish.md#L52)
- **IN** Check that the Burn's off control reads every setting before changing it. Stop if the read fails. The present restore can put back a false value. [Polish](../polish.md#L101)
- **IN** Check for complete thing lists in the short fire and ash scenes. A truncated read currently can lower their counts. [Polish](../polish.md#L105)
- **DROPPED** The old opening-front probe depends on a retired save. The scheduled Burn gets its own short test. [Polish](../polish.md#L40)
- **DROPPED** The old ash ground scene uses sky glow for a change drawn in sky colour. Keep the short fire dust and pond checks. [Polish](../polish.md#L34)
- **DROPPED** The test sky starts clear by design. The sky scenes force the weather they read. [Polish](../polish.md#L69)
- **DROPPED** The vanilla rain control already has a same-site replacement with Pyrelands switched off. [Polish](../polish.md#L47)
- **DROPPED** The ordinary rain name list has a live check in `sc_no_rain`. Keep that check. [Polish](../polish.md#L62)
- **DROPPED** The old wind fault note already points to live callers. Keep the current short wind scenes. [Polish](../polish.md#L27)
- **DROPPED** The old wind caller ticket duplicates the live checks. Test changed code through the new Burn scene. [Polish](../polish.md#L63)
- **DROPPED** A stray attached fire in the old probe can only spoil its off control. The fire journal now identifies stray igniters. [Polish](../polish.md#L49)
- **DROPPED** The old smoulder-size mismatch had no observed effect on the burn. Check the changed fire against the shipped code. [Polish](../polish.md#L50)
- **IN** Include diagonal flanks, reloads, and the warning cone when tuning fire. Compare rain calls after tuning. The old note names live and model edges. [Polish](../polish.md#L72)
- **IN** Fix the stale fire carry comment and duplicate kernel summaries in the fire files touched by the tuning. [Polish](../polish.md#L73)
- **IN** Update the boot line to describe the current fire carry. It still says a fire lights one cell. [Polish](../polish.md#L74)
- **IN** Fix the gate-off probe text when touching the fire kernel. The roster toggle no longer controls mechanics. [Polish](../polish.md#L107)
- **DROPPED** The probe's missing `stamps` comment does not affect readers. They read keys by name. [Polish](../polish.md#L106)

### Grass, soil, and field checks

The fertility slider is a small settings change. The checks here use the existing grass and soil scenes.

- **LATER** Tune how green the old scar looks if play shows slow recovery. The existing growth bar passed. The owner also saw the growth pass. [RIMMANDRAKE_TUNE_PYRE_REGREEN_TOWARD_NEARLY_ALL_GREEN](../polish.md#L12)

  > A week-old scar is about 60% green, inside his card thresholds; nearly-all-green is playtest tuning

  [Original advisory as filed](../polish.md)
- **IN** Keep the watered-ash slider at or above the dry setting. The settings screen still allows the reverse. Small. Keep the existing fertility cap and explain it if the player reaches it. Needs no other mod. [Polish](../polish.md#L56)
- **LATER** Read the fresh-burn control pad before its long run. The current check can waste a visit when staging fails. Take it when that soil check next runs. [Polish](../polish.md#L85)
- **LATER** Validate the fresh-burn bonus probe value before deciding whether it has faded. Take it when the bonus scene next runs. [Polish](../polish.md#L99)
- **LATER** Treat a missing wet-roots inspect read as unmeasured. Take it with the wet-roots scene. [Polish](../polish.md#L100)
- **DROPPED** The old fertility probe note names polluted and built-over cells outside its staging. The soil bar has its own controls. [Polish](../polish.md#L64)
- **DROPPED** A natural-water burst belongs to Explosive Growth. Its burst code owns that trigger. [Polish](../polish.md#L83)
- **DROPPED** The old roofed grass test is out of the table. The wither scene now checks the visible change. [Polish](../polish.md#L35)
- **DROPPED** The unverified roof and grass staging is in the retired `roof_withers` scene. Use `sc_roofed_grass_declines`. [Polish](../polish.md#L104)
- **LATER** Check wither pictures for prefix names if the grass art changes. Current names avoid the collision. [Polish](../polish.md#L89)
- **LATER** Check canvas margins when the wither generator next changes. The existing edge touch shows no measured defect in play. [Polish](../polish.md#L90)
- **LATER** The duplicate Quickgrass picture is part of the art the owner kept. Replacing it needs his choice when that art comes up. [Polish](../polish.md#L91)

### Fire-hawks, herds, and the furnace-beast

These animal checks are small. Each can use the existing scene for that animal.

- **LATER** Check that a fire-hawk chooses the larger reachable fuel patch. `sc_firehawk` still reads the carry. Take it when the hawk changes. [RIMMANDRAKE_TEST_FIREHAWK_PICKS_LARGEST_FUEL](../polish.md#L18)
- **LATER** Let a fire-hawk choose an unfoamed edge within a patch. The present search can reject a patch after checking its best cell. Medium. It needs the hawk's search and a foam control. Wait for a hawk pass. [Polish](../polish.md#L78)
- **LATER** Check that a dropped ember lights its target. The job records whether it lit. The scene still needs to use that read. [Polish](../polish.md#L79)
- **LATER** Let a wild ullai get its own follow-burn job in the herd check. The scene sends that job directly. Wait for herd work. [Polish](../polish.md#L80)
- **LATER** Read the furnace-beast's warmth sign through the colonist's inspect pane. The present scene calls the sign helper. Wait for furnace work. [Polish](../polish.md#L81)
- **LATER** Add the existing burrow order test as support when the ashwallow test table next changes. The planned caller check can also test dive priority. [Polish](../polish.md#L55)
- **LATER** Check the optional Huge Things guard when touching the furnace definitions. The guard is correct and the test omits its ID. [Polish](../polish.md#L71)
- **DROPPED** Keep the ullai art the owner approved. The art record asks for no change. [Polish](../polish.md#L86)

> They should not be brought up again.

- **DROPPED** The rubble appearance came from the game's zoomed-out silhouettes. A closer walk image already shows the animal. [Polish](../polish.md#L60)
- **DROPPED** The herd scene already reads movement by position. The old empty capture decides no bar. [Polish](../polish.md#L70)
- **DROPPED** The anchorless herd already avoids live fire by its path rule. The existing herd check passed. [Polish](../polish.md#L67)
- **DROPPED** Use the settings sweep for the giant switch. The removed live control read a private method. [Polish](../polish.md#L44)
- **DROPPED** The old giant scene lost its control. The furnace and ullai scenes now decide the relevant bars. [Polish](../polish.md#L39)
- **DROPPED** The old bed comparison lost its muffalo. Run the existing warmth scene for warmth. [Polish](../polish.md#L37)
- **DROPPED** The old hide bank scene decides no bar and lacks a usable control. [Polish](../polish.md#L38)
- **DROPPED** The refused cooking bill affects the retired hide bank scene. [Polish](../polish.md#L103)
- **DROPPED** The old herd thirst check left the table. Its gate-off map lacks its read tool. [Polish](../polish.md#L36)
- **DROPPED** A missing animal can spoil the retired walk thirst row. The current short walk omits it. [Polish](../polish.md#L98)

### Flamefang venom check

- **IN** Repair the venom scene before it next decides a bar. Medium. Its wait can count a second bite as a venom death. Keep the biter away after the bite. Read the cause of death. Start the tend clock when the venom condition shows treatment. Name the biter's job when a bite never lands. Needs the existing game test tools. Prove the death read offline, then run the short scene and its wrong-patient control. [RIMMANDRAKE_REPAIR_PYRE_VENOM_SCENE_MISREADS_DEATH_AND_TEND](tickets.md#L5)
- **IN** Fold the old wait-out death finding into that repair. Mark a proven venom death as a failure and an unrelated death as unmeasured. [Polish](../polish.md#L51)
- **DROPPED** The venom dose test already holds the shipped reading. A change to bite power can measure a fresh dose then. [Polish](../polish.md#L53)
- **DROPPED** The removed immunity control adds no claim to the shorter scene. The scene reads the venom condition and dose. [Polish](../polish.md#L45)

### Short scenes and old records

These small changes keep the current short scenes useful. Any game check uses the existing Pyrelands mod list.

- **IN** Eat-before-fire-duty still needs a fire-capable test colonist. Check the work priority read. Prove the assertion in the short fire-sense scene. [Polish](../polish.md#L97)
- **LATER** Give the active fire-sense scene its own clean log read when that scene changes. The startup log is a separate check. [Polish](../polish.md#L76)
- **IN** Finish the specified caller checks for hunger, stepping away from fire, and burrow priority. Their scripts are absent. Small. Use the existing real-types pilot and run the changed caller paths. The wet-roots and furnace heat-cap checks can wait with those mechanics. [Caller checks](README.md#L63) [Pilot decision](README.md#L71) [Earlier sort](README.md#L73)
- **LATER** Retire the old season walk chain and its bed test when cleaning the test file. They no longer decide a bar. [Polish](../polish.md#L75)
- **DROPPED** The season walk now names the small list. Its old duration hint decides no bar. Keep the short scenes. [Polish](../polish.md#L77) [Recorded cut](../bars.md)
- **DROPPED** An unread bed-fire list is a flaw in the retired walk row. No current bar uses that row. [Polish](../polish.md#L102)
- **DROPPED** The full-list test already left the table. Integration will decide full-list testing. [Polish](../polish.md#L88)
- **LATER** Group short checks that can share a site when a new runner needs it. Shared weather and letter state must stay independent. [Polish](../polish.md#L87)
- **LATER** The old review script still has paved stations. Clean them up if that script is used again. [Polish](../polish.md#L68)
- **DROPPED** Removed controls already have deciders or cannot stage on this list. Keep the last sound check for each claim. [Polish](../polish.md#L41)
- **DROPPED** The population scene counts its own animals. The plant allowlist has its own offline test. [Polish](../polish.md#L42)
- **DROPPED** The check for unpainted vanilla ruins adds no claim. The Pyrelands ruins check reads the scorch paint. [Polish](../polish.md#L43)
- **DROPPED** The herd and ash gate-off controls belong to scenes that left the table. [Polish](../polish.md#L46)
- **DROPPED** The removed captures had no subject. The definitions and the map scenes already have their own reads. [Polish](../polish.md#L48)
- **LATER** A missing ruins reading should be unmeasured. Fix that reading when touching the ruins check. [Polish](../polish.md#L95)
- **DROPPED** The current About text makes no world placement promise. The word-list note describes a possible future text change. [Polish](../polish.md#L28)
- **DROPPED** Dead firebreak constants alone give the player nothing. Keep the test of definitions, text, and settings. [Polish](../polish.md#L54)
- **DROPPED** The old four-fault item leaves only dead constants outside the cut check. They do not restore a feature. [Polish](../polish.md#L65)
- **DROPPED** The conversion removed the donor grasslands biome gate. The shared gate reads Mod enabled. [Polish](../polish.md#L66)
- **DROPPED** Pyrelands already received covered status under the calibrated brief. [Old coverage block](README.md#L7) [Owner card](README.md#L10) [Earlier sort](README.md#L12)
- **LATER** The Flea warning has no confirmed caller in Pyrelands. Trace it only if it returns on the small list. The FlowWorks swim read remains a candidate. [Old warning](README.md#L49) [Filing](README.md#L52) [Earlier sort](README.md#L54)
- **DROPPED** CrackedLands guards the optional framework. The Jawa budget belongs to UtinniPatches. The current small-list startup check passed. [Old startup block](README.md#L56) [Filing](README.md#L59) [Earlier sort](README.md#L61) [Game visit summary](../in_game/visit_1/SUMMARY.md)
- **DROPPED** The earlier proposal summary is a record of the decision before that version opened. [Proposal history](README.md#L75)
- **DROPPED** The opening summary records the owner's prior scope. The passed work stays in the pass record. [Opening history](README.md#L95)
- **DROPPED** The live verdict is a record. The walk findings each have a recommendation above. [Walk history](README.md#L120)

> The core mechanics are all a pass. There is polishing needed on tunable parameters and visual effects. That should not hold up this mod's advancement.

### Other tickets that name Pyrelands

The open home report shows no `mod:Pyrelands` rows. The folded ledger also holds mod work that the report excludes. These recommendations use the ticket title and its current code or design. The IDs identify the tickets for the Conductor.

- **IN** The richer shore ring gets the pond check above. The shore generator still places rich soil. The ash ground bar still names it. `RIMMANDRAKE_STAGE_PYRE_POND_SO_SHORE_RING_CLAUSE_GETS_A_READING`
- **LATER** The Tribes trade and leave with their share. This needs their own economy design when faction work starts. `RIMMANDRAKE_BUILD_DEEP_TRIBES_TRADE_CODE_SAYS_NO_TRADE`
- **LATER** The Fire clock's Tribes check waits for their mod. The raid and harvest callers already read the switch. `FIRE_CLOCK_FIX_RAIDS_IGNORE_THE_SWITCH`
- **LATER** The rite harvest capacity and safe route check waits for faction work. The old fix has a built ledger state. `RITE_HARVEST_FIX_PICKS_PAST_FULL`
- **LATER** The Struck Glass rite waits with the rites of the Nine. The record defers it. `PYRELANDS_STRUCK_GLASS_RITE_BUILD_1`
- **LATER** The player can see steam over rivers once FlowWorks proves its built effect. Medium to prove and tune across the water and sky. The Pyrelands site check waits for that proof. `RIVER_STEAM_ANIMATION_1` and `RIVER_STEAM_BUILD_PYRELANDS_SWEEP_SITE`

  > could we add animated steam rising from the river? That is an amazing idea, file a ticket on that alone!

  [His steam words](scope_proposal_0.2.0.md)
- **DROPPED** Wind fire shared by all biomes belongs to Ignition under the new ruling. The old Baroque Biomes design ticket has the wrong home. `RIMMANDRAKE_GENERALIZE_WIND_FIRE_ALL_BAROQUE_BIOMES_NEXT_VERSION`
- **DROPPED** The feather has its own picture and the owner passed it. `RIMMANDRAKE_JUDGE_PYRE_POST_SHEET_ART_CRESTFEATHER_A_HORN`
- **DROPPED** The grasses now show through ordinary ash. The owner saw them on the fixed build. `RIMMANDRAKE_SHOW_PYRE_GRASS_UNDER_ASH_COVER_COUNTED_UNSEEN`
- **DROPPED** The Gizka sheet display needs the art sheet tools and the animal's own art home. It adds no Pyrelands feature. `GIZKA_SHEET_FIX_ALTERNATE_SHOWN_AS_RENDER`
- **DROPPED** The other biomes' definition names are separate work. The ticket cites Pyrelands as a precedent. `BIOME_DEFNAME_MIGRATION_WAVE_1`
- **DROPPED** Acceptance visit six belongs to the passed version. The pass record replaces that old launch. `RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_ACCEPTANCE_VISIT_SIX`
- **DROPPED** The original locked build and proof are complete. The current version passed. `RIMMANDRAKE_FINISH_PYRELANDS_AGAINST_TREE_FURNACE_GREW_TO_NINE`
- **DROPPED** The old full-list long run belongs to integration. Keep the current short Pyrelands scenes. `RIMMANDRAKE_READ_PYRE_LONG_RUN_FOUR_OWED_ZHAKKA_FIRST`
- **DROPPED** The shared clone incident belongs to launcher work. It adds no Pyrelands feature. `RIMMANDRAKE_FIND_SIX_RUNS_SHARED_ONE_PYRELANDS_CLONE`
- **DROPPED** A stale Designer stage belongs to the pipeline. It adds no Pyrelands feature. `RIMMANDRAKE_GUARD_DESIGNER_STAGE_ADVANCE_LOST_TO_A_STALE_OPEN`
- **DROPPED** The owner hold on the road back belongs to the pipeline. The ullai art has his approval. `RIMMANDRAKE_PASS_OWNER_ITEMS_ON_ROAD_BACK_ULLAI_HELD`
- **DROPPED** The deploy launch's memory limit belongs to the pipeline. It adds no Pyrelands feature. `RIMMANDRAKE_SHRINK_TICK_DEPLOY_PLAN_PEAK_HIT_ONE_GIG`
- **DROPPED** The watered tree burst belongs to Explosive Growth. It reads water and growth there. `TREE_BURST_BUILD_LITRES_BUY_YEARS`

## The conversion and Mod Settings

The passed version already did the main conversion. The current mechanics gate reads Mod enabled. Each feature reads its own switch and conditions. Keep that conversion while adding the new features. [Conversion list](../../../../specs/2026-11-21-guiding-principles/conversion_list.md#pyrelands) [Current vision](../vision.md) [Current gate](../../../../../src/RimMandrake/Pyrelands/Source/PyrelandsMechanicsGate.cs)

| What the player sees | What makes it happen |
| --- | --- |
| Fire carries, leaves ash and scorch-fruit, and gives a fresh-burn bonus | Fire, burnable grass or ash ground, and local wind. The soil bonus fades. |
| The Burn arrives | The biome declares that it has a fire clock. Wind, fuel, and open ground place each front. |
| Ash falls and builds up | Ash falls onto exposed ground that accepts ash. A roof blocks deposition. |
| Grass wilts or grows in watered ash | A roof causes wilt. Water and ash allow the fertility gain. |
| Smoke hangs in the air | Choking smoke weather or a burning source supplies it. Wind and exposure set the plume. |
| Animals react to fire or seek water | Fire near the ashwallow triggers the dive. Thirst and reachable water guide the herd. |
| Colonists act near fire | Fire triggers stepping away. Urgent hunger sends the colonist to eat before fire duty. |

The biome keeps its roster, arrivals, terrain, map generation, weather odds, and standing-burn odds as data. The ordinary-rain rule reads that data. Its fires still need fuel. A different biome name supplies no mechanic gate. The old other-biome options and shell gate stay retired. [Guiding principles](../../../../../GUIDING_PRINCIPLES.md) [Mod Settings ruling](../../../../RimMandrake/standing_rulings.md)

Give each major feature a plain switch in Mod Settings. Keep the existing switches for the fire clock, wind carry, and Choking smoke. Give Grass-fire smoke and Ash storm their own switches. Keep ordinary ash fall under its existing switch. Switches default on for each shipped feature. Keep the existing Fire pace and smoke frequency controls. Set tuning defaults to the tested shipping behaviour. Label any setting that applies only to new maps. Label restart settings. With all features off, the game still works. Sweeping can clear ash already on the map when the storm switch is off. Check these settings on the Pyrelands small list. [Current settings](../../../../../src/RimMandrake/Pyrelands/Source/RM_PyrelandsMod.cs)

## The bars proposed

- A player can follow the Burn warning to a front that comes in from the upwind edge through burnable grass.
- During Choking smoke, a player sees smoke move across the screen. A colonist under a roof can take shelter.
- A grass fire sends a visible plume downwind. A colonist can leave the thick smoke and stop gaining exposure.
- An ash storm coats open paths and buries loose supplies under visible ash. Colonists can sweep the supplies clear.

Use the existing fire bar to judge fire growth. Keep the existing roofed grass, ordinary ash fall, smoke harm, and settings bars. Use separate short scenes on the Pyrelands small list for the proposed bars.

| Bar | Cheapest test that decides it |
| --- | --- |
| Upwind Burn | Check edge choice offline. Force the clock in clear weather on a prepared grass map. Read the actual start, warning target, and advancing head. The live clock must use the edge the rule chooses. |
| Choking smoke | Force the weather. Watch the smoke and read exposure on an outdoor colonist and a sheltered colonist. An exposure read alone cannot decide the picture. |
| Grass-fire plume | Light a grass patch. Watch the plume and move a colonist across its visible edge. Check the exposure change. Use a gas mask as a control. |
| Ash storm | Force the storm on an open pad with supplies and a roofed control. Reload the save. Sweep the marked mound and check the supplies. A depth read cannot decide cover or recovery. |

## Offline simulation

**Yes.** Run the shipped burn code with a fake map and clock. Extend the tests behind `T_FIRE_PACE_MODEL_OFFLINE` and `T_WIND_BURN_ROWS_OFFLINE`. Vary wind from calm through cardinal and diagonal angles. Vary fuel from a lone patch through unbroken grass. Vary gaps, rain, and suppression. Read edge choice, head advance, flank width, and burn-out. Include a blocked upwind edge and reload state. Use the shipped edge selector in the test.

Run the plume and ash rules against small fake maps. Vary wind, fire size, overlapping sources, roof, exposure, and the off switches. Check that dose stops when the smoke thins. Vary ash depth from clear ground to burial. Check that a sweep and rain expose the ground again. These tests catch interactions that would need many live runs. Use the game for the look, the actual exposure and recovery, and the saved items. If tuning uses `pyre_burn_sim.py`, compare its model with the same staged fire in the game. [Existing tests](../test_table.md)

## What art needs to draw

- Soft banks of Choking smoke that read at play zoom. Draw their thin edges and dense centres.
- Grass-fire plume shapes that rise from the flame and bend with the wind. Draw the exposed edge where the smoke thins.
- Windblown ash sheets and falling ash flecks for the storm. Give them a clear look beside cinderfall and smoke.
- Deep ash cover for open paths and small burial mounds for loose supplies. Draw a cleared edge for swept ground.

Use the approved ash texture as the starting point. Art can start from these pictures before the bars lock. Use the first game visit for an early look with a saved map and a grid key.
