# MachineLooks 0.1.0: the one bundle (the Designer's packet)

Written 2026-12-05 by the BENCH helper of item `RIMMANDRAKE_PREPARE_MACHINELOOKS_BY_HAND_SO_THAT_IT_CAN`. One worker
takes it: the Designer run on `design/concepts/MachineLooks` (`roles/designer.md`). The pipeline readiness of the route
is `readiness.md` beside this page. No design is written here; each line below is an input or a question that the
Designer settles with him in stages 1 and 2.

## The ticket

`RIMMANDRAKE_DESIGN_MACHINE_LOOKS_FIRST_TOUCH_BATTERY_LEADS` (filed 2026-11-23). Read against the repo on 2026-12-05:
its title is out of date in two places, and a ledger note says so. "Settle the 0.1.0 scope with the battery leading
(four looks, Modern north owed)": the four battery looks, the Modern north included, ship in Gimme Some Slack 0.2.0
since 2026-11-24. "Write the readiness list": done (`readiness.md`). The rest stands: settle the 0.1.0 scope and decide
how the fridge pictures fit. No other open ticket is MachineLooks' own (`readiness.md` §Open tickets).

## What the Designer reads first

1. `../admission_proposal.md`, its top section "Changed since this page was written": the battery is in GSS; the Modern
   north is done; his 2026-12-04 finding places the battery charge-indicator re-think in this mod.
2. His words of 2026-12-04 (`../journal.md`, history of that day) and the capture
   `../battery_indicator_his_capture_20261204.png`.
3. `design/specs/2026-11-20-vanilla-electrical-art-home/design.md` (the home decision: GSS keeps the installation,
   Machine Looks takes the appliances) and `../kept_art.md`.
4. `design/concepts/GimmeSomeSlack/version/VERSION.json`: GSS lists "the battery art pass" (the gauge window against
   the vanilla charge bar) as its own later work.

## Questions that the design must settle (predicted from the records; none settled here)

- **The battery's home.** It stays in GSS, or its ThingStyleDefs move here. Either way, one vanilla def is styled
  through one picker by at most one mod, and the charge indicator has one home with a contract (`CLAUDE.md` §A need
  that crosses two mods has one contract and one home). A move is a change to a passed GSS version: a GSS patch
  version, and a save that holds `Battery_<Look>` must still load.
- **What 0.1.0 holds, if the battery is not its lead.** The proposal's next groups (heater, cooler, benches, research
  benches, televisions, generators, solar) have no drawn art; about 250 pictures (`admission_proposal.md`). His rule
  on a first version (`roles/designer.md` §His two answers on what a first version is) decides the size.
- **The fridge pictures.** `admission_proposal.md` §The fridge, unchanged. Their judging stays with ColdStorage
  (`COLD_STORAGE_LADDER_ART_JUDGE_SHEET`, home `mod:ColdStorage`).
- **The shared picker.** A fix in `src/RimMandrake/_Shared/StylePicker/StylePickerCore.cs` reruns Gimme Some Slack and
  FlowWorks checks too (`readiness.md` §What one fix sends back). Keep the look logic of this mod in its own files where
  it can be.
- **The Designer's own owed lines:** `Early look:` in `plan.md` (the mod is pictures), `## offline simulation`, superb
  Mod Settings (a switch per group of machines, default on), and a bar that is an experience, never a count of looks.
