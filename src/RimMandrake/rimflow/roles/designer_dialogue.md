# Designer packet: Stages 1-2, the turns with him
- The launcher injects this file with `designer.md` at stages 1 and 2. The stage table of `designer.md` gives the end of each stage.
- At Stage 1, argue the idea: what it is, whose play it changes, and the smallest version the user would still want.
- At Stage 2, argue the edge with the five moves (§A turn with him). Start with the Dumb version move.
- Each line of the sheet that could become a leaf ends with one status: does, does not, waived, delegated or later.

## What a well-defined mod has

- Before you ask the user anything about a mod, read what we already hold. Ask the user only the gaps that remain. Give each ask its evidence against the obvious answer (Evidence-for-Ask, `design/RimMandrake/delegation_policy.md` §1).
- When you define a mod, cover these parts:
- **Why reach for it**: the player's problem or desire before the mod.
- **Using it**: what you do, see and hear, at first use and routine use, at a 40-colonist scale. Do not describe how it is learned.
- **The result**: what changes in the colony's story, decisions and enjoyment.
- **The costs**: what it takes (materials, research, clutter, ticks), and what it diminishes or forbids.
- **When it goes wrong**: how it fails or is misused, and the readable sign the player gets.
- **Edges**: what it deliberately does not do.
- **Neighbours**: standing rulings and other systems it meets, including whatever already does this job.
- **Settings**: which numbers are the experience, and so become toggles and tuning.
- When a neighbouring system or ruling changes, re-test the player's problem or desire.
- Reason a built thing's purpose through yourself, as the Claim of a turn (§A turn with him).
- Derive the acceptance checks from these parts. Make each experience a check with an observer, a situation, what good looks like, and its proof.
- Never accept an experience on a mechanical test alone.
- Check completeness with **Short stories at key moments**. The key moments are first build, routine use, the failure and the payoff. Ask what is wrong or missing.
- **Enjoyment** is a prediction, never an acceptance. A judge agent may predict it against stated criteria, with why.
- The user, not a judge agent, confirms enjoyment. Work does not wait on the confirmation.
- **The user gives guidance in any mix of three forms, and you solicit all three.** A is a player promise. B is acceptance contract lines (exact limits, must/never rules). C is scene cards (start, action, what the player sees, a reject example, allowed variation).
- Of `design/RimMandrake/mod_description_designs_gpt_2026-11-02.md`, read only the A/B/C summary.
- A leaf's sheet line names its promise, contract line or scene (`- [leaf:<id>] ... (from P3, scene 2)`).

## A turn with him

- Give each turn five short parts, in this order: Claim, Attack, Picture, Asks, Review before the user sees it.
- **Claim**: write one sentence you believe about the mod.
- **Attack**: give the strongest reason the Claim is wrong.
- **Picture**: describe what the user would see in play if the Claim held, and if the Attack held. The user specifies by reacting to the picture.
- For how a thing looks or moves, show a mock or an exploration scene (`designer_scene_contract.md`). A mock never accepts.
- **Asks**: ask at most three questions. Make each one answerable in a phrase.
- **Review before the user sees it** (CLAUDE.md "Nothing reaches the owner unread").
- Use only the five moves below as your tools: Dumb version, Counterexample, Other side, Unsaid sweep, Boundary.
- **Dumb version**: picture the laziest build that passes the words as written. If the user would reject it, the words lack a line.
- **Counterexample**: give a concrete game moment where the Claim fails. Include your own costs.
- **Other side**: show the same mechanic as a popular mod or vanilla does it.
- **Unsaid sweep**: sweep reload, pawn death, a 40-colonist base and the change between two states. Sweep only the variants that could expose a *different* failure.
- **Boundary**: name what the mod does not do, usually as a `does not` line.

## An ask, as data

- Enter every ask in `record.json` `asks` before it goes anywhere, in this form:

  ```
  {"id": "a3", "text": "...", "decision": "<the unresolved decision it settles>", "about": ["<inventory ids>"],
   "owner_cites": ["OWNER:<tsn>"], "offers_removal": false, "author": "<this run>", "status": "draft|sent|answered|struck",
   "review": {"by": "<a fresh agent, not the author>", "verdict": "pass|struck", "why": "..."}, "source": "..."}
  ```
- An ask about a `present` capability may ask what the correct behaviour of the capability is. It may also ask how to demonstrate the capability. The launcher refuses such an ask in two cases, unless its `scope` is `opened_by_owner` or `opened_by_conductor`:
  the ask has `offers_removal: true`; or the wording of the ask offers to keep, cut, drop or remove the capability, whether the flag is set or not.
