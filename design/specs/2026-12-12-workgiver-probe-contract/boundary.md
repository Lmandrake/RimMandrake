# Work-giver diagnostic side effects

Code: `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWorkGiverProbeTools.cs`, `src/RimMandrake/bridgetools/selftest_workgiver_probe_contract.py`, `src/RimMandrake/Utils/boundary_pages.d/2026-12-12-workgiver-probe-contract.boundary.md.json`, `src/RimMandrake/Utils/pipeline_tests.d/tests/bridgetools.selftest_workgiver_probe_contract.py.json`, `design/specs/2026-12-12-workgiver-probe-contract/boundary.md`.
Tests: `src/RimMandrake/bridgetools/selftest_workgiver_probe_contract.py`.
Command: `python3 src/RimMandrake/bridgetools/selftest_workgiver_probe_contract.py`.

## PROMISES

- **truthful_diagnostic_metadata**: The published tool description classifies
  `jawa/workgiver_probe` as a mutating diagnostic. Native scanner callbacks can
  allocate job IDs and update scratch state; clearing `JobFailReason` is also a
  side effect. Not starting a job does not make these callbacks pure.
- **existing_classifiers_refuse_a_read**: The actual shipped pure run-lock
  classifier and Python client classifier do not classify this diagnostic as a
  read. An external call during a run is refused by the existing run lock.
- **useful_diagnostic_without_starting_jobs**: The tool retains native
  `HasJobOnThing`, `JobOnThing` and construction delivery diagnostics, describes
  their answers, and starts no job. Metadata repair does not silently remove
  these diagnostic capabilities.

Range before repair: inspect the actual attribute, native callback call sites,
run-lock classifier and client heuristic. Challenge both mutation disclosures,
the former purity claim, the actual run-lock idle/active/inside-run regimes,
and removal or replacement of useful diagnostic calls. The offline test compiles
and executes only the shipped pure run-lock core. It never invokes `Find`, a
scanner, a native game callback or a bridge tool. Native behavior remains outside
this metadata/classification repair; no game, deploy or job runs.
