# Pyrelands Mechanics: the Deep Desert Tribes come to harvest the fire

## his words
- 2026-11-05, on the root paragraph: "If you try to pick the scorchfruit during one of their events, they issue warnings, then attack to drive you away (not a full blown raid, just defense of the fruit). Actually just remove the count thing... that's a mechanic we don't even need. They can't see you all the time. And never do they react to an animal doing something to blame the player. Attacking them overtly makes them raid you back of course, and they may continue to do so later."
- 2026-11-05, by card, which scorch-fruit is theirs: "Their scar, no goodwill"
- 2026-11-05, by card, the visit at the fire: "Pick and carry off"
- 2026-11-05, by card, the face of the Tribes: "The rite party"
- 2026-11-05, by card, the north star: "Yes, validate"

## does
- [leaf:rite_party_arrives] Now and then a scheduled burn arrives with a small Tribes party walking in off the sand, and the grass catches where they stand. OWNER:1793895903357725756
- [leaf:rite_harvests_behind_front] The party picks scorch-fruit in the black behind the front and never steps into the flames
- [leaf:rite_leaves_with_fruit] The party walks off the map carrying what it picked, none dropped at the exit
- [leaf:visit_picks_and_leaves] With a lot of fire standing, a peaceful Tribes group walks in, picks in the black and carries it off. OWNER:1793898838472369653, owed
- [leaf:fruit_defence_warns_then_drives] A colonist picking in their scar is warned, then attacked until it leaves; no goodwill lost, no raid, fighting back included. OWNER:1793895903357725756, owed
- [leaf:fruit_defence_their_scar_only] Only the scar the party is harvesting is defended. OWNER:1793898835366988441
- [leaf:attack_brings_raids] Attacking them openly turns them hostile and they raid you, maybe again later: vanilla hostility
- [leaf:no_arson_tally] No count of your colony's fires: no raid, goodwill loss or warning for them. OWNER:1793895903357725756, owed removal
- [leaf:no_animal_blame] Nothing an animal does counts against you. OWNER:1793895903357725756
- [leaf:switches_each_stop_their_feature] Rite, visit and fruit defence each switch off alone; all off, the map plays as an ordinary Pyrelands map
- [leaf:walk_tribes_season] The whole bar: a rite with a colonist warned off, a visit, colony fires that draw nothing; a reload mid-way and a second order give the same ending

## does not
- [advisory] How often a rite comes, how much fire calls a visit, party size, harvest hours and carry per pawn are playtest tuning
- [floor:worldgen] No worldgen of any kind
- [floor:multiplayer] No multiplayer support

## waived

## open

## delegated
- Raid-back is vanilla faction hostility; nothing extra is built. You can undo it
- A colonist fighting back during the drive-off is self-defence: no war, no raids. You can undo it
- The warning is a message naming the Tribes plus a harvester walking to the picker; only the picker is attacked, only until it leaves the scar. You can undo it
- The visit defends the burned ground it is harvesting, the same reach as the rite. You can undo it
- The visit, the arson removal, the switches and the thornvine patch are checked by their own scenes rather than a second showcase: none adds enough new ground
- The bridge call that sends a rite on demand is a check (C_rite_force_hook), not a bar: no player sees it

## pruning
- rite_party_arrives: his root, a small Tribes party walks in and the line catches where they stand, OWNER:1793895903357725756
- rite_harvests_behind_front: his root, they work the black behind the front without stepping into the flames
- rite_leaves_with_fruit: his root, they leave carrying what they took
- visit_picks_and_leaves: his card, pick and carry off, OWNER:1793898838472369653
- fruit_defence_warns_then_drives: his words, warnings then attack to drive you away, not a raid, OWNER:1793895903357725756
- fruit_defence_their_scar_only: his card, their scar, no goodwill, OWNER:1793898835366988441
- attack_brings_raids: his words, attacking them overtly makes them raid you back
- no_arson_tally: his words, just remove the count thing
- no_animal_blame: his words, never do they react to an animal doing something
- switches_each_stop_their_feature: the standing ruling on superb Mod Settings and the north star's must-be-true line
- walk_tribes_season: failure mode 1, nothing has run live end to end
