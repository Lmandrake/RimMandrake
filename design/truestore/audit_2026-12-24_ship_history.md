# Audit: which claims about the ship are his words, and which are not

Written on 2026-12-24, after his four card answers of about 8:06 PM PST. "This is part of the false history you keep making!"
This page traces each claim about the Utinni to words of his. Line numbers of the lore pages are those from **before** the
repair (RimMandrake commit `0d4245196c3`; HanSolo commit `1cc54b437^`), so that a reader can see what stood there.

- **Sources.** O = `infrastructure/state/ledger/events/OWNER.jsonl`; L = `infrastructure/state/ledger/events.jsonl`;
  S = `infrastructure/state/said/said.jsonl`; C = `infrastructure/state/canon.yml`; W = HanSolo
  `concepts/ShipsWill/ANSWERS.md`; the number is the line. TS = `design/truestore/`, RL = `design/Jawa/reconciled_lore/`.
- **NO SOURCE** means: the places in "Where I looked" were searched, and no words of his say it. It does not prove that he
  never said it. "Where I could not look" names the gap.
- **The rule used.** A NO SOURCE claim that his words of 8:06 PM contradict was deleted. Any other NO SOURCE claim moved from
  RULED to PROPOSED. The newest words win.

## His words of 2026-12-24, about 8:06 PM PST

| card | his words | source |
|---|---|---|
| the ship's wounds | "This is part of the false history you keep making! Please halt all “she” ship building and stories and restart those processes starting with our lore. What our version of this would be finding the wrecked machine factory pieces to restore the factory ship utinni and maybe some extra ancient guns and shields and other systems that may not have originally been there. Rakatan tech. Not held by random settlements. More like ancient ruins." | O 13403 |
| a small builder place dies when its heart is taken | "This is simply not true." | O 13404 |
| the woken makers | "We need to do design about this. These would be first generation Rakatans not the sad war children in the ancient dangers. Hostile. Powerful. Hateful." | O 13405 |
| sunlight and the machines of the six vaults | "That is not true. I do not endorse this." | O 13406 |

At 8:41 PM he typed more, on the two generations of Rakatans (S 1636): a war child asks "why are you flying around one of our ancient colonizer
ships?", and the original makers say "Thieves who have stolen our vessel, surrender as slaves or be destroyed." So "colonizer ship" and "our
vessel" are his, twice (2026-08-30 and 2026-12-24).

## The claims with NO SOURCE

### Contradicted by his words, and deleted

| claim | where it stood as true | his words |
|---|---|---|
| The ship is a Rakatan "initiator", one of the vessels that made or started this world | TS `the_ship.md:7`; RL `01_campaign.md:15`, `03_deep_history.md:210`, `06_the_ship.md:5`; `ANCIENTS_AS_RAKATA_SPEC.md:25, 135`; `CAMPAIGN_ARC_GATHER.md:20`; `FACTION_SPEC.md:819`; `divine_satiation_engine.md:345, 739`; `design/concepts/RustCathedral/design.md:80` | NO SOURCE for "initiator" anywhere. For terraforming he has older words; see "Two conflicts" |
| Under the nine gods a first purpose still runs; "the ship wants the planet"; a tenth strand | TS `the_ship.md:19`; RL `06_the_ship.md:34, 48-51`; `nine_voices_cast_bible.md:13, 131`; `V2_DREAMS.md:1136` | NO SOURCE |
| Every ruin on the planet is the work of the ship's own makers; a woken sleeper sees "an initiator with the wrong crew aboard" | TS `the_ship.md:10`; RL `03_deep_history.md:210-212`; `design/concepts/RustCathedral/design.md:80-82` | NO SOURCE. What he said a woken one says: "isn't that a colonizer ship you're riding in?!" (2026-08-30, C 1952); "one of our ancient colonizer ships" (2026-12-24, S 1636) |
| The ship too carries out its last instruction | TS `deep_history.md:40`; RL `03_deep_history.md:107-109` | NO SOURCE. The part about machines and sleepers is PROPOSED now |
| The ship is a "she", a person beside the nine gods and the Narrator | HanSolo `ShipsWill`, `AncientDangers`, `BlueDesert/sister_ship`; pronouns in most lore pages | Contradicted: "I’m worried you are saying her. That sounds like you’re not using the narrator and the nine gods." (2026-12-24, 3:10 PM, W 6), then the halt. Agents took "she" from ship talk; his own card answer of 2026-09-12 also says "She knows, because she can 'feel' (receive)" |
| Hearts sit in small builder places; a place dies when the heart is taken; the ship's wounds are pieces that it gave away | HanSolo `AncientDangers/DEEP_PASS.md:575`, `BARS.md:44-57`, `VISION.md:105`, `QUESTIONS_DEEP.md:24-42`; `StoneBelow` | NO SOURCE. "This is simply not true." Only the word "wounds" is his (S 1471) |
| Sunlight blinds the machines of the six vaults | HanSolo `ForsakenVaults` VISION, BARS, BUILD_PLAN (the whole light rule) | NO SOURCE. "That is not true. I do not endorse this." |
| The cold takes back a woken builder of the War Lab, so he cannot be kept | HanSolo `SpireAndWarLab` BARS, bar 20 | NO SOURCE. "We need to do design about this." |
| An old order silenced the hull | HanSolo `TheGate/VISION.md:62`, `BUILD_PLAN.md:105`; `SpireAndWarLab/TOWER_MERGE.md:46` | NO SOURCE |
| The sister ship is Krynytsa, the initiator that brought the world's water | HanSolo `BlueDesert/sister_ship/SISTER_SHIP.md:41-59`; `design/specs/2026-12-23-design-triage/designs.json:3430` | NO SOURCE for the name and the history. The ship itself is his (O 13390, 13392) |

