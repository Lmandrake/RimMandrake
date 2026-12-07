# Designer examples: the user's words behind the rules

This file is loaded only on an explicit request for an example or a rationale
(`roles/designer_manifest.json` `on_request`). No stage injects this file and no program loads it: the run that gets the
request opens it. A stage packet states every rule here
(`designer_dialogue.md`, `designer_write.md`, `designer_scene_contract.md`). This file holds the quotations and worked
examples that motivated those rules. This file adds no rule of its own. A ruling quoted here keeps the scope the user gave
it: a complaint about one object is not yet a universal rule.

## From the user's words to an acceptance line

The question each sheet answers, in the user's words: *"what are the human-perspective expectations we'd want to test to ensure
this passes a relentless build and validate"* (2026-11-03). What the user says when the user looks at the work is the raw material
for acceptance lines. All the quotes below are of that date. Each row is a candidate line for the mod that the
complaint was about. Carry a row to another mod only when the same object or behaviour is there.

| The user says | What is being tested | Candidate line |
|---|---|---|
| *"such a thin line I can't even see it"*, *"not just a vertical bar"* | Seen and recognised | At play zoom in game, someone who has not read the label says what it is, in every direction and state it has |
| *"looks as though it's down, yet it says it's up"*, *"Says "needs you 5" and yet I seem to be needed in a whole bunch of places"* | Picture agrees with the words | In each state, the drawing and the inspect text say the same thing |
| *"so that it's clear what they're doing"*, *"enigmatic"* | Parts explain themselves | Each visible part the user asked about: a viewer can say what it is for |
| *"stretching will NOT work, that would look ridiculous"*, *"appears to be "jumping up" in size"*, *"moving around without changing its facing"* | Motion | Through the change, the parts the user named keep their size and it faces the way it moves; a still cannot pass this |
| *"When I clicked on a button to raise/lower it, nothing happened"*, *"I can't click on the tree"* | It answers the user | Clicking what is drawn selects it; every order shows at once that it was taken, even while waiting for a colonist |
| *"Cartoonish and wholly not aligned with our modern art"*, *"It doesn't even look like ours"*, *"a regular-looking tree in a mushroom biome"*, *"The white is glaring."* | It belongs | Beside its neighbours, in place, a judge says it is of this world and this biome |
| *"You would never have a winch on the "enemy" side"*, *"shouldn't rot any faster than meat normally does"* | World logic | Written as the plain rule the user stated, with its reject case |

Cover the zoom that the user studies at as well as play zoom (*"so I can zoom in and study things"*).

