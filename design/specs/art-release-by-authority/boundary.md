# BOUNDARY: the owner's words or card release his keep on a picture that left the game

Code: `src/RimMandrake/Utils/art/artledger.py` (`release`) and `src/RimMandrake/Utils/art/art.py` (`release`).
The tests are in `src/RimMandrake/Utils/art/selftest_art_release_by_card.py`.

An install by his card replaces a picture that he kept. The install keeps the new picture as his pick. Before this
verb, no verb released the keep on the old picture: `release_keeps` needs a sheet click, `correct-keep` refuses a
keep of his, and `purge --release-keep` deletes the bytes.

## ACCEPTS

- A picture sha (or a prefix that names one known picture), his authority as `--owner-said`, `--by-card` or a
  `--per-ruling` that is not a Conductor ruling, and `--at`: the time of his decision as an ISO time.

## DOES NOT SURVIVE

- A ledger line that is torn needs ledger repair first.
- Two `release` calls at the same moment on one picture both append the same event ids; the ledger holds one of each.

## PROMISES

- **release-frees-keep-of-a-retired-picture.** `release` appends one `release` ruling by the owner per active keep,
  and one `archive` ruling, each with his authority in its own field and the `--why`. The bytes stay in the store and
  the picture is in the art archive. It refuses, and writes nothing, when: no owner authority is given; the only
  authority is a Conductor ruling; the picture is live in a mod; `--at` is missing or unreadable; a keep is newer
  than `--at`. `--dry-run` writes nothing. A second call writes nothing (`not-kept`).
- **art-cli-release-refuses-and-frees.** `art.py release` prints each refusal as `REFUSED` and exits 2, and on
  success prints the result and exits 0.
