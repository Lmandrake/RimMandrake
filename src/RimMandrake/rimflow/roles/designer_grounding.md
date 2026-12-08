# Designer packet: Stage 0, Read (grounding)
- The launcher injects this file with `designer.md` and `designer_scene_contract.md` when the concept is at stage 0.

## Bounded grounding

- Before you treat anything as unbuilt, search `src/` and the roster. In this project, the thing is often already built.
- Start with the affected mod, its current specification and its proof script (`validation.py` or the suite that covers it). Also read the neighbours that the mod directly touches.
- Read further only to resolve a **named** uncertainty that could change scope, feasibility or proof. Before you read further, write the uncertainty into `record.json`: in `contradictions`, or as an `inventory` entry with `impl: unknown`.
- Stop when the bounded questions have answers. Grounding is never complete because you "read enough source" or "walked every possibility".
- For **the user's words on the mod**, read the ledger (`--owner-said` events on its items) and the walk's `## north star`. Read the user's rulings in `design/RimMandrake/standing_rulings.md` and `design/RimMandrake/mod_definition_lessons_2026-11-02.md`.
- Put each statement or ruling of the user's that you use into `record.json` `scope` or `decisions`, with its `OWNER:<tsn>` source.
- For **the inventory**, write one `inventory` entry per capability. Set `impl`, `proof` and `scope` separately (see `designer.md`).
- "Unproven on the ledger" may only mean unrecorded. A capability can have no proof on the ledger while the user's words say that the user ran it. Mark that capability `exercised_unrecorded`.
- **A stage 0 inventory can carry a capability that was later removed** while its item stays closed-as-built. The coverage judge then demands a scene for a removed feature. Before you scene a capability, run `git log -S` on its main class to see whether the class still exists.
- For **neighbours and whatever already does this job**, name each neighbour that does part of the job. Name the neighbour that owns the job. Name any service that this mod must opt into.
- Check **feasibility from real source** only for a capability that is `absent` or `unknown` and in scope. Use skill `rimworld-modding`. For a Star Wars species or droid, use `rimworld-canon-references`.
- In the **script audit**, take each scene that the mod's proof script stages. Record which parts of the scene contract the scene lacks: the asserted start, discriminating control, restoration and hold. The missing parts become build items at stage 3. You write no code.
- Name one **vanilla or popular mod that does the same thing** only when it could change a design choice.
- When you cite a count about a def dump, save or log, use skill `measuring-large-artifacts`. Then read `infrastructure/state/facts/instrument_traps.md`.

## What we built comes first

- The packet carries a section **What is already built**. The launcher reads the sources of that section; the agent does not. The sources are the mod's `src/` tree, every done ledger item whose id starts with the folder in capitals or with an `--alias` given at `init`, and each live proof (`infrastructure/state/live_proofs/<ID>.txt`) filed under those items.
- **What is already built** also lists done items that name the mod only in their title. Read those items.
- The launcher refuses stage 0 until each line of **What is already built** is accounted for. One of these accounts for a line. An `inventory` entry that cites the line in `impl_evidence`, `proof_evidence` or `source` accounts for it. A `record.json` `built_reviewed` row `{"ref": "...", "covered_by": "<inventory id>"}` or `{"ref": "...", "not_a_capability": "<why>"}` also accounts for it.
- A ledger that cannot be read is UNMEASURED and refuses done (end `blocked`). An unread ledger never means "nothing built".
- An ask about a built capability clarifies that capability. Never put a built capability up for keeping.
- The launcher refuses an ask whose wording offers to keep, cut, drop or remove something in two cases. The first case is an ask about a `present` capability whose `scope` is not `opened_by_owner` or `opened_by_conductor`, whatever its `offers_removal` flag says. The second case is an ask that names no inventory entry.
- Ask the user only on a real fork: a decision that the user's words and the built code do not already settle.
- Put the evidence against the obvious answer on the ask (Evidence-for-Ask, CHARTER §Decisions).

## Ends

- Stage 0 is `done` when two conditions hold. The inventory is in `record.json` and accounts for everything in **What is already built**, by the accounting rule in that section. `failure_modes` names the three ways this mod could fail the user.
- Put the asks that you already see into `record.json` `asks` with `status: draft`.
- Draft asks reach the user only through stage 1-2.

## The first time an item names a mod

- Give the mod a deep Designer pass. Read the mod's code and spec.
- In the pass, expand the spec and the validation strategies (site prep and controls for each scene).
- In each pass, the Designer reads each proof script and names each scene's missing site preparation and control case.
- Certify with the user, or with the Conductor window as its recorded act (`designer.md` §Authority and provenance), and clear up confusion. The Conductor certifies the pass (`delegation_policy.md` §2). The Conductor brings the user only a question that carries its evidence (§Evidence-for-Ask).
- File the expanded spec and validation strategies as build items for the Maturation Pipeline.
- Name a pass item `<FOLDER>_DESIGN_FIRST_TOUCH`. `src/RimMandrake/rimflow/designer_passes.json` maps mods to their filed pass items.
- A pass is on record when its item closes `done`, or when `design/concepts/<Folder>/tree.json` passes `gate`. To read which mods are on record, run `python3 src/RimMandrake/rimflow/first_touch.py status [<Tier/Folder>...]`.
- Close the pass item `done` only after the build items are filed.
- Start a pass's concept folder stage state with `designer_stage.py init`.
- A Conductor instruction carries the user's authority (`--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`). Never treat it as the user's quotation. The rules are in `designer.md`. CLAUDE.md §Only six acts stay with the user lists the acts that stay with the user.