### Not contradicted, and now PROPOSED

| claim | where it stood as RULED | his words |
|---|---|---|
| The hull lay dead since before the Cartel had a name for the sand | TS `the_ship.md:7`; RL `01_campaign.md:12`, `06_the_ship.md:7` | NO SOURCE for the age. He said "ancient vessel rusting in a Hutt scrap yard" (2026-12-20, O 13246). Removed from all three pages |
| The Jawa rename it the moment they take it; only the Narrator still says Kolyska | TS `the_ship.md:8-9` | NO SOURCE for the moment. The name is his (C 1838-1841) |
| The core was got in trade, is Rakatan, and was patterned so that it would obey | TS `the_ship.md:14` | NO SOURCE for trade, make and motive. He said "a carefully imprinted Jawa mind upon a truly ancient persona core" (2026-08-22, HanSolo `ShipStory/WORDS.md:48-52`) |
| A talk is with whoever answered; "the Cradle-Mind" is the crew's name | TS `the_ship.md:16-17` | NO SOURCE |
| Each god wants the ship as his own body | TS `the_ship.md:18`; RL `06_the_ship.md:44` | NO SOURCE |
| Near vaults something in the ship relaxes, and draws it there | TS `the_ship.md:20`; RL `06_the_ship.md:51-54` | NO SOURCE |
| What the ship hears shows as a turned receiver, a mark on a screen, an open hatch | TS `the_ship.md:22` | NO SOURCE for these signs. That it hears is his (2026-09-12) |
| Rooms sealed by trauma open when the ship recognises something | TS `the_ship.md`, "What the ship remembers" | NO SOURCE |
| The order Mill, Loom, Galley, Farm, Press, Machining Bay, Apothecary, Assembler | TS `the_ship.md`; C 2077-2078 | NO SOURCE for the list. That there is one fixed order is his (2026-09-04, C 2074-2076) |
| Carbonite shrine; the engine is the god; the lopsided arm; the stump; running lights; hammocks, altars, glyphs | TS `the_ship.md`, "What marks the ship"; RL `06_the_ship.md:120-128` | Listed as accepted by him on 2026-08-07; his words were not kept |
| The ghosts aboard are the old core's holograms of its dead crew | TS `nine_gods.md:69`; `divine_satiation_engine.md:541` ("RESOLVED 2026-08-08, user") | NO SOURCE: a paraphrase, no quotation |
| The Rakatans made this world habitable, brought metal down from the asteroids, built the vaults | TS `deep_history.md:8`; RL `03_deep_history.md:13-15` | He said "They were terraformers and mega builders." (2026-08-20). The rest is NO SOURCE |
| The four card answers of the afternoon: hands that carry a thing out, doors that stay shut, the Narrator's wish, old parts that heal him | TS `the_ship.md`, "Whose will it is"; W 5-8, 12-13 | He picked them before the halt; the explanations are option text that an agent wrote. "The gods judge, the Narrator remembers" stays, with the halt named beside it |

Astrofuel at 5 for each world tile was RULED and is now BUILT: a measured fact of the build, with no words of his.

## The claims that are his

