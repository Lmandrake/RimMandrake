# Mod audit record: batch 04 (code_tweaks_qol_ui_3, 41 mods)

Assessed against RUBRIC.md and SCENARIO_BRIEF.md. Stage 1 output; stage 2 checker has not run.

### Nomad Friendly Quests (`jaeger972.nomadfreindlyquests`)
**Verdict:** KEEP (INFERRED) · **Fit:** resonant · **Source:** (none) (steam-only, None)
**Adds:** content: none (def_total 0) · functionality: Harmony DLL: lets temporary maps (camps, ancient complexes) count as player homes while you hold no settlement, and drops the minimum-colonist gate on quests (description) · art: 1 icon, no real art
**Why:** Directly serves the campaign's nomad loop: the crew lives aboard and camps, 'no tile is self-sufficient' (brief 1), and design/Jawa/mods/required_mods.md already records it as an owner-greenlit adoption ('strongly on-theme for a nomadic gravship'). Nothing of ours builds this behaviour, and it is a pure QoL gate removal that passes the 7 questions trivially (brief 4 test 4). Tiny (0.08 MB), zero logged errors.
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 0.2 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags ['harmony', 'settings_screen'], 1 static ctor(s), 0 defs, 0 patch ops) · size 1 (disk_mb 0.08) · maintenance 3 (steam-only: no repo link or source found (SEARCHED); supports_1_6 True) · interaction 0 (no patch ops, no edges with our mods (edges are a lower bound; Harmony runtime patches not visible))
**Holds it in / exit:** supplies a behaviour we have no plan to build: quest availability for settlement-less nomads; adopted on purpose in required_mods.md (owner 'sounds awesome, add if no red flags') -> None
**Open:** Does it treat a gravship-hosted map as 'temporary' correctly, i.e. does the ship count as the settlement? Untested; INFERRED only from the description.
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Non uno Pinata (don't drop items) (`avilmask.nonunopinata`)
**Verdict:** KEEP (INFERRED) · **Fit:** neutral · **Source:** (none) (steam-only, None)
**Adds:** content: 2 defs (DutyDef 1, JobDef 1) · functionality: Harmony DLL + settings: downed/killed pawns no longer burst loot onto the ground; adds corpse-inventory tools; 3 patch ops into Ideology and meaningfulparties · art: 4 small textures
**Why:** QoL that no mod of ours replaces; loot-burst is a vanilla annoyance, not a campaign pillar. Neutral fit; it does touch where loot ends up, and our scavenging design (jawa_scavenge_system_design_2026-10-03.md) wants salvage to be a deliberate process, so it is mildly in tune. No dependants, 0 logged errors.
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 0.9 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags ['harmony', 'settings_screen'], 4 static ctor(s), 2 defs, 3 patch ops) · size 1 (disk_mb 0.55) · maintenance 3 (steam-only: no repo link or source found (SEARCHED); supports_1_6 True) · interaction 1 (3 patch ops into vanilla/third-party defs only; no edges with our mods)
**Holds it in / exit:** supplies QoL we have no plan to build -> None
**Open:** Check against the Doctrine/megafauna loot-yield generation (src/RimUtinni/Doctrine) that corpse loot is not expected to scatter; not examined.
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Non-Destructive Gravlaunch (`planetace.nondestructivegravlaunch`)
**Verdict:** KEEP (INFERRED) · **Fit:** resonant · **Source:** (none) (steam-only, None)
**Adds:** content: none (def_total 0) · functionality: Harmony DLL (needs Odyssey): launching a gravship no longer auto-abandons the tile it left (no 'nuclear detonation' crater of the old map) · art: 1 icon
**Why:** The ship moves repeatedly in this campaign (brief 1 loop: land, camp, improve, launch, repeat), so a launch that wipes the tile behind is the central mechanic it changes. old-designs:design/Jawa/worldbuilding/gravship_landing_relaxation.md lists it by name as the existing gravship adjunct 'stops the old-tile crater'. Nothing of ours replaces it. Marked for the owner because the loop says 'decide what to leave behind', and a mod that keeps the abandoned map could soften that cost.
**Problems:** log_noise 1 (0 distinct error(s), 0 occurrence(s), 1 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 3.2 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags ['harmony'], 1 static ctor(s), 0 defs, 0 patch ops) · size 1 (disk_mb 0.41) · maintenance 3 (steam-only: no repo link or source found (SEARCHED); supports_1_6 True) · interaction 0 (no patch ops, no edges with our mods (edges are a lower bound; Harmony runtime patches not visible))
**Holds it in / exit:** named in gravship_landing_relaxation.md as an installed adjunct; no ruling found on whether a launched-from tile should stay a map -> None
**Open:** When the ship launches, should the camp it leaves behind stay on the map for later return, or be abandoned (stuff lost)? This mod keeps it; vanilla destroys it.  [CARD-WORTHY]
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Out of Combat ReBoost (`coolzie.oocreboost`)
**Verdict:** KEEP (INFERRED) · **Fit:** neutral · **Source:** (none) (steam-only, None)
**Adds:** content: none (def_total 0) · functionality: Harmony DLL + settings: out-of-combat pawn move-speed boost (rewrite of Murmur's mod); game-component tick · art: 2 small textures
**Why:** Pure QoL on movement speed outside combat; no scenario ruling touches it and no pillar is stressed (no ceiling raise, brief 4 test 4). Nothing of ours replaces it. Worth watching only because a speed buff is a stat modifier that might double-dip with our stat work.
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 1 (tick FLAG(s) game_component_tick (string presence, not proof it runs); per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 1.0 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags ['game_component_tick', 'harmony', 'settings_screen'], 2 static ctor(s), 0 defs, 0 patch ops) · size 1 (disk_mb 0.24) · maintenance 3 (steam-only: no repo link or source found (SEARCHED); supports_1_6 True) · interaction 0 (no patch ops, no edges with our mods (edges are a lower bound; Harmony runtime patches not visible))
**Holds it in / exit:** supplies QoL we have no plan to build -> None
**Open:** Does its speed bonus stack with any move-speed stat we ship (gravship crew gear, desert boots)? Not examined.
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Persistent Precepts (`alleykat.persistentprecepts`)
**Verdict:** KEEP-TEMPORARILY-THEN-PHASE-OUT (INFERRED) · **Fit:** neutral · **Source:** https://github.com/Alleykatz/PersistentPrecepts (github, MIT)
**Adds:** content: none (def_total 0) · functionality: Harmony DLL (needs Ideology): a toggle on the ideoligion edit screen that stops precepts/rituals/buildings re-randomising when structure or memes change · art: 1 icon
**Why:** Its only use is editing an ideoligion; players receive fixed founders and a fixed world (brief 1, CLAUDE.md), so after the campaign ideoligion is authored it has no player job. It is an authoring convenience for building the Jawa ideoligion (item GRAFFITI_PUNK_IDEOLIGION_SCOPE_1 exists). Held in only by the owner's own authoring; exit is the ideoligion freeze. Confidence INFERRED: I did not see the authoring plan state.
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 1.2 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags ['harmony', 'settings_screen'], 1 static ctor(s), 0 defs, 0 patch ops) · size 1 (disk_mb 0.07) · maintenance 2 (MEASURED repo, last push 2025-06-22; supports_1_6 True) · interaction 0 (no patch ops, no edges with our mods (edges are a lower bound; Harmony runtime patches not visible))
**Holds it in / exit:** owner's ideoligion authoring (no dependants in the universe) -> unfiled: PERSISTENT_PRECEPTS_RETIRE_AFTER_IDEO_FREEZE
**Open:** Is the campaign ideoligion already frozen? If so this can go now.; Are you still editing the campaign ideoligion's structure or memes? If not, this mod has no remaining job.
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Perspective: Buildings (Continued) (`mlie.perspectivebuildings`)
**Verdict:** KEEP (INFERRED) · **Fit:** neutral · **Source:** https://github.com/emipa606/PerspectiveBuildings (github, MIT)
**Adds:** content: none (def_total 0); 12 patch ops (Core 9, DBH Lite 5, Ideology 3, Royalty 2, Odyssey 1) · functionality: Harmony DLL: gizmo on most buildings to nudge position / mirror non-rotatable ones; purely graphical per description · art: 4 tiny textures
**Why:** Cosmetic, can be added or removed at any time per its own description, and it adds no defs. Mild interest for a hand-composed ship interior (the owner dresses scenes). The description warns attached objects (meals on tables) do not follow the offset and it is incompatible with Graphic Chair Overhaul; neither is a universe issue I could see. Lowest priority of any keep.
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 1.2 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags ['harmony'], 1 static ctor(s), 0 defs, 12 patch ops) · size 1 (disk_mb 0.17) · maintenance 2 (MEASURED repo, last push 2025-07-15; supports_1_6 True) · interaction 1 (12 patch ops into vanilla/third-party defs only; no edges with our mods)
**Holds it in / exit:** supplies a placement feature we have no plan to build -> None
**Open:** Does it correctly offset OUR buildings' art (matte natural-history register)? Not examined; it iterates a standard offset list for any building.
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Prepare Landing (Continued) (`m00nl1ght.unofficialupdates.preparelanding`)
**Verdict:** ELIMINATE-COMPLETELY (INFERRED) · **Fit:** dissonant · **Source:** https://github.com/m00nl1ght-dev/PrepareLanding (github, MIT)
**Adds:** content: 3 defs (KeyBindingDef 2, KeyBindingCategoryDef 1); ~46 xml files (UI/filter layouts) · functionality: Harmony DLL + settings: a world-tile filter/search tool for choosing a landing site (Prepare Landing) · art: 4 textures
**Why:** Its job is picking a start tile on a generated world. There is no worldgen and no site selection for players: the world is one frozen savegame (brief 2 'No worldgen, ever'; brief 4 test 5, dissonant). Retirement cost checked: dependants [], no placed Things (KeyBindingDefs only), nothing inherits from its defs. The 2026-08-30 audit graded it keep (prior_verdict_2026_08_30) without individual examination. Residual risk: a world remake (brief 5 item 8) might want tile search, but the owner edits tiles through the bridge's world_* tools, not this UI. Cost on the 550 list is UNMEASURED; mods like this typically build world-grid caches on load, which is INFERRED not measured.
**Problems:** log_noise 1 (0 distinct error(s), 0 occurrence(s), 4 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 0.7 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags ['harmony', 'settings_screen'], 4 static ctor(s), 3 defs, 1 patch ops) · size 1 (disk_mb 1.84) · maintenance 2 (MEASURED repo, last push 2025-07-21; supports_1_6 True) · interaction 1 (1 patch ops into vanilla/third-party defs only; no edges with our mods)
**Holds it in / exit:** nothing (dependants []) -> None
**Open:** World remake (brief 5 item 8): does the owner ever pick tiles with this UI?; Do you use Prepare Landing's tile search yourself when painting or checking the world? If not, it can be removed.  [CARD-WORTHY]
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Prisoners Should Fear Turrets (`mlie.prisonersshouldfearturrets`)
**Verdict:** KEEP (INFERRED) · **Fit:** resonant · **Source:** https://github.com/emipa606/PrisonersShouldFearTurrets (github, MIT)
**Adds:** content: 1 ThoughtDef · functionality: 2 DLLs + Harmony + settings: turrets fire on escaping prisoners and rebelling slaves, can terrorise slaves for suppression · art: 2 small textures
**Why:** Qualitative threat-handling, no stat inflation, and the campaign has slaves and prisoners as a society element (jawa_society.md slave design). Pairs with Slave Rebellions Improved, which the plot-mechanisms wave actually triggers (plot_mechanisms_wave.md). No replacement planned, 0 logged errors.
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 2.5 MB (INFERRED header proxy)) · complexity 2 (2 DLL(s), flags ['harmony', 'settings_screen'], 2 static ctor(s), 1 defs, 0 patch ops) · size 1 (disk_mb 0.16) · maintenance 2 (MEASURED repo, last push 2025-06-22; supports_1_6 True) · interaction 0 (no patch ops, no edges with our mods (edges are a lower bound; Harmony runtime patches not visible))
**Holds it in / exit:** supplies prisoner/slave turret behaviour we have no plan to build -> None
**Open:** Turret 'terror' on slaves is a suppression lever; check against the 7 questions if slavery becomes a central economy.
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Psilocap Cultivation (`laureeeeeeeeeeeeeeen.shrooms`)
**Verdict:** KEEP-TEMPORARILY-THEN-PHASE-OUT (INFERRED) · **Fit:** neutral · **Source:** (none) (steam-only, None)
**Adds:** content: 2 ThingDefs (cultivated psilocap and an ornamental potted variety); 1 patch op into Odyssey · functionality: Settings screen only (no Harmony): allows sowing psilocap where it grows wild; ornamental form for pots · art: 9 textures, ~3 MB
**Why:** Cultivable psilocap is plant content, and plants are being ported into our own defs (brief 3, owner 2026-09-20 'move everything to our own thing defs'; donor art not kept, brief 2). The plant register review lists Plant_Psilocap_Farmed (design/Jawa/worldbuilding/review/plant_register_rows.json) so a sitting is already deciding it. Held in until that sitting; exit is a port or a cut at the flora review.
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 2.7 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags ['settings_screen'], 1 static ctor(s), 2 defs, 1 patch ops) · size 1 (disk_mb 3.47) · maintenance 3 (steam-only: no repo link or source found (SEARCHED); supports_1_6 True) · interaction 1 (1 patch ops into vanilla/third-party defs only; no edges with our mods)
**Holds it in / exit:** listed as Plant_Psilocap_Farmed on the plant register review; placed plants in the save UNMEASURED -> unfiled: PSILOCAP_CULTIVATION_FLORA_SITTING
**Open:** Does the flora review want a cultivated hallucinogen at all (drug economy vs anti-exponential)?
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Quality Colors (Continued) (`dawnsglow.qualcolor`)
**Verdict:** KEEP (INFERRED) · **Fit:** neutral · **Source:** (none) (steam-only, None)
**Adds:** content: none (def_total 0) · functionality: Harmony DLL + settings: colours item rows in the trade window by quality · art: 5 small textures
**Why:** Trade-UI cosmetic; trade is central to the Jawa fantasy and quality colour is an aid with no balance effect (brief 4 test 4). atmospheric_base_hook_ecosystem.md lists it in the lighting/looks ecosystem only as a name, no conflict identified. 0 logged errors.
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 1 (tick FLAG(s) game_component_tick (string presence, not proof it runs); per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 4.0 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags ['game_component_tick', 'harmony', 'settings_screen'], 0 static ctor(s), 0 defs, 0 patch ops) · size 1 (disk_mb 0.38) · maintenance 3 (steam-only: no repo link or source found (SEARCHED); supports_1_6 True) · interaction 0 (no patch ops, no edges with our mods (edges are a lower bound; Harmony runtime patches not visible))
**Holds it in / exit:** supplies a UI aid we have no plan to build -> None
**Open:** none
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Raid Protection Fee (`leo.raidprotectionfee`)
**Verdict:** ELIMINATE-COMPLETELY (MEASURED) · **Fit:** dissonant · **Source:** (none) (steam-only, None)
**Adds:** content: none (def_total 0) · functionality: Harmony DLL + settings: when a raid is imminent hostile human factions offer a wealth-based 'protection fee'; pay to cancel the raid · art: 2 small textures
**Why:** Three independent reasons. (1) It duplicates a mechanism the plot-mechanisms wave already chose differently: design/Jawa/proposals/plot_mechanisms_wave.md line 307 says 'pick one' of tributedemand and Raid Protection Fee and to 'cut Raid Protection Fee via Cherry Picker', keeping geojak.tributedemand (in the list, position 314). (2) It lets silver buy off danger, bypassing risk and scarcity, which the 7-question test and the 'no arms race, qualitative danger' pillar reject (brief 2 anti-exponential; brief 4 test 4). (3) It measurably harmed our own testing: in the 2026-10-10 live pass its Dialog_NodeTree swallowed a RaidEnemy, the journal read 0 pawns (Transient/foundry_fulllist_deploy_20261010.md 14:18 and honest-negatives line), and src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchIncidentTools.cs line 142 carries a special note for it. Retirement cost: dependants [], def_total 0 so no placed Things or ParentNames; it is cut by unticking or Cherry Picker, no content to port.
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 4.8 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags ['harmony', 'settings_screen'], 1 static ctor(s), 0 defs, 0 patch ops) · size 1 (disk_mb 0.95) · maintenance 3 (steam-only: no repo link or source found (SEARCHED); supports_1_6 True) · interaction 0 (no patch ops, no edges with our mods (edges are a lower bound; Harmony runtime patches not visible)) · interaction 2 (live pass 2026-10-10: its modal swallowed a RaidEnemy and fire_incident still returned true with 0 pawns)
**Holds it in / exit:** nothing depends on it (dependants []); our test harness already special-cases it (JawaBenchIncidentTools.cs:142) -> None
**Open:** Confirm no save-time state (pending protection-fee letters) would break on removal; none seen since def_total 0.
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Raider Swarm Compression (`ingendum.raiderswarmcompression`)
**Verdict:** KEEP (INFERRED) · **Fit:** resonant · **Source:** (none) (steam-only, None)
**Adds:** content: 1 HediffDef · functionality: Harmony DLL + settings: merges large raids into 'swarm' pawns that stand in for several raiders · art: 1 texture
**Why:** Large raids are the main source of pawn-count load on a map that already ran 8-10 TPS on the 550 list (brief 4 test 10, cause not diagnosed). Compression keeps the danger qualitative instead of numeric, which suits 'no arms race' (brief 2). It is a Harmony patch on raid generation, so it needs a live check against our own raid arrival modes (Sh'kaar escalation, drop-in, sappers in plot_mechanisms_wave.md), which may build raids their own way. Nothing of ours replaces it.
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 1.2 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags ['harmony', 'settings_screen'], 0 static ctor(s), 1 defs, 0 patch ops) · size 1 (disk_mb 0.13) · maintenance 3 (steam-only: no repo link or source found (SEARCHED); supports_1_6 True) · interaction 0 (no patch ops, no edges with our mods (edges are a lower bound; Harmony runtime patches not visible))
**Holds it in / exit:** supplies a raid-size mitigation we have no plan to build -> None
**Open:** Does it compress raids built by our own plot mechanisms (arrival-mode overrides)? Untested; a swarm hediff on a pawn could read oddly in AftermathRites/Aftermath logic.
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### RandomGrowthChoices (Continued) (`zal.randomgrowthchoices`)
**Verdict:** KEEP (INFERRED) · **Fit:** resonant · **Source:** (none) (steam-only, None)
**Adds:** content: none (def_total 0) · functionality: Harmony: auto-picks passions/traits at child growth moments, confirmable · art: 2 tiny textures
**Why:** Owner-adopted: design/Jawa/mods/required_mods.md l.1088 records it as THE 'growth moments with choices' mod and puts it in the recommended core comedy stack; stat_normalization_audit_2026-09-09.md also checked its siblings. Nothing of ours builds it; QoL, no ceiling change. A sibling (arkymn.bettergrowthmoments) was flagged as possibly better; if both are active they would fight (not checked).
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 0.8 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags ['harmony'], 0 static ctor(s), 0 defs, 0 patch ops) · size 1 (disk_mb 0.05) · maintenance 3 (steam-only: no repo link or source found (SEARCHED); supports_1_6 True) · interaction 0 (no patch ops, no edges with our mods (edges are a lower bound; Harmony runtime patches not visible))
**Holds it in / exit:** adopted in required_mods.md (core comedy stack) -> None
**Open:** arkymn.bettergrowthmoments IS in FULL.LATEST (position 68) alongside this mod (position 248): two growth-moment mods are active together (MEASURED from the facts universe). Which one should stay, or do they fight?
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Realistic Darkness (Light) (`wemd.realisticdarknesslight`)
**Verdict:** KEEP (INFERRED) · **Fit:** resonant · **Source:** (none) (steam-only, None)
**Adds:** content: none (def_total 0); 33 patch ops into Core (+SpeakUp, Ideology, meaningfulparties) · functionality: XML+DLL, no Harmony: darkens nights, dusks, eclipses and some weather · art: 1 texture
**Why:** Atmosphere that suits a hard desert-night frontier. design/RimMandrake/atmospheric_base_hook_ecosystem.md l.526 flags it as relevant to our L8 lighting compositor 'for the opposite reason' from the power-saver antagonist: it changes what darkness looks like, which our lighting is written against, and deepfire_luminous_pigment_spec.md (Realistic Darkness row) rules the interaction 'makes outdoors dark common, so the combat rule fires more; intended'. So it is a known interaction, not a nuisance; keep and test the compositor against it. 33 patch ops into vanilla, none touching our defs (patches_ours_refs 0).
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 0.7 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags [], 0 static ctor(s), 0 defs, 33 patch ops) · size 1 (disk_mb 0.17) · maintenance 3 (steam-only: no repo link or source found (SEARCHED); supports_1_6 True) · interaction 1 (33 patch ops into vanilla/third-party defs only; no edges with our mods)
**Holds it in / exit:** our lighting design (atmospheric_base_hook_ecosystem.md) assumes it as the darkness baseline -> None
**Open:** Which darkness level is the baseline for the L8 compositor tests; a changed darkness setting would change readability of our coloured lights.
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Recycle This (Continued) (`mlie.recyclethis`)
**Verdict:** KEEP-TEMPORARILY-THEN-PHASE-OUT (MEASURED) · **Fit:** dissonant · **Source:** https://github.com/emipa606/RecycleThis (github, MIT)
**Adds:** content: 7 defs (DesignationDef 2, JobDef 2, WorkGiverDef 2, WorkTypeDef 1); 7 patch ops; 2 assetbundles · functionality: 2 DLLs + Harmony + settings: order icons to destroy or recycle weapons/apparel at nearest smelter or campfire without bills (yields ~25% of recipe) · art: 14 textures + 2 asset bundles
**Why:** jawa_scavenge_system_design_2026-10-03.md (owner-ruled design, nothing built) lists Mlie.RecycleThis as a HARD conflict: the nest's strip-for-parts process replaces it, and l.429 states it is active now and shipping the scavenge system removes it from the list. Until that is built it supplies the only quick-recycle path. Held in by: the absence of our replacement. Exit item: SALVAGE_WRECKAGE_EVERYWHERE_1 (the design's item).
**Problems:** log_noise 1 (0 distinct error(s), 0 occurrence(s), 1 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 2.7 MB (INFERRED header proxy); AssetBundles present, proxy understates) · complexity 2 (2 DLL(s), flags ['harmony', 'settings_screen'], 2 static ctor(s), 7 defs, 7 patch ops) · size 1 (disk_mb 0.93) · maintenance 2 (MEASURED repo, last push 2025-09-12; supports_1_6 True) · interaction 1 (7 patch ops into vanilla/third-party defs only; no edges with our mods)
**Holds it in / exit:** no replacement built yet (design only, SALVAGE_WRECKAGE_EVERYWHERE_1); frozensnowfox.complexjobs patches it (patched_by 1) -> SALVAGE_WRECKAGE_EVERYWHERE_1
**Open:** Does the planned salvage nest need an explicit incompatibility declaration with Mlie.RecycleThis (design l.19 says yes)?
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Relevant Stats In Description (`mlie.relevantstatsindescription`)
**Verdict:** KEEP (INFERRED) · **Fit:** neutral · **Source:** https://github.com/emipa606/RelevantStatsInDescription (github, MIT)
**Adds:** content: none (def_total 0) · functionality: 2 DLLs + Harmony + settings: shows selected stats in the architect-menu description · art: 2 tiny textures
**Why:** Pure UI info with per-stat toggles. Nothing of ours replaces it; no ruling touches it. 26 chatter lines in the log, 0 errors (log_chatter_lines 26).
**Problems:** log_noise 1 (0 distinct error(s), 0 occurrence(s), 26 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 2.5 MB (INFERRED header proxy)) · complexity 2 (2 DLL(s), flags ['harmony', 'settings_screen'], 2 static ctor(s), 0 defs, 0 patch ops) · size 1 (disk_mb 0.45) · maintenance 1 (source verified, last push 2026-08-23; supports_1_6 True) · interaction 0 (no patch ops, no edges with our mods (edges are a lower bound; Harmony runtime patches not visible))
**Holds it in / exit:** supplies a UI aid we have no plan to build -> None
**Open:** none
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Research Reinvented (`petetimessix.researchreinvented`)
**Verdict:** KEEP (MEASURED) · **Fit:** resonant · **Source:** https://github.com/PeteTimesSix/ResearchReinvented (github, MIT)
**Adds:** content: 192 defs: 78 AlternateResearchSubjectsDef, 33 ResearchOpportunityTypeDef, 21 SpecialResearchOpportunityDef, 14 ResearchOpportunityCategoryDef, 9 SettingsPresetDef, 9 ThingDef ... · functionality: Harmony: research is earned by field work (reverse-engineer turrets, analyse wrecks, test materials) instead of sitting at a bench · art: 48 textures
**Why:** Its design (analyse wrecked machines to learn) is the salvage-scavenger fantasy itself. Held in today by ours: WreckedMachines ParentNames SpecialResearchOpportunityBase and declares petetimessix.researchreinvented as loadAfter (About.xml); src/RimMandrake/WreckedMachines/Defs/Specials/SpecialResearchOpportunities_WreckedMachines.xml uses its def types; our mandrake.rut.researchretag patches it 4 times (patched_by_ours_refs 4) and owns 18 ported research defs from the retired Steppingstones add-on (RESEARCH_TRIO_RETIRE_1). Not a randomised-research mod (brief 2 named exclusion).
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 2 (tick FLAG(s) game_component_tick (string presence, not proof it runs); per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 7.6 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags ['game_component_tick', 'harmony', 'settings_screen'], 9 static ctor(s), 192 defs, 12 patch op) · size 1 (disk_mb 2.48) · maintenance 1 (source verified, last push 2026-04-18; supports_1_6 True) · interaction 2 (patched_by_ours_refs 4, patches_ours_refs 0)
**Holds it in / exit:** our WreckedMachines mod (src/RimMandrake/WreckedMachines) special opportunities; mandrake.rut.researchretag (4 patch edges); complexjobs and Euterpe patch it -> None
**Open:** research_tree_taxonomy.md and the restructured research model may change which projects RR can gate; check RR's per-project opportunities against the taxonomy.; Confirm WreckedMachines' dependency is truly soft (MayRequire-guarded per its About comment).
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Resource Dictionary (`scorpio.resourcedictionary`)
**Verdict:** KEEP (INFERRED) · **Fit:** neutral · **Source:** (C# in mod folder) (ships-source (C# in mod folder), None)
**Adds:** content: none (def_total 0) · functionality: 2 DLLs + Harmony + settings; source files named Dialog_AddNewThing, ThingGroup, HarmonyPatches: a settings-driven UI to define custom resource/thing groups for the resource readout (INFERRED from file names; About description is empty) · art: 1 texture
**Why:** Small UI utility with C# source shipped in the folder (30 source files, 1.3 to 1.6), nothing of ours depends on it and nothing replaces it. QoL passes trivially. Low value, low cost: 0 logged errors, 0.48 MB. The description is empty so the claim of function rests on source file names only (INFERRED).
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 1.2 MB (INFERRED header proxy)) · complexity 2 (2 DLL(s), flags ['harmony', 'settings_screen'], 2 static ctor(s), 0 defs, 0 patch ops) · size 1 (disk_mb 0.48) · maintenance 1 (C# source ships inside the mod folder (MEASURED); no repo link seen; supports_1_6 True) · interaction 0 (no patch ops, no edges with our mods (edges are a lower bound; Harmony runtime patches not visible))
**Holds it in / exit:** supplies a resource-readout customisation we have no plan to build -> None
**Open:** Empty About description: confirm what it does in-game or at the next cold load.
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Right Click to Toss Carried Pawn (`alma.tossem`)
**Verdict:** KEEP (INFERRED) · **Fit:** neutral · **Source:** (C# in mod folder) (ships-source (C# in mod folder), None)
**Adds:** content: 5 defs (JobDef 2, StatDef 2, HistoryEventDef 1) · functionality: XML+DLL, no Harmony: pawns carrying a pawn can throw them; mass and distance stats · art: 1 texture
**Why:** A novelty verb with C# source shipped (MEASURED). Neutral fit; a thrown Jawa fits the slapstick tone of required_mods' comedy stack, but this is a stretch (INFERRED). No dependants, no log noise (0 errors), no Harmony. Risk is low; downside would be griefing prisoners over walls.
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 0.0 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags [], 0 static ctor(s), 5 defs, 0 patch ops) · size 1 (disk_mb 1.04) · maintenance 1 (C# source ships inside the mod folder (MEASURED); no repo link seen; supports_1_6 True) · interaction 0 (no patch ops, no edges with our mods (edges are a lower bound; Harmony runtime patches not visible))
**Holds it in / exit:** nothing depends on it -> None
**Open:** Does tossing a carried pawn interact with Odyssey flight/gravship zones (falling from height)? Not examined.
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Rim of Madness - Bones Unofficial Fix (`sihv.rombonesport`)
**Verdict:** KEEP-TEMPORARILY-THEN-PHASE-OUT (INFERRED) · **Fit:** neutral · **Source:** (none) (steam-only, None)
**Adds:** content: 30 defs (ThingDef 11, RecipeDef 8, TerrainDef 5, 3 DesignatorDropdownGroupDef, 2 ResearchProjectDef, 1 StatDef); 126 patch ops (75 into Alpha Animals) · functionality: Harmony: bones dropped by butchering, buildable as wood-stuffed things; custom BoneAmount stat · art: 73 textures, 154 MB decoded estimate (INFERRED)
**Why:** Held in by ours: mandrake.rut.researchretag patches it 15 times and lists it in loadAfter; src/RimStarWars/SWBestiary/Defs/BiomesTeamPort/ThingDefs_Races/RSW_Maguana.xml writes BoneAmount with MayRequire sihv.rombonesPort, and src/RimUtinni/Doctrine/Source/gen_megafauna_yield.py names it. The 2026-09-09 stat audit confirmed its 479 statBases adds are the mod's own BoneAmount stat, not edits to existing numbers. Bone items/terrain are donor content and art (154 MB), which under 'no donor art kept' and the port-everything ruling must end up ours (brief 2, brief 3), but the bone economy has no replacement planned. 75 of its patch ops target Alpha Animals, which is itself being retired, so those die with it. Log: 1 error ('[Def Error]: BoneWall').
**Problems:** log_noise 1 (1 distinct error(s), 1 occurrence(s), 0 chatter line(s) in the 550-mod session; sample: [Def Error]: BoneWall) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 2 (texture_decoded_mb_est 154.3 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags ['harmony', 'settings_screen'], 1 static ctor(s), 30 defs, 126 patch ops) · size 1 (disk_mb 12.7) · maintenance 3 (steam-only: no repo link or source found (SEARCHED); supports_1_6 True) · interaction 2 (patched_by_ours_refs 15, patches_ours_refs 0) · log_noise 1 (1 distinct error '[Def Error]: BoneWall' (def-only attribution; may be a victim of someone else's patch))
**Holds it in / exit:** mandrake.rut.researchretag (15 edges); RSW_Maguana and Doctrine yield generator reference its stat; bones items in saves UNMEASURED; declares incompatible_with sihv.rombones and Soul.BonesNBits (neither in the universe) -> unfiled: ROMBONES_BONE_ECONOMY_PORT_OR_CUT
**Open:** Does the campaign want a bone-craft economy at all? If yes, port to RM_ defs; if no, cut and drop the MayRequire rows.; Do you want animals to drop bones that can be built into things (bone walls, tools)? If yes we port it into our defs; if no it can be cut.  [CARD-WORTHY]
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### RimBridgeServer (`brrainz.rimbridgeserver`)
**Verdict:** KEEP (MEASURED) · **Fit:** neutral · **Source:** https://github.com/pardeike/RimBridgeServer (github, MIT)
**Adds:** content: none (def_total 0) · functionality: 9 DLLs + Harmony: exposes a live automation bridge (tool API) from the running game for external harnesses and agents · art: 2 textures
**Why:** This is our own debugging substrate: src/RimMandrake/Utils/*, loadsweep, the bridge docs (design/RimMandrake/bridge_system.md) and the northstar validations reference it in 102 files. Developer-only; it must not be in a player's shipping list, so KEEP means 'keep on the owner's list', and a release checklist should exclude it. Source verified on GitHub (pardeike), pushed 2026-10-07.
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 1.2 MB (INFERRED header proxy)) · complexity 3 (9 DLL(s), flags ['harmony'], 0 static ctor(s), 0 defs, 0 patch ops) · size 1 (disk_mb 3.17) · maintenance 1 (source verified, last push 2026-10-07; supports_1_6 True) · interaction 0 (no patch ops, no edges with our mods (edges are a lower bound; Harmony runtime patches not visible))
**Holds it in / exit:** the whole bridge workflow (rimflow, modcheck, jawa/* tools); 102 repo files reference it -> None
**Open:** Release hygiene: confirm player-facing ModsConfig excludes it (ties to brief 5 item 1, audience).
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### RimQuest (Continued) (`mlie.rimquest`)
**Verdict:** KEEP (INFERRED) · **Fit:** resonant · **Source:** https://github.com/emipa606/RimQuest (github, MIT)
**Adds:** content: 6 defs (5 RimQuest.QuestGiverDef, 1 JobDef); 3 patch ops · functionality: 2 DLLs + Harmony + settings + world-component tick: quest-givers appear on traders and caravans; quests can be bought; settings control which quests and prices · art: 3 textures
**Why:** Owner-adopted for the Jawa premise: required_mods.md l.1346 'quest-givers appear on visitors/caravans so quests aren't gated on comms timing', paired with Call For Intel (which is in the list at position 83). Resonates with trader-driven frontier life. Caution: buying quests for money could cheapen our authored quest families (VAULT_THAW, BESKAR_ARMORER and others in infrastructure/state/items); its settings let us restrict which quests are offered.
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 1 (tick FLAG(s) world_component_tick (string presence, not proof it runs); per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 0.9 MB (INFERRED header proxy)) · complexity 2 (2 DLL(s), flags ['harmony', 'settings_screen', 'world_component_tick'], 3 static ctor(s), 6 defs, 3 patch ops) · size 1 (disk_mb 0.91) · maintenance 1 (source verified, last push 2026-09-19; supports_1_6 True) · interaction 1 (3 patch ops into vanilla/third-party defs only; no edges with our mods)
**Holds it in / exit:** adopted in required_mods.md; mlie.morefactioninteraction patches it (1 edge) -> None
**Open:** Which vanilla quest types should RimQuest be allowed to sell, so authored quest families keep their rewards? Settings exist for this; value unset.
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Romance & Intimacy On The Rim (`mianreplicate.romanceandintimacyontherim`)
**Verdict:** KEEP (MEASURED) · **Fit:** resonant · **Source:** https://github.com/MianReplicate/R_IOTR (github, MIT)
**Adds:** content: none (def_total 0) · functionality: Harmony + settings: compatibility bridge so Romance On The Rim and Intimacy (Friends n' Lovers) run together · art: 1 texture
**Why:** Held in by two active mods it stitches together (both in FULL.LATEST: telardo.romanceontherim position 421, lovelydovey.sex.witheuterpe position 480) and by an explicit owner decision: jawa_society.md l.181 specifies running both via this bridge for the maximum-drama stack. Without it the two do not cross-patch (required_mods.md l.1204). SFW social layer, no RJW.
**Problems:** log_noise 1 (0 distinct error(s), 0 occurrence(s), 1 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 1.2 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags ['harmony', 'settings_screen'], 1 static ctor(s), 0 defs, 0 patch ops) · size 1 (disk_mb 0.25) · maintenance 1 (source verified, last push 2026-06-15; supports_1_6 True) · interaction 0 (no patch ops, no edges with our mods (edges are a lower bound; Harmony runtime patches not visible))
**Holds it in / exit:** telardo.romanceontherim and lovelydovey.sex.witheuterpe (its declared dependencies); jawa_society.md relationship-complexity decision -> None
**Open:** If either parent mod is later removed this goes with it.
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### RunAndGun - Continued (`memegoddess.runandgun`)
**Verdict:** KEEP (MEASURED) · **Fit:** neutral · **Source:** (C# in mod folder) (ships-source (C# in mod folder), None)
**Adds:** content: none (def_total 0); 1 patch op · functionality: Harmony + settings: drafted pawns shoot while moving at accuracy and speed penalties · art: 4 textures
**Why:** Owner-protected: infrastructure/state/facts/protected_mods.json records the 2026-09-12 sitting 'RunAndGun stays for now' (can be re-carded only on NEW local evidence of a defect). Penalties keep it a trade-off not a ceiling raise (brief 4 test 4). C# source ships in the folder. incompatible_with roolo.dualwield, which is not in the universe, so no live conflict.
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 2.9 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags ['harmony', 'settings_screen'], 1 static ctor(s), 0 defs, 1 patch ops) · size 1 (disk_mb 0.64) · maintenance 1 (C# source ships inside the mod folder (MEASURED); no repo link seen; supports_1_6 True) · interaction 1 (1 patch ops into vanilla/third-party defs only; no edges with our mods)
**Holds it in / exit:** owner's protection ruling 2026-09-12 (protected_mods.json); GIDDYUP_KEEP_OR_CUT_1 (closed) examined this mod together with memegoddess.giddyup -> None
**Open:** none
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Scenario Amender [1.6 Fixed] (`plusblankplus.scenarioamenderfork`)
**Verdict:** KEEP-TEMPORARILY-THEN-PHASE-OUT (INFERRED) · **Fit:** neutral · **Source:** (none) (steam-only, None)
**Adds:** content: none (def_total 0) · functionality: Harmony: Review Scenario > Edit lets you change the running game's scenario mid-game (this fork fixes a Save NRE) · art: 1 texture, 10.5 MB decoded estimate
**Why:** It rewrites the scenario of a live save, so for the owner it is an authoring/testing aid (the campaign scenario is hand-made, brief 1; SCENARIO_SETTINGS_SPEC.md governs it) and for a player it would be a cheat (edit away the HARD start, brief 2/4 test 4). Held in by the owner's own scenario iteration; exit when the scenario is frozen. INFERRED: I did not find a doc that says he uses it.
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 10.5 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags ['harmony'], 1 static ctor(s), 0 defs, 0 patch ops) · size 1 (disk_mb 0.31) · maintenance 3 (steam-only: no repo link or source found (SEARCHED); supports_1_6 True) · interaction 0 (no patch ops, no edges with our mods (edges are a lower bound; Harmony runtime patches not visible))
**Holds it in / exit:** owner's scenario iteration (no dependants) -> unfiled: SCENARIO_AMENDER_RETIRE_AFTER_SCENARIO_FREEZE
**Open:** Do you still edit the scenario inside a running save with Scenario Amender? If not, drop it; players should not be able to rewrite the hard start.  [CARD-WORTHY]
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Search Option (`hellrevenger.searchoption`)
**Verdict:** KEEP (INFERRED) · **Fit:** neutral · **Source:** (none) (steam-only, None)
**Adds:** content: none (def_total 0) · functionality: Harmony: a search box on float-menu (right-click) options · art: 1 texture
**Why:** Right-click menus grow long on a 550-mod list; a search box is pure UI with no balance effect (brief 4 test 4). Nothing of ours replaces it. 0 errors, 0.21 MB.
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 5.6 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags ['harmony'], 1 static ctor(s), 0 defs, 0 patch ops) · size 1 (disk_mb 0.21) · maintenance 3 (steam-only: no repo link or source found (SEARCHED); supports_1_6 True) · interaction 0 (no patch ops, no edges with our mods (edges are a lower bound; Harmony runtime patches not visible))
**Holds it in / exit:** supplies a UI aid we have no plan to build -> None
**Open:** none
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Self Dyeing (`avilmask.selfdyeing`)
**Verdict:** KEEP (MEASURED) · **Fit:** neutral · **Source:** https://github.com/catgirlfighter/RimWorld_SelfDyeing (github (name-search match), )
**Adds:** content: none (def_total 0); 2 patch ops into Ideology/Core · functionality: XML+DLL, no Harmony: pawns dye their own clothes (Ideology styling) · art: 2 textures
**Why:** deepfire_luminous_pigment_spec.md (the paint-compat table) lists Self Dyeing as present and 'nothing' to do: colour changes reach CompDeepfire.Notify_ColorChanged so our glow follows. That is a MEASURED compatibility, not a dependency. Cosmetic QoL, neutral fit. Source is only a name-search match (github-search), so provenance is unverified.
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 1.0 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags [], 2 static ctor(s), 0 defs, 2 patch ops) · size 1 (disk_mb 0.22) · maintenance 2 (repo only a name-search match (INFERRED), last push 2025-12-02; supports_1_6 True) · interaction 1 (2 patch ops into vanilla/third-party defs only; no edges with our mods)
**Holds it in / exit:** supplies a cosmetic QoL we have no plan to build; compat reviewed in deepfire_luminous_pigment_spec.md -> None
**Open:** none
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Sensible Bed Ownership (`sensiblebedownership.1trickpwnyta`)
**Verdict:** KEEP (INFERRED) · **Fit:** resonant · **Source:** https://github.com/1trickPwnyta/SensibleBedOwnership (github, None)
**Adds:** content: none (def_total 0) · functionality: Harmony + settings: bed assignment per map (so caravanning does not unassign), right-click to assign, search bar, gravship-specific rules · art: 5 textures
**Why:** The crew lives aboard a ship that keeps moving (brief 1), so bed ownership that survives map changes and has explicit gravship rules is exactly the problem it solves; nothing of ours replaces it. Source on GitHub (1trickPwnyta) pushed 2026-04-23, no licence listed. 0 errors.
**Problems:** log_noise 1 (0 distinct error(s), 0 occurrence(s), 1 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 2.1 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags ['harmony', 'settings_screen'], 2 static ctor(s), 0 defs, 0 patch ops) · size 1 (disk_mb 0.47) · maintenance 1 (source verified, last push 2026-04-23; supports_1_6 True) · interaction 0 (no patch ops, no edges with our mods (edges are a lower bound; Harmony runtime patches not visible))
**Holds it in / exit:** supplies ship-crew bed assignment we have no plan to build -> None
**Open:** Gravship rules vs our RM_SeabedLayer 'ship carries you down' maps: does bed ownership transfer cleanly across planet layers? Untested.
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Sensible Factions (`boots.sensiblefactions`)
**Verdict:** KEEP-TEMPORARILY-THEN-PHASE-OUT (INFERRED) · **Fit:** dissonant · **Source:** https://github.com/neutralboolean/BootsSensibleFactions-Forked (github (name-search match), mit)
**Adds:** content: none (def_total 0) · functionality: Harmony + settings: keeps factions clustered and lets biomes weight which factions settle (world generation) · art: 1 texture
**Why:** A world-generation faction placer: with no worldgen and a frozen savegame (brief 2, 4 test 5) it has no job after the world is painted. Not removed outright because brief 5 item 8 is unresolved (whether the expected world remake regenerates factions). force_users_build_spec.md l.285 treats it as an active faction-restriction lever, so it is still referenced. No dependants; no placed Things.
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 1.1 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags ['harmony', 'settings_screen'], 2 static ctor(s), 0 defs, 0 patch ops) · size 1 (disk_mb 0.22) · maintenance 2 (repo only a name-search match (INFERRED), last push 2026-01-03; supports_1_6 True) · interaction 0 (no patch ops, no edges with our mods (edges are a lower bound; Harmony runtime patches not visible))
**Holds it in / exit:** old-designs:design/Jawa/force_users_build_spec.md names it as an active lever; brief 5 item 8 (does a remake regenerate anything?) -> unfiled: SENSIBLE_FACTIONS_RETIRE_AFTER_PAINT_ONCE
**Open:** When the world is remade at the end, are factions placed by hand or can a generator place them? If by hand, this mod can go now.  [CARD-WORTHY]
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Sentience Catalyst Filth Rate Reducer (`flyingsloth.scfilthreducer`)
**Verdict:** KEEP (INFERRED) · **Fit:** neutral · **Source:** (C# in mod folder) (ships-source (C# in mod folder), None)
**Adds:** content: none (def_total 0); 2 patch ops · functionality: Harmony + settings: cuts the filth rate of animals with the Sentience Catalyst (Odyssey), default 50% · art: 1 texture
**Why:** Tiny tuning mod with C# source shipped (MEASURED). Sentience-catalysed animals are Odyssey-only content, which we assume present (brief 2). No dependants, 0 errors. It is a single stat multiplier, no ceiling change.
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 1.2 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags ['harmony', 'settings_screen'], 1 static ctor(s), 0 defs, 2 patch ops) · size 1 (disk_mb 3.24) · maintenance 1 (C# source ships inside the mod folder (MEASURED); no repo link seen; supports_1_6 True) · interaction 1 (2 patch ops into vanilla/third-party defs only; no edges with our mods)
**Holds it in / exit:** supplies a filth tweak we have no plan to build -> None
**Open:** none
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Show Known Techprints (`spacemoth.showknowntechprints`)
**Verdict:** KEEP (INFERRED) · **Fit:** neutral · **Source:** (none) (steam-only, None)
**Adds:** content: none (def_total 0) · functionality: Harmony: icon on techprints showing whether applied; tooltip on what it unlocks · art: 5 small textures
**Why:** Royalty techprint UI aid; Royalty is a hard prerequisite (brief 2) and techprints sell through traders. Pure UI, no balance effect. Source steam-only (no repo seen), maintenance risk noted but low-impact.
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 2.7 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags ['harmony'], 1 static ctor(s), 0 defs, 0 patch ops) · size 1 (disk_mb 0.21) · maintenance 3 (steam-only: no repo link or source found (SEARCHED); supports_1_6 True) · interaction 0 (no patch ops, no edges with our mods (edges are a lower bound; Harmony runtime patches not visible))
**Holds it in / exit:** supplies a UI aid we have no plan to build -> None
**Open:** none
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Slave Rebellions Improved (Continued) (`mlie.slaverebellionsimproved`)
**Verdict:** KEEP (INFERRED) · **Fit:** resonant · **Source:** https://github.com/emipa606/SlaveRebellionsImproved (github, MIT)
**Adds:** content: 1 DutyDef · functionality: 2 DLLs + Harmony + settings: improves slave rebellions (behaviour and incident) · art: 2 textures
**Why:** Used by our design: plot_mechanisms_wave.md Zizzik's aftermath lists 'slave rebellion (mlie.slaverebellionsimproved is live - trigger its incident)' as one legal misfortune, and src/RimUtinni/AftermathRites/Defs/RM_AftermathRuleDefs.xml records it as confirmed PRESENT (but its IncidentDef defName was not confirmed, so no rule uses it yet). Slaves are part of the clan society (jawa_society.md). Pairs with Prisoners Should Fear Turrets.
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 2.2 MB (INFERRED header proxy)) · complexity 2 (2 DLL(s), flags ['harmony', 'settings_screen'], 1 static ctor(s), 1 defs, 0 patch ops) · size 1 (disk_mb 0.78) · maintenance 2 (MEASURED repo, last push 2025-06-21; supports_1_6 True) · interaction 0 (no patch ops, no edges with our mods (edges are a lower bound; Harmony runtime patches not visible))
**Holds it in / exit:** plot_mechanisms_wave.md Zizzik misfortune list; AftermathRites comment (presence confirmed, defName not) -> None
**Open:** Its IncidentDef defName is still unconfirmed in our AftermathRites rules; read the mod's XML before wiring.
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Sleeping Buddies (`astryl.sleepingbuddies`)
**Verdict:** KEEP (INFERRED) · **Fit:** neutral · **Source:** (none) (steam-only, None)
**Adds:** content: 2 defs (JobDef 1, ThoughtDef 1) · functionality: Harmony + settings + map-component tick: small pets sleep at the foot of a colonist's bed for a mood bonus; never takes the sleeping slot · art: 1 texture, 4.7 MB decoded estimate
**Why:** Small flavour mod that fits a crew living with scrap-pets; map_component_tick flag means a per-map tick (INFERRED small; per-mod TPS UNMEASURED). The pet never claims the sleeping slot, so it will not conflict with Sensible Bed Ownership. Source steam-only.
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 1 (tick FLAG(s) map_component_tick (string presence, not proof it runs); per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 4.7 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags ['harmony', 'map_component_tick', 'settings_screen'], 1 static ctor(s), 2 defs, 0 patch ops) · size 1 (disk_mb 0.67) · maintenance 3 (steam-only: no repo link or source found (SEARCHED); supports_1_6 True) · interaction 0 (no patch ops, no edges with our mods (edges are a lower bound; Harmony runtime patches not visible))
**Holds it in / exit:** supplies pet flavour we have no plan to build -> None
**Open:** Does the 'small pet' set include our invented fauna? Handled automatically per its description; unverified.
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Snap Out! (`weilbyte.snapout`)
**Verdict:** KEEP (MEASURED) · **Fit:** resonant · **Source:** (none) (steam-only, None)
**Adds:** content: 7 defs (JobDef 4, InteractionDef 1, ThoughtDef 1, WorkGiverDef 1); 76 xml · functionality: 2 DLLs: pawns try to calm a pawn in a mental break; settings screen · art: 1 texture
**Why:** Held in by ours: mandrake.rut.pawnflavor patches it 10 times and lists weilbyte.snapout in loadAfter and MayRequire thoughts (src/RimUtinni/PawnFlavor/About/About.xml l.62), and frozensnowfox.complexjobs patches it too. A crew of 3-8 under pressure makes mental breaks a main drama source. Source steam-only: maintenance exposure (the pawnflavor patches would orphan if it vanished).
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 1.2 MB (INFERRED header proxy)) · complexity 2 (2 DLL(s), flags ['settings_screen'], 1 static ctor(s), 7 defs, 1 patch ops) · size 1 (disk_mb 1.58) · maintenance 3 (steam-only: no repo link or source found (SEARCHED); supports_1_6 True) · interaction 2 (patched_by_ours_refs 10, patches_ours_refs 0)
**Holds it in / exit:** mandrake.rut.pawnflavor (10 patch edges, loadAfter, MayRequire thoughts); complexjobs patches it -> None
**Open:** Source unavailable: if the author vanishes, PawnFlavor's 10 edges need a port of the 4 JobDefs.
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Social Experience from Trade (`krelinos.socialexpfromtrade`)
**Verdict:** KEEP (INFERRED) · **Fit:** neutral · **Source:** https://github.com/Krelinos/Social-EXP-From-Trade (github, MIT)
**Adds:** content: none (def_total 0) · functionality: Harmony + settings: social skill XP from trade, scaled by deal value; full source on GitHub · art: 2 textures
**Why:** Trade is the Jawa economy (Hutt ledger, Bazaar); giving the negotiator skill growth is flavour. Risk: it could feed an exponential if XP scales with deal size without a cap; its settings tweak this, default unchecked. Source verified (MIT, 2025-07). No ruling touches it.
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 1.2 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags ['harmony', 'settings_screen'], 0 static ctor(s), 0 defs, 0 patch ops) · size 1 (disk_mb 0.47) · maintenance 2 (MEASURED repo, last push 2025-07-11; supports_1_6 True) · interaction 0 (no patch ops, no edges with our mods (edges are a lower bound; Harmony runtime patches not visible))
**Holds it in / exit:** supplies trade-skill growth we have no plan to build -> None
**Open:** Check default XP scaling against the 'anti-exponential' test: does a single huge deal level social absurdly?
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Stackable Chunks (`elshender.stackablechunks`)
**Verdict:** KEEP (INFERRED) · **Fit:** neutral · **Source:** https://github.com/earthyturtle/StackableChunks (github (name-search match), )
**Adds:** content: none (def_total 0); 4 patch ops · functionality: HugsLib-based + Harmony: makes stone/steel chunks stack · art: 1 texture, 14 assembly files across versions
**Why:** Pure convenience; hard-depends on HugsLib (position 21, in the list). Note jawa_scavenge_system_design_2026-10-03.md dislikes vanilla 'chunks you lugged back' and replaces it with a sorting/stripping process; whether that process touches stone chunks is not stated, so a clash is possible but unconfirmed. Maintenance risk: the repo found is an INFERRED name match last pushed 2021-06 (maintenance severity 3).
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 2.1 MB (INFERRED header proxy)) · complexity 2 (2 DLL(s), flags ['harmony'], 0 static ctor(s), 0 defs, 4 patch ops) · size 1 (disk_mb 5.3) · maintenance 3 (repo only a name-search match (INFERRED), last push 2021-06-14; supports_1_6 True) · interaction 1 (4 patch ops into vanilla/third-party defs only; no edges with our mods)
**Holds it in / exit:** supplies stack behaviour we have no plan to build -> None
**Open:** Does the planned salvage nest handle stone chunks or only tech salvage? If chunks are replaced this goes with them.
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Standalone Hot Spring (`balistafreak.standalonehotspring`)
**Verdict:** KEEP-TEMPORARILY-THEN-PHASE-OUT (INFERRED) · **Fit:** neutral · **Source:** https://github.com/balistafreak/StandaloneHotspring (github, None)
**Adds:** content: 5 defs (HediffDef 2, JobDef 1, JoyGiverDef 1, ThingDef 1); 20 xml · functionality: Harmony: a buildable hot spring on a steam geyser (stone blocks; joy, healing); ships C# source · art: 6 textures, 17 MB on disk, mostly assemblies and source
**Why:** The hot spring is one donor building with a donor-art texture set. Under 'no donor art kept' and port-everything (brief 2, 3) it has to be ported to an owned def or cut, and the furniture register review (design/Jawa/worldbuilding/review/furniture_register_rows.json) already lists StandaloneHotSpring. It also pipes groundwater from a geyser, which touches the liquids ruling (one LiquidDef registry, FlowWorks the flow engine; brief 2). A luxury water building is mildly off tone for a scarcity desert but valid in volcanic biomes.
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 3.8 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags ['harmony'], 1 static ctor(s), 5 defs, 0 patch ops) · size 1 (disk_mb 17.39) · maintenance 3 (steam-only: no repo link or source found (SEARCHED); supports_1_6 True) · interaction 0 (no patch ops, no edges with our mods (edges are a lower bound; Harmony runtime patches not visible))
**Holds it in / exit:** furniture register sitting lists it; placed hot springs in the save UNMEASURED -> unfiled: HOTSPRING_PORT_OR_CUT_AT_FURNITURE_SITTING
**Open:** Does it use groundwater outside FlowWorks' LiquidDef registry (brief 2 liquids ruling)?
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Stealing Mod (`amoruch.rimworldstealingmod`)
**Verdict:** KEEP (INFERRED) · **Fit:** resonant · **Source:** https://github.com/amoruch/RimWorldStealingMod (github, None)
**Adds:** content: 5 defs (ThoughtDef 3, JobDef 1, TraitDef 1) · functionality: Harmony: pawns pickpocket other pawns' inventories; new Kleptomaniac trait · art: 1 texture
**Why:** Resonant: thieving scavenger clan. Held in by ours: mandrake.rut.pawnflavor patches it 30 times and lists it in loadAfter (PawnFlavor About.xml l.22), the most edges of any mod in this batch. The 2026-08-30 audit asked to 'examine' for balance; stealing from inventories is intra-colony, not a scarcity bypass, so the anti-exponential concern looks small (INFERRED). Source repo is an INFERRED link; verify before relying.
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 1.2 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags ['harmony'], 1 static ctor(s), 5 defs, 0 patch ops) · size 1 (disk_mb 0.17) · maintenance 3 (steam-only: no repo link or source found (SEARCHED); supports_1_6 True) · interaction 2 (patched_by_ours_refs 30, patches_ours_refs 0)
**Holds it in / exit:** mandrake.rut.pawnflavor (30 patch edges) -> None
**Open:** Read the stealing job XP/chance numbers to close the 2026-08-30 'examine' flag.
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Storage Memory (`karshou.storagememory`)
**Verdict:** KEEP (INFERRED) · **Fit:** resonant · **Source:** (none) (steam-only, None)
**Adds:** content: none (def_total 0) · functionality: Harmony: containers keep contents when uninstalled for transport · art: 1 texture
**Why:** A moving ship is constantly uninstalling and reinstalling containers, and vanilla spills or loses their contents; this removes that. Nothing of ours replaces it. Interacts with the 'decide what to leave behind' loop only in that it makes carrying cheaper (brief 1). Source steam-only.
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 0.0 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags ['harmony'], 1 static ctor(s), 0 defs, 0 patch ops) · size 1 (disk_mb 0.48) · maintenance 3 (steam-only: no repo link or source found (SEARCHED); supports_1_6 True) · interaction 0 (no patch ops, no edges with our mods (edges are a lower bound; Harmony runtime patches not visible))
**Holds it in / exit:** supplies container transport we have no plan to build -> None
**Open:** Does it make storage mobile in a way that undermines 'decide what to leave behind' (a pressure the owner wants)? Judgement call.
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Storyteller Enhanced (Continued) (`mlie.storytellerenhanced`)
**Verdict:** KEEP (UNVERIFIED) · **Fit:** neutral · **Source:** https://github.com/emipa606/StorytellerEnhanced (github, LGPL-3.0)
**Adds:** content: 7 defs (StorytellerDef 4, DifficultyDef 3); 8 patch ops into incidents (Core 8, meaningfulparties 4) · functionality: Harmony-free XML+DLL: four alternate storytellers with patterned pacing and three difficulty presets · art: 10 textures, 8.8 MB
**Why:** required_mods.md l.871 ADOPTED it in 2026-08-05 as the substrate for a 3-act climb, with an audit still pending ('confirm escalation is capability/targeting-shaped'). But SCENARIO_SETTINGS_SPEC.md R-S7 settles the storyteller as vanilla 'Randy' and l.314 warns that authoring a custom DifficultyDef would cost R-S4. The two docs disagree; I keep it because its 8 IncidentDef patches apply regardless of the chosen storyteller (INFERRED) and its removal has unknown effects on incident pacing, and I flag the contradiction.
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 8.8 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags ['harmony'], 1 static ctor(s), 7 defs, 8 patch ops) · size 1 (disk_mb 1.35) · maintenance 1 (source verified, last push 2026-03-07; supports_1_6 True) · interaction 1 (8 patch ops into vanilla/third-party defs only; no edges with our mods)
**Holds it in / exit:** required_mods.md adoption (2026-08-05); incident patches (8) change pacing under any storyteller -> None
**Open:** Which storyteller runs the campaign, vanilla Randy or one of Storyteller Enhanced's four? If Randy, do you want this mod's incident patches and its storytellers at all?  [CARD-WORTHY]
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

### Stuff on Tables Forked (`moistestwhale.stuffontablesforked`)
**Verdict:** KEEP (INFERRED) · **Fit:** neutral · **Source:** (C# in mod folder) (ships-source (C# in mod folder), None)
**Adds:** content: none (def_total 0); 56 patch ops (Core 45, VFE Spacer 20, Ideology 18, Odyssey 15, VFE Art 14, Epochs Pyrinth 12, ...) · functionality: settings DLL, no Harmony: lets things sit on tables via per-mod compat patches; ships C# source · art: 2 textures
**Why:** A cosmetic/utility placement mod with C# source in the folder (MEASURED). The facts counted 12 'ours' references, but I read the patch: they come from 1.6/ModCompat/EpochsPyrinth/Patches/SoTF_Patches_EpochsPyrinth.xml targeting DV_PyrinthLamp and DV_PyrinthHeater, which the loader applies only when det.epochspyrinth (position 131) is active. Our mandrake.rm.pyrinth (OURS_ABSENT_INSTALLED) apparently carries the same defNames, so the edge is probable if both load (INFERRED). Nothing of ours depends on it.
**Problems:** log_noise 0 (0 distinct error(s), 0 occurrence(s), 0 chatter line(s) in the 550-mod session) · tps 0 (no tick FLAG in dll_flags; per-mod TPS UNMEASURED) · memory 1 (texture_decoded_mb_est 4.7 MB (INFERRED header proxy)) · complexity 2 (1 DLL(s), flags ['settings_screen'], 0 static ctor(s), 0 defs, 56 patch ops) · size 1 (disk_mb 0.84) · maintenance 1 (C# source ships inside the mod folder (MEASURED); no repo link seen; supports_1_6 True) · interaction 2 (patched_by_ours_refs 0, patches_ours_refs 12) · interaction 1 (12 counted edges to mandrake.rm.pyrinth are really Epochs Pyrinth DV_ defNames in an IfModActive compat folder)
**Holds it in / exit:** supplies table placement we have no plan to build -> None
**Open:** Our mandrake.rm.pyrinth is not in FULL.LATEST; if the owner adds it per the gap proposal, check for duplicate DV_ defNames against det.epochspyrinth.
<sub>facts: batch 04 · mod_facts.jsonl 2026-10-10T14:47:38-0700 · assessed by claude-sonnet-5.5 2026-10-10</sub>