**A look means using it.** When the user looks, the user clicks, orders and zooms (*"I just tried clicking Torres to go into the too
deep pit"*). That sitting found a creature that never turned and a staged pit that had flooded. No check caught either
defect. Sometimes the user finds a defect by eye that no leaf foresaw. That defect comes back to the Designer (*"that informs
Designer strongly and should be regularly re-incorporated"*).

## What draws requirements out of the user (2026-11-03)

These rules come from the user's sittings of 2026-11-03. Every quote in this section is the user's, of that date unless marked.
Evidence: `D:\ClaudeWork\rimmandrake\designer\mined_2026-11-03.md`. "Once so far" marks a rule from one instance.

**The user specifies by reacting, so show before you ask.**

- With nothing to look at, the user said *"Not sure how to handle that yet. Open question..."*. Shown a mock of that page, the user
  said *"The English write-up you provided here is superb. There are Stuck items that seem to beg a little more"*. The user
  then wrote a page of requirements.
- The first running page drew *"Much less Prose, this is intended to be a snapshot of what's running, not a narrative
  walk."*
- The first drawbridge sheet drew *"always show a little "still open" look"*.

Make a mock with skill `generating-images`, over our real art. Never ship a mock. Keep the mock in
`D:\ClaudeWork\rimmandrake\designer\` and link it from `log.md`. An exploration scene that the Conductor stages for you
never accepts a leaf. The Picture (mock or scene) passes the same pre-review as an ask: a fresh agent that is not the
author reviews it before the user sees it (`designer_dialogue.md` §A turn with the user, part 5). Cheapest form first:
*"We should prototype in markdowns first so I don't have you chasing design all over the place in the meantime."*
(2026-11-02). First sight changes the definition (*"it needs to be much more streamlined"*, *"Try again."*). First sight
also draws demands that nobody asked about (*"OMG we should do an audit to ensure that we need all these timers."*).

**Every picture says what it is, and a mock never accepts.**

The user had to ask *"these are just renders, not actual in game art, correct?"*, *"I also have no idea what the little
build area of flooring is"* and *"is the pond supposed to be connected to the canal?"* A mock picks a direction: *"You'll
find this might not predict how they'll look in the game when connected in various ways"*.

- A status page's mock is nearly the page. A mock of a game object is not nearly the object. So the user's reaction to a mock
  of a game object settles less.
- Stills that an agent called good met *"This is all not the expected human experience here."* in the game.

**Walk the user through the decision without being asked** (*"walk me through what precisely I'm deciding"*). Before the user had
looked, the user said *"I will need to review them for awhile, not yet ready to answer you"*.

**Say the assumption under each cost, as yours.** The user can kill an assumption that you state.

- A line said that the winch might land on the enemy's bank. The line flagged this as our untested reasoning. It drew
  *"No, the winch would always be on the hinged-side"*.
- A stated limit of two urgent items drew *"No limits on how many can be requested"* and a design of the user's own.
- The user's test is the world's logic: *"that makes no sense"*, *"that would be strange"*, *"wouldn't the water run back into
  the pond?"*
- A ruling against one bad picture is not yet general. *"VERY weird image ... Ropes should now be slack and
  disconnected."* (2026-10-23) became *"still connected when it's in its raised state (to the winch side)"*. The change
  came minutes after the walk-through listed the ruling as settled.

**"Unproven" on the ledger may only mean unrecorded.** *"wake-on-LAN was in fact already tested successfully, not sure
why you don't know that."*; *"The power cut test was already run"*. The user may have exercised a row by hand. Before you plan
around such a row, ask the user in a phrase.

**Recommend, and name what you judged on** (*"Cards but also your recommendation and why."*).

- The user overturns freely on design. The user typed the user's own answers on the cards that shaped one design. So give the
  recommendation.
- In one case, option A had our recommendation, GPT and a blind reader behind it. All three judged on one test: *can
  you tell up from down*.
- The user chose B because *"the Gate reads like the doorway that it really is, seems to fit into Rimworld better for me"*.
  Nobody set that test for any of the three.
- A judge answers only what it was asked (once so far).

**A reply is the start of a burst.** The user keeps looking while the user types: *"Oh, I now see that in the lower left..."*. Then
cables, materials, stepped motion and bridge sizes came within minutes; *"And the Titan resources shouldn't rot..."*. The user
closes with a check: *"Have I provided enough guidance here?"*, *"Make sense?"*.

**Keep asks ready for when the user is waiting.** *"Give me cards now while I wait thanks."* *"Any question cards while I
wait? Happy to help on any items of taste or something tricky."* A ready ask sits in `record.json` (status draft, review
pass).

**Ask the form per surface; never infer it.** A surface is one page or view that the user reads, or one moment of play that
tells the player something. The form is how a reader takes the text in: a glance at a snapshot, or a
read of a write-up.

- On one day the user wrote *"Much less Prose, this is intended to be a snapshot of what's running, not a narrative walk."*
  Of another page, the user wrote *"The English write-up you provided here is superb."* The reader's job decides, and the
  unit is the reader's (*"Organize by Mod"*; *"Yes on the descriptions from the player point of view."*). So the
  reader's job decides the form, and the reader's unit decides how to group the text.
- In a mod, say which moments are a glance and which a read, in the player's nouns.

**Plain words, and an example for any term you coin.** *""The test never named a live state" gets a human to look baffled and ask
"what? could you give an example?""*; *"Some cryptic one: workers may not install"*.

**Ask the user's intent before staging, and show one feature at a time.**

- Before anyone stages a scene for the user, put the user's intent for the scene in `log.md`, in one line. The line says what the user
  wants the scene to prove, in the user's words if the user gave them.
- The user once wrote *"I'm confused how the carcass summoning scavengers and visitors relates to the coming of a new titan
  threat."* Once someone told the user, the user wrote the tests unaided: *"So the true test might be to have the titan stomp across the
  map ... THEN force-kill it"*.
- Corpse camps and titan passage were two bundled features in one item.

Authority: a Conductor instruction carries the user's authority (`--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`), never the user's quotation; the rules are in `designer.md`.
