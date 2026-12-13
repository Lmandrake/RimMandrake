# Card: the work router places your launches

Read this card before each launch and before a hand change of a limit, a slot count, an account line or a provider
mark.

The Conductor and the Troubleshooter start work through the work router, as each program does. The router reads each
machine's load, each account's room and each provider's line, and it chooses the provider, the model, the machine
and the account.
- Start a worker with `detached_helper.py launch` and leave out `--model` and `--host`: the router chooses them. A
  refusal for room is a wait; it does not change the choice.
- State `--model`, `--host` or a game only when the work needs that one, and give the reason in `--why-chosen`. The
  router keeps what you state and still checks room.
- Before you change a limit, a slot count, an account line or a provider mark by hand, read the router's view
  (`python3 src/RimMandrake/rimflow/work_router.py snapshot`) and say in the act's `--why` what the router read.
- When the router's choice or reading is wrong, go past it, record the reason, and start the repair of the router in
  the same turn. Each time you go past the router is a fault of the router or a gap in its rules; it is not a habit.
- Each reply that starts work says which it was: ROUTED (the router chose) or HANDLAUNCH (you chose, with the reason).
