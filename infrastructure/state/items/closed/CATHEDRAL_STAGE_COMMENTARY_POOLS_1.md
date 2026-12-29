
<!-- Split from the 2026-09-12 build decomposition; standing constraints: arc spec section 'The law' (knowledge gate, bans 1/2/3/6, rationed patience, Oracle laws, no Force, no worldgen) bind this item. -->


## spec
Arc §3 bullet 2: the kit's droid-commentary pools (kit §1) gain stage-keyed
line pools (key = band × stage). The hook is built (2026-10-11): add
`<li><band>N</band><stage>S</stage><lines>…</lines></li>` entries to
`<commentary>` in
`src/RimMandrake/RustCathedral/Defs/RM_BiomeAttitudeDefs/RM_RustCathedralAttitude.xml`;
an exact band × stage entry beats the band's `stage`-less (any-stage) entry,
an unmatched stage with no any-stage entry is silence, and ConfigErrors
rejects duplicate keys. There is no RulePack and none is needed. Register: droids report what
they *feel*, never what it *means*; pre-reveal no line attributes agency;
post-reveal lines still never explain the mercy (ban 2) or the drill (ban 6).
Stage-transition letters in §P register only ("the ground here has been...
easier, lately"). PLUS the enforcement instrument the whole arc's verify
rides: a **linter script** (extends
`skills/rimworld-modding/scripts/validate_patch.py` family or standalone)
that greps every player-facing string in the arc's content (RulePacks,
letters, quest text from items 4/5/7/8) for (a) agency attribution before
stage 3 — flag terms naming the Cathedral as actor/quest-giver, (b) mercy
explanation, (c) drill description. Wired so items 4/5/7/8 run it in their
own verify.

## verify
Arc §8 seed 2 executed literally: linter run over all shipped strings returns
zero findings; a deliberately-poisoned fixture line IS caught (the linter is
tested, not trusted); commentary fires on band transitions per stage key on a
quicktest map; Oracle absent throughout (these are `<commentary>` pools on
`RM_RustCathedralAttitude` — no Oracle involvement at all).

## criteria
Pools shipped for all 4 stages × bands v1; linter committed with fixture
tests; every later arc item's verify section cites the linter by path.

**Depends on:** RUST_CATHEDRAL_MECHANICS_1 §1 (stage-keyed commentary hook — built 2026-10-11);
item 1 (stage key source, via item 2's lane or direct flag). **Waited on
by:** items 4, 5, 7, 8 (they must pass its gate). **Seat/needs:** FOUNDRY;
offline content + linter, quicktest for transition firing. Not row-3.

## 2026-12-26 audit (RIMMANDRAKE_RESERVE_OLD_TICKETS_6699DD1E507EE4B2)
- Source revision `bea9c0515ca28085183c8d63b271dd646ec13333b5a2658eac4afa35a2065340` read against current code and later rulings. Active, not superseded:
  - Built at `e1abc3b8b344` / `7b150aa8f26` (2026-10-11): A1 (20 band × stage pools in `RM_RustCathedralAttitude.xml`), A2 (`cathedral_arc_lint.py` + `selftest_rustcathedral_commentary.py`, now 21/21 including `--settings` neutral wording from `3b6a56991bf`), and A3 (items 4/5/7/8 verify citations) all stand and pass offline (`selftest_rustcathedral_commentary.py`, `selftest_rustcathedral_attitude_fuzz.py`, `validation.py` STATIC).
  - Fluff review `a8b17de93` (2026-10-23, card "I cut, you veto"): `stageKeyedCommentaryEnabled` defaults OFF until the arc is decided; the 20 pools and switch stay in place, and this item stays open.
  - Designer cleanse (2026-11-17, `old-designs:design/concepts/RustCathedral/cleanse/`) proposed deferring commentary (T2) on the free biome, unapplied; `rimflow home` (2026-11-24) keeps this item `LOOKS CURRENT` under `mod:CathedralPass` (`concealment-arc`).
  - Biome switch-off cards (2026-12-22, `design/RimMandrake/biome_switch_off_2026-12-22.md`, `ec181bb7823`) did not switch off droid commentary or the stage-keyed pools.
  - Card A2 partial supersession (2026-12-24) keeps bans 2 (mercy) and 6 (drill) permanent.
- Live rows for A4 are now wired in `src/RimMandrake/RustCathedral/validation.py` (chain `commentary_pools`: toggle-off silence, shipped-default any-stage fallback, per-stage pools 0–3, and 12h cooldown) and verified offline against a fake Cathedral game in `src/RimMandrake/RustCathedral/selftest_rustcathedral_commentary_rows.py`.
- Still owed for close (A4 L2, needs live bridge):
      python.exe src/RimMandrake/Utils/live_site.py --biome RM_RustCathedral
      python.exe src/RimMandrake/Utils/modcheck/cli.py run RustCathedral --chains commentary_pools
