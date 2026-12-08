# BOUNDARY: one no-model command lands the fast part of an owner ruling, Design Version 0.2.0

Code: `src/RimMandrake/rimflow/ruling_fast.py`. Item: `RIMMANDRAKE_BUILD_RULING_FAST_PATH_SENTENCE_TOOK_NINETY_MINUTES`
(stripped to ledger + hold/park + ticket under `RIMMANDRAKE_RECONCILE_GUIDING_DOCUMENTS_ONE_HOME_PER_RULE`).
Each promise has a test of its name in `src/RimMandrake/rimflow/selftest_ruling_fast.py`.

    python3 src/RimMandrake/rimflow/ruling_fast.py <ITEM> --said "<his words>" \
        [--section "<heading>"] [--hold <Mod>]... [--park <ID>]... [--why "<the Conductor's order>"]
    python3 src/RimMandrake/rimflow/ruling_fast.py <ITEM> --per-ruling <item-id|event> --why "<the Conductor's order>" \
        [--section "<heading>"] [--park <ID>]...

The command composes parts that exist. It writes no second copy of any of them:
`rimflow note --owner-said`, `mod_owner_hold.py hold`, `rimflow block --kind owner`, `rimflow file --kind owed`,
and `./publish --ledger` (the ledger door). It writes nothing into `design/RimMandrake/standing_rulings.md`.

## ACCEPTS (the only inputs this is built for)

- **his-words-and-what-they-act-on.** An item that the ledger knows, his words as he typed them (or the Conductor's
  route: a standing ruling cited with `--per-ruling` and its reason in `--why`), an optional `--section` hint for the
  follow-up ticket, and any number of mods to hold (each a folder `design/concepts/<Mod>`) and tickets to park (each an
  item that the ledger knows).
- **a-clone-of-this-repo.** The command runs at the top of a clone that can land with `./publish --ledger`: the
  Conductor's seat clone, or a helper clone with the Conductor's order.

## DOES NOT SURVIVE (not promised)

- **a-ledger-write-that-fails-half-way.** The acts run in order and stop at the first failure, with the cause named.
  The acts before it stay done (the ledger is append-only); the undo line names how to take each back.
- **the-hold-mirror.** `mod_owner_hold.py hold` writes the hold into the control store, which binds every launch at
  once and is copied to git by `rm-control-acts-export.timer`. The store's mirror `mod_owner_hold.json` is a pipeline
  file: its publish waits for a slot. The command leaves the mirror written in the clone and names its publish in the
  follow-up item.

## PROMISES (each one is owed a test of the same name)

- **the-acts-run-in-order.** The command records his words on the item (`--owner-said`), then holds each named mod and
  parks each named ticket with his words, lands those ledger acts through the ledger door, then files one follow-up
  item of kind `owed` caused by the item and lands it through the ledger door. It never calls `publish_text`.
- **writes-nothing-into-standing-rulings.** The command writes nothing into `design/RimMandrake/standing_rulings.md`
  (neither a `Ledger:` line nor a bullet), even when `--section` is passed. It succeeds without `--section`, ignores
  uncommitted edits in `standing_rulings.md`, and does not create or require `standing_rulings.md`.
- **only-what-the-caller-names.** The command holds only the mods and parks only the tickets that the call names. With
  none named, it holds and parks nothing. It never searches for a mod or a ticket.
- **a-bad-call-does-nothing.** The command refuses before its first act, and names the repair, when: it has neither
  his words nor the Conductor's route, or both; the route has no `--why`; the route names a mod to hold (a hold is his
  act alone, `mod_owner_hold.py`); the item, a ticket to park or a mod to hold does not exist.
- **the-follow-up-holds-the-slow-part.** The follow-up item names the slow part: writing the rule text in its one
  guiding-document home with no provenance, the rule line in `CLAUDE.md`, the search for lines that say the opposite,
  the search for tickets that he did not name, and (when a mod was held) the publish of the hold mirror. It names no
  "Rule text owed" bullet.
- **the-conductor-route-cites-the-ruling.** With `--per-ruling` and `--why`, the note and each park cite the ruling,
  and nothing is written into `standing_rulings.md`.
- **at-most-five-lines.** The command prints at most 5 lines: what landed with its published sha, the follow-up item,
  and the undo (with no text-commit `git revert`).

## LIMITS

- None of its own. Each part that it calls keeps its own limits; each call is a hang guard of
  `time_budget.CALL_S`.

## PROOF

- `python3 src/RimMandrake/rimflow/selftest_ruling_fast.py` was RED on the parent `ruling_fast.py` (which wrote a
  `Ledger:` line and bullet into `standing_rulings.md` and required `--section`) and GREEN on the stripped command.
