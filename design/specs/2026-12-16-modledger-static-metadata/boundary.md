# BOUNDARY: static mod-ledger metadata does not reread operational controls

Code: `src/RimMandrake/rimflow/modledger.py` configuration metadata and view rendering.
Tests: `src/RimMandrake/rimflow/selftest_modledger_static_metadata.py`.

## ACCEPTS

The existing `modledger.json`, well-formed mod-ledger events, and the current operational control snapshot.

## DOES NOT SURVIVE

An unreadable settings store when an operational decision requests the current controls; no fallback is added.

## PROMISES

- **recorded-views-avoid-static-control-reads.** Rendering the recorded fifteen-event GimmeSomeSlack input
  keeps its exact output bytes while reading the three operational controls in at most three snapshots, rather than
  the previous nineteen snapshots caused by static metadata accesses.
  Enforced by: `modledger.render_views`, `selftest_modledger_static_metadata.t_recorded_views_avoid_static_control_reads`.
- **static-metadata-needs-no-control-snapshot.** Schema, writer permissions, token calibration and packet line
  formatting use the existing cached versioned JSON metadata without requesting operational controls.
  Enforced by: `modledger.std`, `modledger.kind_allowed`, `modledger.tokens`, `modledger._one`.
- **public-config-reads-current-controls.** Every public `config` call still refreshes the holder context,
  packet budget and lease idle controls, so a store change reaches the next call.
  Enforced by: `modledger.config`.

- **offsets-use-file-sizes.** The shard-offset metadata uses each file's byte size without loading its contents;
  empty shards stay zero and multibyte text is counted in bytes.
  Enforced by: `modledger._offsets`.

Offline simulation: yes; recorded event bodies, synthetic offsets and an injected control reader compare the
view output and count snapshots without reading or writing a live store.