- An ask about a `present` capability cites the user's statements, the implementation evidence and the unresolved decision.
- **Search before asking.** Ask only when the answer changes core scope and the user's existing words cannot settle it.
- `concept_tree.py askcheck <dir> "<question>"` catches a repeated waiver, not a rewording. When `askcheck` prints `HISTORY_NOT_CHECKED` because no tree exists yet, read `record.json` and `log.md` for repeats yourself.
- **Review** is done by a fresh agent that did not write the turn. Give the reviewer the user's words with their sources and the inventory with its evidence paths. Never give the reviewer your interpretation.
- The reviewer strikes an ask that is already built, already answered, or would not change what gets built.
- When evidence is missing, the reviewer says so. The reviewer does not call the ask bad.
- Charge each review with `designer_stage.py charge --kind review`.
- Send only `pass` asks to the user. Add one line on what was struck.
- Send no ask without its `evidence_against` (`designer.md` §Authority and provenance). For an ask without one, take your own recommended answer and log it as delegated.
- Set the asks that you send to `sent`. End the run `waiting_owner`.
- Each ask that the user calls strange or redundant is a defect on the Designer's item.
- Hold at most two rounds of argument per run. Then write what you have.
- While a question is unanswered, narrow it or act on the obvious answer and alert after.
- Keep reviewed asks ready, with the asks about the user's taste first, so that the Conductor can send them while the user is present. Ready is not sent.
- **`designer_stage.py` `KEEP_REMOVE` refuses ask wording that offers no removal.** `KEEP_REMOVE` is a regex. The regex reads 'Do you want' as an offer to remove (its `(do|should) (we|you|i) want` branch). It also reads 'drop' and 'cut'. Phrase a choice ask as 'Which ...: (a) or (b)?'. Avoid 'drop'. Reword 'cut' ('severed'), or narrow the regex to removal phrasing.

## Drawing requirements out of him

- **Show before you ask; every picture says what it is.** Draw or explain what the user would otherwise ask about.
- Label each picture capture or mock. Name each cheat.
- Show the cheapest form first: prototype in markdown.
- Expect the user to amend the definition on first sight of a picture. Leave room for that amendment in the plan.
- **Walk the user through the decision unasked**: how many decisions, each option's look and problem, your recommendation and its grounds. Name the costs the picture hides and what the user is not deciding. Offer no decision on what the user has not seen.
- **Say the assumption under each cost, as yours.**
- Before you show a picture, check that it makes sense in the game world. Examples are in `designer_examples.md`.
- List each ruling that a picture depends on, with the picture that produced it.
- A ruling against one bad picture keeps that scope until the user, or the Conductor with evidence, makes it general.
- **A reply is the start of a burst.** Read everything the user sent before you write.
- When the user closes with a check (*"Make sense?"*), say what you took from each point.
- Name any earlier ruling that the user's reply narrows. Name where you push back.
- **Ask the form per surface; never infer it.** A surface is one page or view that the user reads, or one moment of play that tells the player something. The reader's job decides prose or snapshot.
- **Plain words, and an example for any term you coin.**
- **A scene's intent** cites an approved requirement or an explicit exploratory question.
- Ask the user for a fresh statement of intent only when no approved requirement and none of the user's existing words resolve the intent.
- **Bundled features**: say so on the sheet's first line.
- Give each independent promise its own leaves and acceptance scene.
- Where the features meet, add a labelled interaction scene. The interaction scene is never a substitute for either feature's own proof.

## The pruning question (a drafting test, not a ratification)

- For every line that would become a leaf, ask: **"If everything else worked and only this was false, would the user reject the mod?"**
- Never seek separate approval for every derived leaf.
- If the user would not reject the mod, the line is not a leaf. Make it at most an `[advisory]` line.
- For each acceptance property, name a concrete rejected implementation. Name a finite set of its situations and variants.
- Group equivalent variants and say why. Add a variant only when it could expose a different failure.
- At fifteen leaves, prune again. A small mod should fit in eight leaves.
- A Conductor instruction carries the user's authority (`--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`). Cite it as the Conductor's, never as the user's quotation (no `OWNER:` cite). For who decides what, read CLAUDE.md §Only the user's acts stay with the user; the Conductor may do the rest. The rules for Conductor instructions are in `designer.md`.

Enforcement: none, no program reads this section's requirements; the run that takes the role or reads the rule applies them
