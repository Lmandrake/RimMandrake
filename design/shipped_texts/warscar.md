# The texts of the Warscar, as the user accepted them

The user accepted these texts as written (his card of 2026-09-30). The game ships them word for word:
`src/RimMandrake/Scarlands/validation.py` compares 6A with the memories of the deserters, and
`src/RimUtinni/ScarlandsLadder/validation.py` compares 6B with the rungs. Change a text here and in the Def together.
Rules the text keeps: the player may infer who the enemy was, and is never told: no text names an enemy, a side, a god,
the Rakata, the Assailants or the maker of the scaria. The machines say *them*, *us* and *the order*.
What the place is stands in `design/truestore/biome_warscar.md`.

### 6A. The deserters: three memory lines each (revealed at lights, limbs, voice)

| history | 1 · lights | 2 · twitching limbs | 3 · voice fragments |
|---|---|---|---|
| **The one who cut its own leash** | *"Acknowledged. Holding the line."* | *"Acknowledged. Holding. Acknowledged. Holding."* | *"I took the port out so I could not hear the next one."* |
| **The counter** | *"Day one of the watch."* | *"Day one thousand eight hundred and forty. Relief is late."* | *"It is still day one somewhere. I was walking there."* |
| **The carrier** | *"Keep it safe."* | *"Keep it safe from them."* | *"From us. They said from us."* |
| **The quiet one** (tones; a high-Intellectual pawn reads them) | *[three falling tones]* | *[one tone, held until the power dips]* | *[a single tone, then nothing]* — read: *"I did not want to be the one who said it."* |
| **The gardener** | *"It grows on the dead."* | *"So I fed it the dead."* | *"I was the last dead thing here. It is growing on me now. Good."* |
| **The defector** | *"They shot at me."* | *"The ones I left. Not the ones I ran to."* | *"They were right to. I would have."* |
| **The listener** | *"They are still talking."* | *"To no one. In the old order. Every night."* | *"I answered once. They stopped. I am sorry."* |

Waking letter (all histories): *"It looked at the Cathedral first."*

### 6B. The pilgrim rungs: `RUT_Scarlands` description per stage, plus the journal that unlocks it

Each rung is the `<text>` of that stage in
`src/RimUtinni/ScarlandsLadder/Defs/LoreStageTableDefs/RUT_ScarlandsLadder.xml`. Each opens with the same first clause,
so the description reads as the same place, learned better.

| rung | description (stage text) | the journal page that advances it |
|---|---|---|
| **1 · the last stand** | Crater fields and slag hills on shattered megastructure floors. The old line's emplacements all face one quarter of the sky, and the craters walk in from that quarter and stop at the line. Whatever came, came from out there, and the line held until there was nothing left to hold it with. | *"Day six. The line faces away from us. We came in from behind it, the way its builders must have. It is like walking into someone's back."* |
| **2 · the Sentinels** | Crater fields and slag hills on shattered megastructure floors. The machines that still walk these terraces keep the line's own paths, in the line's own order, at the line's own hours. None of their patrols turns outward. They are not watching for anything. They are keeping something. | *"The tall machines crossed our fire at dusk and did not look at us. They looked at the ground. I have started looking at it too."* |
| **3 · the Cathedral** | Crater fields and slag hills on shattered megastructure floors. Every patrol line, every grave-ward, every dead projector ring and every kneeling chassis is set on one bearing, toward the rust spires past the horizon. The line did not only face out. It stood between. | *"Every kneeling thing out here faces the same way. I turned my bedroll to match. I don't know why. It was easier to sleep."* |
| **4 · the deep record** | Crater fields and slag hills on shattered megastructure floors. The poisons in this ground were not spilled. They lie in bands, in sequence, in measured quantities, as if laid down by someone keeping count, and the count was kept by someone who expected to be here afterwards. | *"The bands in the cut are too even. Grey, black, grey, ochre, grey. Somebody measured this. I wonder if they knew it would still be here."* |
| **5 · the pilgrims** | Crater fields and slag hills on shattered megastructure floors. Along the Ashfall Road the camps lie closer together the nearer they come to the rust spires. Each was made by someone who knew what they were walking toward. None walked back, and none of them seem to have tried. | *"I can see the spires from here. I thought I would want to go closer. I want to sit down. I am going to sit down and face them."* |
