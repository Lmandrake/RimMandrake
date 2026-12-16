# Autoloom redraw

Ticket: RIMMANDRAKE_REDRAW_WRECKEDMACHINES_LEVELS_SMELTER_IS_PROTOTYPE.

The donor has four drawn facings. South and north use 512 by 768 canvases; east and west use 768 by 512 canvases. The drawSize is (4,6), with occupancy (3,5). The same framing and footprint stay in the redraw. No facing is an image rotation.

The source is the installed VFE Factory Autoloom; the Smelter cold Pristine, Kludged and Refurbished masters set the materials and painterly craft. The donor is layout reference only.

## Part map and repair story

| Part | Wrecked | Kludged | Refurbished | Original |
|---|---|---|---|---|
| Broad cloth roller | Cracked bare roller, fabric torn away | Crooked improvised timber sleeve, short ragged cloth strip | Proper bronze replacement roller in a welded industrial housing, pale cloth wound evenly | Factory satin steel roller, clean pale woven cloth |
| Three heddle modules | One cassette torn open, bent fingers, missing cover | Mismatched hand-cut cover, obvious crooked linkage and rope restraint | Sealed well-made mismatched brass and steel cassettes, neat mechanical linkage | Matching precision graphite cassettes in an oxide-red structure |
| Thread cones | Empty and damaged bobbins | Unequal salvaged spool holders with hand-spliced thread guides | Neat machined adapters carrying wrong-technology bobbins | Three matching factory cone spools |
| Conveyor mouths | Torn lips, exposed seized rollers | Misaligned patch lips and patched belt, passable mouths | Straight permanent welded lips, serviceable replacement belt | Straight factory housings and clean belts |
| Deck and frame | Subtractive broken corners, corrosion, dark interior holes | Mismatched plates and straps visibly struggling to hold the frame | Sound welded plates of different metal, tidy permanent bracing | Unified graphite steel frame and precise metal rims |

The broad roller lies across the machine near the two intake bays. The three cassettes lie between that roller and the single output bay. These part positions are visible in every donor facing. Side views keep the actual donor side's exposed surfaces; the north view reverses the visible ends relative to south.

All permanent pictures are cold: no glowing screens, lamps, flame or smoke. The grade story is geometry and repair craft, visible at 32 pixels per cell. No gameplay bars or deciding checks change.

## Evidence sequence

1. Existing-art search: artpipe_state.py find Autoloom --names-only returned no bound or name-matched art.
2. Baseline: validate_sprite.py on the new Pristine south path reported no such candidate before the first source was copied.
3. Draw Pristine south, then the three other Pristine views from each actual donor view plus Pristine south for the finish.
4. Draw south grades, then redraw each other facing at full resolution from that Pristine view and the grade south. Explicit part names hold the repair story; the blind turning check decides physical agreement. The existing sheet method gives large machines too few pixels per facing, so this machine uses separate full-resolution calls without image rotation. Inspect fitted candidates and run the existing sprite validator.
5. Give candidates and Smelter references to an independent blind Gemini reader before install. The Pristine turning read returned KEEP for each facing and KEEP for the set; pristine_judge.txt holds the independent reading.

Installation and the walk-map rotation grid belong to the root run.

## Fitting observations

The generic single-scale fit left Kludged south 6.1 percent wider in aspect than the donor. The existing sprite validator rejected aspect and origin. The existing WreckedMachines Source/fit_sprite.py corrected the small skew by fitting the two axes and registering mask overlap; overlap rose from 0.945 to 0.985. The conformed candidate then passed the unchanged sprite validator. Refurbished south needed the same existing fitter after its generic fit failed. No check threshold changed.

## Source-art outcome

All sixteen conformed grade/facing sprites pass the unchanged sprite validator. Four Pristine views retain the initial independent KEEP and their exact bytes. The twelve new-grade focused repairs received KEEP from Gemini 4 Neon; focused_judge.json holds the read and its well-formed refusal contract, while focused_judge_raw.json preserves the returned record before path and criterion-map form repair. source_status.json binds the selected files, hashes, prompts and evidence. review_32_r2.png and review_128_r2.png are the accepted offline scale sheets. All raw outside output paths remain in raw_outputs.json.

The root run installs the graphics through the art ledger, binds the Refurbished and Original texPaths, and stages the live walk and rotation grid. This source-art unit has not been seen in the running game.
