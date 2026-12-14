# Review of currently installed machine appearances

The final WreckedMachines sheet reviews four coexisting grades per machine. It does not ask the owner to replace one grade with another. A fresh product read found that generic art-sheet navigation counted untouched letter prefills as decisions, generic counts called redraw/hold stripped, and the right-hand redo button could leave the card showing its preceding slot pick until another repaint.

Code: `src/RimMandrake/Utils/art/art_sheet.py`, `src/RimMandrake/Utils/art/selftest_sheet_installed_review.py`, `src/RimMandrake/Utils/art/selftest_reference_textures.py`.

Schema-2 art pages use the existing owner-provenance predicate for decided navigation and filters. The right-hand controls finish slot synchronization before their final repaint/count update. Their slot, frozen-sheet, letter-ownership, purge and undo guards stay in place.

A census biome's explicit `installed_review: true` selects installed-review wording and counts: human decisions, installed suggestions, redraw requests, holds and notes. It uses the supplied lead, avoids irrelevant candidate-history boilerplate, uses a neutral invitation to review, and omits unused donor-original/canon-tier panels from this installed-redraw question. This is presentation scope only: source provenance, metadata, snapshots, scale, installed-byte comparisons and every gate still run.

A row may give `graphic_labels` keyed by its actual resource, overriding only that lane's label/description, and `reference_label` for its read-only panel heading. A reference entry's optional `label` states its facing and assembly purpose without making it a candidate. These fields label the Autofarmer moving upper and complete resting assembly accurately, and identify retained Smelter prototype context.

Validation: `selftest_sheet_installed_review.py` runs the generated page's actual template and slot transitions under the existing Node DOM harness. Untouched A suggestions appear in undecided filters and not decided filters; a real click becomes decided; redo and hold have distinct counts; the final repaint sees redraw or a cleared held slot, never its old pick. `selftest_sheet_slots.py`, `selftest_sheet_hotkey_keydown.py` and `selftest_reference_textures.py` retain the existing slot/hotkey/reference behavior.
