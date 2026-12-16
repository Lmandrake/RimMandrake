# Judges investigate the standing live scene

Code: `src/RimMandrake/rimflow/judge_beside.py`.
Tests: `src/RimMandrake/rimflow/selftest_judge_investigation.py`.

The live judge may ask the program for evidence before deciding. The request is the judge's own hypothesis and
query, never a builder's explanation. A JSON answer with `investigate` and no verdict requests a batch of reads;
the next packet carries the readings and the judge can ask again or decide. Existing launch spend stops apply.
The game stays held and paused through the exchange and verdict sealing. No additional game or bridge is needed.

## PROMISES

- **judge-chooses-evidence.** A judge chooses state reads, read-only bridge queries with its own parameters,
  captures of named or new rectangles, and scene telemetry. The next packet contains the request and reading,
  stamped with build, game, tick and judge session. An unavailable read returns an error for the judge to assess.
- **investigation-cannot-drive-the-game.** Unknown operations, mutation tools and undeclared arguments are refused
  before bridge dispatch; captures choose only a rectangle or a committed capture name, never a file path.
- **builder-reasoning-stays-out.** The live room and packets contain no builder notes, previous verdicts, ledger,
  patches or progress. Telemetry exports only its program-defined fields. Investigation adds only judge requests
  and program readings; it does not widen room repair or file access.
- **own-evidence-is-sealed.** Requests, replies and judge provenance are in the verdict seal. Exact capture bytes
  and response JSON are retained beside the verdict with content hashes, surviving deletion of the judge room.
- **investigation-preserves-blindness-and-scene.** An intermediate answer that read outside the room, or whose
  game tick or scene changed, executes no request and follows the existing void-and-retake path.

## SURVIVES

- **verdict-without-investigation.** A judge can still decide from the initial packet. An offline look gains no
  live access. Every investigation launch contributes its own usage to the look's recorded spend.

## Offline simulation: yes or no, and why

Yes. A fake game, independent judge answers, temporary git repository and isolated stores exercise the real
room builder, live request exchange, read-only dispatch, verdict validation, lock lifetime and evidence seal.
No live scene is required to decide these transport and isolation promises. Actual mod hypotheses remain live work.