| claim | his words, date, source |
|---|---|
| A factory ship and a wreck, restored from wrecked factory pieces in ancient ruins | 2026-12-24, O 13403; "how the factory ship is likely able to forge some of this stuff", 2026-10-09, O 252 |
| Rakatan technology, the look of the Rust Cathedral | "same culture / technology", 2026-12-23, S 1260; "that is the technology of the player's own vessel", 2026-08-29, C 1961-1970; "the Rakatan nature of the ship", 2026-10-02, O 192 |
| The old name | "when it was once known as the Cradle (Kolyska in their long dead tongue)", 2026-08-30, C 1838-1841 |
| Nine aboard, no one voice; a memory of having been whole | "there are nine dwelling within it speaking and there is no unified voice remaining", 2026-08-29, C 1930-1936 |
| The Narrator | "what is left of the original ship-mind", 2026-08-30, C 1832-1837 |
| The ship hears the mind under the Rust Cathedral | "receive ... the Ratakan transponder working on frequencies no longer used", 2026-09-12, RL `06_the_ship.md:56-61` |
| A will, and "wounds" | "The Ship is WILLFUL and will deeply care when you "add things to it."", 2026-12-24, 10:24 AM, S 1471. Whose will is open since the halt |
| It repairs; it does not build new | "only REPAIR factory modules, not build new ones", 2026-09-04, C 2069; also O 10283, 10289, 10296 and L 8527 |
| It wants only certain parts | "It likes what it is and doesn’t want deep redesign. Just repair.", 2026-10-01, O 140 |
| Knowledge worn away, rebuilt from the urns | 2026-09-04, C 2047-2058 ("near-verbatim", so partly the words of the agent who noted it) |
| Lasers, the anticraft caster, the hyperdrive | 2026-08-13 (`ship_legacy_armoury.md:6-9`); 2026-08-29, L 2885; 2026-10-12, O 410 |
| The sister ship | "The whole ship, doubling yours" and "Its computer wouldn't be corrupted by Jawa minds", 2026-12-24, O 13390, 13392 |

## Two conflicts in his own words

- **Terraforming against factory.** 2026-09-11: "The SHIP was terraforming. The RACE was evolving the planet towards
  terramanufacturing." (`infrastructure/state/items/closed/TERRAMANUFACTURE_CANON_1.md:37-38`). 2026-12-24: "factory ship".
  The newest words win. What the ship did in its first life is OPEN, his to design. "Colonizer ship" (2026-08-30, and again on
  2026-12-24 at 8:41 PM) is a third word; a factory ship may be a colonizer ship too, but he has not said how the two meet.
- **"Just repair" against extra systems.** 2026-10-01: the ship "doesn’t want deep redesign". 2026-12-24: "extra ancient guns and
  shields and other systems that may not have originally been there". Both stand on `the_ship.md`; how they meet is OPEN.

## How the false history began

- Commit `88b36371c73` (2026-08-15) wrote `design/Jawa/worldbuilding/the_forgotten_war.md` with the ruling "R-W5" under the
  heading "Owner's ruling". The section quotes no words of his. "Initiator", the founding of this world, and "her people's" ruins
  all come from there. Its ancestor is a line in `divine_satiation_engine.md`: "a COLONY TERRAFORMER (user, 2026-08-08)", a
  paraphrase.
- The merged lore pages copied it, the Truestore copied those and marked it RULED, and the HanSolo design runs built hearts,
  wounds and a sister on it. Each copy looked better sourced than the one before.

## Where I looked, and where I could not look

