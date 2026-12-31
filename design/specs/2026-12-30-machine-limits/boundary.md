# BOUNDARY: what each machine refuses to start now, for `./acct limits` and the Ops screen, Design Version 0.1.0

Line: `RIMMANDRAKE_OPS_DIVERSE_FLOW_COLOURS_AND_SHOW_EVERY_LIMIT`, written 2026-12-30, from the user's question
S20261231T043203Z-847e: "Any are there any other restrictions that are not shown here on how the account spend, the machines get
used, etc?"

Code: `src/RimMandrake/rimflow/machine_limits.py`. Reader: `src/RimMandrake/Utils/account_limits.py` (`./acct limits`), and through
it `~/dev/Ops`. Tests: `src/RimMandrake/rimflow/selftest_machine_limits.py`, each `t_` function one promise by name.

## ACCEPTS

- **the-gates.** The answers of the gates that a launch on a machine asks: `machine_line.hand_hold`, `machine_closed.launch_refusal`,
  `host_work_switch.switched`, `account_plan.launch_gate`. For Nomad, the last answer of the idle filler (`idle_play/fill.py`, `room`).

## PROMISES

- **a_machine_says_each_refusal_of_its_gates.** Each gate that refuses gives one limit with its words and a sign: FULL, CLOSED,
  PIPELINE ONLY, NO NEW RUNS. A machine whose gates refuse nothing has no limit. This code holds no rule of its own.
- **a_gate_that_cannot_look_is_said_and_never_no_limit.** A gate that could not look or that broke is named under
  `could_not_look`; the other gates are still asked. A following machine whose notice is too old also shows NO NEW RUNS, because
  its launcher then starts nothing.
- **another_machine_answers_for_itself.** Each other machine of the account plan runs this same program over ssh. No answer, a cut
  answer and a hang are could not look.
- **nomad_says_the_idle_fillers_last_answer.** Nomad starts no runs of ours, so no launch gate reads its load. The idle filler's
  line does (its load over 5 minutes and its free disk), and the filler's tick keeps what it answered. An answer older than an
  hour is could not look, and so is a tick that says nothing of Nomad.
- **each_hold_but_all_is_listed.** Each live switch of the control store on a mod, an item, a family, a role or a game is a row
  with its words, who set it and its end. The switches on `all` limit the accounts, and `account_limits.py` shows them.
- **every_machine_of_the_plan_is_asked.** The machines are this one, each of the account plan's `machines`, and Nomad.

## LIMITS

- A game that one run holds is no limit of its machine; `game_lock.py query all` shows it.
