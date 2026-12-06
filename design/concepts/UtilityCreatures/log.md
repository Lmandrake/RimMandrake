# UtilityCreatures Designer log

The verbatim record of each turn with him: what was sent, what he answered. `record.json` is the working record.

## 2026-12-05 turn 1 (run rm-role-designer-1796517945), sent about 5:10 PM PST

Text: `design/concepts/UtilityCreatures/turn_01.md`. It lists what his words settle, then the Claim
(`record.json` `root_draft`), its Attack and its Picture. Nothing of the mod is built, so no look is offered.

### Asks sent (three)

1. **a_root:** Is the paragraph under Claim the mod? Say "yes", or change any word. You picked "Two animals, dig and
   cut", whose cost named the feller's "own unordered behaviour to design", so both animals have a habit. What must a
   habit give you that one dust mark a day does not? A phrase is enough, such as "something I can use", "a change I
   can read on the map" or "a risk I must manage".
2. **a_which_animals:** Which are the first two animals: (a) two new species of ours, (b) two animals the player
   already has that gain the trained job, (c) one of each? In a phrase, what are they? Recommended (a).
3. **a_digger_habit:** With no order, what does the first digger dig by itself: (a) marks only, (b) real pits away
   from home, (c) rock? Recommended (a).

The full ask texts are in `turn_01.md` and `record.json`.

### Review

Three fresh reads (`stage1_review.json`); the page's Review section says what each struck and what changed. a_root
passed on the third read; the other two on the first.

### Held for stage 2

`ask_cutter_own_behaviour`, `ask_ordered_dig_result`, `ask_training_form` (drafts).

## 2026-12-05 his answers to turn 1 (cards of 5:15 PM PST, recorded 5:21-5:22 PM PST)

- **a_root** (OWNER:1796520107795814366): "3+4. These are powerful beasts, otherwise why bother? One command could be to
  "clear an area of trees" or "dig a big pit." It is not intended to be refined work, that is for colonists. Left
  unpenned and neglected, they mostly are peaceful and benign but occasionally go "work" something unintended because it
  is nearby, wanted or no. So the digger should be penned on non-diggable ground, and the feller away from fellable
  trees, or else give it a penned area of the map to surrender to its nature. They should also each be given a natural
  "consequence" of their behavior: the tree-feller occasionally poops out a baby tree of the kind it felled recently, to
  slowly replant them. And the digger occasionally fills in a pit given the raw materials that dump out of a pit when
  dug. That's their nature: both up and down, plus and minus. The colonists command them in a way to achieve meaningful
  change, with control, training, forethought in access control."
- **a_which_animals** (OWNER:1796520119857652043), by card: "Two new species of ours (Recommended)".
- **a_digger_habit** (OWNER:1796520133053919133): "Both 2 + 3".

He changed the Claim rather than saying "yes", so the root is redrafted and asked again.

## 2026-12-05 turn 2 (run rm-role-designer-1796520466), sent about 5:45 PM PST

Text: `design/concepts/UtilityCreatures/turn_02.md`. Claim redrafted from his answers (`record.json` `root_draft`).

### Asks sent (two)

1. **a_root_2:** Is the paragraph under Claim the mod now? Yes, or change any word. A "yes" does not decide
   a_command_size.
2. **a_command_size:** One command is (a) one drag over an area (one stand of trees, one pit's footprint) or (b) one
   click, one tree or one square, as his card of 2026-11-27 picked. Recommended (a), from his newer words; it removes
   the "individual clicking" cost of his balance answer.

### Review

One fresh read (rm-judge acd476790ab008c28): both pass; three fixes taken (see the page's Review section).

## 2026-12-05 his answers to turn 2 (by card, 9:50 PM PST), read by run rm-role-designer-1796536398

- **a_root_2** (OWNER:1796536251217112774), by card: "Yes, this is the mod (Recommended)". The card showed the Claim
  shortened; that card text is `record.json` `root`.
- **a_command_size** (OWNER:1796536263089556438), by card: "One drag over an area (Recommended)". Not picked: "One
  click, one tree or square", "A drag that survives a break".

Stage 1 is done. Contradiction c_command_size is resolved: one drag over an area replaces his card of 2026-11-27.

## 2026-12-05 stage 2, the edge (run rm-role-designer-1796536723), about 10:05 PM PST

No ask went to him. Each edge was taken delegated under the Evidence-for-Ask rule, on two ledger notes
(CONDUCTOR:1796536916576167845, CONDUCTOR:1796537016162123963). The calls are `record.json` decisions
d_training_trainable, d_ordered_pit_depth, d_not_vanilla_dig, d_command_reads_like_attack_target, d_habit_sign,
d_command_leaves_pen, d_reload_not_interruption, d_yield_as_colonist, d_sapling_where_it_grows, d_feller_bounded_by_pen
and d_digger_reach_pen_only.

- Drafted for him and struck: a_digger_reach (whether the home area bounds the digger's own rock mining and its
  filling-back of pits). A fresh Opus read (rm-judge a3e716d97bc0a2b6d) struck it as already answered: he picked rock
  mining with no bound on a card that named the cost "tunnels where he did not choose", and named the pen as the
  control. Taken as d_digger_reach_pen_only. One card from him undoes it.
- Struck as taken: ask_ordered_dig_result (d_ordered_pit_depth), ask_training_form (d_training_trainable),
  ask_home_area_rock (widened into a_digger_reach).
- Resolved: c_vanilla_dig_trainable (our digger does not carry vanilla Dig), c_vanilla_attack_target (the command reads
  like AttackTarget).
