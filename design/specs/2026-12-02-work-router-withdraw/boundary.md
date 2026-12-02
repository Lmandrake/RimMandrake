# Whole-job send to a host that cannot take it, and withdraw

Code: `src/RimMandrake/rimflow/work_router.py` (`withdraw`), `src/RimMandrake/rimflow/whole_jobs.py`
(`withdraw`, `missing_provider_refusal`, `local_room`), `src/RimMandrake/rimflow/codex_lane.py` (`send`, `withdraw`).
Item: `RIMMANDRAKE_ADD_WITHDRAW_FOR_QUEUED_SEND_BOUND_TO_DEAD_HOST`. The rest of whole-job routing is on
`design/specs/2026-12-01-whole-job-routing/boundary.md`.

## Accepts

`work_router.py send ITEM --host H` where H lacks the provider's CLI or sign-in. `work_router.py withdraw ITEM
[--why TEXT] [--dry-run]` on any host: Archmagi acts under `list_dispatch/tick.lock`; another host forwards the
request to Archmagi over the Workshop transport.

## Failures outside the boundary

A room read that raises leaves the send to queue as before (the pickup checks room again). If the
`hands_off.txt` return succeeds and the state write then fails, the request stays queued without its file block
(a write failure of the lane state; not seen).

## PROMISES

- **withdraw_help_exits_zero.** `work_router.py withdraw --help` exits 0 and names `--dry-run`.
- **send_refuses_pinned_host_missing_provider_cli_or_signin.** A send pinned to a host whose room reading says the
  provider's CLI or sign-in is missing is refused at once with its path to pass (another host, or install/sign in),
  queues nothing and takes no file block.
- **withdraw_removes_queued_request_and_returns_owned_files.** A queued request with no attempt is removed, its owned
  files are returned, a `withdrawn` history line is kept, and a later send queues afresh.
- **withdraw_preserves_state_if_file_block_return_fails.** When the file-block return fails, the request stays queued.
- **withdraw_refuses_non_queued_or_attempted_or_unknown_items.** A sent item, an item with an attempt, an unknown
  item or a bad ID is refused and nothing changes.
- **withdraw_cli_and_remote_forwarding.** The CLI prints the receipt, exits 0 on withdrawn or would-withdraw, 4 on a
  refusal and 2 on COULD NOT LOOK; off Archmagi it forwards to Archmagi.
- **withdraw_acquires_tick_lock.** Withdraw waits for `tick.lock`.

## Offline simulation

Yes: the selftest runs the real `send` and `withdraw` against a temporary lane state with fake room readings and a
fake file-block return. No host, provider or ledger is touched.
