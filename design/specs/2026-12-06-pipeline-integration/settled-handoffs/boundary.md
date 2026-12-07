# Boundary for job-end and outcome-check hand-offs

Code: `src/RimMandrake/rimflow/whole_jobs.py` and `src/RimMandrake/rimflow/list_effect.py`.
Design §5.1 and §7 are in [design.md](../design.md). The offline test runs the writers and router
with a temporary ledger, journal and Conductor log. It supplies the check and close command results.

## PROMISES

- **a-job-end-on-a-closed-ticket-is-quiet.** The job coordinator returns its end receipt and writes a hand-off with
  the current ledger state. A closed ticket's record goes to nobody and the coordinator sends no legacy wake.
- **a-close-made-by-the-outcome-checker-is-quiet.** The checker writes a done hand-off after its close updates the
  ledger. The record goes to nobody.
- **a-close-refusal-on-a-closed-ticket-is-quiet.** If the ticket closes between the checker's first read and the
  refusal, the checker records the current closed state and sends no legacy ring, including for a publish refusal
  that says there was nothing to publish.
- **open-tickets-keep-their-legacy-alerts.** During shadow delivery, the two writers continue to send their existing
  Conductor lines for open tickets that would have alerted before.