- **Looked:** both ledgers and the other seats' event files; `said.jsonl`; `canon.yml`; `design/RimMandrake/CLAUDE.history.md`;
  the `conversations/` folder (for "Kolyska" and "initiator" only); closed items; the git history of August; the WORDS and
  ANSWERS pages of HanSolo; his prompt history on Archmagi (nothing there on an initiator, on terraforming or on the ship's origin).
- **Could not look:** his sessions of 2026-08-06 to 08-09 and 2026-08-13 to 08-31. The oldest transcript on Archmagi and Guardian is
  from 2026-09-24. The work Macs were not searched. If he dictated R-W5 on 2026-08-15, the words are in a session that is gone from
  these two machines.

## Built text that still carries a claim

Nothing in this table was changed. Each string needs a new sentence, not only a removal, and the sentence belongs to the restarted design.
Line numbers are those of 2026-12-24.

| file | line | text | claim |
|---|---|---|---|
| `src/RimUtinni/ShipMemory/Languages/English/Keyed/RUT_ShipMemory.xml` | 4 | "She remembers the chains" | she |
| same file | 6, 8 | "When this hull was called Kolyska the old masters kept such things below"; "a room the Utinni had sealed off from herself" | sealed rooms; she |
| `src/RimUtinni/Atlas/Defs/AtlasEntryDefs/RUT_Atlas_Clan.xml` | 197, 241-244, 267, 270 | "she remembers the chains"; "She has carried this before."; "She did not know where she had been." | she; sealed memory |
| `src/RimUtinni/Atlas/Defs/AtlasEntryDefs/RUT_Atlas_World.xml` | 14, 15, 17 | "She has climbed above the storms." | she |
| `src/RimUtinni/CathedralPass/Defs/CathedralDescent/RUT_CathedralDescent_Address.xml` | 32 | "That is how she knew where the stair was." | she (the hearing itself is his) |
| `src/RimUtinni/CathedralPass/Defs/CathedralDescent/RUT_CathedralDescent_Opening.xml` | 43 | "This morning she put a mark on the map" | she; signs |
| `src/RimUtinni/CathedralPass/Defs/QuestScriptDefs/RUT_CathedralAssailantMissions.xml` | 108, 150, 178, 206 | "clears her screens without a word"; "her receivers have followed something" | she; signs |
| `src/RimUtinni/Rites/Defs/RUT_Rites_Research.xml` | 72 | "the ship holds still to listen to her own name" | she |
| `src/RimUtinni/StructureInjectionsRUT/Defs/VaultDungeons/QuestScriptDefs/RUT_VaultThaw.xml` | 685 | "said one word in the Cradle-register that the Jawa tongue does not have" | a ship that speaks for itself |
| `src/RimUtinni/UtinniPatches/Patches/AncientsAreRakata.xml` | 22-24 | a comment, not seen in play: "They made this world habitable ... and built the Utinni" | made this world |
| HanSolo `runs/ShipStory-20261224T024729Z/mod/Narrator/Defs/RUT_Narrator_Lines.xml` | 10, 28 | "It was called Kolyska once, by people who are not expected back."; "more than the vessel's makers managed at the end" | none is false by his words; line 28 hints at a history that he has not told |
| HanSolo same run, `mod/ShipMemory/Languages/English/Keyed/RUT_ShipMemory.xml` and `RUT_ShipMemory_More.xml` | 4, 6, 8, 11; 5, 7, 9, 11, 13, 17, 22 | "She remembers the sky", "the nursery", "the old hands", "her makers' things"; "The makers called this vessel the Cradle" | she; memories by part |
| HanSolo same run, `mod/Rites/Languages/English/Keyed/RUT_Rites_Council.xml`; `mod/Rites/Defs/RUT_Rites_Research.xml` | 44; 72 | "listen to her own name" (line 72); line 44's "Her" may be a god's word for another thing, not judged | she |
| HanSolo `runs/AncientDangers-20261225T035928Z/mod/Holdfasts` and `concepts/AncientDangers/source/Holdfasts` | `About/About.xml:11`; `Defs/RM_HF_Items.xml:34-251`; `Defs/RM_HF_Kinds.xml` | "Its heart can be taken."; "heart of the shade", "set heart of the water", and so on for each kind | hearts: the whole mod rests on it |
| HanSolo `concepts/StoneBelow/source/StoneBelow/Languages/English/Keyed/RUT_StoneBelow.xml` | 129, 130, 141, 142 | "The last wall is a wall of cups"; "The ship is held while something of the place is aboard" (ships off) | row of the wall of hearts; berth |
| HanSolo `concepts/SpireAndWarLab/source/SpireAndWarLab/Source/Later/Common/RUT_LaterSettings.cs` | 19, 54 | the switch `wokenStaffCanBeKept`, shipped off | the cold takes back the woken builders |

Two texts said "Kolyska" where a player should read The Utinni, with no false history in them. The name was changed on 2026-12-24 in
`src/RimStarWars/StarWarsRaces/Defs/XenotypeDefs/MandrakeJawaXenotype.xml:57` and
`src/RimUtinni/UtinniPatches/Defs/FactionDefs/JawaTribes.xml:68`. The clan's creed keeps "we found the Cradle" (`JawaTribes.xml:138`,
`src/Jawa/ideoligion/The Salvation.rid:1744-1745` and its `(PAINT-clean)` copy at 1225-1226): the old name is his. The backstories of the
Rakatan sleepers (`src/RimUtinni/PawnFlavor/Defs/Backstories_Rakata_Sleepers.xml:64, 143`) name terraformer parents, and his words of 2026-08-20 support that.

**Copies left as they are.** 68 files in HanSolo run folders still say "a Rakatan terraforming hulk" (other machines write those
folders). `design/truestore/trial_2026-12-23/` keeps the old answer "initiator" as the record of that trial.
`design/specs/2026-12-23-design-triage/designs.json` keeps the questions as they were put to him.

## The section "Whose will it is"

The Conductor asked for this section of `the_ship.md` and three lines of `nine_gods.md` in this audit. Of the section, "The gods
judge, the Narrator remembers" and "there is no she" stay RULED, each with his words; whose will the ship's is, is OPEN; the other lines
are PROPOSED. In `nine_gods.md`, the line on the nine who judge now names its date and the halt; the ghosts are PROPOSED.

## The check that would have refused it

`truestore_page.py check` is red when a page says "Each RULED line on this page cites his own words." and a line with no mark cites
no quotation and no ledger row of his. `the_ship.md` carries the sentence. It cannot tell his quotation from another person's.
