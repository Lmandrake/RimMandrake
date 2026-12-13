# BOUNDARY: an order to replace art is not a keep of the new picture

Code: `src/RimMandrake/Utils/art/artledger.py` (`install`, `owner_redraw_fields`, `owner_redraw_refusal`),
`src/RimMandrake/Utils/art/art.py` (`install`) and `src/RimMandrake/Utils/art/art_guard.py` (`_authorized`).
Tests: `src/RimMandrake/Utils/art/selftest_art_owner_redraw.py`.

## ACCEPTS

`art.py install <mod> <rel> <sha> --replace-owner-said "<his typed replacement order>"` with either
`--why "delegated: art <verdict file> ..."` or a verified mechanical `--reason`.
The flag uses the same trust model for typed words as `--owner-said`; the caller supplies the owner's actual words.
The replacement order permits displacement of the old picture. The agent's verdict or writer selects the incoming picture.
An incoming picture selected by the owner still uses the existing owner keep fields instead.

## DOES NOT SURVIVE

An agent passing invented words as the owner's words is false provenance, as with the existing `--owner-said` door.
This option does not authenticate chat text. A crash between the texture write and ledger append remains visible to
`art.py doctor`, as for other installs.

## PROMISES

- **replacement-order-mints-no-keep.** An explicit replacement order can displace owner-kept art. The `live` event
  carries `reason=owner-redraw`, `replacement_said`, the separate `selection_reason` and `why`. No new owner keep
  is recorded. Prior rulings stay intact. Repeating the same install writes no keep, and the incoming picture stays
  replaceable by an ordinary later agent selection.
- **kept-picture-still-needs-owner-authority.** An ordinary delegated install still refuses to displace kept art.
  An empty replacement order, an unverified selection, or a replacement order combined with incoming owner keep
  fields is refused without changing the texture or ledger.
- **guard-checks-recorded-replacement-authority.** The publication guard accepts the recorded replacement order
  and separately verified selection through the same validation as the installer. Empty words, absent selection,
  retirement and mixed keep authority refuse.
- **incoming-picture-guards-remain.** Replacement authority does not bypass incoming bans, purges or owner rejections.
- **cli-replacement-order-is-distinct-from-selection.** The CLI passes replacement authority to the installer.
  A dry run writes nothing. Empty replacement words refuse before `--file` writes to the art store.
