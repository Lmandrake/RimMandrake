# BOUNDARY: who may do an act that once needed the owner, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/conductor_acts.py`, and the gates that call it (`rimflow/cli.py`, `maturation.py`,
`designer_stage.py`, `concept_tree.py`, `first_touch.py`, `coverage_judge.py`, `Utils/refresh.py`). Ruling: owner
2026-11-19 ~7:40 AM PST, `design/RimMandrake/delegation_policy.md` §2; item
`RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS`. Written 2026-11-19 by that item's helper. Each promise has a
test of its own name in `src/RimMandrake/rimflow/selftest_conductor_acts.py`. Owed: one fresh reader that did not
write this page (the helper that wrote it could start none).

## ACCEPTS

- **a-conductor-act.** An act named by the caller (a short label, such as `first-touch certify` or `owner bridge
  hold`) and a `--why` in the caller's words, under `--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS`.
- **the-window-mark.** The process environment: `AGENT_SEAT` (else `RIMFLOW_SEAT`) and `RM_ROLE_UNIT`. The Conductor
  window is seat BENCH with no `RM_ROLE_UNIT` (`mod_owner_hold.conductor_window`, the one definition). The seat is a
  mark, not authentication.
- **a-recorded-event.** A ledger event dict, as `concept_tree.owner_events` returns it, cited as `OWNER:<tsn>`.

## DOES NOT SURVIVE

- A process that sets `AGENT_SEAT=BENCH` and unsets `RM_ROLE_UNIT` by hand reads as the Conductor window. The mark is
  honest by convention; every launcher in this estate sets `RM_ROLE_UNIT`.
- A `--why` that hides a mindful act under words the self-declared pattern does not know is checked as a plain act at
  the cli; the act's own gate (the bridge, a bar removal) still asks for `lost:` and `undo:`.
- A kept act done with no gate at all (a purchase, a public post: text only, no tool) is refused by text alone.

## PROMISES

- **four-acts-refused.** `check` refuses each of the four kept acts (kept art, walk pass, spending money,
  public publishing) for every caller, the Conductor window included. The user lifted the faction work hold
  on 2026-12-19 (`S20261220T002426Z-f5bc`). The Conductor window may do faction work with a valid reason.
- **only-the-window.** `check` and `cli_gate` refuse every act outside the Conductor window: a launched run
  (`RM_ROLE_UNIT` set) or any other seat.
- **why-states-act-and-reason.** An empty `--why`, or one under four words, is refused.
- **mindful-names-loss-and-undo.** The four mindful acts (owner bridge hold, account order, work not ours, loosen a
  bar) are refused unless the why carries `lost:` and `undo:`, each followed by at least three words; `cli_gate` also
  asks it of a why that names one of them.
- **recorded-as-conductor-not-his-words.** `tagged` writes the why as `delegated: conductor act: …`. `cli_gate` and
  `rimflow/cli.py` refuse combining `--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS` with
  `--owner-said` or `--by-card`. The event carries `perRuling` and `why`, never `ownerSaid` or `byCard`, and the digest
  classes the event `conductor act`.
- **event-check.** `is_conductor_event` accepts an OWNER-shard event only when the event carries this ruling, a tagged
  why, hands BENCH or CONDUCTOR, and no `role_unit`. `is_conductor_event` never accepts a kept act, and requires
  `lost:` and `undo:` whenever `act` is a mindful act or `names_mindful(why)` matches.
- **bridge-cut-only-mindful.** His OWNER bridge hold, inside the away interval (`slot_allocator.presence.afk_min`) of
  his last interaction, is cut by a ruling-only OWNER take or release only when it is the Conductor window's act under
  this ruling with `lost:` and `undo:`; any other `--per-ruling` refuses (before 2026-11-19 any ruling cut it). Both a
  mindful take and a mindful release record the Conductor cut override, and a cut take does not restart his away clock.
- **helper-ruling-take-holds-as-its-seat.** A launched helper (`RM_ROLE_UNIT` set) whose one owner flag is
  `--per-ruling` takes the bridge as its own seat, never as his OWNER hold, with a note, and releases that take at
  once. Found 2026-12-02: a detached BENCH run's ruling-cited take became his 45-minute hold on ArchSmall.
- **repin-takes-conductor-act.** `designer_stage.repin` (the hand re-pin of a LOCKED concept) takes as a source
  `OWNER:<tsn>@<commit>` whose event is the Conductor's act of loosening a bar (`is_conductor_event(ev, act="loosen a
  bar")`: this ruling, a tagged why with `lost:` and `undo:`, hands BENCH or CONDUCTOR, no `role_unit`), tied to its
  commit as a card is (`change_tied`). It still refuses, stage.json byte-identical, an OWNER event that is neither his
  word nor that act: another ruling, a why with no `lost:`/`undo:`, an event a launched run wrote. Found 2026-11-29: the
  Conductor's signed long-play cuts of the locked Gimme Some Slack were refused ("carries no byCard or ownerSaid").
- **digest-note-written-first.** `digest_note` writes the note through `rimflow note`, and raises when it is not
  written, so a gate that acts after it acts only on a recorded act.
