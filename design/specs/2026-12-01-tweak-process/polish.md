# Tweak polish

- `tweak.py:716`: `certificate_stamp` reloads receipts for each stale-decider query; real Pyrelands receipts/IDs with a synthetic changed-build marker made96reads/87,912bytes, but current stale-count, invocation frequency and material latency are unmeasured. Measure that reachable cost before a scoped snapshot change; preserve next-call freshness. Evidence: `design/specs/2026-12-11-waste-reads/reads/src__RimMandrake__rimflow__tweak.py.md`.
