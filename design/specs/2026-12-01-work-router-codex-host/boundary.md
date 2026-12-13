# Codex on SteveDesktop

Code: `src/RimMandrake/rimflow/codex_host.py`.

## Accepts

A Workshop Codex job with a stable attempt ID and a configured SteveDesktop WSL
door. The host reports its load, tools and clone room. It runs the same Codex
worker from its synced seat clone and answers from the attempt directory. The
Workshop tick stays the launch writer.

## Failures outside the boundary

A transport fault leaves an unknown state until the host answers. The host
keeps its artifacts when the transport disappears. An unread host admits no
new Codex placement. Offline simulation uses a fake SSH runner.

## PROMISES

- **codex placement asks the remote load and tools.** An eligible Codex item can go to SteveDesktop only if the host reports its worker tools, load and clone room. Host-pinned work stays pinned.
- **codex placement takes the machine with more room.** With both machines under their load lines, the Codex item goes to the machine with more room under its line, counting the Codex jobs this tick placed there (`JOB_LOAD` each); Archmagi keeps a tie. With Archmagi over its line, a remote machine with room left takes it. Full text: `design/specs/2026-12-01-work-router/boundary.md`, a_codex_burst_goes_to_the_machine_with_more_room.
- **remote launches use the synced checkout and one stable attempt.** The packet travels as JSON on stdin. The attempt name reaches the host and its launch reply names one unit.
- **a remote result returns as one attempt.** Read a terminal result and its patch together. A transport error stays unknown and cannot look like no running unit.
