# Twitcher and Thornhold collection contract

These three Kind B readers join the later whole-version live plan. This page is
not permission to drive a game. Complete the build and offline tests, land the
whole-version plan and read OPEN from report_cards.py live-gate LeaningScrub first.
The independent build census remains authoritative about missing product behavior.
No live PASS or game-unavailability UNRUN is claimed by building these instruments.

The smallest batch collection is one dense edge-ecology lane: adjacent Twitcher
stands, wild Thornhold den candidates, protected passerby and actual attacker,
with an isolated melee comparison pad outside vine contact. The same natural
Thornhold damage/stand episode supplies den and quill observations. Twitcher poses,
reload and cooldown are read concurrently from the adjacent safe observation lane.
Use the version's composed small list and all DLC; assert build/list identity.
Before mutation call designer_stage.py scene-begin with a unique recovery save and
complete digest. Preserve map, settings/static fields, ticks, incidents, weather,
actor health/jobs and fixture IDs. Restore save/settings and verify the digest on
success, failure or interruption. No flight, raid, fullscreen or focus. Twitcher
retains its owner-attended look requirement. No hostile raid pawns are staged.

Commands, each reading a per-scene packet supplied by the live driver:

- `python3 src/RimMandrake/LeaningScrub/validation_thorns.py scene_twitcher --evidence /absolute/twitcher/packet.json`
- `python3 src/RimMandrake/LeaningScrub/validation_thorns.py scene_thornhold_quill --evidence /absolute/quill/packet.json`
- `python3 src/RimMandrake/LeaningScrub/validation_thorns.py scene_thornhold_den --evidence /absolute/den/packet.json`

The table commands omit --evidence and read LSCRUB_THORNS_EVIDENCE instead. Missing
packets print UNMEASURED and exit nonzero. They never call a game or stage a scene.
The modcheck suite also exposes the three named scene functions; a context may set
thorns_evidence. This isolated module keeps unrelated validation.py deciders intact.

Packets contain scene (sc_twitcher/sc_thornhold_quill/sc_thornhold_den), build,
mod_list_hash, look_id, scene_fp, observations (a relative JSON filename within the
packet directory) and sha256 of the exact original normalized observation bytes.
Preserve raw bridge/combat/job transcripts, saves and ordinary-zoom temporal
captures beside them for the fresh judge. Hashing binds the normalized records;
the independent sealed judge validates their correspondence with raw evidence.
The fixture generator in selftest_thorns_checks.py is synthetic and forbidden as
live evidence. Never fill a field from an expectation or from the fixture.
check_thorns.ARMS lists required regimes, FIELDS lists mandatory observations and
the three predicate functions define the complete schema. These are normalized
record names, not guessed bridge member names. Missing channels are UNMEASURED.

Each arm records a stable actor identity and monotone engine ticks, with contiguous
phases whose individual duration is at most 6000 ticks (the existing scene contract).
At least 6000 total observed ticks establish exclusions. Upper recovery factor 4
requires two bounded observation phases; never warp a populated colony or silently
truncate that arm to 6000. On the quiet test lane collect the full production clock.

Twitcher: use growth below, at and above 0.5, master/lash-off, excluded downed/dead/
already-airborne actors, inside/outside contact (Chebyshev distance across the 3-by-3 neighborhood),
map-edge stands with at_map_edge recorded, multiple competing victims,
zero damage and UI damage/recovery endpoints (0.25..3 and 0.25..4). The zero setting
is a kernel challenge outside the UI slider, separate from the shipped UI arms.
Trace the MapComponent's natural strike events, not TryStrike calls. hits are
DamageInfo emissions (amount is requested damage before armor), with exact stand
source and victim target; victims are the eligible observed candidates. Record
one initial and one recovered strike, no intervening spent emission, and four
states: ready before first hit, spent after it, readyTick-1, readyTick. Capture
inspect plus actual ordinary-zoom pose, and the original saved/loaded ready tick
across mid-recovery reload. Keep traffic present for the recovered opportunity.
PASS: one lash, visible droop while spent, unchanged saved clock and one recovered
lash; excluded arms emit none. FAIL: random/static art with correct inspect,
repeated spent lash, premature/missing recovery, excluded victim or altered clock.

Quill: trace real Verb_MeleeAttackDamage combat and food-hunting tool events plus
an ordinary Scratch comparison and a fully armor-blocked quill. Observe source,
target, actual damage, corresponding wound delta, target body size/armor and
immediate before/after RM_VenomvineVenom severity. Combat tool is capacity
RM_ThornholdQuillLash -> maneuver -> RM_ThornholdQuill. No nearby vine contact or
other venom source may confound the observation. Read additionalHediffs from the
shipped DamageDef: 0.015 damage/body-size for successful non-hunting combat;
ordinary tools, hunting and fully blocked hits add none. XML quill venom has no
contact-venom switch, so no imaginary toggle exclusion is used. PASS: matching
attributed wound/venom and quiet controls. FAIL: missing venom/wound, hunting venom,
wrong dose or a nearby plant passed off as the source. The sealed look also reads
the observer's visible injury/venom presentation, not merely the normalized numbers.

Den: census every candidate vine and actual reachability before selection; accept
any equally nearest reachable den and bind HomeTether to that vine. Use no-vine and
blocked-vine controls, a closer blocked candidate and dense candidates beyond 40.
Select the den before changing stand/master switches or taming the actor; separate
selection-time records from the later defense arm. Den-off explicitly releases it
and retains a fallback home. Observe real external hits at inside/on/outside the
6-cell radius and a peaceful passerby; no direct ProofStand or StartStand may count.
Observe stand/master-off, downed, tamed and nonviolent controls. Trace the real
PostPostApplyDamage hook to RM_ThornholdStand with only the actual attacker as
aggression target. Observe attacker withdrawal/departure/downing/despawn, bounded
recovery and subsequent return toward home before the observation phase ends.
Reload retains den/home identity. Removing the den plant releases or repicks the
den; record that transition as released_den without inventing a new candidate.
PASS: nearest reachable binding, natural hit-triggered scoped defense, no attack on
the passerby, bounded recovery/return and preserved reload identity. FAIL: injected
aggression, wrong home or target, endless chase, aggression in excluded arms or lost
saved den. A scalar recovered flag is insufficient without the original temporal
job/state evidence read by the fresh judge.

Use judge_beside.py capture for temporal states in judge_look_scenes.json, then
request the matching live_game look on the published build without restaging.
The reader requires a valid unvoided seal with exact look/scene fingerprint/build/
list identity and explicit PASS for every bar listed by BARS. Scope alone is not a
verdict. No look returns UNMEASURED; faulty complete readings return FAIL. The fresh
judge receives records, captures and bars, never this builder's verdict.
