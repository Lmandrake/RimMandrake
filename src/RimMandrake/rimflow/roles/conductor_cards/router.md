# Card: the work router places your launches

Read this card before each launch and before a hand change of a limit, a slot count, an account line or a provider
mark.

The Conductor and the Troubleshooter ask the work router first, for each launch, and ask it to decide. The router
reads each machine's load, each account's room and each provider's line, and it names the provider, the model, the
machine and the account.
- Start a worker with `detached_helper.py launch` and leave out `--model` and `--host`: the router chooses them. A
  refusal for room is a wait; it does not change the choice.
- Then judge the router's answer. You often hold context that the router does not have. To state `--model`, `--host`
  or a game against its answer is no fault of the router: give your reason in `--why-chosen`.
- The judging is also a test of the router. When you strongly disagree, because its answer could never be acceptable
  or optimal, record what it chose, what you chose and why, and start the repair of the router in the same turn.
- Before you change a limit, a slot count, an account line or a provider mark by hand, read the router's view
  (`python3 src/RimMandrake/rimflow/work_router.py snapshot`) and say in the act's `--why` what the router read.
- Each reply that starts work says which it was: ROUTED (the router chose) or HANDLAUNCH (you chose, with the reason).
