# Gravship facing eligibility

Code is `src/RimMandrake/Utils/art/regen_eligibility.py`. Tests are in `src/RimMandrake/Utils/art/selftest_regen_eligibility.py`.

## ACCEPTS

The gravship rotation ledger's `MULTI_GAP` group and the current `Graphic_Multi` texture path of each named def.

## PROMISES

- **gravship-gap-slots-keep-separate-history.** A listed path uses the creature facing census rule. Each missing facing
  is its own slot. A render registered or installed in that slot still blocks another render. Other groups do not change
  eligibility.
