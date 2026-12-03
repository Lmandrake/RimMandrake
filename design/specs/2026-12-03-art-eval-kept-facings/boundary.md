# BOUNDARY: art_eval's kept facings of a view-only redraw

Code: `src/RimMandrake/Utils/art_eval/policy.py` and `src/RimMandrake/Utils/art_eval/cards.py`. Tests:
`src/RimMandrake/Utils/art_eval/selftest_kept_facing_departure.py` (one test per promise). This page covers only the
kept-facing rule: how a finding that the owner-kept facings share is classed. The rest of the severity policy is in
`skills/rimworld-art-evaluation/references/severity_policy.md` and `selftest_art_eval.py`.

A view-only redraw keeps some installed facings (the owner kept the side view and ordered new front and back views
only). The card names them in `kept_facings`. The new views must match the kept ones (F_INCONSISTENT), so they cannot
add a required departure that the kept facing lacks. Item: RIMMANDRAKE_EXEMPT_INHERITED_DEPARTURE_KEPT_SIDE_BLOCKS_VIEWS.

## ACCEPTS

- A card (spec) with an optional `kept_facings` list of facing names. The caller states that each one is the
  installed, owner-kept picture, unchanged. Nothing here checks that claim against the art ledger.
- Reviewer findings (Opus and GPT) with a free-text `where`.

## PROMISES

- **inherited-departure-is-polish.** A finding of a code with `polish_when_kept_facing_shares` (today
  DEPARTURE_MISSING) whose `where` names a kept facing, its side ("side"), or all facings ("all", "every", "each") is
  polish. It carries `inherited_from` with those kept facings.
- **new-view-departure-stays-blocking.** A `where` that names only the new views, is empty, or holds a negation or
  "new"/"only" ("east is fine", "except east") keeps the finding blocking.
- **no-kept-facings-stays-blocking.** A card with no `kept_facings` classes every finding as before.
- **kept-facing-must-be-on-the-card.** A `kept_facings` entry that is no facing, or a facing with no panel on the
  card, demotes nothing.
- **only-the-departure-code-is-demoted.** Codes without the flag (DESC_MISS, F_INCONSISTENT, style codes) stay as the
  table says.
- **gpt-inherited-departure-is-not-own-blocking.** GPT's own findings are classed by the same rule.
- **card-names-the-kept-facings.** card.md lists the kept facings and asks the reviewer to name, in `where`, every
  facing that shows a fault.

## DOES NOT SURVIVE

- A reviewer that writes a kept facing in `where` when only the new views show the fault: the finding is demoted to
  polish. F_INCONSISTENT and GPT's second look on other concerns still read the views.
- A caller that names a redrawn facing in `kept_facings`: its departures are then demoted wrongly.
